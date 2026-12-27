"""The writing bridge never needs an online model or a real API key in tests."""

import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tree_ai  # pylint: disable=wrong-import-position

KEY = "0a" * 12
REQUEST = {"mode": "chat", "text": "选中的句子。", "instruction": "两组条件一致吗？"}
TURN = {"role": "assistant", "text": "两组的循环次数不同。"}


class TreeRelayTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY=KEY)
        env.start()
        self.addCleanup(env.stop)
        transport = patch("tree_ai.http.client.HTTPConnection")
        self.transport = transport.start()
        self.addCleanup(transport.stop)
        self.conn = self.transport.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = json.dumps(
            {"reply": " 可分开报告。 ", "metadata": "private"}
        ).encode()

    def test_fixed_origin_and_exact_payload(self):
        self.assertTrue(tree_ai.configured())
        self.transport.assert_not_called()
        payload = dict(REQUEST, context="限于这两组", history=[TURN])
        self.assertEqual(tree_ai.ask(payload), {"reply": "可分开报告。"})
        self.transport.assert_called_once_with("127.0.0.1", 23121, timeout=55)
        method, path, body, headers = self.conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/write"))
        self.assertEqual(json.loads(body), payload)
        self.assertEqual(headers, {
            "Content-Type": "application/json", "Authorization": "Bearer " + KEY,
        })
        self.conn.close.assert_called_once()

    def test_unconfigured_or_invalid_credential(self):
        for bad in ("", KEY[:-1], KEY + "中", KEY + "\n"):
            with patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY=bad):
                self.assertFalse(tree_ai.configured())
                with self.assertRaisesRegex(ValueError, "密钥"):
                    tree_ai.ask(REQUEST)
        self.transport.assert_not_called()

    def test_reject_extra_or_oversized_fields_before_transport(self):
        for overrides in (
            {"url": "https://example.invalid"}, {"mode": "ask"},
            {"text": "  "}, {"text": "字" * 6001}, {"instruction": "x" * 1601},
            {"context": "x" * 6001}, {"context": False}, {"text": "\ud800"},
            {"history": None}, {"history": [TURN] * 13},
            {"history": [dict(TURN, role="system")]}, {"history": [dict(TURN, id=42)]},
            {"history": [dict(TURN, text="x" * 4001)]},
            {"history": [dict(TURN, text="x" * 4000)] * 4 + [TURN]},
            {"mode": "rewrite", "history": [TURN]},
        ):
            with self.assertRaises(ValueError):
                tree_ai.ask({**REQUEST, **overrides})
        self.transport.assert_not_called()

    def test_template_without_history_and_unicode_limits(self):
        self.response.read.return_value = json.dumps({"reply": "📝" * 4000}).encode()
        payload = dict(REQUEST, mode="rewrite", text="📝" * 6000, context="")
        self.assertEqual(tree_ai.ask(payload)["reply"], "📝" * 4000)
        self.assertNotIn("history", json.loads(self.conn.request.call_args.args[2]))

    def test_redirect_and_error_bodies_never_forwarded(self):
        for status in (302, 400, 403, 413, 502, 504):
            self.response.status = status
            self.response.read.return_value = b'{"error":"private"}'
            with self.assertRaises(ValueError) as caught:
                tree_ai.ask(REQUEST)
            self.assertNotIn("private", str(caught.exception))
        self.response.read.assert_not_called()
        self.assertEqual(self.conn.request.call_count, 6)
        self.assertEqual(self.conn.close.call_count, 6)

    def test_malformed_and_oversized_replies(self):
        for value in (b"[", b"null", b"\xff", b'{"reply":"  "}', b'{"reply":42}',
                      b'{"reply":"\\ud800"}', json.dumps({"reply": "x" * 4001}).encode(),
                      b'{"reply":"ok"}' + b" " * 65536):
            self.response.read.return_value = value
            with self.assertRaisesRegex(ValueError, "格式"):
                tree_ai.ask(REQUEST)
        self.response.read.assert_called_with(65537)

    def test_safe_transport_errors(self):
        for error in (TimeoutError("private"), ConnectionRefusedError("private")):
            self.conn.getresponse.side_effect = error
            with self.assertRaises(ValueError) as caught:
                tree_ai.ask(REQUEST)
            self.assertNotIn("private", str(caught.exception))
        self.assertEqual(self.conn.close.call_count, 2)
