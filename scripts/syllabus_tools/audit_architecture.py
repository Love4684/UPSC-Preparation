#!/usr/bin/env python3
"""Re-audit the syllabus architecture (Syllabus/) and write a quality report.

Checks (all mechanical; findings are *candidates* for human judgement, not verdicts):
  A  size profile per topic file
  B  possibly over-broad topics (many subtopics / microtopics)
  C  weakly structured topics/subtopics (single subtopic, <=1 microtopic, generic microtopics)
  D  duplicate or near-duplicate topic and subtopic titles
  E  official-phrase coverage: phrases of each official clause whose content words do not appear
     in the topics mapped to that clause (possible omissions)
  F  relevance sanity (e.g. a Mains-paper topic rated Mains: None)

Usage (repo root):  python scripts/syllabus_tools/audit_architecture.py [--out docs/pyq/quality_reports]
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from syllabus_lib import load_all_topics, load_official  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SYL = ROOT / "Syllabus"

STOP = set("""a an the of and or in on for to with by from as at is are be their its it this that these those such
including include etc other various important key major related relating relation issues issue aspects aspect role
india indian their them they his her not no only also may can will would should among between within up down
""".split())
GENERIC_MICRO = {"scope", "features", "meaning", "examples", "issues", "concepts", "definition", "importance", "types", "analysis"}


def stem(w: str) -> str:
    w = w.lower().replace("iz", "is").replace("neighbor", "neighbour")
    for suf in ("isations", "isation", "ations", "ation", "ings", "ing", "ies", "ness", "ment", "ments", "ally", "ity", "es", "s", "ed", "al", "ic"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def content_words(s: str) -> set[str]:
    s = s.replace("\u2019", "").replace("'", "").replace("-", " ")
    return {stem(w) for w in re.findall(r"[A-Za-z]+", s) if w.lower() not in STOP and len(w) > 2}


def phrases(text: str) -> list[str]:
    t = re.sub(r"^\d+(\.\d+)?\.?\s+", "", text.replace("\n", " "))
    parts = re.split(r"[;:—]|\.\s|,\s|\sand\s|\s/\s|\(|\)", t)
    out = []
    for p in parts:
        p = p.strip(" -.,")
        if len(content_words(p)) >= 2:
            out.append(p)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs/pyq/quality_reports")
    a = ap.parse_args(argv)
    topics = load_all_topics(SYL / "Detailed_Topic_Wise_Syllabus")
    official = load_official(SYL / "Official_Syllabus")
    clauses = {c["id"]: c for c in official["clauses"]}
    by_clause = defaultdict(list)
    for t in topics:
        by_clause[t.clause].append(t)

    prof = defaultdict(lambda: [0, 0, 0])
    for t in topics:
        p = prof[t.file]
        p[0] += 1
        p[1] += len(t.subtopics)
        p[2] += sum(len(s.micro) for s in t.subtopics)

    broad = [(t.id, len(t.subtopics), sum(len(s.micro) for s in t.subtopics)) for t in topics
             if not t.id.startswith("EX-") and (len(t.subtopics) >= 7 or sum(len(s.micro) for s in t.subtopics) >= 30)]
    single = [t.id for t in topics if len(t.subtopics) == 1 and not t.id.startswith(("EX-", "ES-INT", "G4-PRE", "G4-OVR", "G1-OVR", "G2-OVR", "G3-OVR"))]
    thin_sub = [s.id for t in topics if not t.id.startswith("EX-") for s in t.subtopics if len(s.micro) <= 1]
    generic_sub = []
    for t in topics:
        for s in t.subtopics:
            if s.micro and all(content_words(m) <= content_words(s.title) or m.lower() in GENERIC_MICRO for m in s.micro):
                generic_sub.append(s.id)

    dup_topics = []
    for i, x in enumerate(topics):
        for y in topics[i + 1:]:
            r = difflib.SequenceMatcher(None, x.title.lower(), y.title.lower()).ratio()
            if r >= 0.8:
                dup_topics.append((x.id, y.id, round(r, 2), "same paper" if x.file == y.file else "cross-paper (may be intended)"))
    sub_titles = defaultdict(list)
    for t in topics:
        for s in t.subtopics:
            sub_titles[(t.file, s.title.lower())].append(s.id)
    dup_sub = [v for v in sub_titles.values() if len(v) > 1]

    missing = {}
    for cid, c in clauses.items():
        if c["kind"] in ("block", "intro", "note", "heading") or cid in ("OFF-QUAL-AIM", "OFF-QUAL-PAT", "OFF-ESS-01") or cid not in by_clause:
            continue
        pool = set()
        for t in by_clause[cid]:
            pool |= content_words(" ".join([t.title, t.fields.get("Static", ""), t.fields.get("Concepts", "")]
                                           + [s.title + " " + " ".join(s.micro) for s in t.subtopics]))
        gaps = []
        for ph in phrases(c["text"]):
            cw = content_words(ph)
            if cw and len(cw & pool) / len(cw) < 0.6:
                gaps.append(ph)
        if gaps:
            missing[cid] = gaps

    rel = [t.id for t in topics if t.file.startswith(("05_", "06_", "07_", "08_", "09_", "10_")) and t.mains == "None"]
    rel += [t.id for t in topics if t.file.startswith("01_") and t.prelims == "None"]

    # --- write report
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    L = ["# Syllabus Architecture Audit", "",
         "> Generated by `scripts/syllabus_tools/audit_architecture.py` from `Syllabus/`. Every finding is a **mechanical candidate** for human review - "
         "lexical matching cannot judge meaning, so a phrase listed as 'not found' may be covered under different words, and a clean result is not proof of completeness.", "",
         f"Scope: {len(topics)} topics, {sum(len(t.subtopics) for t in topics)} subtopics, {len(official['clauses'])} official clauses "
         f"({official['notice']}).", "",
         "## A. Size profile", "", "| File | Topics | Subtopics | Microtopics |", "|---|--:|--:|--:|"]
    for f, (x, y, z) in sorted(prof.items()):
        L.append(f"| {f} | {x} | {y} | {z} |")
    L += ["", "## B. Possibly over-broad topics (>=7 subtopics or >=30 microtopics)", ""]
    L += [f"- `{i}`: {s} subtopics, {m} microtopics" for i, s, m in broad] or ["- none"]
    L += ["", "## C. Weak structure", "",
          f"- Topics with a single subtopic (excluding overview/info topics): {len(single)} - " + ", ".join(f"`{x}`" for x in single),
          f"- Subtopics with <=1 microtopic: {len(thin_sub)} - " + ", ".join(f"`{x}`" for x in thin_sub),
          f"- Subtopics whose microtopics only repeat the title or are generic words: {len(generic_sub)} - " + ", ".join(f"`{x}`" for x in generic_sub), ""]
    L += ["## D. Duplicate or near-duplicate titles", "", "Topic titles with similarity >= 0.8:", ""]
    L += [f"- `{x}` ~ `{y}` ({r}; {k})" for x, y, r, k in dup_topics] or ["- none"]
    L += ["", "Duplicate subtopic titles inside one file:", ""]
    L += [f"- {', '.join('`'+i+'`' for i in v)}" for v in dup_sub] or ["- none"]
    L += ["", "## E. Official phrases with weak lexical coverage (possible omissions)", "",
          "A phrase is listed when fewer than 60% of its content words occur anywhere in the topics mapped to its clause.", ""]
    for cid, gaps in missing.items():
        L.append(f"- `{cid}`: " + " | ".join(f"\"{g}\"" for g in gaps))
    if not missing:
        L.append("- none")
    L += ["", "## F. Relevance sanity", ""]
    L += [f"- `{x}`: rating `None` in a stage the paper belongs to" for x in rel] or ["- none"]
    (out / "syllabus_architecture_audit.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "syllabus_architecture_audit.json").write_text(json.dumps(
        {"broad": broad, "single_subtopic": single, "thin_subtopics": thin_sub, "generic_subtopics": generic_sub,
         "dup_topics": dup_topics, "dup_subtopics": dup_sub, "phrase_gaps": missing, "relevance": rel}, indent=1), encoding="utf-8")
    print(f"broad={len(broad)} single={len(single)} thin={len(thin_sub)} generic={len(generic_sub)} dup_topics={len(dup_topics)} "
          f"dup_sub={len(dup_sub)} clauses_with_gaps={len(missing)} phrase_gaps={sum(len(v) for v in missing.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
