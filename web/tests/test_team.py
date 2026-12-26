"""Two real Flask apps, two SQLite files and a temporary, authenticated smart HTTP service."""

import base64
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from dulwich.repo import Repo
from dulwich.server import DictBackend
from dulwich.web import make_wsgi_chain
from werkzeug.serving import make_server, WSGIRequestHandler

WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB))
from team_git import REF, Branch, Moved, http_client  # pylint: disable=wrong-import-position

PATH = "/org/writing.git"
URL = "https://codeup.aliyun.com" + PATH
KEY = "temporary-test-credential"
CHECKS = ["value", "group", "conditions"]


class Quiet(WSGIRequestHandler):
    def log(self, *args, **kwargs):
        pass


class Lab:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = Repo.init_bare(str(self.root / "remote.git"), mkdir=True)
        self.backend = make_wsgi_chain(DictBackend({PATH: self.repo}))
        self.online = True
        self.server = make_server("127.0.0.1", 0, self.serve, request_handler=Quiet)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.modules = []

    def serve(self, environ, start_response):
        auth = environ.get("HTTP_AUTHORIZATION", "")
        if not self.online:
            start_response("503 Unavailable", [])
            return [b"offline"]
        if auth not in [
            "Basic " + base64.b64encode(f"{user}:{KEY}".encode()).decode()
            for user in ("lin", "zhou")
        ]:
            start_response("401 Unauthorized", [("WWW-Authenticate", 'Basic realm="team"')])
            return [b"denied"]
        return self.backend(environ, start_response)

    def client(self, origin, login, secret):
        assert origin in ("https://codeup.aliyun.com", "https://gitee.com")
        return http_client(f"http://127.0.0.1:{self.server.server_port}", login, secret)

    def computer(self, name):
        module_name = "reviewgit_test_" + name
        spec = importlib.util.spec_from_file_location(module_name, WEB / "app.py")
        module = importlib.util.module_from_spec(spec)
        self.modules.append(module_name)
        sys.modules[module_name] = module
        with patch.dict(os.environ, REVIEWGIT_DB=str(self.root / (name + ".db"))):
            spec.loader.exec_module(module)
        module.app.config.update(TESTING=True, TEAM_TEST_TRANSPORT=self.client)
        return module.app

    def close(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.repo.close()
        for key in self.modules:
            sys.modules.pop(key, None)
        self.temp.cleanup()


def fields(login):
    return {
        "mode": "create" if login == "lin" else "join",
        "url": URL,
        "login": login,
        "member": "林晓" if login == "lin" else "周宁",
        "secret": KEY,
        "confirmed": True,
        "request_id": secrets.token_hex(16),
        "title": "协作实验",
        "empty": True,
    }


def cached(client):
    return client.get("/api/team").get_json()


def send(client, action=None, request_id=None, **data):
    state = cached(client)
    body = {
        "project_id": state["project"]["project_id"],
        "binding": state["binding"],
        "secret": KEY,
    }
    if action:
        body["command"] = {
            "action": action,
            "data": data,
            "request_id": request_id or secrets.token_hex(16),
        }
    return client.post("/api/team/sync", json=body)


class TeamTest(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.addCleanup(self.lab.close)
        self.a = self.lab.computer("a").test_client()
        self.b = self.lab.computer("b").test_client()

    def success(self, response):
        self.assertIn(response.status_code, (200, 201), response.data[:200])
        self.assertNotIn(KEY.encode(), response.data)
        return response.get_json()

    def pair(self):
        self.success(self.a.post("/api/team/link", json=fields("lin")))
        for title in ("引言", "方法"):
            self.success(send(self.a, "section", title=title))
        self.success(
            send(
                self.a,
                "evidence",
                title="来源",
                claim="组间比较",
                excerpt="实验组为 10 MPa。",
                section_ids=[1, 2],
            )
        )
        self.success(self.b.post("/api/team/link", json=fields("zhou")))

    def draft(self, client, sid, text):
        state = cached(client)
        return dict(
            section_id=sid,
            section_title=state["project"]["sections"][sid - 1]["title"],
            text=text + " [证据 #1]",
            block_key=None,
            old_hash=None,
            mr_id=None,
            proofs={"1": state["cards"][0]["revision"]},
        )

    def decision(self, client, mid, action="review", **details):
        review = next(r for r in cached(client)["project"]["reviews"] if r["id"] == mid)
        if action == "review":
            details.setdefault("checks", CHECKS)
            details.setdefault("verdict", "approve")
        return send(client, action, mr_id=mid, signature=review["preview"]["signature"], **details)

    def test_comment_history_and_version_guard(self):
        self.pair()
        a, b = self.a, self.b
        initial = self.draft(a, 1, "第一句")
        mid = self.success(send(a, "submit", **initial))["result"]["mr_id"]
        review = self.success(send(b))["project"]["reviews"][0]
        self.assertEqual(self.decision(b, mid, "comment", reason="  ").status_code, 400)
        self.success(self.decision(b, mid, "comment", reason="请核对组别"))
        project = self.success(send(a))["project"]
        self.assertEqual(project["reviews"][0]["status"], "open")
        self.assertEqual(project["timeline"][-1]["reason"], "请核对组别")
        updated = initial.copy()
        updated.update(text="实验组 [证据 #1]", mr_id=mid,
                       block_key=review["block_key"], old_hash=review["proposal"]["hash"])
        self.success(send(a, "submit", **updated))
        self.assertEqual(self.decision(b, mid, "comment", reason="过期意见").status_code, 409)
        self.success(send(b))
        self.success(self.decision(b, mid))
        self.success(self.decision(b, mid, "comment", reason="组别已确认"))
        self.success(self.decision(b, mid, "merge"))
        history = self.success(send(a))["project"]["timeline"]
        self.assertEqual(history, cached(b)["project"]["timeline"])
        self.assertEqual([e["action"] for e in history],
                         ["submit", "comment", "submit", "review", "comment", "merge"])
        self.assertTrue(all(e["at"] for e in history))
        self.assertEqual(history[0]["source"], history[1]["source"])
        self.assertEqual(history[2]["before"], initial["text"])
        self.assertEqual(history[-1]["before"], "")
        self.assertEqual(history[-1]["actor"], "周宁")
        self.assertEqual(history[-1]["author"], "林晓")

    def test_two_authors_round_trip(self):
        self.pair()
        a, b = self.a, self.b
        first = self.success(send(a, "submit", **self.draft(a, 1, "林稿")))["result"]["mr_id"]
        second = self.success(send(b, "submit", **self.draft(b, 2, "周稿")))["result"]["mr_id"]
        self.assertEqual(self.decision(a, first).status_code, 403)
        self.assertEqual(self.decision(b, first, checks=[]).status_code, 400)
        self.success(self.decision(b, first))
        self.success(send(a))
        self.success(self.decision(a, second))
        self.success(self.decision(b, first, "merge"))
        self.success(self.decision(a, second, "merge"))
        self.success(send(b))
        self.assertEqual(cached(a)["project"], cached(b)["project"])
        project = cached(a)["project"]
        self.assertEqual(project["head"], 3)
        self.assertEqual(len(project["blocks"]), 2)
        export = "/api/team/export/3.md?project_id=" + project["project_id"]
        content = a.get(export).get_data(as_text=True)
        self.assertIn("林稿", content)
        self.assertIn("周稿", content)
        self.assertEqual(content, b.get(export).get_data(as_text=True))
        self.assertNotIn("周稿", b.get(export.replace("/3.", "/2.")).get_data(as_text=True))
        self.assertTrue(all(not c.get("/api/workspace").get_json()["blocks"] for c in (a, b)))
        self.assertNotIn(KEY.encode(), a.get("/api/backup/db").data)
        self.assertNotIn(
            KEY, json.dumps(Branch(self.lab.client("https://gitee.com", "lin", KEY), PATH).read())
        )
        self.assertEqual([REF], list(self.lab.repo.refs.as_dict()))

    def test_return_conflict_revise_and_stale_approval(self):
        self.pair()
        a, b = self.a, self.b
        left = self.draft(a, 1, "左")
        right = self.draft(b, 1, "右")
        mid = self.success(send(a, "submit", **left))["result"]["mr_id"]
        bid = self.success(send(b, "submit", **right))["result"]["mr_id"]
        self.success(self.decision(b, mid, verdict="request_changes", reason="补实验组"))
        review = self.success(send(a))["project"]["reviews"][1]
        self.assertEqual(review["status"], "needs_changes")
        left.update(
            text="左修订 [证据 #1]",
            mr_id=mid,
            block_key=review["block_key"],
            old_hash=review["proposal"]["hash"],
        )
        self.success(send(a, "submit", **left))
        self.assertEqual(self.decision(b, mid).status_code, 409)
        self.success(send(b))
        self.success(self.decision(b, mid))
        self.success(self.decision(a, bid))
        self.success(self.decision(b, mid, "merge"))
        self.assertEqual(self.decision(a, bid, "merge").status_code, 409)
        current = cached(b)["project"]["reviews"][0]
        self.assertEqual(current["preview"]["conflict_count"], 1)
        right.update(
            text="左修订与右 [证据 #1]",
            mr_id=bid,
            block_key=current["block_key"],
            old_hash=current["proposal"]["hash"],
        )
        self.assertEqual(send(b, "submit", **right).status_code, 409)
        right["resolved_against"] = current["preview"]["changes"][0]["ours_hash"]
        self.success(send(b, "submit", **right))
        self.assertEqual(self.decision(b, bid, "merge").status_code, 409)
        self.success(send(a))
        self.success(self.decision(a, bid))
        self.success(self.decision(a, bid, "merge"))
        self.assertEqual(
            self.success(send(b))["project"]["blocks"][0]["content"]["text"], right["text"]
        )

    def test_offline_repeat_and_rollback(self):
        self.pair()
        rid = secrets.token_hex(16)
        payload = self.draft(self.a, 1, "保留")
        before = cached(self.a)
        old = self.lab.repo.refs[REF]
        self.lab.online = False
        self.assertEqual(send(self.a, "submit", rid, **payload).status_code, 503)
        self.assertEqual(before, cached(self.a))
        self.lab.online = True
        after = self.success(send(self.a, "submit", rid, **payload))
        retry = self.success(send(self.a, "submit", rid, **payload))
        self.assertTrue(retry["result"]["replay"])
        self.assertEqual(after["sequence"], retry["sequence"])
        self.assertEqual(send(self.a, "section", rid, title="新章").status_code, 409)
        self.lab.repo.refs[REF] = old
        self.assertEqual(send(self.a).status_code, 409)
        self.assertEqual(cached(self.a)["sequence"], after["sequence"])

    def test_concurrent_ref_and_invalid_credentials(self):
        a, b = self.a, self.b
        for url in (
            "https://lin:key@gitee.com/org/writing.git",
            "http://gitee.com/org/a",
            "https://gitee.com/org/../writing",
            "https://codeup.aliyun.com/org/a?x=1",
        ):
            self.assertEqual(
                a.post("/api/team/link", json=dict(fields("lin"), url=url)).status_code, 400
            )
        self.assertEqual(
            a.post("/api/team/link", json=dict(fields("lin"), secret="bad")).status_code, 403
        )
        self.assertEqual(
            a.post(
                "/api/team/link", json=fields("lin"), headers={"Origin": "https://other.example"}
            ).status_code,
            403,
        )
        self.pair()
        remote = Branch(self.lab.client("https://codeup.aliyun.com", "lin", KEY), PATH)
        stale = remote.read()
        self.success(send(b, "section", title="第三章"))
        with self.assertRaises(Moved):
            remote.publish(stale)
        self.assertEqual(self.success(send(a))["project"]["sections"][-1]["title"], "第三章")
        self.assertEqual(send(a, "section", title="不合法", secret=KEY).status_code, 400)

    def test_preview_scope_and_dedicated_branch(self):
        a, b = self.a, self.b
        self.success(a.post("/api/papers", json={"title": "私密资料", "abstract": "不共享的摘要"}))
        preview = self.success(a.get("/api/team/preview"))
        self.assertNotIn("私密资料", str(preview))
        info = dict(
            fields("lin"),
            empty=False,
            preview_hash=preview["fingerprint"],
            url="https://gitee.com/org/writing.git",
        )
        self.success(a.post("/api/sections", json={"title": "新增"}))
        self.assertEqual(a.post("/api/team/link", json=info).status_code, 409)
        info["preview_hash"] = self.success(a.get("/api/team/preview"))["fingerprint"]
        self.success(a.post("/api/team/link", json=info))
        self.assertEqual(b.post("/api/team/link", json=fields("lin")).status_code, 409)
        project = self.success(b.post("/api/team/link", json=fields("zhou")))
        self.assertEqual(len(project["project"]["sections"]), 5)
        self.assertEqual(project["papers"], [])
        self.assertNotIn("私密资料", str(project))

    def test_rebase_concurrent_publication_and_lost_reply(self):
        self.pair()
        a, b = self.a, self.b
        # Keep an unrelated default branch intact while a different chapter wins the first race.
        base = self.lab.repo.refs[REF]
        self.lab.repo.refs[b"refs/heads/main"] = base
        original = Branch.publish
        pending = [self.draft(b, 2, "方法")]

        def interleave(remote, journal):
            if pending:
                self.success(send(b, "submit", **pending.pop()))
            original(remote, journal)

        with patch.object(Branch, "publish", interleave):
            update = self.success(send(a, "submit", **self.draft(a, 1, "引言")))
        self.assertEqual(len(update["project"]["reviews"]), 2)
        self.assertEqual(self.lab.repo.refs[b"refs/heads/main"], base)

        def drop_reply(remote, journal):
            original(remote, journal)
            raise ConnectionError("simulated failure after push " + KEY)

        rid = secrets.token_hex(16)
        with patch.object(Branch, "publish", drop_reply):
            failed = send(a, "section", rid, title="补充材料")
            self.assertEqual(failed.status_code, 503)
            self.assertNotIn(KEY.encode(), failed.data)
        self.assertEqual(len(cached(a)["project"]["sections"]), 2)
        reply = self.success(send(a, "section", rid, title="补充材料"))
        self.assertTrue(reply["result"]["replay"])
        self.assertEqual(len(reply["project"]["sections"]), 3)
        self.assertEqual(reply["project"], self.success(send(b))["project"])

    def test_name_collision_and_foreign_cache(self):
        a, b = self.a, self.b
        created = self.success(a.post("/api/team/link", json=fields("lin")))
        duplicate = dict(fields("zhou"), member="林晓")
        self.assertEqual(b.post("/api/team/link", json=duplicate).status_code, 409)
        self.assertFalse(cached(b)["linked"])
        self.success(b.post("/api/team/link", json=fields("zhou")))
        wrong = {
            "binding": created["binding"],
            "project_id": created["project"]["project_id"],
            "secret": KEY,
        }
        self.assertEqual(b.post("/api/team/sync", json=wrong).status_code, 409)
        self.assertEqual(self.success(send(a))["sequence"], 2)

    def test_corrupt_journal_and_missing_branch_keep_cache(self):
        self.pair()
        before = cached(self.a)
        remote = Branch(self.lab.client("https://codeup.aliyun.com", "lin", KEY), PATH)
        journal = remote.read()
        journal["events"].append({"action": "unknown"})
        remote.publish(journal)
        self.assertIn(send(self.a).status_code, (400, 409))
        self.assertEqual(before, cached(self.a))
        del self.lab.repo.refs[REF]
        self.assertEqual(send(self.a).status_code, 409)
        self.assertEqual(before, cached(self.a))
