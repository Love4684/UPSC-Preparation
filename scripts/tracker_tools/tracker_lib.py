"""Tracker library: derives progress from evidence, never from file existence alone.

Inputs
  Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json   (the unit list: one row per subtopic)
  Master_Book/chapters.json                                (which chapter files cover which subtopics)
  Trackers/progress.json                                   (HUMAN-entered progress; every entry needs evidence)
  docs/pyq/topic_mapping/*.json                            (AI-mapped PYQs; never treated as verified)

Rules enforced here
  * A chapter file that exists is at most "AI Draft Completed".  Only a human-entered progress entry
    with evidence can move a subtopic further.
  * PYQ counts come from the mapping layer; "verified" PYQs are counted from record status only
    (status human_verified), which is currently 0.
"""
from __future__ import annotations

import datetime as dt
import json
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
INDEX = REPO / "Syllabus" / "Detailed_Topic_Wise_Syllabus" / "topic_index.json"
CHAPTERS = REPO / "Master_Book" / "chapters.json"
PROGRESS = REPO / "Trackers" / "progress.json"
MAPPING_DIR = REPO / "docs" / "pyq" / "topic_mapping"

STATUSES = [  # order = precedence ascending
    "Not Started", "Learning", "Notes in Progress", "AI Draft Completed", "Learner Reviewed",
    "PYQ Verification Pending", "PYQ Verified", "Practice Completed", "Revision Pending",
    "Completed and Verified",
]
RANK = {s: i for i, s in enumerate(STATUSES)}
TRACKS = [
    "syllabus_coverage", "notes_created", "notes_learner_reviewed", "pyq_coverage", "pyq_verification",
    "prelims_practice", "mains_answer_writing", "anthropology_practice", "revision", "mock_test_performance",
]
# tracks a human may record per subtopic (the rest are derived or log-based)
HUMAN_TRACKS = ["learning", "notes_learner_reviewed", "pyq_verification", "prelims_practice",
                "mains_answer_writing", "anthropology_practice", "revision_done"]
REVISION_DAYS = [1, 3, 7, 21, 60]
GROUP_BY_FILE = {
    "01_Prelims_GS_Paper_I.md": "Prelims GS-I", "02_Prelims_CSAT_Paper_II.md": "Prelims CSAT",
    "03_Mains_Qualifying_Language_Papers.md": "Qualifying languages", "04_Mains_Essay.md": "Essay and general Mains",
    "05_Mains_GS_I.md": "Mains GS", "06_Mains_GS_II.md": "Mains GS", "07_Mains_GS_III.md": "Mains GS",
    "08_Mains_GS_IV.md": "Mains GS", "09_Optional_Anthropology_Paper_I.md": "Anthropology",
    "10_Optional_Anthropology_Paper_II.md": "Anthropology",
}
# Evidence must point at something a reader can open: a repo path, a dated log entry, or a URL.
EVIDENCE_HINT = "evidence must name a file path, log entry or URL"


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def subtopic_rows(index=None):
    """One row per subtopic (exam-rule topics flagged, not counted as study units)."""
    index = index if index is not None else load_json(INDEX, [])
    rows = []
    for t in index:
        group = GROUP_BY_FILE.get(t["file"])
        for s in t["subtopics"]:
            rows.append({"id": s["id"], "title": s["title"], "topic_id": t["topic_id"], "topic": t["title"],
                         "paper": t["paper"], "file": t["file"], "group": group,
                         "study_unit": group is not None and not t["topic_id"].startswith("EX-"),
                         "micro": len(s.get("microtopics", []))})
    return rows


def pyq_counts(mapping_dir: Path = MAPPING_DIR):
    """{subtopic_id: {'primary': n, 'secondary': n, 'human_verified': n}} from the mapping layer."""
    out = defaultdict(lambda: {"primary": 0, "secondary": 0, "human_verified": 0})
    if not mapping_dir.exists():
        return {}
    for f in sorted(mapping_dir.glob("*.json")):
        if f.name == "topic_coverage.json":
            continue
        for r in json.loads(f.read_text(encoding="utf-8")):
            if r.get("is_stem"):
                continue
            ok = r.get("extraction_status") == "human_verified" and r.get("mapping_status") == "human_verified"
            if r.get("primary_topic"):
                out[r["primary_topic"]]["primary"] += 1
                out[r["primary_topic"]]["human_verified"] += 1 if ok else 0
            for s in r.get("secondary_topics") or []:
                out[s]["secondary"] += 1
    return dict(out)


