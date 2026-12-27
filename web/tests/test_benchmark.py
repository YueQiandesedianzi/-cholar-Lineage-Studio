"""Offline contract tests for the public catalog, frozen pilot and blind annotations."""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import benchmark as bench  # pylint: disable=import-error,wrong-import-position


class BenchmarkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = bench.read(bench.CATALOG)
        cls.pilot = bench.read(bench.PILOT)
        cls.labels = cls.pilot["prelabels"]

    def test_balanced_distinct_sources_with_matching_predictions(self):
        papers = self.catalog["papers"]
        self.assertEqual(self.catalog["version"], self.pilot["version"])
        self.assertEqual(len({p["doi"].casefold() for p in papers}), 30)
        self.assertEqual(len({p["digest"] for p in papers}), 30)
        self.assertEqual(len({p["id"] for p in papers}), 30)
        self.assertEqual(set(self.labels), set(self.pilot["predictions"]))
        counts = Counter((p["mode"], p["lang"], p["partition"]) for p in papers)
        self.assertEqual(counts, {(mode, lang, part): size
                                  for mode in ("research", "review", "systematic")
                                  for lang in ("zh", "en")
                                  for part, size in (("development", 2), ("reserved", 3))})
        for paper in papers:
            self.assertEqual(paper["scope"], "body")
            self.assertEqual(paper["license"], "CC BY 4.0")
            self.assertTrue(paper["license_url"].startswith("https://"))
            self.assertEqual(paper["spaces"], sorted(set(paper["spaces"])))
            self.assertTrue(all(0 < i < sum(paper["widths"]) for i in paper["spaces"]))

    def test_public_catalog_has_no_predictions_labels_or_full_sentences(self):
        self.assertFalse(bench.PILOT.is_relative_to(bench.CATALOG.parents[1]))
        self.assertEqual(set(self.catalog), {"version", "options", "papers"})
        allowed = set("id lang doi url title author license license_url location scope "
                      "mode partition digest widths hint spaces".split())
        for paper in self.catalog["papers"]:
            self.assertEqual(set(paper), allowed)
            self.assertLess(len(bench.compact(paper["hint"])), paper["widths"][0])

    def test_frozen_diagnostic_counts(self):
        totals = bench.report(self.catalog, self.labels, self.pilot["predictions"])["all"]
        expected = dict(papers=30, sentences=85, split=30, slots=37, top1=16, top5=17,
                        terms=78, term_hits=19, role_tp=31, role_fp=30, role_fn=112,
                        role_blank=43, role_micro_f1=0.3039, voice=78, voice_hit=11,
                        structure=81, structure_hit=38, relations=55, relations_hit=13)
        self.assertEqual({key: totals[key] for key in expected}, expected)
        for key in ("voice", "structure", "relations"):
            self.assertEqual(totals[key], sum(totals[key + suffix]
                                              for suffix in ("_hit", "_wrong", "_blank")))

    def test_wrong_boundaries_do_not_shift_predictions_or_credit_links(self):
        sentences = ["甲乙。", "丙丁。", "戊己。"]
        source = dict(id="X", mode="research", digest=bench.digest("".join(sentences)),
                      widths=[3, 3, 3], spaces=[])
        bad = ["甲", "乙。丙丁。", "戊己。"]
        # Same text and count, different boundaries. Only the last sentence is aligned.
        with self.assertRaises(ValueError):
            bench.prepare(source, bad)
        rows = [dict(text=s, roles=["方法"], relation="对比") for s in bad]
        with patch.object(sys, "path", sys.path.copy()), patch.object(bench.subprocess, "run") as run:
            run.return_value.stdout = json.dumps([rows])
            pred = bench.predict([source], {"X": sentences})["X"]
        self.assertFalse(pred["split"])
        self.assertEqual(pred["roles"], [[], [], ["方法"]])
        self.assertEqual(pred["relations"], [None, None])

    def test_replay_restores_spaces_and_locates_first_whole_term(self):
        text = "CPU PU. PU!"
        source = dict(id="X", digest=bench.digest(text), widths=[6, 3], spaces=[3, 6])
        self.assertEqual(bench.prepare(source, ["CPU\nPU.", "PU!"]), text)
        self.assertEqual(bench.spans(text, ["PU"]), [[3, 5]])
        self.assertEqual(bench.spans("CPU PU2 mPa", ["PU", "MPa"]), [])

    def test_read_only_matching_rejects_incomplete_or_changed_sources(self):
        src = dict(id="Z1", digest=bench.digest("甲乙。丙。"), hint="甲乙", widths=[3, 2], doi="10.7/ab")
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            with self.assertRaises(sqlite3.OperationalError):
                bench.from_database([src], db)
            self.assertFalse(db.exists())
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE papers (id INTEGER, doi TEXT, full_text TEXT, abstract TEXT)")
            conn.execute("INSERT INTO papers VALUES (1,'10.7/ab','甲乙。丁。','')")
            conn.commit()
            with self.assertRaisesRegex(ValueError, "Z1"):
                bench.from_database([src], db)
            conn.execute("INSERT INTO papers VALUES (2,'https://doi.org/10.7/AB','前文甲乙。丁。甲 乙。丙。后文','')")
            conn.commit()
            conn.close()
            before = db.read_bytes()
            self.assertEqual(bench.from_database([src], db), {"Z1": ["甲乙。", "丙。"]})
            self.assertEqual(db.read_bytes(), before)

    def forms(self):
        first = dict(version=self.catalog["version"], reviewer="Alice", kind="blind", items=self.labels)
        second = dict(first, reviewer="Bob", items=deepcopy(self.labels))
        decision = dict(first, reviewer="Carol", kind="decision", parents=["Alice", "Bob"],
                        items=deepcopy(self.labels))
        return first, second, decision

    def test_reject_mixed_versions_missing_cases_same_reviewer_and_partial_labels(self):
        first, second, _ = self.forms()
        for changes in (dict(version="other"), dict(reviewer=" ALICE "), dict(items={})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                bench.compare_forms(self.catalog, [first, dict(second, **changes)])
        for changes in (dict(digest=self.labels["RC2"]["digest"]), dict(voice=[]),
                        dict(terms=[[-1, 2]]), dict(slots={"R": [False]})):
            second["items"]["RC1"] = dict(self.labels["RC1"], **changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                bench.compare_forms(self.catalog, [first, second])

    def test_incomplete_forms_fail_with_validation_errors(self):
        first, second, decision = self.forms()
        for target, key in ((second, "reviewer"), (second, "items"), (decision, "parents"),
                            (second["items"]["RC1"], "terms"), (second["items"]["RC1"], "roles")):
            saved = target.pop(key)
            with self.subTest(missing=key), self.assertRaises(ValueError):
                bench.compare_forms(self.catalog, [first, second, decision])
            target[key] = saved
        for forms in ([first], [first, dict(second, reviewer=None)]):
            with self.assertRaises(ValueError):
                bench.compare_forms(self.catalog, forms)
        for changes in (dict(terms=[None]), dict(roles=[{}, {}])):
            second["items"]["RC1"] = dict(self.labels["RC1"], **changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                bench.compare_forms(self.catalog, [first, second])

    def test_adjudication_requires_reasons_even_for_overriding_consensus(self):
        first, second, decision = self.forms()
        second["items"]["RC1"]["roles"][0].reverse()
        self.assertFalse(bench.compare_forms(self.catalog, [first, second])["review"])
        second["items"]["RC1"]["voice"][0] = "作者判断"
        self.assertEqual(bench.compare_forms(self.catalog, [first, second])["review"], {"RC1": ["voice"]})
        forms = [first, second, decision]
        decision["items"]["RC1"]["note"] = "  "
        with self.assertRaises(ValueError):
            bench.compare_forms(self.catalog, forms)
        decision["items"]["RC1"]["note"] = "作者报告本篇研究结果"
        bench.compare_forms(self.catalog, forms)
        decision["items"]["RC2"]["voice"][0] = "作者判断"
        with self.assertRaises(ValueError):
            bench.compare_forms(self.catalog, forms)

    def test_decision_is_bound_to_exact_blind_exports(self):
        first, second, decision = self.forms()
        data = [json.dumps(form).encode() for form in (first, second)]
        decision["parentFiles"] = [hashlib.sha256(buf).hexdigest() for buf in data]
        paths = ["blind-a.json", "blind-b.json"]
        with patch.object(Path, "read_bytes", side_effect=data):
            bench.check_parents(decision, paths)
        for altered in (data[::-1], [data[0] + b"\n", data[1]]):
            with patch.object(Path, "read_bytes", side_effect=altered), self.assertRaises(ValueError):
                bench.check_parents(decision, paths)
