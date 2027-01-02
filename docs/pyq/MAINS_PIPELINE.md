# Mains pipeline: running, validating, failing

Runner: `scripts/pyq_pipeline/run_corpus.py` · Validation rules: `scripts/pyq_pipeline/mains_validation.py` · Tests: `scripts/pyq_pipeline/tests/test_run_corpus.py`, `test_mains_validation.py`.

## Run it
```powershell
python -X utf8 scripts/pyq_pipeline/run_corpus.py mains --years 2024 --codes GS2        # OCR + extract + validate + publish
python -X utf8 scripts/pyq_pipeline/run_corpus.py mains --years 2016-2026 --skip-ocr    # reuse the OCR cache (no Tesseract needed)
python -X utf8 scripts/pyq_pipeline/mains_validation.py                                 # validate the committed outputs against the PDFs
python -X utf8 scripts/pyq_pipeline/mains_validation.py --no-pdf-checks                 # same without the PDFs (what CI runs)
```
Options: `--codes ESSAY,GS1,GS2,GS3,GS4,AN1,AN2` · `--fail-fast` · `--no-diagnostics` · `--timeout SECONDS` · `--jobs N` · `--report FILE`.
Needs: Tesseract for OCR (`TESSERACT`, `TESSDATA_PREFIX`, `PYQ_WORK`, `PYQ_CACHE`; see `scripts/README.md`), PyMuPDF, and the source PDFs in `Previous Year Question Papers/` (git-ignored).

## Stages
`inventory` (global) → per paper: `input_check` → `ocr_lines` → `ocr_cache_check` → `extract_mains` → `validate_output` → `publish` → finally the independent `repo_checks` diagnostic.

- A failed stage skips the later stages of **that paper** (reported as `skipped`, category `skipped_dependency`); other papers continue. With `--fail-fast` the rest of the run is skipped (`skipped_fail_fast`).
- `extract_mains` writes to a candidate file in `PYQ_WORK/mains_candidates/`. Only after `validate_output` passes is it copied over `docs/pyq/extracted/mains/<year>_<code>.json` with an atomic replace. On failure the published file is untouched.
- `repo_checks` (`run_quality_checks.py`) runs even after failures; it can only add a failure, never hide one.

## Exit codes
| Code | Meaning |
|---|---|
| 0 | every required stage succeeded and final validation passed |
| 1 | one or more stages or validation checks failed |
| 2 | invalid arguments or configuration (`--years`, `--codes`, `--jobs`, `--timeout`, unknown stage) |
| 3 | required input or dependency unavailable: audit file unreadable, PDF folder missing, Tesseract missing (unless `--skip-ocr`), or nothing could be processed and every failure is an unavailable input |
| 4 | unexpected internal runner error, or the run report could not be written |

Skipped stages alone never make a run fail, because a skip is always caused by a failure that is itself counted. Prelims: the validator exiting 1 is a data finding; any other non-zero code fails the stage.

## Validation rules (`mains_validation.py`)
Levels: **ERROR** (run cannot succeed), **WARN** (known limitation, recorded), **SKIP** (check could not run; never counted as a pass).

