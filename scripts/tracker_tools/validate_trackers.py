"""Validate chapter registry + progress file against the syllabus index. Exit 0 ok / 1 errors."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracker_lib as T  # noqa: E402


def main():
    f = T.validate()
    errs = [m for s, m in f if s == "ERROR"]
    for s, m in f:
        print(f"[{s}] {m}")
    rows = T.subtopic_rows()
    print(f"subtopics={len(rows)} study_units={sum(r['study_unit'] for r in rows)} "
          f"chapters={len(T.load_json(T.CHAPTERS, {'chapters': []})['chapters'])} "
          f"progress_entries={len(T.load_json(T.PROGRESS, {'entries': []})['entries'])} errors={len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
