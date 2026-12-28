"""Validate the generated site, including HTML before hydration."""

import json
import os
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

root = Path("build")
prefix = os.getenv("VITE_PREFIX", "")
base = "https://firmdex.seorilabs.com" + prefix + "/"

private = {"search/", "collection/", "compare/", "company/", "report/"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = {}
        self.links = []
        self.schemas = []
        self.reading = None
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
        if tag == "script" and a.get("type") == "application/ld+json":
            self.reading = "json"
        if tag == "title":
            self.reading = "title"
        if tag in ("meta", "link"):
            key = a.get("name") or a.get("property") or a.get("rel")
            self.tags.setdefault(key, []).append(a.get("content") or a.get("href"))

    def handle_endtag(self, tag):
        if tag in ("script", "title"):
            self.reading = None

    def handle_data(self, data):
        if self.reading == "json":
            self.schemas.append(json.loads(data))
        if self.reading == "title":
            self.tags.setdefault("title", []).append(data.strip())


def check():
    pages = {str(p.relative_to(root))[:-10]: Page(p) for p in root.rglob("index.html")}
    home = pages[""]
    assert home.schemas == [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "기업도감",
            "alternateName": ["Firmdex", "firmdex.seorilabs.com"],
            "url": base,
        }
    ], "SEO-1"
    assert private <= pages.keys()
    assert "어떤 회사가 궁금하세요?" not in (root / "about/index.html").read_text()
    assert "데이터 읽는 법" in (root / "about/index.html").read_text()
    assert 'class="result' in (root / "ranking/index.html").read_text()
    import html as markup
    reports=json.loads((root/"data/filings.json").read_text())
    for company in reports:
        html = (root / "report" / company["id"] / "index.html").read_text()
        assert company["name"] in markup.unescape(html) and company["receipt"] in html and "재무제표" in html
    assert all("report/" + f["id"] + "/" in pages for f in reports), "SEO-3"
    public = set()
    titles = set()
    for route, page in pages.items():
        t = page.tags
        assert t.get("og:site_name") == ["기업도감"], route
        assert t["title"] == t["og:title"] and len(t["title"]) == 1, route
        assert t["description"] == t["og:description"] and len(t["description"]) == 1, (
            route
        )
        assert t["icon"] == [prefix + "/favicon.svg"], route
        if route:
            assert all(s["@type"] != "WebSite" for s in page.schemas), route
        if route in private:
            assert "canonical" not in t, route
            if route not in ("company/", "report/"):
                assert t["robots"] == ["noindex"], route
        else:
            assert "robots" not in t and t["canonical"] == t["og:url"] == [
                base + route
            ], route
            assert t["og:image"] == [base + "share.png"], route
            assert t["title"][0] not in titles, route
            titles.add(t["title"][0])
            public.add(base + route)
        if route.startswith("explore/") and route != "explore/":
            assert [s["@type"] for s in page.schemas] == ["BreadcrumbList"], route
            assert [i["item"] for i in page.schemas[0]["itemListElement"]] == [
                base,
                base + "explore/",
                base + route,
            ]
        for href in page.links:
            url = urlsplit(urljoin(base + route, href))
            if url.hostname == "firmdex.seorilabs.com":
                assert (
                    url.path.startswith(prefix + "/")
                    and url.path[len(prefix) + 1 :] in pages
                ), (route, href)
    locs = [el.text for el in ET.parse(root / "sitemap.xml").iterfind("{*}url/{*}loc")]
    assert sorted(public) == sorted(locs), "SEO-5"
    # Only crawlable links in public HTML count. Sitemap entries alone do not.
    reached, queue = {""}, [""]
    while queue:
        route = queue.pop()
        for href in pages[route].links:
            url = urlsplit(urljoin(base + route, href))
            target = url.path[len(prefix) + 1 :]
            if base + target in public and url._replace(
                query="", fragment=""
            ).geturl() == base + target and target not in reached:
                reached.add(target)
                queue.append(target)
    orphans = sorted(public - {base + route for route in reached})
    assert not orphans, ("unlinked pages", len(orphans), orphans[:3])
    # Each filing appears once, in one first-letter list.
    listed = [
        href
        for route, page in pages.items()
        if route.startswith("explore/")
        for href in page.links
        if href.startswith(prefix + "/report/")
    ]
    assert sorted(listed) == sorted(
        prefix + "/report/" + f["id"] + "/" for f in reports
    ), "filing links"
    assert not any(
        href.startswith(prefix + "/report/") for href in pages["explore/"].links
    ), "filing lists"
    sources = {f["id"]: set() for f in reports}
    for f in reports:
        for href in pages["report/" + f["id"] + "/"].links:
            if href.startswith(prefix + "/report/"):
                sources[href.split("/")[-2]].add(f["id"])
    years = Counter(f["year"] for f in reports)
    for f in reports:
        html = (root / "report" / f["id"] / "index.html").read_text()
        compared = years[f["year"]] >= 30
        assert ("같은 해 공시 기업과 비교" in html) == compared, ("comparison", f["id"])
        assert len(sources[f["id"]] - {f["id"]}) >= (5 if compared else 0), (
            "filing neighbours",
            f["id"],
        )
        title = pages["report/" + f["id"] + "/"].tags["title"][0]
        assert f["name"] in title and str(f["year"]) + "년 공시" in title, f["id"]
    # A query on the insights page would look like one more page to crawlers.
    for route, page in pages.items():
        assert not any(
            href.startswith(prefix + "/insights/?") for href in page.links
        ), ("insights query", route)
    assert "Sitemap: " + base + "sitemap.xml" in (root / "robots.txt").read_text()
    assert ET.parse(root / "favicon.svg").getroot().get("viewBox") == "0 0 96 96"
    assert (root / "share.png").read_bytes()[16:24] == bytes.fromhex("000004b000000276")
    print(len(pages), "HTML pages,", len(public), "canonical URLs verified")


if __name__ == "__main__":
    check()
