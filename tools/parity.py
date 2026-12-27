"""Optional checkpoint check against the archived newspaper run. Requires pyarrow."""

import argparse
import csv
import hashlib
import io
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

from inkcheck.ocr import ROOT, recognize


def verify(path):
    with path.open("rb") as file:
        sha = hashlib.sha256()
        for block in iter(lambda: file.read(1024**2), b""):
            sha.update(block)
    if sha.hexdigest() != "3151f0fd787273f49e87ef30702eea0f296542f0f65039e6da9b6132694c5b23":
        raise ValueError("Expected the original newspaper Parquet file")
    with (ROOT / "reports/original/readings.csv").open(encoding="utf8", newline="") as f:
        wanted = {row["id"]: row["noise"] for row in csv.DictReader(f)}
    seen = set()
    mismatch = []
    crops = pq.read_table(
        path, columns=["page_id", "line_id", "png"], filters=[("split", "=", "test")]
    )
    for batch in crops.to_batches(max_chunksize=16):
        rows = batch.to_pylist()
        images = [Image.open(io.BytesIO(r["png"])).convert("L") for r in rows]
        for r, pred in zip(rows, recognize(images), strict=True):
            key = r["page_id"] + "/" + r["line_id"]
            if key in seen:
                raise ValueError("Duplicate line " + key)
            seen.add(key)
            if pred["noise"]["text"] != wanted[key]:
                mismatch.append(key)
    if seen != set(wanted):
        raise ValueError("Incomplete crop set")
    print(f"Noise text matches {len(seen) - len(mismatch)} of {len(seen)} archived readings.")
    if mismatch:
        print("Check CPU versus GPU decoding near tied outputs.", mismatch[:10])
        raise SystemExit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parquet", type=Path)
    verify(p.parse_args().parquet)
