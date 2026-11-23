"""Consistent SQLite snapshot via the SQLite online-backup API.

Usage: python sqlite_backup.py <src.db> <dst.db>

Why not a file copy: a live database (Hermes gateway, Codex, OpenClaw agent
stores) may be mid-write. The backup API produces a transactionally consistent
copy without stopping the owning service, and we then verify integrity.
"""
import os
import sqlite3
import sys


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: sqlite_backup.py <src.db> <dst.db>")
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    if not os.path.exists(src):
        print(f"SKIP missing: {src}")
        return 0
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        d = sqlite3.connect(dst)
        s.backup(d)
        d.close()
        s.close()
        check = sqlite3.connect(dst)
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
        check.close()
        status = "OK" if result == "ok" else f"INTEGRITY:{result}"
        print(f"{status}\t{os.path.getsize(dst)}\t{src} -> {dst}")
        return 0 if result == "ok" else 1
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR\t{src}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
