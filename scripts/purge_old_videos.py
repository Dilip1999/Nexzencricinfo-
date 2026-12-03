#!/usr/bin/env python3
"""Remove expired, already-published Reel MP4s from date/slot folders.

Only videos/YYYY-MM-DD/<slot>/reel.mp4 files with a matching entry in
posted.json's published_reels object are eligible. The default is a dry run.
Unpublished videos, other assets, recent folders, and unrelated directories
are preserved.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date, timedelta
from pathlib import Path

VALID_SLOTS = {"morning", "evening", "night"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retention-days", type=int, default=30,
                        help="Keep the newest N calendar days (default: 30).")
    parser.add_argument("--root", type=Path, default=Path("videos"),
                        help="Video root directory (default: videos).")
    parser.add_argument("--ledger", type=Path, default=Path("posted.json"),
                        help="Publication ledger containing published_reels.")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(),
                        help="Override today's date for tests, in YYYY-MM-DD format.")
    parser.add_argument("--execute", action="store_true",
                        help="Actually delete eligible MP4 files. Without this flag, only report.")
    return parser.parse_args()


def eligible_date_folder(path: Path, cutoff: date) -> bool:
    if path.is_symlink() or not path.is_dir():
        return False
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.name):
        return False
    try:
        folder_date = date.fromisoformat(path.name)
    except ValueError:
        return False
    return folder_date < cutoff


def load_published_reels(ledger: Path) -> set[str]:
    if ledger.is_symlink() or not ledger.is_file():
        raise SystemExit(f"Publication ledger is missing or unsafe: {ledger}; refusing to purge.")
    try:
        payload = json.loads(ledger.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not read publication ledger {ledger}: {exc}; refusing to purge.")
    published = payload.get("published_reels") if isinstance(payload, dict) else None
    if not isinstance(published, dict):
        raise SystemExit(f"{ledger} has no valid published_reels object; refusing to purge.")
    return set(published)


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
    print(f"Mode: {'DELETE PUBLISHED REELS' if args.execute else 'DRY RUN'}")

    if not candidates:
        print("No expired date folders found.")
        return 0

    # Fail closed if publication state cannot be verified.
    published_reels = load_published_reels(args.ledger)
    removed_count = 0

    for date_folder in candidates:
        for slot_dir in sorted(date_folder.iterdir()):
            if slot_dir.is_symlink() or not slot_dir.is_dir() or slot_dir.name not in VALID_SLOTS:
                continue

            reel = slot_dir / "reel.mp4"
            if reel.is_symlink() or not reel.is_file():
                continue

            publication_key = f"{date_folder.name}_{slot_dir.name}_reel"
            if publication_key not in published_reels:
                print(f"Preserving unpublished Reel: {reel}")
                continue

            size_bytes = reel.stat().st_size
            if args.execute:
                reel.unlink()
                # Remove only empty directories; keep any other slot/date assets.
                if not any(slot_dir.iterdir()):
                    slot_dir.rmdir()
                print(f"Deleted published Reel: {reel} ({size_bytes:,} bytes)")
            else:
                print(f"Would delete published Reel: {reel} ({size_bytes:,} bytes)")
            removed_count += 1

        if args.execute and not any(date_folder.iterdir()):
            date_folder.rmdir()

    if removed_count == 0:
        print("No expired published Reel files found.")
    elif not args.execute:
        print("Dry run only. Re-run with --execute to remove the listed published MP4 files.")
    else:
        print(f"Purged {removed_count} expired published Reel file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
