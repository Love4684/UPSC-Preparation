#!/usr/bin/env python3
"""Clause-level comparison of two extractions of the official UPSC syllabus (e.g. the 2026 notice and the 2027 notice).

  python scripts/syllabus_tools/extract_official.py --pdf <2027-notice.pdf> --out <new-dir>      # same extractor, new notice
  python scripts/syllabus_tools/compare_notices.py Syllabus/Official_Syllabus/official_clauses.json <new-dir>/official_clauses.json [--out report.md]

The report lists, clause by clause, what was added, removed or changed (changed = the normalised wording differs; whitespace and bullet
characters are ignored).  Nothing is applied automatically: the official files are replaced only after a human reads this report.
Exit codes: 0 no difference; 1 differences found (the report is the output); 2 unreadable or invalid input.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\uf0b7", " ")).strip()


def load(path: Path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d, dict) or "clauses" not in d:
        raise ValueError(f"{path}: not an official_clauses.json document")
    ids = [c["id"] for c in d["clauses"]]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate clause ids")
    return d


def compare(old: dict, new: dict) -> dict:
    o = {c["id"]: c for c in old["clauses"]}
    n = {c["id"]: c for c in new["clauses"]}
    added = sorted(set(n) - set(o))
    removed = sorted(set(o) - set(n))
    changed = []
    for cid in sorted(set(o) & set(n)):
        a, b = normalise(o[cid]["text"]), normalise(n[cid]["text"])
        if a != b:
            words_a, words_b = a.split(), b.split()
            sm = difflib.SequenceMatcher(None, words_a, words_b)
            edits = [(tag, " ".join(words_a[i1:i2]), " ".join(words_b[j1:j2])) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]
            changed.append({"id": cid, "paper": o[cid].get("paper"), "edits": edits})
    return {"old_notice": old.get("notice"), "new_notice": new.get("notice"), "old_count": len(o), "new_count": len(n),
            "added": [{"id": i, "paper": n[i].get("paper"), "text": normalise(n[i]["text"])} for i in added],
            "removed": [{"id": i, "paper": o[i].get("paper"), "text": normalise(o[i]["text"])} for i in removed], "changed": changed}


def render(r: dict) -> str:
    L = ["# Official syllabus comparison", "", f"- Old: {r['old_notice']} ({r['old_count']} clauses)", f"- New: {r['new_notice']} ({r['new_count']} clauses)",
         f"- Added: {len(r['added'])}; removed: {len(r['removed'])}; changed wording: {len(r['changed'])}", ""]
    for title, key in (("Added clauses", "added"), ("Removed clauses", "removed")):
        L += [f"## {title}", ""] + ([f"- `{x['id']}` ({x['paper']}): {x['text'][:300]}" for x in r[key]] or ["None."]) + [""]
    L += ["## Changed wording", ""]
    for c in r["changed"] or []:
        L.append(f"### `{c['id']}` ({c['paper']})")
        for tag, a, b in c["edits"]:
            L.append(f"- {tag}: `{a}` -> `{b}`")
        L.append("")
    if not r["changed"]:
        L.append("None.")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        r = compare(load(a.old), load(a.new))
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    text = render(r)
    if a.out:
        a.out.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text)
    return 1 if (r["added"] or r["removed"] or r["changed"]) else 0


if __name__ == "__main__":
    sys.exit(main())
