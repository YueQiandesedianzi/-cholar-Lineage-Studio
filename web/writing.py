"""Writing UI for the existing local history. One transaction per submission."""

import json
import re
import uuid

from flask import Response, jsonify
from outline import local_sections, document_heads

# The local writing and advanced routes share one transaction + snapshot implementation.
from collaboration import (
    ApiError,
    MR_OPEN_STATES,
    MISSING,
    _api_view,
    _branch,
    _check_live_projection,
    _commit,
    _compute_preview,
    _desired_blocks,
    _desired_cards,
    _desired_structures,
    _ensure_main,
    _hash,
    _insert_commit,
    _integer,
    _json_body,
    _mark_head_changed,
    _mr,
    _now,
    _save_preview,
    _snapshot,
    _text,
    _unit,
    _write,
    check_proofs,
    record_audit,
)


WRITING_SCHEMA = """
CREATE TABLE IF NOT EXISTS writing_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  mr_id INTEGER NOT NULL REFERENCES merge_requests(id),
  source_commit_id INTEGER NOT NULL REFERENCES commits(id),
  actor TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS writing_submissions (
  request_id TEXT PRIMARY KEY,
  fingerprint TEXT NOT NULL,
  mr_id INTEGER NOT NULL REFERENCES merge_requests(id),
  commit_id INTEGER NOT NULL REFERENCES commits(id),
  block_key TEXT NOT NULL
);
"""


def _project(db, data=None):
    info = dict(db.execute("SELECT project_id, title FROM workspace_info WHERE id=1").fetchone())
    if data is not None and info["project_id"] != data.get("project_id"):
        raise ApiError(409, "当前资料库已更换，请先下载草稿再重新打开")
    return info


def _comment(db):
    data = _json_body()
    actor = _text(data, "actor")
    reason = _text(data, "reason")
    if len(reason) > 3000 or len(actor) > 80:
        raise ApiError(400, "评论或署名过长")
    with _write(db, immediate=True):
        _project(db, data)
        mr = _mr(db, _integer(data.get("mr_id"), "mr_id"))
        preview = _compute_preview(db, mr)
        if mr["status"] not in MR_OPEN_STATES or data.get("signature") != preview["signature"]:
            raise ApiError(409, "稿件已变化，请重新核对后评论")
        if not db.execute(
            "SELECT 1 FROM writing_submissions WHERE mr_id=? AND commit_id=?",
            (mr["id"], preview["source_id"]),
        ).fetchone():
            raise ApiError(409, "请在高级工具中处理这份修改")
        db.execute(
            "INSERT INTO writing_comments(mr_id,source_commit_id,actor,reason,created_at) "
            "VALUES(?,?,?,?,?)",
            (mr["id"], preview["source_id"], actor, reason, _now()),
        )
    return jsonify(ok=True)


def _timeline(db):
    """Join immutable per-block changes, never re-diff whole snapshots on page load."""
    events = []
    sources = {}
    for row in db.execute("""
        SELECT s.mr_id, s.block_key, s.commit_id, m.author, c.created_at,
               u.old_hash, u.old_content_json, u.new_content_json, m.merged_commit_id,
               v.old_content_json AS main_old, v.new_content_json AS main_new,
               g.author AS integrator, g.created_at AS merged_at
        FROM writing_submissions s JOIN merge_requests m ON m.id=s.mr_id
        JOIN commits c ON c.id=s.commit_id
        JOIN change_units u ON u.commit_id=c.id AND u.unit_key=s.block_key
        LEFT JOIN commits g ON g.id=m.merged_commit_id AND m.source_commit_id=s.commit_id
        LEFT JOIN change_units v ON v.commit_id=g.id AND v.unit_key=s.block_key
        ORDER BY s.commit_id"""):
        content = json.loads(row["new_content_json"])
        base = dict(
            mr_id=row["mr_id"],
            source=row["commit_id"],
            key=row["block_key"],
            section_id=content["section_id"],
            author=row["author"],
        )
        sources[(row["mr_id"], row["commit_id"])] = base
        events.append(
            dict(
                base,
                action="submit",
                old_hash=row["old_hash"],
                actor=row["author"],
                at=row["created_at"],
                before=json.loads(row["old_content_json"] or "{}").get("text", ""),
                text=content["text"],
            )
        )
        if row["main_new"]:
            events.append(
                dict(
                    base,
                    action="merge",
                    actor=row["integrator"],
                    at=row["merged_at"],
                    version=row["merged_commit_id"],
                    before=json.loads(row["main_old"] or "{}").get("text", ""),
                    text=json.loads(row["main_new"])["text"],
                )
            )
    for row in db.execute("""
        SELECT r.mr_id, r.source_commit_id, r.reviewer AS actor, r.verdict, r.created_at AS at,
               GROUP_CONCAT(c.body, char(10)) AS reason, 'review' AS action
        FROM reviews r LEFT JOIN review_comments c ON c.review_id=r.id GROUP BY r.id
        UNION ALL SELECT mr_id,source_commit_id,actor,NULL,created_at,reason,'comment'
        FROM writing_comments"""):
        base = sources.get((row["mr_id"], row["source_commit_id"]))
        if base:
            events.append(
                dict(
                    base,
                    action=row["action"],
                    actor=row["actor"],
                    at=row["at"],
                    verdict=row["verdict"],
                    reason=row["reason"],
                )
            )
    # Local SQLite timestamps have second precision. Keep a merge after its decisions.
    return sorted(
        events, key=lambda e: (e["at"], e.get("version", e["source"]), e["action"] == "merge")
    )


