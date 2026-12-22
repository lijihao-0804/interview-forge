"""Offline authorization and audio boundary tests."""

import unittest

if __package__:
    from .hybrid_client import audible
    from .hybrid_relay import authorize
else:
    from hybrid_client import audible
    from hybrid_relay import authorize

URL = "http://127.0.0.1:19588"
PATH = "/api/v1/voice-lab/media"


class MediaTests(unittest.TestCase):
    def test_bound_and_consumed(self):
        grant = {"subject": "alice", "frames": [], "arm": "A"}
        grants = {"unique": grant}
        headers = {"Origin": URL, "X-Lab-Grant": "unique", "X-Lab-Auth": "alice"}
        for key, value in (
            ("Origin", "https://foreign.invalid"),
            ("X-Lab-Grant", "gone"),
            ("X-Lab-Auth", "bob"),
        ):
            self.assertIsNone(authorize({**headers, key: value}, grants, URL, PATH))
        self.assertIsNone(authorize(headers, grants, URL, PATH + "?arm=C"))
        self.assertEqual(authorize(headers, grants, URL, PATH), grant)
        self.assertIsNone(authorize(headers, grants, URL, PATH))

    def test_energy(self):
        self.assertFalse(audible(bytes(480)))
        self.assertTrue(audible(b"\0\x04" * 240))


if __name__ == "__main__":
    unittest.main()
