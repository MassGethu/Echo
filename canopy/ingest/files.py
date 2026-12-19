"""Find media files, detect their format from bytes and check that they decode."""
from __future__ import annotations

import os
import warnings
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Iterable

from canopy.common import file_sha1

AUDIO, IMAGE = "audio", "image"
FORMAT_MODALITY = {
    "wav": AUDIO, "flac": AUDIO, "ogg": AUDIO, "mp3": AUDIO, "aiff": AUDIO, "m4a": AUDIO,
    "jpeg": IMAGE, "png": IMAGE, "gif": IMAGE, "webp": IMAGE, "tiff": IMAGE, "bmp": IMAGE, "heic": IMAGE,
}


@dataclass(frozen=True)
class MediaFile:
    """A discovered file. ``modality`` follows the bytes, or the glob if they are unknown."""

    rel_path: str
    modality: str
    format: str | None
    mismatch: bool  # the bytes disagree with the glob that matched


def walk(root: Path) -> tuple[list[str], list[Path]]:
    """Relative paths of all visible files, and all folders (for freshness checks)."""
    files, folders = [], []
    for folder, names, filenames in os.walk(root):
        names[:] = sorted(n for n in names if not n.startswith(".") and n != "__MACOSX")
        folders.append(Path(folder))
        for name in filenames:
            if not name.startswith("."):  # also skips macOS "._name.wav" side files
                files.append((Path(folder) / name).relative_to(root).as_posix())
    return sorted(files), folders


def matches(rel_path: str, pattern: str) -> bool:
    """Case-insensitive glob match where ``**`` spans any number of folders."""
    def step(parts: list[str], globs: list[str]) -> bool:
        if not globs:
            return not parts
        if globs[0] == "**":
            return step(parts, globs[1:]) or (bool(parts) and step(parts[1:], globs))
        return bool(parts) and fnmatchcase(parts[0], globs[0]) and step(parts[1:], globs[1:])
    return step(rel_path.lower().split("/"), pattern.lower().split("/"))


def sniff(head: bytes) -> str | None:
    """File format from its first bytes, or None if not recognised."""
    if head[:4] in (b"RIFF", b"RF64"):
        return {b"WAVE": "wav", b"WEBP": "webp"}.get(head[8:12])
    if head[:4] == b"FORM" and head[8:11] == b"AIF":
        return "aiff"
    if head[4:8] == b"ftyp":
        if head[8:12] in (b"heic", b"heix", b"mif1", b"msf1"):
            return "heic"
        return "m4a" if head[8:11] == b"M4A" else None
    for magic, name in ((b"fLaC", "flac"), (b"OggS", "ogg"), (b"ID3", "mp3"), (b"\xff\xd8\xff", "jpeg"),
                        (b"\x89PNG", "png"), (b"GIF8", "gif"), (b"II*\0", "tiff"), (b"MM\0*", "tiff"), (b"BM", "bmp")):
        if head.startswith(magic):
            return name
    if len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0:
        return "mp3"
    return None


def discover(root: Path, rel_paths: Iterable[str], audio_glob: list[str], image_glob: list[str]) -> list[MediaFile]:
    """Media files among ``rel_paths``, with the modality taken from their bytes."""
    found = []
    for rel in rel_paths:
        if any(matches(rel, p) for p in audio_glob):
            expected = AUDIO
        elif any(matches(rel, p) for p in image_glob):
            expected = IMAGE
        else:
            continue
        try:
            with open(root / rel, "rb") as handle:
                kind = sniff(handle.read(16))
        except OSError:
            kind = None  # recorded as unreadable by inspect()
        modality = FORMAT_MODALITY.get(kind, expected)
        found.append(MediaFile(rel, modality, kind, modality != expected))
    return found


def _audio(path: Path) -> dict:
    import soundfile as sf

    try:
        with sf.SoundFile(path) as sound:
            # Read every block: a header can be fine while the data is cut off.
            frames = sum(len(block) for block in sound.blocks(blocksize=1 << 18, dtype="float32"))
            rate, channels = sound.samplerate, sound.channels
    except sf.LibsndfileError as first:
        import librosa  # slow import, needed only for formats libsndfile lacks

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # librosa announces its own fallback
                signal, rate = librosa.load(path, sr=None, mono=False)
        except Exception as second:
            raise ValueError(f"{first}; fallback: {type(second).__name__} {second}".strip()) from second
        channels, frames = (1, signal.shape[0]) if signal.ndim == 1 else signal.shape
    if not frames:
        raise ValueError("no audio samples")
    return {"duration_s": frames / rate, "sample_rate": int(rate), "channels": int(channels)}


def _image(path: Path) -> dict:
    from PIL import Image

    with Image.open(path) as image:
        image.load()  # full decode, so truncated files are caught
        return {"width": image.width, "height": image.height}


def inspect(root: Path, file: MediaFile) -> dict:
    """Hash and decode one file. Failures are recorded in the result, never raised."""
    row = {"file_sha1": None, "readable": False, "read_error": None, "duration_s": None, "sample_rate": None,
           "channels": None, "width": None, "height": None}
    path = root / file.rel_path
    try:
        row["file_sha1"] = file_sha1(path)
        row.update(_audio(path) if file.modality == AUDIO else _image(path), readable=True)
    except Exception as error:  # one bad file must never stop the stage
        text = str(error).replace(str(path), file.rel_path)
        row["read_error"] = f"{type(error).__name__}: {text}"[:300]
    return row


def inspect_all(root: Path, files: list[MediaFile]) -> list[dict]:
    """``inspect`` for every file, in order. Decoders release the GIL, so threads help."""
    results = []
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        for i, row in enumerate(pool.map(lambda f: inspect(root, f), files), 1):
            results.append(row)
            if i % 1000 == 0:
                print(f"  decoded {i}/{len(files)}")
    return results