def _workspace(db):
    with _write(db):
        main = _ensure_main(db)
        head = main["head_commit_id"]
        snapshot = _snapshot(_commit(db, head))
        blocks = [
            {"key": key, "hash": unit["hash"], "content": unit["content"]}
            for key, unit in snapshot.items()
            if key.startswith("block:")
        ]
        blocks.sort(key=lambda b: (b["content"].get("ord", 0), int(b["key"].split(":")[1])))
        sections = local_sections(db)
        reviews = [
            dict(r)
            for r in db.execute(
                "SELECT m.id, m.title, m.status, m.author, m.merged_commit_id, "
                "(SELECT s.block_key FROM writing_submissions s WHERE s.mr_id=m.id LIMIT 1) AS block_key "
                "FROM merge_requests m WHERE m.target_branch_id=? ORDER BY m.id DESC",
                (main["id"],),
            )
        ]
        result = dict(
            _project(db),
            main_id=main["id"],
            head=head,
            blocks=blocks,
            sections=sections,
            reviews=reviews,
            timeline=_timeline(db),
        )
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


def _rename(db):
    data = _json_body()
    title = _text(data, "title")
    with _write(db, immediate=True):
        project = _project(db, data)
        if project["title"] != data.get("old_title"):
            raise ApiError(409, "项目名已更改，请刷新")
        db.execute("UPDATE workspace_info SET title=? WHERE id=1", (title,))
    return jsonify(title=title)


def _new_branch(db, head, title, author):
    cur = db.execute(
        "INSERT INTO branches(name, kind, owner, purpose, base_commit_id, head_commit_id, "
        "created_at) VALUES (?, 'section', ?, ?, ?, ?, ?)",
        ("writing/" + uuid.uuid4().hex, author, title, head, head, _now()),
    )
    record_audit(
        db,
        author,
        "branch.create",
        "branch",
        cur.lastrowid,
        {"purpose": title, "base_commit_id": head},
    )
    return _branch(db, cur.lastrowid)


def _source(db, data, main, title, author, key):
    if data.get("mr_id") is None:
        return _new_branch(db, main["head_commit_id"], title, author), None
    mr = _mr(db, _integer(data["mr_id"], "mr_id", 1))
    own = db.execute(
        "SELECT 1 FROM writing_submissions WHERE mr_id=? AND block_key=?", (mr["id"], key)
    ).fetchone()
    if (
        not own
        or mr["status"] not in MR_OPEN_STATES
        or mr["author"] != author
        or mr["target_branch_id"] != main["id"]
    ):
        raise ApiError(409, "原审稿单已关闭或署名、段落不匹配，请保留草稿后核对")
    return _branch(db, mr["source_branch_id"]), mr


