#!/usr/bin/env python3
"""Discover and run every unit-test suite in the repository and print real counts.

Exit codes: 0 all suites passed; 1 a test failed or errored, or a suite discovered no tests; 2 no suite found.
Skipped tests are counted and listed; they never count as passes.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITES = ["scripts/common/tests", "scripts/pdf_validator/tests", "scripts/pyq_pipeline/tests", "scripts/quality/tests",
          "scripts/syllabus_tools/tests", "scripts/tracker_tools/tests", "scripts/master_book_tools/tests"]


class Result(unittest.TextTestResult):
    pass


def main(argv=None) -> int:
    present = [s for s in SUITES if (ROOT / s).is_dir()]
    if not present:
        print("error: no test suites found", file=sys.stderr)
        return 2
    totals = dict(discovered=0, passed=0, failed=0, errors=0, skipped=0)
    bad = False
    for s in present:
        top = str(ROOT / s)
        loader = unittest.TestLoader()
        suite = loader.discover(top, top_level_dir=top)
        n = suite.countTestCases()
        res = unittest.TextTestRunner(stream=sys.stderr, verbosity=0, resultclass=Result).run(suite)
        passed = res.testsRun - len(res.failures) - len(res.errors) - len(res.skipped)
        print(f"{s}: discovered {n}, passed {passed}, failed {len(res.failures)}, errors {len(res.errors)}, skipped {len(res.skipped)}")
        for t, why in res.skipped:
            print(f"   SKIPPED {t}: {why}")
        totals["discovered"] += n
        totals["passed"] += passed
        totals["failed"] += len(res.failures)
        totals["errors"] += len(res.errors)
        totals["skipped"] += len(res.skipped)
        if n == 0 or res.failures or res.errors:
            bad = True
    print("TOTAL:", ", ".join(f"{k} {v}" for k, v in totals.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
