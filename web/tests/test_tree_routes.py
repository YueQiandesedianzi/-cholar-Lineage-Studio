"""The local tree routes protect drafts, scope AI requests, and never publish side-effects."""

import os
import unittest
from unittest.mock import patch

from test_team import Lab, cached, fields, send  # pylint: disable=import-error


class TreeRoutesTest(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.addCleanup(self.lab.close)
        self.client = self.lab.computer("tree").test_client()
        workspace = self.client.get("/api/workspace").get_json()
        self.local = dict(project_id=workspace["project_id"], author="林晓", binding=None)
        self.draft = dict(
            id="draft-1", revision=0, section_id=workspace["sections"][0]["id"],
            block_key=None, old_hash=None, base="", original="", start=0, end=0,
            text="private-draft", messages=[{"role": "user", "text": "private-question"}],
        )

    def post(self, verb, payload, expected=200, headers=None):
        response = self.client.post("/api/tree/" + verb, json=payload, headers=headers)
        self.assertEqual(response.status_code, expected, response.data[:300])
        self.assertIn("no-store", response.headers.get("Cache-Control", ""))
        return response.get_json()

    def test_local_reload_and_version_conflict(self):
        payload = dict(self.local, draft=self.draft)
        saved = self.post("save", payload)["draft"]
        self.assertEqual(saved["revision"], 1)
        self.post("save", payload, 409)
        self.assertEqual(self.post("list", self.local)["drafts"], [saved])
        self.assertEqual(self.post("list", dict(self.local, author="周宁"))["drafts"], [])
        self.post("save", dict(self.local, draft=[]), 400)
        self.post("save", dict(self.local, draft=dict(saved, author="周宁")), 409)
        self.assertNotIn(b"private-", self.client.get("/api/workspace").data)
        self.assertNotIn(b"private-", self.client.get("/api/backup/db").data)

    def test_foreign_window_and_wrong_project_never_start_ai(self):
        with patch("tree_ai.ask") as ask:
            for verb in ("list", "save", "ask"):
                self.post(verb, self.local, 403, headers={"Origin": "https://example.org"})
                self.post(verb, self.local, 403, headers={"Sec-Fetch-Site": "cross-site"})
                self.post(verb, dict(self.local, project_id="stale"), 409)
            ask.assert_not_called()

    def test_only_explicit_request_reaches_ai(self):
        query = dict(mode="chat", text="摘录", instruction="解释这一句。")
        payload = dict(self.local, request=query)
        with patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY=""):
            self.assertFalse(self.post("list", self.local)["configured"])
            self.post("ask", payload, 400)
        with patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY="ab" * 16), patch("tree_ai.ask") as ask:
            self.post("save", dict(self.local, draft=self.draft))
            self.assertTrue(self.post("list", self.local)["configured"])
            ask.assert_not_called()
            ask.return_value = {"reply": "建议"}
            self.assertEqual(self.post("ask", payload), {"reply": "建议"})
            ask.assert_called_once_with(query)
            ask.side_effect = ValueError("未完成回答")
            self.post("ask", payload, 400)
        self.assertEqual(self.post("list", self.local)["drafts"][0]["text"], "private-draft")

    def test_team_requires_current_binding_and_keeps_drafts_off_the_remote(self):
        link = self.client.post("/api/team/link", json=fields("lin"))
        self.assertEqual(link.status_code, 200, link.data[:300])
        self.assertEqual(send(self.client, "section", title="引言").status_code, 200)
        state = cached(self.client)
        remote_refs = self.lab.repo.refs.as_dict()
        scope = dict(project_id=state["project"]["project_id"], author=state["member"],
                     binding=state["binding"])
        for override in (dict(author="周宁"), dict(binding=None), dict(binding="expired")):
            for verb in ("list", "save", "ask"):
                self.post(verb, {**scope, **override}, 409)
        self.post("save", dict(scope, draft=self.draft))
        self.assertEqual(len(self.post("list", scope)["drafts"]), 1)
        self.assertEqual(self.post("list", self.local)["drafts"], [])
        self.assertEqual(send(self.client).status_code, 200)
        self.assertEqual(self.lab.repo.refs.as_dict(), remote_refs)
        peer = self.lab.computer("peer").test_client()
        joined = peer.post("/api/team/link", json=fields("zhou"))
        self.assertEqual(joined.status_code, 200, joined.data[:300])
        self.assertNotIn(b"private-", joined.data)
        self.assertEqual(joined.get_json()["project"], state["project"])
