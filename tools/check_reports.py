"""Rebuild the headline metrics directly from the stored readings."""

import csv
import json
import math
from collections import Counter

from rapidfuzz.distance.Levenshtein import distance

from inkcheck.ocr import ROOT

from .evaluate import stats

REPORTS = ROOT / "reports"


def read(path):
    with (REPORTS / path).open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def check(actual, expected):
    if not math.isclose(float(actual), float(expected), abs_tol=1e-9):
        raise AssertionError(f"Found {actual}, expected {expected}")


def main():
    config = json.loads((REPORTS / "original/results.json").read_text())
    rows = read("original/readings.csv")
    check(len(rows), config["line_count"])
    check(len({r["id"] for r in rows}), len(rows))
    check(len({r["id"].split("/")[0] for r in rows}), 9)
    for name, metrics in config["newspaper"].items():
        res = stats([(r["reference"], r[name]) for r in rows])
        for metric in ("cer", "wer"):
            check(res[metric], metrics[metric])
        check(res["exact"] / len(rows), metrics["exact"])
        check(sum(not r[name] for r in rows), metrics["empty"])
        print(
            f"{name:10} CER {res['cer']:.3%} | all digit groups correct {res['numbers_exact']}/{res['numbered']}"
        )
    delta = Counter()
    for r in rows:
        delta[r["id"].split("/")[0]] += distance(r["reference"], r["scan"]) - distance(
            r["reference"], r["noise"]
        )
    print("Fewer edits with Noise, by page", dict(delta))
    k = math.floor(len(rows) * config["review_fraction"])
    name = config["reader"]

    def disagreement(r):
        a, b = r[name], r["tesseract"]
        return distance(a, b) / max(1, len(a), len(b))

    orders = {
        "uncertainty": lambda r: float(r["confidence"]),
        "disagreement": lambda r: -disagreement(r),
    }
    for policy, key in orders.items():
        top = sorted(rows, key=lambda r: (key(r), r["id"]))[:k]
        hits = sum(r["reference"] != r[name] for r in top)
        wrong = sum(r["reference"] != r[name] for r in rows)
        summary = config["review"][policy]
        for metric, number in {
            "found": hits,
            "errors": wrong,
            "precision": hits / k,
            "recall": hits / wrong,
        }.items():
            check(number, summary[metric])
        print(f"{policy:14} {hits}/{wrong} errors found in {k} reviews")
    for part in ("field", "validation"):
        preds = read(f"replay/{part}_predictions.csv")
        for row in read(f"replay/{part}_metrics.csv"):
            subset = [r for r in preds if r["type"] == row.get("Field", "newspaper")]
            result = stats([(r["reference"], r[row["Reader"]]) for r in subset])
            check(result["cer"] * 100, row["CER %"])
            check(result["exact"], row[f"Exact / {len(subset)}"])
            if part == "validation":
                check(result["inserted_number_lines"], row["False number / 1003"])
                check(result["numbers_exact"], row["Number groups exact / 104"])
    directory = read("galveston/predictions.csv")
    for row in read("galveston/metrics.csv"):
        subset = [
            (r["reference"], r["prediction"])
            for r in directory
            if (r["kind"], r["reader"]) == (row["kind"], row["reader"])
        ]
        for k, v in stats(subset).items():
            if v is not None:
                check(v, row[k])
    stress = read("numbers/stress.csv")
    check(len({r["reference"] for r in stress}), 300)
    print(
        "Unseen font exact matches",
        {k: sum(r[k] == r["reference"] for r in stress) for k in stress[0] if k != "reference"},
    )
    print("Report checks passed")


if __name__ == "__main__":
    main()
