"""Independent original-work acceptance oracles, not runtime admission helpers."""

from __future__ import annotations

import hashlib
import io
import zipfile
from xml.etree import ElementTree as ET

TEXT = (
    "DCC INTEROPERABILITY MANIFEST\nShot S001: 120 frames at 24 fps\n"
    "Shot S002: 80 frames at 24 fps\nAssets: original acceptance material\n"
    "Status: saved, reopened, exported"
)
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def docx_oracle(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(len(archive.infolist()) <= 32, "native DOCX member bound")
        raw = archive.read("word/document.xml")
        require(len(raw) < 1024 * 1024, "native body XML byte bound")
        require(b"<!DOCTYPE" not in raw.upper(), "native body has no DTD")
        doc = ET.fromstring(raw)
        body = doc.find(W + "body")
        require(body is not None, "native DOCX body exists")
        paragraphs = ["".join(t.text or "" for t in p.iter(W + "t")) for p in body.findall(W + "p")]
        require(paragraphs == TEXT.split("\n"), "all DOCX paragraph text and order match original")
        require(not list(body.iter(W + "hyperlink")), "no linked body content")
        require(not list(body.iter(W + "drawing")), "no embedded image body content")
        size = body.find(W + "sectPr/" + W + "pgSz")
        require(size is not None, "native DOCX declares page size")
        points = [int(size.attrib[W + key]) / 20 for key in ("w", "h")]
        require(500 <= points[0] <= 650 and 700 <= points[1] <= 900, "declared original page is Letter or A4 bounded")
        return {"paragraphs": paragraphs, "page_points": points, "members": archive.namelist()}


def pdf_oracle(path, expected_points):
    from pypdf import PdfReader

    reader = PdfReader(path, strict=True)
    require(not reader.is_encrypted and len(reader.pages) == 1, "PDF is one unencrypted page")
    page = reader.pages[0]
    text = page.extract_text()
    require(text.split() == TEXT.split(), "independent PDF extractor preserves every original word and order")
    points = [float(page.mediabox.width), float(page.mediabox.height)]
    require(
        all(abs(a - b) <= 0.1 for a, b in zip(points, expected_points, strict=True)),
        "PDF physical page agrees with DOCX twips",
    )
    root = reader.trailer["/Root"]
    require(not any(key in root for key in ("/OpenAction", "/AA", "/AcroForm")), "PDF contains no active form/action")
    return {"pages": 1, "extracted_text": text, "media_box_points": points, "text_words_exact": True}


def png_oracle(path):
    from PIL import Image

    data = path.read_bytes()
    with Image.open(io.BytesIO(data)) as image:
        require(
            image.format == "PNG" and 400 <= image.width <= 1000 and 600 <= image.height <= 1200,
            "one-page PNG dimensions bounded",
        )
        rgb = image.convert("RGB")
        raw = rgb.tobytes()
        require(len(set(raw)) > 2 and any(channel < 128 for channel in raw), "render contains original document ink")
        return {
            "width": image.width,
            "height": image.height,
            "mode": image.mode,
            "decoded_rgb_sha256": hashlib.sha256(raw).hexdigest(),
            "all_pixels_hashed": True,
        }
