#!/usr/bin/env python3
"""Convert validate_prelims.py output into question records with the same discipline as the Mains records.

  text_ocr          stem exactly as the validator merged it (never edited)
  text_normalized   text_ocr with ONLY mechanical clean-ups: booklet footer residue removed; roman-numeral tokens made of I/l/|
                    ("Il", "Ill") rewritten as I-runs.  Every change is listed in `normalizations`.
  options_ocr / options_normalized   same, per option
  flags             anything uncertain: table_in_stem, footer_residue, roman_numeral_suspect, single_ocr_pass, option_label_ocr_*, ...
  status            ocr_unverified (this script never writes anything stronger)

Usage: python build_prelims_records.py <validation.json> <year> <paper_code> --out <records.json>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FOOTER = re.compile(r"\s*(?:\b[A-Z]{3,5}\s*-\s*[A-Z]\s*-\s*[A-Z]{2,5}\s*/\s*\d+[A-Z]?\s*\d{0,2}|\[\s*P\s*[.:]?\s*T\s*[.;:]?\s*[O0]\s*[.:;]?|\bP\.\s?T\.\s?O\.?).*$")
ROMAN_I = re.compile(r"(?<![A-Za-z0-9])[Il|]{2,}(?![A-Za-z0-9])")
ROMAN_SUSPECT = re.compile(r"(?<![A-Za-z0-9])(?:[Mm][Il]+|I[TtF]|1)(?=[ ,.]*(?:and|,|only|$))")


def normalize(text: str):
    changes = []
    out = FOOTER.sub("", text)
    if out != text:
        changes.append("footer_residue_removed")
    def fix(m):
        new = "I" * len(m.group(0))
        if new != m.group(0):
            changes.append(f"roman:{m.group(0)}->{new}")
        return new
    out2 = ROMAN_I.sub(fix, out)
    return out2.strip(), changes


def build(val: dict, year: int, code: str, pdf: str) -> list[dict]:
    recs = []
    issue_by_q: dict[int, list] = {}
    for i in val["issues"]:
        issue_by_q.setdefault(i["n"], []).append(i["kind"])
    for q in val["questions"]:
        flags = []
        stem_n, ch = normalize(q["stem"])
        opts_n, opt_ch = {}, []
        for k, v in q["options"].items():
            n, c = normalize(v)
            opts_n[k] = n
            opt_ch += c
        if q["stem"].count("|") >= 2 or "Organization" in q["stem"] and "|" in q["stem"]:
            flags.append("table_in_stem_ocr_scrambled")
        if any("footer_residue_removed" in c for c in ch + opt_ch):
            flags.append("footer_residue_removed")
        if any(ROMAN_SUSPECT.search(v) for v in list(opts_n.values()) + [stem_n]):
            flags.append("roman_numeral_suspect")
        if len(q.get("found_in", [])) == 1:
            flags.append("single_ocr_pass")
        for n in q.get("notes", []):
            flags.append(n)
        if set(q["options"]) != set("abcd"):
            flags.append("options_incomplete")
        if q.get("passes_disagree"):
            flags.append("ocr_passes_disagree")
        if q.get("manual"):
            flags.append("manual_transcription")
        recs.append({
            "qid": f"{year}-P-{code}-Q{q['n']:03d}", "year": year, "stage": "Prelims", "paper": code, "number": q["n"],
            "text_ocr": q["stem"], "text_normalized": stem_n,
            "options_ocr": q["options"], "options_normalized": opts_n,
            "normalizations": ch + opt_ch, "text_checked": None,
            "marks": 2 if code == "GS1" and year >= 2016 else None, "marks_source": "scheme_constant" if code == "GS1" else None,
            "pdf": pdf, "pdf_page": q["page"], "best_ocr_pass": q["best_pass"], "found_in_passes": q["found_in"],
            "flags": flags, "status": "ocr_unverified"})
    return recs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("validation", type=Path)
    ap.add_argument("year", type=int)
    ap.add_argument("code")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    val = json.loads(a.validation.read_text(encoding="utf-8"))
    recs = build(val, a.year, a.code, val.get("source_pdf", ""))
    a.out.write_text(json.dumps({"expected": val["expected"], "found": val["found"], "missing": val["missing"],
                                 "validator_passed": val["passed"], "questions": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{a.year} {a.code}: {len(recs)} records, missing {val['missing']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
