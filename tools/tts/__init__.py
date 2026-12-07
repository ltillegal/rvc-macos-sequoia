"""Pluggable text-to-speech backends for the Text -> Voice tab.

Two engines are bundled:

* ``supertonic`` - local neural TTS (ONNX, CPU), supports ru/en/lt;
* ``say`` - the macOS system voice, supports whatever voices the user has
  installed (ru/en here; macOS ships no Lithuanian voice).

Heavy imports are lazy: importing this package on a machine without the
``supertonic`` wheel (for example in the lint job) must not fail.
"""
from . import say_engine, supertonic_engine
from .text import normalize_text, split_text

ENGINE_SUPERTONIC = "supertonic"
ENGINE_SAY = "say"

ENGINE_LABELS = {
    ENGINE_SUPERTONIC: "Supertonic 3 (neural, ru/en/lt)",
    ENGINE_SAY: "macOS say (system voices)",
}


def engines() -> list[str]:
    return [ENGINE_SUPERTONIC, ENGINE_SAY]


def engine_label(engine: str) -> str:
    return ENGINE_LABELS.get(engine, engine)


def engine_from_label(label: str) -> str:
    """Map a dropdown label (or a raw engine id) back to the engine id.

    Gradio 3.34 dropdowns only accept string choices, so the UI shows the
    human-readable label and converts it here before calling an engine.
    """
    for engine in engines():
        if label in (engine, ENGINE_LABELS.get(engine, engine)):
            return engine
    raise ValueError("unknown TTS engine: %r" % (label,))


def languages(engine: str) -> list[str]:
    if engine == ENGINE_SUPERTONIC:
        return list(supertonic_engine.LANGUAGES)
    if engine == ENGINE_SAY:
        # Fall back to the two languages the fork ships translations for when
        # `say` is unavailable (for example on Linux dev machines).
        return say_engine.languages() or ["ru", "en"]
    raise ValueError("unknown TTS engine: %r" % (engine,))


def voices(engine: str, lang: str) -> list[str]:
    if engine == ENGINE_SUPERTONIC:
        return list(supertonic_engine.VOICES) if lang in supertonic_engine.LANGUAGES else []
    if engine == ENGINE_SAY:
        return say_engine.voices_for(lang)
    raise ValueError("unknown TTS engine: %r" % (engine,))


def synthesize(
    engine: str,
    text: str,
    voice: str,
    lang: str,
    speed: float,
    out_path: str,
    progress=None,
) -> str:
    text = normalize_text(text)
    if engine == ENGINE_SUPERTONIC:
        return supertonic_engine.synthesize(
            text=text,
            voice=voice,
            lang=lang,
            out_path=out_path,
            speed=speed,
            progress=progress,
        )
    if engine == ENGINE_SAY:
        return say_engine.synthesize(text=text, voice=voice, out_path=out_path, speed=speed)
    raise ValueError("unknown TTS engine: %r" % (engine,))


def ensure_model(progress=None) -> None:
    """Download the neural model if needed (no-op for other engines)."""
    supertonic_engine.ensure_model(progress=progress)
