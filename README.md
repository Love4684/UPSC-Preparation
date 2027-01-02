# UPSC-Preparation — CSE 2027 learning repository

A working repository for UPSC Civil Services Examination 2027 preparation: the official syllabus in machine-readable form, ten years of previous-year-question (PYQ) data with honest verification status, an AI-drafted Master Book (two pilot chapters so far), evidence-based trackers, and the scripts and checks that keep all of it consistent.

> **Everything that is AI-made is labelled as AI-made.** PYQ text is OCR-extracted and not human-verified; topic mapping is AI-made; Master Book chapters are AI drafts. Nothing here is an official UPSC or government document or an answer key.

## 1. Current status (2027-01-02)
| Area | State |
|---|---|
| Official syllabus (Notice 05/2026-CSE) | Done: 164 clauses, 203 topics, 670 subtopics |
| PYQ extraction 2016–2026 | Done with known gaps; statuses `ocr_unverified` (see section 8) |
| PYQ topic mapping and analysis | Done; AI-mapped, unverified |
| Master Book | **2 pilot chapters of 647 study subtopics** (AI drafts) |
| Trackers | Generated; learner progress is empty |
| CI and quality checks | In place (section 14) |

## 2. Purpose and learner profile
Built for one aspirant: B.Tech CS/IT, working full time, 4–5 hours a day, Anthropology optional, wants simple Hindi explanations with English exam terminology, Mains answers in English, English needs improvement.

## 3. Exam structure (details in the syllabus folder)
Prelims (GS-I 100 questions × 2 marks; CSAT qualifying at 33%) → Mains (Qualifying Paper-A Indian language and Paper-B English, Essay, GS-I to GS-IV, two Anthropology papers) → Interview. Dates from the UPSC calendar recorded in the source register: Prelims 23 May 2027, Mains from 20 August 2027. The CSE 2027 notice had not been published on 2027-01-02.

## 4. Repository map
| Path | Contents |
|---|---|
| [Syllabus/](Syllabus/README.md) | Official syllabus, detailed topic-wise structure, coverage matrix, source register |
| [docs/pyq/](docs/pyq/README.md) | Extracted PYQs, topic mapping, analysis, corrections, verification register |
| [docs/quality/](docs/quality/PYQ_PAPER_QUALITY_REPORT.md) | Paper-wise quality report and final reports |
| [docs/audit/](docs/audit/REPOSITORY_AUDIT.md) | Earlier read-only audit, gap analysis and roadmap |
| [docs/standards/](docs/standards/README.md) | Quality, citation, verification, naming, structure, completion, PYQ-accuracy, revision standards |
| [Master_Book/](Master_Book/README.md) | AI-drafted chapters, templates, index |
| [Trackers/](Trackers/README.md) | Progress tracking and logs |
| [scripts/](scripts/README.md) | Pipeline, validators, generators, tests |
| `Previous Year Question Papers/` | Source PDFs — **kept locally, git-ignored, never committed** |

## 5. Syllabus
Verbatim official wording lives in `Syllabus/Official_Syllabus/`; the AI study structure (topics, subtopics, microtopics) in `Syllabus/Detailed_Topic_Wise_Syllabus/`. Compare a future notice clause by clause with `python scripts/syllabus_tools/compare_notices.py`.

## 6. PYQ corpus
77 Mains and 22 Prelims papers extracted, plus 22 qualifying papers (page-level OCR only, not split into questions). See [PYQ README](docs/pyq/README.md).

## 7. Topic mapping and analysis
3,381 mapped records; year-wise, topic-wise, subject-wise, repeated-theme, emerging/declining and cross-paper reports in [docs/pyq/analysis/](docs/pyq/analysis/year_wise_distribution.md), including [subject-wise and Anthropology distribution](docs/pyq/analysis/subject_wise_distribution.md). Frequencies describe the past; they are not predictions.

## 8. PYQ verification status
Every record is `ocr_unverified` (extraction) and `ai_mapped_unverified` (mapping), except 11 AI visual corrections kept in a separate layer (`ai_reviewed`, not human-verified). The repository owner has stated that earlier work was human-verified; that statement is preserved in the [verification register](docs/pyq/verification_register.json) without record-level evidence and changes no status. Known defects: 207 Prelims question numbers missing, 354 Prelims records with incomplete options, 21 Mains papers failing checksums, 44 unmatched questions. Details: [paper-wise report](docs/quality/PYQ_PAPER_QUALITY_REPORT.md).

## 9. Master Book
[Master_Book/](Master_Book/README.md): structure for every paper; pilots: [Right to Equality (Arts. 14–18)](Master_Book/01_Prelims_GS1/Polity/P1-POL-01.2_right_to_equality_articles_14_18.md) and [Classical evolutionism](Master_Book/07_Anthropology/Paper_1/AN1-C6.1_classical_evolutionism.md). Both are partly source-checked; read their `verification_summary`.

## 10. Trackers
[Master tracker](Trackers/MASTER_TRACKER.md), [next action](Trackers/NEXT_ACTION.md), [revision schedule](Trackers/Revision_Schedule.md). Status comes from evidence, never from a file existing.

## 11. Standards
See [docs/standards/](docs/standards/README.md).

## 12. Scripts and pipeline
`scripts/pyq_pipeline/run_corpus.py` rebuilds the corpus and now exits non-zero when any stage fails. OCR needs Tesseract (env vars in [scripts/README.md](scripts/README.md)); the checks and tests do not.

## 13. Setup
```powershell
python -m pip install -r requirements.txt
python -X utf8 scripts/quality/run_all_tests.py
```

## 14. Quality checks and CI
`.github/workflows/ci.yml` runs all test suites, the syllabus validator, repository consistency checks (schema, IDs, marks, links, no status downgrade, portability), tracker and chapter validation and generated-file freshness.

## 15. Daily use
Open [NEXT_ACTION](Trackers/NEXT_ACTION.md) → read one chapter → recall questions → record review in `Trackers/progress.json` → revise on the schedule.

## 16. Known limitations
OCR errors; AI mapping uncertainty; Prelims recovery incomplete; qualifying papers not split into questions; 19 low-quality qualifying pages; two chapters only; official Constitution text not machine-verified (see the Polity chapter).

## 17. Not yet done
Remaining Master Book chapters; human verification of PYQs; CSAT and language templates; current-affairs notes; mock-test data; CSE 2027 syllabus comparison (notice not yet out).

## 18. Contributing workflow
Work on a branch, open a PR to `main`, never push to `main`, do not commit source PDFs or OCR work files, never downgrade a verification status.

## 19. Related repository
`Love4684/Hello-JAVA` was used as a read-only reference and is not modified here.

## 20. Disclaimer
Study aid. Verify facts against primary sources. No affiliation with UPSC or the Government of India.
