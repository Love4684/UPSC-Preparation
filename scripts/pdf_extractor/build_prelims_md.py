#!/usr/bin/env python
"""Build a Markdown question file for one Prelims paper from a transcription JSON.

Usage: python build_prelims_md.py <transcription.json> <out.md> --year 2026 --paper "General Studies Paper I"
       --pdf "<relative path of source PDF>"
Questions keep their printed wording and numbering; each carries its source page (printed page number
of the booklet, which equals the PDF page for this paper). No answers are included: the PDF has no key.
"""
import argparse, json

ap = argparse.ArgumentParser()
ap.add_argument("transcription"); ap.add_argument("out")
ap.add_argument("--year", required=True); ap.add_argument("--paper", required=True); ap.add_argument("--pdf", required=True)
a = ap.parse_args()
q = json.load(open(a.transcription, encoding="utf-8"))
L = [f"# UPSC Civil Services (Preliminary) Examination {a.year} - {a.paper}", "",
     f"- **Source PDF:** `{a.pdf}`",
     f"- **Questions:** {len(q)}",
     "- **Status:** English text transcribed from the scanned page images and cross-checked against OCR. "
     "The transcription was done by an AI reader and is **not yet human-verified**; wording, numbering and options follow the printed paper.",
     "- **Answers:** none. The source PDF is a question paper only. Do not treat anything here as an official answer key.",
     "- **Booklet series:** A (Hindi text appears on alternate pages of the source and is not reproduced here).", ""]
for k in sorted(q, key=int):
    e = q[k]
    stem = e["stem"].split("\n")
    L.append(f"## Q{k}")
    L.append(f"*Source: PDF page {e['page']}*")
    L.append("")
    block, table = [], False
    for line in stem:
        if line.startswith("|") and not table:
            L.append("")
        table = line.startswith("|")
        L.append(line + ("" if table else "  "))
    L.append("")
    for letter, text in e["options"].items():
        L.append(f"- ({letter}) {text}")
    L.append("")
open(a.out, "w", encoding="utf-8", newline="\n").write("\n".join(L))
print("wrote", a.out, len(q), "questions")
