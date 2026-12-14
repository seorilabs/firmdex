import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from collector import Stop, Store, sample, windows

TODAY = date(2026, 12, 14)


class Collection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.path = self.base / "store"
        self.rows = sample()

    def ingest(self, rows):
        with Store(self.path) as s:
            s.collect(
                TODAY,
                lambda a, b: rows,
                lambda r: next(
                    x for x in rows + self.rows if x["receipt"] == r["receipt"]
                ),
            )
            return s.public()

    def test_replay_and_revision(self):
        original = self.ingest(self.rows)
        self.assertEqual(len(original), 4)
        self.assertEqual(original, self.ingest(self.rows))
        r = self.rows[0]
        fix = dict(r, receipt="20260401000001", previous=r["receipt"], salary=165)
        self.ingest([fix])
        self.assertIn(165, [x["salary"] for x in self.ingest([r])])
        withdrawal = dict(
            fix, receipt="20260501000001", previous=fix["receipt"], withdrawn=True
        )
        self.assertEqual(len(self.ingest([withdrawal])), 3)
        self.assertEqual(len(self.ingest([fix, r])), 3)

    def test_validation(self):
        bad = [
            dict(self.rows[0], scope="unknown"),
            dict(self.rows[1], salaryBasis="gender"),
            dict(self.rows[2], employees=-1),
        ]
        self.assertEqual(len(self.ingest(bad + self.rows[3:])), 1)
        with Store(self.path) as s:
            self.assertEqual(s.count("invalid"), 3)

    def test_restart(self):
        good = self.ingest(self.rows[:1])
        with (
            patch.object(Store, "commit_files", side_effect=InterruptedError),
            self.assertRaises(InterruptedError),
        ):
            self.ingest(self.rows[1:])
        with Store(self.path) as s:
            self.assertEqual(s.public(), good)
            self.assertEqual(s.count("pending"), 3)
        self.assertEqual(len(self.ingest([])), 4)

    def test_stop_retry_and_window(self):
        for reason in ("quota", "auth", "ip"):
            with Store(self.path) as s:

                def stop(r, reason=reason):
                    raise Stop(reason)

                with self.assertRaises(Stop):
                    s.collect(TODAY, lambda a, b: self.rows, stop)
                self.assertEqual(s.count("pending"), 4)
        delays = []

        def fail(r):
            raise TimeoutError("secret")

        with Store(self.path) as s:
            s.collect(TODAY, lambda a, b: [], fail, delays.append)
            self.assertEqual(delays, [1, 2, 4] * 4)
            self.assertNotIn("secret", str(list(s.db.iterdump())))
            self.assertEqual(s.start(date(2027, 2, 1)), date(2026, 12, 7))
        self.assertEqual(len(list(windows(2025))), 60)

    def test_backfill_resume(self):
        calls = []

        def discover(start, end):
            calls.append(start)
            if len(calls) == 2:
                raise Stop("quota")
            return self.rows

        with Store(self.path) as s:
            with self.assertRaises(Stop):
                s.backfill(2025, discover)
            s.backfill(2025, discover)
            self.assertEqual(len(calls), 61)
            self.assertEqual(calls[1], calls[2])
            self.assertEqual(s.count("pending"), 4)

    def test_partial_quota(self):
        def fetch(meta):
            if meta["receipt"] == self.rows[0]["receipt"]:
                return self.rows[0]
            raise Stop("quota")

        with Store(self.path) as s:
            with self.assertRaises(Stop):
                s.collect(TODAY, lambda a, b: self.rows, fetch)
            self.assertEqual(s.count("done"), 1)
            self.assertEqual(s.count("pending"), 3)
        self.assertEqual(len(self.ingest([])), 4)

    def test_nps_and_restore(self):
        self.ingest(self.rows)
        with Store(self.path) as s:
            rows = [{"id": "a" * 24, "n": 30, "salary": 52}]
            self.assertTrue(s.pension("2026-09", "file1", rows))
            self.assertFalse(s.pension("2026-09", "file1", rows))
            with self.assertRaises(ValueError):
                s.pension("2026-09", "file2", [dict(rows[0], n=3)])
            self.assertTrue(s.pension("2026-09", "file2", [dict(rows[0], salary=54)]))
            digest = s.digest()
            s.snapshot(self.base / "backup")
        Store.restore(self.base / "backup", self.base / "copy")
        with Store(self.base / "copy") as s:
            self.assertEqual(digest, s.digest())
        next((self.base / "backup").rglob("*.parquet")).write_bytes(b"broken")
        with self.assertRaises(ValueError):
            Store.restore(self.base / "backup", self.base / "broken")
        self.assertFalse((self.base / "broken").exists())


if __name__ == "__main__":
    unittest.main()
