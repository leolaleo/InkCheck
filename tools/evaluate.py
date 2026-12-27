"""Evaluate a pre-labelled crop manifest. Keep related crops on the same page."""

import argparse
import csv
import io
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from PIL import Image
from rapidfuzz.distance.Levenshtein import distance

from inkcheck.ocr import FILES, ROOT, normalize, recognize, resize


def stats(pairs):
    pairs = [(normalize(t), normalize(p)) for t, p in pairs]
    if not pairs or any(not t for t, _ in pairs):
        raise ValueError("Every crop needs a reference")
    groups = [(re.findall("[0-9]+", t), re.findall("[0-9]+", p)) for t, p in pairs]
    digits = [("".join(t), "".join(p)) for t, p in groups if t]
    return dict(
        n=len(pairs),
        exact=sum(t == p for t, p in pairs),
        cer=sum(distance(t, p) for t, p in pairs) / sum(len(t) for t, _ in pairs),
        wer=sum(distance(t.split(), p.split()) for t, p in pairs)
        / sum(len(t.split()) for t, _ in pairs),
        numbered=len(digits),
        numbers_exact=sum(bool(t) and t == p for t, p in groups),
        digit_cer=sum(distance(t, p) for t, p in digits) / sum(len(t) for t, _ in digits)
        if digits
        else None,
        inserted_number_lines=sum(not t and bool(p) for t, p in groups),
    )


def tesseract(im):
    buf = io.BytesIO()
    resize(im).save(buf, format="PNG")
    text = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "7"],
        input=buf.getvalue(),
        capture_output=True,
        check=True,
        timeout=30,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    ).stdout
    return normalize(text.decode("utf8"))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def evaluate(manifest, out, baseline):
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or len(set(row["image"] for row in rows)) != len(rows):
        raise ValueError("Provide one row for each distinct crop")
    for row in rows:
        if (
            row["kind"] not in {"line", "number", "surname"}
            or not row["page"].strip()
            or not row["reference"].strip()
        ):
            raise ValueError(f"Missing source page, label or crop type in {row['image']}")
    results = []
    groups = defaultdict(list)
    for offset in range(0, len(rows), 16):
        batch = rows[offset : offset + 16]
        images = []
        for row in batch:
            path = (manifest.parent / row["image"]).resolve()
            if not path.is_relative_to(manifest.parent.resolve()):
                raise ValueError("Crops must be under the manifest directory")
            with Image.open(path) as image:
                images.append(image.convert("L"))
        outputs = recognize(images, [n for n in FILES if n != "digits"])
        # Crop type must be declared up front. Never force prose into a digit sequence.
        fields = [i for i, r in enumerate(batch) if r["kind"] == "number"]
        for i, d in zip(fields, recognize([images[i] for i in fields], ["digits"]), strict=True):
            outputs[i].update(d)
        for row, image, pred in zip(batch, images, outputs, strict=True):
            if baseline:
                pred["tesseract"] = {"text": tesseract(image)}
            for name, reading in pred.items():
                results.append(
                    dict(**row, reader=name, prediction=reading["text"], score=reading.get("score"))
                )
                groups[row["kind"], name].append((row["reference"], reading["text"]))
    report = [dict(kind=k, reader=r, **stats(data)) for (k, r), data in groups.items()]
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "predictions.csv", results)
    write_csv(out / "metrics.csv", report)
    for row in report:
        print("{kind:9} {reader:10} {exact:3}/{n:<3} CER {cer:.2%}".format(**row))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", type=Path, default=ROOT / "samples/galveston.csv")
    p.add_argument("--out", type=Path, default=ROOT / "runs/directory")
    p.add_argument("--tesseract", action="store_true")
    args = p.parse_args()
    evaluate(args.manifest, args.out, args.tesseract)
