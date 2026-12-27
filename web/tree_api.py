"""Loopback-only private writing workspace. No private text in the team journal."""
from flask import jsonify, request

from collaboration import ApiError, _api_view, _json_body
from team_api import binding, connection, local_only
import tree_ai
import tree_store


def _scope(db):
    local_only()
    if not request.is_json or request.content_length is None or request.content_length > 5 * 1024**2:
        raise ApiError(400, "请使用本机工作台发送 JSON，大小不超过 5 MiB")
    data = _json_body()
    project_id, author = data.get("project_id"), data.get("author")
    if not isinstance(author, str) or not author.strip() or len(author) > 80:
        raise ApiError(400, "请先设置署名（1 至 80 字）")
    if data.get("binding") is not None:
        row = connection(db)
        if (not row or binding(row) != data["binding"] or author != row["member"]
                or row["journal"]["start"]["project_id"] != project_id):
            raise ApiError(409, "团队或成员已变更，请重新打开项目树")
    elif db.execute("SELECT project_id FROM workspace_info WHERE id=1").fetchone()[0] != project_id:
        raise ApiError(409, "项目已切换，请先保留草稿再重新打开")
    return project_id, author, data


def register_tree(app, get_db, path):
    @app.after_request
    def private_headers(response):
        if request.path.startswith("/api/tree/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def tree_list(db):
        project_id, author, _ = _scope(db)
        return jsonify(drafts=tree_store.list_drafts(path(), project_id, author),
                       configured=tree_ai.configured())

    def tree_save(db):
        project_id, author, data = _scope(db)
        return jsonify(draft=tree_store.save_draft(path(), project_id, author, data.get("draft")))

    def tree_ask(db):
        _, _, data = _scope(db)
        try:
            return jsonify(tree_ai.ask(data.get("request")))
        except ValueError as exc:
            raise ApiError(400, str(exc)) from exc

    for name, handler in (("list", tree_list), ("save", tree_save), ("ask", tree_ask)):
        app.add_url_rule("/api/tree/" + name, "tree_" + name, _api_view(get_db, handler),
                         methods=["POST"])
