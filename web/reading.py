"""Read-only Zotero snapshots and a source-bound IMRaD review queue."""

import http.client
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import url2pathname

from flask import Response, current_app, jsonify, request

from collaboration import (
    ApiError,
    _api_view,
    _canon,
    _hash,
    _integer,
    _json_body,
    _now,
    _text,
    _write,
    record_audit,
    version_live_edits,
)
from team_api import local_only
from team_model import require

READING_SCHEMA = """
CREATE TABLE IF NOT EXISTS zotero_sources (
 paper_id INTEGER PRIMARY KEY REFERENCES papers(id),
 item_key TEXT NOT NULL, attachment TEXT, kind TEXT NOT NULL,
 digest TEXT NOT NULL, captured TEXT NOT NULL,
 UNIQUE(item_key, digest)
);
CREATE TABLE IF NOT EXISTS reading_reviews (
 paper_id INTEGER NOT NULL REFERENCES papers(id), slot TEXT NOT NULL,
 content TEXT NOT NULL, revision INTEGER NOT NULL,
 PRIMARY KEY(paper_id,slot)
);
CREATE TABLE IF NOT EXISTS reading_cache (
 digest TEXT PRIMARY KEY, analysis TEXT NOT NULL
);
"""
TEMPLATE = [
    (
        "I",
        "引言",
        "研究问题与已有工作的缺口",
        r"引言|背景|尚未|难以|旨在|introduction|challenge|remains|we aim|gap",
    ),
    (
        "M",
        "方法",
        "研究对象、方法、对照和实验条件",
        r"方法|试样|样本|采用|制备|试验|methods?|prepared|samples?|measured",
    ),
    (
        "R",
        "结果",
        "主要发现、数值、单位及比较对象",
        r"结果|提高|降低|达到|恢复至|results?|increased|decreased|recovered|[0-9]\s*%",
    ),
    (
        "D",
        "讨论",
        "作者的解释、适用范围与局限",
        r"讨论|局限|仅适用|可能|表明|说明|discussion|suggest|limit|therefore|conclusion",
    ),
]
FIGURE = re.compile(
    r"(?im)^[ \t]*(?P<label>(?:fig(?:ure)?\.?|图)\s*[sS]?\d+[a-z]?)\s*[.．:：|—-]?[ \t]*(?P<title>[^\n]{2,})"
)
KEY = re.compile(r"[A-Z0-9]{8}")
MAX_QUOTE = 1800


def _zotero(path, optional=False):
    # Do not follow the file redirect or accept a user-provided host/path.
    adapter = current_app.config.get("ZOTERO_TEST") if current_app.testing else None
    if adapter:
        return adapter(path)
    conn = http.client.HTTPConnection("127.0.0.1", 23119, timeout=6)
    try:
        conn.request("GET", "/api/users/0/" + path, headers={"Zotero-API-Version": "3"})
        response = conn.getresponse()
        if optional and response.status in (404, 204):
            return {}
        if response.status == 403:
            raise ApiError(403, "请在 Zotero 的设置 → 高级中允许本机应用通信。")
        if response.status != 200:
            raise ApiError(502, "Zotero 未返回所选条目，请重新选择。")
        raw = response.read(8_000_001)
        require(len(raw) <= 8_000_000, "单次读取超过 8 MB，请改选其他附件。", 413)
        if path.endswith("/file/view/url"):
            return raw.decode("utf-8").strip()
        return json.loads(raw)
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise ApiError(503, "未连接 Zotero。请在这台电脑打开 Zotero 并允许本机应用通信。") from exc
    finally:
        conn.close()


def _pdf(db, pid):
    """Read only an explicitly opened, unchanged, Zotero-managed attachment."""
    local_only()
    require(request.headers.get("X-ReviewGit-Preview") == "1", "请从原文核验打开预览", 403)
    row = db.execute("SELECT * FROM zotero_sources WHERE paper_id=?", (pid,)).fetchone()
    require(row and KEY.fullmatch(row["attachment"] or ""), "该文献没有 PDF 附件", 404)
    key = row["attachment"]
    current = _snapshot_item(row["item_key"], key)
    require(_hash(current) == row["digest"], "Zotero 中的条目已变化，请重新选用并核对版本")
    # No browser-supplied paths, HTTP redirects, linked files or network shares.
    path = _zotero("items/" + key + "/file/view/url")
    error = "无法预览此附件，请在 Zotero 中查看原图。"
    try:
        url = urlsplit(path)
        require(url.scheme == "file" and not url.netloc, error, 422)
        raw = url2pathname(url.path)
        require(not raw.replace(chr(92), "/").startswith("//"), error, 422)
        file = Path(raw)
        require(
            file.is_absolute()
            and file.suffix.lower() == ".pdf"
            and file.parent.name == key
            and file.parent.parent.name == "storage"
            and file.resolve(strict=True) == file
            and file.is_file(),
            error,
            422,
        )
        limit = 48 * 1024 * 1024
        with file.open("rb") as stream:
            content = stream.read(limit + 1)
        require(len(content) <= limit and content.startswith(b"%PDF-"), error, 422)
    except (OSError, ValueError, RuntimeError) as exc:
        raise ApiError(422, error) from exc
    return Response(
        content,
        mimetype="application/pdf",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment; filename=paper.pdf",
        },
    )


