"""Score the saved human reviews against the Galveston crop manifest."""

import csv
import json
import unicodedata
from pathlib import Path

from rapidfuzz.distance.Levenshtein import distance

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "reports/manual_review"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def crop_key(row):
    return row["page"], " ".join(row[k] for k in ("x0", "y0", "x1", "y1")), row["kind"]


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def summarize(rows, column):
    exact = edits = characters = 0
    differences = []
    for record, crop in rows:
        expected, actual = normalize(crop["reference"]), normalize(record[column])
        edits += distance(expected, actual)
        characters += len(expected)
        exact += expected == actual
        if expected != actual:
            differences.append(dict(line=record["line"], image=crop["image"],
                                    transcription=actual, reference=expected))
    return dict(lines=len(rows), exact=exact, accuracy=exact / len(rows),
                edits=edits, reference_characters=characters, cer=edits / characters,
                differences=differences)


def evaluate():
    refs = {crop_key(r): r for r in read_csv(ROOT / "samples/galveston.csv")}
    predictions = {(crop_key(r), r["reader"]): r["prediction"]
                   for r in read_csv(ROOT / "reports/galveston/predictions.csv")}
    groups = {}
    for filename, kind in (("lines-first", "line"), ("lines-final", "line"),
                           ("fields-final", "surname"), ("numbers-final", "number")):
        records = json.loads((REVIEW / f"{filename}.json").read_text(encoding="utf8"))
        rows = []
        seen = set()
        for record in records:
            key = (record["source"].removeprefix("Scan "), record["box"], kind)
            if key in seen or key not in refs:
                raise ValueError(f"Unknown or repeated crop in {filename}: {key}")
            seen.add(key)
            if record["original"] != predictions[key, record["reader"]]:
                raise ValueError(f"Original prediction changed in {filename}: {key}")
            rows.append((record, refs[key]))
        if seen != {key for key in refs if key[2] == kind}:
            raise ValueError(f"Incomplete set of {kind} crops in {filename}")
        groups[filename] = rows

    stages = {}
    for stage, filename, column in (("original", "lines-final", "original"),
                                    ("first_review", "lines-first", "transcript"),
                                    ("latest_review", "lines-final", "transcript")):
        rows = groups[filename]
        stages[stage] = summarize(rows, column)
        stages[stage]["pending"] = (len(rows) if stage == "original" else
                                    sum(row["status"] != "accepted" for row, _ in rows))
    approvals = {name: sum(row["status"] == "accepted" for row, _ in rows)
                 for name, rows in groups.items() if name.endswith("-final")}
    return dict(collection="Galveston", stages=stages, final_accepted=approvals)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
