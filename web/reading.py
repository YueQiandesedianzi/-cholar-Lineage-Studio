"""Read-only Zotero snapshots and source-bound research and review reading modes."""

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
CREATE TABLE IF NOT EXISTS zotero_index_coverage (
 paper_id INTEGER PRIMARY KEY REFERENCES papers(id), coverage TEXT NOT NULL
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
        r"结果|提高|降低|达到|恢复至|results?|increased|decreased|recovered|reached|observed"
        r"|\d\s*(?:%|MPa|GPa|kPa|°C|℃)",
    ),
    (
        "D",
        "讨论",
        "作者的解释、适用范围与局限",
        r"讨论|局限|仅适用|可能|表明|说明|归因于|discussion|suggest|limit|therefore|conclusion"
        r"|may (?:reflect|be|indicate)|indicates?|attributed to",
    ),
]
REVIEW = [
    ("NQ", "问题与范围", "综述的问题、目的和所覆盖的研究范围",
     r"本综述|本文(旨在|综述|回顾)|本文的目的|探讨|this review|we review|we summarize|aims? to"),
    ("NT", "主题与共识", "作者怎样划分主题，哪些结论有多项研究支持",
     r"共识|普遍|多数研究|可分为|分为|主要路线|consensus|most studies|categories|classified|themes?"),
    ("ND", "分歧与证据", "哪些研究的结论不同，依据和条件有何差异",
     r"分歧|争议|相反|不一致|差异|然而|controvers|inconsisten|conflict|in contrast|whereas|disagree"),
    ("NB", "边界与展望", "哪些结论有适用前提，还有哪些问题待验证",
     r"局限|边界|适用|仍需|尚需|有待|未来|展望|limited to|limitations?|future|outlook|remain unclear"),
]
SYSTEMATIC = [
    ("SS", "检索", "数据库、检索日期、检索式与检索范围",
     r"检索|数据库|关键词|searched|search strateg|databases?|search terms"),
    ("SE", "纳排", "纳入与排除标准、筛选过程和研究数量",
     r"纳入|排除|筛选|eligib|inclusion|exclusion|screened|excluded|included studies|studies were included"),
    ("SB", "偏倚", "偏倚风险的评价方法与主要风险来源",
     r"偏倚|发表偏差|risk of bias|bias assessment|publication bias"),
    ("SY", "综合", "研究如何分组、合成，怎样处理异质性",
     r"异质性|合并效应|荟萃分析|综合分析|定性综合|meta[- ]?analys|pooled|heterogeneity|synthesi[sz]"),
    ("SC", "确定性", "证据确定性、判断依据及降级原因",
     r"确定性|证据质量|证据等级|certainty|quality of (?:the )?evidence|\bGRADE\b|downgraded"),
]
MODES = {"research": TEMPLATE, "review": REVIEW, "systematic": SYSTEMATIC}
KEYWORDS = {
    slot: re.compile(pattern, re.I)
    for fields in MODES.values()
    for slot, _, _, pattern in fields
}
HEADINGS = {
    "I": r"引言|前言|背景|introduction|background",
    "M": r"方法|材料与方法|实验部分|methods?|materials? (?:and|&) methods?|experimental(?: section)?",
    "R": r"结果|实验结果|results?|findings",
    "D": r"讨论|结论|discussion|conclusions?",
    "RD": r"(?:实验)?结果[与和及、]讨论|results? (?:and|&) discussion",
    "NQ": r"综述目的|综述范围|review objectives?|scope of (?:the |this )?review",
    "NT": r"主题与共识|共识|themes?|consensus",
    "ND": r"争议|分歧|controversies",
    "NB": r"局限性?|展望|局限与展望|limitations?|future directions|outlook",
    "SS": r"文献检索|检索策略|(?:literature )?search(?: strategy)?|information sources",
    "SE": r"纳入与排除标准|筛选标准|eligibility criteria|inclusion and exclusion criteria|study selection",
    "SB": r"偏倚风险(?:评估)?|risk of bias(?: assessment)?",
    "SY": r"数据合成|综合方法|data synthesis|synthesis methods|meta[- ]analysis",
    "SC": r"证据确定性|certainty of (?:the )?evidence|certainty assessment",
    "other": r"摘要|关键词|abstract|keywords?|supplementary (?:information|material)",
    "end": r"参考文献|致谢|references|bibliography|acknowledg(?:e)?ments?",
}
HEADING = re.compile(
    r"^(?:\d+(?:\.\d+)*[.、]?\s*)?(?:"
    + "|".join(f"(?P<{code}>{pattern})" for code, pattern in HEADINGS.items())
    + r")(?:\s*[:：]\s*|\.?\s*$)",
    re.I,
)
STOP = re.compile(r"[。！？!?]+[”’\"』」]*|\.[”’\"]?(?=\s|$)")
ABBREVIATION = re.compile(
    r"\b(?:figs?|eqs?|refs?|dr|prof|no|vs|e\.g|i\.e|et al|approx|cf|(?:[A-Za-z]\.)+[A-Za-z])\.$",
    re.I,
)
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
    current, _ = _snapshot_item(row["item_key"], key)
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
    coverage = "摘要"
    for file_key in files:
        index = _zotero("items/" + file_key + "/fulltext", True)
        content = index.get("content", "").strip()
        if content:
            indexed, total = index.get("indexedPages"), index.get("totalPages")
            coverage = "索引范围未知"
            if type(indexed) is int and type(total) is int and 0 < indexed <= total:
                coverage = ("部分索引" if indexed < total else "PDF 索引") + f" · {indexed}/{total} 页"
            # Keep the old kind and digest for existing citation and PDF identities.
            # Only the separate coverage label reports what Zotero actually counted.
            partial = isinstance(total, int) and (indexed if isinstance(indexed, int) else 0) < total
            item.update(
                attachment=file_key, full_text=content, kind="部分索引" if partial else "全文索引"
            )
            break
    require(
        item["full_text"] or item["abstract"],
        "未读到摘要或 PDF 索引。请先在 Zotero 建立索引。",
        422,
    )
    return item, coverage


