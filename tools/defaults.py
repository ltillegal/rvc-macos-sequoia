"""Default selections for the bundled voice models.

The macOS build ships with ``Roman_rvc.pth``; after training a speech-specific
voice it can also contain ``Roman_speech.pth``.  The WebUI should open ready to
use: the speech model when it exists, otherwise the original Roman voice, and
the index that belongs to that same voice.  When the models are missing (a
fresh install before the weights are downloaded) the helpers fall back to the
first available entry so the UI still works.
"""
import os

# Newest/most specific voice wins: the speech model trained on dry speech is
# preferred over the original mixed-domain one when both are installed.
PREFERRED_VOICES = ("Roman_speech.pth", "Roman_rvc.pth")


def pick_voice(names):
    """Return the voice that should be selected initially."""
    names = sorted(names or [])
    if not names:
        return None
    for preferred in PREFERRED_VOICES:
        if preferred in names:
            return preferred
    for name in names:
        if "roman" in name.lower():
            return name
    return names[0]


def pick_index(paths, voice=None):
    """Return the default index path for *voice*, or ``None``.

    The index is tied to the training data it was built from, so an index that
    matches the selected voice (for example ``..._Roman_speech_...`` for
    ``Roman_speech.pth``) is preferred.  An index of another voice would make
    the output worse, so there is no generic fallback: an empty dropdown means
    "no index", which is safe.
    """
    paths = sorted(paths or [])
    stem = os.path.splitext(voice or "")[0].lower()
    if stem:
        for path in paths:
            base = os.path.basename(path).lower()
            if stem in base:
                return path
    for path in paths:
        base = os.path.basename(path).lower()
        if "roman" in base:
            return path
    return None
