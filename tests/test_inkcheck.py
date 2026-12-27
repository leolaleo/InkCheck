import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import torch
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from inkcheck.app import app
from inkcheck.ocr import FILES, HASHES, MODELS, ROOT, decode, load, recognize, resize
from inkcheck.pages import column, region
from tools.evaluate import evaluate, stats


def example():
    return ROOT / "samples/galveston/131_01_line.png"


class ModelTests(unittest.TestCase):
    def test_ctc_repetition(self):
        self.assertEqual(decode([1, 1, 0, 1, 0, 1], [0.0] * 6, ["", "1"])["text"], "111")

    def test_ctc_blank(self):
        self.assertEqual(decode([0, 0], [-0.1, -0.1], [""]), {"text": "", "score": 0.0})

    def test_shared_encoder(self):
        a, alpha = load("noise")
        b, other = load("mixed")
        self.assertEqual(alpha, other)
        self.assertEqual(len(alpha), 129)
        self.assertTrue(
            all(
                torch.equal(v, b.state_dict()[key])
                for key, v in a.state_dict().items()
                if not key.startswith("head.")
            )
        )
        self.assertFalse(torch.equal(a.head.weight, b.head.weight))

    def test_checkpoint_lineage(self):
        for name, parent in (
            ("noise", "print"),
            ("scan", "print"),
            ("digits", "noise"),
            ("mixed", "noise"),
        ):
            s = torch.load(MODELS / FILES[name], map_location="cpu", weights_only=True)
            self.assertEqual(s["config"]["parent"], HASHES[FILES[parent]])
            if name == "mixed":
                self.assertEqual(s["seed"], s["config"]["seed"])
                self.assertEqual(s["learning_rate"], s["config"]["lr"])

    def test_digit_reader(self):
        with Image.open(ROOT / "samples/galveston/131_02_number.png") as img:
            r = recognize([img], ["digits"])[0]["digits"]
        self.assertTrue(r["text"].isdigit())
        self.assertTrue(0 <= r["score"] <= 1)

    def test_batch_matches_single_and_archived(self):
        with Image.open(example()) as src:
            expected = recognize([src], ["noise", "scan", "mixed"])[0]
            second = recognize([Image.new("L", (800, 33), 255), src], ["mixed", "noise", "scan"])[1]
        for name in expected:
            self.assertEqual(expected[name]["text"], second[name]["text"])
        with (ROOT / "reports/galveston/predictions.csv").open(encoding="utf8") as file:
            for r in csv.DictReader(file):
                if r["image"].endswith(example().name) and r["reader"] in expected:
                    self.assertEqual(r["prediction"], expected[r["reader"]]["text"])

    def test_numeric_diagnostics(self):
        s = stats([("AB", "A8"), ("1 02", "102"), ("17", "1")])
        self.assertEqual(s["inserted_number_lines"], 1)
        self.assertEqual(s["numbers_exact"], 0)
        self.assertEqual(s["digit_cer"], 0.2)

    def test_weighted_edits_and_empty(self):
        self.assertEqual(stats([("1", ""), ("abc", "abc")])["cer"], 0.25)
        with self.assertRaises(ValueError):
            stats([("", "123")])

    def test_missing_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "data.csv"
            p.write_text("image,page,kind,reference\ntest.png,1,line,\n")
            with self.assertRaises(ValueError):
                evaluate(p, p.parent, False)


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertIn("InkCheck", self.client.get("/").text)
        self.assertEqual(self.client.get("/models/noise_best.pt").status_code, 404)

    def test_api(self):
        res = self.client.post("/api/read", files={"file": ("test.png", (ROOT / "samples/galveston/164_09_line.png").read_bytes())})
        self.assertEqual(res.status_code, 200)
        r = res.json()["rows"][0]
        self.assertNotIn("reference", r)
        self.assertNotIn("digits", r["readers"])
        self.assertEqual(r["flag"], "Check digits")

    def test_pdf_page_two(self):
        images = [Image.new("RGB", (90, 40), s) for s in ["white", "gray"]]
        b = io.BytesIO()
        images[0].save(b, format="PDF", save_all=True, append_images=images[1:])
        files = {"file": ("scan.pdf", b.getvalue())}
        res = self.client.post("/api/preview", files=files, data={"page": 2})
        self.assertEqual(res.status_code, 200, res.text[:100])
        self.assertEqual(res.json()["count"], 2)
        self.assertEqual(
            self.client.post("/api/preview", files=files, data={"page": 3}).status_code, 400
        )

    def test_region(self):
        img = Image.new("L", (400, 300), 255)
        crop, box = region(img, (0.2, 0.1, 0.5, 0.3))
        self.assertEqual(crop.size, (120, 60))
        self.assertEqual(box, (80, 30, 200, 90))
        for coords in [(0, 0, 2, 1), (0.8, 0.4, 0.1, 1), (0, 0, 0, 0)]:
            with self.assertRaises(ValueError):
                region(img, coords)

    def test_column_order(self):
        img = Image.new("L", (280, 100), 255)
        for y in (6, 28, 63):
            ImageDraw.Draw(img).text((10, y), "This is line " + str(y), fill=0)
        blocks = column(img)
        self.assertEqual(len(blocks), 3)
        self.assertTrue(blocks[0][1][1] < blocks[-1][1][1])

    def test_empty_and_extreme(self):
        with self.assertRaises(ValueError):
            column(Image.new("L", (180, 200), 255))
        with self.assertRaises(ValueError):
            resize(Image.new("L", (9000, 10), 255))

    def test_invalid_file(self):
        res = self.client.post("/api/read", files={"file": ("a.png", b"invalid")})
        self.assertEqual(res.status_code, 400)

    def test_wrong_origin(self):
        res = self.client.post("/api/read", headers={"origin": "https://other.invalid"})
        self.assertEqual(res.status_code, 403)

    def test_notebooks_parse(self):
        books = list((ROOT / "notebooks").glob("*.ipynb"))
        self.assertEqual(len(books), 3)
        for notebook in books:
            for cell in json.loads(notebook.read_text(encoding="utf8"))["cells"]:
                if cell["cell_type"] == "code":
                    compile("".join(cell["source"]), str(notebook), "exec")
                    self.assertEqual(cell["outputs"], [])


if __name__ == "__main__":
    unittest.main()
