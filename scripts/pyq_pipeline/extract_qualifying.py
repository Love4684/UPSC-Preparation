#!/usr/bin/env python3
"""Page-level OCR of the qualifying language papers (English Paper B, Indian-language Paper A = Hindi).

These papers are passages, grammar, precis, translation and essay tasks, not a numbered question list, so this tool does NOT segment
questions.  It stores the OCR text of every page with a quality measure, so the papers are inventoried, searchable and ready for a later
human transcription.  Everything written is status `ocr_unverified`.

  python extract_qualifying.py [--years 2016-2026] [--langs EN,HI] [--jobs 4]      -> docs/pyq/extracted/qualifying/<year>_<EN|HI>.json
Exit codes: 0 all selected papers written; 1 a page or paper failed; 2 bad arguments, missing audit file or Tesseract.
Hindi needs hin.traineddata in the Tesseract data folder (set TESSDATA_PREFIX if it is not in the default folder).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ocr_lines  # noqa: E402

ocr_lines_cfg = ocr_lines.cfg
ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "docs/pyq/audit_data/pdf_audit.json"
PAPERS = {"English (qualifying)": ("EN", "eng", 6, "eng"), "Hindi (qualifying)": ("HI", "hin+eng", 4, "hin")}


def assemble(pid: str, code: str, year: int, pdf: str, cache: Path, tag: str, langs: str) -> dict:
    pages = []
    for f in sorted((cache / pid).glob(f"page_*.{tag}.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        lines = d["lines"]
        words = sum(l.get("nwords", 0) for l in lines)
        conf = [l["conf"] for l in lines if l.get("conf") is not None and l.get("nwords", 0)]
        dev = sum(l.get("nwords", 0) for l in lines if l.get("script") == "dev")
        pages.append({"pdf_page": d["page"], "text_ocr": "\n".join(l["text"] for l in lines), "words": words,
                      "devanagari_word_share": round(dev / words, 3) if words else 0.0,
                      "mean_line_conf": round(sum(conf) / len(conf), 1) if conf else None, "lines": len(lines)})
    return {"paper_id": pid, "year": year, "paper": code, "pdf": pdf, "ocr_languages": langs, "segmented_into_questions": False,
            "status": "ocr_unverified", "note": "page-level OCR text only; questions/tasks are not segmented and nothing is verified", "pages": pages}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--langs", default="EN,HI")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--cache", type=Path, default=ocr_lines.DEFAULT_CACHE)
    a = ap.parse_args(argv)
    try:
        y0, _, y1 = a.years.partition("-")
        y0, y1 = int(y0), int(y1 or y0)
        want = set(a.langs.split(","))
        rows = json.loads(AUDIT.read_text(encoding="utf-8"))
        ocr_lines_cfg.tesseract_cmd()
        ocr_lines_cfg.tessdata_args()
    except (ValueError, OSError, ocr_lines_cfg.ConfigError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    import pymupdf
    failed, done = [], 0
    for r in sorted(rows, key=lambda r: (r["year"], r["paper"])):
        if r["paper"] not in PAPERS or not (y0 <= r["year"] <= y1):
            continue
        code, langs, psm, tag = PAPERS[r["paper"]]
        if code not in want:
            continue
        done += 1
        pid = f"qual_{r['year']}_{code.lower()}"
        outdir = a.cache / pid
        outdir.mkdir(parents=True, exist_ok=True)
        n = len(pymupdf.open(str(ROOT / r["path"])))
        with ThreadPoolExecutor(a.jobs) as ex:
            res = list(ex.map(lambda p: ocr_lines.ocr_page(ROOT / r["path"], p, outdir, langs, psm, tag), range(1, n + 1)))
        bad = [x for x in res if x[1].startswith("error")]
        doc = assemble(pid, code, r["year"], r["path"], a.cache, tag, langs)
        out = ROOT / f"docs/pyq/extracted/qualifying/{r['year']}_{code}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        if bad or len(doc["pages"]) != n:
            failed.append(pid)
            print(f"{pid}: FAILED {len(bad)} page error(s), {len(doc['pages'])}/{n} pages", file=sys.stderr)
            continue
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{pid}: {n} pages written")
    if done == 0:
        print("error: nothing selected", file=sys.stderr)
        return 2
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
