"""Local team cache and explicit, user-initiated cross-device commands."""

import json
import re
from urllib.parse import urlsplit

from flask import Response, jsonify, request

from collaboration import _api_view, _canon, _hash, _json_body, _now, _write, ApiError
from team_git import extends, normalize, transfer
from team_model import replay, require, share_preview, string

TEAM_SCHEMA = """
CREATE TABLE IF NOT EXISTS team_cache (
 id INTEGER PRIMARY KEY CHECK(id=1),
 remote TEXT NOT NULL, login TEXT NOT NULL, member TEXT NOT NULL,
 synced TEXT NOT NULL, journal TEXT NOT NULL
);
"""

FIELDS = {
    "submit": "section_id section_title old_hash block_key text mr_id proofs resolved_against",
    "review": "mr_id verdict reason checks signature",
    "comment": "mr_id signature reason",
    "merge": "mr_id signature",
    "section": "title parent_id plan",
    "plan": "id title plan previous old_title",
    "evidence": "title doi field claim excerpt section_ids",
    "tag": "name commit_id",
}


def local_only():
    require(
        urlsplit(request.host_url).hostname in {"localhost", "127.0.0.1", "::1"}
        and request.remote_addr in {"127.0.0.1", "::1"}
        and request.headers.get("Origin", request.host_url.rstrip("/"))
        == request.host_url.rstrip("/")
        and request.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none"),
        "团队操作仅允许在本机工作台发起",
        403,
    )


def connection(db):
    row = db.execute("SELECT * FROM team_cache WHERE id=1").fetchone()
    if not row:
        return None
    try:
        return dict(dict(row), journal=json.loads(row["journal"]))
    except ValueError as exc:
        raise ApiError(409, "团队缓存损坏，请先备份数据库后核对") from exc


def binding(row):
    return _hash([row[k] for k in ("remote", "login", "member")])


def public(row, team, result=None):
    return dict(
        team.view(),
        binding=binding(row),
        linked=True,
        remote=row["remote"],
        login=row["login"],
        member=row["member"],
        synced=row["synced"],
        result=result or {},
    )


def save(db, info, journal):
    with _write(db, immediate=True):
        latest = connection(db)
        if latest:
            require(
                all(latest[k] == info[k] for k in ("remote", "login", "member")),
                "本机已经连接到其他团队或账号，请重新打开工作台",
            )
            extends(latest["journal"], journal)
        info["synced"] = _now()
        db.execute(
            "INSERT OR REPLACE INTO team_cache VALUES(1,?,?,?,?,?)",
            (info["remote"], info["login"], info["member"], info["synced"], _canon(journal)),
        )


def command(data, row):
    cmd = data.get("command")
    if cmd is None:
        return None
    require(isinstance(cmd, dict) and isinstance(cmd.get("data"), dict), "操作格式错误", 400)
    action = string(cmd, "action", 30)
    require(
        action in FIELDS and set(cmd["data"]) <= set(FIELDS[action].split()),
        "不支持的操作或字段",
        400,
    )
    return {
        "project_id": data["project_id"],
        "request_id": string(cmd, "request_id", 32),
        "author": row["member"],
        "account": _hash(row["login"].casefold()),
        "at": _now(),
        "action": action,
        "data": cmd["data"],
    }


def register_team(app, get_db):
    def run(db, info, data, **options):
        factory = app.config.get("TEAM_TEST_TRANSPORT") if app.testing else None
        journal, team, result = transfer(
            info["remote"], info["login"], string(data, "secret", 4096), factory, **options
        )
        save(db, info, journal)
        return jsonify(public(info, team, result))

    def status(db):
        local_only()
        row = connection(db)
        return jsonify(public(row, replay(row["journal"])) if row else {"linked": False})

    def preview(db):
        local_only()
        snapshot = share_preview(db)
        return jsonify(snapshot=snapshot, fingerprint=_hash(snapshot))

    def link(db):
        local_only()
        data = _json_body()
        info = {
            "login": string(data, "login", 128),
            "member": string(data, "member", 80),
            "remote": normalize(string(data, "url", 512)),
        }
        require(not re.search(r"[:\s\x00-\x1f]", info["login"]), "请检查 HTTPS 用户名", 400)
        require(not connection(db), "本机已经连接团队，请从团队同步页进入")
        require(
            data.get("mode") in ("create", "join") and data.get("confirmed") is True,
            "请确认仓库和共享范围",
            400,
        )
        start = None
        rid = string(data, "request_id", 32)
        require(re.fullmatch("[a-f0-9]{32}", rid), "请求编号无效", 400)
        registration = {
            "at": _now(),
            "author": info["member"],
            "account": _hash(info["login"].casefold()),
            "request_id": rid,
        }
        if data["mode"] == "create":
            if data.get("empty") is True:
                snapshot = {"sections": [], "cards": [], "blocks": []}
            else:
                snapshot = share_preview(db)
                require(_hash(snapshot) == data.get("preview_hash"), "共享内容已变化，请重新确认")
            start = dict(snapshot, title=string(data, "title"), version=1, project_id="team-" + rid)
        return run(db, info, data, initial=start, registration=registration)

    def sync(db):
        local_only()
        row = connection(db)
        data = _json_body()
        require(
            row
            and data.get("binding") == binding(row)
            and data.get("project_id") == row["journal"]["start"]["project_id"],
            "项目已切换，请重新打开工作台",
        )
        return run(db, row, data, cache=row["journal"], event=command(data, row))

    def export(db, version):
        local_only()
        row = connection(db)
        require(
            row and request.args.get("project_id") == row["journal"]["start"]["project_id"],
            "团队已切换，请重新打开工作台",
        )
        article = replay(row["journal"], version).article()
        return Response(
            article,
            content_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="team-v{version}.md"'},
        )

    for rule, method, view in (
        ("", "GET", status),
        ("/preview", "GET", preview),
        ("/link", "POST", link),
        ("/sync", "POST", sync),
        ("/export/<int:version>.md", "GET", export),
    ):
        app.add_url_rule(
            "/api/team" + rule, "team_" + view.__name__, _api_view(get_db, view), methods=[method]
        )

    @app.after_request
    def no_cache(response):
        if request.path.startswith("/api/team"):
            response.headers["Cache-Control"] = "no-store"
        return response
