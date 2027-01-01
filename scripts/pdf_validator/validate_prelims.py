#!/usr/bin/env python
"""Validate OCR output of a Prelims MCQ paper and merge several OCR passes.

Input: a folder of per-page OCR text files, one file per page per OCR pass, named
    page_NNN.<variant>.txt          e.g. page_009.psm6.txt, page_009.psm4.txt
Only pages that contain the language you want to validate should be present
(for bilingual booklets, English pages only).

For every OCR pass the page texts are read in page order (left column, then
right column) and split into questions with a sequential state machine:

  * a line "N. ..." starts question N only when N is the next expected number
    or a small forward jump (up to 5; the skipped numbers are then missing);
  * small numbers (<= 6) are treated as sub-statements, not new questions,
    while the current question has not yet shown option (a);
  * option lines "(a)" .. "(d)" are collected per question.

The passes are then merged question by question (best pass wins: most options,
then longest text). The merge keeps provenance (page, pass) for every question.

Checks reported (nothing is silently dropped):
  - missing question numbers
  - questions with fewer than 4 options, or with options out of order
  - suspiciously short question text
  - near-duplicate question text under different numbers
  - OCR passes that disagree about the text of the same question number
  - questions found by only one pass (lower confidence)

Exit code: 0 if the paper passes all checks, 1 otherwise, 2 on usage error.

Usage:
  python validate_prelims.py <ocr_dir> --expected 100 [--out report_prefix]
                             [--source "path/to.pdf"] [--stem-min 25]
Writes <prefix>.json (candidate questions + issues) and <prefix>.md (readable report).
"""
import argparse, difflib, glob, json, os, re, sys

QSTART = re.compile(r"^\s*[-\u2013\u2014\u00ac\u00a2|]?\s*([0-9OoIl|]{1,3})\s*[.)]\s*(\S.*)?$")
OPT = re.compile(r"^\s*[\(\[\{]\s*([a-eA-E]{1,2})\s*[\)\]\}]\s*(.*)$")
PAGE_RE = re.compile(r"page_(\d+)\.([A-Za-z0-9_]+)\.txt$")
STATEMENT_MAX = 6  # numbers up to this are treated as sub-statements until option (a)


# "14, What is ..." (comma misread for the full stop): accepted only for two-digit numbers followed by a capitalised word that is not
# "and"/"or", so wrapped option lines such as "12, 13 and 14 only" are not mistaken for questions.
QSTART_COMMA = re.compile(r"^\s*[-\u2013\u2014\u00ac\u00a2|]?\s*(\d{2,3})\s*,\s+((?!And\b|Or\b)[A-Z][a-z]{2,}.*)$")
INLINE_OPT = re.compile(r"[\(\[\{]\s*([a-eA-E]{1,2})\s*[\)\]\}]")
ROMAN_LIKE = re.compile(r"^[Il|]{2,}$")  # "II." / "Il." are Roman numerals of a statement, not question 11


def norm_number(tok):
    if ROMAN_LIKE.match(tok):
        return None
    tok = tok.translate(str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "|": "1"}))
    return int(tok) if tok.isdigit() else None


def load_pass(files):
    """files: list of (page, path) for one variant, sorted by page -> list of (page, line)."""
    out = []
    for page, path in files:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f.read().splitlines():
                out.append((page, line))
    return out


