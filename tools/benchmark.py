"""Time warm inference on the included crops. Excludes startup and file I/O."""

import argparse
import csv
import json
import time

import numpy as np
import torch
from PIL import Image

from inkcheck.ocr import ROOT, recognize


def measure(kind, readers, device, rounds):
    with (ROOT / "samples/galveston.csv").open(encoding="utf8") as f:
        files = [r["image"] for r in csv.DictReader(f) if r["kind"] == kind]
    crops = []
    for path in files:
        with Image.open(ROOT / "samples" / path) as im:
            crops.append(im.convert("RGB"))
    recognize(crops[:2], readers, device)
    timings = []
    for _ in range(rounds):
        for crop in crops:
            t0 = time.perf_counter()
            recognize([crop], readers, device)
            timings.append((time.perf_counter() - t0) * 1000)
    return {
        "kind": kind,
        "readers": readers,
        "n": len(timings),
        "median_ms": round(float(np.median(timings)), 2),
        "p95_ms": round(float(np.percentile(timings, 95)), 2),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    p.add_argument("--rounds", type=int, default=3)
    a = p.parse_args()
    if a.rounds < 1:
        p.error("Use at least one round")
    if a.device == "cuda" and not torch.cuda.is_available():
        p.error("No GPU available")
    runs = [
        measure(k, n, a.device, a.rounds)
        for k, n in [
            ("line", ["noise"]),
            ("line", ["noise", "scan", "mixed"]),
            ("number", ["digits"]),
        ]
    ]
    print(
        json.dumps(
            dict(
                device=a.device,
                torch=str(torch.__version__),
                threads=torch.get_num_threads(),
                runs=runs,
            ),
            indent=2,
        )
    )
