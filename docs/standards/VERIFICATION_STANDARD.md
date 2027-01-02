# Verification standard

Extraction statuses: `ocr_unverified` → `ai_reviewed` → `human_verified`. Mapping statuses: `ai_mapped_unverified` → `ai_reviewed` → `human_verified`.

- `human_verified` needs `verified_by`, `verified_on` and `text_checked` on the record.
- **Never downgrade** an existing status. CI compares with the base branch (`scripts/quality/repo_checks.py: check_no_downgrade`).
- **Never overwrite original OCR text.** Corrections live in a separate layer (`docs/pyq/corrections/`) and keep the `ocr_value`.
- AI visual checks are `ai_reviewed` at most.
- The owner's blanket confirmation (`docs/pyq/verification_register.json`) is preserved as a recorded statement. It has no record-level evidence, so it does not change any record status and must not be used to invent verifier names or dates.
- Fact marks in chapters: V1 (checked against a named source on the stated date) or V0 (not re-checked).
