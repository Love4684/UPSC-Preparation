#!/usr/bin/env python3
"""Prepare inputs for topic mapping: a compact topic list and per-group chunks of question records.

Writes into <out_dir> (working data, not committed):
    topics_compact.txt            one line per topic and subtopic: ID | title | key micro-topics   (from topic_index.json)
    chunks/<group>_<n>.json       {"group","chunk","questions":[{qid,year,paper,number,part,text,marks,flags}]}
Groups: GS1 GS2 GS3 GS4 ESSAY AN1 AN2 (Mains) and PRE_GS1 PRE_CSAT (Prelims).  Stems are included so parts keep their context.
Text used for mapping is text_checked if present, else text_normalized / text_body / text_ocr (OCR may be noisy).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def compact_topics(index: list[dict]) -> str:
    out = []
    for t in index:
        if t["topic_id"].startswith("EX-"):
            continue  # exam-rule information topics: not question topics
        out.append(f"{t['topic_id']} | {t['title']} | paper={t['paper']} | Prelims={t['prelims']} Mains={t['mains']}")
        for s in t["subtopics"]:
            micro = "; ".join(s["microtopics"][:5])
            out.append(f"  {s['id']} | {s['title']} | {micro}")
    return "\n".join(out)


GROUP_TOPICS = {  # group -> (prefixes shown in full with micro-topics, prefixes shown with subtopic titles only)
    "GS1": (("G1-",), ("G2-", "G3-", "P1-")), "GS2": (("G2-",), ("G1-", "G3-", "P1-")), "GS3": (("G3-",), ("G1-", "G2-", "P1-")),
    "GS4": (("G4-",), ("G2-", "G1-")), "ESSAY": (("ES-",), ("G1-", "G2-", "G3-", "G4-")),
    "AN1": (("AN1-",), ("AN2-",)), "AN2": (("AN2-",), ("AN1-",)),
    "PRE_GS1": (("P1-",), ("G1-", "G2-", "G3-")), "PRE_CSAT": (("CS-", "P2-"), ()),
}


def topics_for(index: list[dict], group: str) -> str:
    """Topic list shown to the mapper: own-paper topics in full, other papers' topics with subtopic titles only."""
    full, light = GROUP_TOPICS[group]
    out = []
    for t in index:
        tid = t["topic_id"]
        if tid.startswith("EX-"):
            continue
        if tid.startswith(full):
            out.append(f"{tid} | {t['title']} | paper={t['paper']}")
            out += [f"  {s['id']} | {s['title']} | {'; '.join(s['microtopics'][:5])}" for s in t["subtopics"]]
        elif tid.startswith(light):
            out.append(f"{tid} | {t['title']} | paper={t['paper']}")
            out += [f"  {s['id']} | {s['title']}" for s in t["subtopics"]]
    return "\n".join(out)


def load_questions() -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for f in sorted((ROOT / "docs/pyq/extracted/mains").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for q in d["questions"]:
            g = q["paper"]
            groups.setdefault(g, []).append({
                "qid": q["qid"], "year": q["year"], "paper": q["paper"], "number": q["number"], "part": q["part"], "is_stem": q["is_stem"],
                "text": q.get("text_checked") or q.get("text_body") or q["text_ocr"], "marks": q["marks"], "flags": q["flags"]})
    for f in sorted((ROOT / "docs/pyq/extracted/prelims").glob("*.json")):
        if f.name.endswith(".md"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        if "questions" not in d or "validator_passed" not in d:
            continue
        for q in d["questions"]:
            g = "PRE_" + q["paper"]
            opts = " ".join(f"({k}) {v}" for k, v in q["options_normalized"].items())
            groups.setdefault(g, []).append({
                "qid": q["qid"], "year": q["year"], "paper": g, "number": q["number"], "part": None, "is_stem": False,
                "text": (q.get("text_checked") or q["text_normalized"]) + " " + opts, "marks": q["marks"], "flags": q["flags"]})
    return groups


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--chunk", type=int, default=120, help="questions per chunk")
    a = ap.parse_args(argv)
    index = json.loads((ROOT / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json").read_text(encoding="utf-8"))
    (a.out_dir / "chunks").mkdir(parents=True, exist_ok=True)
    (a.out_dir / "topics_compact.txt").write_text(compact_topics(index), encoding="utf-8")
    for g in GROUP_TOPICS:
        (a.out_dir / f"topics_{g}.txt").write_text(topics_for(index, g), encoding="utf-8")
    n = 0
    for g, qs in load_questions().items():
        qs.sort(key=lambda q: (q["year"], str(q["number"]).zfill(3), q["part"] or ""))
        for i in range(0, len(qs), a.chunk):
            (a.out_dir / "chunks" / f"{g}_{i // a.chunk + 1}.json").write_text(
                json.dumps({"group": g, "chunk": i // a.chunk + 1, "questions": qs[i:i + a.chunk]}, ensure_ascii=False, indent=0), encoding="utf-8")
            n += 1
        print(g, len(qs))
    print("chunks:", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
