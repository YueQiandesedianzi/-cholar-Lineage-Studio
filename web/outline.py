"""Ordered chapter, subsection and paragraph plans shared by local and team views."""

from collections import defaultdict
import json

from collaboration import ApiError, _canon, _integer, _now, _text, _check_live_projection, editorial

OUTLINE_SCHEMA = """
CREATE TABLE IF NOT EXISTS section_plans (
 section_id INTEGER PRIMARY KEY,
 plan_json TEXT NOT NULL
);
"""


def ordered(rows):
    """Preorder keeps a child next to its parent in the reader and both exports."""
    groups = defaultdict(list)
    for row in rows:
        groups[row.get("parent_id")].append(row)
    result = []

    def visit(parent, level):
        for node in groups[parent]:
            if level > 12:
                raise ApiError(409, "大纲层级过深，请检查章节")
            result.append(dict(node, level=level))
            visit(node["id"], level + 1)

    visit(None, 1)
    if len(result) != len(rows):
        raise ApiError(409, "大纲有循环或父章节缺失，请在维护工具检查")
    return result


def local_sections(db):
    rows = []
    for record in db.execute(
        "SELECT s.*,p.plan_json FROM sections s LEFT JOIN section_plans p "
        "ON p.section_id=s.id ORDER BY s.ord,s.id"
    ):
        row = dict(record)
        value = row.pop("plan_json")
        if value:
            row["plan"] = json.loads(value)
        rows.append(row)
    return ordered(rows)


def _short(data, name, limit):
    value = _text(data, name, required=False) or ""
    if len(value) > limit:
        raise ApiError(400, "大纲字段过长")
    return value


def paragraph(data, author, at, available):
    if not isinstance(data, dict) or data.get("role") not in ("lead", "argument", "closing"):
        raise ApiError(400, "请选择开篇、论证或小结")
    cases = data.get("cases", [])
    if not isinstance(cases, list) or len(cases) > 30:
        raise ApiError(400, "每段最多关联 30 条文献")
    refs = []
    linked = set()
    for entry in cases:
        if not isinstance(entry, dict):
            raise ApiError(400, "案例格式无效")
        cid = _integer(entry.get("source"), "source", 1)
        if cid in linked or cid not in available:
            raise ApiError(409, "请重新选择已确认且不重复的原文")
        linked.add(cid)
        figure = _short(entry, "figure", 80)
        caption = _short(entry, "caption", 900)
        if caption and not figure:
            raise ApiError(400, "有图注时请填写原图编号")
        refs.append(dict(source=cid, figure=figure, caption=caption))
    return dict(
        role=data["role"],
        point=_short(data, "point", 1200),
        bridge=_short(data, "bridge", 800),
        assessment=_short(data, "assessment", 1200),
        cases=refs,
        author=author,
        at=at,
    )


def add_plan(db, sid, data):
    if data.get("plan") is None:
        return
    if not data.get("parent_id"):
        raise ApiError(400, "段落必须属于章节或小节")
    if db.execute("SELECT 1 FROM sections WHERE parent_id=?", (sid,)).fetchone():
        raise ApiError(409, "已有子标题的章节不能转换成段落")
    old = db.execute("SELECT plan_json FROM section_plans WHERE section_id=?", (sid,)).fetchone()
    if (json.loads(old[0]) if old else None) != data.get("previous"):
        raise ApiError(409, "段落计划已更新，请重新打开")
    available = {r[0] for r in db.execute("SELECT id FROM cards WHERE status='verified'")}
    plan = paragraph(data["plan"], _text(data, "actor"), _now(), available)
    if old and editorial({"plan": json.loads(old[0])}) and not editorial({"plan": plan}):
        baseline = _check_live_projection(db)
        if baseline and any(
            k.startswith("block:")
            and v["content"]["section_id"] == sid
            and v["content"].get("proofs") == {}
            for k, v in baseline[1].items()
        ):
            raise ApiError(409, "该段已按开篇或小结合入，请先补引原文并完成审核，再改变段落用途。")
    db.execute("INSERT OR REPLACE INTO section_plans VALUES (?,?)", (sid, _canon(plan)))
    # Removing a planned case must not unbind an existing manuscript citation.
    for case in plan["cases"]:
        db.execute("INSERT OR IGNORE INTO card_sections VALUES (?,?)", (case["source"], sid))


def document_heads(sections, used):
    by_id = {s["id"]: s for s in sections}
    included = set()
    for sid in used:
        while sid is not None and sid not in included:
            included.add(sid)
            sid = by_id[sid].get("parent_id")
    for section in ordered(sections):
        if section["id"] in included:
            heading = (
                ""
                if section.get("plan")
                else "#" * min(6, section["level"] + 1) + " " + section["title"]
            )
            yield section["id"], heading
