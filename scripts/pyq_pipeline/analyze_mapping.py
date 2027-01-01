#!/usr/bin/env python3
"""Descriptive analysis of the AI-mapped PYQ database -> docs/pyq/analysis/*.md and docs/pyq/topic_mapping/unmatched_questions.md.

Everything is computed from docs/pyq/topic_mapping/*.json (ai_mapped_unverified) and the extraction coverage numbers.  Historical
frequency is a description of past papers, NOT a prediction; counts inherit OCR gaps and AI-mapping uncertainty.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "docs/pyq/topic_mapping"
OUT = ROOT / "docs/pyq/analysis"
GROUP_TITLE = {"GS1": "Mains GS-I", "GS2": "Mains GS-II", "GS3": "Mains GS-III", "GS4": "Mains GS-IV", "ESSAY": "Mains Essay", "AN1": "Anthropology Paper-I",
               "AN2": "Anthropology Paper-II", "PRE_GS1": "Prelims GS-I", "PRE_CSAT": "Prelims CSAT"}
CAVEAT = ("> **Read with care.** Counts come from OCR-extracted questions (all `ocr_unverified`) mapped by an AI to the syllabus topic IDs "
          "(all `ai_mapped_unverified`). Prelims recovery is incomplete (see EXTRACTION_QUALITY.md). Past frequency describes what UPSC asked; "
          "it is **not a prediction** of what it will ask.")


def load():
    recs = []
    for f in sorted(MAP.glob("*.json")):
        if f.name in ("topic_coverage.json",):
            continue
        g = f.stem
        for r in json.loads(f.read_text(encoding="utf-8")):
            r["group"] = g
            recs.append(r)
    return recs


TOPIC_IDS: set[str] = set()


def topic_of(i: str | None) -> str | None:
    """Roll a subtopic/micro ID up to its topic ID (Anthropology topics are themselves dotted, e.g. AN1-C2.3)."""
    if not i:
        return None
    while i and i not in TOPIC_IDS and "." in i:
        i = i.rsplit(".", 1)[0]
    return i


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    recs = [r for r in load() if not r["is_stem"]]
    index = json.loads((ROOT / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json").read_text(encoding="utf-8"))
    title = {t["topic_id"]: t["title"] for t in index}
    sub_title = {s["id"]: s["title"] for t in index for s in t["subtopics"]}
    topic_paper = {t["topic_id"]: t["paper"] for t in index}
    TOPIC_IDS.update(t["topic_id"] for t in index)
    years = sorted({r["year"] for r in recs})
    groups = [g for g in GROUP_TITLE if any(r["group"] == g for r in recs)]

    # 1. year-wise distribution
    L = ["# Year-wise question distribution", "", CAVEAT, "", "Questions = non-stem records (a part of a multi-part question counts as one record).", "",
         "| Paper | " + " | ".join(str(y) for y in years) + " | Total |", "|---|" + "--:|" * (len(years) + 1)]
    for g in groups:
        c = Counter(r["year"] for r in recs if r["group"] == g)
        L.append(f"| {GROUP_TITLE[g]} | " + " | ".join(str(c.get(y, 0)) for y in years) + f" | {sum(c.values())} |")
    L += ["", "Expected sizes for a complete paper: Prelims GS-I 100, CSAT 80 (2016-2026), Mains GS-I/II/III 20 each, Essay 8 topics, GS-IV about 25-28 parts and case studies, Anthropology 28 parts per paper. Shortfalls in the Prelims rows are OCR gaps, not smaller papers."]
    (OUT / "year_wise_distribution.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 2. topic frequency
    prim = Counter(topic_of(r["primary_topic"]) for r in recs if r["primary_topic"])
    sec = Counter(topic_of(t) for r in recs for t in r["secondary_topics"])
    by_topic_years = defaultdict(set)
    by_topic_group = defaultdict(Counter)
    for r in recs:
        t = topic_of(r["primary_topic"])
        if t:
            by_topic_years[t].add(r["year"])
            by_topic_group[t][r["group"]] += 1
    L = ["# Topic-wise frequency (primary mapping)", "", CAVEAT, "", "| Topic | Title | Primary qs | Secondary mentions | Years with a question | By paper |", "|---|---|--:|--:|--:|---|"]
    for t, n in prim.most_common():
        bp = ", ".join(f"{GROUP_TITLE[g]} {c}" for g, c in by_topic_group[t].most_common())
        L.append(f"| {t} | {title.get(t, '?')} | {n} | {sec.get(t, 0)} | {len(by_topic_years[t])} | {bp} |")
    subs = Counter(r["primary_topic"] for r in recs if r["primary_topic"] and "." in r["primary_topic"])
    L += ["", "## Most frequent subtopics (primary)", "", "| Subtopic | Title | Qs |", "|---|---|--:|"]
    L += [f"| {s} | {sub_title.get(s, '?')} | {n} |" for s, n in subs.most_common(40)]
    (OUT / "topic_frequency.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 3. repeated themes
    th = defaultdict(lambda: {"n": 0, "years": set(), "groups": Counter(), "ex": []})
    for r in recs:
        k = r["theme"].strip().lower()
        d = th[k]
        d["n"] += 1
        d["years"].add(r["year"])
        d["groups"][r["group"]] += 1
        if len(d["ex"]) < 3:
            d["ex"].append(r["qid"])
    rep = [(k, d) for k, d in th.items() if d["n"] >= 3 and len(d["years"]) >= 3 and k != "stem"]
    rep.sort(key=lambda kd: (-kd[1]["n"], kd[0]))
    L = ["# Repeated themes (AI-labelled)", "", CAVEAT, "",
         "A theme is listed when the same label was assigned to at least 3 questions in at least 3 different years. Labels are free text written by the mapper, so the same idea may be split across near-identical labels: treat this as a starting list, not a census.", "",
         "| Theme | Questions | Years | Papers | Example qids |", "|---|--:|--:|---|---|"]
    for k, d in rep[:120]:
        L.append(f"| {k} | {d['n']} | {len(d['years'])} | {', '.join(GROUP_TITLE[g] for g in d['groups'])} | {', '.join(d['ex'])} |")
    L += ["", f"Distinct theme labels overall: {len(th)}; labels meeting the repeat rule: {len(rep)}."]
    (OUT / "repeated_themes.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 4. earlier vs later period (descriptive)
    early = {y for y in years if y <= 2021}
    late = {y for y in years if y > 2021}
    shift = []
    tot_e = sum(1 for r in recs if r["year"] in early and r["primary_topic"])
    tot_l = sum(1 for r in recs if r["year"] in late and r["primary_topic"])
    for t in prim:
        e = sum(1 for r in recs if r["year"] in early and topic_of(r["primary_topic"]) == t)
        l = sum(1 for r in recs if r["year"] in late and topic_of(r["primary_topic"]) == t)
        shift.append((t, e, l, l / max(tot_l, 1) - e / max(tot_e, 1)))
    shift.sort(key=lambda x: -x[3])
    L = ["# Earlier vs later period (descriptive, not a forecast)", "", CAVEAT, "",
         f"Earlier = {min(early)}-{max(early)} ({tot_e} mapped questions); later = {min(late)}-{max(late)} ({tot_l} mapped questions). Share = topic's questions / all mapped questions in the period. Only topics with at least 6 questions overall are ranked; small counts swing easily.", "",
         "## Larger share in the later period", "", "| Topic | Title | Earlier | Later | Share change (pp) |", "|---|---|--:|--:|--:|"]
    big = [s for s in shift if s[1] + s[2] >= 6]
    L += [f"| {t} | {title.get(t, '?')} | {e} | {l} | {d * 100:+.1f} |" for t, e, l, d in big[:15]]
    L += ["", "## Smaller share in the later period", "", "| Topic | Title | Earlier | Later | Share change (pp) |", "|---|---|--:|--:|--:|"]
    L += [f"| {t} | {title.get(t, '?')} | {e} | {l} | {d * 100:+.1f} |" for t, e, l, d in reversed(big[-15:])]
    (OUT / "emerging_and_declining.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 5. static vs current affairs
    L = ["# Static vs current-affairs linkage (AI judgement)", "", CAVEAT, "",
         "`dimension` was judged by the mapper from the question wording only (current_affairs = built around a recent event/report/scheme/judgement; mixed = static concept in a current context).", "",
         "| Paper | Static | Mixed | Current affairs | Share linked to current affairs (mixed + CA) |", "|---|--:|--:|--:|--:|"]
    for g in groups:
        c = Counter(r["dimension"] for r in recs if r["group"] == g)
        n = sum(c.values())
        L.append(f"| {GROUP_TITLE[g]} | {c['static']} | {c['mixed']} | {c['current_affairs']} | {100 * (c['mixed'] + c['current_affairs']) / max(n, 1):.0f}% |")
    L += ["", "## By year (all papers)", "", "| Year | Static | Mixed | Current affairs |", "|---|--:|--:|--:|"]
    for y in years:
        c = Counter(r["dimension"] for r in recs if r["year"] == y)
        L.append(f"| {y} | {c['static']} | {c['mixed']} | {c['current_affairs']} |")
    (OUT / "static_vs_current_affairs.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 6. cross-paper overlap
    L = ["# Cross-paper overlap", "", CAVEAT, "", "Topics that received primary-mapped questions from two or more papers (e.g. a Prelims question and a Mains question on the same syllabus topic).", "",
         "| Topic | Title | Papers (questions) |", "|---|---|---|"]
    for t, c in sorted(by_topic_group.items(), key=lambda kv: -sum(kv[1].values())):
        if len(c) >= 2:
            L.append(f"| {t} | {title.get(t, '?')} | " + ", ".join(f"{GROUP_TITLE[g]} ({n})" for g, n in c.most_common()) + " |")
    L += ["", "## Questions mapped outside their own paper's topic family", ""]
    fam = {"GS1": "G1-", "GS2": "G2-", "GS3": "G3-", "GS4": "G4-", "AN1": "AN1-", "AN2": "AN2-", "ESSAY": "ES-", "PRE_GS1": "P1-", "PRE_CSAT": "CS-"}
    for g in groups:
        out_of = [r for r in recs if r["group"] == g and r["primary_topic"] and not r["primary_topic"].startswith(fam[g])]
        cnt = Counter(topic_of(r["primary_topic"]) for r in out_of)
        L.append(f"- **{GROUP_TITLE[g]}**: {len(out_of)} of {sum(1 for r in recs if r['group'] == g)} questions; most common targets: " + (", ".join(f"{t} ({n})" for t, n in cnt.most_common(6)) or "none"))
    (OUT / "cross_paper_overlap.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 7. topics with no PYQ evidence
    hit = set()
    for r in recs:
        for i in ([r["primary_topic"]] if r["primary_topic"] else []) + r["secondary_topics"]:
            hit.add(topic_of(i))
    hit_sub = {i for r in recs for i in ([r["primary_topic"]] if r["primary_topic"] else []) + r["secondary_topics"]}
    L = ["# Syllabus topics with no PYQ evidence", "", CAVEAT, "",
         "A topic is listed when **no** mapped question (primary or secondary) points at it. 'No evidence' means none found in the extracted and mapped corpus - it does not mean UPSC cannot ask it, and Prelims extraction is incomplete. Topics of the qualifying papers and information-only topics are excluded (those papers are not topic-mapped).", "",
         "| Topic | Title | Paper | Subtopics hit / total |", "|---|---|---|--:|"]
    n_none = 0
    for t in index:
        tid = t["topic_id"]
        if tid.startswith(("EX-", "QL-")) or t["paper"].startswith(("Qualifying", "Mains (all", "Mains GS papers", "Optional papers")):
            continue
        if tid not in hit:
            n_none += 1
            L.append(f"| {tid} | {t['title']} | {t['paper']} | 0 / {len(t['subtopics'])} |")
    L += ["", f"Topics with no evidence: **{n_none}**.", "", "## Subtopics with no evidence inside topics that do have evidence", "",
          "(Only the count per topic is shown; the IDs are in `topic_coverage.json`.)", "", "| Topic | Title | Subtopics hit / total |", "|---|---|--:|"]
    cov = {}
    for t in index:
        tid = t["topic_id"]
        if tid.startswith(("EX-", "QL-")):
            continue
        subs_all = [s["id"] for s in t["subtopics"]]
        hit_n = sum(1 for s in subs_all if s in hit_sub)
        cov[tid] = {"title": t["title"], "paper": t["paper"], "subtopics_total": len(subs_all), "subtopics_hit": hit_n,
                    "subtopics_without_evidence": [s for s in subs_all if s not in hit_sub], "primary_questions": prim.get(tid, 0)}
        if tid in hit and hit_n < len(subs_all):
            L.append(f"| {tid} | {t['title']} | {hit_n} / {len(subs_all)} |")
    (OUT / "topics_without_pyq_evidence.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (MAP / "topic_coverage.json").write_text(json.dumps(cov, ensure_ascii=False, indent=1), encoding="utf-8")

    # 8. uncertainty
    L = ["# OCR and mapping uncertainty", "", CAVEAT, "", "| Paper | Questions | High conf | Medium | Low | Unmatched | Text issue | Extraction flagged (low-conf OCR line / paper check failed) |", "|---|--:|--:|--:|--:|--:|--:|--:|"]
    for g in groups:
        rs = [r for r in recs if r["group"] == g]
        c = Counter(r["confidence"] for r in rs)
        fl = sum(1 for r in rs if any(f.startswith(("low_ocr", "paper_level")) for f in r["extraction_flags"]))
        L.append(f"| {GROUP_TITLE[g]} | {len(rs)} | {c['high']} | {c['medium']} | {c['low']} | {sum(r['unmatched'] for r in rs)} | {sum(1 for r in rs if r['text_issue'])} | {fl} |")
    L += ["", "Status of every record: extraction `ocr_unverified`, mapping `ai_mapped_unverified`. Human verification has not been done for any of them."]
    (OUT / "ocr_and_mapping_uncertainty.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 9. unmatched list
    um = [r for r in recs if r["unmatched"]]
    L = ["# Unmatched questions and proposed syllabus additions", "", CAVEAT, "",
         "Questions the AI mapper could not place in any existing topic (`unmatched`). The notes are the mapper's wording and are **proposals**, not changes to the syllabus. See also `low_confidence_clusters.md` for forced fits.", "",
         f"Unmatched: **{len(um)}** of {len(recs)} mapped questions.", "", "| qid | Paper | Question (OCR) | Note |", "|---|---|---|---|"]
    for r in sorted(um, key=lambda r: (r["group"], r["qid"])):
        L.append(f"| {r['qid']} | {GROUP_TITLE[r['group']]} | {r['text_ocr'][:110].replace('|', '/')} | {(r['unmatched_note'] or '').replace('|', '/')[:220]} |")
    (MAP / "unmatched_questions.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # 10. low-confidence clusters (forced fits)
    low = [r for r in recs if r["confidence"] == "low" and r["primary_topic"]]
    cl = defaultdict(list)
    for r in low:
        cl[topic_of(r["primary_topic"])].append(r)
    L = ["# Low-confidence (forced-fit) clusters", "", CAVEAT, "",
         "Questions mapped with **low** confidence. Where many land on one topic, the topic may be too broad or missing a subtopic. Candidates for the syllabus-review step; nothing here has been applied.", "",
         f"Low-confidence mapped questions: **{len(low)}**.", "", "| Topic | Title | Low-conf qs | Themes |", "|---|---|--:|---|"]
    for t, rs in sorted(cl.items(), key=lambda kv: -len(kv[1])):
        L.append(f"| {t} | {title.get(t, '?')} | {len(rs)} | {'; '.join(sorted({r['theme'] for r in rs}))[:200]} |")
    (MAP / "low_confidence_clusters.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("analysis written:", len(recs), "questions;", len(um), "unmatched;", len(low), "low-confidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
