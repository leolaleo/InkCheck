"""Prepare blind transcription sheets for an independent directory check."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image

from inkcheck.ocr import HASHES
from tools.evaluate import evaluate, write_csv


def inventory(root):
    seen, pages, rows = {}, {}, []
    for split in ("dev", "test"):
        for image in sorted((root / split).glob("*/*/*")):
            if image.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            page, kind = image.parts[-3:-1]
            if kind not in ("number", "line", "surname"):
                raise ValueError("Use line, number or surname for the crop folder")
            if pages.setdefault(page, split) != split:
                raise ValueError(f"Page {page} occurs in development and test")
            with Image.open(image) as src:
                digest = hashlib.sha256(
                    str(src.size).encode() + src.convert("L").tobytes()
                ).hexdigest()
            if digest in seen:
                raise ValueError(f"Identical crop detected in {image} and {seen[digest]}")
            seen[digest] = str(image)
            rows.append(
                dict(
                    image=image.relative_to(root).as_posix(),
                    page=page,
                    kind=kind,
                    reference="",
                    split=split,
                    sha256=digest,
                )
            )
    if set(pages.values()) != {"dev", "test"}:
        raise ValueError("Use different page IDs in dev and test. See docs/evaluation.md.")
    return rows


def run(folder, action, baseline=False):
    rows = inventory(folder)
    path = folder / "labels.csv"
    if action == "prepare":
        if path.exists():
            raise FileExistsError(
                "Keep the existing labels.csv. Use a new folder for another round."
            )
        write_csv(path, rows)
        print("Transcribe the reference column in", path, "without viewing predictions.")
        return
    with path.open(encoding="utf-8-sig", newline="") as f:
        labels = list(csv.DictReader(f))
    if len(rows) != len(labels):
        raise ValueError("Missing or additional crops")
    lookup = {r["image"]: r for r in labels}
    for r in rows:
        record = lookup[r["image"]]
        if any(record[key] != r[key] for key in r if key != "reference"):
            raise ValueError("Image or split changed since preparation")
        r["reference"] = record["reference"]
    chosen = [r for r in rows if r["split"] == action]
    if any(not r["reference"].strip() for r in chosen):
        raise ValueError(f"Fill every {action} label before scoring")
    out = folder / ("results_" + action)
    if out.exists():
        raise FileExistsError(
            "Results already exist. Preserve this evaluation with its original predictions."
        )
    manifest = folder / (action + "_manifest.csv")
    write_csv(manifest, chosen)
    evaluate(manifest, out, baseline)
    receipt = dict(
        split=action,
        pages=sorted({r["page"] for r in chosen}),
        manifest_hash=hashlib.sha256(manifest.read_bytes()).hexdigest(),
        models=HASHES,
    )
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "dev", "test"])
    p.add_argument("folder", type=Path)
    p.add_argument("--tesseract", action="store_true")
    args = p.parse_args()
    run(args.folder, args.action, args.tesseract)
