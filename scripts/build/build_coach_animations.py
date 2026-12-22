"""Freeze trusted site player routes. Run python -m scripts.build.build_coach_animations."""
import json
from pathlib import Path

from interview_forge.core.paths import ROOT
from interview_forge.core.problem_catalog import PROBLEM_BY_ID
from scripts.build.build_html_site import VISUAL_EMBEDS


def catalog():
    items = {}
    for page, (filename, params) in VISUAL_EMBEDS.items():
        pid = int(Path(page).name.split("-", 1)[0])
        assert set(params) <= {"mode", "panel"} and len(params) <= 1
        assert Path(filename).name == filename and (ROOT / "books/hot100/05-可视化" / filename).is_file()
        assert pid not in items
        items[pid] = [PROBLEM_BY_ID[pid]["title"], filename, str(params.get("mode", "")), str(params.get("panel", ""))]
    extra = json.loads((ROOT / "data/hot200-extra.json").read_text("utf-8"))
    for row in extra if isinstance(extra, list) else extra["problems"]:
        pid = int(row["id"])
        assert pid not in items and (ROOT / f"library/hot200-extra/demos/{pid}.html").is_file()
        items[pid] = [row["title"], "", "", ""]
    return {str(k): items[k] for k in sorted(items)}


if __name__ == "__main__":
    output = json.dumps(catalog(), ensure_ascii=False, separators=(",", ":")).replace('],"', '],\n"')
    (ROOT / "assets/coach-animations.json").write_text(output + "\n", encoding="utf-8")