def _meta(record):
    data = record["data"]
    names = [
        " ".join(filter(None, [a.get("firstName"), a.get("lastName")])) or a.get("name", "")
        for a in data.get("creators", [])
        if a.get("creatorType") in ("author", "editor")
    ]
    year = re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)", data.get("date", ""))
    return dict(
        key=record["key"],
        title=data.get("title", "").strip(),
        authors=", ".join(names),
        year=year[0] if year else "",
        doi=data.get("DOI", "").strip(),
        abstract=data.get("abstractNote", "").strip(),
    )


def _browse(db):
    local_only()
    start = request.args.get("start", 0, type=int)
    require(0 <= start <= 1000000, "页码无效", 400)
    params = dict(
        start=start,
        limit=20,
        sort="dateModified",
        direction="desc",
        itemType="-attachment || note || annotation",
    )
    query = request.args.get("q", "").strip()
    if query:
        params["q"] = query[:180]
    collection = request.args.get("collection", "")
    require(not collection or KEY.fullmatch(collection), "目录无效", 400)
    prefix = "collections/" + collection + "/" if collection else ""
    rows = _zotero(prefix + "items/top?" + urlencode(params))
    existing = {row[0] for row in db.execute("SELECT item_key FROM zotero_sources")}
    items = []
    for row in rows:
        item = _meta(row)
        if (
            item["title"]
            and KEY.fullmatch(item["key"])
            and row["data"].get("itemType") not in ("note", "annotation", "attachment")
        ):
            del item["abstract"]
            items.append(dict(item, used=item["key"] in existing))
    return jsonify(items=items, more=len(rows) == 20, start=start)


def _collections(_db):
    local_only()
    rows = _zotero("collections?limit=100&sort=title")
    return jsonify([dict(key=row["key"], name=row["data"]["name"]) for row in rows])


def _snapshot_item(key, attachment):
    require(isinstance(key, str) and KEY.fullmatch(key), "文献编号无效", 400)
    item = _meta(_zotero("items/" + key))
    require(key == item["key"] and item["title"], "条目已变化，请重新选择")
    children = _zotero("items/" + key + "/children?limit=100")
    files = [
        c["key"]
        for c in children
        if c["data"].get("itemType") == "attachment"
        and c["data"].get("contentType") == "application/pdf"
        and KEY.fullmatch(c["key"])
    ]
    if attachment:
        require(attachment in files, "附件与文献不匹配", 400)
        files = [attachment]
    item.update(attachment=files[0] if files else None, kind="摘要", full_text=None)
    for file_key in files:
        index = _zotero("items/" + file_key + "/fulltext", True)
        content = index.get("content", "").strip()
        if content:
            partial = (index.get("indexedPages") or 0) < (index.get("totalPages") or 0)
            item.update(
                attachment=file_key, full_text=content, kind="部分索引" if partial else "全文索引"
            )
            break
    require(
        item["full_text"] or item["abstract"],
        "未读到摘要或 PDF 索引。请先在 Zotero 建立索引。",
        422,
    )
    return item


def _select(db):
    local_only()
    data = _json_body()
    item = _snapshot_item(data.get("key"), data.get("attachment"))
    digest = _hash(item)
    with _write(db, immediate=True):
        prev = db.execute(
            "SELECT paper_id FROM zotero_sources WHERE item_key=? AND digest=?",
            (item["key"], digest),
        ).fetchone()
        if prev:
            return jsonify(id=prev["paper_id"], reused=True)
        # Changed files become a new revision. Never retarget old approved quotes.
        pid = db.execute(
            "INSERT INTO papers(title,authors,year,doi,abstract,full_text) VALUES "
            "(:title,:authors,:year,:doi,:abstract,:full_text)",
            item,
        ).lastrowid
        db.execute(
            "INSERT INTO zotero_sources VALUES(?,?,?,?,?,?)",
            (pid, item["key"], item["attachment"], item["kind"], digest, _now()),
        )
    return jsonify(id=pid, reused=False)


