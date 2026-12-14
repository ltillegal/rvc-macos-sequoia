"""Tests for the initial voice/index selection."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.defaults import pick_index, pick_voice  # noqa: E402


class PickVoiceTests(unittest.TestCase):
    def test_prefers_roman(self):
        self.assertEqual(
            pick_voice(["Alice.pth", "Roman_rvc.pth", "Zoe.pth"]),
            "Roman_rvc.pth",
        )

    def test_matches_roman_case_insensitively(self):
        self.assertEqual(pick_voice(["Alice.pth", "roman_v2.pth"]), "roman_v2.pth")

    def test_falls_back_to_first_sorted_name(self):
        self.assertEqual(pick_voice(["Zoe.pth", "Alice.pth"]), "Alice.pth")

    def test_empty_list(self):
        self.assertIsNone(pick_voice([]))
        self.assertIsNone(pick_voice(None))


class PickIndexTests(unittest.TestCase):
    def test_prefers_roman_index(self):
        paths = [
            "logs/added_IVF1_Flat_nprobe_1_Alice_v2.index",
            "logs/added_IVF988_Flat_nprobe_1_Roman_rvc_v2.index",
        ]
        self.assertEqual(
            pick_index(paths),
            "logs/added_IVF988_Flat_nprobe_1_Roman_rvc_v2.index",
        )

    def test_no_roman_index_leaves_it_empty(self):
        self.assertIsNone(pick_index(["logs/added_IVF1_Flat_nprobe_1_Alice_v2.index"]))
        self.assertIsNone(pick_index([]))
        self.assertIsNone(pick_index(None))


if __name__ == "__main__":
    unittest.main()
