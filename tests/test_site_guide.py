from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def test_guide_destinations_and_illustrations():
    page = BeautifulSoup((ROOT / "guide.html").read_text(encoding="utf8"), "html.parser")
    intro = page.select_one("#start.if-guide")
    assert intro and page.select_one("#main-content .markdown-body")
    assert len(intro.select(".ig-demo figure img")) == 3
    for element in intro.select("[href], [src]"):
        url = urlsplit(element.get("href") or element["src"])
        if url.path:
            assert not url.netloc and (ROOT / unquote(url.path)).is_file(), url
        else:
            assert page.find(id=url.fragment), url
    for group in intro.select("[role=group]"):
        assert len(group.select('[aria-pressed="true"]')) == 1
        for button in group.select("button"):
            panel = intro.find(id=button["aria-controls"])
            assert panel and panel.has_attr("hidden") == (button["aria-pressed"] == "false")


def test_every_guided_destination_loads_the_same_tour():
    guide = BeautifulSoup((ROOT / "guide.html").read_text(encoding="utf8"), "html.parser")
    targets = {urlsplit(link["href"]).path for link in guide.select('a[href*="tour=1"]')}
    assert targets == {"cockpit.html", "index.html", "library/index.html",
                       "library/hot200-extra/index.html", "library/ai-handwriting/index.html"}
    for target in targets:
        path = ROOT / target
        page = BeautifulSoup(path.read_text(encoding="utf8"), "html.parser")
        for ext, attr in (("js", "src"), ("css", "href")):
            resources = page.select(f'[{attr}*="guide/tour.{ext}"]')
            assert len(resources) == 1, target
            asset = (path.parent / urlsplit(resources[0][attr]).path).resolve()
            assert asset == ROOT / "assets" / "guide" / f"tour.{ext}" and asset.is_file()
