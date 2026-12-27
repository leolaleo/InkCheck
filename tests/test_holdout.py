import csv
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.evaluate import write_csv
from tools.holdout import inventory, run


class HoldoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        for split, page, level in (("dev", "p1", 200), ("test", "p2", 210)):
            dest = self.path / split / page / "number"
            dest.mkdir(parents=True)
            Image.new("L", (46, 30), level).save(dest / "one.png")

    def test_shared_page(self):
        (self.path / "test/p2").rename(self.path / "test/p1")
        with self.assertRaisesRegex(ValueError, "Page"):
            inventory(self.path)

    def test_duplicate_pixels(self):
        Image.new("L", (46, 30), 200).save(self.path / "test/p2/number/one.png")
        with self.assertRaisesRegex(ValueError, "Identical"):
            inventory(self.path)

    def test_blind_test(self):
        run(self.path, "prepare")
        with self.assertRaises(ValueError):
            run(self.path, "test")
        with (self.path / "labels.csv").open() as f:
            rows = list(csv.DictReader(f))
        rows[1]["reference"] = "001"
        write_csv(self.path / "labels.csv", rows)
        run(self.path, "test")
        self.assertTrue((self.path / "results_test/receipt.json").exists())
        self.assertFalse((self.path / "results_dev").exists())
        with self.assertRaises(FileExistsError):
            run(self.path, "test")