def chapter_map(chapters=None):
    """{subtopic_id: [chapter dicts]}"""
    chapters = chapters if chapters is not None else load_json(CHAPTERS, {"chapters": []})
    m = defaultdict(list)
    for c in chapters.get("chapters", []):
        for s in c["subtopic_ids"]:
            m[s].append(c)
    return dict(m)


def progress_by_subtopic(progress=None):
    """{subtopic_id: {track: latest entry}} (latest by date)."""
    progress = progress if progress is not None else load_json(PROGRESS, {"entries": []})
    best = defaultdict(dict)
    for e in sorted(progress.get("entries", []), key=lambda e: e.get("date", "")):
        best[e["subtopic_id"]][e["track"]] = e
    return dict(best)


def derive_status(row, chapters_for, prog, pyq):
    """Overall status from evidence (precedence in STATUSES). Returns (status, reasons)."""
    reasons = []
    st = "Not Started"
    has_ch = [c for c in chapters_for if c.get("status") in ("ai_draft", "ai_draft_in_progress")]
    if prog.get("learning"):
        st = "Learning"
        reasons.append("learner entry: learning")
    if any(c.get("status") == "ai_draft_in_progress" for c in chapters_for):
        st = max(st, "Notes in Progress", key=RANK.get)
    if any(c.get("status") == "ai_draft" for c in chapters_for):
        st = max(st, "AI Draft Completed", key=RANK.get)
        reasons.append("chapter file is an AI draft")
    reviewed = "notes_learner_reviewed" in prog
    if reviewed:
        st = max(st, "Learner Reviewed", key=RANK.get)
        reasons.append("learner review evidence recorded")
        if pyq.get("primary", 0) + pyq.get("secondary", 0) > 0:
            st = max(st, "PYQ Verification Pending", key=RANK.get)
    if "pyq_verification" in prog:
        st = max(st, "PYQ Verified", key=RANK.get)
    if any(t in prog for t in ("prelims_practice", "mains_answer_writing", "anthropology_practice")):
        st = max(st, "Practice Completed", key=RANK.get)
    if st == "Practice Completed" and "revision_done" not in prog:
        st = "Revision Pending"
    full = reviewed and "pyq_verification" in prog and "revision_done" in prog and any(
        t in prog for t in ("prelims_practice", "mains_answer_writing", "anthropology_practice"))
    if full:
        st = "Completed and Verified"
    del has_ch
    return st, reasons


def revision_schedule(progress=None, today: dt.date | None = None):
    """Due dates at Day 1/3/7/21/60 after each learner-review date; a 'revision_done' entry records which day was done."""
    progress = progress if progress is not None else load_json(PROGRESS, {"entries": []})
    today = today or dt.date.today()
    done = defaultdict(set)
    for e in progress.get("entries", []):
        if e["track"] == "revision_done":
            done[e["subtopic_id"]].add(int(e.get("revision_day", 0)))
    out = []
    for e in progress.get("entries", []):
        if e["track"] != "notes_learner_reviewed":
            continue
        base = dt.date.fromisoformat(e["date"])
        for d in REVISION_DAYS:
            due = base + dt.timedelta(days=d)
            out.append({"subtopic_id": e["subtopic_id"], "day": d, "due": due.isoformat(),
                        "done": d in done[e["subtopic_id"]],
                        "overdue": (d not in done[e["subtopic_id"]]) and due < today})
    return sorted(out, key=lambda r: (r["due"], r["subtopic_id"]))


