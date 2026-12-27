# -*- coding: utf-8 -*-
"""真实进程/HTTP 冒烟测试；数据库放在临时目录，不读取正式演示库。"""

import json
import os
import hashlib
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from urllib.parse import urlsplit
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]


class CollaborationHttpSmokeTest(unittest.TestCase):
    def request(self, path, method="GET", payload=None):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path, data=body, method=method,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            content = response.read()
            self.assertEqual(response.status, 200 if method == "GET" else response.status)
        return json.loads(content.decode("utf-8"))

    @unittest.skipUnless((ROOT / "web/evidence_demo/static/vendor/pdf.worker.min.mjs").is_file(),
                         "Full distribution requires a checkout with the bundled PDF viewer")
    def test_distribution_includes_entrypoint_scripts_and_docs(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, "scripts/package.py", "--output-dir", temp],
                           cwd=ROOT, check=True, capture_output=True)
            root = Path(temp) / "reviewgit-plugin/reviewgit"
            for file in ("README.md", "scripts/launch.py", "web/writing.py", "web/reading.py",
                         "web/tree_api.py", "web/tree_ai.py", "web/tree_store.py",
                         "web/static/tree.js", "web/static/tree-editor.js", "web/static/tree.css",
                         "web/templates/workbench.html", "web/static/workbench.js",
                         "web/terminology.py", "web/static/language.js", "web/static/sentence.js",
                         "web/static/pdf-worker-compat.mjs", "web/static/language.css",
                         "web/static/workbench.css", "web/static/study.js", "web/static/study.css",
                         "web/static/team.js", "web/team_api.py", "dsh-plugin/analysis.js",
                         "web/team_git.py", "web/team_model.py", "docs/workbench-reference.md"):
                self.assertEqual((root / file).read_bytes(), (ROOT / file).read_bytes())

            with ZipFile(Path(temp) / "reviewgit-plugin.zip") as archive:
                archive.extractall(Path(temp) / "unpacked")
            self.check_packaged_docs(Path(temp) / "unpacked/reviewgit-plugin")

    def check_packaged_docs(self, package):
        landing = (package / "README.md").read_text(encoding="utf-8")
        self.assertEqual(landing.splitlines()[0], "# ReviewGit")
        self.assertIn("](reviewgit/README.md", landing)
        readme = package / "reviewgit/README.md"
        self.assertEqual(readme.read_text(encoding="utf-8").splitlines()[0], "# ReviewGit")
        package = package.resolve()
        linked = set()
        for doc in package.rglob("*.md"):
            # Only local inline Markdown links and images belong to the archive.
            for target in re.findall(r"\]\(([^\s)]+)\)", doc.read_text(encoding="utf-8")):
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path:
                    continue
                path = (doc.parent / url.path).resolve()
                self.assertTrue(path.is_relative_to(package) and path.exists(),
                                f"{doc.relative_to(package)} -> {target}")
                linked.add(path)
        for folder in ("assets", "docs/assets"):
            for path in (package / "reviewgit" / folder).rglob("*"):
                if path.suffix.lower() in {".svg", ".png", ".webp", ".jpg", ".jpeg"}:
                    self.assertIn(path.resolve(), linked, f"未引用的文档图片 {path.name}")

    def test_seed_refuses_existing_database(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "existing.sqlite3"
            database.write_bytes(b"keep my work")
            result = subprocess.run(
                [sys.executable, "web/seed.py"], cwd=ROOT, check=False,
                env=dict(os.environ, REVIEWGIT_DB=str(database)), capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(database.read_bytes(), b"keep my work")

    def test_real_launch_page_and_branch_review_merge_tag(self):
        with tempfile.TemporaryDirectory(prefix="reviewgit-http-smoke-") as directory:
            formal_db = ROOT / "web" / "reviewgit.db"
            formal_hash_before = hashlib.sha256(formal_db.read_bytes()).hexdigest() if formal_db.exists() else None
            environment = os.environ.copy()
            environment["REVIEWGIT_DB"] = os.path.join(directory, "http.sqlite3")
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            self.base_url = "http://127.0.0.1:%d" % port
            log_path = os.path.join(directory, "server.log")
            with open(log_path, "wb") as log:
                process = subprocess.Popen(
                    [sys.executable, "scripts/launch.py", "--port", str(port)],
                    cwd=str(ROOT), env=environment, stdout=log, stderr=subprocess.STDOUT,
                )
                try:
                    ready = False
                    for _ in range(80):
                        if process.poll() is not None:
                            break
                        try:
                            with urllib.request.urlopen(self.base_url + "/", timeout=1) as response:
                                html = response.read().decode("utf-8")
                            self.assertIn("和同伴一起写文献综述", html)
                            self.assertIn('href="/classic"', html)
                            for asset in ("/static/workbench.js", "/static/workbench.css",
                                          "/static/tree.js", "/static/tree-editor.js", "/static/tree.css",
                                          "/static/studio.js", "/static/studio.css",
                                          "/static/advanced.css"):
                                with urllib.request.urlopen(self.base_url + asset, timeout=2) as response:
                                    self.assertGreater(len(response.read()), 1000)
                            with urllib.request.urlopen(self.base_url + "/classic", timeout=2) as response:
                                classic = response.read().decode("utf-8")
                                self.assertIn('data-tab="collaboration"', classic)
                                self.assertIn("async function resolveConflict(", classic)
                                self.assertIn("返回写作台", classic)
                            for page in (html, classic):
                                self.assertIn("<title>ReviewGit · ", page)
                                brand = re.search(r'<a class="brand"[^>]*>(.*?)</a', page, re.S)
                                self.assertIsNotNone(brand)
                                self.assertEqual(re.sub(r"<[^>]+>", "", brand[1]).strip(), "ReviewGit")
                            for path in ("/static/benchmark/index.html", "/demo/"):
                                with urllib.request.urlopen(self.base_url + path, timeout=2) as response:
                                    self.assertIn("<title>ReviewGit · ", response.read().decode("utf-8"))
                            ready = True
                            break
                        except OSError:
                            time.sleep(0.1)
                    self.assertTrue(ready, "启动失败：" + Path(log_path).read_text(encoding="utf-8", errors="replace"))
                    self.assertNotEqual(environment["REVIEWGIT_DB"], str(formal_db))
                    with urllib.request.urlopen(self.base_url + "/api/ready", timeout=1) as response:
                        self.assertEqual(response.headers["Cache-Control"], "no-store")
                        self.assertEqual(json.load(response), {"service": "reviewgit", "status": "ready"})

                    branches = self.request("/api/branches")
                    main = next(branch for branch in branches if branch["name"] == "main")
                    cards = self.request("/api/cards")
                    self.assertTrue(cards)
                    card = cards[0]
                    self.assertGreater(card["id"], 0)
                    branch = self.request("/api/branches", "POST", {
                        "name": "http-collaboration", "kind": "person",
                        "owner": "HTTP 作者", "purpose": "验证真实进程中的分支与合并",
                    })
                    self.assertEqual(self.request("/api/merge-requests"), [])
                    claim_key = "card_attr:%d:claim" % card["id"]
                    changed = card["claim"] + "（HTTP 端到端修订）"
                    commit = self.request("/api/branches/%d/commits" % branch["id"], "POST", {
                        "author": "HTTP 作者", "message": "HTTP 修订论断",
                        "changes": [{"unit_type": "card_attr", "unit_key": claim_key, "new_content": changed}],
                    })
                    self.assertEqual(commit["parent_commit_id"], main["head_commit_id"])
                    self.assertNotEqual(self.request("/api/cards")[0]["claim"], changed)
                    mr = self.request("/api/merge-requests", "POST", {
                        "source_branch_id": branch["id"], "target_branch_id": main["id"],
                        "author": "HTTP 作者", "title": "HTTP 审核合并",
                    })
                    preview = self.request("/api/merge-requests/%d/preview" % mr["id"], "POST", {})
                    self.assertFalse(preview["conflicts"])
                    self.assertEqual(preview["preview"]["changed_unit_keys"], [claim_key])
                    self.request("/api/merge-requests/%d/reviews" % mr["id"], "POST", {
                        "reviewer": "HTTP 审核人", "verdict": "approve",
                        "comments": [{"unit_key": claim_key, "body": "已检查这条修订"}],
                    })
                    merge = self.request("/api/merge-requests/%d/merge" % mr["id"], "POST", {"actor": "HTTP 负责人"})
                    detail = self.request("/api/commits/%d" % merge["merge_commit_id"])
                    self.assertEqual(len(detail["parent_commit_ids"]), 2)
                    self.assertEqual(self.request("/api/cards")[0]["claim"], changed)
                    tag = self.request("/api/tags", "POST", {
                        "name": "http-v1.0", "commit_id": merge["merge_commit_id"], "author": "HTTP 负责人",
                    })
                    snapshot = self.request("/api/tags/%d" % tag["id"])["snapshot"]
                    self.assertEqual(snapshot[claim_key]["content"], changed)
                    self.assertTrue(any("merge" in item["action"] for item in self.request("/api/audit-logs")))
                    formal_hash_after = hashlib.sha256(formal_db.read_bytes()).hexdigest() if formal_db.exists() else None
                    self.assertEqual(formal_hash_after, formal_hash_before, "隔离测试不得改写正式演示数据库")
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
