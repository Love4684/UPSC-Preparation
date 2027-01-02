#!/usr/bin/env python3
"""Generate docs/quality/PYQ_PAPER_QUALITY_REPORT.md (+ .json): one row per paper, five separate counts.

  Extracted              records in docs/pyq/extracted (stems excluded); Prelims also shows the expected number
  Structurally valid     Mains: all non-stem records when the paper passes its own checksums, else 0;
                         Prelims: records with options a-d present and no structural defect flag.  NOT proof of text accuracy.
  AI-reviewed            records an AI compared with the page image (docs/pyq/verification_register.json; the 2026 GS-I transcription)
  Owner-attested         blanket owner statement (docs/pyq/verification_register.json): no record-level evidence, no status change
  Needs verification     records with an objective defect flag, records of a paper that failed its checksums, plus missing question numbers

Everything is recomputed from the JSON on each run.  Usage: python paper_quality_report.py [--check]  (--check fails if the file is stale)
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repo_checks as rc  # noqa: E402

MAINS_NAMES = {"GS1": "Mains GS-I", "GS2": "Mains GS-II", "GS3": "Mains GS-III", "GS4": "Mains GS-IV", "ESSAY": "Mains Essay",
               "AN1": "Anthropology Paper-I", "AN2": "Anthropology Paper-II"}
PRE_NAMES = {"GS1": "Prelims GS-I", "CSAT": "Prelims CSAT"}
PRE_DEFECTS = {"options_incomplete", "table_in_stem_ocr_scrambled", "ocr_passes_disagree"}
MAINS_DEFECTS = {"paper_level_validation_failed", "word_limit_not_read", "marks_not_read"}


def load_register(root: Path) -> tuple[set[str], set[str]]:
    """(qids AI-reviewed, qids AI-transcribed)."""
    f = root / "docs/pyq/verification_register.json"
    reviewed, transcribed = set(), set()
    if f.is_file():
        d = json.loads(f.read_text(encoding="utf-8"))
        for rev in d.get("ai_reviews", []):
            reviewed |= {i["qid"] for i in rev.get("items", [])}
    return reviewed, transcribed


def build(root: Path = rc.ROOT) -> dict:
    reviewed, _ = load_register(root)
    mapping: dict[str, dict] = {}
    for f in sorted((root / "docs/pyq/topic_mapping").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(d, list) and d and "qid" in d[0]:
            for r in d:
                mapping[r["qid"]] = r
    rows = []
    mains, pre = rc.extraction_files(root)
    for f in mains:
        d = json.loads(f.read_text(encoding="utf-8"))
        year, code = f.stem.split("_")
        recs = [r for r in d["questions"] if not r.get("is_stem")]
        failing = bool(d["problems"])
        need = [r for r in recs if failing or (set(r.get("flags", [])) & MAINS_DEFECTS) or not (r.get("text_ocr") or "").strip()]
        rows.append(dict(kind="Mains", year=int(year), code=code, paper=MAINS_NAMES[code], extracted=len(recs), expected=None,
                         structural=0 if failing else len(recs), ai_reviewed=sum(1 for r in recs if r["qid"] in reviewed),
                         owner_attested=len(recs), missing=0, need=len(need), problems=d["problems"]))
    for f in pre:
        d = json.loads(f.read_text(encoding="utf-8"))
        year, code = f.stem.split("_")
        recs = d["questions"]
        defect = lambda r: bool(set(r.get("flags", [])) & PRE_DEFECTS) or not (r.get("text_ocr") or "").strip()
        ok = [r for r in recs if not defect(r) and set((r.get("options_ocr") or {})) == set("abcd")]
        ai = sum(1 for r in recs if r["qid"] in reviewed or "manual_transcription" in r.get("flags", []))
        rows.append(dict(kind="Prelims", year=int(year), code=code, paper=PRE_NAMES[code], extracted=len(recs), expected=d["expected"],
                         structural=len(ok), ai_reviewed=ai, owner_attested=len(recs), missing=len(d["missing"]),
                         need=len(recs) - len(ok) + len(d["missing"]), problems=[]))
    for f in sorted((root / "docs/pyq/extracted/qualifying").glob("*.json")) if (root / "docs/pyq/extracted/qualifying").is_dir() else []:
        d = json.loads(f.read_text(encoding="utf-8"))
        pages = d["pages"]
        low = [p for p in pages if p["words"] < 60 or (p["mean_line_conf"] or 0) < 80]
        rows.append(dict(kind="Qualifying", year=d["year"], code=d["paper"], paper="English Paper B (qualifying)" if d["paper"] == "EN" else "Hindi Paper A (qualifying)",
                         extracted=len(pages), expected=None, structural=0, ai_reviewed=0, owner_attested=0, missing=0, need=len(pages),
                         problems=[f"page-level OCR only, questions not segmented; {len(low)} page(s) with <60 words or mean confidence <80"]))
    for r in rows:
        if r["kind"] != "Qualifying":
            qs = [q for q in mapping.values() if q["year"] == r["year"] and q["paper"] == r["code"] and not q.get("is_stem")
                  and ((r["kind"] == "Prelims") == (q.get("stage") == "Prelims"))]
            r["mapped"] = len(qs)
            r["unmatched"] = sum(1 for q in qs if q["unmatched"])
            r["low_conf"] = sum(1 for q in qs if q["confidence"] == "low" and not q["unmatched"])
    rows.sort(key=lambda r: ({"Prelims": 0, "Mains": 1, "Qualifying": 2}[r["kind"]], r["code"], r["year"]))
    return {"rows": rows}


def render(data: dict) -> str:
    rows = data["rows"]
    L = ["# PYQ paper-wise quality report (generated)", "",
         "Generated by `scripts/quality/paper_quality_report.py` from `docs/pyq/extracted/`, `topic_mapping/` and `verification_register.json`. **Do not edit by hand.**", "",
         "## How to read the five counts", "",
         "| Count | Meaning | What it is not |", "|---|---|---|",
         "| Extracted | records in the extraction JSON (stems excluded). Prelims also show the expected number | proof that the text is exact |",
         "| Structurally valid | Mains: the paper passes its own checksums (question count, consecutive numbering, marks sum); Prelims: options a-d present and no structural defect flag | proof of textual accuracy |",
         "| AI-reviewed | an AI compared the record with the page image (register) or transcribed it (2026 Prelims GS-I) | human verification |",
         "| Owner-attested | the repository owner stated that existing work is human-verified (blanket; no record-level evidence; no status changed) | record-level evidence; it does not remove the defects listed in the last column |",
         "| Needs verification | records with a defect flag or in a paper that failed its checksums, plus Prelims question numbers not recovered | a count of wrong questions |", "",
         "Qualifying papers are page-level OCR only (no question segmentation); their counts are pages.", ""]
    for kind, title in (("Prelims", "Prelims"), ("Mains", "Mains"), ("Qualifying", "Qualifying language papers (page-level OCR)")):
        sub = [r for r in rows if r["kind"] == kind]
        L += [f"## {title}", ""]
        if kind == "Qualifying":
            L += ["| Year | Paper | Pages OCR'd | Structurally valid | AI-reviewed | Owner-attested | Note |", "|---|---|--:|--:|--:|--:|---|"]
            for r in sub:
                L.append(f"| {r['year']} | {r['paper']} | {r['extracted']} | - | {r['ai_reviewed']} | - | {r['problems'][0]} |")
        else:
            L += ["| Year | Paper | Extracted | Expected | Structurally valid | AI-reviewed | Owner-attested | Missing no. | Needs verification | Mapped | Unmatched | Low conf. |",
                  "|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|"]
            for r in sub:
                L.append(f"| {r['year']} | {r['paper']} | {r['extracted']} | {r['expected'] or '-'} | {r['structural']} | {r['ai_reviewed']} | {r['owner_attested']} | {r['missing']} | {r['need']} | {r.get('mapped', '-')} | {r.get('unmatched', '-')} | {r.get('low_conf', '-')} |")
        tot = lambda k: sum(r[k] for r in sub)
        L += ["", f"**Totals {title.split(' (')[0]}:** extracted {tot('extracted')}" + (f" of expected {tot('expected')}" if kind == 'Prelims' else "")
              + f"; structurally valid {tot('structural')}; AI-reviewed {tot('ai_reviewed')}; missing numbers {tot('missing')}; needs verification {tot('need')}.", ""]
    L += ["## Papers that fail their own checksums (Mains)", ""]
    for r in rows:
        if r["kind"] == "Mains" and r["problems"]:
            L.append(f"- {r['year']} {r['paper']}: {'; '.join(r['problems'])[:220]}")
    L += ["", "## Limitations", "",
          "- Structural validation checks counts, numbering and marks totals. It cannot detect a wrongly read word.",
          "- AI review covers a small number of records (see `docs/pyq/verification_register.json`), not the corpus.",
          "- Owner attestation is blanket and recorded as stated; the AI did not verify it and did not change any record status because of it. Objective defects (missing numbers, incomplete options, failed checksums) stay listed for correction regardless.",
          "- CSAT comprehension passages are mostly absent from the extracted records; CSAT questions that depend on a passage or figure are therefore incomplete as stand-alone items.",
          "- Hindi text of bilingual Mains papers is not extracted; Prelims uses the English pages.", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=rc.ROOT)
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed report differs from a fresh one")
    a = ap.parse_args(argv)
    data = build(a.root)
    md = render(data)
    out = a.root / "docs/quality/PYQ_PAPER_QUALITY_REPORT.md"
    if a.check:
        ok = out.is_file() and out.read_text(encoding="utf-8").replace("\r\n", "\n") == md
        print("up to date" if ok else "STALE: run python scripts/quality/paper_quality_report.py")
        return 0 if ok else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8", newline="\n")
    (a.root / "docs/quality/pyq_paper_quality.json").write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