def validate(rows=None, chapters=None, progress=None, repo: Path = REPO):
    """Return list of (severity, message).  ERROR fails CI."""
    rows = rows if rows is not None else subtopic_rows()
    chapters = chapters if chapters is not None else load_json(CHAPTERS, {"chapters": []})
    progress = progress if progress is not None else load_json(PROGRESS, {"entries": []})
    ids = {r["id"] for r in rows}
    study = {r["id"] for r in rows if r["study_unit"]}
    f = []
    seen = set()
    for c in chapters.get("chapters", []):
        cid = c.get("chapter_id", "?")
        if cid in seen:
            f.append(("ERROR", f"duplicate chapter_id {cid}"))
        seen.add(cid)
        for s in c.get("subtopic_ids", []):
            if s not in ids:
                f.append(("ERROR", f"{cid}: unknown subtopic id {s}"))
            elif s not in study:
                f.append(("ERROR", f"{cid}: {s} is an exam-rule/info topic, not a study unit"))
        if not c.get("subtopic_ids"):
            f.append(("ERROR", f"{cid}: no subtopic ids"))
        p = repo / c.get("file", "")
        if not c.get("file") or not p.is_file():
            f.append(("ERROR", f"{cid}: chapter file missing: {c.get('file')}"))
        if c.get("status") not in ("ai_draft", "ai_draft_in_progress", "planned"):
            f.append(("ERROR", f"{cid}: status {c.get('status')!r} not allowed in registry (learner progress lives in Trackers/progress.json)"))
        if c.get("status") == "ai_draft" and p.is_file() and "AI-drafted" not in p.read_text(encoding="utf-8"):
            f.append(("ERROR", f"{cid}: status ai_draft but the file does not carry the AI-drafted label"))
    for i, e in enumerate(progress.get("entries", [])):
        tag = f"progress[{i}] {e.get('subtopic_id')}/{e.get('track')}"
        if e.get("subtopic_id") not in study:
            f.append(("ERROR", f"{tag}: not a study subtopic"))
        if e.get("track") not in HUMAN_TRACKS:
            f.append(("ERROR", f"{tag}: unknown track"))
        try:
            d = dt.date.fromisoformat(e.get("date", ""))
            if d > dt.date.today():
                f.append(("ERROR", f"{tag}: date in the future"))
        except ValueError:
            f.append(("ERROR", f"{tag}: bad or missing date"))
        ev = e.get("evidence")
        if not ev or not str(ev).strip():
            f.append(("ERROR", f"{tag}: no evidence ({EVIDENCE_HINT})"))
        if e.get("track") == "revision_done" and int(e.get("revision_day", 0)) not in REVISION_DAYS:
            f.append(("ERROR", f"{tag}: revision_day must be one of {REVISION_DAYS}"))
        if e.get("track") == "notes_learner_reviewed" and not any(s == e.get("subtopic_id") for c in chapters.get("chapters", []) for s in c["subtopic_ids"]):
            f.append(("ERROR", f"{tag}: learner review recorded but no chapter exists for it"))
        if e.get("track") == "pyq_verification" and not e.get("qids"):
            f.append(("ERROR", f"{tag}: pyq_verification needs the verified qids"))
    return f


def summarize(rows, ch, prog_all, pyq):
    """Counters for the master tracker."""
    by_group = defaultdict(Counter)
    tracks = {t: 0 for t in TRACKS}
    n_study = 0
    for r in rows:
        if not r["study_unit"]:
            continue
        n_study += 1
        chs = ch.get(r["id"], [])
        prog = prog_all.get(r["id"], {})
        st, _ = derive_status(r, chs, prog, pyq.get(r["id"], {}))
        by_group[r["group"]][st] += 1
        by_group[r["group"]]["_total"] += 1
        if chs:
            tracks["syllabus_coverage"] += 1
        if any(c["status"] in ("ai_draft", "ai_draft_in_progress") for c in chs):
            tracks["notes_created"] += 1
        if "notes_learner_reviewed" in prog:
            tracks["notes_learner_reviewed"] += 1
        p = pyq.get(r["id"], {})
        if p.get("primary", 0) + p.get("secondary", 0):
            tracks["pyq_coverage"] += 1
        if "pyq_verification" in prog:
            tracks["pyq_verification"] += 1
        tracks["prelims_practice"] += "prelims_practice" in prog
        tracks["mains_answer_writing"] += "mains_answer_writing" in prog
        tracks["anthropology_practice"] += "anthropology_practice" in prog
        tracks["revision"] += "revision_done" in prog
    return n_study, by_group, tracks
