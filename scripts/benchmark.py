"""Score the frozen reading pilot, or replay local text against this checkout."""
import argparse
from collections import Counter
import hashlib
from itertools import accumulate
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "web/static/benchmark/catalog.json"
PILOT = ROOT / "evaluation/pilot.json"
FIELDS = ("roles", "voice", "structure", "relations", "slots", "terms")
# Run the very same browser code, with untrusted prose passed only via stdin.
INSPECT = """
const {inspectSentences} = require('./web/static/sentence.js');
const texts = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(texts.map(inspectSentences)));
"""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compact(text):
    return "".join(text.split())


def digest(text):
    return hashlib.sha256(compact(text).encode()).hexdigest()


def prepare(source, sentences):
    """Check exact boundaries and reconstruct the original whitespace convention."""
    if (not isinstance(sentences, list) or not all(isinstance(s, str) for s in sentences)
            or [len(compact(s)) for s in sentences] != source["widths"]
            or digest("".join(sentences)) != source["digest"]):
        raise ValueError(f"{source['id']} 的句子或版本不匹配")
    # Reproduce the frozen input including internal spaces, even from a PDF with line breaks.
    text = compact("".join(sentences))
    gaps = set(source["spaces"])
    return "".join((" " if i in gaps else "") + ch for i, ch in enumerate(text))


def from_database(sources, path):
    """Match only the catalog DOIs. A missing or altered passage must never reduce the denominator."""
    targets = {s["doi"].lower(): s for s in sources}
    result = {}
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        for doi, body in db.execute(
                "SELECT doi, COALESCE(NULLIF(full_text,''), abstract, '') FROM papers "
                "WHERE doi IS NOT NULL ORDER BY id DESC"):
            value = doi.strip().lower()
            for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/"):
                value = value.removeprefix(prefix)
            src = targets.get(value)
            if not src or src["id"] in result:
                continue
            text = compact(body)
            pos = -1
            for _ in range(60):
                pos = text.find(compact(src["hint"]), pos + 1)
                if pos < 0:
                    break
                chunk = text[pos:pos + sum(src["widths"])]
                if digest(chunk) != src["digest"]:
                    continue
                ends = list(accumulate(src["widths"]))
                result[src["id"]] = [chunk[b - w:b] for b, w in zip(ends, src["widths"])]
                break
    finally:
        db.close()
    missing = [s["id"] for s in sources if s["id"] not in result]
    require(not missing, "原句缺失或版本不符，未评分 " + ", ".join(missing))
    return result


def spans(text, terms):
    """The first occurrence of each surface form. Offsets count non-space code points."""
    web = str(ROOT / "web")
    if web not in sys.path:
        sys.path.insert(0, web)
    from terminology import _position  # pylint: disable=import-error,import-outside-toplevel
    seen = set()
    for term in terms:
        pos = _position(text, term)
        if pos >= 0:
            start = len(compact(text[:pos]))
            seen.add((start, start + len(compact(term))))
    return [list(span) for span in sorted(seen)]


def predict(sources, raw):
    """No database, network, seed initialization or model access."""
    if str(ROOT / "web") not in sys.path:
        sys.path.insert(0, str(ROOT / "web"))
    from reading import _slots  # pylint: disable=import-error,import-outside-toplevel
    from terminology import _position, _suggest  # pylint: disable=import-error,import-outside-toplevel
    texts = [prepare(s, raw[s["id"]]) for s in sources]
    parsed = subprocess.run(["node", "-e", INSPECT], cwd=ROOT, text=True, encoding="utf-8",
                            input=json.dumps(texts), capture_output=True, timeout=60, check=True)
    predictions = {}
    for source, text, items in zip(sources, texts, json.loads(parsed.stdout), strict=True):
        sizes = source["widths"]
        boundaries = [sum(sizes[:i]) for i in range(len(sizes))]
        # Align by complete interval, never zip a broken split to the next sentence.
        by_offset = {}
        offset = 0
        for item in items:
            width = len(compact(item["text"]))
            by_offset[offset, width] = item
            offset += width
        aligned = [by_offset.get(pair, {}) for pair in zip(boundaries, sizes)]
        quotes = {compact(s): i for i, s in enumerate(raw[source["id"]])}
        ranks = {}
        for row in _slots(text):
            if row["mode"] != source["mode"] or not row["choices"]:
                continue
            ranks[row["slot"]] = [quotes.get(compact(q), -1) for q in row["choices"]]
        scores, _ = _suggest([(1, "", "", text)])
        names = [w for w, _ in scores.most_common(80) if _position(text, w) >= 0]
        predictions[source["id"]] = dict(
            digest=source["digest"], split=len(items) == len(sizes) and all(aligned),
            roles=[[r for r in v.get("roles", []) if r != "未知"] for v in aligned],
            structure=[v.get("structure") for v in aligned],
            voice=[v.get("voice") for v in aligned],
            relations=[v.get("relation") if aligned[i] else None for i, v in enumerate(aligned[1:])],
            slots=ranks, terms=spans(text, names))
    return predictions


