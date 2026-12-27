"""Compare the offline reader with stored PyTorch outputs on the same PNGs."""

import base64
import csv
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    with (ROOT / "reports/galveston/predictions.csv").open(encoding="utf-8") as f:
        crops = {}
        for row in csv.DictReader(f):
            key = (row["image"], row["kind"])
            crops.setdefault(key, {})[row["reader"]] = row["prediction"]

    compared = 0
    differences = []
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.goto((ROOT / "InkCheck.html").as_uri())
        page.wait_for_selector("#edit")
        for (image, kind), expected in crops.items():
            data = base64.b64encode((ROOT / "samples" / image).read_bytes()).decode()
            actual = page.evaluate(
                """async ([data, mode]) => {
                    const bytes = Uint8Array.from(atob(data), c=>c.charCodeAt(0));
                    const body = new FormData();
                    body.set("file",new File([bytes],"sample.png",{type:"image/png"}));
                    body.set("mode",mode);
                    return (await api("read",body)).rows[0].readers;
                }""",
                [data, "field" if kind == "surname" else kind],
            )
            for reader, result in actual.items():
                compared += 1
                if result["text"] != expected[reader]:
                    differences.append((image, reader, result["text"], expected[reader]))
        browser.close()
    print(f"{len(crops)} images, {compared} readings, {len(differences)} differences")
    if differences:
        for example in differences[:5]:
            print(example)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
