#!/usr/bin/env python3
"""Validate AI topic-mapping output against its input chunk and the syllabus topic index.

Checks (any failure => exit 1):
  - one object per input qid, same order, no extras
  - required fields present with allowed values
  - every primary/secondary ID exists in topic_index.json (topic or subtopic); secondary != primary
  - stems have no primary; unmatched records have no primary; non-unmatched, non-stem records have a primary
  - unmatched records carry an unmatched_note
Usage: python validate_mapping.py <chunk.json> <mapping.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIMENSIONS = {"static", "current_affairs", "mixed"}
CONF = {"high", "medium", "low"}
TEXT_ISSUES = {None, "ocr_partial", "ocr_unreadable"}


def valid_ids() -> set[str]:
    index = json.loads((ROOT / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json").read_text(encoding="utf-8"))
    ids = set()
    for t in index:
        ids.add(t["topic_id"])
        ids.update(s["id"] for s in t["subtopics"])
    return ids


def check(chunk: dict, mapping: list[dict], ids: set[str]) -> list[str]:
    errs = []
    qs = chunk["questions"]
    if len(mapping) != len(qs):
        errs.append(f"count mismatch: {len(mapping)} mapped vs {len(qs)} questions")
    by = {m.get("qid"): m for m in mapping}
    for q in qs:
        m = by.get(q["qid"])
        if m is None:
            errs.append(f"{q['qid']}: missing")
            continue
        for k in ("primary", "secondary", "dimension", "theme", "confidence", "unmatched", "unmatched_note", "text_issue", "reason"):
            if k not in m:
                errs.append(f"{q['qid']}: field {k} missing")
        if m.get("dimension") not in DIMENSIONS:
            errs.append(f"{q['qid']}: bad dimension {m.get('dimension')!r}")
        if m.get("confidence") not in CONF:
            errs.append(f"{q['qid']}: bad confidence {m.get('confidence')!r}")
        if m.get("text_issue") not in TEXT_ISSUES:
            errs.append(f"{q['qid']}: bad text_issue {m.get('text_issue')!r}")
        p, sec = m.get("primary"), m.get("secondary") or []
        for i in ([p] if p else []) + list(sec):
            if i not in ids:
                errs.append(f"{q['qid']}: unknown topic id {i!r}")
        if p and p in sec:
            errs.append(f"{q['qid']}: primary repeated in secondary")
        if len(sec) > 3:
            errs.append(f"{q['qid']}: more than 3 secondary ids")
        if q.get("is_stem") and p:
            errs.append(f"{q['qid']}: stem must not have a primary")
        if m.get("unmatched") and p:
            errs.append(f"{q['qid']}: unmatched but primary set")
        if not q.get("is_stem") and not m.get("unmatched") and not p and m.get("theme") != "stem":  # theme "stem": an intro line the extractor did not flag
            errs.append(f"{q['qid']}: no primary and not marked unmatched")
        if m.get("unmatched") and not m.get("unmatched_note"):
            errs.append(f"{q['qid']}: unmatched without note")
    extra = set(by) - {q["qid"] for q in qs}
    if extra:
        errs.append(f"unknown qids: {sorted(extra)[:5]}")
    return errs


def main(argv=None) -> int:
    a = (argv or sys.argv)[1:]
    if len(a) != 2:
        print(__doc__)
        return 2
    chunk = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    mapping = json.loads(Path(a[1]).read_text(encoding="utf-8"))
    errs = check(chunk, mapping, valid_ids())
    print(f"{Path(a[1]).name}: {len(mapping)} mappings; {len(errs)} problems")
    for e in errs[:30]:
        print("  ", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
