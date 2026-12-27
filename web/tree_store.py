"""Private project-tree drafts on the local machine, outside workspace exports.

A byline partitions records on this trusted local instance. It is not authentication.
No model calls, team events or writes to the manuscript occur in this module.
"""

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from collaboration import ApiError


_SCHEMA = """
CREATE TABLE IF NOT EXISTS drafts (
    project_id TEXT NOT NULL,
    author TEXT NOT NULL,
    draft_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    document TEXT NOT NULL,
    PRIMARY KEY (project_id, author, draft_id)
)
"""
_ANCHOR = ("section_id", "block_key", "old_hash", "base", "start", "end", "original", "parent_id")
_ID = re.compile(r"[A-Za-z0-9_:.\-]{1,160}")


def _string(value, limit):
    return isinstance(value, str) and len(value) <= limit


def _ref(value):
    return (type(value) is int and 0 < value < 2**53) or (
        _string(value, 160) and bool(value.strip())
    )


def _scope(project_id, author):
    for item, limit in ((project_id, 160), (author, 80)):
        if not _string(item, limit) or not item.strip() or "\x00" in item:
            raise ApiError(400, "请确认当前项目和署名")
        try:
            item.encode("utf-8")
        except UnicodeError as exc:
            raise ApiError(400, "项目或署名含无效字符") from exc


@contextmanager
def _connection(db_path):
    # Keep the main SQLite database, backups and team journal free of private text.
    path = Path(str(db_path) + ".tree.sqlite3")
    try:
        if path.is_symlink():
            raise ApiError(409, "草稿库不能使用符号链接")
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        pass
    except OSError as exc:
        raise ApiError(503, "无法创建本机草稿库，请检查目录权限") from exc
    try:
        with closing(sqlite3.connect(path)) as db:
            db.execute(_SCHEMA)
            with db:
                yield db
    except (sqlite3.Error, json.JSONDecodeError) as exc:
        raise ApiError(503, "本机草稿库不可用，请保留当前修改并重试") from exc


def list_drafts(db_path, project_id, author):
    """Return the current local author's drafts, most recently edited first."""
    _scope(project_id, author)
    with _connection(db_path) as db:
        rows = db.execute(
            "SELECT document FROM drafts WHERE project_id=? AND author=? "
            "ORDER BY updated_at DESC, draft_id",
            (project_id, author),
        )
        return [json.loads(row[0]) for row in rows]


def _validate(document):
    if not _ref(document.get("section_id")) or (
        document.get("mr_id") is not None and not _ref(document["mr_id"])
    ):
        raise ApiError(400, "章节或审稿单编号无效")
    parent = document.get("parent_id")
    if parent is not None and (
        not isinstance(parent, str) or not _ID.fullmatch(parent) or parent == document["id"]
    ):
        raise ApiError(400, "上级修改编号无效")
    for field in ("old_hash", "block_key"):
        if document.get(field) is not None and not _string(document[field], 256):
            raise ApiError(400, f"{field} 无效")
    for field, limit in (("title", 500), ("note", 4000), ("template", 500)):
        if not _string(document.get(field, ""), limit):
            raise ApiError(400, f"{field} 格式错误或超过 {limit} 字符")
    if not all(_string(document.get(k), 500_000) for k in ("base", "original", "text")):
        raise ApiError(400, "原文或草稿缺失或过长")

    # JavaScript slice offsets count UTF-16 units, including two per non-BMP glyph.
    # Decode even an empty selection's prefix to reject a caret inside a surrogate pair.
    start, end = document.get("start"), document.get("end")
    try:
        units = document["base"].encode("utf-16-le")
        if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(units) // 2:
            raise ApiError(400, "原文选区越界")
        units[:start * 2].decode("utf-16-le")
        if units[start * 2:end * 2].decode("utf-16-le") != document["original"]:
            raise ApiError(400, "选区与保存的原文不一致")
    except UnicodeError as exc:
        raise ApiError(400, "请重新选择完整的字符") from exc

    messages = document["messages"]
    if not isinstance(messages, list) or any(
        not isinstance(m, dict) or m.get("role") not in ("user", "assistant")
        or not _string(m.get("text", m.get("content")), 32_000)
        for m in messages
    ):
        raise ApiError(400, "对话格式错误或消息过长")


def save_draft(db_path, project_id, author, data):
    """Create at revision 0, or update only the exact revision opened in this window."""
    _scope(project_id, author)
    if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not _ID.fullmatch(data["id"]):
        raise ApiError(400, "草稿编号无效")
    if data.get("project_id", project_id) != project_id or data.get("author", author) != author:
        raise ApiError(409, "该修改不属于当前项目或署名")
    revision = data.get("revision")
    if type(revision) is not int or revision < 0:
        raise ApiError(400, "草稿版本无效")
    key = (project_id, author, data["id"])
    with _connection(db_path) as db:
        # Check and advance the revision within a single writer transaction.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT document FROM drafts WHERE project_id=? AND author=? AND draft_id=?", key
        ).fetchone()
        old = json.loads(row[0]) if row else {}
        if revision != old.get("revision", 0):
            raise ApiError(409, "此草稿已变化。请保留本窗口的修改，另存为新方案。")
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        draft = dict(old, **data)
        draft.update(project_id=project_id, author=author, revision=revision + 1,
                     created_at=old.get("created_at", now), updated_at=now)
        draft.setdefault("messages", [])
        _validate(draft)
        if old and any(draft.get(field) != old.get(field) for field in _ANCHOR):
            raise ApiError(409, "草稿关联的原文已改变，请另建修改方案")
        history = old.get("messages", [])
        if draft["messages"][:len(history)] != history:
            raise ApiError(409, "不能覆盖原有对话，请先加载最新记录")
        try:
            body = json.dumps(draft, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(body.encode("utf-8")) > 4 * 1024 * 1024:
                raise ApiError(413, "本次修改与对话超过 4 MiB，请新建修改方案")
        except (TypeError, ValueError, RecursionError) as exc:
            raise ApiError(400, "草稿必须是有效的 JSON") from exc
        db.execute(
            "INSERT INTO drafts(project_id,author,draft_id,updated_at,document) VALUES(?,?,?,?,?) "
            "ON CONFLICT(project_id,author,draft_id) DO UPDATE SET "
            "updated_at=excluded.updated_at,document=excluded.document",
            (*key, now, body),
        )
    return draft
