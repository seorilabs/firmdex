import hashlib
import json
import os
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree.ElementTree import Element, ElementTree, SubElement

from initials import GROUPS, initial

base = os.getenv("VITE_PREFIX", "")
build = Path("build")
data = build / "data"
meta = json.loads((data / "meta.json").read_text())
site = json.loads(Path("src/site.json").read_text())
root = site["origin"] + base + "/"
tags = (
    Path("src/app.html")
    .read_text()
    .split("<!-- tags-start -->")[1]
    .split("<!-- tags-end -->")[0]
)
index = "지역 및 업종 색인"
month = meta["months"][0]
urls = [root, root + "about/", root + "ranking/",root+"insights/"]
filings = json.loads((data / "filings.json").read_text())
urls.extend(root + "report/" + item["id"] + "/" for item in filings)


def page(path, title, html, summary=None, source=f"국민연금공단 {month} 기준"):
    dest = build / "explore" / path
    dest.mkdir(parents=True, exist_ok=True)
    url = root + "explore/" + (path + "/" if path else "")
    urls.append(url)
    heading = escape(title + " · " + site["name"])
    description = escape(
        summary
        or f"국민연금 {month} 기준 {title} 목록에서 사업장 규모와 추정 평균 연봉을 살펴보세요."
    )
    nav = f'<a href="{base}/">기업도감 홈</a>'
    schema = ""
    if path:
        nav += f'<a href="{base}/explore/">{index}</a>'
        items = [(site["name"], root), (index, root + "explore/"), (title, url)]
        crumbs = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": n, "name": name, "item": link}
                for n, (name, link) in enumerate(items, 1)
            ],
        }
        schema = (
            '<script type="application/ld+json">'
            + json.dumps(crumbs, ensure_ascii=False).replace("<", "\\u003c")
            + "</script>"
        )
    nav += f'<a href="{base}/insights/">기업 인사이트</a>'
    (
        dest / "index.html"
    ).write_text(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{tags}<title>{heading}</title>
<link rel="icon" type="image/svg+xml" href="{base}/favicon.svg">
<link rel="canonical" href="{url}">
<meta name="description" content="{description}">
<meta property="og:site_name" content="{escape(site["name"])}">
<meta property="og:type" content="website">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{heading}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{root}share.png">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
{schema}
<style>body{{background:#f5faf8;color:#142c39;font:17px/1.65 system-ui;max-width:800px;margin:5% auto;padding:20px}}a{{display:inline-block;color:#096655;background:white;border-radius:12px;margin:4px;padding:12px;text-decoration:none}}</style></head><body>
<nav>{nav}</nav><h1>{escape(title)}</h1>{html}<p>{escape(source)}</p></body></html>""")


rows = []
for p in sorted(data.glob("b*.json")):
    rows.extend(json.loads(p.read_text()))
assert len(rows) == meta["total"]
assert len(meta["featured"]) == 120
links = ""
for key, field, title in [("g", 4, "업종별"), ("r", 2, "지역별")]:
    links += f"<h2>{title}</h2>"
    for i, label in enumerate(meta["labels" if key == "g" else "regions"]):
        slug = f"{key}{i}"
        subset = [a for a in rows if a[field] == i]
        links += f'<a href="{slug}/">{escape(label)}</a>'
        sample = "".join(
            f'<a href="{base}/company/?id={escape(a[0])}">{escape(a[1])}</a>'
            for a in subset[:24]
        )
        page(
            slug,
            label + " 사업장",
            f'<p>도감에 등록된 사업장 {len(subset):,}곳</p>{sample}<p><a href="{base}/search/?{key}={i}">전체 탐색</a></p>',
        )
names = Counter(f["name"] for f in filings)
links += (
    f"<h2>공시 기업</h2><p>금융감독원 DART 사업보고서를 확인한 기업 {len(filings):,}곳</p>"
)
lists = {}
for f in sorted(filings, key=lambda f: (f["name"], f["id"])):
    label = f["name"] + (" · " + f["id"] if names[f["name"]] > 1 else "")
    lists.setdefault(initial(f["name"]), []).append(
        f'<a href="{base}/report/{f["id"]}/">{escape(label)}</a>'
    )
for i, group in enumerate(GROUPS):
    if group not in lists:
        continue
    count = f"{len(lists[group]):,}곳"
    links += f'<a href="c{i}/">{group} {count}</a>'
    page(
        f"c{i}",
        f"공시 기업 {group}",
        f"<p>금융감독원 DART 사업보고서를 확인한 기업 {count}</p>"
        + "".join(lists[group]),
        f"금융감독원 DART 사업보고서를 확인한 공시 기업 {group} 목록 {count}입니다. 기업별 평균 급여와 직원 수, 재무제표를 확인하세요.",
        "금융감독원 DART 사업보고서 기준",
    )
page("", index, links)
sitemap = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for url in sorted(urls):
    SubElement(SubElement(sitemap, "url"), "loc").text = url
ElementTree(sitemap).write(
    build / "sitemap.xml", encoding="utf-8", xml_declaration=True
)
(build / "robots.txt").write_text(
    f"User-agent: *\nAllow: /\nSitemap: {root}sitemap.xml\n"
)
assert sum(f.stat().st_size for f in build.rglob("*") if f.is_file()) < 700000000
# 월중 정정도 감지한다. 생성 시각과 파일 시스템 순서에 의존하지 않는다.
digest = hashlib.sha256()
for file in sorted(data.glob("*.json")):
    digest.update(file.name.encode())
    digest.update(hashlib.sha256(file.read_bytes()).digest())
(build / "dataset.sha256").write_text(digest.hexdigest() + "\n")
