import unittest
from xml.etree import ElementTree as ET

from scripts.build.build_html_site import MathMLParser, math_html
from scripts.build.build_library import normalize_chapter_markdown, render_markdown


class TransformerMathTests(unittest.TestCase):
    def test_attention_in_chapter(self):
        source = r"""$$
\boxed{
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}\left(
\frac{QK^T}{\sqrt{d_k}}
\right)V
}
$$"""
        markup = render_markdown(normalize_chapter_markdown(source))
        self.assertNotRegex(markup, "boxed|operatorname")
        box = ET.fromstring(markup).find(".//menclose[@notation='box']")
        self.assertIsNotNone(box)
        self.assertEqual([n.text for n in box.findall(".//mi[@mathvariant='normal']")],
                         ["Attention", "softmax"])
        self.assertIsNotNone(box.find(".//mfrac/mrow/msqrt/mrow/msub"))

    def test_projection_dimensions(self):
        markup = math_html(
            r"\underbrace{X}_{4\times768} \underbrace{W_Q}_{768\times64}"
            r"=\underbrace{Q}_{4\times64}", display=True)
        self.assertNotIn("underbrace", markup)
        terms = ET.fromstring(markup).findall("./math/mrow/munder")
        self.assertEqual(["".join(t[1].itertext()) for t in terms], ["4×768", "768×64", "4×64"])
        self.assertEqual([t.findtext("munder/mo") for t in terms], ["⏟"] * 3)
        self.assertIsNotNone(terms[1].find("munder/mrow/msub"))

    def test_accents_and_ellipsis(self):
        for command, letter in [("hat", "y"), ("bar", "r"), ("widetilde", "C")]:
            node = ET.fromstring(math_html(f"\\{command} {letter}_t"))
            self.assertEqual(node.findtext(".//msub/mover/mrow/mi"), letter)
        self.assertEqual(MathMLParser(r"\ldots").parse(), "<mo>…</mo>")

    def test_embedding_array(self):
        markup = math_html(r"\begin{array}{c|c}\text{Token ID}&x\\ \hline 0&0.1\end{array}")
        self.assertNotRegex(markup, r"hline|c\|c")
        rows = ET.fromstring(markup).findall(".//mtable/mtr")
        self.assertEqual(["".join(row.itertext()) for row in rows], ["Token IDx", "00.1"])

    def test_existing_paths(self):
        self.assertEqual(MathMLParser(r"\hat{x}").parse(),
                         "<mover><mrow><mi>x</mi></mrow><mo>^</mo></mover>")
        self.assertEqual(MathMLParser(r"\unknown").parse(), '<mi mathvariant="normal">unknown</mi>')
        self.assertEqual(math_html("x_1"), '<span class="plain-math" aria-label="x_1">x<sub>1</sub></span>')
