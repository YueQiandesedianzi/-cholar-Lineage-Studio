"""Exercise local reading and portable outlines without a live library or a paid model."""

import json
import unittest
from unittest.mock import MagicMock, patch

from test_team import CHECKS, Lab, cached, fields, send  # pylint: disable=import-error

PAPER = {
    "key": "PAPER001",
    "data": {"title": "测试论文", "date": "2025", "abstractNote": "仅作摘要使用。"},
}
CHILD = {"key": "INDEX001", "data": {"itemType": "attachment", "contentType": "application/pdf"}}
ORIGINAL = "试验采用 5 个薄膜样本。"
FINDING = "室温下对照组的拉伸强度恢复至初始值的 60%。"
CAPTION = "Figure 2. Strength versus time."
ARTICLE = "\n".join([ORIGINAL, FINDING, CAPTION, "不应发送的最后一段。"])


class ReadingTest(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.addCleanup(self.lab.close)
        self.app = self.lab.computer("reading")
        self.db = self.app.test_client()
        self.items = {
            "items/PAPER001": PAPER,
            "items/PAPER001/children?limit=100": [CHILD],
            "items/INDEX001/fulltext": dict(content=ARTICLE, indexedPages=3, totalPages=4),
        }
        self.app.config["ZOTERO_TEST"] = self.items.__getitem__
        self.ok(self.db.get("/api/workspace"))

    def ok(self, response):
        self.assertIn(response.status_code, [200, 201], response.get_data(as_text=True)[:450])
        return response.get_json()

    def pick(self):
        return self.ok(self.db.post("/api/zotero/select", json={"key": "PAPER001"}))

    def review(self, action, revision=0, **extra):
        data = dict(actor="陈", slot="R", quote=FINDING, action=action, revision=revision)
        return self.db.post("/api/reading/1", json={**data, **extra})

    def test_local_only_and_get_transport(self):
        self.assertEqual(
            self.db.get("/api/zotero/items", headers={"Origin": "https://example.org"}).status_code,
            403,
        )
        for key in ("http://example.org", "../paper", [], None):
            self.assertEqual(self.db.post("/api/zotero/select", json={"key": key}).status_code, 400)
        self.app.config.pop("ZOTERO_TEST")
        client = MagicMock()
        response = client.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps([PAPER]).encode()
        with patch("reading.http.client.HTTPConnection", return_value=client) as transport:
            rows = self.ok(self.db.get("/api/zotero/items?q=H%26A&collection=FOLDER01"))
            self.assertEqual(rows["items"][0]["title"], "测试论文")
            transport.assert_called_once_with("127.0.0.1", 23119, timeout=6)
            method, url = client.request.call_args.args
            self.assertEqual(method, "GET")
            self.assertTrue(url.startswith("/api/users/0/collections/FOLDER01/items/top?"))
            self.assertIn("q=H%26A", url)
            client.request.side_effect = ConnectionRefusedError
            self.assertEqual(self.db.get("/api/zotero/items").status_code, 503)

    def test_managed_pdf_only_and_no_stale_preview(self):
        self.pick()
        url = "/api/reading/1/pdf"
        headers = {"X-ReviewGit-Preview": "1"}
        self.assertEqual(self.db.get(url).status_code, 403)
        location = "items/INDEX001/file/view/url"
        path = self.lab.root / "storage" / "INDEX001" / "article.pdf"
        path.parent.mkdir(parents=True)
        for uri in (
            "https://example.com",
            "file://remote/path",
            (self.lab.root / "outside.pdf").as_uri(),
        ):
            self.items[location] = uri
            self.assertEqual(self.db.get(url, headers=headers).status_code, 422)
        self.items[location] = path.as_uri()
        path.write_bytes(b"Not a PDF")
        self.assertEqual(self.db.get(url, headers=headers).status_code, 422)
        path.write_bytes(b"%PDF-1.7")
        response = self.db.get(url, headers=headers)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.items["items/INDEX001/fulltext"] = {"content": ARTICLE + "New version"}
        self.assertEqual(self.db.get(url, headers=headers).status_code, 409)

    def test_snapshots_and_fallback(self):
        self.assertFalse(self.pick()["reused"])
        self.assertTrue(self.pick()["reused"])
        self.items["items/INDEX001/fulltext"] = {"content": ARTICLE + "补充说明"}
        self.assertEqual(self.pick()["id"], 2)
        self.items["items/INDEX001/fulltext"] = {}
        self.assertEqual(self.pick()["id"], 3)
        papers = self.ok(self.db.get("/api/papers"))
        self.assertEqual([p["kind"] for p in papers], ["摘要", "全文索引", "部分索引"])
        self.assertEqual(papers[-1]["full_text"], ARTICLE)
        self.items["items/PAPER001"] = {"key": "PAPER001", "data": {"title": "空文献"}}
        self.assertEqual(
            self.db.post("/api/zotero/select", json={"key": "PAPER001"}).status_code, 422
        )
        self.assertEqual(self.ok(self.db.get("/api/papers")), papers)

    def test_verbatim_human_confirmation_and_bounded_analysis(self):
        self.pick()
        data = self.ok(self.db.get("/api/reading/1"))
        self.assertEqual([r["slot"] for r in data["rows"]], ["I", "M", "R", "D", "F0"])
        self.assertEqual(data["rows"][-1]["quote"], CAPTION)
        self.assertEqual(self.review("approve", claim="缺少勾选").status_code, 400)
        self.assertEqual(
            self.review("approve", quote="补造结果", checked=True, claim="内容").status_code, 400
        )
        with patch("reading._analysis", return_value="室温下为 60%。") as model:
            self.assertFalse(self.ok(self.review("analyze"))["cached"])
            self.assertTrue(self.ok(self.review("analyze", 1))["cached"])
            self.assertEqual(model.call_count, 1)
            payload = model.call_args.args[0]
            self.assertEqual(set(payload), {"quote", "field", "goal", "feedback"})
            self.assertEqual(payload["quote"], FINDING)
            self.assertEqual(self.review("suggest", 1, note="旧版本").status_code, 409)
            self.ok(self.review("suggest", 2, note="补充对照组"))
            self.ok(self.review("analyze", 3, note="补充对照组"))
            self.assertEqual(model.call_count, 2)
        self.assertEqual(self.ok(self.db.get("/api/cards")), [])
        approved = self.ok(self.review("approve", 4, checked=True, claim="室温下对照组为 60%。"))
        self.assertTrue(approved["card_id"])
        self.ok(self.review("approve", 5, checked=True, claim="修订后的转述"))
        cards = self.ok(self.db.get("/api/cards"))
        self.assertEqual([x["claim"] for x in cards], ["室温下对照组为 60%。", "修订后的转述"])
        self.assertEqual(cards[0]["excerpt"], FINDING)
        self.assertTrue(self.ok(self.db.get("/api/consistency"))["ok"])

    def test_paragraph_plan_scope_and_remote_review(self):
        self.pick()
        self.ok(self.review("approve", claim="恢复至 60%。", checked=True))
        sub = self.ok(self.db.post("/api/sections", json=dict(title="测试小节", parent_id=3)))["id"]
        para = dict(parent_id=sub, title="段落标题", actor="林晓")
        invalid = dict(role="argument", cases=[dict(source=1, caption="无图号")])
        self.assertEqual(
            self.db.post("/api/sections", json=dict(para, plan=invalid)).status_code, 400
        )
        invalid["cases"] = [dict(source=584)]
        self.assertEqual(
            self.db.post("/api/sections", json=dict(para, plan=invalid)).status_code, 409
        )
        plan = dict(
            role="argument",
            point="对照条件很重要。",
            cases=[dict(source=1, figure="图2", caption="强度变化")],
        )
        paragraph = self.ok(self.db.post("/api/sections", json=dict(para, plan=plan)))["id"]
        self.assertTrue(self.ok(self.db.get("/api/consistency"))["ok"])
        preview = self.ok(self.db.get("/api/team/preview"))
        shared = json.dumps(preview["snapshot"], ensure_ascii=False)
        self.assertNotIn("不应发送", shared)
        self.assertNotIn("INDEX001", shared)
        self.assertIn("强度变化", shared)
        self.assertNotIn("PAPER001", shared)
        a = self.db
        b = self.lab.computer("second").test_client()
        self.ok(
            a.post(
                "/api/team/link",
                json=dict(fields("lin"), empty=False, preview_hash=preview["fingerprint"]),
            )
        )
        team = self.ok(b.post("/api/team/link", json=fields("zhou")))
        node = next(s for s in team["project"]["sections"] if s["id"] == paragraph)
        self.assertEqual(node["level"], 3)
        edit = dict(
            id=paragraph,
            previous=node["plan"],
            old_title=node["title"],
            title="改后标题",
            plan=dict(plan, assessment="已补评价"),
        )
        self.ok(send(b, "plan", **edit))
        self.assertEqual(send(a, "plan", **edit).status_code, 409)
        state = self.ok(send(a))
        self.assertIn("已补评价", str(state))
        self.assertEqual(state["cards"][0]["revision"], team["cards"][0]["revision"])
        draft = dict(
            section_id=paragraph,
            section_title="改后标题",
            text="实测值 [证据 #1]",
            block_key=None,
            old_hash=None,
            mr_id=None,
            proofs={"1": state["cards"][0]["revision"]},
        )
        mid = self.ok(send(a, "submit", **draft))["result"]["mr_id"]
        review = self.ok(send(b))["project"]["reviews"][0]
        reviewed = self.ok(
            send(
                b,
                "review",
                mr_id=mid,
                signature=review["preview"]["signature"],
                verdict="approve",
                checks=CHECKS,
            )
        )
        self.ok(
            send(
                b,
                "merge",
                mr_id=mid,
                signature=reviewed["project"]["reviews"][0]["preview"]["signature"],
            )
        )
        self.ok(send(a))
        self.assertEqual(cached(a)["project"], cached(b)["project"])
        url = "/api/team/export/2.md?project_id=" + state["project"]["project_id"]
        content = a.get(url).get_data(as_text=True)
        self.assertIn("## 结果\n\n### 测试小节\n\n实测值", content)
        self.assertNotIn("改后标题", content)
        self.assertEqual(content, b.get(url).get_data(as_text=True))
        self.ok(send(a, "section", title="小结", parent_id=sub, plan={"role": "closing"}))
        self.assertIn("小结", str(self.ok(send(b))["project"]["sections"]))
