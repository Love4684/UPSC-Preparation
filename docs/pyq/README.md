# UPSC CSE PYQ database (2016-2026) - method, status and limits

This folder holds the previous-year-question (PYQ) corpus extracted from the 121 original PDFs in `Previous Year Question Papers/` (not tracked in git; never modified) and mapped to the syllabus architecture in `Syllabus/Detailed_Topic_Wise_Syllabus/`.

**Read this first: nothing here is human-verified.** Every extracted record has `status: ocr_unverified`; every topic mapping has `mapping_status: ai_mapped_unverified`. The only transcription that was corrected by visual reading is 2026 Prelims GS-I (`corrections/`), and that reading was done by the AI, not by a person. Use the data for orientation and search; check the wording against the PDF page (`pdf`, `pdf_page` fields) before quoting a question.

## Layout

| Path | Contents |
|---|---|
| `extracted/mains/<year>_<PAPER>.json` | 77 Mains papers (GS-I..IV, Essay, Anthropology I and II, 2016-2026), one record per question/part |
| `extracted/prelims/<year>_<GS1 or CSAT>.json` (+ `validator/`) | 22 Prelims papers, record per question with options |
| `topic_mapping/<GROUP>.json` | every record joined to its AI topic mapping (9 groups) |
| `topic_mapping/unmatched_questions.md`, `low_confidence_clusters.md`, `topic_coverage.json` | what did not fit the syllabus and where fits were forced |
| `topic_mapping/PROPOSED_SYLLABUS_CHANGES.md` | proposals only; no syllabus file was edited |
| `analysis/*.md` | year-wise distribution, topic frequency, repeated themes, earlier-vs-later shares, static vs current affairs, cross-paper overlap, topics with no evidence, uncertainty |
| `quality_reports/` | extraction quality (generated), pilot assessment, syllabus architecture audit, human-verification queue |
| `corrections/` | manual/AI visual transcription of 2026 Prelims GS-I |
| `audit_data/`, `PDF_INVENTORY.md`, `OCR_PILOT_REPORT.md` | earlier milestone (PDF audit, OCR pilot) |

## Record fields (extracted)

`qid` (e.g. `2024-M-GS2-Q03`, `2024-M-AN1-Q02-a`, `2025-P-GS1-Q014`), `year`, `paper`, `number`, `part`, `section`, `is_stem`, `text_ocr` (raw OCR, never edited), `text_body`/`text_normalized` (mechanical cleanup, with a `normalizations` log), `text_checked` (always `null` - reserved for human verification), `marks` + `marks_source` (`read`, `inferred_from_word_limit`, `inferred_from_position`, `inherited_from_stem`, `scheme`), `word_limit`, `options_ocr` (Prelims), `pdf`, `pdf_page`, `ocr_min_conf`, `flags`, `status`.

Mapping adds `primary_topic`, `secondary_topics` (max 3), `dimension` (`static` / `current_affairs` / `mixed`), `theme`, `confidence`, `unmatched` + `unmatched_note`, `text_issue` (`ocr_partial` / `ocr_unreadable`), `reason`, `mapping_status`.

## Method

1. **Pilot first**, then scale (see `quality_reports/PILOT_ASSESSMENT.md`).
2. **Mains**: 300-dpi render, English-only Tesseract (`--psm 6`) per page; Hindi paragraphs come out as low-confidence Latin noise and are used to detect and drop Hindi blocks. Layout rules rebuild numbering, parts, marks and word limits; each paper is then checked against its own checksums (20 questions; GS marks sum 250; Anthropology 50 per question; Essay 4+4; GS-IV 12 questions).
3. **Prelims**: column-split OCR with two page-segmentation passes merged by `scripts/pdf_validator/validate_prelims.py`; English pages picked by a function-word classifier.
4. **Mapping**: AI reading of each question against the per-paper topic list (judgement, not keyword matching), validated mechanically by `validate_mapping.py` (IDs exist, one record per question, unmatched have notes, no primary on stems).
5. **Analysis**: counts computed by script from the mapped files (`analyze_mapping.py`).

## Headline numbers (see the reports for detail)

- Papers processed: 77 Mains + 22 Prelims = 99 papers, 2016-2026. 56 of 77 Mains papers pass all their own checksums; 21 are FLAGGED (mostly GS-IV structure and Anthropology marks). 
- Prelims: 1,773 of 1,980 question numbers recovered (89.5%); 207 are missing (worst: 2024 GS-I 67/100, 2020 GS-I 73/100, 2019 CSAT 56/80).
- Mapped: 3,336 questions/parts (plus 45 stem/instruction lines): 44 unmatched (3 of them have empty OCR), 136 matched with low confidence, 158 flagged `ocr_partial` and 8 `ocr_unreadable`.
- **Not extracted**: the Qualifying English and Indian-language (Hindi) papers (22 PDFs). They carry no syllabus-topic content and are not part of the merit ranking, so no OCR was run beyond the inventory.

## Limits that matter

- Frequency is history, **not prediction**. Counts of Prelims are undercounts (missing numbers) and several Prelims records merge neighbouring questions.
- Mains word-limit/marks are sometimes derived, never silently: see `marks_source`. 44 of 660 GS-I..III records have `word_limit_not_read` (the English tail may be cut short).
- Anthropology marks for some questions were derived from the fixed 50-mark layout (`numbered_by_fixed_template`).
- The AI mapper placed CSAT comprehension questions from the question wording alone because the passages were lost in OCR.
- AI model answers do not exist in this database and must never be presented as UPSC keys.

## Re-running

```powershell
python scripts/pyq_pipeline/run_corpus.py mains      # needs Tesseract and the PDFs
python scripts/pyq_pipeline/run_corpus.py prelims
python scripts/pyq_pipeline/quality_report.py
python scripts/pyq_pipeline/merge_mapping.py <mapping work dir>
python scripts/pyq_pipeline/analyze_mapping.py
python -m unittest discover -s scripts/pyq_pipeline/tests
```

## Added 2027-01-02
- [verification_register.json](verification_register.json): owner attestation (blanket, no record-level evidence, changes no status), AI reviews, AI transcription.
- [corrections/ai_visual_corrections.json](corrections/ai_visual_corrections.json): 11 AI page-image corrections, original OCR kept, `ai_reviewed`, not human-verified.
- [extracted/qualifying/](extracted/qualifying/): page-level OCR of the 22 qualifying papers (not split into questions).
- [analysis/subject_wise_distribution.md](analysis/subject_wise_distribution.md): Prelims subject-wise, Anthropology topic-wise, cross-paper mapping check.
- Paper-wise counts: [docs/quality/PYQ_PAPER_QUALITY_REPORT.md](../quality/PYQ_PAPER_QUALITY_REPORT.md).
- [MAINS_PIPELINE.md](MAINS_PIPELINE.md): running the Mains pipeline, exit codes, validation rules, run-report schema, troubleshooting.
