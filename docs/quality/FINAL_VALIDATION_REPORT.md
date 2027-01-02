# Final validation report (2027-01-02)

All results below come from commands run on this branch before the commit; rerun them to reproduce.

## 1. Tests (Python `unittest`; discovered / passed / failed / errors / skipped)
| Suite | Before (upstream `9d031a6`) | After |
|---|---|---|
| `scripts/pyq_pipeline/tests` | 23 / 23 / 0 / 0 / 0 | 40 / 40 / 0 / 0 / 0 |
| `scripts/pdf_validator/tests` | 13 / 13 / 0 / 0 / 0 | 13 / 13 / 0 / 0 / 0 |
| `scripts/syllabus_tools/tests` | 6 / 6 / 0 / 0 / 0 | 11 / 11 / 0 / 0 / 0 |
| `scripts/common/tests` | — | 4 / 4 / 0 / 0 / 0 |
| `scripts/quality/tests` | — | 42 / 42 / 0 / 0 / 0 |
| `scripts/tracker_tools/tests` | — | 27 / 27 / 0 / 0 / 0 |
| `scripts/master_book_tools/tests` | — | 14 / 14 / 0 / 0 / 0 |
| **Total** | **42 / 42 / 0 / 0 / 0** | **151 / 151 / 0 / 0 / 0** |

Command: `python -X utf8 scripts/quality/run_all_tests.py` (exits non-zero on any failure, error or empty suite).

What the new tests cover: `run_corpus` subprocess failures and non-zero exit codes (including a real child exit code 7 and `build_prelims_records.py`), path portability, JSON/schema checks, duplicate and missing IDs, invalid topic IDs, options and marks checks, status-downgrade and verification-consistency rules, corrections layer keeps the original OCR, register rules, generated-report freshness, tracker derivation and evidence rules, chapter linting and Master Book structure.

What the tests do **not** cover: OCR quality itself (needs Tesseract and the PDFs), real GitHub Actions execution (CI has not yet run on this branch at the time of writing), the correctness of the facts inside the Master Book chapters.

## 2. Validators
| Command | Result |
|---|---|
| `validate_syllabus.py` | 19 passed, 0 failed, **3 skipped** (need the notice PDF, not in the repo) |
| `run_quality_checks.py --links --quiet --base-ref HEAD` | **0 errors, 45 warnings** (5 empty_text, 19 missing_numbers, 21 paper_validation — documented data limitations); links OK; no status downgrade |
| `validate_trackers.py` | 670 subtopics, 647 study units, 2 chapters, 0 progress entries, 0 errors |
| `build_trackers.py --check`, `build_index.py --check`, `paper_quality_report.py --check`, `subject_distribution.py --check` | all current |
| `lint_chapter.py` | 2 chapters, 0 findings |

## 3. Manual pipeline verification
`run_corpus.py mains --years 2024 --codes GS2` ran for real: output byte-identical to the committed file. With a bogus `TESSERACT` path it exited 1 with a clear message. The qualifying-paper OCR ran to completion (22 files).

## 4. Preservation checks
- No PDF, no `.pyq_work*` file tracked (`git ls-files` finds none); the PDF folder is git-ignored.
- No existing extraction, mapping or analysis file modified (`git diff` for `docs/pyq` shows additions only).
- Original OCR text kept in every correction (`ocr_value`); no status lowered (`no_downgrade` check against `HEAD`).
- Hello-JAVA untouched. No push to `main`.

## 5. Known limits of this validation
Human verification did not happen. The statuses remain `ocr_unverified` / `ai_mapped_unverified` (plus 11 `ai_reviewed` corrections). The Polity chapter's Constitution text was not checked against the official source (blocked). CI will be confirmed only after the PR is opened.
