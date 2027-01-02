#!/usr/bin/env python3
"""Run the OCR + extraction pipeline over the PDF corpus listed in docs/pyq/audit_data/pdf_audit.json.

  python run_corpus.py mains   [--years 2016-2026] [--codes GS1,GS2,...]   -> docs/pyq/extracted/mains/<year>_<code>.json
  python run_corpus.py prelims [--years ...] [--papers GS1,CSAT]           -> OCR text in the scratch cache, validator output in
                                                                              docs/pyq/extracted/prelims/<year>_<code>.json
Nothing is written next to the PDFs.  Working data (OCR cache, page renders) lives in PYQ_WORK (default <repo>/.pyq_work, git-ignored).

Exit codes:  0 every selected paper passed every pipeline stage;  1 at least one stage failed (details on stderr and in the summary);
             2 bad arguments, missing audit file, or nothing selected.
A stage fails when its process exits with a code outside the allowed set or when its expected output file is missing.  The Prelims validator
exits 1 when its own content checks find problems (e.g. missing question numbers); that is a data finding recorded in the output, not a
pipeline failure, so 0 and 1 are both allowed for it and any other code is a failure.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ocr_config as cfg  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
AUDIT = ROOT / "docs/pyq/audit_data/pdf_audit.json"
CACHE = cfg.work_dir()  # working data (git-ignored .pyq_work by default; override with PYQ_WORK)
MAINS = {"Essay": "ESSAY", "GS I": "GS1", "GS II": "GS2", "GS III": "GS3", "GS IV": "GS4",
         "Anthropology Paper I": "AN1", "Anthropology Paper II": "AN2"}
PRE = {"Prelims GS Paper I": ("GS1", 100), "Prelims CSAT (GS Paper II)": ("CSAT", 80)}


VALIDATOR_OK = (0, 1)


def run(cmd):
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def last_line(text: str) -> str:
    lines = text.splitlines()
    return lines[-1] if lines else ""


def step(failures: list, paper: str, stage: str, cmd, ok=(0,), expect: Path | None = None):
    """Run one stage; record a failure if the exit code is not allowed or the expected output file is missing."""
    rc, out = run(cmd)
    if rc not in ok:
        failures.append({"paper": paper, "stage": stage, "returncode": rc, "detail": last_line(out)})
    elif expect is not None and not Path(expect).is_file():
        failures.append({"paper": paper, "stage": stage, "returncode": rc, "detail": f"expected output missing: {expect}"})
    return rc, out


def parse_years(spec: str) -> tuple[int, int]:
    a, sep, b = spec.partition("-")
    y0, y1 = int(a), int(b or a)
    if y0 > y1:
        raise ValueError(spec)
    return y0, y1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["mains", "prelims"])
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--codes", default=None)
    ap.add_argument("--jobs", default="6")
    ap.add_argument("--fail-fast", action="store_true", help="stop at the first failed paper")
    a = ap.parse_args(argv)
    try:
        y0, y1 = parse_years(a.years)
    except ValueError:
        print(f"error: --years must look like 2016-2026 or 2024, got {a.years!r}", file=sys.stderr)
        return 2
    codes = set(a.codes.split(",")) if a.codes else None
    try:
        rows = json.loads(AUDIT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read {AUDIT}: {e}", file=sys.stderr)
        return 2
    failures: list[dict] = []
    done = 0
    for r in sorted(rows, key=lambda r: (r["year"], r["paper"])):
        if not (y0 <= r["year"] <= y1):
            continue
        before = len(failures)
        if a.stage == "mains" and r["stage"] == "Main" and r["paper"] in MAINS:
            code = MAINS[r["paper"]]
            if codes and code not in codes:
                continue
            done += 1
            pid = f"mains_{r['year']}_{code.lower()}"
            out = ROOT / f"docs/pyq/extracted/mains/{r['year']}_{code}.json"
            rc, o1 = step(failures, pid, "ocr_lines", [HERE / "ocr_lines.py", r["path"], pid, "--langs", "eng", "--psm", "6", "--tag", "eng", "--jobs", a.jobs])
            if len(failures) == before:  # extraction needs the OCR cache; skip it when OCR failed
                rc2, o2 = step(failures, pid, "extract_mains", [HERE / "extract_mains.py", pid, r["path"], r["year"], code, "--out", out], expect=out)
                print(last_line(o2) or last_line(o1), flush=True)
        elif a.stage == "prelims" and r["stage"] == "Preliminary" and r["paper"] in PRE:
            code, n = PRE[r["paper"]]
            if codes and code not in codes:
                continue
            done += 1
            pid = f"{code}_{r['year']}"
            work = CACHE / "prelims" / f"{code.lower()}_{r['year']}"
            out = ROOT / f"docs/pyq/extracted/prelims/validator/{r['year']}_{code}"  # raw validator output (candidates + issues)
            out.parent.mkdir(parents=True, exist_ok=True)
            rec_out = ROOT / f"docs/pyq/extracted/prelims/{r['year']}_{code}.json"
            corr = ROOT / "docs/pyq/corrections/2026_prelims_gs1_transcription.json"
            rc, o1 = step(failures, pid, "prelims_pages", [HERE / "prelims_pages.py", r["path"], work, "--jobs", a.jobs])
            o2 = ""
            if len(failures) == before:
                vcmd = [ROOT / "scripts/pdf_validator/validate_prelims.py", work, "--expected", n, "--out", out, "--source", r["path"]]
                if r["year"] == 2026 and code == "GS1" and corr.exists():
                    vcmd += ["--corrections", corr]  # earlier AI visual transcription of the whole paper (labelled as such)
                rc2, o2 = step(failures, pid, "validate_prelims", vcmd, ok=VALIDATOR_OK, expect=Path(str(out) + ".json"))
            if len(failures) == before:
                step(failures, pid, "build_prelims_records", [HERE / "build_prelims_records.py", str(out) + ".json", r["year"], code, "--out", rec_out], expect=rec_out)
            print(f"{r['year']} {code}: {last_line(o1)} | {o2.splitlines()[0] if o2 else ''}", flush=True)
        if a.fail_fast and len(failures) > before:
            break
    if done == 0:
        print("error: no papers matched --years/--codes for this stage", file=sys.stderr)
        return 2
    if failures:
        print(f"\nPIPELINE FAILED: {len(failures)} failed stage(s) in {done} selected paper(s)", file=sys.stderr)
        for f in failures:
            print(f"  {f['paper']} / {f['stage']}: exit {f['returncode']} {f['detail']}", file=sys.stderr)
        return 1
    print(f"pipeline ok: {done} paper(s), no failed stage")
    return 0


if __name__ == "__main__":
    sys.exit(main())
