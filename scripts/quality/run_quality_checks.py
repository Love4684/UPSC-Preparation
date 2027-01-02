#!/usr/bin/env python3
"""Run the repository consistency checks.

  python scripts/quality/run_quality_checks.py [--base-ref origin/main] [--links] [--json OUT.json] [--strict-warnings]

Exit codes: 0 no ERROR findings; 1 at least one ERROR finding (or any WARN with --strict-warnings); 2 bad usage / unreadable repository.
WARN findings are documented data limitations (missing Prelims numbers, papers failing their own checksums, empty OCR text); they stay listed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repo_checks as rc  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=rc.ROOT)
    ap.add_argument("--base-ref", default=None, help="git ref to compare verification statuses against (no downgrades allowed)")
    ap.add_argument("--links", action="store_true", help="also check relative links in every Markdown file")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--strict-warnings", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="print only the summary and ERROR lines")
    a = ap.parse_args(argv)
    if not (a.root / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json").is_file():
        print(f"error: {a.root} does not look like the UPSC-Preparation repository", file=sys.stderr)
        return 2
    try:
        findings, metrics = rc.run_all(a.root, a.base_ref)
        if a.links:
            findings += rc.check_markdown_links(a.root)
    except (OSError, ValueError, KeyError) as e:
        print(f"error: could not run checks: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    inv = rc.inventory(a.root)
    sev = Counter(f.severity for f in findings)
    by_check = Counter((f.severity, f.check) for f in findings)
    for f in findings:
        if not a.quiet or f.severity == "ERROR":
            print(f)
    print("\nFiles (excluding source-PDF folder):", inv["files_excluding_pdf_folder"], "| source PDFs on disk:", inv["source_pdfs_on_disk"])
    print("Extraction:", json.dumps(metrics["extraction"]))
    print("Mapping:", json.dumps(metrics["mapping"]))
    for (s, c), n in sorted(by_check.items()):
        print(f"  {s:5} {c}: {n}")
    print(f"RESULT: {sev.get('ERROR', 0)} error(s), {sev.get('WARN', 0)} warning(s)")
    if a.json:
        a.json.write_text(json.dumps({"inventory": inv, "metrics": metrics, "findings": [f.__dict__ for f in findings]}, indent=1), encoding="utf-8")
    failed = sev.get("ERROR", 0) > 0 or (a.strict_warnings and sev.get("WARN", 0) > 0)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
