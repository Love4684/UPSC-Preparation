#!/usr/bin/env python3
"""Extract the official UPSC CSE syllabus clauses from the official Examination Notice PDF.

The syllabus wording is copied programmatically from the notice (no retyping) so that the
files under Syllabus/Official_Syllabus/ stay verifiable.  Output:

  * <out>/official_clauses.json      - machine-readable list of every official clause
  * <out>/NN_<paper>.md              - human-readable verbatim copies, one per paper

Usage (run from the repository root):

  python scripts/syllabus_tools/extract_official.py --pdf <path-to-notice.pdf> \
         --out Syllabus/Official_Syllabus

Requires `pdftotext` (Poppler) on PATH.  The PDF itself is NOT stored in the repository
(its SHA-256 is recorded in Syllabus/Syllabus_Source_Register.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

NOTICE_NO = "Examination Notice No. 05/2026-CSE dated 04.02.2026"
NOTICE_URL = "https://www.upsc.gov.in/uploads/2026/05/Civil-Services-Preliminary-Examination-2026-Notice-E.pdf"
BULLET = "\uf0b7"

FOOTER_RE = re.compile(r"^\s*(\d{1,3})\s*$")
SUBLINE_RE = re.compile(r"^(\([a-z]{1,4}\)|—)")
NUM_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2})?)\.?\s+\S")


# --------------------------------------------------------------------------- helpers
def pdf_to_lines(pdf: Path) -> list[str]:
    out = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8")
    return out.replace("\f", "\n").split("\n")


def find(lines: list[str], pattern: str, start: int = 0) -> int:
    rx = re.compile(pattern)
    for i in range(start, len(lines)):
        if rx.search(lines[i]):
            return i
    raise SystemExit(f"anchor not found: {pattern!r} (from line {start})")


def next_footer(lines: list[str], i: int) -> int | None:
    for j in range(i, min(i + 120, len(lines))):
        m = FOOTER_RE.match(lines[j])
        if m and 1 <= int(m.group(1)) <= 160:
            return int(m.group(1))
    return None


def join(parts: list[str]) -> str:
    s = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if not s:
            s = p
        elif s.endswith("-") and not s.endswith(" -") and not s.endswith("—"):
            s += p
        else:
            s += " " + p
    return s


def clean(lines: list[str]) -> list[tuple[int, str]]:
    """Drop blank lines and page-footer numbers; keep (original_index, text)."""
    out = []
    for i, ln in lines:
        if not ln.strip() or FOOTER_RE.match(ln):
            continue
        out.append((i, ln.rstrip()))
    return out


def new_clause(cid, paper, kind, subs, line_idx, all_lines, section):
    subs = [join(s) for s in subs]
    return {
        "id": cid,
        "paper": paper,
        "kind": kind,
        "section": section,
        "text": "\n".join(subs),
        "printed_page": next_footer(all_lines, line_idx),
    }


# --------------------------------------------------------------------------- parsers
def parse_bullets(all_lines, a, b, prefix, paper, section, meta_first=True):
    """Bullet-style syllabus. Non-bullet text before the first bullet is a heading (-00)."""
    seg = clean([(i, all_lines[i]) for i in range(a, b)])
    clauses, meta, cur = [], [], None
    heading_parts, heading_idx = [], None
    n = 0
    for i, ln in seg:
        st = ln.strip()
        if st.startswith(BULLET):
            if cur:
                clauses.append(cur)
            n += 1
            cur = {"idx": i, "subs": [[st.lstrip(BULLET).strip()]], "n": n}
        elif re.match(r"^Note \d\s*:", st):
            if cur:
                clauses.append(cur)
            cur = {"idx": i, "subs": [[st]], "note": True}
        elif cur is None:
            if meta_first and heading_idx is None and re.match(r"^Paper\s+I", st):
                meta.append(st)  # "Paper I - (200 marks)  Duration: Two hours"
            else:
                heading_idx = heading_idx if heading_idx is not None else i
                heading_parts.append(st)
        else:
            if cur.get("note") or SUBLINE_RE.match(st):
                # Notes in the notice are separate paragraphs; continuation lines join in place
                if SUBLINE_RE.match(st):
                    cur["subs"].append([st])
                else:
                    cur["subs"][-1].append(st)
            else:
                cur["subs"][-1].append(st)
    if cur:
        clauses.append(cur)
    out = []
    if heading_parts:
        out.append(new_clause(f"{prefix}-00", paper, "heading", [heading_parts], heading_idx, all_lines, section))
    bn = 0
    for c in clauses:
        if c.get("note"):
            m = re.match(r"^Note (\d)", c["subs"][0][0])
            out.append(new_clause(f"{prefix}-N{m.group(1)}", paper, "note", c["subs"], c["idx"], all_lines, section))
        else:
            bn += 1
            out.append(new_clause(f"{prefix}-{bn:02d}", paper, "clause", c["subs"], c["idx"], all_lines, section))
    return out, " ".join(meta)


def parse_numbered(all_lines, a, b, prefix, paper, section):
    seg = clean([(i, all_lines[i]) for i in range(a, b)])
    out, cur = [], None
    for i, ln in seg:
        st = ln.strip()
        m = NUM_RE.match(st)
        if m and not (cur is None and st.upper() in ("PAPER-I", "PAPER-II")):
            if cur:
                out.append(cur)
            cur = {"num": m.group(1), "idx": i, "subs": [[st]]}
        elif cur is not None:
            if SUBLINE_RE.match(st):
                cur["subs"].append([st])
            else:
                cur["subs"][-1].append(st)
    if cur:
        out.append(cur)
    return [new_clause(f"{prefix}-{c['num']}", paper, "clause", c["subs"], c["idx"], all_lines, section) for c in out]


def parse_qualifying(all_lines, a, b):
    seg = [(i, ln.strip()) for i, ln in clean([(i, all_lines[i]) for i in range(a, b)])]
    sec = "Part B - Main Examination: Qualifying papers on Indian Languages and English"
    res = []
    i0 = seg[0][0]
    # aim paragraph
    aim = []
    k = 1  # skip heading line
    while not seg[k][1].startswith("The pattern of questions"):
        aim.append(seg[k][1]); k += 1
    res.append(new_clause("OFF-QUAL-AIM", "Qualifying (Paper-A and Paper-B)", "clause", [aim], seg[1][0], all_lines, sec))
    res.append(new_clause("OFF-QUAL-PAT", "Qualifying (Paper-A and Paper-B)", "clause", [[seg[k][1]]], seg[k][0], all_lines, sec))
    k += 1
    mode, roman = "EN", {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5}
    while k < len(seg):
        idx, st = seg[k]
        if st.startswith("Indian Languages"):
            mode = "IL"
        elif st.startswith("Note 1"):
            res.append(new_clause("OFF-QUAL-N1", "Qualifying (Paper-A and Paper-B)", "note", [[st]], idx, all_lines, sec))
            mode = "N1"
        elif st.startswith("Note 2"):
            res.append(new_clause("OFF-QUAL-N2", "Qualifying (Paper-A and Paper-B)", "note", [[st]], idx, all_lines, sec))
            mode = "N2"
        else:
            m = re.match(r"^\((i{1,3}|iv|v)\)", st, re.I)
            if m and mode in ("EN", "IL"):
                n = roman[m.group(1).lower()]
                pid = "OFF-QEN" if mode == "EN" else "OFF-QIL"
                paper = "Paper-B English" if mode == "EN" else "Paper-A Indian Language"
                res.append(new_clause(f"{pid}-{n}", paper, "clause", [[st]], idx, all_lines, sec))
            elif mode in ("N1", "N2"):
                res[-1]["text"] = join([res[-1]["text"], st])
        k += 1
    return res


def parse_main_intro(all_lines, a, b):
    sec = "Part B - Main Examination: general statement"
    paras, cur = [], None
    for i, ln in clean([(i, all_lines[i]) for i in range(a, b)]):
        if len(ln) - len(ln.lstrip()) >= 5 or cur is None:
            if cur:
                paras.append(cur)
            cur = (i, [ln.strip()])
        else:
            cur[1].append(ln.strip())
    if cur:
        paras.append(cur)
    return [new_clause(f"OFF-MAINS-INTRO-{n}", "Mains (general)", "intro", [p[1]], p[0], all_lines, sec)
            for n, p in enumerate(paras, 1)]


def parse_essay(all_lines, a, b):
    seg = clean([(i, all_lines[i]) for i in range(a, b)])
    parts = [ln.strip() for _, ln in seg][1:]  # drop "PAPER-I"
    return [new_clause("OFF-ESS-01", "Mains Paper-I Essay", "clause", [parts], seg[1][0], all_lines,
                       "Part B - Main Examination: Paper-I")]


def parse_block(all_lines, a, b, cid, title, section):
    """Layout-preserving verbatim block (scheme tables, eligibility rules)."""
    seg = clean([(i, all_lines[i]) for i in range(a, b)])
    lines = []
    for _, ln in seg:
        t = ln.strip().replace(BULLET, "-")
        lines.append(re.sub(r" {2,}", "   ", t))
    return {"id": cid, "paper": title, "kind": "block", "section": section,
            "text": "\n".join(lines), "printed_page": next_footer(all_lines, seg[0][0])}


def parse_scheme_blocks(L):
    s1 = find(L, r"SECTION I: PLAN OF EXAMINATION")
    s2 = find(L, r"SECTION II: Scheme and Subjects", s1)
    pre = find(L, r"^A\. PRELIMINARY EXAMINATION:", s2)
    mains = find(L, r"^B\. MAIN EXAMINATION:", pre)
    opt = find(L, r"^2\. List of optional subjects", mains)
    gi = find(L, r"^General Instructions \(Preliminary", opt)
    disc = find(L, r"^\(i\)\s+The Commission have discretion", gi)
    itv = find(L, r"^C\. Interview/Personality Test", disc)
    s3 = find(L, r"SECTION III: SYLLABI FOR THE EXAMINATION", itv)
    nat = find(L, r"^\(I\)\s+Nationality")
    age = find(L, r"^\(II\) Age Limits", nat)
    age2 = find(L, r"^\s*\(2\) The upper age-limit", age)
    edu = find(L, r"^\(III\) Minimum Educational Qualification", age2)
    att = find(L, r"^\(IV\) Number of attempts", edu)
    attn = find(L, r"^Note-I: The terms", att)
    n4 = find(L, r"^NOTE 4: Candidates applying for Civil Services Examination", attn)
    n4e = find(L, r"^\s*The candidates applying for the Civil Services Examination should ensure", n4)
    SCH = "Appendix I, Section I/II (Plan and Scheme of Examination)"
    ELG = "Rule/Para 3 and Note 4 (Eligibility and application choices)"
    return [
        parse_block(L, s1 + 1, s2, "OFF-SCH-PLAN", "Plan of Examination (Section I)", SCH),
        parse_block(L, pre, mains, "OFF-SCH-PRE", "Scheme: Preliminary Examination", SCH),
        parse_block(L, mains, opt, "OFF-SCH-MAINS", "Scheme: Main Examination (papers, marks, qualifying-paper conditions, scripts)", SCH),
        parse_block(L, opt, gi, "OFF-SCH-OPT", "List of optional subjects and Mains answer-medium notes", SCH),
        parse_block(L, disc, itv, "OFF-SCH-GENINS", "General instructions on answer-writing and marking", SCH),
        parse_block(L, itv, s3, "OFF-SCH-INTERVIEW", "Interview/Personality Test", SCH),
        parse_block(L, nat, age, "OFF-ELG-NAT", "Eligibility: Nationality", ELG),
        parse_block(L, age, age2, "OFF-ELG-AGE", "Eligibility: Age limits (first para only)", ELG),
        parse_block(L, edu, att, "OFF-ELG-EDU", "Eligibility: Minimum educational qualification", ELG),
        parse_block(L, att, attn, "OFF-ELG-ATT", "Eligibility: Number of attempts", ELG),
        parse_block(L, n4, n4e, "OFF-ELG-NOTE4", "Application choices: Mains medium, optional, compulsory Indian language", ELG),
    ]


# --------------------------------------------------------------------------- main
def build(pdf: Path):
    L = pdf_to_lines(pdf)
    s3 = find(L, r"SECTION III: SYLLABI FOR THE EXAMINATION")
    p1 = find(L, r"^Paper I - \(200 marks\)", s3)
    p2 = find(L, r"^Paper II-\(200 marks\)", p1)
    pb = find(L, r"^\s*Part B.Main Examination", p2)
    intro_end = find(L, r"^Syllabi of the papers included", pb)
    qual = find(L, r"^QUALIFYING PAPERS ON INDIAN LANGUAGES AND ENGLISH", intro_end)
    ess = find(L, r"^\s*PAPER-I\s*$", qual)
    g1 = find(L, r"^\s*PAPER-II\s*$", ess)
    g2 = find(L, r"^\s*PAPER-III\s*$", g1)
    g3 = find(L, r"^\s*PAPER-IV\s*$", g2)
    g4 = find(L, r"^\s*PAPER-V\s*$", g3)
    opt = find(L, r"^\s*PAPER-VI & PAPER VII", g4)
    an = find(L, r"^\s*ANTHROPOLOGY\s*$", opt)
    a1 = find(L, r"^\s*PAPER-I\s*$", an)
    a2 = find(L, r"^\s*PAPER-II\s*$", a1)
    bot = find(L, r"^\s*BOTANY\s*$", a2)

    clauses, meta = [], {}
    c, m = parse_bullets(L, p1, p2, "OFF-PRE1", "Prelims GS Paper I", "Part A - Preliminary Examination: Paper I")
    clauses += c; meta["OFF-PRE1"] = re.sub(r"\s{2,}", "; ", m)
    c, m = parse_bullets(L, p2, pb, "OFF-PRE2", "Prelims CSAT (GS Paper II)", "Part A - Preliminary Examination: Paper II")
    clauses += c; meta["OFF-PRE2"] = re.sub(r"\s{2,}", "; ", m)
    clauses += parse_main_intro(L, pb + 1, intro_end)
    clauses += parse_qualifying(L, qual, ess)
    clauses += parse_essay(L, ess, g1)
    for pre, nm, a, b, sec in (
        ("OFF-GS1", "Mains GS-I (Paper-II)", g1, g2, "Part B - Main Examination: Paper-II"),
        ("OFF-GS2", "Mains GS-II (Paper-III)", g2, g3, "Part B - Main Examination: Paper-III"),
        ("OFF-GS3", "Mains GS-III (Paper-IV)", g3, g4, "Part B - Main Examination: Paper-IV"),
        ("OFF-GS4", "Mains GS-IV (Paper-V)", g4, opt, "Part B - Main Examination: Paper-V"),
    ):
        c, _ = parse_bullets(L, a + 1, b, pre, nm, sec, meta_first=False)
        clauses += c
    clauses += parse_numbered(L, a1 + 1, a2, "OFF-AN1", "Optional Anthropology Paper-I (Paper-VI/VII)",
                              "Part B - Main Examination: Optional subject Anthropology Paper-I")
    clauses += parse_numbered(L, a2 + 1, bot, "OFF-AN2", "Optional Anthropology Paper-II (Paper-VI/VII)",
                              "Part B - Main Examination: Optional subject Anthropology Paper-II")
    clauses = parse_scheme_blocks(L) + clauses
    return L, clauses, meta


PAPER_FILES = [
    ("00_Exam_Scheme_and_Eligibility.md", "Exam Scheme, Language-Paper Conditions and Eligibility", ["OFF-SCH", "OFF-ELG"]),
    ("01_Prelims_GS_Paper_I.md", "Preliminary Examination - General Studies Paper I", ["OFF-PRE1"]),
    ("02_Prelims_CSAT_Paper_II.md", "Preliminary Examination - General Studies Paper II (CSAT)", ["OFF-PRE2"]),
    ("03_Mains_Qualifying_Paper_A_Indian_Language.md", "Main Examination - Qualifying Paper-A (Indian Language)", ["OFF-QUAL", "OFF-QIL"]),
    ("04_Mains_Qualifying_Paper_B_English.md", "Main Examination - Qualifying Paper-B (English)", ["OFF-QUAL", "OFF-QEN"]),
    ("05_Mains_Paper_I_Essay.md", "Main Examination - Paper-I (Essay)", ["OFF-ESS"]),
    ("06_Mains_GS_I.md", "Main Examination - Paper-II General Studies-I", ["OFF-GS1"]),
    ("07_Mains_GS_II.md", "Main Examination - Paper-III General Studies-II", ["OFF-GS2"]),
    ("08_Mains_GS_III.md", "Main Examination - Paper-IV General Studies-III", ["OFF-GS3"]),
    ("09_Mains_GS_IV.md", "Main Examination - Paper-V General Studies-IV", ["OFF-GS4"]),
    ("10_Optional_Anthropology_Paper_I.md", "Optional Subject - Anthropology Paper-I", ["OFF-AN1"]),
    ("11_Optional_Anthropology_Paper_II.md", "Optional Subject - Anthropology Paper-II", ["OFF-AN2"]),
]


def render(fname, title, prefixes, clauses, meta, pdf_sha):
    sel = [c for c in clauses if any(c["id"].startswith(p + "-") for p in prefixes)]
    where = ("the scheme/eligibility parts of the notice (Appendix I Sections I-II; Paras 3 and Note 4 of the notice body)"
             if prefixes[0] in ("OFF-SCH", "OFF-ELG") else "Appendix I, Section III (Syllabi)")
    pages = sorted({c["printed_page"] for c in sel if c["printed_page"]})
    out = [f"# {title} - Official Syllabus (verbatim)", "",
           f"> **Label: OFFICIAL UPSC TEXT.** Copied programmatically from {NOTICE_NO}, "
           f"{where}. Printed notice page(s): {', '.join(map(str, pages))}.  ",
           f"> Source URL: <{NOTICE_URL}>  ", f"> Notice PDF SHA-256: `{pdf_sha}`  ",
           "> Wording, spelling and punctuation are the notice's own (including any typographical slips - they are "
           "deliberately *not* corrected). Only the bullet glyphs and page-break line wraps were normalised. "
           "**No AI interpretation appears in this file.**", "",
           "> **Needs confirmation:** this is the 2026 notice. The Civil Services Examination 2027 notice has not been "
           "published at the time of writing; re-verify every clause against it when released "
           "(see `../Syllabus_Source_Register.md`).", ""]
    for pre in prefixes:
        if pre in meta and meta[pre]:
            out += [f"**Paper line in notice:** {meta[pre]}", ""]
    for c in sel:
        out.append(f"### {c['id']}  ({c['kind']}; notice p. {c['printed_page']})")
        out.append("")
        if c["kind"] == "block":
            out += [f"*{c['paper']}* - {c['section']}", "", "```text", c["text"], "```", ""]
            continue
        for ln in c["text"].split("\n"):
            out.append(f"> {ln}  ")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    sha = hashlib.sha256(a.pdf.read_bytes()).hexdigest()
    _, clauses, meta = build(a.pdf)
    a.out.mkdir(parents=True, exist_ok=True)
    ids = [c["id"] for c in clauses]
    assert len(ids) == len(set(ids)), "duplicate clause ids"
    payload = {"notice": NOTICE_NO, "url": NOTICE_URL, "pdf_sha256": sha, "clauses": clauses}
    (a.out / "official_clauses.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for fname, title, prefixes in PAPER_FILES:
        (a.out / fname).write_text(render(fname, title, prefixes, clauses, meta, sha), encoding="utf-8")
    print(f"{len(clauses)} clauses written to {a.out}")
    from collections import Counter
    for k, v in sorted(Counter(c["id"].rsplit("-", 1)[0] for c in clauses).items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
