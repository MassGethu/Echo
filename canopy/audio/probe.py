"""Run one real audio clip through the Perch 2.0 CPU inference path."""

import argparse
from pathlib import Path
from time import perf_counter

import bioacoustics_model_zoo as bmz
import numpy as np
import pandas as pd


def main() -> None:
    """Load Perch, embed one clip, and print the model dimensions and latency."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path)
    args = parser.parse_args()
    if not args.clip.is_file():
        parser.error(f"audio file does not exist: {args.clip}")

    model = bmz.Perch2(format="onnx", device="cpu")
    sample_rate = model.preprocessor.sample_rate
    window_seconds = model.preprocessor.sample_duration
    providers = model.tf_model.session.get_providers()
    if providers != ["CPUExecutionProvider"]:
        raise RuntimeError(f"Expected ONNX Runtime CPU, got {providers}")

    bounds = pd.MultiIndex.from_tuples(
        [(str(args.clip), 0.0, window_seconds)],
        names=["file", "start_time", "end_time"],
    )
    started = perf_counter()
    outputs = model.forward(
        pd.DataFrame(index=bounds),
        targets=("embedding",),
        raise_errors=True,
        return_dfs=False,
        progress_bar=False,
    )
    elapsed = perf_counter() - started
    embedding = outputs["embedding"]
    if (
        embedding.ndim != 2
        or embedding.shape[0] != 1
        or embedding.size == 0
        or not np.isfinite(embedding).all()
    ):
        raise RuntimeError(f"Expected one finite embedding, got shape {embedding.shape}")
    print(f"provider={providers[0]}")
    print(f"sample_rate_hz={sample_rate}")
    print(f"window_seconds={window_seconds}")
    print(f"embedding_size={embedding.shape[1]}")
    print(f"seconds_per_clip={elapsed:.3f}")


if __name__ == "__main__":
    main()
