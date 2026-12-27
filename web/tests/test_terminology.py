"""Local-only terminology extraction, attribution and durable decisions."""

import sqlite3
import unittest
from unittest.mock import patch

from test_team import Lab  # pylint: disable=import-error
import terminology  # pylint: disable=import-error


class TermsTest(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.addCleanup(self.lab.close)
        self.app = self.lab.computer("terms")
        self.client = self.app.test_client()

    def paper(self, title, abstract):
        response = self.client.post("/api/papers", json=dict(title=title, abstract=abstract))
        self.assertEqual(response.status_code, 201)
        return response.get_json()["id"]

    def lookup(self, q=""):
        response = self.client.get("/api/terms", query_string={"q": q})
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        return response.get_json()

    def find(self, term):
        result = self.lookup(term)["items"]
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["term"], term)
        return result[0]

    def save(self, term, status, meaning="", previous=0):
        return self.client.post("/api/terms", json=dict(
            term=term, meaning=meaning, status=status, previous=previous
        ))

    def test_candidates_keep_verbatim_support_and_distinct_sources(self):
        first = "We used dynamic mechanical analysis (DMA). DMA was repeated."
        second = "采用动态力学分析（DMA）测定储能模量。修复效率是指修复后强度与初始强度之比。"
        pid = self.paper("A", first)
        self.assertEqual(self.find("DMA")["meaning"], "dynamic mechanical analysis")
        self.paper("乙", second)
        terms = {r["term"]: r for r in self.lookup()["items"]}
        self.assertEqual(terms["DMA"]["count"], 2)
        self.assertEqual(set(terms["DMA"]["alternatives"]), {"动态力学分析", "dynamic mechanical analysis"})
        self.assertEqual(terms["DMA"]["meaning"], "")  # No implicit alias mapping.
        self.assertEqual(terms["修复效率"]["meaning"], "修复后强度与初始强度之比")
        self.assertIn("储能模量", terms)
        self.assertIn("dynamic mechanical analysis", terms)
        self.assertIn("动态力学分析", terms)
        samples = terms["DMA"]["samples"]
        self.assertEqual(samples[-1]["id"], pid)
        self.assertEqual(samples[-1]["kind"], "摘要")
        self.assertIn(samples[-1]["quote"], first)
        self.assertIn(samples[0]["quote"], second)

    def test_search_is_literal_case_sensitive_and_independent_of_ranking(self):
        self.paper("设备", "CPU、pu、PU2 以及 mPa。")
        self.assertEqual(self.find("PU")["status"], "未检出")
        self.assertEqual(self.find("MPa")["count"], 0)
        self.assertEqual(self.find(".*")["count"], 0)
        for i in range(5):
            self.paper(str(i), "这里另有短词应力，与 PU 和 C++。")
        self.assertEqual(self.find("C++")["count"], 5)
        self.assertEqual(len(self.find("应力")["samples"]), 3)
        self.assertEqual(self.find("PU")["count"], 5)
        self.assertTrue(self.save("应力", "推荐", "已核对").get_json()["ok"])
        self.assertEqual(self.find("应力")["status"], "推荐")

    def test_scope_uses_latest_zotero_snapshot_and_reports_limits(self):
        fixture = {
            "items/PAPER001": {"key": "PAPER001", "data": {"title": "来源"}},
            "items/PAPER001/children?limit=100": [{"key": "FILE0001", "data": {
                "itemType": "attachment", "contentType": "application/pdf",
            }}],
        }
        self.app.config["ZOTERO_TEST"] = fixture.__getitem__
        for body in ["共用词与旧版用词。", "共用词与新版用词。"]:
            fixture["items/FILE0001/fulltext"] = dict(content=body, indexedPages=2, totalPages=3)
            result = self.client.post("/api/zotero/select", json={"key": "PAPER001"})
            self.assertEqual(result.status_code, 200)
        fixture.clear()  # No subsequent library requests.
        self.assertEqual(self.find("共用词")["count"], 1)
        self.assertEqual(self.find("共用词")["samples"][0]["id"], 2)
        self.assertEqual(self.find("旧版用词")["count"], 0)
        self.assertIn("部分索引 1", self.lookup()["coverage"])
        with patch.object(terminology, "PER_PAPER", 4):
            self.assertIn("截取", self.lookup()["coverage"])
            self.assertEqual(self.find("新版用词")["status"], "未检出")
        with sqlite3.connect(self.lab.root / "terms.db") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM papers").fetchone()[0], 2)

    def test_private_batch_preserves_order_and_queries_beyond_candidate_prefix(self):
        self.paper("论文", "dynamic mechanical analysis (DMA). 术语出现在后半部。")
        with patch.object(terminology, "CANDIDATE_PREFIX", 3):
            self.assertFalse(self.lookup()["items"])
            words = ["另一个词", "DMA", "后半部"]
            response = self.client.post("/api/terms/lookup", json={"queries": words})
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            items = response.get_json()["items"]
            self.assertEqual([i["term"] for i in items], words)
            self.assertEqual([i["count"] for i in items], [0, 1, 1])
        self.assertEqual(self.client.post("/api/terms/lookup", json={"q": "DMA"}).get_json()["items"],
                         [self.find("DMA")])
        for queries in ([], [0], "not a list", ["测试"] * 13):
            self.assertEqual(self.client.post("/api/terms/lookup", json={"queries": queries}).status_code, 400)

    def test_reset_keeps_revision_in_list_and_unspecified_scope_is_honest(self):
        pid = self.paper("旧版快照", "dynamic mechanical analysis (DMA).")
        with sqlite3.connect(self.lab.root / "terms.db") as db:
            db.execute("INSERT INTO zotero_sources VALUES (?, 'TEST0001',NULL,'全文索引','old','')", (pid,))
        self.assertIn("索引范围未知", self.lookup()["coverage"])
        self.save("DMA", "推荐")
        self.save("DMA", "候选", previous=1)
        options = {row["term"]: row for row in self.lookup()["items"]}
        self.assertEqual(options["DMA"]["revision"], 2)

    def test_matched_position_cutoff_and_inline_abbreviation(self):
        self.paper("混合", "CPU2 上的 PU。动态力学分析（dynamic mechanical analysis, DMA）。")
        sample = self.find("PU")["samples"][0]
        self.assertEqual(sample["before"], "CPU2 上的 ")
        self.assertEqual(sample["before"] + "PU" + sample["after"], sample["quote"])
        self.assertEqual(self.find("DMA")["meaning"], "dynamic mechanical analysis")
        with patch.object(terminology, "MAX_TOTAL", 3):
            self.assertEqual(self.find("CPU")["status"], "未检出")

    def test_save_reset_and_stale_page(self):
        self.assertEqual(self.save("作者新词", "推荐").status_code, 422)
        self.assertEqual(self.save("作者新词", "自定义", "本文约定").get_json()["revision"], 1)
        other = self.app.test_client().get("/api/terms").get_json()["items"][0]
        self.assertEqual((other["meaning"], other["status"], other["count"]), ("本文约定", "自定义", 0))
        self.assertEqual(self.save("作者新词", "存疑", previous=0).status_code, 409)
        self.assertEqual(self.save("作者新词", "候选", previous=1).status_code, 200)
        self.assertFalse(self.lookup()["items"])
        self.assertEqual(self.find("作者新词")["revision"], 2)
        self.assertEqual(self.save("作者新词", "自定义", previous=0).status_code, 409)
        self.assertEqual(self.find("作者新词")["status"], "未检出")

    def test_invalid_requests_and_local_only(self):
        headers = {"Origin": "https://example.org"}
        self.assertEqual(self.client.get("/api/terms", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/terms", json={}, headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/api/terms?q=" + "a" * 101).status_code, 400)
        for term, state in [("", "自定义"), ("越\n界", "推荐"), ("a" * 101, "存疑"),
                            ("示例", []), ("脚注", "未检出")]:
            self.assertEqual(self.save(term, state).status_code, 400)
        self.assertEqual(self.save("超长", "自定义", "字" * 501).status_code, 400)
