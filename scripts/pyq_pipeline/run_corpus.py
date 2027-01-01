#!/usr/bin/env python3
"""Run the OCR + extraction pipeline over the PDF corpus listed in docs/pyq/audit_data/pdf_audit.json.

  python run_corpus.py mains   [--years 2016-2026] [--codes GS1,GS2,...]   -> docs/pyq/extracted/mains/<year>_<code>.json
  python run_corpus.py prelims [--years ...] [--papers GS1,CSAT]           -> OCR text in the scratch cache, validator output in
                                                                              docs/pyq/extracted/prelims/<year>_<code>.json
Nothing is written next to the PDFs.  The OCR cache lives outside the repository (--cache).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
AUDIT = ROOT / "docs/pyq/audit_data/pdf_audit.json"
CACHE = Path(os.environ.get("PYQ_WORK", r"C:\Users\Love.Kumar\AppData\Local\Temp\claude\s\258141872321\scratchpad"))  # working data, outside the repo
MAINS = {"Essay": "ESSAY", "GS I": "GS1", "GS II": "GS2", "GS III": "GS3", "GS IV": "GS4",
         "Anthropology Paper I": "AN1", "Anthropology Paper II": "AN2"}
PRE = {"Prelims GS Paper I": ("GS1", 100), "Prelims CSAT (GS Paper II)": ("CSAT", 80)}


def run(cmd):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["mains", "prelims"])
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--codes", default=None)
    ap.add_argument("--jobs", default="6")
    a = ap.parse_args(argv)
    y0, y1 = map(int, a.years.split("-"))
    codes = set(a.codes.split(",")) if a.codes else None
    rows = json.loads(AUDIT.read_text(encoding="utf-8"))
    log = []
    for r in sorted(rows, key=lambda r: (r["year"], r["paper"])):
        if not (y0 <= r["year"] <= y1):
            continue
        if a.stage == "mains" and r["stage"] == "Main" and r["paper"] in MAINS:
            code = MAINS[r["paper"]]
            if codes and code not in codes:
                continue
            pid = f"mains_{r['year']}_{code.lower()}"
            out = ROOT / f"docs/pyq/extracted/mains/{r['year']}_{code}.json"
            rc, o1 = run([HERE / "ocr_lines.py", r["path"], pid, "--langs", "eng", "--psm", "6", "--tag", "eng", "--jobs", a.jobs])
            rc2, o2 = run([HERE / "extract_mains.py", pid, r["path"], r["year"], code, "--out", out])
            print(o2.splitlines()[-1] if o2 else o1, flush=True)
            log.append((pid, rc, rc2))
        elif a.stage == "prelims" and r["stage"] == "Preliminary" and r["paper"] in PRE:
            code, n = PRE[r["paper"]]
            if codes and code not in codes:
                continue
            work = CACHE / "prelims" / f"{code.lower()}_{r['year']}"
            out = ROOT / f"docs/pyq/extracted/prelims/validator/{r['year']}_{code}"  # raw validator output (candidates + issues)
            out.parent.mkdir(parents=True, exist_ok=True)
            corr = ROOT / "docs/pyq/corrections/2026_prelims_gs1_transcription.json"
            rc, o1 = run([HERE / "prelims_pages.py", r["path"], work, "--jobs", a.jobs])
            vcmd = [ROOT / "scripts/pdf_validator/validate_prelims.py", work, "--expected", n, "--out", out, "--source", r["path"]]
            if r["year"] == 2026 and code == "GS1" and corr.exists():
                vcmd += ["--corrections", corr]  # earlier AI visual transcription of the whole paper (labelled as such, not human-verified)
            rc2, o2 = run(vcmd)
            run([HERE / "build_prelims_records.py", str(out) + ".json", r["year"], code, "--out", ROOT / f"docs/pyq/extracted/prelims/{r['year']}_{code}.json"])
            print(f"{r['year']} {code}: {o1.splitlines()[-1] if o1 else ''} | {o2.splitlines()[0] if o2 else ''}", flush=True)
            log.append((f"{code}_{r['year']}", rc, rc2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
