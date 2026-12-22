import re
import unittest
from pathlib import Path

from scripts.build import build_library, transformer_labs as labs


class TransformerLabsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = next(d["source"] for d in build_library.LIBRARY_MODULES if d["id"] == labs.BOOK)
        text = (build_library.NOTES_ROOT / source).read_text(encoding="utf-8-sig")
        cls.chapters = build_library.split_chapters(text, "")[1]
        cls.folder = Path(build_library.OUTPUT_ROOT) / labs.BOOK

    def test_catalog_matches_manuscript_and_published_links(self):
        catalog = labs.catalog(self.chapters)
        self.assertEqual({n for n, key in catalog}, set(range(1, 15)))
        index = (self.folder / "index.html").read_text(encoding="utf-8")
        directory = index.split('class="tl-filter"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(
            re.findall(r'href="chapter-(\d+)\.html#lab-([\w-]+)"', directory),
            [(f"{i:02}", key) for i, key in catalog],
        )
        for number, chapter in enumerate(self.chapters, 1):
            markup = (self.folder / f"chapter-{number:02}.html").read_text(encoding="utf-8")
            keys = labs.MARKER.findall(chapter["body"])
            self.assertEqual(re.findall(r'data-lab="([^"]+)"', markup), keys)
            self.assertNotIn("<!--lab:", markup)
            expected = {"reader"} | {labs.LABS[k][0] for k in keys}
            for ext in ("css", "js"):
                delivered = re.findall(r'assets/transformer-labs/([a-z]+)\.' + ext + r'\?v=[a-f0-9]{10}', markup)
                self.assertEqual(set(delivered), expected)
                self.assertEqual(delivered[0], "reader")
                self.assertEqual(len(delivered), len(expected))
            for key in keys:
                self.assertEqual(markup.count(f'id="lab-{key}"'), 1)
                self.assertIn(f'href="#lab-{key}"', markup)
                bundle = labs.LABS[key][0]
                js = (labs.ASSETS / f"{bundle}.js").read_text(encoding="utf-8")
                self.assertIn(f"TransformerLabs.register('{key}',", js)
                self.assertTrue((labs.ASSETS / f"{bundle}.css").is_file())

    def test_markers_render_after_markdown_without_changing_other_content(self):
        raw = "## 模型\n\n<!--lab:bm25-->\n\n<!--lab:contrast-->\n"
        body = build_library.render_markdown(raw)
        rendered, head = labs.chapter(body)
        self.assertEqual(rendered.count('class="tl-lab"'), 2)
        self.assertEqual(head.count("retrieval.js"), 1)
        self.assertNotIn("decoder.js", head)
        self.assertIn('<h2 id=', rendered)
        self.assertEqual(labs.chapter("<p>other book</p>"), ("<p>other book</p>", ""))

    def test_reject_duplicate_missing_or_unknown_labs(self):
        for extra in ("<!--lab:decoder-->", "<!--lab:unknown-->"):
            with self.assertRaises(ValueError):
                labs.catalog([*self.chapters, {"body": extra}])
        with self.assertRaises(ValueError):
            labs.catalog(self.chapters[1:])
