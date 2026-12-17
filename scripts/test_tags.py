from html.parser import HTMLParser
from pathlib import Path
import sys


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_head = False
        self.verifications = []
        self.naver = []
        self.containers = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "head":
            self.in_head = True
        if self.in_head and a.get("name") == "google-site-verification":
            self.verifications.append(a["content"])
        if self.in_head and a.get("name") == "naver-site-verification":
            self.naver.append(a["content"])
        if self.in_head and "googletagmanager.com/gtm.js" in a.get("src", ""):
            assert "async" in a
            self.containers.append(a["src"])

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


paths = (
    list(Path("build").rglob("*.html"))
    if "--built" in sys.argv
    else [Path("src/app.html")]
)
assert paths
for path in paths:
    page = Tags()
    html = path.read_text()
    page.feed(html)
    assert page.verifications == ["FtLTgB38pDEj44uwkBu1VmWeYTh-OXeX5aVqhCqbvCE"], path
    assert page.naver == ["c140a59c3432d82cfe4d3b995ab96c16e3197fab"], path
    assert page.containers == [
        "https://www.googletagmanager.com/gtm.js?id=GTM-MZMTZLKQ"
    ], path
    assert (
        html.index("gtag('consent'")
        < html.index("gtag('js'")
        < html.index("googletagmanager.com/gtm.js")
    )
print(len(paths), "pages checked")
