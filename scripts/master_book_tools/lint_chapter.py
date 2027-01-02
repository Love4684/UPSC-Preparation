"""Lint Master Book chapters against their template.

Checks: front matter keys; template name; required numbered headings in order; AI-drafted banner;
status allowed; subtopic ids exist in the syllabus index; PYQ rows cite QIDs that exist in the mapping and
are not described as human-verified; no 'UPSC key'/'official answer' claims; last_verified date format;
chapter registered in Master_Book/chapters.json.

Usage: python scripts/master_book_tools/lint_chapter.py [file ...]   (default: every registered chapter)
Exit: 0 clean, 1 findings, 2 bad input.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "tracker_tools"))
import tracker_lib as T  # noqa: E402

CORE = ["Syllabus mapping", "Concept in simple Hindi", "English terminology", "Conceptual explanation",
        "Historical background", "Constitutional provisions", "Committees and commissions", "Landmark judgments",
        "Prelims facts", "Mains dimensions", "Current affairs", "Previous-year questions", "Examples and case studies",
        "Tables and diagrams", "MCQs", "Answer framework", "Active recall", "Common mistakes",
        "One-page revision summary", "Sources and last-verified date"]
ANTH = ["Syllabus mapping", "Concept in simple Hindi", "English terminology", "Core explanation",
        "Thinkers and works", "Established facts vs debated interpretations", "Critiques and contemporary relevance",
        "Ethnographic examples", "Diagrams", "Previous-year questions", "10-mark framework", "15-mark framework",
        "20-mark framework", "MCQs", "Active recall", "Common mistakes", "One-page revision summary",
        "Sources and last-verified date"]
TEMPLATES = {"core": CORE, "anthropology": ANTH}
REQUIRED_KEYS = ["chapter_id", "title", "template", "subtopic_ids", "slice", "syllabus_clause", "paper", "status",
                 "learner_reviewed", "last_verified", "verification_summary"]
BANNER = "AI-drafted chapter"
FORBIDDEN = [re.compile(p, re.I) for p in (
    r"official (upsc )?answer key", r"\bupsc (answer )?key\b", r"verified by (upsc|the learner)",
    r"human[- ]verified")]
NEGATION = re.compile(r"\b(not|no|never|nothing|without|un|exclude|excluded|false)\b", re.I)
QID = re.compile(r"\b(20\d\d-[PM]-[A-Z0-9]+-Q\d+(?:-[a-z])?)\b")


def parse_front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"')
    return fm, text[m.end():]


def parse_list(v):
    return [x.strip() for x in v.strip("[]").split(",") if x.strip()]


def known_qids():
    out = set()
    d = T.MAPPING_DIR
    if d.exists():
        for f in d.glob("*.json"):
            if f.name != "topic_coverage.json":
                out.update(r["qid"] for r in json.loads(f.read_text(encoding="utf-8")))
    return out


def lint(path: Path, study_ids=None, qids=None, registered=None):
    text = path.read_text(encoding="utf-8")
    f = []
    fm, body = parse_front_matter(text)
    if fm is None:
        return [f"{path.name}: no front matter"]
    for k in REQUIRED_KEYS:
        if k not in fm or not fm[k]:
            f.append(f"{path.name}: front matter missing {k}")
    tpl = fm.get("template")
    if tpl not in TEMPLATES:
        f.append(f"{path.name}: unknown template {tpl!r}")
    else:
        heads = re.findall(r"^## (\d+)\. (.+)$", body, re.M)
        want = TEMPLATES[tpl]
        nums = [int(n) for n, _ in heads]
        if nums != list(range(1, len(want) + 1)):
            f.append(f"{path.name}: numbered headings are {nums}, expected 1..{len(want)}")
        for i, w in enumerate(want):
            if i < len(heads) and w.lower() not in heads[i][1].lower():
                f.append(f"{path.name}: heading {i + 1} is {heads[i][1]!r}, expected to contain {w!r}")
    if fm.get("status") not in ("ai_draft", "ai_draft_in_progress"):
        f.append(f"{path.name}: status must be ai_draft or ai_draft_in_progress (learner review is recorded in Trackers/progress.json)")
    if fm.get("learner_reviewed", "").lower() != "false":
        f.append(f"{path.name}: learner_reviewed must be false in the file; record reviews in Trackers/progress.json")
    if BANNER not in text:
        f.append(f"{path.name}: missing AI-drafted banner")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", fm.get("last_verified", "")):
        f.append(f"{path.name}: last_verified must be YYYY-MM-DD")
    ids = parse_list(fm.get("subtopic_ids", ""))
    study_ids = study_ids if study_ids is not None else {r["id"] for r in T.subtopic_rows() if r["study_unit"]}
    for s in ids:
        if s not in study_ids:
            f.append(f"{path.name}: subtopic id {s} is not a study subtopic in topic_index.json")
    for pat in FORBIDDEN:
        for m in pat.finditer(body):
            line_start = body.rfind("\n", 0, m.start()) + 1
            context = body[line_start:m.end() + 40]
            if not NEGATION.search(context):
                f.append(f"{path.name}: unnegated claim near {m.group(0)!r}")
    qids = qids if qids is not None else known_qids()
    for q in sorted(set(QID.findall(body))):
        if q not in qids:
            f.append(f"{path.name}: QID {q} not found in the mapping corpus")
    if "V0" not in body and "V1" not in body:
        f.append(f"{path.name}: facts are not marked V0/V1")
    if registered is not None:
        rel = path.resolve().relative_to(REPO).as_posix()
        if rel not in registered:
            f.append(f"{path.name}: not registered in Master_Book/chapters.json")
    return f


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    reg = T.load_json(T.CHAPTERS, {"chapters": []})
    registered = {c["file"] for c in reg["chapters"]}
    files = [Path(a).resolve() for a in argv] or [REPO / c["file"] for c in reg["chapters"]]
    bad = [p for p in files if not p.is_file()]
    if bad:
        print("missing:", *bad)
        return 2
    allf = []
    study = {r["id"] for r in T.subtopic_rows() if r["study_unit"]}
    q = known_qids()
    for p in files:
        allf += lint(p, study, q, registered)
    for x in allf:
        print("[LINT]", x)
    print(f"chapters checked={len(files)} findings={len(allf)}")
    return 1 if allf else 0


if __name__ == "__main__":
    sys.exit(main())
