"""Source-bound terminology suggestions. Only a person's decisions persist locally."""

from collections import Counter, defaultdict
from itertools import islice
import re
from string import ascii_letters, digits

from flask import jsonify, request

from collaboration import ApiError, _integer, _json_body, _text, _write
from team_api import local_only
from team_model import require

TERM_SCHEMA = """
CREATE TABLE IF NOT EXISTS local_terms (
 term TEXT PRIMARY KEY,
 meaning TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('推荐','存疑','自定义','候选')),
 revision INTEGER NOT NULL
);
"""

MAX_PAPERS = 200
PER_PAPER = 100_000
MAX_TOTAL = 2_000_000
MAX_ITEMS = 80
MAX_SAMPLES = 3
CANDIDATE_PREFIX = 12_000
CANDIDATE_TOTAL = 300_000
ABBR = r"[A-Z][A-Z0-9-]{1,14}"
PAIR = re.compile(
    r"[（(]\s*(?:([a-zA-Z][a-zA-Z -]{1,98})[,，]\s*)?(?:简称\s*)?(" + ABBR + r")\s*[)）]"
)
SHORT = re.compile(r"(?<![A-Za-z0-9])" + ABBR + r"(?![A-Za-z0-9])")
DEFINITION = re.compile(r"是指|定义为|指的是|(?i:\bis defined as\b|\brefers to\b|\bdenotes\b)")
ENDS = re.compile(r"[。！？!?\n；;]|[.](?![0-9])")
# Surface cues only. No cross-document equivalence is inferred from a shared acronym.
CHINESE = re.compile(
    r"[\u4e00-\u9fff]{1,14}?(?:强度|模量|效率|性能|温度|黏度|系数|模型|算法|方法|"
    r"网络|速率|稳定性|恢复率|聚合物|分析法|应力|应变|显微镜|光谱|电池|材料|界面|结构)"
)
ENGLISH = re.compile(
    r"(?i:\b(?:[a-z][a-z-]{1,28} ){1,3}(?:strength|modulus|efficiency|temperature|"
    r"rate|network|model|method|coefficient|analysis|algorithm|polymer|density|stability)\b)"
)
BOUNDARY = re.compile(
    r"本文|本研究|我们|发现|采用|研究了|研究|使用|测定|测量|比较|测试|通过|制备|[将把在的和与为及以对是了其]|"
    r"(?i:\b(?:a|an|the|we|of|to|and|is|as|in|on|was|with|by|for|used|using|measured|this)\b)"
)


def _sources(db):
    # MAX(id) selects the newest recorded snapshot per Zotero item. Manual papers
    # have no item key and remain separate. Never concatenate an abstract twice.
    rows = db.execute("""
        SELECT p.id, substr(p.title,1,240) AS title,
               COALESCE(c.coverage, CASE
                 WHEN z.kind='全文索引' THEN '索引范围未知'
                 WHEN z.kind IS NOT NULL THEN z.kind
                 WHEN COALESCE(p.full_text,'') != '' AND p.full_text != COALESCE(p.abstract,'')
                 THEN '本机正文' ELSE '摘要' END) AS kind,
               substr(COALESCE(NULLIF(p.full_text,''),p.abstract,''),1,?) AS body
        FROM papers p LEFT JOIN zotero_sources z ON z.paper_id=p.id
        LEFT JOIN zotero_index_coverage c ON c.paper_id=p.id
        WHERE z.item_key IS NULL OR p.id IN
            (SELECT max(paper_id) FROM zotero_sources GROUP BY item_key)
        ORDER BY p.id DESC LIMIT ?
    """, (PER_PAPER + 1, MAX_PAPERS + 1))
    docs, remaining, clipped = [], MAX_TOTAL, False
    kinds = Counter()
    for row in rows:
        if len(docs) >= MAX_PAPERS or not remaining:
            clipped = True
            break
        body = row["body"][:min(remaining, PER_PAPER)]
        remaining -= len(body)
        if len(body) < len(row["body"]):
            clipped = True
            # A prefix cut through CPU2 must not turn it into evidence for CPU.
            if _word(row["body"][len(body)]):
                body = body.rstrip(ascii_letters + digits + "_")
        if not body.strip():
            continue
        kinds[row["kind"].split(" · ", 1)[0]] += 1
        docs.append((row["id"], row["title"], row["kind"], body))
    details = "、".join(f"{k} {v}" for k, v in kinds.items())
    limits = f"最近 {MAX_PAPERS} 篇，每篇前 {PER_PAPER:,} 字，合计至多 {MAX_TOTAL:,} 字"
    coverage = f"本机 {len(docs)} 篇" + (f"（{details}）" if details else "")
    coverage += f" · {limits}" + ("（已截取）" if clipped else "")
    return docs, coverage


