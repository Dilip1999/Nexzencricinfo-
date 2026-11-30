import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import purge_old_videos


class PurgeOldVideosTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "videos"
        self.root.mkdir()
        self.expired = self.root / "2026-10-31"
        (self.expired / "morning").mkdir(parents=True)
        (self.expired / "morning" / "reel.mp4").write_bytes(b"old")
        self.cutoff = self.root / "2026-11-02"
        self.cutoff.mkdir()
        self.today = self.root / "2026-12-01"
        self.today.mkdir()
        self.invalid = self.root / "2026-11-31"
        self.invalid.mkdir()
        (self.root / "not-a-date").mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, *extra):
        args = [
            "purge_old_videos.py",
            "--root", str(self.root),
            "--today", "2026-12-01",
            "--retention-days", "30",
            *extra,
        ]
        output = io.StringIO()
        with patch("sys.argv", args), contextlib.redirect_stdout(output):
            code = purge_old_videos.main()
        return code, output.getvalue()

    def test_dry_run_reports_expired_folder_without_deleting(self):
        code, output = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("Would delete", output)
        self.assertTrue(self.expired.exists())
        self.assertTrue(self.cutoff.exists())
        self.assertTrue(self.today.exists())
        self.assertTrue(self.invalid.exists())

    def test_execute_deletes_only_expired_strict_date_folder(self):
        code, output = self.run_script("--execute")
        self.assertEqual(code, 0)
        self.assertIn("Deleted", output)
        self.assertFalse(self.expired.exists())
        self.assertTrue(self.cutoff.exists())
        self.assertTrue(self.today.exists())
        self.assertTrue(self.invalid.exists())
        self.assertTrue((self.root / "not-a-date").exists())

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
