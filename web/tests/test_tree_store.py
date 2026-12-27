"""Local-only edit branches survive reconnects without modifying shared history."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collaboration import ApiError  # pylint: disable=wrong-import-position
from tree_store import list_drafts, save_draft  # pylint: disable=wrong-import-position


def draft(**changes):
    # '🔍' occupies two UTF-16 units, even though Python len counts it as one.
    data = dict(id="branch-1", revision=0, section_id=8, block_key="block:13",
                old_hash="hash", base="🔍同句。同句。", start=5, end=8,
                original="同句。", text="第二句。", title="限定范围", template="比较",
                messages=[{"role": "user", "content": "这句话的依据是什么？"}])
    data.update(changes)
    return data


class DraftStoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "article.db"
        self.scope = (self.db, "project", "林晓")

    def test_reopen_and_isolate(self):
        self.db.write_bytes(b"shared project")
        first = save_draft(*self.scope, draft())
        self.assertEqual(first["revision"], 1)
        self.assertEqual(list_drafts(*self.scope), [first])
        self.assertEqual(list_drafts(self.db, "project", "周宁"), [])
        self.assertEqual(list_drafts(self.db, "project2", "林晓"), [])
        self.assertEqual(list_drafts(str(self.db) + ".copy", "project", "林晓"), [])
        save_draft(self.db, "project", "周宁", draft(text="另一人的版本"))
        save_draft(self.db, "project2", "林晓", draft(text="另一项目的版本"))
        self.assertEqual(list_drafts(*self.scope), [first])
        self.assertEqual(self.db.read_bytes(), b"shared project")
        self.assertTrue(Path(str(self.db) + ".tree.sqlite3").exists())

    def test_parallel_branches_and_append_history(self):
        first = save_draft(*self.scope, draft())
        child = save_draft(*self.scope, draft(id="child", parent_id=first["id"]))
        messages = first["messages"] + [{"role": "assistant", "text": "需核实。"}]
        next_edit = save_draft(*self.scope, dict(first, messages=messages, text="保留条件。"))
        linked = save_draft(*self.scope, dict(id="branch-1", revision=2, mr_id=7))
        self.assertEqual(linked["revision"], 3)
        self.assertEqual(linked["created_at"], first["created_at"])
        self.assertEqual(linked["messages"], messages)
        self.assertEqual(linked["text"], next_edit["text"])
        self.assertEqual(linked["mr_id"], 7)
        self.assertCountEqual(list_drafts(*self.scope), [child, linked])

    def test_two_windows_cannot_overwrite(self):
        initial = save_draft(*self.scope, draft())

        def persist(text):
            try:
                return save_draft(*self.scope, dict(initial, text=text))
            except ApiError as error:
                return error.status

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(persist, ["第一窗口", "第二窗口"]))
        self.assertEqual(results.count(409), 1)
        results.remove(409)
        self.assertEqual(list_drafts(*self.scope), results)
        with self.assertRaises(ApiError) as caught:
            save_draft(*self.scope, draft())
        self.assertEqual(caught.exception.status, 409)

    def test_cannot_lose_history_or_retarget_duplicate_quote(self):
        original = save_draft(*self.scope, draft())
        for patch in (dict(messages=[]), dict(messages=[dict(role="user", text="改写历史")]),
                      dict(start=2, end=5), dict(old_hash="moved"), dict(section_id=12),
                      dict(author="周宁"), dict(project_id="new")):
            with self.subTest(patch=patch), self.assertRaises(ApiError) as caught:
                save_draft(*self.scope, dict(original, **patch))
            self.assertEqual(caught.exception.status, 409)
        self.assertEqual(list_drafts(*self.scope), [original])

    def test_empty_section_and_malformed_input(self):
        for patch in (
            dict(start=1, end=1, original=""), dict(start=0, end=1),
            dict(start=-1), dict(end=9), dict(end=True), dict(original="错句。"),
            dict(revision=False), dict(parent_id="branch-1"), dict(section_id=None),
            dict(messages=[{"role": "system", "text": "test"}]), dict(messages=[[]]),
            dict(text="\ud800"), dict(id=""), dict(note="x" * 4001),
        ):
            with self.subTest(field=list(patch)), self.assertRaises(ApiError) as caught:
                save_draft(*self.scope, draft(**patch))
            self.assertEqual(caught.exception.status, 400)
        self.assertEqual(list_drafts(*self.scope), [])
        initial = save_draft(*self.scope, draft(
            block_key=None, old_hash=None, base="", original="", start=0, end=0, text="新内容。"
        ))
        self.assertEqual(list_drafts(*self.scope), [initial])
