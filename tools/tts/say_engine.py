"""macOS system TTS via the ``say`` command.

``say`` ships with macOS, needs no downloads and works offline.  The voice set
depends on the system and on the voices the user installed; Lithuanian has no
system voice, so the UI falls back to Supertonic for ``lt``.
"""
import os
import re
import shutil
import subprocess
import tempfile

# "Milena              ru_RU    # Здравствуйте! ..."
# The name may contain spaces and localised parentheses, so match the locale
# only when it is separated by two or more spaces.
_VOICE_LINE = re.compile(
    r"^(?P<name>.+?)\s+(?P<locale>[a-z]{2}_[A-Z]{2})\s*(?:#.*)?$"
)

_voice_cache: list[dict] | None = None


def available() -> bool:
    """True when the macOS ``say`` binary is present."""
    return shutil.which("say") is not None


def parse_voices(output: str) -> list[dict]:
    """Parse the output of ``say -v '?'`` into dicts with name/lang/locale."""
    voices: list[dict] = []
    for line in (output or "").splitlines():
        match = _VOICE_LINE.match(line.rstrip())
        if not match:
            continue
        locale = match.group("locale")
        voices.append(
            {
                "name": match.group("name").strip(),
                "locale": locale,
                "lang": locale.split("_")[0],
            }
        )
    return voices


def list_voices(refresh: bool = False) -> list[dict]:
    """Installed system voices (cached for the process)."""
    global _voice_cache
    if _voice_cache is None or refresh:
        if not available():
            _voice_cache = []
        else:
            try:
                result = subprocess.run(
                    ["say", "-v", "?"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
            except (OSError, subprocess.SubprocessError):
                _voice_cache = []
            else:
                _voice_cache = parse_voices(result.stdout)
    return list(_voice_cache or [])


def voices_for(lang: str) -> list[str]:
    """Names of the installed voices for a two-letter language code."""
    return [voice["name"] for voice in list_voices() if voice["lang"] == lang]


def languages() -> list[str]:
    """Languages that have at least one installed system voice."""
    return sorted({voice["lang"] for voice in list_voices()})


def say_command(text_file: str, voice: str, out_path: str, speed: float = 1.0) -> list[str]:
    """Build the ``say`` argv.

    The text goes through ``-f`` so a chunk that starts with ``-`` cannot be
    mistaken for an option, and so the command line never contains user text.
    """
    rate = int(round(175 * float(speed)))
    rate = max(80, min(400, rate))
    return [
        "say",
        "-v",
        voice,
        "-r",
        str(rate),
        "-o",
        out_path,
        "--file-format=WAVE",
        # say refuses WAVE without an explicit data format ("fmt?"); the
        # system voices are 22.05 kHz, so do not fake-upsample here.
        "--data-format=LEI16@22050",
        "-f",
        text_file,
    ]


def synthesize(text: str, voice: str, out_path: str, speed: float = 1.0) -> str:
    """Synthesize ``text`` with a system voice; returns ``out_path``."""
    if not available():
        raise RuntimeError(
            "macOS `say` is not available on this system; use the Supertonic engine"
        )

    directory = os.path.dirname(os.path.abspath(out_path)) or "."
    os.makedirs(directory, exist_ok=True)
    text_file = ""
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".txt", dir=directory, delete=False
        ) as handle:
            handle.write(text)
            text_file = handle.name
        command = say_command(text_file, voice, out_path, speed)
        result = subprocess.run(command, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise RuntimeError("`say` failed: %s" % (detail or "unknown error"))
        if not os.path.isfile(out_path) or os.path.getsize(out_path) < 44:
            raise RuntimeError("`say` produced no audio file")
        return out_path
    finally:
        if text_file:
            try:
                os.unlink(text_file)
            except OSError:
                pass
