#!/usr/bin/env python
"""Conservative clean-up of OCR'd Prelims questions, with a full change log.

Reads the OCR pass files (same input as validate_prelims.py) plus its validation.json,
and writes <prefix>.json / <prefix>.md with, for every non-manual question:
  raw text, cleaned text, the list of rules that changed it, and an 'uncertain' flag
  with reasons whenever the clean-up could not settle the text by itself.

Rules (only mechanical OCR artefacts; wording is never rephrased):
  R1  drop booklet footers/set codes:  TDMN-A-ASO, "(9-A)", trailing "A)" / "A}"
  R2  drop drawing/rule noise: lines of dashes or box characters, stray "|" and "_"
  R3  statement numbers: "1;" "L." "l." "I." at the start of a numbered statement -> "1."
  R4  glued answer codes: "2and" -> "2 and", "3only" -> "3 only", "land" / "I and" -> "1 and"
  R5  collapse whitespace
  R7  text that ran on into the next question (marker 'N+1. Which ...') is cut off
  R6  answer code that cites a non-existent statement is replaced by the version another
      OCR pass read validly (majority vote)
Uncertainty checks (never auto-fixed, flagged for an image check):
  U1  answer-code option names a statement number that does not exist in the stem
  U2  digit glyph that OCR commonly confuses (8, 0) inside an answer code
  U3  OCR passes still disagree about the cleaned text of the question
  U4  leftover non-text symbols or tokens mixing letters and digits

Usage: python clean_prelims.py <ocr_dir> --expected 100 [--corrections f.json ...] [--out prefix]
"""
import argparse, difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_prelims as vp

FOOTER = re.compile(r"\bTDMN-?A?-?ASO\b|\(\s*\d{1,2}\s*[-–—]\s*A\s*\)|\s[A}]\)\s*$")
NOISE_LINE = re.compile(r"^[\s\-–—_=~E|.]{6,}$")
GLUED = re.compile(r"(?<![\w.])(\d)(and|only)\b")
ONE_AND = re.compile(r"(?<![\w.])[lI|]\s?and\b")
ONE_ONLY = re.compile(r"(?<![\w.])[lI|]only\b")
STMT_NUM = re.compile(r"^\s*[lLI|]\s*[.;,]\s+(?=\S)", re.M)
STMT_SEMI = re.compile(r"^(\s*\d)[;,]\s+(?=[A-Z])", re.M)
CODE_OPT = re.compile(r"^[\d\s,]*(?:and|only)\b[\d\s,and]*(?:only)?$|^\d(?:\s*(?:,|and)\s*\d)*(?:\s*only)?$|^(?:Both \d and \d|Neither \d nor \d)$")
SYMBOL = re.compile(r"[|_~{}\\*]|[—–]{2,}")


def clean_text(t, log):
    orig = t
    def sub(rule, pat, rep, s, flags=0):
        n = re.subn(pat, rep, s, flags=flags)
        if n[1]:
            log.append(rule)
        return n[0]
    t = sub("R1", FOOTER, " ", t)
    t = "\n".join(l for l in t.split("\n") if not NOISE_LINE.match(l)) if "\n" in t else t
    t = sub("R2", r"(?<=\s)[|_]+(?=\s)|^[|_]+\s*|\s*[|_]+$", "", t, re.M)
    t = sub("R2", r"(?<=[A-Za-z])\|(?=[A-Za-z])|\|(?=[A-Za-z])|(?<=[A-Za-z])\|", " ", t)
    t = sub("R3", STMT_NUM, "1. ", t)
    t = sub("R3", STMT_SEMI, r"\1. ", t)
    t = sub("R4", r"(?<![\w.])[lI|]and\s?(?=\d)", "1 and ", t)
    t = sub("R4", r"(?<![\w.])(\d)and(?=\d)", r"\1 and ", t)
    t = sub("R4", GLUED, r"\1 \2", t)
    t = sub("R4", ONE_AND, "1 and", t)
    t = sub("R4", ONE_ONLY, "1 only", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t).strip()
    if t != orig and "R5" not in log:
        pass
    return t


def truncate_next_question(t, n, log):
    """Cut text that has run on into the following question (R7). Returns (text, was_cut)."""
    for m in re.finditer(r"(?<=\s)(\d{1,3})\s*[.,;:]?\s+(?=(?:Which|Consider|With|In|The|Identify|Match|Among|Under|Ships|What|How|Select|Choose|Examine)\b)", t):
        if int(m.group(1)) in (n + 1, n + 2, n + 3) and m.start() > 3:
            log.append("R7")
            return t[:m.start()].rstrip(), True
    return t, False


def n_statements(stem):
    nums = [int(x) for x in re.findall(r"(?:^|\n|\s)(\d)\s*[.]\s+[A-Z(‘'\"]", stem)]
    return max(nums) if nums else 0


