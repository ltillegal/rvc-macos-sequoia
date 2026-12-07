"""Split text into TTS-sized chunks.

Engines synthesize short utterances better than a whole page: the prosody stays
stable and a failure costs one sentence instead of the whole text.  The splitter
keeps sentence punctuation (the engines use it for pauses) and packs sentences
into chunks of at most ``max_chars`` characters.
"""
import re

# A sentence ends after . ! ? or an ellipsis, followed by whitespace.  The
# look-behind keeps the punctuation inside the sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?\u2026])\s+")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_INLINE_SPACE = re.compile(r"[ \t\r\f\v]+")

# Supertonic's tokenizer only knows a small punctuation set and raises
# "unsupported character" for typographic dashes and quotes, which is exactly
# what pasted marketing copy contains.  Map them to ASCII equivalents before
# any engine sees the text.  Letters (including Lithuanian diacritics) pass
# through untouched.
_TRANSLATION = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u00ab": '"',
        "\u00bb": '"',
        "\u2026": "...",
        "\u00a0": " ",
        "\u2009": " ",
        "\u202f": " ",
        "\u200b": "",
        "\u00ad": "",
        "\u2022": "-",
        "\u00b7": " ",
    }
)


def normalize_text(text: str) -> str:
    """Replace typographic punctuation with ASCII the TTS engines accept."""
    text = (text or "").translate(_TRANSLATION)
    return _INLINE_SPACE.sub(" ", text).strip()


def _hard_split(sentence: str, max_chars: int) -> list[str]:
    """Split one over-long sentence on word boundaries."""
    parts: list[str] = []
    rest = sentence.strip()
    while len(rest) > max_chars:
        cut = rest.rfind(" ", 0, max_chars)
        if cut < max_chars // 2:
            # No useful space (or a single giant token): cut it anyway.
            cut = max_chars
        parts.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        parts.append(rest)
    return parts


def split_text(text: str, max_chars: int = 280) -> list[str]:
    """Return non-empty chunks of at most ``max_chars`` characters.

    Paragraph breaks are preserved as chunk boundaries; whitespace inside a
    paragraph is normalised to single spaces.
    """
    if max_chars < 20:
        raise ValueError("max_chars must be at least 20")
    text = (text or "").strip()
    if not text:
        return []

    chunks: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        paragraph = _INLINE_SPACE.sub(" ", paragraph).strip()
        if not paragraph:
            continue

        sentences = [s.strip() for s in _SENTENCE_END.split(paragraph) if s.strip()]
        buffer = ""
        for sentence in sentences:
            candidate = (buffer + " " + sentence).strip() if buffer else sentence
            if len(candidate) <= max_chars:
                buffer = candidate
                continue
            if buffer:
                chunks.append(buffer)
            for part in _hard_split(sentence, max_chars):
                chunks.append(part)
            buffer = ""
        if buffer:
            chunks.append(buffer)

    return [chunk for chunk in chunks if chunk]
