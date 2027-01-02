#!/usr/bin/env python3
"""Prelims booklet helper: render pages, detect English pages, and column-OCR them for validate_prelims.py.

Prelims booklets are bilingual (English and Hindi pages) in two columns per page.  Steps (all read-only on the PDF):
  1. render every page to <work>/page_NNN.png (300 dpi gray)
  2. classify each page English/Hindi by a quick OCR of the top of the left column (ASCII-letter ratio)
  3. OCR English pages column by column with Tesseract --psm 6 and --psm 4, writing page_NNN.psm<N>.txt (left column, blank line,
     right column) -- the input format of scripts/pdf_validator/validate_prelims.py.
The column split is at 49% of page width (central rule); pages whose rule is elsewhere would be reported by the validator.

Usage: python prelims_pages.py <pdf> <work_dir> [--jobs 6] [--psms 6,4]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ocr_config as cfg  # noqa: E402

SPLIT = 0.49
INSTR_PAGE = re.compile(r"Penalty\s+for\s+wrong\s+answers|DO\s+NOT\s+OPEN\s+THIS\s+TEST\s+BOOKLET|ROUGH\s+WORK", re.I)


def tess(img_path: Path, langs: str, psm: str) -> str:
    r = subprocess.run([cfg.tesseract_cmd(), str(img_path), "stdout", *cfg.tessdata_args(), "-l", langs, "--psm", psm], capture_output=True, check=True)
    return r.stdout.decode("utf-8", "replace")


COMMON = {"the", "of", "which", "following", "with", "and", "are", "that", "statements", "consider", "correct", "below", "code",
          "only", "from", "for", "by", "as", "India", "following", "given", "above", "refer", "reference", "passage", "answer"}


def is_english_text(t: str) -> bool:
    """Hindi pages OCR'd with the English model give Latin-looking garbage, so test for real English function words."""
    words = [w.strip(".,;:()'\"").lower() for w in t.split()]
    hits = sum(w in COMMON for w in words)
    return hits >= 8 and hits / max(len(words), 1) > 0.08


def classify(png: Path) -> bool:
    """Page is English if either column body (top 8-60% and 55-92% bands) reads as English."""
    im = Image.open(png)
    w, h = im.size
    for k, (y0, y1) in enumerate(((0.08, 0.60), (0.55, 0.92))):
        for name, (x0, x1) in (("L", (0, SPLIT)), ("R", (SPLIT, 1.0))):
            crop = png.with_name(f"{png.stem}_cls{k}{name}.png")
            im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1))).resize((int(w * (x1 - x0) / 2), int(h * (y1 - y0) / 2))).save(crop)
            ok = is_english_text(tess(crop, "eng", "6"))
            crop.unlink(missing_ok=True)
            if ok:
                return True
    return False


def process(doc_path: str, work: Path, n: int, psms: list[str]) -> dict:
    png = work / f"page_{n:03d}.png"
    if not png.exists():
        d = pymupdf.open(doc_path)
        d[n - 1].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).save(png)
    eng = classify(png)
    if eng:
        im = Image.open(png)
        w, h = im.size
        for psm in psms:
            out = work / f"page_{n:03d}.psm{psm}.txt"
            if out.exists():
                continue
            parts = []
            for name, box in (("L", (0, 0, int(w * SPLIT), h)), ("R", (int(w * SPLIT), 0, w, h))):
                crop = work / f"_crop_{n:03d}_{name}.png"
                im.crop(box).save(crop)
                parts.append(tess(crop, "eng", psm))
                crop.unlink(missing_ok=True)
            txt = parts[0] + "\n\n" + parts[1]
            if INSTR_PAGE.search(txt):  # instruction / rough-work page: its numbered rules look like questions
                for q in work.glob(f"page_{n:03d}.psm*.txt"):
                    q.unlink()
                return {"page": n, "english": False, "note": "instruction page excluded"}
            out.write_text(txt, encoding="utf-8")
    return {"page": n, "english": eng}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("work", type=Path)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--psms", default="6,4")
    ap.add_argument("--pages", default=None, help="e.g. 1-10")
    a = ap.parse_args(argv)
    try:
        cfg.tesseract_cmd()
        cfg.tessdata_args()
    except cfg.ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    a.work.mkdir(parents=True, exist_ok=True)
    n_pages = len(pymupdf.open(a.pdf))
    first, last = (1, n_pages)
    if a.pages:
        first, last = map(int, a.pages.split("-"))
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda n: process(a.pdf, a.work, n, a.psms.split(",")), range(first, last + 1)))
    (a.work / "pages.json").write_text(json.dumps({"pdf": a.pdf, "pages": res}, indent=1), encoding="utf-8")
    eng = [r["page"] for r in res if r["english"]]
    print(f"{n_pages} pages; English pages ({len(eng)}): {eng}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
