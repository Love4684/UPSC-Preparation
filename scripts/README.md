# Scripts

| Folder | Purpose | Tests |
|---|---|---|
| `common/` | Shared OCR configuration (`ocr_config.py`) | `common/tests` |
| `pdf_extractor/`, `pdf_validator/` | Page OCR and Prelims validation (pilot tooling) | `pdf_validator/tests` |
| `pyq_pipeline/` | PYQ extraction, mapping merge, analysis, corpus runner | `pyq_pipeline/tests` |
| `syllabus_tools/` | Official-syllabus extraction, validation, notice comparison | `syllabus_tools/tests` |
| `quality/` | Repository consistency checks, paper-wise quality report, test runner | `quality/tests` |
| `tracker_tools/` | Tracker generation and validation | `tracker_tools/tests` |
| `master_book_tools/` | Chapter linter, Master Book index generator | `master_book_tools/tests` |

## Run everything
```powershell
python -X utf8 scripts/quality/run_all_tests.py
python -X utf8 scripts/syllabus_tools/validate_syllabus.py
python -X utf8 scripts/quality/run_quality_checks.py --links --base-ref origin/main
```

## Environment variables (OCR only; the checks above need none)
| Variable | Meaning | Default |
|---|---|---|
| `TESSERACT` | Path to `tesseract` | `PATH`, then `%ProgramFiles%` / `%LOCALAPPDATA%` locations |
| `TESSDATA_PREFIX` | Folder holding `eng.traineddata` and `hin.traineddata` | Tesseract default |
| `PYQ_WORK` | OCR work directory | `<repo>/.pyq_work` (git-ignored) |
| `PYQ_CACHE` | OCR line cache | inside the work directory |

## Exit codes
`run_corpus.py`: 0 all required stages succeeded · 1 a stage or validation failed · 2 invalid arguments/configuration · 3 required input or dependency unavailable · 4 internal runner error or unwritable report. Full contract, validation rules, report schema and troubleshooting: [docs/pyq/MAINS_PIPELINE.md](../docs/pyq/MAINS_PIPELINE.md). `mains_validation.py`: 0 no errors · 1 errors · 2 bad arguments · 3 audit unreadable. `run_quality_checks.py` and `compare_notices.py`: 0 ok · 1 findings/differences · 2 bad input. `validate_prelims.py`: 0 pass · 1 content findings (data, not a failed stage) · 2 bad input.

`docs/pyq/OCR_PILOT_REPORT.md` is a historical record and still shows the pilot machine's original paths; the scripts no longer contain any personal path.
