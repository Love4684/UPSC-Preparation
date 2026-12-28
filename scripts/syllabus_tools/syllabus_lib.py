"""Shared parsing helpers for the syllabus architecture (topic files, official clauses, matrix)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = ["Not started", "Material pending", "In progress", "Completed", "Revision pending"]
RELEVANCE = ["High", "Medium", "Low", "None"]
REQUIRED_FIELDS = ["Static", "Current affairs", "Concepts", "Related"]

CLAUSE_RE = re.compile(r"^## (OFF-[A-Z0-9-]+(?:\.\d+)?)\s*$")
TOPIC_RE = re.compile(r"^### ([A-Z][A-Z0-9]*(?:-[A-Za-z0-9.]+)+) · (.+)$")
META_RE = re.compile(r"^- Paper: (.+?) · Prelims: (\w+) · Mains: (\w+)(?: \([^)]*\))? · Status: (.+)$")
FIELD_RE = re.compile(r"^- (Static|Current affairs|Concepts|Related|Subtopics):\s*(.*)$")
SUB_RE = re.compile(r"^  - ([A-Z][A-Z0-9]*(?:-[A-Za-z0-9.]+)+) · (.+)$")


@dataclass
class Subtopic:
    id: str
    title: str
    micro: list[str]


@dataclass
class Topic:
    id: str
    title: str
    clause: str
    file: str
    line: int
    paper: str = ""
    prelims: str = ""
    mains: str = ""
    status: str = ""
    fields: dict = field(default_factory=dict)
    subtopics: list[Subtopic] = field(default_factory=list)


def parse_topic_file(path: Path) -> list[Topic]:
    topics: list[Topic] = []
    clause, cur = None, None
    in_subs = False
    for n, raw in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        m = CLAUSE_RE.match(raw)
        if m:
            clause, cur, in_subs = m.group(1), None, False
            continue
        m = TOPIC_RE.match(raw)
        if m:
            cur = Topic(m.group(1), m.group(2).strip(), clause or "", path.name, n)
            topics.append(cur)
            in_subs = False
            continue
        if cur is None:
            continue
        m = META_RE.match(raw)
        if m:
            cur.paper, cur.prelims, cur.mains, cur.status = (g.strip() for g in m.groups())
            continue
        m = FIELD_RE.match(raw)
        if m:
            cur.fields[m.group(1)] = m.group(2).strip()
            in_subs = m.group(1) == "Subtopics"
            continue
        m = SUB_RE.match(raw)
        if m and in_subs:
            title, _, rest = m.group(2).partition(" — ")
            micro = [x.strip() for x in rest.split(";") if x.strip()]
            cur.subtopics.append(Subtopic(m.group(1), title.strip(), micro))
    return topics


def load_all_topics(topic_dir: Path) -> list[Topic]:
    out: list[Topic] = []
    for p in sorted(topic_dir.glob("[0-9][0-9]_*.md")):
        out += parse_topic_file(p)
    return out


def load_official(official_dir: Path) -> dict:
    return json.loads((official_dir / "official_clauses.json").read_text(encoding="utf-8"))


def excerpt(c: dict, n: int = 110) -> str:
    t = c["text"].replace("\n", " ")
    if c["kind"] == "block":
        t = c["paper"]
    t = re.sub(r"\s+", " ", t).strip().replace("|", "/")
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def topic_file_link(fname: str) -> str:
    return f"Detailed_Topic_Wise_Syllabus/{fname}"


def build_matrix(official: dict, topics: list[Topic]) -> str:
    clauses = official["clauses"]
    by_clause: dict[str, list[Topic]] = {}
    for t in topics:
        by_clause.setdefault(t.clause, []).append(t)
    ids = {c["id"] for c in clauses}
    mapped = [c for c in clauses if by_clause.get(c["id"])]
    n_sub = sum(len(t.subtopics) for t in topics)
    n_micro = sum(len(s.micro) for t in topics for s in t.subtopics)
    status_counts = {s: sum(1 for t in topics if t.status == s) for s in STATUSES}

    L = ["# Syllabus Coverage Matrix", "",
         "> **Generated file - do not edit by hand.** Regenerate with `python scripts/syllabus_tools/build_matrix.py` "
         "after changing any topic file or status. It maps every official clause (from "
         f"{official['notice']}) to its detailed topic IDs and shows each topic's study status.", "",
         "**Allowed statuses:** Not started · Material pending · In progress · Completed · Revision pending. "
         "A topic's status is edited in its `Status:` field inside `Detailed_Topic_Wise_Syllabus/`.", "",
         "## 1. Coverage summary", "",
         "| Measure | Value |", "|---|---|",
         f"| Official clauses extracted from the notice | {len(clauses)} |",
         f"| Official clauses mapped to at least one topic | {len(mapped)} |",
         f"| Official clauses with **no** topic | {len(clauses) - len(mapped)} |",
         f"| Topics (stable IDs) | {len(topics)} |",
         f"| Subtopics (stable IDs) | {n_sub} |",
         f"| Microtopics (listed inside subtopics, no separate ID) | {n_micro} |",
         f"| Topics referencing an unknown clause ID | {sum(1 for t in topics if t.clause not in ids)} |"]
    for s in STATUSES:
        L.append(f"| Topics with status *{s}* | {status_counts[s]} |")
    complete = len(mapped) == len(clauses) and not any(t.clause not in ids for t in topics)
    L += ["", f"**Mapping verdict:** {'every official clause is mapped to at least one detailed topic' if complete else 'INCOMPLETE - see section 2 for clauses without topics'}. "
          "This states mapping completeness only; it does *not* mean the content has been studied or that the topic lists are exhaustive "
          "for every question UPSC may ask (see `README.md`, limitations).", ""]

    L += ["## 2. Official clause to topic mapping", "",
          "| Official clause ID | Official paper / section | Kind | Notice p. | Official wording (excerpt) | Topic IDs |", "|---|---|---|---|---|---|"]
    for c in clauses:
        tids = ", ".join(f"`{t.id}`" for t in by_clause.get(c["id"], [])) or "**UNMAPPED**"
        L.append(f"| `{c['id']}` | {c['paper']} | {c['kind']} | {c['printed_page']} | {excerpt(c)} | {tids} |")

    L += ["", "## 3. Topic register with status", "",
          "| Topic ID | Topic | Official clause | Paper | Prelims | Mains | Subtopics | Microtopics | Status | File |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for t in topics:
        L.append(f"| `{t.id}` | {t.title.replace('|', '/')} | `{t.clause}` | {t.paper} | {t.prelims} | {t.mains} | "
                 f"{len(t.subtopics)} | {sum(len(s.micro) for s in t.subtopics)} | {t.status} | "
                 f"[{t.file}]({topic_file_link(t.file)}) |")
    return "\n".join(L) + "\n"
