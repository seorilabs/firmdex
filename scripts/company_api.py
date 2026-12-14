"""Run a disposable offline rehearsal or the bounded development sample."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import ssl
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import certifi
from collector import Stop, check, encode, request, sample
from company import CompanyStore, demo, links, normalize, pension_rows, status_rows

FSC = "https://apis.data.go.kr/1160100/service/GetCorpBasicInfoService_V2/"
NTS = "https://api.odcloud.kr/api/nts-businessman/v1/status"
PORTAL = "https://www.data.go.kr/"
ROUTES = {
    "outline": "getCorpOutline_V2",
    "affiliate": "getAffiliate_V2",
    "subsidiary": "getConsSubsComp_V2",
}


def source_page(data, num):
    response = data.get("response", {})
    code = str(response.get("header", {}).get("resultCode", ""))
    if code in ("20", "30", "31"):
        raise Stop("auth")
    if code in ("22", "429"):
        raise Stop("quota")
    if code == "32":
        raise Stop("ip")
    check(code in ("00", "0000"))
    b = response["body"]
    check(int(b["pageNo"]) == num)
    rows = b["items"]
    if isinstance(rows, dict):
        rows = rows.get("item", [])
    check(isinstance(rows, list))
    return int(b["totalCount"]), rows


class Api:
    def __init__(self, key, budget):
        check(key and 0 < budget <= 25)
        self.key = unquote(key.strip())
        self.left = budget
        self.context = ssl.create_default_context(cafile=certifi.where())

    def charge(self, url):
        """Override for a persistent provider budget."""

    def read(self, url, body=None):
        def once():
            if not self.left:
                raise Stop("quota")
            self.charge(url)
            self.left -= 1
            try:
                req = Request(
                    url,
                    data=body,
                    headers={"Content-Type": "application/json"} if body else {},
                )
                with urlopen(req, timeout=120, context=self.context) as resp:
                    return resp.read()
            except HTTPError as exc:
                if exc.code in (401, 403):
                    raise Stop("auth") from None
                if exc.code == 429:
                    raise Stop("quota") from None
                if exc.code >= 500:
                    raise ConnectionError from None
                raise ValueError("response rejected") from None
            except URLError:
                raise ConnectionError from None

        return request(once, time.sleep)

    def page(self, source, num, **filters):
        params = dict(
            serviceKey=self.key,
            resultType="json",
            pageNo=num,
            numOfRows=1000,
            **filters,
        )
        data = self.read(FSC + ROUTES[source] + "?" + urlencode(params))
        total, rows = source_page(json.loads(data), num)
        if "basDt" in filters:
            check(all(row.get("basDt") == filters["basDt"] for row in rows))
        return total, rows

    def statuses(self, ids, asof):
        check(0 < len(ids) <= 100)
        raw = self.read(
            NTS + "?" + urlencode({"serviceKey": self.key, "returnType": "JSON"}),
            json.dumps({"b_no": ids}).encode(),
        )
        data = json.loads(raw)
        check(data["status_code"] == "OK")
        return status_rows(ids, data["data"], asof)

    def pension(self):
        page = self.read(PORTAL + "data/15083277/fileData.do").decode()
        hit = re.search(r"fn_fileDataDown\('15083277', '(uddi:[\w-]+)'", page)
        check(hit)
        return self.pension_file(hit[1])

    def pension_file(self, key):
        query = urlencode(
            {
                "publicDataPk": 15083277,
                "publicDataDetailPk": key,
                "atchFileId": "",
                "fileDetailSn": 1,
                "publicDataTyCode": "PR0051",
            }
        )
        meta = json.loads(
            self.read(PORTAL + "tcs/dss/selectFileDataDownload.do?" + query)
        )
        data = self.read(
            PORTAL
            + "cmm/cmm/fileDownload.do?"
            + urlencode({"atchFileId": meta["atchFileId"], "fileDetailSn": 1})
        )
        fields = [
            "자료생성년월",
            "사업장명",
            "사업자등록번호",
            "사업장지번상세주소",
            "사업장도로명상세주소",
            "고객법정동주소코드",
            "적용일자",
            "사업장형태구분코드 1 법인 2 개인",
            "사업장가입상태코드 1 등록 2 탈퇴",
            "가입자수",
            "당월고지금액",
        ]
        with io.TextIOWrapper(io.BytesIO(data), encoding="cp949", newline="") as stream:
            reader = csv.reader(stream)
            header = [x.strip() for x in next(reader)]
            indexes = [header.index(f) for f in fields]
            month, rows = pension_rows(
                [row[i] for i in indexes] for row in reader if row
            )
        return month, key[5:], rows


def compare(api, reports):
    selected = []
    for report in reports:
        name = report["name"] if report["name"] == "카카오" else report["aliases"][0]
        total, raw = api.page("outline", 1, corpNm=name)
        check(0 < total <= 10000 and len(raw) == min(total, 1000))
        for num in range(2, (total + 999) // 1000 + 1):
            count, extra = api.page("outline", num, corpNm=name)
            check(count == total and len(extra) == min(1000, total - len(raw)))
            raw.extend(extra)
        check(total == len(raw))
        rows = [
            normalize("outline", r)
            for r in raw
            if r.get("fssCorpUnqNo") == report["id"]
        ]
        candidates = links(rows)
        check(len(candidates) == 1)
        row = candidates[0]
        check(
            int(row["employees"]) == report["employees"]
            and int(row["salary_krw"]) == report["salary"] * 1000000
        )
        selected.append(row)
    check(len(links(selected)) == len(reports))
    return selected


def live(store, api):
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    asof = today.strftime("%Y%m%d")
    for source in ROUTES:
        print("checking", source, flush=True)
        filters = (
            {"basDt": (today - timedelta(days=1)).strftime("%Y%m%d")}
            if source == "affiliate"
            else {}
        )
        store.sync(
            source,
            asof,
            lambda n, source=source, filters=filters: api.page(source, n, **filters),
            limit=2,
            sample_only=True,
        )
        pages = store.db.execute(
            "SELECT count(*) FROM pages JOIN batches ON batch=id WHERE source=?",
            (source,),
        ).fetchone()[0]
        check(pages == 2)
        rejected = store.rejected(source)
        print(source, "sample pages", pages, "rejected", rejected, flush=True)
    print("checking reports", flush=True)
    selected = compare(api, sample())
    check(len(selected) == 4)
    numbers = [r["bzno"] for r in selected]
    rows = api.statuses(numbers, asof)
    store.sync("status", asof, lambda n: (len(rows), rows), size=100, sample_only=True)
    check(all(r["status"] != "unknown" for r in rows))
    print("reports matched", len(selected), "status rows", len(rows), flush=True)
    month, key, rows = api.pension()
    store.pension(month, key, rows)
    print("nps", month, len(rows), flush=True)


def fingerprint(store):
    # Include incomplete sample partitions in recovery verification, never in the public summary.
    paths = list(store.db.execute("SELECT path,sha FROM files ORDER BY path"))
    pages = list(store.db.execute("SELECT * FROM pages ORDER BY batch,num"))
    return hashlib.sha256(
        encode([store.summary(), store.digest(), paths, pages]).encode()
    ).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-sample", action="store_true")
    parser.add_argument("--budget", type=int, default=18)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with CompanyStore(root / "data") as store:
            if args.live_sample:
                api = Api(os.environ.pop("FIRMDEX_DATA_KEY", ""), args.budget)
                live(store, api)
                print("requests", args.budget - api.left)
            else:
                demo(store)
                demo(store)
            before = fingerprint(store)
            store.snapshot(root / "snapshot")
        CompanyStore.restore(root / "snapshot", root / "restored")
        with CompanyStore(root / "restored") as restored:
            check(fingerprint(restored) == before)
            print("restore verified", before)
            if args.live_sample:
                check(not any(restored.summary().values()))
                print("sample only, no company data published")
            else:
                print("complete rows", restored.summary())


if __name__ == "__main__":
    try:
        main()
    except Stop as err:
        raise SystemExit(str(err)) from None
    except (OSError, ValueError, KeyError, TypeError, IndexError, csv.Error) as err:
        raise SystemExit("collection failed: " + type(err).__name__) from None
