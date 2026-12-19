"""Model-sized audio windows and descriptive signal quality measurements."""

from collections.abc import Iterator

import numpy as np


def window_starts(samples: int, length: int, hop: int) -> Iterator[int]:
    """Yield overlapping window starts, stopping once a window covers the tail."""
    for start in range(0, samples, hop):
        yield start
        if start + length >= samples:
            break


def quality_metrics(samples: np.ndarray, sample_rate: int) -> dict[str, float]:
    """Measure native audio before resampling, padding, or model normalization."""
    power = np.square(samples, dtype=np.float64)
    floor = 1e-12
    rms_db = 10 * np.log10(max(float(power.mean()), floor))
    frame = max(1, round(sample_rate * 0.020))
    starts = np.arange(0, len(power), frame)
    energies = np.add.reduceat(power, starts) / np.minimum(frame, len(power) - starts)
    low, high = np.quantile(energies, [0.20, 0.90])
    snr = 10 * np.log10(max(high, floor) / max(low, floor))
    clipping = np.mean(np.abs(samples) >= 1.0)
    # Broadband power gates silence. Energy contrast is only an SNR proxy,
    # so a steady signal can still receive some quality credit.
    audibility = np.clip((rms_db + 60) / 40, 0, 1)
    contrast = np.clip(snr / 30, 0, 1)
    quality = audibility * (0.5 + 0.5 * contrast) * (1 - clipping)
    return dict(
        rms_db=float(rms_db),
        snr_db_est=float(snr),
        clipping_frac=float(clipping),
        quality=float(quality),
    )
