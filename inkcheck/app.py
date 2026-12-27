"""Local proofreader. Images stay in memory and edits live in the browser."""

import csv
import hashlib
import re
import threading
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ocr import HASHES, MODELS, ROOT, recognize
from .pages import column, open_page, region, uri

app = FastAPI(title="InkCheck", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")
LIMIT = 16 * 1024**2
LOCK = threading.Lock()
READERS = {
    "line": ["scan", "noise", "mixed"],
    "column": ["scan", "noise", "mixed"],
    "field": ["noise", "mixed", "print"],
    "number": ["digits", "noise", "mixed", "print"],
}
VERSION = hashlib.sha256(str(sorted(HASHES.items())).encode()).hexdigest()[:12]


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method == "POST"
        and origin
        and origin != "http://" + request.headers.get("host", "")
    ):
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse("Open the local InkCheck page first.", 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    return response


@app.get("/")
def index():
    return FileResponse(ROOT / "web/index.html")


@app.get("/health")
def health():
    return {"status": "ok", "version": VERSION}


def read_upload(file, page):
    data = file.file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise HTTPException(413, "Use a file up to 16 MB.")
    try:
        im, count = open_page(data, page)
    except ValueError as err:
        raise HTTPException(400, str(err)) from err
    except Exception as err:
        raise HTTPException(
            400, "Cannot open this scan. Use a PNG, JPEG, WebP or unlocked PDF."
        ) from err
    return im, count, hashlib.sha256(data).hexdigest()


@app.post("/api/preview")
def preview(file: UploadFile = File(...), page: int = Form(1, ge=1)):
    im, count, _ = read_upload(file, page)
    return dict(image=uri(im, (1350, 1400)), count=count, page=page)


def process(images, boxes, sources, mode, key):
    readers = READERS[mode]
    with LOCK:
        answers = recognize(images, readers)
    rows = []
    for i, (im, box, src, outputs) in enumerate(zip(images, boxes, sources, answers, strict=True)):
        primary = outputs[readers[0]]
        digits = {tuple(re.findall("[0-9]+", v["text"])) for v in outputs.values()}
        flag = ""
        if not primary["text"]:
            flag = "Blank reading"
        elif len(digits) > 1:
            flag = "Check digits"
        elif len({v["text"] for v in outputs.values()}) > 1:
            flag = "Check text"
        rows.append(dict(index=i, source=src, box=box, image=uri(im), readers=outputs, flag=flag))
    return dict(
        rows=rows,
        mode=mode,
        primary=readers[0],
        custom=MODELS.name == "custom_models",
        key=f"{VERSION}:{mode}:{key}",
    )


@app.get("/api/demo")
@lru_cache(maxsize=4)
def demo(mode: Literal["line", "number", "field"] = "line"):
    kind = {"line": "line", "number": "number", "field": "surname"}[mode]
    with (ROOT / "samples/galveston.csv").open(encoding="utf8") as f:
        entries = [row for row in csv.DictReader(f) if row["kind"] == kind]
    images, boxes, sources = [], [], []
    for row in entries:
        with Image.open(ROOT / "samples" / row["image"]) as image:
            images.append(image.convert("RGB"))
        boxes.append([int(row[c]) for c in ("x0", "y0", "x1", "y1")])
        sources.append("Scan " + row["page"])
    return process(images, boxes, sources, mode, "galveston-1")


@app.post("/api/read")
def read(
    file: UploadFile = File(...),
    page: int = Form(1, ge=1),
    mode: Literal["column", "line", "number", "field"] = Form("line"),
    x: float = Form(0),
    y: float = Form(0),
    u: float = Form(1),
    v: float = Form(1),
):
    im, _, digest = read_upload(file, page)
    try:
        crop, bounds = region(im, (x, y, u, v))
        if mode == "column":
            pieces = column(crop)
            images = [piece[0] for piece in pieces]
            boxes = [[a + b for a, b in zip(box, bounds[:2] * 2)] for _, box in pieces]
        else:
            images, boxes = [crop], [bounds]
        key = hashlib.sha256(str((digest, page, boxes)).encode()).hexdigest()
        return process(images, boxes, [f"Page {page}"] * len(images), mode, key)
    except ValueError as err:
        raise HTTPException(400, str(err)) from err
