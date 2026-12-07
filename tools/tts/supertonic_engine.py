"""Supertonic 3: local neural TTS on ONNX Runtime.

The model is MIT-licensed code with OpenRAIL-M weights, 99M parameters, 31
languages (including ru, en and lt), ten built-in voices and 44.1 kHz output.
It runs on the CPU through ``onnxruntime``, which this app already depends on.

The weights (~400 MB) are not shipped with the app: they are downloaded from
Hugging Face on first use.  The repository is pinned to a revision so the file
sizes below stay valid, and the download bypasses ``huggingface_hub`` because
this app pins an old hub version for gradio 3.34.
"""
import os
import threading
import urllib.request
from pathlib import Path

REPO = "supertone-oss-archive/supertonic-3"
REVISION = "aafc6e32416a594460b32413efc49d7fe4ce6d46"
BASE_URL = "https://huggingface.co/%s/resolve/%s/" % (REPO, REVISION)

# Relative path -> exact size in bytes.  model_ready() treats a size mismatch
# as a broken download and fetches the file again.
MODEL_FILES = {
    "LICENSE": 15007,
    "config.json": 174,
    "onnx/duration_predictor.onnx": 3700147,
    "onnx/text_encoder.onnx": 36416150,
    "onnx/tts.json": 8253,
    "onnx/unicode_indexer.json": 277676,
    "onnx/vector_estimator.onnx": 256534781,
    "onnx/vocoder.onnx": 101424195,
    "voice_styles/F1.json": 292046,
    "voice_styles/F2.json": 292423,
    "voice_styles/F3.json": 290794,
    "voice_styles/F4.json": 291808,
    "voice_styles/F5.json": 291479,
    "voice_styles/M1.json": 291748,
    "voice_styles/M2.json": 292055,
    "voice_styles/M3.json": 290198,
    "voice_styles/M4.json": 291522,
    "voice_styles/M5.json": 291469,
}

VOICES = ("F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5")
LANGUAGES = ("ru", "en", "lt")
TOTAL_BYTES = sum(MODEL_FILES.values())

_engine = None
_styles: dict[str, object] = {}
_lock = threading.Lock()


def model_dir() -> Path:
    """Directory holding the weights (``SUPERTONIC_CACHE_DIR`` overrides it)."""
    override = os.environ.get("SUPERTONIC_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".cache" / "supertonic3"


def missing_files() -> list[str]:
    """Relative paths that are absent or have the wrong size."""
    root = model_dir()
    missing = []
    for name, size in MODEL_FILES.items():
        path = root / name
        try:
            if path.is_file() and path.stat().st_size == size:
                continue
        except OSError:
            pass
        missing.append(name)
    return missing


def model_ready() -> bool:
    return not missing_files()


def _download(name: str, progress=None, done: int = 0) -> int:
    """Download one file atomically; returns the number of bytes written."""
    size = MODEL_FILES[name]
    destination = model_dir() / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    url = BASE_URL + name
    request = urllib.request.Request(
        url, headers={"User-Agent": "RVC-WebUI-TTS/1.0 (+https://github.com/ltillegal/rvc-macos-sequoia)"}
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response, open(
            temporary, "wb"
        ) as target:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                target.write(block)
                done += len(block)
                if progress is not None:
                    progress(
                        min(1.0, done / TOTAL_BYTES),
                        "Downloading Supertonic model (%s)" % name,
                    )
        if temporary.stat().st_size != size:
            raise RuntimeError(
                "Supertonic model file %s has %d bytes, expected %d"
                % (name, temporary.stat().st_size, size)
            )
        os.replace(temporary, destination)
        return size
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def ensure_model(progress=None) -> None:
    """Download every missing file, reporting progress as (fraction, message)."""
    missing = missing_files()
    if not missing:
        return
    done = 0
    for name in missing:
        done = _download(name, progress=progress, done=done)


def _load_engine():
    """Load the ONNX sessions once per process."""
    global _engine
    with _lock:
        if _engine is None:
            try:
                from supertonic import TTS
            except ImportError as exc:
                raise RuntimeError(
                    "Supertonic is not installed; install the requirements again "
                    "(pip install supertonic==1.3.1)"
                ) from exc
            if not model_ready():
                raise RuntimeError(
                    "Supertonic model is not downloaded yet; call ensure_model() first"
                )
            _engine = TTS(model_dir=str(model_dir()), auto_download=False)
        return _engine


def synthesize(
    text: str,
    voice: str,
    lang: str,
    out_path: str,
    speed: float = 1.0,
    total_steps: int = 8,
    progress=None,
) -> str:
    """Synthesize with Supertonic and write a WAV file."""
    if voice not in VOICES:
        raise ValueError("unknown Supertonic voice: %r" % (voice,))
    if lang not in LANGUAGES:
        raise ValueError("unsupported Supertonic language: %r" % (lang,))
    ensure_model(progress=progress)
    engine = _load_engine()
    with _lock:
        style = _styles.get(voice)
        if style is None:
            style = engine.get_voice_style(voice_name=voice)
            _styles[voice] = style
    wav, _duration = engine.synthesize(
        text=text,
        voice_style=style,
        total_steps=total_steps,
        speed=float(speed),
        lang=lang,
        max_chunk_length=300,
        silence_duration=0.15,
    )
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    engine.save_audio(wav, out_path)
    return out_path
