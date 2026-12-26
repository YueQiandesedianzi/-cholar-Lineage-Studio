"""Inspect a closed v2 backup. Only an explicit choice may create a separate repaired copy."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from collaboration import (
    ApiError,
    _check_live_projection,
    _commit,
    _desired_blocks,
    _desired_cards,
    _desired_structures,
    _link_set,
    _live_root_snapshot,
    _material,
    _record_live_delta,
    _snapshot,
    _verify_final_excerpts,
    _write,
    check_proofs,
    projection_report,
)


def adopt_live(db):
    """Accept additions and edits, never infer a deletion or replace a manuscript."""
    with _write(db, immediate=True):
        main = db.execute("SELECT * FROM branches WHERE name='main'").fetchone()
        base = _snapshot(_commit(db, main["head_commit_id"]))
        old = _material(base)
        live = _live_root_snapshot(db)
        if old.keys() - live.keys() or _desired_blocks(old) != _desired_blocks(live):
            raise ValueError("存在缺失单元或正文差异，请逐项人工核对。未生成副本。")
        # Live blocks do not include version-only citation fingerprints.
        live.update({key: unit for key, unit in old.items() if key.startswith("block:")})
        cards = _desired_cards(live)
        sections = _desired_structures(live)
        papers = {r[0] for r in db.execute("SELECT id FROM papers")}
        if (
            any(cid not in cards or sid not in sections for cid, sid in _link_set(live))
            or any(p is not None and p not in sections for _, p, _ in sections.values())
            or any(values["paper_id"] not in papers for values, _ in cards.values())
        ):
            raise ValueError("存在无效的关联。未生成副本。")
        _verify_final_excerpts(db, cards)
        check_proofs(live, live)
        _record_live_delta(db, (main, base, old), "offline-recovery", "adopt_live", live)
        _check_live_projection(db)


def inspect_backup(source, destination=None):
    if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-journal", "-shm")):
        raise ValueError("请使用工作台下载的独立备份。")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        with closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        ) as original:
            original.backup(db)
        if db.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise ValueError("请先用新版工作台在副本上完成升级，再下载 v2 备份。")
        db.execute("PRAGMA foreign_keys=ON")
        if (
            db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("备份未通过完整性检查。")
        report = projection_report(db)
        if destination is None or report["ok"]:
            return report
        adopt_live(db)
        if any(Path(str(destination) + suffix).exists() for suffix in ("-wal", "-journal", "-shm")):
            raise ValueError("目标路径旁存在 SQLite 日志文件，请另选新路径。")
        # Exclusive creation keeps the original, previous repairs and unrelated files safe.
        destination.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(destination)) as new_db:
            db.backup(new_db)
        return dict(projection_report(db), created=str(destination))


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument(
        "--adopt-live-copy",
        type=Path,
        metavar="NEW_DB",
        help="确认以活动数据为准，仅生成新副本，拒绝覆盖已有文件",
    )
    args = parser.parse_args()
    try:
        result = inspect_backup(args.backup, args.adopt_live_copy)
    except (sqlite3.DatabaseError, OSError, ValueError, ApiError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(cli())