def check_selected(sources, raw, reference):
    """Positive control only. Use the annotated term as query, never to seed discovery."""
    if str(ROOT / "web") not in sys.path:
        sys.path.insert(0, str(ROOT / "web"))
    from terminology import _result  # pylint: disable=import-error,import-outside-toplevel
    hits = total = 0
    for source in sources:
        key = source["id"]
        text = prepare(source, raw[key])
        offsets = [i for i, char in enumerate(text) if not char.isspace()]
        for begin, end in reference[key]["terms"]:
            term = text[offsets[begin]:offsets[end - 1] + 1]
            item = _result([(1, "", "", text)], term, None, set())
            total += 1
            hits += item["count"] == 1 and item["samples"][0]["quote"] in text
    return hits, total


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def valid_labels(catalog, rows):
    """Reject incomplete forms, wrong source versions and out-of-bounds labels."""
    labels = catalog["options"]
    require(set(rows) == {s["id"] for s in catalog["papers"]}, "需要整批独立标注")
    for s in catalog["papers"]:
        key = s["id"]
        entry = rows[key]
        n = len(s["widths"])
        require(entry["digest"] == s["digest"], key + " 版本不符")
        for name in ("roles", "voice", "structure", "relations"):
            seq = entry[name]
            require(isinstance(seq, list) and len(seq) == n - int(name == "relations"), key + name)
            for value in seq:
                values = value if name == "roles" else [value]
                require(isinstance(values, list) and values and len(set(values)) == len(values)
                        and set(values) <= set(labels[name])
                        and ("待核对" not in values or len(values) == 1), key + name)
        require(isinstance(entry["slots"], dict), key + " 阅读栏位")
        for slot, indices in entry["slots"].items():
            require(slot in labels[s["mode"]] and isinstance(indices, list)
                    and indices and len(set(indices)) == len(indices)
                    and all(type(i) is int and 0 <= i < n for i in indices), key + slot)
        require(isinstance(entry["terms"], list) and 1 <= len(entry["terms"]) <= 3, key + " 术语")
        require(len({tuple(t) for t in entry["terms"]}) == len(entry["terms"]), key + " 重复术语")
        for start, end in entry["terms"]:
            require(type(start) is int and type(end) is int and 0 <= start < end <= sum(s["widths"])
                    and not any(start < x < end for x in accumulate(s["widths"])),
                    key + " 术语越界")


def normalized(entry, field):
    if field == "terms":
        return sorted(entry[field])
    if field == "roles":
        return [sorted(r) for r in entry[field]]
    if field == "slots":
        return {k: sorted(v) for k, v in entry[field].items()}
    return entry[field]


