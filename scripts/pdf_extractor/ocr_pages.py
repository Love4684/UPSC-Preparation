#!/usr/bin/env python
"""Render PDF pages with PyMuPDF and OCR them with Tesseract (read-only on the PDF).

Usage: python ocr_pages.py <pdf> <out_dir> <langs e.g. eng or hin+eng> [first_page last_page]
Writes <out_dir>/page_NNN.png (300 dpi) and page_NNN.txt (1-based page numbers).
"""
import os
import subprocess
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ocr_config as cfg  # noqa: E402


pdf, out, langs = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
doc = pymupdf.open(pdf)
a = int(sys.argv[4]) if len(sys.argv) > 4 else 1
b = int(sys.argv[5]) if len(sys.argv) > 5 else len(doc)
for n in range(a, b + 1):
    png = os.path.join(out, f"page_{n:03d}.png")
    base = os.path.join(out, f"page_{n:03d}")
    if not os.path.exists(base + ".txt"):
        doc[n - 1].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).save(png)
        subprocess.run([cfg.tesseract_cmd(), png, base, *cfg.tessdata_args(), "-l", langs, "--psm", "4"],
                       check=True, capture_output=True)
    print("done page", n, flush=True)
