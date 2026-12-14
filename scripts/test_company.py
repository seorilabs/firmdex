import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from collector import Stop, encode
from company import CompanyStore, demo, links, normalize, pension_rows, status_rows
from company_api import Api, compare, source_page


def corp(i):
    return {
        "crno": f"{i:013}",
        "bzno": f"{i:010}",
        "fssCorpUnqNo": f"{i:08}",
        "corpNm": "동명",
        "fstOpegDt": "20250101",
        "lastOpegDt": "20251231",
        "enpPn1AvgSlryAmt": "0",
        "enpEmpeCnt": "10",
        "enpRprFnm": "sensitive",
    }


class CompanyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.s = CompanyStore(self.root / "store").__enter__()
        self.addCleanup(self.s.__exit__)

    def test_staging(self):
        def feed(n):
            return 3, [corp(1), corp(2)] if n == 1 else [corp(3)]

        self.assertFalse(self.s.sync("outline", "a", feed, size=2, limit=1))
        self.assertEqual(self.s.active("outline"), [])
        self.assertTrue(self.s.sync("outline", "a", feed, size=2))
        old = self.s.active("outline")
        self.assertEqual(len(old), 2)
        self.s.sync("outline", "a", feed, size=2)
        self.assertEqual(self.s.active("outline"), old)
        for bad in [(0, []), (4, [corp(1), corp(2)]), (3, [corp(3)]), (3, [{}])]:
            with self.assertRaises(ValueError):
                self.s.sync(
                    "outline",
                    "b",
                    lambda n, bad=bad: (4, [corp(1), corp(2)]) if n == 1 else bad,
                    size=2,
                )
            self.assertEqual(self.s.active("outline"), old)

    def test_quarantine(self):
        def fetch(n):
            return 2, [corp(1), dict(corp(2), crno="0" * 13)]

        with self.assertRaises(ValueError):
            self.s.sync("outline", "incomplete", fetch)
        self.assertFalse(self.s.sync("outline", "sample", fetch, sample_only=True))
        self.assertEqual(self.s.active("outline"), [])
        self.assertEqual(self.s.rejected("outline"), 1)

    def test_resume(self):
        def fail(n):
            if n == 2:
                raise Stop("quota")
            return 2, [corp(1)]

        with self.assertRaises(Stop):
            self.s.sync("outline", "a", fail, size=1)
        calls = []

        def changed(n):
            calls.append(n)
            return 2, [corp(n + 2)]

        self.s.sync("outline", "a", changed, size=1)
        self.assertEqual(calls, [1, 1, 2])
        self.assertEqual(
            {x["crno"] for x in self.s.records("outline")},
            {corp(3)["crno"], corp(4)["crno"]},
        )

    def test_identity(self):
        rows = [normalize("outline", corp(i)) for i in [1, 2]]
        self.assertEqual(len(links(rows)), 2)
        self.assertNotIn("sensitive", encode(rows))
        self.assertEqual(links([rows[0], dict(rows[1], bzno=rows[0]["bzno"])]), [])
        self.assertEqual(links([rows[0], dict(rows[0], dart=rows[1]["dart"])]), [])
        self.assertEqual(links([dict(rows[0], bzno="")]), [])
        self.assertEqual(
            links([rows[0], dict(rows[0], end="20240101", bzno="")]), [rows[0]]
        )
        sub = normalize(
            "subsidiary",
            {
                "crno": corp(1)["crno"],
                "basDt": "20251231",
                "sbrdEnpNm": "동명",
                "sbrdEnpadr": "sensitive",
            },
        )
        self.assertNotIn("sensitive", encode(sub))
        self.assertNotIn("child", sub)

    def test_conflicting_alias(self):
        a, b = [normalize("outline", corp(i)) for i in [1, 2]]
        self.assertEqual(links([a, dict(a, bzno=b["bzno"]), b]), [])

    def test_same_day_sample_isolation(self):
        def preview(n):
            return 3, [corp(n)]

        self.s.sync("outline", "same", preview, size=1, limit=2, sample_only=True)
        self.s.sync(
            "outline", "same", lambda n: (3, [corp(4) if n == 1 else corp(n)]), size=1
        )
        self.assertEqual(
            [r["crno"] for r in self.s.records("outline")],
            [corp(i)["crno"] for i in [4, 2, 3]],
        )

    def test_report_match(self):
        api = Api("not-a-key", 1)
        report = {
            "name": "테스트",
            "aliases": ["동명"],
            "id": "00000001",
            "employees": 10,
            "salary": 42,
        }
        latest = dict(corp(1), enpPn1AvgSlryAmt="42000000")
        older = dict(corp(1), lastOpegDt="20250331")
        with patch.object(api, "page", return_value=(3, [latest, older, corp(2)])):
            self.assertEqual(compare(api, [report])[0]["crno"], corp(1)["crno"])
            with self.assertRaises(ValueError):
                compare(api, [dict(report, salary=43)])

    def test_nts(self):
        ids = [corp(i)["bzno"] for i in [1, 2]]
        rows = [{"b_no": x, "b_stt_cd": "01", "end_dt": ""} for x in reversed(ids)]
        self.assertEqual([x["bzno"] for x in status_rows(ids, rows, "20261214")], ids)
        for bad in (rows[:1], rows[:1] * 2):
            with self.assertRaises(ValueError):
                status_rows(ids, bad, "20261214")

    def test_api(self):
        with (
            patch("company_api.urlopen", side_effect=TimeoutError("sensitive")),
            patch("company_api.time.sleep"),
        ):
            api = Api("sensitive", 2)
            with self.assertRaisesRegex(Stop, "quota"):
                api.page("outline", 1)
        for code in ("20", "30", "22"):
            with self.assertRaises(Stop):
                source_page({"response": {"header": {"resultCode": code}}}, 1)
        with self.assertRaises(ValueError):
            source_page(
                {
                    "response": {
                        "header": {"resultCode": "00"},
                        "body": {"pageNo": 2, "items": [], "totalCount": 0},
                    }
                },
                1,
            )

    def test_pension(self):
        def row(i):
            return [
                "2026-01",
                "회사" + str(i),
                "123",
                "서울",
                "서울",
                "1",
                "20200101",
                "1",
                "1",
                str(i),
                "4750000",
            ]

        month, rows = pension_rows([row(9), row(10), row(11), row(11)], minimum=0)
        self.assertEqual(month, "2026-01")
        self.assertEqual([(r["n"], r["salary"]) for r in rows], [(10, 60)])

    def test_restore_and_public(self):
        demo(self.s)
        before = self.s.summary()
        self.assertTrue(before)
        demo(self.s)
        self.assertEqual(self.s.summary(), before)
        self.assertNotIn(corp(1)["crno"], encode(before))
        self.assertNotIn(corp(1)["bzno"], encode(before))
        self.assertNotIn("salary", encode(before))
        self.s.snapshot(self.root / "snapshot")
        CompanyStore.restore(self.root / "snapshot", self.root / "restored")
        with CompanyStore(self.root / "restored") as r:
            self.assertEqual(r.summary(), before)
            self.assertEqual(
                list(r.records("outline")), list(self.s.records("outline"))
            )


if __name__ == "__main__":
    unittest.main()
