# pdf_validator

| Script | Purpose |
|---|---|
| `audit_pdfs.py` | Read-only audit of the PDF collection (pages, hashes, text layer, images). Output feeds `docs/pyq/PDF_INVENTORY.md`. |
| `validate_prelims.py` | Validates OCR output of a Prelims MCQ paper and merges several OCR passes. |
| `clean_prelims.py` | Rule-based OCR clean-up with a change log and uncertainty flags. Output is **rule-cleaned, unverified**; use it to decide what needs an image check, not to certify text. |
| `tests/` | Unit tests: `python -m unittest discover -s tests` (run from this folder). |

## validate_prelims.py

```powershell
# 1. OCR English pages with several Tesseract page-segmentation modes (see ../pdf_extractor)
python ../pdf_extractor/ocr_pages.py "<paper.pdf>" work/paper eng
python ../pdf_extractor/ocr_columns.py work/paper eng 3 51 2 6
python ../pdf_extractor/ocr_columns.py work/paper eng 3 51 2 4
python ../pdf_extractor/ocr_columns.py work/paper eng 3 51 2 3
# 2. Validate (GS-I = 100 questions, CSAT = 80)
python validate_prelims.py work/paper --expected 100 --source "<paper.pdf>"
```

Output: `validation.json` (candidate questions with page and pass provenance, plus issues) and `validation.md`.
Exit code 0 = pass, 1 = needs review, 2 = no input.

Checks: missing numbers, missing options, short text, near-duplicates, passes that disagree, questions seen by only one pass.
The output is an OCR candidate list, **not** a verified question bank; every flagged item must be checked against the page image.

Known limits: numbers 1-6 at line start before option (a) are read as sub-statements; a question whose options are all lost can swallow the next few numbers; page footers such as `(9-A)` can leak into the last option; Mains papers (no options) are not handled yet.