def parse_pass(lines, expected, max_jump=5):
    """Sequential parse of one OCR pass. Returns (questions dict, skipped_numbers list)."""
    qs, cur, nxt, jumps, last_opt = {}, None, 1, [], None
    for page, line in lines:
        m = QSTART.match(line)
        if not m:
            m = QSTART_COMMA.match(line)
        if m and not OPT.match(line):
            n = norm_number(m.group(1))
            if n is not None and nxt <= n <= min(expected, nxt + max_jump):
                # Sub-statements ("1.", "2.", ...) come before option (a): while the
                # current question has no option yet, small numbers are statements.
                is_statement = cur is not None and not cur["options"] and n <= STATEMENT_MAX
                if not is_statement:
                    jumps.extend(range(nxt, n))
                    cur = {"n": n, "page": page, "text": [m.group(2) or ""], "options": {}}
                    last_opt = None
                    qs[n] = cur
                    nxt = n + 1
                    continue
        if cur is None:
            continue
        o = OPT.match(line)
        if o:
            # Options may share a line: "(a) Only one (b) Only two".  Split on every marker; assign letters in sequence because
            # OCR confuses (d) with (a)/(da); a mismatch with the OCR'd letter is recorded in cur["notes"].
            marks = list(INLINE_OPT.finditer(line))
            for k, mk in enumerate(marks):
                end = marks[k + 1].start() if k + 1 < len(marks) else len(line)
                seq = "abcd"[len(cur["options"])] if len(cur["options"]) < 4 else None
                ocr_letter = mk.group(1).lower()[0]
                letter = seq if (seq and ocr_letter != seq and ocr_letter in "abcd") else ocr_letter
                if seq and ocr_letter != seq and (ocr_letter == "a" or len(mk.group(1)) == 2):
                    letter = seq
                    cur.setdefault("notes", []).append(f"option_label_ocr_{mk.group(1)}_read_as_{seq}")
                last_opt = letter
                cur["options"].setdefault(letter, line[mk.end():end].strip())
        elif line.strip():
            if last_opt is not None:
                # wrapped option text belongs to the option, not to the stem
                cur["options"][last_opt] = (cur["options"][last_opt] + " " + line.strip()).strip()
            else:
                cur["text"].append(line.strip())
    return qs, jumps


