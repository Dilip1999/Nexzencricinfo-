import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import purge_old_videos


class PurgeOldVideosTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / "videos"
        self.root.mkdir()

        self.expired = self.root / "2026-10-31"
        self.published_slot = self.expired / "morning"
        self.published_slot.mkdir(parents=True)
        (self.published_slot / "reel.mp4").write_bytes(b"published")

        self.unpublished_slot = self.expired / "night"
        self.unpublished_slot.mkdir()
        (self.unpublished_slot / "reel.mp4").write_bytes(b"not-published")

        self.cutoff = self.root / "2026-11-02"
        self.cutoff.mkdir()
        self.today = self.root / "2026-12-01"
        self.today.mkdir()
        self.invalid = self.root / "2026-11-31"
        self.invalid.mkdir()
        (self.root / "not-a-date").mkdir()

        self.ledger = self.base / "posted.json"
        self.ledger.write_text(json.dumps({
            "published_reels": {
                "2026-10-31_morning_reel": "instagram-media-id"
            }
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, *extra):
        args = [
            "purge_old_videos.py",
            "--root", str(self.root),
            "--ledger", str(self.ledger),
            "--today", "2026-12-01",
            "--retention-days", "30",
            *extra,
        ]
        output = io.StringIO()
        with patch("sys.argv", args), contextlib.redirect_stdout(output):
            code = purge_old_videos.main()
        return code, output.getvalue()

    def test_dry_run_reports_published_reel_without_deleting(self):
        code, output = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("Would delete published Reel", output)
        self.assertIn("Preserving unpublished Reel", output)
        self.assertTrue((self.published_slot / "reel.mp4").exists())
        self.assertTrue((self.unpublished_slot / "reel.mp4").exists())

    def test_execute_deletes_only_expired_published_reel(self):
        code, output = self.run_script("--execute")
        self.assertEqual(code, 0)
        self.assertIn("Deleted published Reel", output)
        self.assertFalse((self.published_slot / "reel.mp4").exists())
        self.assertTrue((self.unpublished_slot / "reel.mp4").exists())
        self.assertTrue(self.expired.exists())
        self.assertTrue(self.cutoff.exists())
        self.assertTrue(self.today.exists())
        self.assertTrue(self.invalid.exists())
        self.assertTrue((self.root / "not-a-date").exists())

    def test_missing_ledger_fails_closed(self):
        args = [
            "purge_old_videos.py",
            "--root", str(self.root),
            "--ledger", str(self.base / "missing.json"),
            "--today", "2026-12-01",
            "--retention-days", "30",
            "--execute",
        ]
        with patch("sys.argv", args), self.assertRaises(SystemExit):
            purge_old_videos.main()
        self.assertTrue((self.published_slot / "reel.mp4").exists())

    def test_rejects_zero_retention(self):
        args = [
            "purge_old_videos.py",
            "--root", str(self.root),
            "--retention-days", "0",
        ]
        with patch("sys.argv", args), self.assertRaises(SystemExit):
            purge_old_videos.main()


if __name__ == "__main__":
    unittest.main()
