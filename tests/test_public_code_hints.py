"""Only user-selected public statements can be offered as interview clues."""

import unittest

from interview_forge.services.public_code_hints import suggest


def notes(source, kind="code", start=1, end=None, suffix=".py"):
    return suggest(
        {
            "kind": kind,
            "path": "sample" + suffix,
            "start": start,
            "end": end or len(source.splitlines()),
        },
        source,
    )


class PublicHints(unittest.TestCase):
    def test_non_source_incomplete_and_secret_like_names_stay_manual(self):
        for s in [
            "# if x == 1:\n#   return y\n",
            '"""note\nif x == 1:\n    return y\n"""\n',
            "if passcode is None:\n    return read_cookie()\n",
            "if len(x)<123456789:\n    return y\n",
            "if check(x):\n    return 'do not share this message'\n",
            "if unknown < 4:\n    while True:\n        return some_value()\n",
            "if broken(\n    return y\n",
        ]:
            with self.subTest(s=s):
                self.assertFalse(notes(s))
        sample = "if stock < 20:\n    return retry()\n"
        self.assertFalse(notes(sample, end=1))
        self.assertFalse(notes(sample, start=2))
        self.assertFalse(notes(sample, kind="doc"))
        self.assertFalse(notes(sample, suffix=".txt"))
        self.assertEqual(notes(sample)[0]["start"], 1)

    def test_negative_conditions_and_conditional_assertions(self):
        self.assertIn(
            "（cold或stale）且enabled",
            notes("if (cold or stale) and enabled:\n    refresh()\n")[0]["text"],
        )
        self.assertIn(
            "不是root且expires小于last.expires",
            notes("if last is not root and expires < last.expires:\n    expires = last.expires\n")[0]["text"],
        )
        self.assertIn(
            "不在", notes("if item not in queue:\n    emit(item)\n")[0]["text"]
        )
        self.assertFalse(
            notes(
                "def test_example():\n    if batch:\n        assert total == 77", "test"
            )
        )
        self.assertFalse(
            notes("def test_example():\n    assert session_token == 1234", "test")
        )

    def test_long_test_has_last_assertion_without_truncating_the_value(self):
        rows = ["def test_price():", "    db = Container(size=10)"]
        rows.extend(f"    assert unit.compute({i}) > {i}" for i in range(24))
        rows.append("    self.assertNotIn(3, bucket)")
        hints = notes("\n".join(rows), "test")
        self.assertGreater(len(hints), 1)
        self.assertEqual(hints[-1]["end"], len(rows))
        self.assertIn("断言3不在bucket", hints[-1]["text"])
        self.assertTrue(all(len(h["text"]) <= 370 for h in hints))

    def test_multiple_samples_stay_distinct(self):
        answer = notes(
            "def test_high():\n    assert x > 2\ndef test_equal():\n    assert x == 2\n",
            "test",
        )
        self.assertEqual([n["start"] for n in answer], [1, 3])
        self.assertIn("大于", answer[0]["text"])
        self.assertIn("等于", answer[1]["text"])
