# Topic mapping

Each extracted question or part is mapped to one **primary** syllabus ID (subtopic `X-1.2` or topic `X-1`), up to three **secondary** IDs, a static/current-affairs `dimension`, a free-text `theme` (used for repeated-theme analysis), a `confidence` (`high`/`medium`/`low`) and a one-line `reason`. Questions that fit no topic are `unmatched` with a note; they are **not** forced.

Status of every mapping: `ai_mapped_unverified` (AI reading of the OCR text; the mapper did not see the PDF image). Passages of CSAT comprehension items were lost in OCR, so those are mapped by question type.

| Group file | Records |
|---|--:|
| PRE_GS1 | 996 |
| PRE_CSAT | 777 |
| GS1 / GS2 / GS3 | 220 each |
| GS4 | 203 |
| ESSAY | 88 |
| AN1 / AN2 | 328 / 329 |

Totals: 3,381 records = 3,336 questions/parts + 45 stems. Confidence: 1,990 high, 1,173 medium, 173 low (136 matched + 37 unmatched). `text_issue`: 158 `ocr_partial`, 8 `ocr_unreadable`.

Mapping validity is checked mechanically (`scripts/pyq_pipeline/validate_mapping.py`: IDs exist, one record per question, no primary on stems, unmatched has a note). That proves consistency, not correctness of the judgement.

Files: `unmatched_questions.md`, `low_confidence_clusters.md`, `topic_coverage.json` (per topic/subtopic counts), `PROPOSED_SYLLABUS_CHANGES.md`.
