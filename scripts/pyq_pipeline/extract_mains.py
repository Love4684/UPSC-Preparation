#!/usr/bin/env python3
"""Turn English-pass OCR lines of a Mains question paper into question records.

Works on the output of `ocr_lines.py --langs eng --tag eng` (cache dir per paper). Hindi text is NOT extracted: the papers are bilingual
(Hindi paragraph, then English paragraph per question) and the English paragraph is the text recorded.

Records keep the OCR text separate from any later checked text:
    text_ocr      exact OCR output, joined lines (never edited by this script)
    text_checked  null until a check is recorded in a corrections file
    status        ocr_unverified | ai_visual_checked | human_verified   (this script only ever writes ocr_unverified)

Anything uncertain is flagged in `flags`; nothing is silently guessed.

Usage: python extract_mains.py <paper_id> <pdf_rel_path> <year> <paper_code> --out <json> [--cache DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ocr_config as cfg  # noqa: E402

DEFAULT_CACHE = cfg.cache_dir()

MARKS_ONLY = re.compile(r"^\d{1,2}(?:\.5|\u00bd)?$")
QNUM = re.compile(r"^\(?(\d{1,2})\s*[.,)]\s*(.*)$")
PART = re.compile(r"^\(([a-h])\)\s*(.*)$", re.I)
FOOTER = re.compile(r"^(PHKM|[A-Z]{3,5}-[A-Z]-|\[?P\.?T\.?O|\d{1,2}$)|P\.T\.O", re.I)
FOOTER_CODE = re.compile(r"[A-Z]{3,5}-[A-Z]{1,2}-[A-Z]{2,5}(?:/\d+[A-Z]?)?|P\.?\s?T\.?\s?-?O")
WORDS = re.compile(r"(?:(?:about|in|within)\s+(\d{2,4})\s+words|\(\s*(\d{2,4})\s*words\s*\))", re.I)
WL_DIGIT_FIX = re.compile(r"(?<![0-9A-Za-z])[Il|7]50(\s*words)", re.I)
HI_PREFIX = re.compile(r"^\W*\(?\s*\w{1,3}\s+[12]50\s+[^)]{0,30}\)\s*")
WL_ANY = re.compile(r"\bwords?\b|Answer\s+in|[0-9Il|]{2,4}\s*wor", re.I)
WORDS_PAREN = re.compile(r"\(\s*(\d{2,4})\s*words\s*\)", re.I)
MARKS_TAIL = re.compile(r"[\s\)\]](\d{1,2}(?:\.5|½)?|\d{1,2}\s*[x×]\s*\d{1,2}\s*=\s*\d{1,3})\s*$")
EXPECTED = {  # paper_code -> (min_questions, max_questions, total_marks or None)
    "GS1": (20, 20, 250), "GS2": (20, 20, 250), "GS3": (20, 20, 250), "GS4": (12, 12, 250),
    "ESSAY": (8, 8, 250), "AN1": (8, 8, 250), "AN2": (8, 8, 250),
}


def load_lines(cache: Path, paper_id: str, tag: str):
    pages = []
    for f in sorted((cache / paper_id).glob(f"page_*.{tag}.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        pages.append(d)
    return pages


def is_english(line: dict, width: int) -> bool:
    t = line["text"]
    letters = sum(c.isalpha() for c in t)
    if not letters or line["conf"] < 60:
        return False
    ascii_letters = sum(c.isascii() and c.isalpha() for c in t)
    vowels = sum(c.lower() in "aeiou" for c in t if c.isalpha())
    return ascii_letters / letters > 0.95 and (vowels / letters) > 0.22 or (line["conf"] >= 90 and ascii_letters / letters > 0.95)


def parse_marks(tok: str):
    tok = tok.strip()
    m = re.match(r"(\d{1,2})\s*[x×]\s*(\d{1,2})\s*=\s*(\d{1,3})", tok)
    if m:
        return {"each": int(m.group(1)), "count": int(m.group(2)), "total": int(m.group(3))}
    if tok.endswith("½"):
        return float(tok[:-1] + ".5")
    return float(tok) if "." in tok else int(tok)


def extract(paper_id: str, pdf_rel: str, year: int, code: str, cache: Path):
    """Segment bilingual pages into items: a non-English (Hindi) label/paragraph block followed by English text.

    Item boundaries come from the Hindi-to-English layout, not from OCR'd numbers, because the Hindi pass is unreliable on the
    English-only model.  Numbers/part letters are then assigned in sequence; the OCR'd label is only a soft check.
    """
    pages = load_lines(cache, paper_id, "eng")
    META.clear()
    items: list[dict] = []
    prev_kind = None
    section = None
    for pg in pages:
        W, H = pg["width"] or 1, pg["height"] or 1
        texts = " ".join(l["text"] for l in pg["lines"])
        if re.search(r"QUESTION PAPER SPECIFIC INSTRUCTIONS|Time Allowed\s*:|Maximum Marks\s*:|Specific Instructions", texts, re.I):
            prev_kind = None
            continue  # cover / instruction page
        for ln in pg["lines"]:
            t = ln["text"].strip()
            if ln["y0"] > 0.935 * H:
                continue  # page-footer band (booklet code, page number)
            if FOOTER_CODE.search(t) or re.fullmatch(r"[\W\d]{0,3}|[a-z]{1,3}", t):
                continue  # booklet code / page number / stray marks
            ms = re.search(r"SECTION\W*([AB])\b", t, re.I)
            if ms:
                section = ms.group(1).upper()  # section heading: not question text
                prev_kind = None
                continue
            if MARKS_ONLY.match(t) and ln["x0"] / W > 0.75 and items:
                items[-1]["E"].append((pg["page"], ln["conf"], t))  # marks printed alone at the right margin (older layouts)
                continue
            letters = sum(c.isalpha() for c in t)
            kind = "E" if (is_english(ln, W) and letters >= 3) else "H"
            if kind == "H" and re.fullmatch(r"[^A-Za-z0-9]*", t):
                continue
            if kind == "H":
                if prev_kind != "H":
                    items.append({"raw": t, "page": pg["page"], "y0": ln["y0"], "E": [], "section": section})
            else:
                if re.search(r"Civil Services \(Main\)|Examination, 20|SECTION", t) and not items:
                    prev_kind = kind
                    continue
                if not items:
                    items.append({"raw": "", "page": pg["page"], "y0": ln["y0"], "E": [], "section": section})
                items[-1]["E"].append((pg["page"], ln["conf"], t))
            prev_kind = kind
    if code in ("GS1", "GS2", "GS3", "GS4") and year >= 2017:
        share = sum(bool(WL_ANY.search(" ".join(x[2] for x in it["E"]))) for it in items) / max(len(items), 1)
        need_wl = share >= 0.6  # the paper prints word limits: items without one are fragments
    else:
        need_wl = False
    return assign_labels(merge_fragments(items, need_wl=need_wl, min_words=1 if code in ("AN1", "AN2", "GS4", "ESSAY") else 3), code)


def real_words(items_E) -> int:
    t = re.sub(r"[^A-Za-z ]", " ", " ".join(x[2] for x in items_E))
    return len([w for w in t.split() if len(w) >= 4 and any(c in "aeiouAEIOU" for c in w)])


def merge_fragments(items, need_wl=False, min_words=3):
    """An item whose 'English' is a few OCR specks (a Hindi tail such as 'fea 8?' that read as Latin) is not a question: it is the
    Hindi part of the NEXT English block.  Merge it forward (keeping its label); drop it if nothing follows."""
    out, carry_raw = [], None
    for i, it in enumerate(items):
        has_wl = bool(WL_ANY.search(" ".join(x[2] for x in it["E"])))
        # GS papers: every real question ends with its word limit, so an English run without one inside a Hindi paragraph
        # (e.g. '(Rule of Law)') is a fragment of the Hindi text, not a question.
        if (real_words(it["E"]) < min_words or (need_wl and not has_wl)) and not has_wl:
            nxt = items[i + 1] if i + 1 < len(items) else None
            if nxt is not None and nxt["page"] - it["page"] <= 1:
                if carry_raw is None:
                    carry_raw = it["raw"]
                continue
            carry_raw = None
            continue
        if carry_raw is not None:
            it = dict(it, raw=carry_raw)
            carry_raw = None
        out.append(it)
    return out


AN_TEMPLATE = ([(1, None, True)] + [(1, c, False) for c in "abcde"] + [(n, c, False) for n in (2, 3, 4) for c in "abc"]
               + [(5, None, True)] + [(5, c, False) for c in "abcde"] + [(n, c, False) for n in (6, 7, 8) for c in "abc"])
META: dict = {}  # per-run facts read from the paper's own instruction paragraph (e.g. 2016: "NOT MORE THAN 200 words", equal marks)
INSTR = re.compile(r"Answer[\W_]+all[\W_]+the[\W_]+(?:following[\W_]+)?questions|NOT[\W_]+MORE[\W_]+THAN", re.I)


def assign_labels(items, code=""):
    """Number items in sequence.  A Hindi label starting with Q/digit begins a new question (an optional '(a)' right after it is
    that question's first part); a label starting with '(' continues the current question as the next part.  Papers without parts
    (GS1-4, Essay) treat every item as a new question.  The OCR'd number is only a soft check."""
    has_parts = code in ("AN1", "AN2", "GS4")
    if code in ("AN1", "AN2") and len(items) == len(AN_TEMPLATE):
        # Anthropology papers have a fixed layout (Q1 and Q5: stem + 5 parts; Q2-4 and Q6-8: 3 parts), so when exactly that many
        # items were segmented, number them by position instead of trusting garbled Hindi labels.  Marks are still checked per question.
        recs = []
        for it, (qn, pt, stem) in zip(items, AN_TEMPLATE):
            recs.append({"number": str(qn), "part": pt, "section": "A" if qn <= 4 else "B", "page": it["page"], "lines": it["E"],
                         "raw_label": it["raw"][:30], "item_flags": ["numbered_by_fixed_template"], "is_stem": stem})
        return recs
    recs, q, part, prev_section = [], 0, None, None
    for it in items:
        raw = it["raw"]
        flags = []
        etext = " ".join(x[2] for x in it["E"])
        if INSTR.search(etext) and not WORDS_PAREN.search(etext):
            m = re.search(r"NOT[\W_]+MORE[\W_]+THAN[\W_]+(\d{2,4})[\W_]+words", etext, re.I)
            META.update({"instruction_word_limit": int(m.group(1)) if m else None, "equal_marks": bool(re.search(r"equal[\W_]+marks", etext, re.I)),
                         "instruction_page": it["page"]})
            continue  # paper-level instruction paragraph, not a question
        if not it["E"] and not re.match(r"^\W{0,2}(Q|\d|\()", raw):
            continue  # stray non-English heading fragment (e.g. a section banner), not a question item
        m = re.match(r"^\W{0,2}(?:Q\s*)?(\d{1,2}|[lI|])\s*[.,)]?\s*(\(\s*[a-h]?\s*\))?", raw)
        starts_q = bool(re.match(r"^\W{0,2}Q", raw)) or bool(re.match(r"^\W{0,2}\d{1,2}\s*[.,)]", raw))
        if not has_parts:
            starts_q = True
        if has_parts and it.get("section") != prev_section and recs:
            starts_q = True  # a new SECTION always opens with a new question
        prev_section = it.get("section")
        if starts_q or q == 0:
            ocr_n = m.group(1) if m else None
            q, part = q + 1, None
            if ocr_n and ocr_n.isdigit() and int(ocr_n) != q:
                flags.append(f"number_sequence_break:ocr_{ocr_n}_expected_{q}")
            if has_parts and re.match(r"^\W{0,2}Q\s*\w{1,2}\s*[.,)]?\s*\(", raw):
                part = "a"  # 'Q2. (a) ...' : label and first part share the line
        else:
            part = chr(ord(part) + 1) if part else "a"
            lab = re.match(r"^\W{0,3}\(\s*([a-h])", raw)
            if lab and lab.group(1) != part:
                flags.append(f"part_label_conflict:ocr_{lab.group(1)}_assigned_{part}")
        if not it["E"]:
            flags.append("no_english_text")
        recs.append({"number": str(q), "part": part, "section": it.get("section"), "page": it["page"], "lines": it["E"], "raw_label": raw[:30], "item_flags": flags})
    # Anthropology: an item that opens a question is a stem only if it carries the "10x5=50" pattern; otherwise it is part (a)
    if has_parts:
        by_num: dict[str, list] = {}
        for r in recs:
            by_num.setdefault(r["number"], []).append(r)
        for rs in by_num.values():
            first = rs[0]
            if first["part"] is not None or len(rs) < 2:
                continue
            txt = " ".join(x[2] for x in first["lines"])
            if re.search(r"[x\u00d7]\s*\d+\s*=\s*\d+", txt):
                first["is_stem"] = True
            else:
                first["part"] = "a"
                for k, r in enumerate(rs):
                    r["part"] = chr(ord("a") + k)
                    r["item_flags"] = [f for f in r["item_flags"] if not f.startswith("part_label_conflict")]
    return recs


def finish(recs, paper_id, pdf_rel, year, code):
    out = []
    for r in recs:
        lines = r["lines"]
        if not lines:
            continue
        text = " ".join(x[2] for x in lines)
        confs = [x[1] for x in lines]
        flags = list(r["item_flags"])
        fixed = WL_DIGIT_FIX.sub(lambda m: "150" + m.group(1), text)
        if fixed != text:
            flags.append("word_limit_digit_ocr_repaired")  # e.g. "I50 words" / "750 words" -> 150; text_ocr itself is unchanged
        wl_text = fixed
        if min(confs) < 85:
            flags.append("low_ocr_confidence_line")
        marks, wl = None, None
        body = text
        mt = MARKS_TAIL.search(text)
        wp = list(WORDS_PAREN.finditer(wl_text))
        if wp and len(text) - wp[-1].end() <= 8:
            # "... (150 words) 10 ©": everything after the word limit is the marks column plus OCR specks
            tail = text[wp[-1].end():]
            body = text[:wp[-1].end()].rstrip()
            dm = re.search(r"\d{1,2}(?:\.5|\u00bd)?", tail)
            marks = parse_marks(dm.group(0)) if dm else None
        elif mt:
            marks = parse_marks(mt.group(1))
            body = text[:mt.start(1)].rstrip()
        wm = WORDS.search(wl_text)
        if wm:
            wl = int(wm.group(1) or wm.group(2))
        if HI_PREFIX.match(body):
            flags.append("hindi_wordlimit_noise_prefix")
        marks_src = "read" if marks is not None else None
        if wl is None and code in ("GS1", "GS2", "GS3") and year >= 2017:
            flags.append("word_limit_not_read")  # the tail of the English paragraph (word limit / marks) was not captured: text may be cut short
        if code in ("GS1", "GS2", "GS3", "ESSAY") and wl in WORDS_TO_MARKS and isinstance(marks, (int, float)) and marks != WORDS_TO_MARKS[wl]:
            flags.append(f"marks_ocr_read_{marks}_rejected_word_limit_{wl}")
            marks, marks_src = None, None
        qid = f"{year}-M-{code}-Q{int(r['number']):02d}" + (f"-{r['part']}" if r["part"] else "")
        out.append({"qid": qid, "year": year, "paper": code, "number": r["number"], "part": r["part"],
                    "section": r.get("section"), "is_stem": bool(r.get("is_stem")), "text_ocr": text, "text_body": body,
                    "text_checked": None, "marks": marks, "marks_source": marks_src,
                    "word_limit": wl, "pdf": pdf_rel, "pdf_page": lines[0][0], "ocr_min_conf": min(confs),
                    "flags": flags, "status": "ocr_unverified"})
    if code not in ("AN1", "AN2", "GS4", "ESSAY"):  # short lettered parts / short essay topics are legitimate there
        out = [o for o in out if not is_noise(o)]
    if code == "ESSAY":
        return essay_records(out)
    apply_instruction(out, code)
    out = infer_marks(out)
    if code in ("AN1", "AN2"):
        repair_an_marks(out)
    return out


AN_PART_MARKS = (10, 15, 20)


def essay_records(out):
    """Essay paper: two sections of four topics each; the instruction paragraph is not a topic.  Topics are labelled A1-A4, B1-B4 by
    position within their section (the printed numbers are Hindi-side labels the English OCR cannot read)."""
    topics = [o for o in out if not re.fullmatch(r"\W*\w{2,6}\s+[AB]\W*", o["text_ocr"]) and not re.search(r"Write\W+(?:TWO|two)\W+[Ee]ssays?|choosing\W+(?:ONE|one)\W+topic", o["text_ocr"])]
    counters: dict = {}
    for o in topics:
        sec = o["section"] or "?"
        counters[sec] = counters.get(sec, 0) + 1
        o["number"], o["part"] = f"{sec}{counters[sec]}", None
        o["qid"] = f"{o['year']}-M-ESSAY-{sec}{counters[sec]}"
        o["marks"], o["marks_source"] = 125, "scheme_constant_2_essays_x_125"
        o["flags"] = [f for f in o["flags"] if not f.startswith(("marks_not_read", "number_sequence_break"))]
    return topics


def repair_an_marks(out):
    """Anthropology: each question is worth 50 (10x5 or 20+15+15 etc.).  A part mark outside {10,15,20} is an OCR misread; if exactly
    one part of a question is invalid/unread, derive it from the 50-mark total (flagged).  Any other mismatch is flagged, not fixed."""
    by_q: dict[str, list] = {}
    for r in out:
        if not r["is_stem"]:
            by_q.setdefault(r["number"], []).append(r)
    for rs in by_q.values():
        bad = [r for r in rs if not isinstance(r["marks"], (int, float)) or r["marks"] not in AN_PART_MARKS]
        for r in bad:
            if isinstance(r["marks"], (int, float)):
                r["flags"].append(f"marks_ocr_read_{r['marks']}_rejected_not_in_scheme")
            r["marks"], r["marks_source"] = None, None
        if len(bad) == 1:
            rest = 50 - sum(r["marks"] for r in rs if r not in bad)
            if rest in AN_PART_MARKS:
                bad[0]["marks"], bad[0]["marks_source"] = rest, "derived_from_question_total_50"
                bad[0]["flags"].append("marks_derived_from_question_total_50")
        tot = sum(r["marks"] for r in rs if isinstance(r["marks"], (int, float)))
        if tot != 50 or any(r["marks"] is None for r in rs):
            for r in rs:
                r["flags"].append(f"question_marks_sum_{tot}_not_50")


def apply_instruction(out, code):
    """2016-style papers: all questions carry equal marks (250/N) and one word limit, stated once in the instruction paragraph."""
    if code not in ("GS1", "GS2", "GS3") or not META.get("equal_marks") or not out:
        return
    n = len({r["number"] for r in out})
    for r in out:
        if r["marks"] != 250 / n:  # a stacked fraction such as 12 1/2 is read by OCR as 12, 1, 2: never trust it
            if r["marks"] is not None:
                r["flags"].append(f"marks_ocr_read_{r['marks']}_replaced_by_equal_marks")
            r["marks"], r["marks_source"] = 250 / n, "derived_from_instruction_equal_marks_250/N"
            r["flags"].append("marks_derived_equal_marks")
        if r["word_limit"] is None and META.get("instruction_word_limit"):
            r["word_limit"] = META["instruction_word_limit"]
            r["flags"].append("word_limit_from_instruction_paragraph")


def is_noise(r) -> bool:
    """Short OCR fragment with no word limit, no marks and no question-like English: page furniture, not a question."""
    t = re.sub(r"[^A-Za-z ]", " ", r["text_ocr"])
    real_words = [w for w in t.split() if len(w) >= 4 and sum(c in "aeiouAEIOU" for c in w) >= 1]
    return r["word_limit"] is None and r["marks"] is None and not r["is_stem"] and len(real_words) < 4


GS4_WORDS_TO_MARKS = {150: 10, 250: 20}
WORDS_TO_MARKS = {150: 10, 250: 15}  # GS/Essay-style papers 2017+; inference is always flagged


def infer_marks(out):
    """Fill missing marks without hiding that they were not read: stem-inherited (Anthropology 10x5=50) or word-limit inferred."""
    stems = {(r["year"], r["paper"], r["number"]): r for r in out if r["is_stem"]}
    for r in out:  # a marks value outside the scheme is an OCR misread (e.g. "1" for 10): discard and re-derive
        if r["paper"] in ("GS1", "GS2", "GS3") and r["year"] >= 2017 and isinstance(r["marks"], (int, float)) and r["marks"] not in (10, 15):
            r["flags"].append(f"marks_ocr_read_{r['marks']}_rejected_not_in_scheme")
            r["marks"], r["marks_source"] = None, None
    for r in out:
        if r["marks"] is not None or r["is_stem"]:
            continue
        st = stems.get((r["year"], r["paper"], r["number"]))
        if st and isinstance(st["marks"], dict):
            r["marks"], r["marks_source"] = st["marks"]["each"], "inherited_from_stem"
            r["flags"].append("marks_inherited_from_stem")
        elif r["paper"] == "GS4" and r["word_limit"] in GS4_WORDS_TO_MARKS and not r["is_stem"]:
            r["marks"], r["marks_source"] = GS4_WORDS_TO_MARKS[r["word_limit"]], "inferred_from_word_limit"
            r["flags"].append("marks_inferred_from_word_limit")
        elif r["paper"] in ("GS1", "GS2", "GS3") and r["word_limit"] in WORDS_TO_MARKS:
            r["marks"], r["marks_source"] = WORDS_TO_MARKS[r["word_limit"]], "inferred_from_word_limit"
            r["flags"].append("marks_inferred_from_word_limit")
        elif r["paper"] in ("GS1", "GS2", "GS3") and r["year"] >= 2017 and not r["is_stem"]:
            r["marks"], r["marks_source"] = (10 if int(r["number"]) <= 10 else 15), "inferred_from_position"
            r["flags"].append("marks_inferred_from_position_Q1-10=10_Q11-20=15")
        else:
            r["flags"].append("marks_not_read")
    return out


def marks_total(recs, code):
    """Checksum: GS papers sum to 250; each Anthropology question (stem or parts) is worth 50."""
    nums = sorted({int(r["number"]) for r in recs}, key=int)
    if code in ("AN1", "AN2"):
        res = {}
        for n in nums:
            rs = [r for r in recs if int(r["number"]) == n and not r["is_stem"]]
            res[n] = sum(r["marks"] for r in rs if isinstance(r["marks"], (int, float)))
        return res
    return sum(r["marks"] for r in recs if isinstance(r["marks"], (int, float)) and not r["is_stem"])


def validate(recs, code):
    if code == "ESSAY":
        per = {sec: sum(1 for r in recs if r["section"] == sec) for sec in ("A", "B")}
        return [f"essay topics per section {per} (expected 4 each)"] if per != {"A": 4, "B": 4} else []
    lo, hi, total = EXPECTED.get(code, (None, None, None))
    nums = sorted({int(r["number"]) for r in recs})
    problems = []
    if nums and nums != list(range(1, nums[-1] + 1)):
        problems.append(f"question numbers not consecutive: {nums}")
    if lo and not (lo <= len(nums) <= hi):
        problems.append(f"expected {lo}-{hi} questions, found {len(nums)}")
    mt = marks_total(recs, code)
    if code in ("AN1", "AN2"):
        bad = {n: v for n, v in mt.items() if v != 50}
        if bad:
            problems.append(f"per-question marks != 50: {bad}")
    elif total and mt != total:
        problems.append(f"marks sum {mt} != {total}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paper_id")
    ap.add_argument("pdf_rel")
    ap.add_argument("year", type=int)
    ap.add_argument("code")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    a = ap.parse_args(argv)
    if a.code != "ESSAY" and a.code not in EXPECTED:
        print(f"error: unknown paper code {a.code!r}", file=sys.stderr)
        return 2
    if not load_lines(a.cache, a.paper_id, "eng"):
        print(f"error: no OCR line cache for {a.paper_id} under {a.cache}; run ocr_lines.py first", file=sys.stderr)
        return 2
    recs = finish(extract(a.paper_id, a.pdf_rel, a.year, a.code, a.cache), a.paper_id, a.pdf_rel, a.year, a.code)
    if not recs:
        print(f"error: {a.paper_id}: no question records extracted; nothing written", file=sys.stderr)
        return 1
    problems = validate(recs, a.code)
    if problems:
        for r in recs:
            r["flags"].append("paper_level_validation_failed")  # numbering/marks of this paper could not be fully cross-checked
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.out.with_name(a.out.name + ".tmp")
    tmp.write_text(json.dumps({"paper_id": a.paper_id, "problems": problems, "questions": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, a.out)  # never leaves a half-written output behind
    print(f"{a.paper_id}: {len(recs)} records; problems: {problems or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
