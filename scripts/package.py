# -*- coding: utf-8 -*-
"""从规范版插件目录重建分发快照（仅使用标准库）。

默认写入 ./dist；可通过 --output-dir 指定已确认的分发目录。
只覆盖同名源文件和 ZIP，不递归删除输出目录，不触碰历史 MVP。
"""

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_FILES = (
    ".gitignore", ".github/workflows/pylint.yml", ".github/workflows/tests.yml", ".pylintrc",
    "LICENSE", "README.md", "SKILL.md",
    "assets/division-of-labor-log-template.md", "assets/evidence-card-template.md",
    "assets/review-outline-template.md",
    "docs/reading-and-language.md", "docs/assets/reading-modes.png",
    "docs/assets/local-terms.png", "docs/assets/sentence-review.png",
    "docs/zotero-imrad.md", "docs/assets/imrad-library.png", "docs/assets/imrad-reader.png",
    "docs/assets/imrad-figure.png", "docs/assets/imrad-outline.png", "docs/assets/imrad-versions.png",
    "docs/team-sync.md", "docs/assets/team-sync.png",
    "docs/assets/project-tree.png", "docs/assets/tree-editor.png", "docs/assets/tree-rewrite.png",
    "docs/assets/tree-chat.png", "docs/assets/tree-thread.png", "docs/assets/tree-compare.png",
    "docs/assets/tree-mobile.png",
    "docs/product.md", "docs/assets/workspace-home.png", "docs/assets/workspace-write.png",
    "docs/assets/workspace-review.png", "docs/assets/workspace-history.png", "docs/assets/workspace-ranking.png",
    "docs/data-safety.md", "docs/workbench-reference.md", "docs/assets/evidence-overview.webp", "docs/assets/evidence-pdf.webp",
    "dsh-plugin/analysis.js", "dsh-plugin/client.js", "dsh-plugin/cordis.patch.yml", "dsh-plugin/index.js", "dsh-plugin/package.json",
    "references/README.md", "references/comparison.md", "references/index.html",
    "references/catalog.json", "references/workflow/decap-cms/README.md",
    "references/workflow/fidus-writer/README.md", "references/evidence/asreview/README.md",
    "references/evidence/zotero-reader/README.md",
    "references/evidence-card-spec.md", "references/extraction-template.md",
    "references/git-workflow.md", "references/roles.md",
    "docs/blind-review.md", "docs/assets/benchmark.png", "docs/reading-pilot.md",
    "scripts/benchmark.py", "evaluation/pilot.json", "web/tests/test_benchmark.py", "web/tests/check_benchmark_ui.py",
    "web/static/benchmark/catalog.json", "web/static/benchmark/index.html",
    "web/static/benchmark/review.js", "web/static/benchmark/review.css",
    "scripts/launch.py", "scripts/package.py", "web/reconcile.py",
    "web/app.py", "web/collaboration.py", "web/exporter.py", "web/importer.py",
    "web/team_api.py", "web/team_model.py", "web/team_git.py",
    "web/static/pdf-worker-compat.mjs",
    "web/tree_api.py", "web/tree_ai.py", "web/tree_store.py",
    "web/static/tree.js", "web/static/tree-editor.js", "web/static/tree.css",
    "web/tests/test_tree_routes.py", "web/tests/test_tree_store.py", "web/tests/test_tree_ai.py",
    "web/tests/check_tree_ui.py", "web/tests/tree_fixture.py",
    "web/terminology.py", "web/static/language.js", "web/static/language.css", "web/static/sentence.js",
    "web/tests/test_terminology.py", "web/tests/test_reading_modes.py", "web/tests/sentence.test.cjs",
    "web/reading.py", "web/outline.py", "web/static/study.js", "web/static/study.css",
    "web/writing.py", "web/templates/workbench.html", "web/templates/_brand.html",
    "web/static/studio.js", "web/static/studio.css", "web/static/advanced.css",
    "web/static/team.js", "web/static/workbench.js", "web/static/workbench.css",
    "web/requirements.txt", "web/seed.py", "web/templates/index.html",
    "web/tests/test_reading.py", "web/tests/check_study_ui.py", "dsh-plugin/analysis.test.mjs",
    "web/tests/workbench.test.cjs", "web/tests/test_team.py", "web/tests/check_team_ui.py",
    "web/tests/test_collaboration.py", "web/tests/test_http_smoke.py",
    "web/evidence_demo/__init__.py", "web/evidence_demo/fixtures.py",
    "web/evidence_demo/static/index.html", "web/evidence_demo/static/style.css",
    "web/evidence_demo/static/app.mjs", "web/evidence_demo/static/candidate_groups.mjs",
    "web/evidence_demo/static/vendor/LICENSE", "web/evidence_demo/static/vendor/pdf.min.mjs",
    "web/evidence_demo/static/vendor/pdf.worker.min.mjs",
)


def source_files():
    files = []
    for filename in PACKAGE_FILES:
        relative = Path(filename)
        path = ROOT / relative
        if not path.is_file() or path.resolve() != path:
            raise RuntimeError(f"分发源文件缺失或指向外部位置：{filename}")
        files.append((path, relative))
    return sorted(files, key=lambda item: item[1].as_posix())


def package(output_dir):
    # Materialize the input allowlist before creating any output files.
    files = source_files()
    if not (ROOT / "web" / "collaboration.py").is_file():
        raise RuntimeError("缺少 web/collaboration.py，拒绝生成不完整快照")
    output_dir.mkdir(parents=True, exist_ok=True)
    unpacked = output_dir / "reviewgit-plugin"
    archive = output_dir / "reviewgit-plugin.zip"
    expected_paths = {Path("reviewgit") / relative for _, relative in files} | {Path("README.md")}
    if archive.is_symlink() or unpacked.is_symlink() or any(path.is_symlink() or
            (path.is_file() and path.relative_to(unpacked) not in expected_paths) for path in unpacked.rglob("*")):
        raise RuntimeError("解压副本含有清单外的内容。请指定空的输出目录。")
    entries = []
    for source, relative in files:
        destination = unpacked / "reviewgit" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(source), str(destination))
        entry = "reviewgit-plugin/reviewgit/" + relative.as_posix()
        entries.append((destination, entry))
    outer_readme = unpacked / "README.md"
    # Keep links in the full guide relative to the project root inside the ZIP.
    outer_readme.write_text(
        "# 溯文 ReviewGit\n\n"
        "请先进入 [reviewgit](reviewgit/) 目录，在能看到 `scripts` 和 `web` 的位置打开终端。\n\n"
        "首次使用请看[快速开始](reviewgit/README.md#快速开始)。"
        "升级已有项目请先[备份数据](reviewgit/docs/data-safety.md)。\n",
        encoding="utf-8",
    )
    entries.append((outer_readme, "reviewgit-plugin/README.md"))
    with zipfile.ZipFile(str(archive), "w", zipfile.ZIP_DEFLATED) as bundle:
        for path, entry in entries:
            bundle.write(str(path), entry)
    with zipfile.ZipFile(str(archive)) as bundle:
        assert not bundle.testzip(), "ZIP CRC 校验失败"
        names = bundle.namelist()
        assert names and all(name.startswith("reviewgit-plugin/") for name in names)
        assert not any("/__pycache__/" in name or name.endswith((".db", ".pyc")) for name in names)
    print("已打包 %d 个文件：" % len(entries))
    print("ZIP:", archive.resolve())
    print("解压副本:", unpacked.resolve())


def main():
    parser = argparse.ArgumentParser(description="重建 ReviewGit 插件分发快照")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    package(args.output_dir.resolve())


if __name__ == "__main__":
    main()
