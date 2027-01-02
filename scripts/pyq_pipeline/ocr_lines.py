#!/usr/bin/env python3
"""Render PDF pages (read-only) and OCR them into per-line records with geometry and confidence.

Output (outside the repository by default - OCR dumps are working data, not deliverables):
    <cache>/<paper_id>/page_NNN.png            300 dpi grayscale render
    <cache>/<paper_id>/page_NNN.<tag>.json     {"page": N, "width": W, "height": H, "lines": [...]}

Each line: {"x0","y0","x1","y1","text","conf","nwords","script"}  (script = "dev" if Devanagari dominates, "lat" otherwise)

Usage:
    python ocr_lines.py <pdf> <paper_id> [--pages 1-4] [--langs hin+eng] [--psm 4] [--tag hin] [--cache DIR] [--jobs 6]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ocr_config as cfg  # noqa: E402

DEFAULT_CACHE = cfg.cache_dir()
DEV = re.compile(r"[\u0900-\u097F]")


def script_of(text: str) -> str:
    d = len(DEV.findall(text))
    l = len(re.findall(r"[A-Za-z]", text))
    return "dev" if d > l else "lat"


def parse_tsv(tsv: str):
    lines: dict[tuple, dict] = {}
    for row in tsv.split("\n")[1:]:
        p = row.split("\t")
        if len(p) < 12 or p[0] != "5":
            continue
        text = p[11].strip()
        if not text:
            continue
        key = (p[2], p[3], p[4])  # block, paragraph, line
        left, top, w, h, conf = int(p[6]), int(p[7]), int(p[8]), int(p[9]), float(p[10])
        ln = lines.setdefault(key, {"x0": left, "y0": top, "x1": left + w, "y1": top + h, "words": [], "confs": []})
        ln["x0"], ln["y0"] = min(ln["x0"], left), min(ln["y0"], top)
        ln["x1"], ln["y1"] = max(ln["x1"], left + w), max(ln["y1"], top + h)
        ln["words"].append(text)
        ln["confs"].append(conf)
    out = []
    for ln in lines.values():
        text = " ".join(ln["words"])
        out.append({"x0": ln["x0"], "y0": ln["y0"], "x1": ln["x1"], "y1": ln["y1"], "text": text,
                    "conf": round(sum(ln["confs"]) / len(ln["confs"]), 1), "nwords": len(ln["words"]), "script": script_of(text)})
    out.sort(key=lambda r: (r["y0"], r["x0"]))
    return out


def ocr_page(pdf: Path, n: int, outdir: Path, langs: str, psm: int, tag: str, dpi: int = 300):
    png = outdir / f"page_{n:03d}.png"
    jf = outdir / f"page_{n:03d}.{tag}.json"
    if jf.exists():
        return n, "cached"
    if not png.exists():
        doc = pymupdf.open(str(pdf))
        doc[n - 1].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY).save(str(png))
    env = dict(os.environ, OMP_THREAD_LIMIT="1")
    base = outdir / f"page_{n:03d}.{tag}"
    r = subprocess.run([cfg.tesseract_cmd(), str(png), str(base), *cfg.tessdata_args(), "-l", langs, "--psm", str(psm), "tsv"],
                       capture_output=True, env=env)
    tsvf = Path(str(base) + ".tsv")
    if r.returncode != 0 or not tsvf.exists():
        return n, "error: " + r.stderr.decode("utf-8", "replace")[:200]
    tsv = tsvf.read_text(encoding="utf-8")  # Tesseract writes UTF-8 to file (stdout on Windows is codepage-encoded)
    tsvf.unlink()
    first = tsv.split("\n")[1].split("\t") if "\n" in tsv else []
    width = int(first[8]) if len(first) > 9 else 0
    height = int(first[9]) if len(first) > 9 else 0
    lines = parse_tsv(tsv)
    jf.write_text(json.dumps({"page": n, "width": width, "height": height, "lang": langs, "psm": psm, "lines": lines},
                             ensure_ascii=False), encoding="utf-8")
    return n, "ok"


def page_range(spec: str | None, total: int):
    if not spec:
        return list(range(1, total + 1))
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return [p for p in out if 1 <= p <= total]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("paper_id")
    ap.add_argument("--pages")
    ap.add_argument("--langs", default="hin+eng")
    ap.add_argument("--psm", type=int, default=4)
    ap.add_argument("--tag", default="hin")
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args(argv)
    try:
        cfg.tesseract_cmd()
        cfg.tessdata_args()
    except cfg.ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not a.pdf.is_file():
        print(f"error: PDF not found: {a.pdf}", file=sys.stderr)
        return 1
    try:
        doc = pymupdf.open(str(a.pdf))
        total = len(doc)
        doc.close()
    except Exception as e:  # noqa: BLE001 - a PDF that cannot be opened must fail the run with a clear message
        print(f"error: cannot open {a.pdf}: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    if total == 0:
        print(f"error: {a.pdf} has no pages", file=sys.stderr)
        return 1
    sha = hashlib.sha256(a.pdf.read_bytes()).hexdigest()
    outdir = a.cache / a.paper_id
    side = outdir / "source.json"
    if side.is_file():
        try:
            prev = json.loads(side.read_text(encoding="utf-8")).get("sha256")
        except (OSError, ValueError):
            prev = None
        if prev != sha:
            print(f"error: OCR cache {outdir} belongs to a different PDF (or its source.json is unreadable); delete it and re-run", file=sys.stderr)
            return 1
    outdir.mkdir(parents=True, exist_ok=True)
    pages = page_range(a.pages, total)
    if not pages:
        print(f"error: --pages {a.pages!r} selects no page of a {total}-page PDF", file=sys.stderr)
        return 2
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda n: ocr_page(a.pdf, n, outdir, a.langs, a.psm, a.tag), pages))
    bad = [r for r in res if r[1].startswith("error")]
    missing = [n for n, st in res if not st.startswith("error") and not (outdir / f"page_{n:03d}.{a.tag}.json").is_file()]
    nlines = 0
    for n, st in res:
        f = outdir / f"page_{n:03d}.{a.tag}.json"
        if f.is_file():
            nlines += len(json.loads(f.read_text(encoding="utf-8")).get("lines", []))
    print(f"{a.paper_id}: {len(res)} pages, {len(bad)} errors, {nlines} lines", *bad[:3])
    if missing:
        print(f"error: no OCR output for page(s) {missing}", file=sys.stderr)
    if nlines == 0:
        print(f"error: OCR produced no text for {a.paper_id}", file=sys.stderr)
    if bad or missing or nlines == 0:
        return 1
    if not side.is_file():
        reused = any(st == "cached" for _, st in res)
        side.write_text(json.dumps({"paper_id": a.paper_id, "pdf": a.pdf.name, "sha256": sha, "pages": total,
                                    "provenance": "adopted_existing_cache" if reused else "created_by_run"}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
