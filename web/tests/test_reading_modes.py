"""Regression checks for local, non-destructive reading suggestions."""

import unittest

from test_team import Lab  # pylint: disable=import-error
from test_reading import CHILD, PAPER  # pylint: disable=import-error
from reading import _slots  # pylint: disable=import-error


def by_key(rows):
    return {item["slot"]: item for item in rows}


class ReadingChoicesTest(unittest.TestCase):
    def test_review_headings_are_not_quotations(self):
        text = (
            "Search strategy\nWe queried two archives in May.\n"
            "2.2 Eligibility criteria\nOnly English texts were eligible.\n"
            "争议\n研究的对象并不相同。\n展望\n现有文献仍然较少。"
        )
        rows = by_key(_slots(text))
        self.assertEqual(rows["SS"]["quote"], "We queried two archives in May.")
        self.assertEqual(rows["SE"]["quote"], "Only English texts were eligible.")
        self.assertEqual(rows["ND"]["quote"], "研究的对象并不相同。")
        self.assertEqual(rows["NB"]["quote"], "现有文献仍然较少。")

    def test_combined_section_and_methods_last(self):
        result = "Lin et al. observed a rise to 12.5 MPa (see Fig. 3)."
        interpretation = "This may reflect a change in structure."
        method = "We used two controls, i.e. the initial and final states."
        article = (
            "1 Introduction\nA gap remains in the literature.\n"
            f"2.1 Results and Discussion\n{result} {interpretation}\n"
            f"3. Materials & Methods\n{method} See Eq. 2 for the formula.\n"
            "References\nThe expected recovery increased to 92%."
        )
        rows = by_key(_slots(article))
        self.assertEqual(rows["R"]["choices"], [result])
        self.assertEqual(rows["D"]["quote"], interpretation)
        self.assertEqual(rows["M"]["choices"], [method, "See Eq. 2 for the formula."])
        self.assertEqual(rows["I"]["quote"], "A gap remains in the literature.")
        self.assertEqual(rows["SB"]["quote"], "")
        self.assertEqual(rows["F0"]["mode"], "common")

    def test_candidates_are_distinct_verbatim_and_bounded(self):
        text = "摘要\n效率达到 12%。\n结果与讨论\n"
        text += "实际效率提高至 23.5%。" * 4 + "这可能说明条件发生了变化。\n"
        text += "结果：这一段报告了观察到的数值。" + "".join(f"提高至 {i}%。" for i in range(10))
        text += "\n图 2. 图注中提到 99%。"
        rows = by_key(_slots(text))
        self.assertEqual(rows["D"]["quote"], "这可能说明条件发生了变化。")
        self.assertEqual(rows["R"]["quote"], "实际效率提高至 23.5%。")
        self.assertEqual(len(rows["R"]["choices"]), 5)
        for item in rows.values():
            choices = item["choices"]
            self.assertEqual(len(choices), len(set(choices)))
            self.assertTrue(all(passage in text for passage in choices))
        self.assertEqual(rows["F0"]["quote"], "图 2. 图注中提到 99%。")
        self.assertEqual(by_key(_slots("结果\n提高" + "甲" * 1800))["R"]["choices"], [])


class ReadingModesTest(unittest.TestCase):
    def setUp(self):
        lab = Lab()
        self.addCleanup(lab.close)
        app = lab.computer("modes")
        self.client = app.test_client()
        self.index = dict(
            content="本综述关注纤维强度。多数研究支持这一发现。不同研究仍存在分歧。未来研究需扩大样本。"
            "我们检索了三个数据库。独立筛选并纳入六篇文章。比较了偏倚风险。"
            "纳入研究存在异质性。另一种测试仅用于小样本。"
        )
        self.items = {
            "items/PAPER001": PAPER,
            "items/PAPER001/children?limit=100": [CHILD],
            "items/INDEX001/fulltext": self.index,
        }
        app.config["ZOTERO_TEST"] = self.items.__getitem__
        self.assertEqual(self.select()["id"], 1)

    def select(self):
        return self.client.post("/api/zotero/select", json={"key": "PAPER001"}).get_json()

    def info(self, suffix=""):
        return self.client.get("/api/reading/1" + suffix).get_json()

    def test_page_counts_are_distinct_from_source_identity(self):
        self.assertEqual(self.info()["coverage"], "索引范围未知")
        self.index.update(indexedPages=8, totalPages=8)
        self.assertTrue(self.select()["reused"])
        self.assertEqual(self.info()["coverage"], "PDF 索引 · 8/8 页")
        self.index.update(indexedPages=5)
        pid = self.select()["id"]
        new = self.client.get(f"/api/reading/{pid}").get_json()
        self.assertEqual(new["coverage"], "部分索引 · 5/8 页")
        self.assertEqual(self.info()["coverage"], "PDF 索引 · 8/8 页")

    def test_separate_reviews_preserve_old_slots_and_manual_passages(self):
        rows = self.info("?mode=all")["rows"]
        self.assertEqual(rows[:5], self.info()["rows"])
        self.assertEqual([r["mode"] for r in rows[5:]], ["review"] * 4 + ["systematic"] * 5)
        self.assertEqual(self.client.get("/api/reading/1?mode=bad").status_code, 400)
        slots = by_key(rows)
        for key in ("NQ", "NT", "ND", "NB", "SS", "SE", "SB", "SY"):
            self.assertTrue(slots[key]["quote"], key)
        self.assertEqual(slots["SC"]["choices"], [])
        for slot, quote in [
            ("R", "多数研究支持这一发现。"),
            ("ND", slots["ND"]["quote"]),
            ("SC", "另一种测试仅用于小样本。"),
        ]:
            body = dict(slot=slot, quote=quote, actor="评阅人", action="approve",
                        claim="合成核验样例", checked=True, revision=0)
            response = self.client.post("/api/reading/1", json=body)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(self.client.post("/api/reading/1", json=body).status_code, 409)
        for mode, key in (("research", "R"), ("review", "ND"), ("systematic", "SC")):
            fields = by_key(self.info("?mode=" + mode)["rows"])
            self.assertEqual({r["mode"] for r in fields.values()}, {"common", mode})
            self.assertEqual(fields[key]["revision"], 1)
            self.assertTrue(fields[key]["card_id"])
            self.assertEqual(fields[key]["choices"][0], fields[key]["quote"])
        self.assertEqual(len(self.client.get("/api/cards").get_json()), 3)
