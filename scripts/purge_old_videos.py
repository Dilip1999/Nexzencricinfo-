#!/usr/bin/env python3
"""Remove date-based Reel folders older than the configured retention period.

The default is a dry run. Set --execute to delete files. Only ISO-date
folders directly below videos/ are considered; today's and recent folders
are always retained. The script never follows symlinks.
"""
from __future__ import annotations

import argparse
import shutil
from datetime import date, timedelta
from pathlib import Path

DATE_FORMAT = "%Y-%m-%d"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retention-days", type=int, default=30,
                        help="Keep the newest N calendar days (default: 30).")
    parser.add_argument("--root", type=Path, default=Path("videos"),
                        help="Video root directory (default: videos).")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(),
                        help="Override today's date for tests, in YYYY-MM-DD format.")
    parser.add_argument("--execute", action="store_true",
                        help="Actually delete eligible folders. Without this flag, only report.")
    return parser.parse_args()


def eligible_date_folder(path: Path, cutoff: date) -> bool:
    if path.is_symlink() or not path.is_dir():
        return False
    try:
        folder_date = date.fromisoformat(path.name)
    except ValueError:
        return False
    return folder_date < cutoff


def main() -> int:
    args = parse_args()
    if args.retention_days < 1:
        raise SystemExit("--retention-days must be at least 1")

    root = args.root
    if root.is_symlink():
        raise SystemExit(f"Refusing to operate on symlink root: {root}")
    if not root.exists():
        print(f"No video directory found at {root}; nothing to purge.")
        return 0
    if not root.is_dir():
        raise SystemExit(f"Video path is not a directory: {root}")

    cutoff = args.today - timedelta(days=args.retention_days - 1)
    candidates = sorted(
        path for path in root.iterdir()
        if eligible_date_folder(path, cutoff)
    )

    print(f"Video root: {root}")
    print(f"Retention: {args.retention_days} calendar days")
    print(f"Keep folders dated {cutoff.isoformat()} and newer")
    print(f"Mode: {'DELETE' if args.execute else 'DRY RUN'}")

    if not candidates:
        print("No expired date folders found.")
        return 0

    for folder in candidates:
        file_count = sum(1 for item in folder.rglob("*") if item.is_file() and not item.is_symlink())
        size_bytes = sum(item.stat().st_size for item in folder.rglob("*")
                         if item.is_file() and not item.is_symlink())
        if args.execute:
            shutil.rmtree(folder)
            print(f"Deleted {folder} ({file_count} files, {size_bytes:,} bytes)")
        else:
            print(f"Would delete {folder} ({file_count} files, {size_bytes:,} bytes)")

    if not args.execute:
        print("Dry run only. Re-run with --execute to remove the listed folders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
