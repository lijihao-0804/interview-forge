from collections import Counter
import json
from pathlib import Path
from xml.etree import ElementTree

from bs4 import BeautifulSoup


def test_public_track_and_category_counts_match_visible_entries():
    shelf = Path(__file__).resolve().parents[1] / "library" / "index.html"
    page = BeautifulSoup(shelf.read_text(encoding="utf-8"), "html.parser")
    cards = page.select("#moduleGrid .module-card")
    tracks = Counter(card["data-track"] for card in cards)
    categories = Counter((card["data-track"], card["data-category"]) for card in cards)

    track_buttons = page.select(".track-card[data-track-filter]:not(#projectNotesTrack)")
    assert {button["data-track-filter"] for button in track_buttons} == set(tracks)
    for button in track_buttons:
        assert int(button.select_one(".track-meta").get_text(strip=True).split()[0]) == tracks[button["data-track-filter"]]

    chips = {
        (group["data-track-group"], chip["data-cat-filter"]): int(chip.select_one(".chip-n").get_text())
        for group in page.select("[data-track-group]")
        for chip in group.select("[data-cat-filter]")
    }
    assert chips == dict(categories)


def test_every_public_book_has_its_own_jacket_and_original_destination():
    root = Path(__file__).resolve().parents[1]
    folder = root / "library"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    covers = json.loads((root / "scripts/build/book_covers.json").read_text(encoding="utf8"))
    expected = {m["id"]: m["url"] for m in manifest["modules"]}
    expected["exam-practice"] = "exam-practice/index.html"
    assert set(covers) == set(expected)
    shelf = BeautifulSoup((folder / "index.html").read_text(encoding="utf8"), "html.parser")
    hub = BeautifulSoup((folder / "exam-practice/index.html").read_text(encoding="utf8"), "html.parser")
    found = {}
    drawings = set()
    for page, base in ((shelf, folder), (hub, folder / "exam-practice")):
        for jacket in page.select(".book-jacket"):
            image = jacket.select_one("img")
            path = (base / image["src"]).resolve()
            key = path.stem
            assert path.parent == folder / "assets/covers"
            assert key not in found
            assert image["alt"] == "" and image["loading"] == "lazy"
            assert jacket.b.get_text() == covers[key][0]
            drawing = path.read_bytes()
            assert drawing not in drawings
            drawings.add(drawing)
            svg = ElementTree.fromstring(drawing)
            assert svg.get("viewBox") == "0 0 240 160"
            assert not svg.findall(".//{*}script")
            found[key] = (base / jacket.find_parent("a")["href"]).resolve()
            assert found[key].is_file()
    assert found == {key: (folder / href).resolve() for key, href in expected.items()}
