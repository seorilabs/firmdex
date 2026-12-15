import unittest
from insights import tenure, group_pay, cohorts, matched, extras


class InsightTest(unittest.TestCase):
    def test_years(self):
        self.assertEqual(tenure("6년 3개월"), 6.25)
        self.assertEqual(tenure("2년"), 2)
        self.assertEqual(tenure("13.4년"), 13.4)
        self.assertEqual(tenure("3개월"), 0.25)
        self.assertEqual(tenure("3.4"), 3.4)
        self.assertIsNone(tenure("1년 15개월"))
        self.assertIsNone(tenure("-"))

    def test_link(self):
        self.assertEqual(matched([("a", "x"), ("a", "y"), ("b", "z")]), {"b": "z"})
        self.assertEqual(matched([("a", "x"), ("b", "x")]), {})

    def test_group(self):
        self.assertIsNone(group_pay([(40, 1), (60, 2)]))
        self.assertEqual(group_pay([(40, 1), (60, 2), (40, 1)]), 50)
        self.assertIsNone(group_pay([(40, 0), (60, 2), (40, 1)]))

    def test_cohort(self):
        base = {i: 2020 for i in range(30)}
        later = {0: "paused", 1: "closed", 2: "active", 30: "closed"}
        self.assertEqual(cohorts(base, later, "business")[0]["unknown"], 27)
        self.assertEqual(cohorts(base, later, "legal")[0]["dissolved"], 0)
        self.assertFalse(cohorts(dict(list(base.items())[1:]), later, "legal"))

    def test_finance(self):
        f = dict(
            id="a",
            name="A",
            year=2025,
            scope="CFS",
            salary=55,
            employees=4,
            years="5",
            payroll=1,
            receipt="r",
            sales=0,
            profit=-1,
        )
        r = extras(f, {})
        self.assertIsNone(r["margin"])
        self.assertIsNone(r["perProfit"])
        x = extras(f, {"r": ["26", [0, -1000000], [4000000, -2000000]]})
        self.assertEqual(x["perProfit"], -50)
        self.assertEqual(x["separateMargin"], -50)
        del f["payroll"]
        self.assertIsNone(extras(f, {})["payroll"])

    def test_private_boundary(self):
        from insight_sources import aggregate

        firms = [
            dict(id=str(i), receipt=str(i), year=2025, salary=i + 50) for i in range(3)
        ]
        work = dict(month="2026-10", prior="2025-10", rows=[["a"]])
        group = dict(
            source="FTC",
            complete=True,
            year=2025,
            asof="2025-05-01",
            members=[(str(i).zfill(13), "기업") for i in range(3)] * 2,
            verifiedLegalToDart=[(str(i).zfill(13), str(i)) for i in range(3)],
            averageHeadcounts={},
        )
        link = dict(
            id="0",
            site="a",
            receipt="0",
            month="2026-10",
            prior="2025-10",
            business="123456",
            officialBusiness="123456",
            sourceReference="test",
            addressVerified=True,
        )
        obs = dict(
            kind="business",
            source="NTS",
            start="2024-10-01",
            end="2025-10-01",
            baseline=[(str(i).zfill(10), 2020, "active") for i in range(30)],
            followup=[("0000000001", "closed"), ("0000000002", "paused")],
        )
        src = dict(memberships=[group], sites=[link], observations=[obs])
        result = aggregate(src, firms, work)
        self.assertEqual(result["links"], [])
        self.assertEqual(result["groups"][0]["count"], 3)
        self.assertEqual(result["groups"][0]["median"], 5100)
        self.assertIsNone(result["groups"][0]["average"])
        self.assertEqual(result["cohorts"][0]["unknown"], 28)
        from insight_sources import validate_export, digest

        payload = dict(result, receipts=digest(firms), month=work["month"])
        for mutation in [
            dict(end="2024-11-01"),
            dict(year=2025),
            dict(end="2025-10-02"),
        ]:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_export(
                    dict(payload, cohorts=[dict(result["cohorts"][0], **mutation)]),
                    firms,
                    work,
                )
        link.update(business="0123456789", officialBusiness="0123456789")
        self.assertEqual(aggregate(src, firms, work)["links"], [("0", "a")])
        group["members"].append(("0000000000001", "다른 집단"))
        with self.assertRaises(ValueError):
            aggregate(src, firms, work)

    def test_sources(self):
        from insight_sources import membership, status_period

        xml = b"<response><resultCode>00</resultCode><pageNo>1</pageNo><totalCount>1</totalCount><appnGroupAffi><unityGrupNm>A</unityGrupNm><jurirno>1234567890123</jurirno></appnGroupAffi></response>"
        outline = [
            dict(
                crno="1234567890123",
                bzno="1234567890",
                dart="12345678",
                start="20240501",
                end="20260501",
                founded="20110101",
            )
        ]
        self.assertEqual(
            membership([xml], "2025-05-01", outline)["members"],
            [("1234567890123", "A")],
        )
        with self.assertRaises(ValueError):
            membership([xml.replace(b">1</total", b">2</total")], "2025-05-01", outline)
        states = [
            dict(bzno="1234567890", status="01", asof="20240501"),
            dict(bzno="1234567890", status="03", asof="20250501"),
        ]
        x = status_period(outline, states, "2024-05-01", "2025-05-01")
        self.assertEqual(x["baseline"], [("1234567890", 2011, "active")])
        self.assertEqual(x["followup"], [("1234567890", "closed")])
