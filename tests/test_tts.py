"""Unit tests for the TTS layer; they need no audio hardware and no network."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.tts import engine_from_label, engine_label, engines, languages, normalize_text, split_text, voices  # noqa: E402
from tools.tts import say_engine, supertonic_engine  # noqa: E402


class TextSplitTests(unittest.TestCase):
    def test_keeps_sentences_and_punctuation(self):
        chunks = split_text("Привет! Как дела? Хорошо…", max_chars=280)
        self.assertEqual(chunks, ["Привет! Как дела? Хорошо…"])

    def test_respects_max_chars(self):
        text = "one two three four five six seven eight nine ten. " * 4
        for chunk in split_text(text, max_chars=40):
            self.assertLessEqual(len(chunk), 40)

    def test_splits_on_paragraph_break(self):
        chunks = split_text("first line\n\nsecond line")
        self.assertEqual(chunks, ["first line", "second line"])

    def test_empty_input(self):
        self.assertEqual(split_text("   \n  "), [])

    def test_hard_split_without_spaces(self):
        chunks = split_text("a" * 90, max_chars=30)
        self.assertEqual(chunks, ["a" * 30, "a" * 30, "a" * 30])

    def test_rejects_tiny_budget(self):
        with self.assertRaises(ValueError):
            split_text("hello", max_chars=5)


class NormalizeTests(unittest.TestCase):
    def test_typographic_punctuation(self):
        text = "Prieš jus – visa EMMEBI „Beauty Experience“ linija…"
        self.assertEqual(
            normalize_text(text),
            'Prieš jus - visa EMMEBI "Beauty Experience" linija...',
        )

    def test_nbsp_and_soft_hyphen(self):
        self.assertEqual(normalize_text("a\u00a0b\u00adc"), "a bc")

    def test_newlines_survive(self):
        self.assertEqual(normalize_text("first\n\nsecond"), "first\n\nsecond")


class SayEngineTests(unittest.TestCase):
    SAMPLE = "\n".join(
        [
            "Milena              ru_RU    # Здравствуйте! Меня зовут Милена.",
            "Eddy (Английский (США)) en_US    # Hello! My name is Eddy.",
            "Bad News            en_US    # Hello! My name is Bad News.",
            "not a voice line",
        ]
    )

    def test_parse_voices(self):
        parsed = say_engine.parse_voices(self.SAMPLE)
        self.assertEqual([v["name"] for v in parsed], ["Milena", "Eddy (Английский (США))", "Bad News"])
        self.assertEqual([v["lang"] for v in parsed], ["ru", "en", "en"])

    def test_command_uses_a_text_file_and_clamps_rate(self):
        command = say_engine.say_command("/tmp/text.txt", "Milena", "/tmp/out.wav", speed=99)
        self.assertEqual(command[0], "say")
        self.assertIn("-f", command)
        self.assertIn("/tmp/text.txt", command)
        self.assertEqual(command[command.index("-r") + 1], "400")
        self.assertIn("--file-format=WAVE", command)
        self.assertIn("--data-format=LEI16@22050", command)
        self.assertEqual(command[command.index("-v") + 1], "Milena")

    def test_rate_floor(self):
        command = say_engine.say_command("/tmp/t.txt", "Milena", "/tmp/o.wav", speed=0.1)
        self.assertEqual(command[command.index("-r") + 1], "80")


class SupertonicEngineTests(unittest.TestCase):
    def test_languages_and_voices(self):
        self.assertEqual(languages("supertonic"), ["ru", "en", "lt"])
        self.assertEqual(voices("supertonic", "lt"), list(supertonic_engine.VOICES))
        self.assertEqual(voices("supertonic", "xx"), [])

    def test_manifest_has_no_empty_sizes(self):
        self.assertTrue(all(size > 0 for size in supertonic_engine.MODEL_FILES.values()))
        for name in ("config.json", "onnx/vector_estimator.onnx", "voice_styles/F1.json"):
            self.assertIn(name, supertonic_engine.MODEL_FILES)

    def test_download_base_is_pinned(self):
        self.assertIn(supertonic_engine.REVISION, supertonic_engine.BASE_URL)
        self.assertTrue(supertonic_engine.BASE_URL.endswith("/"))

    def test_missing_files_in_an_empty_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = os.environ.get("SUPERTONIC_CACHE_DIR")
            os.environ["SUPERTONIC_CACHE_DIR"] = directory
            try:
                self.assertFalse(supertonic_engine.model_ready())
                self.assertEqual(
                    len(supertonic_engine.missing_files()),
                    len(supertonic_engine.MODEL_FILES),
                )
            finally:
                if previous is None:
                    os.environ.pop("SUPERTONIC_CACHE_DIR", None)
                else:
                    os.environ["SUPERTONIC_CACHE_DIR"] = previous

    def test_bad_voice_and_language_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                supertonic_engine.synthesize("x", "ZZ", "ru", directory + "/o.wav")
            with self.assertRaises(ValueError):
                supertonic_engine.synthesize("x", "F1", "de", directory + "/o.wav")


class EngineLabelTests(unittest.TestCase):
    def test_labels_are_strings_and_unique(self):
        labels = [engine_label(name) for name in engines()]
        self.assertTrue(all(isinstance(label, str) for label in labels))
        self.assertEqual(len(labels), len(set(labels)))

    def test_round_trip(self):
        for engine in engines():
            self.assertEqual(engine_from_label(engine_label(engine)), engine)
            self.assertEqual(engine_from_label(engine), engine)

    def test_unknown_label(self):
        with self.assertRaises(ValueError):
            engine_from_label("('Supertonic 3 (neural, ru/en/lt)', 'supertonic')")


class RegistryTests(unittest.TestCase):
    def test_unknown_engine(self):
        with self.assertRaises(ValueError):
            languages("nope")
        with self.assertRaises(ValueError):
            voices("nope", "ru")


if __name__ == "__main__":
    unittest.main()
