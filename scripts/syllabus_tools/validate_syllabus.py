#!/usr/bin/env python3
"""Consistency checks for the Syllabus/ architecture.

Run from the repository root:
    python scripts/syllabus_tools/validate_syllabus.py [--pdf <official-notice.pdf>]

Without --pdf the checks that need the notice are skipped (and reported as SKIPPED, not PASS).
Exit code 0 = all executed checks passed; 1 = at least one failed.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from syllabus_lib import (RELEVANCE, REQUIRED_FIELDS, STATUSES, build_matrix, load_all_topics,  # noqa: E402
                          load_official)

ROOT = Path(__file__).resolve().parents[2]
SYL = ROOT / "Syllabus"

# Regression guard: clause counts per prefix as extracted from Notice No. 05/2026-CSE.
EXPECTED = {"OFF-PRE1": 7, "OFF-PRE2": 9, "OFF-QUAL": 4, "OFF-QEN": 4, "OFF-QIL": 5, "OFF-ESS": 1,
            "OFF-MAINS-INTRO": 3, "OFF-GS1": 13, "OFF-GS2": 21, "OFF-GS3": 21, "OFF-GS4": 10,
            "OFF-AN1": 32, "OFF-AN2": 23, "OFF-SCH": 6, "OFF-ELG": 5}

results: list[tuple[str, str, str]] = []


def check(name: str, ok: bool | None, detail: str = ""):
    results.append((name, "PASS" if ok else ("SKIPPED" if ok is None else "FAIL"), detail))


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s.replace("\uf0b7", ""))


def notice_text(pdf: Path) -> str:
    out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], check=True,
                         capture_output=True).stdout.decode("utf-8")
    keep = [ln for ln in out.replace("\f", "\n").split("\n") if not re.fullmatch(r"\s*\d{1,3}\s*", ln)]
    return "\n".join(keep)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, default=None)
    a = ap.parse_args(argv)

    official = load_official(SYL / "Official_Syllabus")
    clauses = official["clauses"]
    topics = load_all_topics(SYL / "Detailed_Topic_Wise_Syllabus")

    # 1. official clause integrity
    ids = [c["id"] for c in clauses]
    check("official clause IDs unique", len(ids) == len(set(ids)), f"{len(ids)} clauses")
    counts = {}
    for c in clauses:
        for p in sorted(EXPECTED, key=len, reverse=True):
            if c["id"].startswith(p + "-"):
                counts[p] = counts.get(p, 0) + 1
                break
    bad = {k: (counts.get(k), v) for k, v in EXPECTED.items() if counts.get(k) != v}
    check("official clause counts match expected per paper", not bad, f"mismatches: {bad}" if bad else f"{len(EXPECTED)} groups")
    check("every official clause has non-empty text and a page", all(c["text"].strip() and c["printed_page"] for c in clauses))
    check("no replacement characters in official text", all("\ufffd" not in c["text"] for c in clauses))

    # 2. verbatim-against-notice (needs the PDF)
    if a.pdf:
        src = norm(notice_text(a.pdf))
        miss = [c["id"] for c in clauses if norm(c["text"].replace("\n", " ")) not in src]
        check("every official clause text found verbatim in the notice PDF", not miss, f"missing: {miss[:8]}" if miss else f"{len(clauses)} clauses")
        import hashlib
        sha = hashlib.sha256(a.pdf.read_bytes()).hexdigest()
        check("notice PDF SHA-256 equals the recorded one", sha == official["pdf_sha256"], sha)
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([sys.executable, str(Path(__file__).parent / "extract_official.py"), "--pdf", str(a.pdf), "--out", td],
                           check=True, capture_output=True)
            same = all((Path(td) / p.name).read_text(encoding="utf-8") == p.read_text(encoding="utf-8")
                       for p in (SYL / "Official_Syllabus").glob("*.md")) and \
                (Path(td) / "official_clauses.json").read_text(encoding="utf-8") == \
                (SYL / "Official_Syllabus" / "official_clauses.json").read_text(encoding="utf-8")
        check("Official_Syllabus files equal a fresh extraction from the notice", same)
    else:
        for n in ("every official clause text found verbatim in the notice PDF", "notice PDF SHA-256 equals the recorded one",
                  "Official_Syllabus files equal a fresh extraction from the notice"):
            check(n, None, "no --pdf given")

    # 3. topic structure
    tids = [t.id for t in topics]
    check("topic IDs unique", len(tids) == len(set(tids)), f"{len(tids)} topics")
    sids = [s.id for t in topics for s in t.subtopics]
    check("subtopic IDs unique", len(sids) == len(set(sids)), f"{len(sids)} subtopics")
    check("no ID is used both as topic and subtopic", not (set(tids) & set(sids)))
    check("subtopic IDs are prefixed by their topic ID", all(s.id.startswith(t.id + ".") for t in topics for s in t.subtopics))
    check("every topic has a valid status", all(t.status in STATUSES for t in topics),
          str(sorted({t.status for t in topics} - set(STATUSES))))
    check("Prelims/Mains relevance values valid", all(t.prelims in RELEVANCE and t.mains in RELEVANCE for t in topics))
    missing_fields = [(t.id, f) for t in topics for f in REQUIRED_FIELDS if not t.fields.get(f)]
    check("every topic has Paper line + Static/Current affairs/Concepts/Related", not missing_fields and all(t.paper for t in topics),
          str(missing_fields[:5]))
    check("every topic has >=1 subtopic", all(t.subtopics for t in topics))
    no_micro = [s.id for t in topics for s in t.subtopics if not s.micro]
    check("every subtopic lists >=1 microtopic", not no_micro, str(no_micro[:5]))

    # 4. mapping completeness
    cid = set(ids)
    mapped = {t.clause for t in topics}
    check("every topic points to an existing official clause", all(t.clause in cid for t in topics),
          str(sorted({t.clause for t in topics} - cid)))
    check("every official clause has >=1 topic", cid <= mapped, str(sorted(cid - mapped)[:10]))

    # 5. generated matrix up to date
    mp = SYL / "Syllabus_Coverage_Matrix.md"
    check("Syllabus_Coverage_Matrix.md is up to date", mp.exists() and mp.read_text(encoding="utf-8") == build_matrix(official, topics))

    # 6. required deliverables + links
    need = ["README.md", "Syllabus_Source_Register.md", "Syllabus_Coverage_Matrix.md", "Official_Syllabus/official_clauses.json",
            "Detailed_Topic_Wise_Syllabus/README.md", "Detailed_Topic_Wise_Syllabus/topic_index.json"]
    check("required deliverable files exist", all((SYL / n).exists() for n in need), str([n for n in need if not (SYL / n).exists()]))
    broken = []
    for md in SYL.rglob("*.md"):
        for m in re.finditer(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
            tgt = m.group(1)
            if re.match(r"^[a-z]+:", tgt):
                continue
            if not (md.parent / tgt).exists():
                broken.append(f"{md.relative_to(ROOT)} -> {tgt}")
    check("relative links in Syllabus/*.md resolve", not broken, str(broken[:5]))
    check("source register records the notice SHA-256",
          official["pdf_sha256"] in (SYL / "Syllabus_Source_Register.md").read_text(encoding="utf-8") if (SYL / "Syllabus_Source_Register.md").exists() else False)

    w = max(len(r[0]) for r in results)
    for n, s, d in results:
        print(f"[{s:7}] {n.ljust(w)}  {d}")
    fails = [r for r in results if r[1] == "FAIL"]
    skipped = [r for r in results if r[1] == "SKIPPED"]
    print(f"\n{len(results) - len(fails) - len(skipped)} passed, {len(fails)} failed, {len(skipped)} skipped")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
