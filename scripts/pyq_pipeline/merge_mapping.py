#!/usr/bin/env python3
"""Join AI topic-mapping output with the extracted question records and write the committed mapping database.

Reads   <work>/chunks/*.json and <work>/out/*.json (validated with validate_mapping.py), docs/pyq/extracted/**
Writes  docs/pyq/topic_mapping/<GROUP>.json   one record per question:
          identity   qid, year, stage, paper, number, part, marks, marks_source, word_limit, section
          source     pdf, pdf_page, text_ocr, text_checked, extraction_status, extraction_flags
          mapping    primary_topic, secondary_topics, dimension, theme, confidence, unmatched, unmatched_note, text_issue, reason,
                     mapping_status = "ai_mapped_unverified"  (nothing here is human-verified)
Usage: python merge_mapping.py <work_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_mapping import check, valid_ids  # noqa: E402


def extracted_index() -> dict[str, dict]:
    idx = {}
    for f in (ROOT / "docs/pyq/extracted/mains").glob("*.json"):
        for q in json.loads(f.read_text(encoding="utf-8"))["questions"]:
            q["stage"] = "Mains"
            idx[q["qid"]] = q
    for f in (ROOT / "docs/pyq/extracted/prelims").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if "validator_passed" not in d:
            continue
        for q in d["questions"]:
            q["part"], q["is_stem"], q["section"], q["word_limit"] = None, False, None, None
            q["text_ocr"] = q["text_normalized"] + " " + " ".join(f"({k}) {v}" for k, v in q["options_normalized"].items())
            idx[q["qid"]] = q
    return idx


def main(argv=None) -> int:
    work = Path((argv or sys.argv)[1])
    ids, idx = valid_ids(), extracted_index()
    out_dir = ROOT / "docs/pyq/topic_mapping"
    out_dir.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list] = {}
    bad = 0
    for chunk_f in sorted((work / "chunks").glob("*.json")):
        map_f = work / "out" / chunk_f.name
        if not map_f.exists():
            print("no mapping yet:", chunk_f.name)
            continue
        chunk, mapping = json.loads(chunk_f.read_text(encoding="utf-8")), json.loads(map_f.read_text(encoding="utf-8"))
        errs = check(chunk, mapping, ids)
        if errs:
            bad += 1
            print(chunk_f.name, "REJECTED:", errs[:3])
            continue
        for m in mapping:
            q = idx[m["qid"]]
            groups.setdefault(chunk["group"], []).append({
                "qid": q["qid"], "year": q["year"], "stage": q["stage"], "paper": q["paper"], "number": q["number"], "part": q["part"],
                "is_stem": q["is_stem"] or m["theme"] == "stem", "section": q.get("section"), "marks": q["marks"], "marks_source": q.get("marks_source"),
                "word_limit": q.get("word_limit"), "pdf": q["pdf"], "pdf_page": q["pdf_page"], "text_ocr": q["text_ocr"],
                "text_checked": q.get("text_checked"), "extraction_status": q["status"], "extraction_flags": q["flags"],
                "primary_topic": m["primary"], "secondary_topics": m["secondary"], "dimension": m["dimension"], "theme": m["theme"],
                "confidence": m["confidence"], "unmatched": m["unmatched"], "unmatched_note": m["unmatched_note"],
                "text_issue": m["text_issue"], "reason": m["reason"], "mapping_status": "ai_mapped_unverified"})
    for g, recs in groups.items():
        (out_dir / f"{g}.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
        print(g, len(recs))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
