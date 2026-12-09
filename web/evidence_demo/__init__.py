"""Public evidence-chain walkthrough served from the main ReviewGit app."""

from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlsplit

from flask import Blueprint, abort, jsonify, request, send_file, send_from_directory

from .fixtures import CANDIDATES, CLAIMS, PAPERS, PDFS, REPORTS


ROLES = {"author": "章节成员", "reviewer": "审核人", "owner": "负责人"}
TITLES = {item["id"]: item["title"] for item in CLAIMS}
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
FAILED_FIRST = "retention"
ASSET_DIR = Path(__file__).with_name("static")
PUBLIC_ASSETS = {
    "app.mjs", "candidate_groups.mjs", "style.css",
    "vendor/pdf.min.mjs", "vendor/pdf.worker.min.mjs", "vendor/LICENSE",
}


def _initial():
    return {"status": "editing", "revision": 0, "bindings": {}, "itemReviews": {},
            "log": [], "versions": [], "gaps": {},
            "papers": {paper["id"]: {"status": "idle", "attempts": 0} for paper in PAPERS}}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _log(state, role, label, detail=""):
    state["log"].insert(0, {"actor": ROLES[role], "label": label, "detail": detail, "time": _now()})


def _cards(state, paper_id):
    return CANDIDATES[paper_id] if state["papers"][paper_id]["status"] == "complete" else ()


def _coverage(state):
    result = {}
    for report in REPORTS:
        key = report["id"]
        cards = _cards(state, key)
        bound = set(state["bindings"].get(key, []))
        reviewed = state["itemReviews"].get(key, {})
        rows = []
        for identifier, kind, label, terms in report["checks"]:
            full = [card["id"] for card in cards if all(term in card["quote"] for term in terms)]
            partial = [card["id"] for card in cards if card["id"] not in full
                       and any(term in card["quote"] for term in terms)]
            supporting = [card_id for card_id in full if card_id in bound]
            status = "missing"
            if supporting:
                status = "verified" if reviewed.get(identifier) == supporting else "pending"
            rows.append({"id": identifier, "kind": kind, "label": label, "status": status,
                         "bound": supporting, "options": full, "supports": full,
                         "partialSupport": partial})
        result[key] = rows
    return result


def _view(state):
    checks = _coverage(state)
    missing = [key for key, rows in checks.items()
               if key in state["gaps"] or any(row["status"] == "missing" for row in rows)]
    cards = [card for paper in PAPERS for card in _cards(state, paper["id"])]
    jobs = [dict(state["papers"][paper["id"]], id=paper["id"], title=paper["title"],
                 count=len(_cards(state, paper["id"]))) for paper in PAPERS]
    return {
        "state": dict(state, checks=checks, missing=missing),
        "sample": {"claims": CLAIMS, "papers": PAPERS, "cards": cards},
        "modelState": {"papers": jobs, "provider": "本地合成演示"},
    }


def _require_complete(state):
    checks = _coverage(state)
    for key, rows in checks.items():
        missing = [row["label"] for row in rows if row["status"] == "missing"]
        if missing:
            abort(422, f'{TITLES[key]}缺证：{"、".join(missing)}')
    if state["gaps"] or any(row["status"] != "verified" for rows in checks.values() for row in rows):
        abort(422, "全部证据项经审核人逐项核验后才能通过。")
    return checks


def _extract(state, paper_id):
    jobs = state["papers"]
    if paper_id:
        if jobs.get(paper_id, {}).get("status") != "failed":
            abort(422, "只有失败的报告可以单篇重试。")
        targets = [paper_id]
    else:
        targets = [key for key, job in jobs.items() if job["status"] == "idle"]
    for key in targets:
        job = jobs[key]
        job["attempts"] += 1
        failed = key == FAILED_FIRST and job["attempts"] == 1
        job["status"] = "failed" if failed else "complete"
        job["error"] = "模拟单篇提取失败，可单独重试。" if failed else ""
    if targets:
        _log(state, "author", "本地提取", "单篇重试" if paper_id else f"处理 {len(targets)} 篇合成报告")


def _edit(state, body):
    key, card_id = body.get("claim"), body.get("card")
    if key not in TITLES or card_id not in {card["id"] for card in _cards(state, key)}:
        abort(422, "此候选证据不属于该论断。")
    bound = state["bindings"].setdefault(key, [])
    if card_id in bound:
        bound.remove(card_id)
    else:
        bound.append(card_id)
    reviews = state["itemReviews"].get(key, {})
    state["itemReviews"][key] = {
        row["id"]: row["bound"] for row in _coverage(state)[key] if reviews.get(row["id"]) == row["bound"]
    }
    _log(state, "author", "更新证据绑定", TITLES[key])


