# Pilot assessment and scale-up decision

The milestone rule was: no bulk OCR without a pilot and a quality assessment. Pilots were run on the three papers named by the brief before the corpus was processed.

| Pilot | Result | Decision |
|---|---|---|
| Mains GS-II 2024 (English-only OCR, `--psm 6`) | 20/20 questions, consecutive numbering, marks sum 250; Q1-Q15 compared visually with the PDF page: text matched OCR exactly | Scale to GS-I/II/III |
| Anthropology Paper I/II 2024 | 30 records each, 50 marks per question; Q7-Q8 of Paper I matched visually | Scale, using fixed 30-item template where count matches, flagging when not |
| Prelims GS-I 2025 (page 3, Q1-Q6) | all six found structurally, but each had at least one OCR defect: roman numerals (`Il`, `Ml`, `IT`), garbled option label, scrambled table, footer residue | Scale only with normalisation log, flags and second pass; treat Prelims as lower quality than Mains |
| Mains GS-III 2017 page 3 (7 questions, later check) | 6/7 exact; Q8 tail "(Answer in" truncated | Added `word_limit_not_read` flag |

Speed: Mains English OCR about 11 s per four pages; Prelims about 2 min per paper with five parallel jobs.

**Decision.** Scale to all years for Mains (English text is reliable) and Prelims (with the limits below). Hindi text is not OCR'd (tessdata Hindi was not used); bilingual papers are read from the English paragraph.

## What the pilots did not prove

- The visual checks were made by the AI reading page images. They are spot checks on roughly 35 questions, **not** human verification and not a sample that supports an error rate for 3,381 records.
- No number in this report is an accuracy percentage for the whole corpus. The measurable figures are the paper-level checksums in `EXTRACTION_QUALITY.md`.

## Defects found in the pilots and how they were handled

| Defect | Handling |
|---|---|
| Marks misread (1 for 10, 16 for 15) | scheme validation; derive from word limit/position/total, record `marks_source` |
| Hindi tail OCR'd as English fragments | fragment merge rules |
| Anthropology Q1 numbering lost | fixed template, flag |
| 2016 instruction paragraph counted as question | pattern fix; marks derived from instruction (`250/N`, 200 words) |
| Roman numerals read as question numbers (Prelims) | `ROMAN_LIKE` guard |
| Options inline or with garbled labels | inline split, labels assigned by sequence, note logged |

## Remaining uncertainty

See `EXTRACTION_QUALITY.md` (per-paper table) and `analysis/ocr_and_mapping_uncertainty.md`.