def _slots(text):
    lines = [
        m.group().strip()
        for m in re.finditer(r"[^\n。！？!?]+[。！？!?]?", text)
        if m.group().strip() and not FIGURE.match(m.group())
    ]
    # Prefer a sentence immediately under a recognized heading. Keywords alone
    # are a fallback for abstracts or indexes that lost heading layout.
    headers = {
        "I": "引言|前言|introduction|background",
        "M": "方法|材料与方法|实验部分|methods?|materials and methods|experimental",
        "R": "结果|实验结果|results?|results and discussion",
        "D": "讨论|结论|discussion|conclusions?",
    }
    starts = {}
    for i, line in enumerate(lines[:-1]):
        title = re.sub(r"^[0-9.\s]+", "", line).strip(" :：.")
        for code, regex in headers.items():
            if re.fullmatch(regex, title, re.I) and len(lines[i + 1]) > 12:
                starts.setdefault(code, lines[i + 1])
    for code, name, goal, pattern in TEMPLATE:
        candidates = (
            [starts[code]] if code in starts else [l for l in lines if re.search(pattern, l, re.I)]
        )
        # Ignore a bare section heading when a better match exists.
        quote = next(
            (
                l
                for l in candidates
                if len(l) > 12
                and not re.fullmatch(
                    r"[\d.\s]*(?:introduction|materials and methods|results and discussion|discussion)",
                    l,
                    re.I,
                )
            ),
            "",
        )
        yield dict(slot=code, name=name, goal=goal, quote=quote[:MAX_QUOTE])
    figures = list(FIGURE.finditer(text))
    for i, m in enumerate(figures):
        yield dict(
            slot="F" + str(i),
            name=m["label"].strip(),
            goal="图号、分图说明、图注与支持的结论",
            quote=m.group().strip()[:MAX_QUOTE],
        )
    if not figures:
        yield dict(slot="F0", name="图与图注", goal="检查原图，选取图注原句", quote="")


def _paper(db, pid):
    row = db.execute("SELECT * FROM papers WHERE id=?", (pid,)).fetchone()
    if not row:
        raise ApiError(404, "未找到文献")
    return row["full_text"] or row["abstract"] or ""


def _info(db, pid):
    source = _paper(db, pid)
    saved = {
        r["slot"]: r for r in db.execute("SELECT * FROM reading_reviews WHERE paper_id=?", (pid,))
    }
    rows = []
    for item in _slots(source):
        row = saved.get(item["slot"])
        item.update(revision=0, notes=[], claim="", card_id=None, engine="")
        if row:
            item.update(json.loads(row["content"]), revision=row["revision"])
        rows.append(item)
    return rows


def _get(db, pid):
    local_only()
    return jsonify(rows=_info(db, pid), dsh=bool(_bridge_key()))


def _bridge_key():
    token = os.getenv("REVIEWGIT_DSH_BRIDGE_KEY", "")
    return token if len(token) >= 24 and token.isascii() and token.isalnum() else ""


def _analysis(prompt):
    token = _bridge_key()
    require(token, "尚未配置 DSH 分析连接，可直接核对原文。", 503)
    conn = http.client.HTTPConnection("127.0.0.1", 23121, timeout=55)
    try:
        conn.request(
            "POST",
            "/analyze",
            _canon(prompt).encode(),
            {"Content-Type": "application/json", "Authorization": "Bearer " + token},
        )
        res = conn.getresponse()
        require(res.status == 200, "DSH 未完成分析，请检查插件与模型配置。", 502)
        value = json.loads(res.read(16384))
        require(isinstance(value, dict), "模型响应格式不正确", 502)
        return _text(value, "analysis")[:2000]
    except (ValueError, OSError, http.client.HTTPException) as exc:
        raise ApiError(503, "未连接到本机 DSH 插件。已保留原文，可手动核验。") from exc
    finally:
        conn.close()


def _store(db, pid, item, data):
    rev = item["revision"]
    if not rev:
        db.execute("INSERT INTO reading_reviews VALUES(?,?,?,1)", (pid, item["slot"], _canon(data)))
    else:
        cursor = db.execute(
            "UPDATE reading_reviews SET content=?, revision=revision+1 "
            "WHERE paper_id=? AND slot=? AND revision=?",
            (_canon(data), pid, item["slot"], rev),
        )
        require(cursor.rowcount == 1, "该分析已更新，请刷新")