def _subject(text):
    # Keep only a short, literal suffix before a definition or parenthesis.
    tail = re.search(r"[\u4e00-\u9fff]+$|[a-zA-Z][a-zA-Z -]*$", text.strip()[-100:])
    if not tail:
        return ""
    return BOUNDARY.split(tail[0])[-1].strip()


def _definitions(text):
    for match in PAIR.finditer(text):
        term = match[2]
        full = match[1] or _subject(text[max(0, match.start() - 100):match.start()])
        if full.isascii() and not match[1] and " " in full:
            words = full.split(" ")[-len(term):]
            full = " ".join(words) if "".join(w[:1] for w in words).upper() == term else ""
        elif full.isascii() and not match[1]:
            # Require at least a plausible abbreviation of the single word.
            letters = iter(full.upper())
            if not full.upper().startswith(term[0]) or not all(c in letters for c in term):
                full = ""
        yield term, full, 4
        if full:
            yield full, "", 3
    for match in DEFINITION.finditer(text):
        term = _subject(text[max(0, match.start() - 100):match.start()])
        value = ENDS.split(text[match.end():match.end() + 180], maxsplit=1)[0].strip()
        if value:
            yield term, value, 4


def _candidates(text):
    yield from _definitions(text)
    for match in SHORT.finditer(text):
        yield match[0], "", 2
    for pattern in (CHINESE, ENGLISH):
        for match in pattern.finditer(text):
            yield _subject(match[0]), "", 1


def _word(char):
    return char.isascii() and (char.isalnum() or char == "_")


def _position(text, term):
    # Chinese text need not contain spaces. Preserve case in symbols and prevent
    # a short form such as PU from matching the middle of CPU.
    if not _word(term[0]) and not _word(term[-1]):
        return text.find(term)
    if term not in text:
        return -1
    prefix = r"(?<![A-Za-z0-9_])" if _word(term[0]) else ""
    suffix = r"(?![A-Za-z0-9_])" if _word(term[-1]) else ""
    match = re.search(prefix + re.escape(term) + suffix, text)
    return match.start() if match else -1


def _result(docs, term, saved, meanings):
    count, samples = 0, []
    for pid, title, kind, body in docs:
        pos = _position(body, term)
        if pos < 0:
            continue
        count += 1
        if len(samples) < MAX_SAMPLES:
            before = body[max(0, pos - 64):pos]
            after = body[pos + len(term):pos + len(term) + 90]
            samples.append(dict(id=pid, title=title, quote=before + term + after, kind=kind,
                                before=before, after=after))
    marked = saved and saved["status"] != "候选"
    status = saved["status"] if marked else ("候选" if count else "未检出")
    # Never silently choose one expansion when two papers disagree.
    meaning = next(iter(meanings)) if len(meanings) == 1 else ""
    return dict(term=term, meaning=saved["meaning"] if marked else meaning, status=status,
                alternatives=sorted(meanings)[:5] if len(meanings) > 1 else [],
                revision=saved["revision"] if saved else 0, count=count, samples=samples)


