"""Positive and negative controls for the synthetic Chrome voice observer."""
import unittest

import numpy as np

from tests.coach_voice_latency_browser import (
    FRONT, MS, THRESHOLD, TILE, TOTAL, measure, quiet_after, signal,
)


class VoiceMeasurementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.codes = signal()
        cls.tiles = np.repeat(cls.codes, 2, axis=1)

    def fixture(self, tiles):
        return np.concatenate([
            np.full(120 * MS, THRESHOLD, dtype=np.int16),
            tiles[:FRONT].ravel(),
            np.zeros(180 * MS, dtype=np.int16),
            tiles[FRONT:].ravel(),
            np.zeros(100 * MS, dtype=np.int16),
        ])

    def test_same_audio_has_different_externally_annotated_first_fact(self):
        self.assertTrue(np.array_equal(self.codes, signal()))
        audio = self.fixture(self.tiles)
        for filler, interval in ((False, [120, 520]), (True, [700, 940])):
            with self.subTest(filler=filler):
                r = measure(audio, self.codes, filler)
                self.assertEqual(r["web_audio_first_ms"], 120)
                self.assertEqual(r["front_end_ms"], 520)
                self.assertEqual(r["expert_first_ms"], 700)
                self.assertEqual(r["handoff_gap_ms"], 180)
                self.assertEqual(r["last_sound_ms"], 1260)
                self.assertEqual(r["first_info_audio_ms"], interval)
                self.assertTrue(r["first_info_complete"])
                self.assertEqual(r["decoded_tiles"], TOTAL)
                self.assertFalse(r["repeated_tiles"] or r["truncated"])

    def test_missing_leading_expert_and_trailing_codes(self):
        tiles = self.tiles.copy()
        tiles[[0, FRONT, -1]] = 0
        r = measure(self.fixture(tiles), self.codes, True)
        self.assertEqual(r["missing_tiles"], [0, FRONT, TOTAL - 1])
        self.assertTrue(r["truncated"])
        self.assertFalse(r["first_info_complete"])
        self.assertIsNone(r["handoff_gap_ms"])
        self.assertEqual(r["web_audio_first_ms"], 130)
        self.assertEqual(r["last_sound_ms"], 1250)

    def test_duplicate_is_detected_even_without_a_duration_change(self):
        tiles = self.tiles.copy()
        tiles[FRONT + 24] = tiles[FRONT + 23]
        r = measure(self.fixture(tiles), self.codes, True)
        self.assertEqual(r["missing_tiles"], [FRONT + 24])
        self.assertEqual(r["repeated_tiles"], 1)
        self.assertFalse(r["first_info_complete"])
        self.assertIsNone(r["first_info_audio_ms"][1])

    def test_reordered_output_and_interrupted_gap(self):
        tiles = self.tiles.copy()
        tiles[[7, 8]] = tiles[[8, 7]]
        audio = self.fixture(tiles)
        audio[600*MS:601*MS] = 2000
        r = measure(audio, self.codes, False)
        self.assertFalse(r["ordered"])
        self.assertFalse(r["first_info_complete"])
        self.assertIsNone(r["handoff_gap_ms"])

    def test_silence_is_neither_a_start_nor_a_success(self):
        r = measure(np.zeros(TILE * 5, dtype=np.int16), self.codes, False)
        self.assertIsNone(r["web_audio_first_ms"])
        self.assertEqual(r["first_info_audio_ms"], [None, None])
        self.assertEqual(r["missing_tiles"], list(range(TOTAL)))

    def test_click_needs_observable_quiet_and_rejects_a_late_return(self):
        click = 12 * TILE
        audio = np.zeros(click + 600*MS, dtype=np.int16)
        audio[:click + 128] = self.tiles.ravel()[:click + 128]
        r = measure(audio, self.codes, False, click=click)
        self.assertTrue(r["active_before_click"])
        self.assertEqual(r["silence_ms"], 2.67)
        self.assertFalse(r["late_audio"])
        self.assertIsNone(r["truncated"])
        self.assertFalse(r["first_info_complete"])
        self.assertIsNone(quiet_after(audio[:click + 3*128], click)["silence_ms"])
        audio[-100] = -3000
        self.assertTrue(quiet_after(audio, click)["late_audio"])
