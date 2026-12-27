"""Use the same grayscale, padding and CTC conventions as 01_Train."""

import hashlib
import json
import math
import os
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / ("custom_models" if os.environ.get("INKCHECK_CUSTOM") == "1" else "models")
FILES = {
    "digits": "digits.pt",
    "noise": "noise_best.pt",
    "scan": "scan_best.pt",
    "print": "print_best.pt",
    "mixed": "mixed_head.pt",
}
HASHES = json.loads((MODELS / "hashes.json").read_text())
torch.set_num_threads(min(3, torch.get_num_threads()))


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def resize(image):
    width = max(4, round(image.width * 48 / image.height))
    if width > 4096:
        raise ValueError("This crop is too wide for one line. Select a shorter section.")
    return image.convert("L").resize((width, 48), Image.Resampling.LANCZOS)


def conv(a, b):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1, bias=False), nn.BatchNorm2d(b), nn.ReLU(inplace=True)
    )


class CRNN(nn.Module):
    def __init__(self, classes):
        super().__init__()
        self.cnn = nn.Sequential(
            conv(1, 32),
            nn.MaxPool2d(2),  # 24 x W/2
            conv(32, 64),
            nn.MaxPool2d(2),  # 12 x W/4
            conv(64, 96),
            conv(96, 96),
            nn.MaxPool2d((2, 1)),
            conv(96, 128),
            nn.MaxPool2d((2, 1)),  # 3 x W/4
            nn.Conv2d(128, 128, (3, 1)),
            nn.ReLU(),
        )
        self.rnn = nn.LSTM(128, 128, num_layers=2, bidirectional=True)
        self.head = nn.Linear(256, classes)

    def features(self, images, lengths):
        x = self.cnn(images).squeeze(2).permute(2, 0, 1)
        packed = pack_padded_sequence(x, lengths, enforce_sorted=False)
        sequence, _ = self.rnn(packed)
        x, _ = pad_packed_sequence(sequence)
        return x

    def forward(self, images, lengths):
        return self.head(self.features(images, lengths)).float().log_softmax(dim=-1)


class DigitReader:
    def __init__(self, parent, head):
        self.features = parent.features
        self.head = head


@lru_cache(maxsize=10)
def load(name, device="cpu"):
    path = MODELS / FILES[name]
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[path.name]:
        raise ValueError(f"Unexpected weights for {name}. Check models/hashes.json.")
    saved = torch.load(path, map_location="cpu", weights_only=True)
    cfg = saved["config"]
    if name == "digits":
        if (
            cfg["stage"] != name
            or cfg["parent"] != HASHES[FILES["noise"]]
            or cfg["alphabet"] != "0123456789"
        ):
            raise ValueError("The digit layer needs its matching Noise checkpoint")
        base, _ = load("noise", device)
        head = nn.Linear(256, 11)
        head.load_state_dict(saved["model"])
        if not all(torch.isfinite(p).all() for p in head.parameters()):
            raise ValueError("Invalid digit layer")
        return DigitReader(base, head.eval().requires_grad_(False).to(device)), [""] + list(
            cfg["alphabet"]
        )
    if name == "mixed" and cfg.get("parent") != HASHES[FILES["noise"]]:
        raise ValueError("The replay layer needs its matching Noise checkpoint")
    expected = "field_replay" if name == "mixed" else name
    if cfg["height"] != 48 or cfg["stage"] != expected or cfg["architecture"] != "CRNN-128x2":
        raise ValueError("Incompatible checkpoint")
    chars = ["", "\ufffd"] + list(cfg["alphabet"])
    net = CRNN(len(chars))
    net.load_state_dict(saved["model"], strict=True)
    if any(not torch.isfinite(p).all() for p in net.state_dict().values()):
        raise ValueError("Nonfinite weights")
    return net.eval().requires_grad_(False).to(device), chars


def decode(path, logp, chars):
    # A blank between two identical digits makes both count.
    previous, text, scores = 0, [], []
    for symbol, value in zip(path, logp, strict=True):
        if symbol and previous != symbol:
            text.append(chars[symbol])
            scores.append(value)
        previous = symbol
    reading = normalize("".join(text))
    return {"text": reading, "score": math.exp(sum(scores) / len(scores)) if reading else 0.0}


@torch.inference_mode()
def recognize(images, readers=("noise",), device="cpu"):
    crops = [resize(im) for im in images]
    ids = sorted(range(len(crops)), key=lambda i: crops[i].width)
    results = [{} for _ in crops]
    # Noise and Mixed share the encoder. Run only the changed character layer twice.
    networks = {name: load(name, device) for name in readers}
    for offset in range(0, len(ids), 8):
        batch = ids[offset : offset + 8]
        widths = [crops[i].width for i in batch]
        pad = np.full((len(batch), 48, max(widths) + 32), 255, np.uint8)
        for j, i in enumerate(batch):
            pad[j, :, : widths[j]] = crops[i]
        x = 1 - torch.from_numpy(pad).to(device).float().unsqueeze(1) / 255
        lengths = torch.tensor([w // 4 for w in widths])
        features = {}
        for name, (model, chars) in networks.items():
            encoder = "noise" if name in {"mixed", "digits"} else name
            if encoder not in features:
                features[encoder] = model.features(x, lengths)
            scores, paths = model.head(features[encoder]).float().log_softmax(-1).max(-1)
            for i, t, path, prob in zip(
                batch, lengths.tolist(), paths.T.tolist(), scores.T.tolist(), strict=True
            ):
                results[i][name] = decode(path[:t], prob[:t], chars)
    return results