def _suggest(docs, selected=None):
    # Cap candidate discovery separately. Per-term counts always scan the full
    # advertised search range, including rare words outside this shortlist.
    scores, meanings = Counter(), defaultdict(set)
    remaining = CANDIDATE_TOTAL
    for _, _, _, body in docs:
        if not remaining:
            break
        sample = body[:min(CANDIDATE_PREFIX, remaining)]
        remaining -= len(sample)
        if selected and not any(word in sample for word in selected):
            continue
        best = {}
        extract = _definitions if selected else _candidates
        for word, definition, weight in islice(extract(sample), 200):
            if 2 <= len(word) <= 100:
                if definition:
                    meanings[word].add(definition)
                best[word] = max(best.get(word, 0), weight)
        scores.update(best)
    return scores, meanings


def _lookup(db, queries=None):
    selected = []
    if queries is not None:
        require(isinstance(queries, list) and 1 <= len(queries) <= 12, "请查询 1 至 12 个词", 400)
        for word in queries:
            require(isinstance(word, str) and word.strip(), "术语不能为空", 400)
            _validate(word, 100)
            selected.append(word.strip())
    docs, coverage = _sources(db)
    scores, meanings = _suggest(docs, selected)
    if not selected:
        rows = db.execute(
            "SELECT term FROM local_terms WHERE status!='候选' ORDER BY rowid DESC LIMIT ?",
            (MAX_ITEMS,))
        preferred = [row["term"] for row in rows]
        selected = (preferred + [w for w, _ in scores.most_common() if w not in preferred])[:MAX_ITEMS]
        coverage += (f" · 候选按每篇前 {CANDIDATE_PREFIX:,} 字、合计 {CANDIDATE_TOTAL:,} 字初筛，"
                     f"列表最多 {MAX_ITEMS} 项，可按原文检索")
    # Include reset decisions for shortlisted terms to return the current revision.
    items = []
    for word in selected:
        saved = db.execute("SELECT * FROM local_terms WHERE term=?", (word,)).fetchone()
        item = _result(docs, word, saved, meanings[word])
        if queries is not None or item["status"] != "未检出":
            items.append(item)
    return jsonify(coverage=coverage, items=items)


def _validate(value, limit):
    require(len(value) <= limit and not re.search(r"[\x00-\x1f\ud800-\udfff]", value),
            f"请使用 {limit} 字以内的单行文本", 400)


def _save(db):
    data = _json_body()
    term = _text(data, "term")
    meaning = _text(data, "meaning", required=False) or ""
    status = _text(data, "status")
    _validate(term, 100)
    _validate(meaning, 500)
    require(status in ("推荐", "自定义", "存疑", "候选"), "无效的术语状态", 400)
    if status == "推荐":
        docs, _ = _sources(db)
        require(any(_position(body, term) >= 0 for _, _, _, body in docs),
                "当前检索范围未检出此词。作者命名可标为自定义。", 422)
    with _write(db, immediate=True):
        row = db.execute("SELECT revision FROM local_terms WHERE term=?", (term,)).fetchone()
        previous = row[0] if row else 0
        if "previous" in data:
            require(_integer(data["previous"], "previous", 0) == previous,
                    "术语已在另一页面修改，请重新查询后确认。")
        # Keep the revision even on reset so a previously open tab stays stale.
        db.execute("""INSERT INTO local_terms VALUES (?,?,?,?)
                      ON CONFLICT(term) DO UPDATE SET meaning=excluded.meaning,
                      status=excluded.status,revision=excluded.revision""",
                   (term, "" if status == "候选" else meaning, status, previous + 1))
    return jsonify(ok=True, revision=previous + 1)


def register_terms(app, get_db):
    @app.route("/api/terms", methods=["GET", "POST"])
    @app.post("/api/terms/lookup")
    def local_terms():
        # Reading local papers should not initialize the collaboration history.
        try:
            local_only()
            db = get_db()
            if request.path.endswith("/lookup"):
                data = _json_body()
                response = _lookup(db, data.get("queries", [data.get("q")]) or [])
            elif request.method == "POST":
                response = _save(db)
            else:
                term = request.args.get("q", "").strip()
                response = _lookup(db, [term] if term else None)
            response.headers["Cache-Control"] = "no-store"
            return response
        except ApiError as exc:
            return jsonify(error=exc.message), exc.status