| Area | Errors | Warnings / skips |
|---|---|---|
| Inputs | `missing_expected_paper`, `duplicate_input` (same paper, path or PDF hash), `unsupported_file`, `input_missing` | — |
| PDF | `pdf_empty_file`, `pdf_corrupt`, `pdf_encrypted`, `pdf_no_pages`, `pdf_page_count_mismatch`, `pdf_changed` (sha256 differs from the audit record) | SKIP `pymupdf_unavailable` |
| OCR cache | `ocr_cache_missing`, `ocr_cache_wrong_source` (sidecar `source.json` hash/page mismatch), `ocr_page_missing`, `ocr_page_malformed`, `ocr_empty` | WARN `ocr_cache_provenance_unknown`, `ocr_cache_adopted`, `ocr_blank_pages` |
| Records | `output_malformed`, `no_records`, `record_missing_fields`, `record_malformed`, `qid_invalid`, `duplicate_qid`, `metadata_mismatch`, `source_mismatch`, `page_reference_invalid`, `status_unknown`, `paper_id_mismatch`, `record_count_implausible` (< half the documented layout) | WARN `empty_text`, `duplicate_text`, `status_without_check`, `paper_level_validation` (problems `extract_mains` itself reported), `record_count_outside_layout` |
| Regression guard (existing file) | `regression_records_lost`, `regression_status_downgrade`, `regression_text_checked_lost`, `regression_checked_text_changed`, `existing_output_unreadable` | WARN `ocr_text_changed` (unverified record re-OCR'd differently) |
| Output files | `output_missing`, `output_empty`, `output_malformed`, `output_stale` (older than the stage start) | — |

Data protection: OCR text is never edited; statuses are never raised or lowered by the runner; an existing record with a status above `ocr_unverified` or a `text_checked` value can only be replaced by an identical-or-better record. The runner only ever writes `ocr_unverified` records.

## Failure categories (report field `category`)
`input_unavailable`, `input_invalid`, `dependency_unavailable`, `cache_invalid`, `record_invalid`, `output_invalid`, `regression`, `subprocess_failed`, `timeout`, `exception`, `output_missing`, `output_empty`, `output_malformed`, `output_stale`; skips: `skipped_dependency`, `skipped_fail_fast`.

## Run report (`PYQ_WORK/run_reports/<pipeline>_<run-id>.json`, schema_version 1)
Top level: `schema_version, run_id, pipeline, arguments, started, ended, duration_s, overall_status (success|failed|aborted), exit_code, counts, failures, inventory, files, stages`. Paths are repository-relative (`<repo>`/`<work>` placeholders in messages); no absolute machine paths. Full child output is saved beside the report in `<report>_logs/`.

Counting rules: each stage has exactly one status; a failure appears once in `failures`. `failed_files` counts papers with at least one failed stage (diagnostic stages excluded); `processed_files + failed_files + not_run_files = input_files`; `generated_outputs` = papers whose output was published by this run; `missing_outputs = input_files − generated_outputs`; `validation_errors` counts individual ERROR findings behind failed stages, so it can exceed `failed_stages`.

Example from a real run (2 of 4 selected papers had no OCR cache; `--skip-ocr`):
```json
{"overall_status": "failed", "exit_code": 1,
 "counts": {"total_stages": 25, "successful_stages": 13, "failed_stages": 3, "skipped_stages": 9, "warnings": 0,
            "validation_errors": 3, "input_files": 4, "processed_files": 1, "failed_files": 3,
            "generated_outputs": 1, "missing_outputs": 3},
 "failures": [{"stage": "ocr_cache_check", "paper": "mains_2023_gs1", "category": "cache_invalid", "returncode": null,
               "error": "ocr_cache_missing: mains_2023_gs1: no OCR cache directory <work>/ocr_cache/mains_2023_gs1"}]}
```

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| exit 3, "Tesseract not found" | install Tesseract or set `TESSERACT`; use `--skip-ocr` to work from an existing cache |
| exit 3, "source PDF folder not found" | the PDFs are git-ignored; restore `Previous Year Question Papers/` or run `mains_validation.py --no-pdf-checks` |
| `pdf_changed` | the PDF differs from `docs/pyq/audit_data/pdf_audit.json`; re-audit deliberately, never edit the audit to silence it |
| `ocr_cache_wrong_source` | a cache directory belongs to another file; delete that one `ocr_cache/<paper_id>` folder and re-run |
| `regression_*` | the new extraction would overwrite better data; compare `PYQ_WORK/mains_candidates/<year>_<code>.json` with the published file and resolve by hand |
| `output_stale` / `output_missing` with exit code 0 from the child | the child did not write its output; read the log in `<report>_logs/` |
| exit 4 | runner bug or unwritable report path; the traceback is on stderr |
