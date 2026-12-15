import tempfile
import unittest

from annual import (
    finance,
    listing,
    process,
    register,
    selected,
    staff,
    status,
    validate,
)
from collector import Stop, Store

ROW = {
    "id": "00164742",
    "name": "현대자동차",
    "year": 2025,
    "receipt": "20260318001394",
    "employees": 72598,
    "years": "15.8",
    "salary": 131,
    "payroll": 9520309,
    "sales": 186254472,
    "profit": 11467851,
    "scope": "CFS",
    "end": "20251231",
}


def event(r=ROW, rm=""):
    return {
        "corp_code": r["id"],
        "rcept_no": r["receipt"],
        "corp_name": r["name"],
        "report_nm": "사업보고서 (2025.12)",
        "rm": rm,
        "corp_cls": "Y",
        "rcept_dt": r["receipt"][:8],
    }


class Annual(unittest.TestCase):
    def test_contract(self):
        validate([ROW])
        for r in [
            ROW | {"key": "secret"},
            ROW | {"name": "010-1111-2222"},
            ROW | {"salary": None},
            ROW | {"scope": "?"},
            ROW | {"employees": False},
        ]:
            with self.assertRaises(ValueError):
                validate([r])
        with self.assertRaises(ValueError):
            validate([ROW, ROW])

    def test_provider(self):
        for code, reason in [("010", "auth"), ("012", "ip"), ("020", "quota")]:
            with self.assertRaisesRegex(Stop, reason):
                status(code)
        with self.assertRaises(ValueError):
            status("unknown")

    def test_totals(self):
        xml = (
            '<TABLE-GROUP ACLASS="EMPLOYEE"><TU AUNIT="BASE_DT" AUNITVALUE="20251231"></TU><TU AUNIT="WON" AUNITVALUE="3">(단위 : 백만원)</TU>'
            + "".join(
                f'<TE ACODE="{k}">{v}</TE>'
                for k, v in [
                    ("EMP_AVYT", "15.8"),
                    ("EMP_CNT", "72,598"),
                    ("EMP_VICT", "131"),
                    ("EMP_AICT", "9,520,309"),
                ]
            )
            + "</TABLE-GROUP>"
        )
        rows = [
            {
                "sm": "72598",
                "fo_bbm": n,
                "fyer_salary_totamt": "9520309000000",
                "stlm_dt": "2025-12-31",
            }
            for n in ["자동차", "성별합계"]
        ]
        self.assertEqual(staff(xml, rows, 2025)["employees"], 72598)
        for s in [
            xml.replace("72,598", "145,196"),
            xml.replace("백만원", "천원"),
            xml.replace("EMP_VICT", "EMP_VIC"),
        ]:
            with self.assertRaises(ValueError):
                staff(s, rows, 2025)

    def test_scope(self):
        rows = [
            {
                "currency": "KRW",
                "fs_div": "CFS",
                "sj_div": "IS",
                "account_nm": k,
                "thstrm_amount": v,
                "thstrm_dt": "2025.01.01 ~ 2025.12.31",
            }
            for k, v in [("매출액", "123000000"), ("영업이익", "-13000000")]
        ]
        self.assertEqual(finance(rows, "20251231")["profit"], -13)
        with self.assertRaises(ValueError):
            finance([rows[0], rows[1] | {"fs_div": "OFS"}], "20251231")

    def test_resume_revision(self):
        with tempfile.TemporaryDirectory() as root, Store(root) as s:
            register(s.db, [event()])
            with self.assertRaises(Stop):
                process(s, lambda x: status("020"), 1)
            process(s, lambda x: ROW, 1)
            register(s.db, [event()])
            process(s, lambda x: self.fail(), 1)
            self.assertEqual(selected(s.db), [ROW])
            new = ROW | {"receipt": "20260410000001"}
            register(s.db, [event(ROW, "정"), event(new)])
            self.assertEqual(selected(s.db), [])
            process(s, lambda x: new, 1)
            self.assertEqual(selected(s.db), [new])
            register(s.db, [event(new, "철")])
            self.assertEqual(selected(s.db), [])
            self.assertEqual(
                s.db.execute("select count(*) from versions").fetchone()[0], 2
            )

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            listing(
                lambda *a, **k: {
                    "status": "000",
                    "total_count": 2,
                    "total_page": 1,
                    "list": [event()],
                },
                "20260301",
                "20260331",
            )

    def test_missing_release(self):
        from annual import compare_release

        with self.assertRaises(ValueError):
            compare_release([ROW], [], [])
        compare_release([ROW], [], [ROW["id"]])
        with self.assertRaises(ValueError):
            compare_release([ROW], [ROW | {"year": 2024, "end": "20241231"}], [])

    def test_restore_export(self):
        from annual import result_file

        with tempfile.TemporaryDirectory() as root, Store(root) as s:
            register(s.db, [event()])
            process(s, lambda x: ROW, 1)
            self.assertEqual(result_file(s.db, s.parts)["rows"], [ROW])
            next(s.parts.glob("*.parquet")).write_bytes(b"bad")
            with self.assertRaises(ValueError):
                result_file(s.db, s.parts)

    def test_quota_keeps_existing_summary(self):
        from unittest.mock import patch, Mock
        from operations import run_batch

        with tempfile.TemporaryDirectory() as root, Store(root) as s:
            with (
                patch("operations.collect", return_value={"matched": 4}),
                patch("operations.capacity"),
                patch("operations.Path.is_file", return_value=True),
                patch("annual.collect_annual", side_effect=Stop("quota")),
                patch("archive.snapshot") as snap,
            ):
                self.assertEqual(run_batch(s, Mock(), "day"), {"matched": 4})
                snap.assert_called_once_with(s, {"matched": 4}, "day")
                self.assertIsNone(s.annual_hash)

    def test_auth_fails_job_after_existing_snapshot(self):
        from unittest.mock import patch, Mock
        from operations import run_batch

        with tempfile.TemporaryDirectory() as root, Store(root) as s:
            with (
                patch("operations.collect", return_value={"matched": 4}),
                patch("operations.capacity"),
                patch("operations.Path.is_file", return_value=True),
                patch("annual.collect_annual", side_effect=Stop("auth")),
                patch("archive.snapshot") as snap,
            ):
                with self.assertRaises(Stop):
                    run_batch(s, Mock(), "day")
                snap.assert_called_once_with(s, {"matched": 4}, "day")
                self.assertIsNone(s.annual_hash)

    def test_missing_baseline_blocks_subsequent_upload(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        from annual_web import install

        with (
            patch.dict("os.environ", FIRMDEX_ANNUAL="f" * 64),
            patch(
                "urllib.request.urlopen", side_effect=HTTPError("", 404, "", {}, None)
            ),
            patch("subprocess.run", side_effect=AssertionError("unexpected download")),
        ):
            with self.assertRaises(HTTPError):
                install()