def _update(db, pid):
    local_only()
    body = _json_body()
    op = body.get("action")
    actor = _text(body, "actor")
    item = next((r for r in _info(db, pid) if r["slot"] == body.get("slot")), None)
    require(
        item and _integer(body.get("revision"), "revision") == item["revision"],
        "分析已有变化，请刷新后重新核对",
    )
    quote = _text(body, "quote")
    require(
        len(quote) <= MAX_QUOTE and quote in _paper(db, pid),
        "请从论文中选择不超过 1800 字的连续原文",
        400,
    )
    saved = {k: item[k] for k in ("notes", "card_id", "quote", "claim", "engine")}
    cached = None
    if op == "analyze":
        # Only one bounded passage goes to the local plugin. The model cannot
        # provide a citation, change the quote or approve anything.
        payload = dict(
            field=item["name"],
            goal=item["goal"],
            quote=quote,
            feedback=(body.get("note") or "")[:400] if isinstance(body.get("note"), str) else "",
        )
        cache_id = _hash([pid, "imrad-1", item["slot"], payload])
        cached = db.execute(
            "SELECT analysis FROM reading_cache WHERE digest=?", (cache_id,)
        ).fetchone()
        answer = cached[0] if cached else _analysis(payload)
        if (quote, answer) != (item["quote"], item["claim"]):
            saved["card_id"] = None
        saved.update(quote=quote, claim=answer, engine="DSH")
    elif op == "suggest":
        note = _text(body, "note")
        require(len(note) <= 1000, "建议不能超过 1000 字", 400)
        saved["notes"] = [*item["notes"], dict(actor=actor, at=_now(), text=note)]
        if quote != item["quote"]:
            saved.update(quote=quote, claim="", engine="", card_id=None)
    elif op == "approve":
        require(body.get("checked") is True, "请先勾选已对照原文", 400)
        claim = _text(body, "claim")
        require(len(claim) <= 2000, "分析不能超过 2000 字", 400)
        if claim != item["claim"] or quote != item["quote"]:
            saved["engine"] = "人工"
        saved.update(quote=quote, claim=claim)
    else:
        raise ApiError(400, "未知的核验操作")

    def commit():
        fresh = next((r for r in _info(db, pid) if r["slot"] == item["slot"]), None)
        require(fresh == item and quote in _paper(db, pid), "分析已有变化，请刷新后重新核对")
        if op == "analyze" and not cached:
            db.execute("INSERT OR IGNORE INTO reading_cache VALUES(?,?)", (cache_id, answer))
        if op == "approve":
            existing = db.execute(
                "SELECT * FROM cards WHERE id=? AND paper_id=?", (item["card_id"], pid)
            ).fetchone()
            if not existing or (existing["excerpt"], existing["claim"], existing["status"]) != (
                quote,
                claim,
                "verified",
            ):
                # Insert a new verified source, preserving links in earlier manuscripts.
                cid = db.execute(
                    "INSERT INTO cards(paper_id,field,claim,excerpt,status,"
                    "evidence_type,field_values_json,confidence) VALUES(?,?,?,?,'verified',?,?,?)",
                    (
                        pid,
                        item["name"],
                        claim,
                        quote,
                        "figure" if item["slot"].startswith("F") else "claim",
                        _canon({"IMRaD": item["slot"], "复核人": actor}),
                        None,
                    ),
                ).lastrowid
                saved["card_id"] = cid
                record_audit(
                    db, actor, "reading.approve", "card", cid, {"paper": pid, "slot": item["slot"]}
                )
        _store(db, pid, item, saved)
        return jsonify(ok=True, card_id=saved["card_id"], cached=bool(op == "analyze" and cached))

    # Never hold a SQLite write lock during a DSH round trip.
    return version_live_edits(lambda: db)(commit)()


def register_reading(app, get_db):
    for route, method, view in (
        ("/api/zotero/collections", "GET", _collections),
        ("/api/zotero/items", "GET", _browse),
        ("/api/zotero/select", "POST", _select),
        ("/api/reading/<int:pid>", "GET", _get),
        ("/api/reading/<int:pid>/pdf", "GET", _pdf),
        ("/api/reading/<int:pid>", "POST", _update),
    ):
        app.add_url_rule(
            route, "reading" + view.__name__, _api_view(get_db, view), methods=[method]
        )