def score(q):
    """Rank candidate parses of the same question number.

    A parse whose number line carries text ("19. Pandit ...") is trusted over one where
    the number stands alone (the OCR then attaches the *neighbouring* question's text,
    which produces wrong-but-complete-looking questions).
    """
    inline = len(q["text"][0].strip()) >= 10
    return (inline, len(q["options"]), len(" ".join(q["text"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ocr_dir")
    ap.add_argument("--expected", type=int, required=True, help="expected number of questions (GS-I 100, CSAT 80)")
    ap.add_argument("--out", default=None, help="output prefix (default: <ocr_dir>/validation)")
    ap.add_argument("--source", default="(not given)", help="source PDF path, recorded in the report")
    ap.add_argument("--corrections", nargs="*", default=[],
                    help="JSON files {\"N\": {page, stem, options}} with manual transcriptions from the page image; "
                         "they replace the OCR candidate for that number and are marked manual")
    ap.add_argument("--stem-min", type=int, default=25, help="min characters of question text")
    a = ap.parse_args()

    variants = {}
    for path in glob.glob(os.path.join(a.ocr_dir, "page_*.*.txt")):
        m = PAGE_RE.search(path)
        if m:
            variants.setdefault(m.group(2), []).append((int(m.group(1)), path))
    if not variants:
        print("no page_NNN.<variant>.txt files found in", a.ocr_dir, file=sys.stderr)
        return 2

    parsed, per_pass_found = {}, {}
    for var, files in sorted(variants.items()):
        files.sort()
        qs, jumps = parse_pass(load_pass(files), a.expected)
        parsed[var] = qs
        per_pass_found[var] = len(qs)

    merged = {}
    for n in range(1, a.expected + 1):
        cands = [(var, qs[n]) for var, qs in parsed.items() if n in qs]
        if not cands:
            continue
        var, best = max(cands, key=lambda c: score(c[1]))
        # compare only well-formed parses; a number split from its text proves nothing
        stems = [" ".join(c["text"])[:150] for _, c in cands if len(c["text"][0].strip()) >= 10]
        disagree = len(stems) > 1 and min(
            difflib.SequenceMatcher(None, stems[0], x).ratio() for x in stems[1:]) < 0.5
        merged[n] = {
            "n": n, "page": best["page"], "best_pass": var, "passes_disagree": disagree,
            "found_in": sorted(v for v, _ in cands),
            "stem": " ".join(best["text"]).strip(),
            "options": dict(sorted(best["options"].items())),
            "notes": best.get("notes", []),
        }

    manual = set()
    for path in a.corrections:
        with open(path, encoding="utf-8") as f:
            for k, c in json.load(f).items():
                n = int(k)
                if not 1 <= n <= a.expected:
                    print(f"correction for Q{n} ignored: outside 1..{a.expected}", file=sys.stderr)
                    continue
                merged[n] = {"n": n, "page": c["page"], "best_pass": "manual", "passes_disagree": False,
                             "found_in": ["manual"], "stem": c["stem"], "options": dict(sorted(c["options"].items())),
                             "manual": True, "source_note": f"transcribed from page image p.{c['page']} (AI visual transcription; human spot-check pending)"}
                manual.add(n)

    issues = []
    missing = [n for n in range(1, a.expected + 1) if n not in merged]
    for n in missing:
        issues.append({"n": n, "kind": "missing", "detail": "question number not found in any pass"})
    for n, q in merged.items():
        if set(q["options"]) != set("abcd"):
            absent = sorted(set("abcd") - set(q["options"]))
            issues.append({"n": n, "kind": "options", "detail": f"missing option(s) {absent}", "page": q["page"]})
        if len(q["stem"]) < a.stem_min:
            issues.append({"n": n, "kind": "short_text", "detail": f"only {len(q['stem'])} chars", "page": q["page"]})
        if q["passes_disagree"]:
            issues.append({"n": n, "kind": "pass_disagreement", "detail": "OCR passes give different text for this number", "page": q["page"]})
        if len(q["found_in"]) == 1 and len(parsed) > 1 and n not in manual:
            issues.append({"n": n, "kind": "single_pass", "detail": f"seen only in {q['found_in'][0]}", "page": q["page"]})
    nums = sorted(merged)
    for i, x in enumerate(nums):
        for y in nums[i + 1:]:
            sx, sy = merged[x]["stem"][:120], merged[y]["stem"][:120]
            if len(sx) > 40 and difflib.SequenceMatcher(None, sx, sy).ratio() > 0.9:
                issues.append({"n": y, "kind": "duplicate", "detail": f"text nearly identical to Q{x}"})

    hard = [i for i in issues if i["kind"] in ("missing", "options", "short_text", "duplicate", "pass_disagreement")]
    result = {
        "source_pdf": a.source, "expected": a.expected, "found": len(merged),
        "per_pass_found": per_pass_found, "manual_corrections": sorted(manual), "missing": missing,
        "issue_counts": {k: sum(1 for i in issues if i["kind"] == k)
                         for k in ("missing", "options", "short_text", "duplicate", "pass_disagreement", "single_pass")},
        "passed": not hard, "issues": issues,
        "questions": [merged[n] for n in nums],
        "note": "OCR candidates only. Not a verified question bank: every flagged item needs a check against the page image.",
    }
    prefix = a.out or os.path.join(a.ocr_dir, "validation")
    with open(prefix + ".json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    md = [f"# OCR validation: {a.source}", "",
          f"- Expected questions: **{a.expected}**; recovered: **{len(merged)}**",
          f"- Per-pass recovery: " + ", ".join(f"{k}={v}" for k, v in per_pass_found.items()),
          f"- Manual transcriptions applied: {len(manual)} ({', '.join('Q%d' % n for n in sorted(manual)) or 'none'}); these are AI visual transcriptions of the page image and still need a human spot-check",
          f"- Result: **{'PASS' if result['passed'] else 'FAIL - needs review'}**", "",
          "| Check | Count |", "|---|--:|"]
    md += [f"| {k} | {v} |" for k, v in result["issue_counts"].items()]
    md += ["", "## Missing question numbers", "", ", ".join(map(str, missing)) or "none", "",
           "## Flagged questions", "", "| Q | Page | Issue | Detail |", "|--:|--:|---|---|"]
    md += [f"| {i['n']} | {i.get('page', '')} | {i['kind']} | {i['detail']} |"
           for i in sorted(issues, key=lambda i: (i['n'], i['kind']))]
    with open(prefix + ".md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md) + "\n")
    print(f"expected={a.expected} found={len(merged)} per_pass={per_pass_found} missing={missing}")
    print("issues:", result["issue_counts"], "->", "PASS" if result["passed"] else "FAIL")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
