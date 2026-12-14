"""Default selections for the bundled voice model.

The macOS build ships with a single model, ``Roman_rvc.pth``, so the WebUI
should open ready to use it: that voice selected, its index chosen, and a
speech-friendly index rate.  When the model is missing (a fresh install before
the weights are downloaded) the helpers fall back to the first available entry
so the UI still works.
"""
import os

ROMAN_VOICE = "Roman_rvc.pth"


def pick_voice(names):
    """Return the voice that should be selected initially."""
    names = sorted(names or [])
    if not names:
        return None
    if ROMAN_VOICE in names:
        return ROMAN_VOICE
    for name in names:
        if "roman" in name.lower():
            return name
    return names[0]


def pick_index(paths):
    """Return the default index path, or ``None`` when no Roman index exists.

    A different model's index would make the output worse, so there is no
    generic fallback: an empty dropdown means "no index", which is safe.
    """
    paths = sorted(paths or [])
    for path in paths:
        base = os.path.basename(path).lower()
        if "roman" in base:
            return path
    return None