def code_digits(opt):
    return [int(x) for x in re.findall(r"\d", opt)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ocr_dir"); ap.add_argument("--expected", type=int, required=True)
    ap.add_argument("--corrections", nargs="*", default=[]); ap.add_argument("--out", default=None)
    a = ap.parse_args()
    prefix = a.out or os.path.join(a.ocr_dir, "cleaned")
    val = json.load(open(os.path.join(a.ocr_dir, "validation.json"), encoding="utf-8"))
    manual = set()
    for p in a.corrections:
        manual |= {int(k) for k in json.load(open(p, encoding="utf-8"))}

    # per-pass parses for cross-checking
    import glob
    variants = {}
    for path in glob.glob(os.path.join(a.ocr_dir, "page_*.*.txt")):
        m = vp.PAGE_RE.search(path)
        if m:
            variants.setdefault(m.group(2), []).append((int(m.group(1)), path))
    passes = {v: vp.parse_pass(vp.load_pass(sorted(f)), a.expected)[0] for v, f in variants.items()}

    out, changed, uncertain_n = [], 0, 0
    for q in val["questions"]:
        n = q["n"]
        if n in manual or q.get("manual"):
            out.append({**q, "status": "manual", "uncertain": []}); continue
        log, unc = [], []
        stem = clean_text(q["stem"], log)
        opts = {k: clean_text(v, log) for k, v in q["options"].items()}
        cut = False
        stem, c1 = truncate_next_question(stem, n, log)
        for k in list(opts):
            opts[k], c2 = truncate_next_question(opts[k], n, log)
            cut = cut or c2
        if c1 or cut:
            unc0 = [f"U5 text ran into the next question and was cut ({'stem' if c1 else 'option'}); check nothing was lost"]
        else:
            unc0 = []
        ns = n_statements(stem)
        # vote across passes for answer-code options that cite a non-existent statement
        for k, v in list(opts.items()):
            if CODE_OPT.match(v) and ns and any(d > ns for d in code_digits(v)):
                votes = {}
                for var, qs in passes.items():
                    c = qs.get(n)
                    if c and k in c["options"]:
                        cv = clean_text(c["options"][k], [])
                        if CODE_OPT.match(cv) and all(d <= ns for d in code_digits(cv)):
                            votes[cv] = votes.get(cv, 0) + 1
                if votes:
                    best = max(votes, key=votes.get)
                    log.append("R6"); opts[k] = best
        for k, v in opts.items():
            if re.search(r"\d", v) and CODE_OPT.match(v):
                ds = code_digits(v)
                if ns and any(d > ns for d in ds):
                    unc.append(f"U1 option ({k}) '{v}' cites a statement beyond {ns}")
                if re.search(r"(?<![\d.])[80](?![\d.])", v):
                    unc.append(f"U2 option ({k}) '{v}' contains 8/0, a common OCR confusion")
        unc.extend(unc0)
        for k, v in opts.items():  # U6: an option that looks like a question stem has swallowed the next question
            if len(v) > 220 or re.search(r"Select the answer|Consider the following|Which of the following|statements? given above", v):
                unc.append(f"U6 option ({k}) looks contaminated by neighbouring text ({len(v)} chars)")
        if re.search(r"Select the answer.*Select the answer", stem, re.S):
            unc.append("U6 stem contains two 'Select the answer' blocks")
        # U3: cross-pass agreement on the cleaned text
        texts = []
        for var, qs in passes.items():
            c = qs.get(n)
            if c and len(c["text"][0].strip()) >= 10:
                t = clean_text(" ".join(c["text"]), [])
                texts.append((var, re.sub(r"\s+", " ", t)))
        base = re.sub(r"\s+", " ", stem)
        for var, t in texts:
            if difflib.SequenceMatcher(None, base[:200], t[:200]).ratio() < 0.97:
                unc.append(f"U3 pass {var} reads the stem differently")
                break
        for part in [stem] + list(opts.values()):
            if SYMBOL.search(part) or re.search(r"\b[A-Za-z]+\d+[A-Za-z]*\b|\b\d+[A-Za-z]{2,}\b", part.replace("1st", "").replace("31st", "")):
                unc.append("U4 leftover symbol or letter/digit mix: " + (SYMBOL.search(part) or re.search(r"\b[A-Za-z]+\d+[A-Za-z]*\b|\b\d+[A-Za-z]{2,}\b", part)).group(0)[:30])
                break
        changed += bool(log)
        uncertain_n += bool(unc)
        out.append({"n": n, "page": q["page"], "raw_stem": q["stem"], "raw_options": q["options"],
                    "stem": stem, "options": opts, "rules_applied": sorted(set(log)),
                    "uncertain": unc, "status": "uncertain" if unc else "auto-cleaned"})
    res = {"source_pdf": val["source_pdf"], "questions": out,
           "summary": {"auto_cleaned": sum(1 for o in out if o["status"] == "auto-cleaned"),
                       "uncertain": uncertain_n, "manual": sum(1 for o in out if o["status"] == "manual"),
                       "changed_by_rules": changed}}
    json.dump(res, open(prefix + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md = [f"# Clean-up report: {val['source_pdf']}", "", f"- {res['summary']}", "",
          "| Q | Page | Status | Rules | Reasons |", "|--:|--:|---|---|---|"]
    for o in out:
        if o["status"] != "manual":
            md.append(f"| {o['n']} | {o['page']} | {o['status']} | {', '.join(o['rules_applied'])} | {'; '.join(o['uncertain'])} |")
    open(prefix + ".md", "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    print(res["summary"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
