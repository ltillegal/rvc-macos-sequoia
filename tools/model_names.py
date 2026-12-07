"""Collapse checkpoint variants of one voice into a single model file.

A trained RVC voice is often shipped as several files: the same model saved at
different epochs (``Roman_e25.pth`` ... ``Roman_e200.pth``) or as a plain model
plus intermediate checkpoints.  Showing every file in the "Inferencing voice"
dropdown makes a library of several people hard to navigate, so the app keeps
one file per voice:

* known training suffixes are stripped repeatedly: ``_e25``, ``_epoch25``,
  ``_s3500``, ``_step3500``, ``_sm``, ``_best``, ``_final``, ``_v2``, ``_G``,
  ``_D``;
* files with the same stripped name belong to one voice;
* a plain ``<name>.pth`` wins; otherwise the most trained checkpoint (highest
  epoch/step) wins;
* the winner is renamed to ``<name>.pth`` and every other file is moved into
  ``<weights>/.checkpoints/<name>/`` so nothing is lost and the dropdown lists
  exactly one entry per voice.

The operation is idempotent: a second run finds one file and does nothing.
"""
import os
import re
from pathlib import Path

_SUFFIX = re.compile(r"[_-](?:e|epoch|s|step)\d+$|[_-](?:sm|best|final|v\d+|[gd])$", re.IGNORECASE)
_EPOCH = re.compile(r"[_-]e(?:poch)?(\d+)", re.IGNORECASE)
_STEP = re.compile(r"[_-]s(?:tep)?(\d+)", re.IGNORECASE)


def model_base(stem: str) -> str:
    """Strip training suffixes from a checkpoint stem."""
    base = stem
    while True:
        stripped = _SUFFIX.sub("", base)
        if stripped == base:
            break
        base = stripped
    return base or stem


def epoch_of(stem: str) -> int:
    match = _EPOCH.search(stem)
    return int(match.group(1)) if match else -1


def step_of(stem: str) -> int:
    match = _STEP.search(stem)
    return int(match.group(1)) if match else -1


def choose_best(paths: list[Path], base: str) -> Path:
    """Pick the released checkpoint: a plain name first, then the latest epoch."""
    def rank(path: Path) -> tuple[int, int, int, str]:
        plain = 1 if path.stem == base else 0
        return (plain, epoch_of(path.stem), step_of(path.stem), path.name)

    return max(paths, key=rank)


def _unique_destination(directory: Path, name: str) -> Path:
    destination = directory / name
    counter = 1
    while destination.exists():
        destination = directory / ("%s.%d%s" % (Path(name).stem, counter, Path(name).suffix))
        counter += 1
    return destination


def consolidate_models(weights_dir) -> list[tuple[str, int]]:
    """Keep one ``<name>.pth`` per voice; return ``[(name, hidden_count), ...]``.

    Files are never deleted; the losing checkpoints move into
    ``<weights_dir>/.checkpoints/<name>/``.
    """
    root = Path(weights_dir)
    if not root.is_dir():
        return []

    groups: dict[str, list[Path]] = {}
    for path in root.iterdir():
        if not path.is_file() or path.suffix.lower() != ".pth":
            continue
        base = model_base(path.stem)
        if not base or base in (".", "..") or os.sep in base:
            continue
        groups.setdefault(base, []).append(path)

    consolidated: list[tuple[str, int]] = []
    for base, paths in groups.items():
        if len(paths) < 2:
            continue
        best = choose_best(paths, base)
        target = root / (base + ".pth")
        if best != target:
            os.replace(best, target)
        hidden_dir = root / ".checkpoints" / base
        hidden_dir.mkdir(parents=True, exist_ok=True)
        moved = 0
        for path in paths:
            if path == best:
                continue
            destination = _unique_destination(hidden_dir, path.name)
            os.replace(path, destination)
            moved += 1
        consolidated.append((base, moved))

    return consolidated