def _submit_block(db, data):
    """Always use the reviewed chapter and revision. Never replace the entire live project."""
    author = _text(data, "author")
    text = _text(data, "text")
    sid = _integer(data.get("section_id"), "section_id", 1)
    main, current, _ = _check_live_projection(db)
    section = current.get("structure:%d" % sid)
    if not section or data.get("section_title") != section["content"]["title"]:
        raise ApiError(409, "章节已删除或更名，请对照最新目录")
    title = "修订 · " + section["content"]["title"]
    # Two concurrent first drafts for one chapter must conflict on the same unit.
    key = data.get("block_key")
    if key is None:
        if any(
            k.startswith("block:") and u["content"].get("section_id") == sid
            for k, u in current.items()
        ):
            raise ApiError(409, "本章已有正文，请先与团队稿对照")
        key = "block:%d" % (1000000000 + sid)
    elif not isinstance(key, str) or not re.fullmatch(r"block:[1-9][0-9]{0,17}", key):
        raise ApiError(400, "正文编号不合法")
    elif data.get("old_hash") is None:
        raise ApiError(409, "缺少正文版本，请刷新")
    branch, mr = _source(db, data, main, title, author, key)
    head = branch["head_commit_id"]
    snapshot = _snapshot(_commit(db, head))
    old = snapshot.get(key)
    if (
        "old_hash" not in data
        or (old or {}).get("hash") != data["old_hash"]
        or (old and old["content"].get("section_id") != sid)
        or (not old and data.get("block_key") is not None)
    ):
        raise ApiError(409, "本段已有更新，请保留本地草稿，刷新后对照")
    content = dict(old["content"]) if old else {"section_id": sid, "ord": 0}
    content.update(text=text, proofs=data.get("proofs"))
    unit = _unit("block", content)
    check_proofs({**current, key: unit}, [key])
    if old == unit or current.get(key) == unit:
        raise ApiError(400, "正文与引用没有变化")
    snapshot[key] = unit
    change = {"unit_key": key, "unit_type": "block", "old_unit": old or MISSING, "new_unit": unit}
    commit_id = _insert_commit(db, branch["id"], author, title, head, snapshot, [change])
    db.execute("UPDATE branches SET head_commit_id=? WHERE id=?", (commit_id, branch["id"]))
    _mark_head_changed(db, branch["id"])
    record_audit(
        db,
        author,
        "commit.create",
        "commit",
        commit_id,
        {"branch_id": branch["id"], "changes": [key]},
    )
    if mr is None:
        cur = db.execute(
            "INSERT INTO merge_requests(source_branch_id, target_branch_id, author, title, "
            "status, required_approvals, created_at) VALUES (?,?,?,?, 'open', 1, ?)",
            (branch["id"], main["id"], author, title, _now()),
        )
        mr_id = cur.lastrowid
    else:
        mr_id = mr["id"]
    request = _mr(db, mr_id)
    _save_preview(db, request, _compute_preview(db, request))
    action = "merge_request.create" if mr is None else "merge_request.resubmit"
    record_audit(
        db,
        author,
        action,
        "merge_request",
        mr_id,
        {"source_branch_id": branch["id"], "source_commit_id": commit_id},
    )
    return mr_id, commit_id, key


def _submit(db):
    data = _json_body()
    request_id = _text(data, "request_id")
    fingerprint = _hash(data)
    with _write(db, immediate=True):
        _project(db, data)
        saved = db.execute(
            "SELECT * FROM writing_submissions WHERE request_id=?", (request_id,)
        ).fetchone()
        if saved is not None:
            if saved["fingerprint"] != fingerprint:
                raise ApiError(409, "请求编号已用于另一份草稿，请核对送审记录")
            return jsonify(mr_id=saved["mr_id"], commit_id=saved["commit_id"], replay=True)
        mr_id, commit_id, key = _submit_block(db, data)
        db.execute(
            "INSERT INTO writing_submissions VALUES (?, ?, ?, ?, ?)",
            (request_id, fingerprint, mr_id, commit_id, key),
        )
    return jsonify(mr_id=mr_id, commit_id=commit_id, replay=False), 201


def _manuscript(db, commit_id):
    """Export a particular main commit, including citations from that same snapshot."""
    main = _ensure_main(db)
    commit = _commit(db, commit_id)
    if commit["branch_id"] != main["id"]:
        raise ApiError(409, "只能导出主干版本，审稿中的改动不会进入正文")
    snapshot = _snapshot(commit)
    sections = _desired_structures(snapshot)
    blocks = _desired_blocks(snapshot)
    check_proofs(snapshot, snapshot)
    if any(sid not in sections for sid, _, _ in blocks.values()):
        raise ApiError(409, "有正文缺少章节，请核对归属")
    if not any(text.strip() for _, _, text in blocks.values()):
        raise ApiError(409, "这个版本还没有正文")
    lines = ["# 综述正文 · 主干 #%d" % commit_id, ""]
    cited = set()
    nodes = [
        dict(snapshot["structure:%d" % sid]["content"], id=sid)
        for sid in sorted(sections, key=lambda k: (sections[k][2], k))
    ]
    for sid, heading in document_heads(
        nodes, {s for s, _, text in blocks.values() if text.strip()}
    ):
        rows = sorted(
            (order, bid, text)
            for bid, (section, order, text) in blocks.items()
            if section == sid and text.strip()
        )
        if heading:
            lines.extend([heading, ""])
        for _, bid, text in rows:
            lines.extend([text, ""])
            cited.update(snapshot["block:%d" % bid]["content"].get("proofs", {}))
    if cited:
        cards = _desired_cards(snapshot)
        lines.extend(["## 引用原文", ""])
        for cid in sorted(cited, key=int):
            card, _ = cards[int(cid)]
            lines.extend(["- [证据 #%s] 文献 #%s · %s" % (cid, card["paper_id"], card["excerpt"])])
    return Response(
        "\n".join(lines) + "\n",
        content_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="reviewgit-main-%d.md"' % commit_id},
    )


def register_writing(app, get_db):
    for path, method, view in (
        ("/api/workspace", "GET", _workspace),
        ("/api/workspace", "PUT", _rename),
        ("/api/writing/submit", "POST", _submit),
        ("/api/writing/comment", "POST", _comment),
        ("/api/export/manuscript/<int:commit_id>.md", "GET", _manuscript),
    ):
        app.add_url_rule(path, "writing" + view.__name__, _api_view(get_db, view), methods=[method])