def _select(db):
    local_only()
    data = _json_body()
    item, coverage = _snapshot_item(data.get("key"), data.get("attachment"))
    digest = _hash(item)
    with _write(db, immediate=True):
        prev = db.execute(
            "SELECT paper_id FROM zotero_sources WHERE item_key=? AND digest=?",
            (item["key"], digest),
        ).fetchone()
        if prev:
            db.execute(
                "INSERT OR REPLACE INTO zotero_index_coverage VALUES(?,?)",
                (prev["paper_id"], coverage),
            )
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
        db.execute("INSERT INTO zotero_index_coverage VALUES(?,?)", (pid, coverage))
    return jsonify(id=pid, reused=False)


def _sentences(line):
    """Return verbatim spans, leaving decimals and common abbreviations intact."""
    start = 0
    for stop in STOP.finditer(line):
        if stop[0] == "." and stop.end() < len(line) and ABBREVIATION.search(
            line, max(start, stop.start() - 24), stop.end()
        ):
            continue
        yield line[start:stop.end()].strip()
        start = stop.end()
    if start < len(line):
        yield line[start:].strip()


def _ranked_choices(text):
    # Section labels need not occur in IMRaD order. Never manufacture a missing
    # quotation by concatenating fragments or truncating a long passage.
    choices = {key: [] for key in KEYWORDS}
    section = ""
    for line in text.splitlines():
        line = line.strip()
        heading = HEADING.match(line)
        if heading:
            section = heading.lastgroup
            if section == "end":
                break
            line = line[heading.end():]
        if not line or FIGURE.match(line):
            continue
        for sentence in _sentences(line):
            if not 5 <= len(sentence) <= MAX_QUOTE:
                continue
            for key, pattern in KEYWORDS.items():
                # A merged section requires a specific cue for each role.
                rank = 0 if section == key or (section == "RD" and key in ("R", "D")) else 1
                pool = choices[key]
                if len(pool) == 5 and pool[-1][0] <= rank:
                    continue
                if section != key and not pattern.search(sentence):
                    continue
                if rank == 0 and (1, sentence) in pool:
                    pool.remove((1, sentence))
                if not any(sentence == entry[1] for entry in pool):
                    pool.append((rank, sentence))
                    pool.sort(key=lambda entry: entry[0])
                    del pool[5:]
    return {key: [line for _, line in pool] for key, pool in choices.items()}


def _slots(text):
    candidates = _ranked_choices(text)
    for mode, fields in MODES.items():
        for code, name, goal, _ in fields:
            choices = candidates[code]
            yield dict(slot=code, mode=mode, name=name, goal=goal,
                       quote=choices[0] if choices else "", choices=choices)
        # Keep existing figure identifiers, order and content stable across modes.
        if mode == "research":
            figures = list(FIGURE.finditer(text))
            for i, match in enumerate(figures):
                quote = match.group().strip()[:MAX_QUOTE]
                yield dict(
                    slot="F" + str(i), mode="common", name=match["label"].strip(),
                    goal="图号、分图说明、图注与支持的结论", quote=quote, choices=[quote],
                )
            if not figures:
                yield dict(slot="F0", mode="common", name="图与图注",
                           goal="检查原图，选取图注原句", quote="", choices=[])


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
            if item["quote"]:
                item["choices"] = list(dict.fromkeys([item["quote"], *item["choices"]]))[:5]
        rows.append(item)
    return rows


def _get(db, pid):
    local_only()
    mode = request.args.get("mode", "research")
    require(mode in MODES or mode == "all", "未知的阅读模式", 400)
    rows = _info(db, pid)
    if mode != "all":
        rows = [row for row in rows if row["mode"] in (mode, "common")]
    # Old snapshots did not store page counts. A legacy "全文索引" label alone
    # cannot prove that Zotero indexed every page.
    record = db.execute(
        "SELECT z.kind, c.coverage FROM zotero_sources z "
        "LEFT JOIN zotero_index_coverage c ON z.paper_id=c.paper_id WHERE z.paper_id=?",
        (pid,),
    ).fetchone()
    coverage = "项目存档"
    if record:
        coverage = record["coverage"] or (
            "索引范围未知" if record["kind"] == "全文索引" else record["kind"]
        )
    return jsonify(rows=rows, coverage=coverage, dsh=bool(_bridge_key()))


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
                        _canon({"IMRaD": item["slot"], "复核人": actor}
                               if item["mode"] in ("research", "common")
                               else {"阅读模式": item["mode"], "阅读项": item["slot"], "复核人": actor}),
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
