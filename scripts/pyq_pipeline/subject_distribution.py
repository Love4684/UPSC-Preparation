#!/usr/bin/env python3
"""Subject-wise (Prelims GS-I), Anthropology topic-wise-by-year distribution and a paper/topic consistency check.

Reads docs/pyq/topic_mapping/*.json -> docs/pyq/analysis/subject_wise_distribution.md.  `--check` exits 1 when the file is stale.
All inputs are ocr_unverified / ai_mapped_unverified; counts are descriptive, not predictive.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "docs/pyq/topic_mapping"
OUT = ROOT / "docs/pyq/analysis/subject_wise_distribution.md"
SUBJECT = {"POL": "Polity", "HIS": "History", "GEO": "Geography", "ECO": "Economy", "ENV": "Environment",
           "SCI": "Science & Technology", "CUR": "Current events"}
PAPER_PREFIX = {"PRE_GS1": ("P1-",), "PRE_CSAT": ("CS-",), "GS1": ("G1-",), "GS2": ("G2-",), "GS3": ("G3-",), "GS4": ("G4-",),
                "ESSAY": ("ES-",), "AN1": ("AN1-",), "AN2": ("AN2-",)}
CAVEAT = ("> **Read with care.** Questions are OCR-extracted (`ocr_unverified`) and mapped by an AI (`ai_mapped_unverified`). Prelims recovery is "
          "incomplete (207 question numbers missing, see `docs/quality/PYQ_PAPER_QUALITY_REPORT.md`). Counts describe past papers; they do not predict future papers.")


def load():
    out = []
    for f in sorted(MAP.glob("*.json")):
        if f.name == "topic_coverage.json":
            continue
        for r in json.loads(f.read_text(encoding="utf-8")):
            r["group"] = f.stem
            out.append(r)
    return [r for r in out if not r["is_stem"]]


def render(recs, index):
    topic_title = {t["topic_id"]: t["title"] for t in index}
    sub_topic = {s["id"]: t["topic_id"] for t in index for s in t["subtopics"]}
    topic_ids = set(topic_title)

    def topic(i):
        if not i:
            return None
        if i in sub_topic:
            return sub_topic[i]
        while i and i not in topic_ids and "." in i:
            i = i.rsplit(".", 1)[0]
        return i if i in topic_ids else None

    L = ["# Subject-wise and Anthropology distribution", "", CAVEAT, ""]
    pre = [r for r in recs if r["group"] == "PRE_GS1"]
    years = sorted({r["year"] for r in pre})
    L += ["## Prelims GS-I by subject and year (primary topic; questions recovered per year are uneven)", "",
          "| Subject | " + " | ".join(map(str, years)) + " | Total |", "|---|" + "--:|" * (len(years) + 1)]
    cnt = defaultdict(Counter)
    unm = Counter()
    for r in pre:
        t = r.get("primary_topic")
        if not t:
            unm[r["year"]] += 1
            continue
        lab = SUBJECT.get(t.split("-")[1]) if t.startswith("P1-") else "other-paper topic " + "-".join(t.split("-")[:2])
        cnt[lab][r["year"]] += 1
    for s in sorted(cnt, key=lambda k: -sum(cnt[k].values())):
        L.append(f"| {s} | " + " | ".join(str(cnt[s][y]) for y in years) + f" | {sum(cnt[s].values())} |")
    L.append("| (unmatched) | " + " | ".join(str(unm[y]) for y in years) + f" | {sum(unm.values())} |")
    L.append("| **Recovered questions** | " + " | ".join(str(sum(1 for r in pre if r["year"] == y)) for y in years) + f" | {len(pre)} |")
    for g, label in (("AN1", "Anthropology Paper-I"), ("AN2", "Anthropology Paper-II")):
        rs = [r for r in recs if r["group"] == g]
        ys = sorted({r["year"] for r in rs})
        L += ["", f"## {label}: topic-wise by year (primary topic)", "",
              "| Topic | " + " | ".join(map(str, ys)) + " | Total | Marks (sum, where numeric) |", "|---|" + "--:|" * (len(ys) + 2)]
        c = defaultdict(Counter)
        m = Counter()
        for r in rs:
            t = topic(r.get("primary_topic")) or "(unmatched)"
            c[t][r["year"]] += 1
            if isinstance(r["marks"], (int, float)):
                m[t] += r["marks"]
        for t in sorted(c, key=lambda k: (-sum(c[k].values()), k)):
            L.append(f"| `{t}` {topic_title.get(t, '')} | " + " | ".join(str(c[t][y]) for y in ys) + f" | {sum(c[t].values())} | {m[t]} |")
    L += ["", "## Mapping consistency: primary topic from another paper's syllabus", "",
          "A question is mapped to a primary topic whose ID prefix belongs to a different paper than the question paper. "
          "Some are legitimate (a Prelims question on a topic also listed in Mains) but each is a candidate for human review.", "",
          "| Question paper | Records | Primary topic from another paper | Share |", "|---|---|---|---|"]
    for g, pref in PAPER_PREFIX.items():
        rs = [r for r in recs if r["group"] == g and r.get("primary_topic")]
        odd = [r for r in rs if not r["primary_topic"].startswith(pref)]
        L.append(f"| {g} | {len(rs)} | {len(odd)} | {100 * len(odd) / len(rs):.1f}% |" if rs else f"| {g} | 0 | 0 | — |")
    return "\n".join(L) + "\n"


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    index = json.loads((ROOT / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json").read_text(encoding="utf-8"))
    text = render(load(), index)
    if "--check" in argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("subject_wise_distribution current" if ok else "subject_wise_distribution STALE")
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
