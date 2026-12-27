"""Preview one page and split a user-selected column into line crops."""

import base64
import io
import threading

import numpy as np
import pypdfium2 as pdf
from PIL import Image, ImageOps

PDF_LOCK = threading.Lock()
MAX_PIXELS = 16_000_000


def open_page(data, page):
    if data.lstrip().startswith(b"%PDF-"):
        # PDFium is not thread safe. Copy the bitmap before closing the page.
        with PDF_LOCK, pdf.PdfDocument(data) as doc:
            count = len(doc)
            if not 1 <= page <= count:
                raise ValueError(f"Choose a page between 1 and {count}.")
            item = doc[page - 1]
            w, h = item.get_size()
            if min(w, h) <= 0:
                raise ValueError("Invalid PDF dimensions")
            scale = min(3.5, 3800 / max(w, h))
            bitmap = item.render(scale=scale)
            image = bitmap.to_pil().convert("RGB")
            bitmap.close()
            item.close()
            return image, count
    if page != 1:
        raise ValueError("An image has only one page.")
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
        if image.width * image.height > MAX_PIXELS or max(image.size) > 10000:
            raise ValueError("Choose a crop under 16 megapixels and 10,000 pixels per side.")
        im = ImageOps.exif_transpose(image)
        if "A" in im.getbands() or "transparency" in im.info:
            layer = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(layer, mask=layer.getchannel("A"))
            im = bg
        return im.convert("RGB"), 1


def uri(image, bounds=(1600, 240)):
    im = image.copy()
    im.thumbnail(bounds, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def region(image, coords):
    x, y, u, v = coords
    if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
        raise ValueError("Select a rectangle inside the scan.")
    bounds = tuple(round(n * m) for n, m in zip(coords, image.size * 2))
    crop = image.crop(bounds)
    if min(crop.size) < 7:
        raise ValueError("Select a larger crop.")
    return crop, bounds


def ranges(active):
    return np.where(np.diff(np.r_[False, active, False].astype(int)))[0].reshape(-1, 2)


def column(image):
    # Otsu's threshold separates dark ink from uneven paper.
    gray = np.asarray(image.convert("L"))
    hist = np.bincount(gray.ravel(), minlength=256) / gray.size
    mass = np.cumsum(hist)
    moment = np.cumsum(hist * np.arange(256))
    between = (moment[-1] * mass - moment) ** 2 / np.maximum(mass * (1 - mass), 1e-12)
    ink = gray <= int(np.argmax(between))
    if gray.std() < 4 or ink.mean() > 0.65:
        raise ValueError("Use a light background with dark text. Try cropping more closely.")
    rows = ink.sum(axis=1)
    active = rows >= max(2, int(rows.max() * 0.09))
    spans = []
    for a, b in ranges(active):
        if spans and a - spans[-1][1] <= 1:
            spans[-1][1] = int(b)
        else:
            spans.append([int(a), int(b)])
    spans = [(a, b) for a, b in spans if b - a >= 5]
    if not spans or len(spans) > 70:
        raise ValueError("Select one column with 1 to 70 separated lines, or choose Single line.")
    crops = []
    for i, (a, b) in enumerate(spans):
        pad = max(2, round((b - a) * 0.20))
        top = max(a - pad, (spans[i - 1][1] + a) // 2 if i else 0)
        bottom = min(b + pad, (b + spans[i + 1][0]) // 2 if i + 1 < len(spans) else image.height)
        cols = np.flatnonzero(ink[a:b].any(axis=0))
        left, right = max(0, int(cols[0]) - pad), min(image.width, int(cols[-1]) + pad + 1)
        bounds = (left, top, right, bottom)
        crops.append((image.crop(bounds), bounds))
    return crops
