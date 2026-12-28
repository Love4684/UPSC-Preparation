#!/usr/bin/env python3
"""Regenerate Syllabus/Syllabus_Coverage_Matrix.md and Detailed_Topic_Wise_Syllabus/topic_index.json.

Run from the repository root:  python scripts/syllabus_tools/build_matrix.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from syllabus_lib import build_matrix, load_all_topics, load_official  # noqa: E402

ROOT = Path(__file__).resolve().parents[2] / "Syllabus"


def main():
    topics = load_all_topics(ROOT / "Detailed_Topic_Wise_Syllabus")
    official = load_official(ROOT / "Official_Syllabus")
    (ROOT / "Syllabus_Coverage_Matrix.md").write_text(build_matrix(official, topics), encoding="utf-8")
    index = [{"topic_id": t.id, "title": t.title, "clause": t.clause, "paper": t.paper, "prelims": t.prelims,
              "mains": t.mains, "status": t.status, "file": t.file,
              "subtopics": [{"id": s.id, "title": s.title, "microtopics": s.micro} for s in t.subtopics]} for t in topics]
    (ROOT / "Detailed_Topic_Wise_Syllabus" / "topic_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"matrix written: {len(topics)} topics, {sum(len(t.subtopics) for t in topics)} subtopics, "
          f"{sum(len(s.micro) for t in topics for s in t.subtopics)} microtopics")


if __name__ == "__main__":
    main()
