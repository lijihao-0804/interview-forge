"""Guard the relationship between chapter sources, lesson bundles and generated pages."""
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.build import build_library, transformer_labs as labs


class CourseLabTests(unittest.TestCase):
    def test_lab_asset_version_tracks_content_across_checkout_line_endings(self):
        with TemporaryDirectory() as directory, patch.object(labs, "ASSETS", Path(directory)):
            asset = labs.ASSETS / "lesson.js"
            asset.write_bytes(b"let n = 1;\n")
            original = labs.asset_tag(asset.name)
            asset.write_bytes(b"let n = 1;\r\n")
            self.assertEqual(labs.asset_tag(asset.name), original)
            asset.write_bytes(b"let n = 2;\r\n")
            self.assertNotEqual(labs.asset_tag(asset.name), original)

    def test_course_directories_link_to_matching_chapter_experiments(self):
        modules = {m["id"]: m for m in build_library.LIBRARY_MODULES}
        for book in labs.COURSES:
            with self.subTest(book=book):
                module = modules[book]
                source = build_library.NOTES_ROOT / module["source"]
                text = source.read_text(encoding="utf-8-sig")
                chapters = build_library.split_chapters(text, module["title"])[1]
                folder = build_library.OUTPUT_ROOT / book
                catalog = labs.catalog(chapters, book)
                definitions = labs.registry(book)
                index = (folder / "index.html").read_text(encoding="utf-8")
                self.assertIn(labs.preview_assets(book), index)
                self.assertIn(build_library.mark_cross_page_links(labs.directory(catalog, book)), index)
                links = index.split('class="tl-filter"', 1)[1].split("</section>", 1)[0]
                self.assertEqual(
                    re.findall(r'href="chapter-(\d+)\.html#lab-([\w-]+)"', links),
                    [(f"{number:02}", key) for number, key in catalog],
                )
                for number, chapter in enumerate(chapters, 1):
                    body = (folder / f"chapter-{number:02}.html").read_text(encoding="utf-8")
                    keys = labs.MARKER.findall(chapter["body"])
                    self.assertNotIn("<!--lab:", body)
                    self.assertEqual(re.findall(r'data-lab="([^"]+)"', body), keys)
                    self.assertIn(labs.assets(definitions[k][0] for k in keys), body)
                    if keys:
                        nav = body.split('class="tl-jumps"', 1)[1].split('</nav>', 1)[0]
                        self.assertEqual(re.findall(r'href="#lab-([\w-]+)"', nav), keys)
                    for key in keys:
                        self.assertEqual(body.count(f'id="lab-{key}"'), 1)
                        script = labs.ASSETS / (definitions[key][0] + ".js")
                        self.assertRegex(script.read_text(encoding="utf-8"),
                                         rf"""TransformerLabs\.register\(['"]{re.escape(key)}['"],""")

    def test_new_course_markers_cannot_be_cross_wired(self):
        with self.assertRaises(ValueError):
            labs.catalog([{"body": "<!--lab:decoder-->"}], "deep-learning")
        with self.assertRaises(ValueError):
            labs.catalog([{"body": ""}], "redis")
