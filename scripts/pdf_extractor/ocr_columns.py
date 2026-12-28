#!/usr/bin/env python
"""OCR already-rendered page PNGs as two columns (left then right).

Usage: python ocr_columns.py <png_dir> <langs> <first_page> <last_page> [step] [psm]
Reads page_NNN.png, writes page_NNN.psm<psm>.txt (left column, blank line, right column).
Run with several psm values (e.g. 4, 6, 3) so the validator can merge the passes.
Prelims booklets print two columns per page; plain OCR interleaves them.
"""
import os, subprocess, sys
from PIL import Image

TESS = os.environ.get("TESSERACT", r"C:\Users\Love.Kumar\AppData\Local\Programs\Tesseract-OCR\tesseract.exe")
TESSDATA = os.environ.get("TESSDATA_PREFIX", r"C:\Users\Love.Kumar\tessdata")
d, langs, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
step = int(sys.argv[5]) if len(sys.argv) > 5 else 1
psm = sys.argv[6] if len(sys.argv) > 6 else "6"
SPLIT = 0.49  # central rule sits just left of page centre
for n in range(a, b + 1, step):
    png = os.path.join(d, f"page_{n:03d}.png")
    im = Image.open(png); w, h = im.size
    parts = []
    for name, box in (("L", (0, 0, int(w * SPLIT), h)), ("R", (int(w * SPLIT), 0, w, h))):
        crop = os.path.join(d, f"_crop_{name}.png"); im.crop(box).save(crop)
        r = subprocess.run([TESS, crop, "stdout", "--tessdata-dir", TESSDATA, "-l", langs, "--psm", psm],
                           check=True, capture_output=True)
        parts.append(r.stdout.decode("utf-8", "replace"))
    open(os.path.join(d, f"page_{n:03d}.psm{psm}.txt"), "w", encoding="utf-8").write(parts[0] + "\n\n" + parts[1])
    print("done page", n, flush=True)