def _verify(state, body):
    key, identifier = body.get("claim"), body.get("item")
    rows = _coverage(state).get(key, [])
    match = next((row for row in rows if row["id"] == identifier and row["bound"]), None)
    if not match:
        abort(422, "这项检查需要先绑定相应的原文证据。")
    state["itemReviews"].setdefault(key, {})[identifier] = match["bound"]
    if all(row["status"] == "verified" or row is match for row in rows):
        state["gaps"].pop(key, None)
    _log(state, "reviewer", "逐项核对 PDF 原文", f'{TITLES[key]} · {match["label"]}')


def _flag(state, body):
    key, note = body.get("claim"), body.get("note", "")
    if key not in TITLES or not note or not note.strip() or len(note) > 300:
        abort(422, "请写清楚这条论断缺少的证据。")
    state["gaps"][key] = note.strip()
    state["itemReviews"].pop(key, None)
    _log(state, "reviewer", "标记证据不足", TITLES[key])


def _advance(state, body):
    role, action = body.get("role"), body.get("action")
    step = (role, action)
    status = state["status"]
    if step == ("author", "extract") and status in {"editing", "returned"}:
        _extract(state, body.get("paper"))
    elif step == ("author", "bind") and status in {"editing", "returned"}:
        _edit(state, body)
    elif step == ("author", "submit") and status in {"editing", "returned"}:
        state["status"] = "submitted"
        _log(state, role, "提交整批审核")
    elif step == ("reviewer", "verify") and status == "submitted":
        _verify(state, body)
    elif step == ("reviewer", "flag") and status == "submitted":
        _flag(state, body)
    elif step == ("reviewer", "return") and status == "submitted":
        state["status"] = "returned"
        _log(state, role, "整批退回")
    elif step == ("reviewer", "approve") and status == "submitted":
        _require_complete(state)
        state["status"] = "approved"
        _log(state, role, "整批审核通过")
    elif step == ("owner", "merge") and status == "approved":
        coverage = _require_complete(state)
        number = len(state["versions"]) + 1
        state["versions"].append({"number": number, "bindings": {
            key: list(values) for key, values in state["bindings"].items()
        }, "checks": coverage, "merged": _now()})
        state["status"] = "merged"
        _log(state, role, f"合并 v{number}")
    elif step == ("author", "revise") and status == "merged":
        state["status"] = "editing"
        state["itemReviews"] = {}
        _log(state, role, "建立下一轮修订")
    else:
        abort(422, "当前演示身份或流程状态不能执行此操作。")


def build_blueprint(get_db):
    """Store the demo in its own table within the configured ReviewGit database."""
    bp = Blueprint("evidence_demo", __name__, url_prefix="/demo")

    @bp.route("/")
    def index():
        return send_from_directory(ASSET_DIR, "index.html")

    @bp.route("/assets/<path:name>")
    def asset(name):
        if name not in PUBLIC_ASSETS:
            abort(404)
        return send_from_directory(ASSET_DIR, name)

    @bp.route("/pdf/<paper_id>.pdf")
    def pdf(paper_id):
        if paper_id not in PDFS:
            abort(404)
        return send_file(BytesIO(PDFS[paper_id]), mimetype="application/pdf",
                         download_name=f"{paper_id}.pdf")

    @bp.errorhandler(409)
    @bp.errorhandler(422)
    def action_error(error):
        return jsonify(error=error.description), error.code

    @bp.route("/state", methods=["GET", "POST"])
    def demo_state():
        if (request.remote_addr not in LOOPBACK
                or urlsplit(request.host_url).hostname not in LOOPBACK):
            abort(403)
        db = get_db()
        if request.method == "POST":
            if request.headers.get("Origin") != request.host_url.rstrip("/"):
                abort(403)
            response = _update(db)
        else:
            response = jsonify(_view(_read(db)))
        response.headers["Cache-Control"] = "no-store"
        return response

    return bp


def _read(db):
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'evidence_demo' AND type = 'table'").fetchone()
    row = db.execute("SELECT body FROM evidence_demo WHERE id = 1").fetchone() if exists else None
    return json.loads(row[0]) if row else _initial()


def _update(db):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or any(body.get(field) is not None and not isinstance(body[field], str)
                                        for field in ("role", "action", "claim", "item", "card", "note", "paper")):
        abort(422, "演示操作的数据无效。")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS evidence_demo (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        state = _read(db)
        if body.get("revision") != state["revision"]:
            abort(409, "项目已更新，请重试。")
        _advance(state, body)
        state["revision"] += 1
        db.execute("INSERT OR REPLACE INTO evidence_demo VALUES (1, ?)", (json.dumps(state, ensure_ascii=False),))
    return jsonify(_view(state))
