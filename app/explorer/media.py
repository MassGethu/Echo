"""Pictures and sound clips made on demand from the raw files."""
from __future__ import annotations

import io
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

STRIP_SECONDS = 30.0  # longest stretch of sound shown at once
TOP_HZ = 12_000


def span(duration_s: float, start_s: float, end_s: float) -> tuple[float, float]:
    """The stretch to show: the whole recording, or 30 s around the window."""
    if duration_s <= STRIP_SECONDS:
        return 0.0, duration_s
    first = min(max(0.0, (start_s + end_s - STRIP_SECONDS) / 2), duration_s - STRIP_SECONDS)
    return first, first + STRIP_SECONDS


def read_audio(path: Path, start_s: float, end_s: float) -> tuple[np.ndarray, int]:
    """Mono samples between two times."""
    import soundfile as sf

    try:
        with sf.SoundFile(path) as sound:
            rate = sound.samplerate
            sound.seek(min(int(start_s * rate), sound.frames))
            signal = sound.read(max(0, int((end_s - start_s) * rate)), dtype="float32", always_2d=True)
        return signal.mean(axis=1), rate
    except sf.LibsndfileError:
        import librosa  # slow import, only for formats libsndfile lacks

        return librosa.load(path, sr=None, mono=True, offset=start_s, duration=end_s - start_s)


def _png(image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


@lru_cache(maxsize=256)
def spectrogram(path: Path, mtime_ns: int, start_s: float, end_s: float, width: int, height: int) -> bytes:
    """Black ink on transparent paper: darker means louder. Low notes at the bottom."""
    from PIL import Image

    signal, rate = read_audio(path, start_s, end_s)
    size = 1024
    if len(signal) < size:
        signal = np.pad(signal, (0, size - len(signal)))
    starts = np.linspace(0, len(signal) - size, width).astype(int)
    frames = signal[starts[:, None] + np.arange(size)] * np.hanning(size)
    power = 20 * np.log10(np.abs(np.fft.rfft(frames, axis=1)) + 1e-6)
    power = power[:, : max(2, math.ceil(min(TOP_HZ, rate / 2) / rate * size))]
    floor, peak = np.percentile(power, 45), np.percentile(power, 99.7)
    ink = np.clip((power - floor) / max(peak - floor, 1e-6), 0, 1) ** 1.4
    alpha = Image.fromarray((ink.T[::-1] * 255).astype(np.uint8)).resize((width, height), Image.Resampling.BILINEAR)
    image = Image.new("RGBA", (width, height), (22, 24, 26, 0))
    image.putalpha(alpha)
    return _png(image)


def wav_clip(path: Path, start_s: float, end_s: float) -> bytes:
    """A stretch of any recording as WAV, which every browser plays."""
    import soundfile as sf

    signal, rate = read_audio(path, start_s, end_s)
    out = io.BytesIO()
    sf.write(out, signal, rate, format="WAV", subtype="PCM_16")
    return out.getvalue()


@lru_cache(maxsize=256)
def photo(path: Path, mtime_ns: int, box: tuple[float, float, float, float] | None, longest: int) -> bytes:
    """A photo as JPEG, cropped to a normalised box if one is given."""
    from PIL import Image, ImageOps

    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source) if box is None else source  # boxes refer to stored pixels
        image = image.convert("RGB")
    if box:
        x, y, w, h = box
        image = image.crop((int(x * image.width), int(y * image.height),
                            max(int(x * image.width) + 1, int((x + w) * image.width)),
                            max(int(y * image.height) + 1, int((y + h) * image.height))))
    image.thumbnail((longest, longest))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()