def compare_forms(catalog, forms):
    require(len(forms) in (2, 3), "需要两份独立盲标，第三份为可选仲裁")
    try:
        return _compare(catalog, forms)
    except (AttributeError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("标注字段不完整或格式不正确") from exc


def _compare(catalog, forms):
    """Record disagreements before adjudication. Never infer a human decision."""
    require(len({f["reviewer"].strip().casefold() for f in forms}) == len(forms), "署名须不同")
    for i, form in enumerate(forms):
        require(form["version"] == catalog["version"] and form["reviewer"].strip()
                and form["kind"] == ("decision" if i == 2 else "blind"), "标注版本或类型不符")
        valid_labels(catalog, form["items"])
    if len(forms) == 3:
        require(forms[2]["parents"] == [f["reviewer"] for f in forms[:2]], "仲裁对应的署名不符")
    diffs = {}
    counts = Counter()
    for key, first in forms[0]["items"].items():
        second = forms[1]["items"][key]
        differences = [k for k in FIELDS if normalized(first, k) != normalized(second, k)]
        if differences:
            diffs[key] = differences
        for name in ("roles", "voice", "structure", "relations"):
            for a, b in zip(normalized(first, name), normalized(second, name)):
                counts[name + "_total"] += 1
                counts[name + "_same"] += int(a == b)
        if len(forms) == 3:
            entry = forms[2]["items"][key]
            changed = any(normalized(first, k) != normalized(entry, k) for k in FIELDS)
            require(not (differences or changed) or entry.get("note", "").strip(), key + " 需仲裁理由")
    return {"exact_agreement": dict(counts), "review": diffs}


def summarize(sources, refs, predicted):
    n = Counter()
    for s in sources:
        key = s["id"]
        ref, pred = refs[key], predicted[key]
        require(pred["digest"] == s["digest"], key + " 预测版本不符")
        n["papers"] += 1
        n["sentences"] += len(s["widths"])
        n["split"] += int(pred["split"])
        for i, roles in enumerate(ref["roles"]):
            if "待核对" in roles:
                continue
            wanted, found = set(roles), set(pred["roles"][i])
            n["role_sentences"] += 1
            n["role_blank"] += not found
            n["role_tp"] += len(wanted & found)
            n["role_fp"] += len(found - wanted)
            n["role_fn"] += len(wanted - found)
        for name in ("voice", "structure", "relations"):
            for target, answer in zip(ref[name], pred[name], strict=True):
                if target in ("待核对", "分句待核对"):
                    continue
                n[name] += 1
                if answer in (None, "待核对", "分句待核对", "待判断", "因果待核对", "隐式关系待核对"):
                    n[name + "_blank"] += 1
                elif target == answer:
                    n[name + "_hit"] += 1
                else:
                    n[name + "_wrong"] += 1
        for slot, expected in ref["slots"].items():
            ranks = pred["slots"].get(slot, [])
            n["slots"] += 1
            n["top1"] += bool(set(expected).intersection(ranks[:1]))
            n["top5"] += bool(set(expected).intersection(ranks[:5]))
        for term in ref["terms"]:
            n["terms"] += 1
            n["term_hits"] += term in pred["terms"]
    value = 2 * n["role_tp"]
    total = value + n["role_fp"] + n["role_fn"]
    result = dict(n)
    result["role_micro_f1"] = round(value / total, 4) if total else None
    return result


def report(catalog, reference, predictions):
    valid_labels(catalog, reference)
    sources = catalog["papers"]
    groups = {"all": sources}
    for field in ("lang", "mode", "scope", "partition"):
        for value in sorted({s[field] for s in sources}):
            groups[value] = [s for s in sources if s[field] == value]
    return {group: summarize(rows, reference, predictions) for group, rows in groups.items()}


def check_parents(decision, paths):
    # Bind a decision to the precise exports, even if a reviewer revises the same file.
    require(isinstance(decision, dict), "仲裁格式不正确")
    versions = [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths]
    require(decision.get("parentFiles") == versions, "盲标内容或顺序已变化，请用对应版本重新仲裁")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    raw = parser.add_mutually_exclusive_group()
    raw.add_argument("--database", help="从本机项目只读匹配原句，30 段均确认后复跑")
    raw.add_argument("--texts", help="复跑所用本机 JSON，编号对应原句数组")
    parser.add_argument("--forms", nargs="+", help="两份盲标 JSON，第三份为可选仲裁 JSON")
    args = parser.parse_args()
    catalog = read(CATALOG)
    pilot = read(PILOT)
    require(catalog["version"] == pilot["version"], "基线不匹配")
    reference = pilot["prelabels"]
    if args.forms:
        require(len(args.forms) in (2, 3), "需两份盲标，可附第三份仲裁")
        forms = [read(f) for f in args.forms]
        if len(forms) == 3:
            check_parents(forms[2], args.forms[:2])
        print(json.dumps(compare_forms(catalog, forms), ensure_ascii=False, indent=2))
        if len(forms) == 2:
            return
        reference = forms[2]["items"]
    predictions = pilot["predictions"]
    if args.database or args.texts:
        passages = from_database(catalog["papers"], args.database) if args.database else read(args.texts)
        predictions = predict(catalog["papers"], passages)
        print("给定原词回查", *check_selected(catalog["papers"], passages, reference), sep=" / ")
    print("参考标注", "署名仲裁（身份需人工核实）" if args.forms else "AI 预标注，未人工仲裁")
    print("预测来源", "本机重跑" if args.texts or args.database else "冻结快照 " + pilot["commit"])
    print(json.dumps(report(catalog, reference, predictions), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
        sys.exit(str(exc))
