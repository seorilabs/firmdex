from datetime import date
import tempfile
import unittest

from collector import Stop
from company import CompanyStore
from operations import (
    Budget,
    check_space,
    due_numbers,
    exclude_reason,
    quarantine,
    reconcile,
)
from publication import accept, validate


class Operations(unittest.TestCase):
    def test_rules(self):
        for source, row, reason in [
            ("outline", {"crno": "0" * 13, "corpNm": "A"}, "zero"),
            (
                "affiliate",
                {
                    "crno": "1" * 13,
                    "basDt": "20261213",
                    "afilCmpyNm": "",
                    "afilCmpyCrno": "",
                },
                "absent",
            ),
            (
                "subsidiary",
                {"crno": "1" * 13, "basDt": "20261213", "sbrdEnpNm": ""},
                "unnamed",
            ),
        ]:
            self.assertEqual(exclude_reason(source, row), reason)
            self.assertEqual(quarantine(source, row), {"rejected": reason})
        for bad in [{}, {"crno": "abc"}, {"crno": "0" * 13}]:
            with self.assertRaises(ValueError):
                quarantine("outline", bad)

    def test_hold_missing(self):
        row = {
            "crno": "1" * 13,
            "corpNm": "",
            "fstOpegDt": "20250304",
            "lastOpegDt": "20251231",
        }
        self.assertEqual(quarantine("outline", row), {"rejected": "missing-name"})
        del row["corpNm"]
        with self.assertRaises(ValueError):
            quarantine("outline", row)

    def test_pending_format(self):
        from operations import staged

        row = {
            "crno": "X" * 13,
            "corpNm": "mock",
            "fstOpegDt": "20250304",
            "lastOpegDt": "20251231",
        }
        self.assertEqual(staged("outline", row), {"rejected": "invalid-id"})
        self.assertEqual(
            staged("outline", dict(row, crno=1234567890123)),
            {"rejected": "invalid-value"},
        )
        del row["corpNm"]
        with self.assertRaises(ValueError):
            staged("outline", row)

    def test_valid_rows_only(self):
        from operations import ingest
        from unittest.mock import Mock, patch

        api = Mock()
        row = {
            "crno": "1" * 13,
            "corpNm": "정상",
            "fstOpegDt": "20250304",
            "lastOpegDt": "20251231",
        }
        api.page.return_value = (
            3,
            [row, dict(row, corpNm=""), dict(row, crno="X" * 13)],
        )
        with (
            tempfile.TemporaryDirectory() as root,
            CompanyStore(root) as s,
            patch("operations.capacity"),
        ):
            self.assertEqual(ingest(s, api, "outline", "20261214", {}), 1)
            self.assertEqual(s.summary()["outline"], 1)
            self.assertEqual(len(list(s.records("outline"))), 1)
            api.page.return_value = (1, [dict(row, corpNm="")])
            with self.assertRaises(ValueError):
                ingest(s, api, "outline", "20261215", {})
            self.assertEqual(len(list(s.records("outline"))), 1)

    def test_distinct_history(self):
        from operations import counts

        row = {
            "crno": "1" * 13,
            "corpNm": "정상",
            "fstOpegDt": "20250304",
            "lastOpegDt": "20251231",
        }
        with tempfile.TemporaryDirectory() as root, CompanyStore(root) as s:
            s.sync(
                "outline",
                "today",
                lambda i: (
                    3,
                    [row, dict(row, lastOpegDt="20250304")] if i == 1 else [row],
                ),
                size=2,
            )
            self.assertEqual(counts(s, "outline"), 2)

    def test_interrupted_snapshot(self):
        from unittest.mock import patch
        import operations

        with (
            tempfile.TemporaryDirectory() as root,
            CompanyStore(root) as s,
            patch("operations.collect", side_effect=Stop("quota")),
            patch("operations.capacity"),
            patch("archive.snapshot") as backup,
        ):
            with self.assertRaises(Stop):
                operations.run_batch(s, None, date.today())
            backup.assert_called_once_with(s, None, date.today())

    def test_space(self):
        self.assertEqual(check_space(21, 100, False), "warning")
        for used, free, history in [(28, 100, True), (30, 100, False), (1, 49, False)]:
            with self.assertRaises(OSError):
                check_space(used, free, history)

    def test_lock_budget(self):
        with tempfile.TemporaryDirectory() as tmp, CompanyStore(tmp) as s:
            with self.assertRaises(BlockingIOError), CompanyStore(tmp):
                pass
            b = Budget(s.db, "20261214")
            b.charge("fsc", 1)
            with self.assertRaises(Stop):
                Budget(s.db, "20261214").charge("fsc", 1)

    def test_reconcile(self):
        self.assertEqual(reconcile(100, 99, 1), 99)
        for args in [(100, 0, 100), (100, 99, 2), (12, 1, 0)]:
            with self.assertRaises(ValueError):
                reconcile(*args)

    def test_publish(self):
        data = {
            "asof": "2026-12-13",
            "outline": 14000,
            "affiliate": 100,
            "subsidiary": 50,
            "status": 400,
            "pension": 200000,
            "matched": 4,
        }
        validate(data)
        for bad in [
            dict(data, bzno="123"),
            dict(data, status=1),
            dict(data, outline=True),
            dict(data, matched=0),
            dict(data, affiliate=0),
        ]:
            with self.assertRaises(ValueError):
                validate(bad)
        with self.assertRaises(ValueError):
            accept(dict(data, asof="2026-12-12"), data)
        self.assertEqual(accept(None, data), data)

    def test_due(self):
        self.assertEqual(
            due_numbers(
                ["1", "2", "3"], {"1": "20261114", "2": "20261213"}, "20261214"
            ),
            ["1", "3"],
        )


if __name__ == "__main__":
    unittest.main()
