"""Tests for collapsing checkpoint variants into one model file."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.model_names import (  # noqa: E402
    consolidate_models,
    epoch_of,
    model_base,
    step_of,
)


def write(directory: Path, name: str, payload: bytes) -> Path:
    path = directory / name
    path.write_bytes(payload)
    return path


class ModelNameTests(unittest.TestCase):
    def test_strips_epoch_and_step(self):
        self.assertEqual(model_base("Roman_rvc_e100_s3500"), "Roman_rvc")
        self.assertEqual(model_base("Roman_rvc_e200"), "Roman_rvc")
        self.assertEqual(model_base("Voice_epoch25_step875"), "Voice")
        self.assertEqual(model_base("Voice_sm"), "Voice")
        self.assertEqual(model_base("Voice_v2"), "Voice")
        self.assertEqual(model_base("plain_name"), "plain_name")

    def test_epoch_and_step(self):
        self.assertEqual(epoch_of("Roman_rvc_e100_s3500"), 100)
        self.assertEqual(epoch_of("Voice_epoch25"), 25)
        self.assertEqual(epoch_of("Voice_sm"), -1)
        self.assertEqual(step_of("Voice_e100_s3500"), 3500)


class ConsolidateTests(unittest.TestCase):
    def test_epochs_collapse_to_the_latest_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "Roman_e25_s875.pth", b"e25")
            write(root, "Roman_e100_s3500.pth", b"e100")
            write(root, "Roman_e200_s7000.pth", b"e200")

            actions = consolidate_models(root)

            self.assertEqual(actions, [("Roman", 2)])
            self.assertEqual(sorted(p.name for p in root.glob("*.pth")), ["Roman.pth"])
            self.assertEqual((root / "Roman.pth").read_bytes(), b"e200")
            hidden = sorted(p.name for p in (root / ".checkpoints" / "Roman").iterdir())
            self.assertEqual(hidden, ["Roman_e100_s3500.pth", "Roman_e25_s875.pth"])

    def test_plain_model_wins_over_checkpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "Voice_e100.pth", b"e100")
            write(root, "Voice.pth", b"final")
            write(root, "Voice_e200.pth", b"e200")

            consolidate_models(root)

            self.assertEqual((root / "Voice.pth").read_bytes(), b"final")
            self.assertEqual(sorted(p.name for p in root.glob("*.pth")), ["Voice.pth"])
            hidden = sorted(p.name for p in (root / ".checkpoints" / "Voice").iterdir())
            self.assertEqual(hidden, ["Voice_e100.pth", "Voice_e200.pth"])

    def test_different_voices_are_not_merged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "Alice.pth", b"alice")
            write(root, "Bob_e10.pth", b"bob10")
            write(root, "Bob_e20.pth", b"bob20")

            actions = consolidate_models(root)

            self.assertEqual(actions, [("Bob", 1)])
            names = sorted(p.name for p in root.glob("*.pth"))
            self.assertEqual(names, ["Alice.pth", "Bob.pth"])
            self.assertEqual((root / "Bob.pth").read_bytes(), b"bob20")

    def test_training_gd_files_group_with_the_plain_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "Voice_G.pth", b"g")
            write(root, "Voice_D.pth", b"d")
            write(root, "Voice.pth", b"final")

            consolidate_models(root)

            self.assertEqual((root / "Voice.pth").read_bytes(), b"final")
            self.assertEqual(sorted(p.name for p in root.glob("*.pth")), ["Voice.pth"])

    def test_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "Voice_e1.pth", b"1")
            write(root, "Voice_e2.pth", b"2")
            consolidate_models(root)
            self.assertEqual(consolidate_models(root), [])
            self.assertEqual(sorted(p.name for p in root.glob("*.pth")), ["Voice.pth"])

    def test_ignores_other_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, "notes.txt", b"x")
            write(root, "Voice.index", b"x")
            self.assertEqual(consolidate_models(root), [])
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["Voice.index", "notes.txt"])

    def test_missing_directory_is_fine(self):
        self.assertEqual(consolidate_models("/nonexistent/path/for/test"), [])


if __name__ == "__main__":
    unittest.main()
