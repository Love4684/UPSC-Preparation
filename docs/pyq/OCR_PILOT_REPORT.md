# OCR Pilot Report (Milestone 1, Phase 1)

Date: 2026-12-28. Pilot only: no paper has been converted to the question bank. OCR output lives in a scratch folder outside the repository and is not committed. Source PDFs were not modified.

## Tooling installed

| Tool | Version | Notes |
|---|---|---|
| PyMuPDF | 2.3 | `pip install --user pymupdf`; renders pages to 300 dpi grayscale PNG |
| Tesseract | 5.4.0 (UB-Mannheim build) | via `winget`; installed under the user profile |
| `eng` model | bundled | |
| `hin` model | `tessdata_best` from the official `tesseract-ocr` GitHub repo | stored in `C:\Users\Love.Kumar\tessdata` (outside the repo). Download needed `curl --ssl-no-revoke` because this network blocks certificate-revocation checks; the certificate itself was still validated. |

Scripts added: [`scripts/pdf_extractor/ocr_pages.py`](../../scripts/pdf_extractor/ocr_pages.py) (render + OCR) and [`scripts/pdf_extractor/ocr_columns.py`](../../scripts/pdf_extractor/ocr_columns.py) (two-column OCR).

## Pilot papers and what was measured

| Paper | Pages OCR'd | Why chosen |
|---|---|---|
| 2026 Prelims GS Paper I | 56 (all), column pass on the 25 English pages | dense MCQs, two columns |
| 2019 Anthropology Paper I | 6 (all) | Mains optional, bilingual |
| 2016 GS Paper II | 6 (all) | oldest scan style (strip-built pages) |

Question counts were checked only for the Prelims paper (expected 100). The Mains papers were judged by reading the output, not by a count.

## Findings

1. **Rendering works for every scan style.** PyMuPDF renders the 2016 strip-built pages as normal full pages, so no manual strip reassembly is needed.
2. **English OCR is good on clean scans** (2019 and 2026 samples read correctly), but not perfect: `Q4` came out as `Q@4`, `Q8` as `Qs.`, `Q9` as `Qo.`, `Q11` as `Qll.`.
3. **Marks are the weak point.** In 2016 GS-II, `12½` was read as `122`, `12-`, `12+`, `ws`. In the 2019 Anthropology page with Hindi+English OCR, `15` became `उठ`, `क्ठ` or `5`. Marks and word limits cannot be trusted from OCR alone and need a check against the page image.
4. **The 2026 Prelims booklet alternates languages by page.** Odd pages (3, 5, ... 51) are English and even pages are Hindi, each in **two columns**. Whole-page OCR interleaves the two columns. With plain page OCR, only 68 of 100 question numbers were recognisable. Splitting each page into left and right columns improved that to 84, and switching to Tesseract mode `--psm 6` (which keeps bold question numbers attached to their text) improved it to **91 of 100**. Still missing: Q7, 8, 10, 14, 15, 29, 30, 32, 44. These numbers are not yet recovered, so the 2026 GS-I paper is **not** validated as complete. Note that Q1-5 are also counted from statement numbers ("1.", "2." inside a question), so that count may be slightly inflated. Option letters found: (a) 97, (b) 99, (c) 89, (d) 98, against 100 expected each.
5. **Hindi OCR works with `hin+eng`** and gives readable Devanagari (e.g. the 2019 Anthropology question text), but with the English model alone Hindi lines become Latin-looking noise. Hindi is therefore a separate pass, not something to leave to a single run.
6. **Speed.** About 8 seconds per page (render + one OCR pass) on this machine, measured on small test runs; slower when two jobs ran together. The whole corpus (1,619 pages) is roughly 3-4 hours of single-threaded time for one pass, more for English + Hindi + column passes. It can be parallelised.
7. **Show-through.** Prelims pages show faint bleed-through from the reverse side. It did not visibly disturb the English OCR but may add stray characters.

## What this means for the conversion plan

- Per-paper layout settings are needed (single column for Mains, two columns for Prelims) rather than one global setting.
- Use two passes: `eng` for English text and numbers, `hin+eng` for the Hindi text. Compare the number sequences from both.
- Run `--psm 6` and `--psm 4` and merge, then use a validator to find gaps in numbering (the 9 missing Prelims numbers above would be flagged automatically).
- Anything the validator cannot resolve (missing numbers, marks, options) gets a human check against the page image. Nothing is silently dropped.
- Prelims answers: the PDFs are question papers only. They do not contain an official answer key, so answers must come from the UPSC key (to be sourced and cited) or be labelled as AI-derived and unverified.

## Validator result (2026 Prelims GS-I, English pages)

[`scripts/pdf_validator/validate_prelims.py`](../../scripts/pdf_validator/validate_prelims.py) merges three OCR passes (Tesseract `--psm` 6, 4 and 3, two-column split) and checks the result. Full report: [PILOT_2026_Prelims_GS1_validation.md](PILOT_2026_Prelims_GS1_validation.md).

| Pass | Questions recovered (of 100) |
|---|--:|
| psm 3 | 82 |
| psm 4 | 91 |
| psm 6 | 90 |
| **Merged** | **94** |

- **Still missing:** Q9, 10, 14, 15, 32, 44. **Result: FAIL**, correctly: the paper is not yet usable.
- **Also flagged:** 10 questions with a missing option, 1 where passes disagree, 5 seen by only one pass. In total 17 of 100 questions need a human look.
- **A hazard the validator caught:** when a pass separates a question number from its text, it attaches the *neighbouring* question's text to that number (Q19 got Q18's text). The merge now prefers parses where the number line carries text, and the duplicate check flags the rest. Q18-20 were spot-checked by hand and are now correct.
- **Tests:** 11 unit tests pass (synthetic cases: gaps, sub-statements, OCR digit confusions, merge recovery, duplicates, usage error).
- **Limits:** only the 2026 GS-I English pages were run. Prelims only (Mains papers have no options and need a separate validator). Q20's text picked up a page-footer fragment `A)`.

## Clean-up of the 2026 Prelims GS-I text

What happened, in order:

1. **First fix (21 questions).** The 21 questions the validator flagged were transcribed from the page images.
2. **Noise clean-up attempt.** [`clean_prelims.py`](../../scripts/pdf_validator/clean_prelims.py) applies mechanical rules (strip footers and stray symbols, repair `1;`/`L.` statement numbers, split glued codes like `2and`, cut text that ran into the next question) and flags what it cannot settle.
3. **What that revealed.** The earlier "PASS" was too generous. It counted a question as complete when options a-d existed, but 46 of the remaining 79 OCR questions carried noise, and several had swallowed their neighbours: Q6's last option contained Q7 and Q8, and Q28's contained Q29 and Q30. Part of this was a parser bug (wrapped option lines were attached to the stem); that is fixed and covered by a unit test. The cleaner then flagged 45 questions as uncertain, but its "auto-cleaned" label for the other 34 was unreliable too: reading them showed garbled options (`. 7301) 2-and 3`), merged characters (`Both1land2`) and leaked footers.
4. **Outcome.** All 100 questions are now transcribed from the page images into [`corrections/2026_prelims_gs1_transcription.json`](corrections/2026_prelims_gs1_transcription.json), and the Markdown file [`Prelims/GS_Paper_1/2026.md`](Prelims/GS_Paper_1/2026.md) is built from it (printed wording and numbering, page reference per question, tables as Markdown tables, no answers). OCR is therefore used for locating and cross-checking, not as the text source.

**Cross-check.** Each transcription was compared with the best OCR pass (word-level similarity, median 0.92). The differences found were all OCR misreads (for example `talugdars`, `ajoyous`, `finance` for `To investigate`); none pointed to a transcription error. This catches only errors where OCR happened to be right, so it is supportive evidence, not proof.

**Limits, stated plainly.**
- The transcription was done by an AI reader and is **not independently human-verified**. A human spot-check of the paper against the PDF is still required; the Markdown file says so in its header.
- Italics, superscripts and typographic quote styles from the printed paper are not preserved exactly (for example `4th` is written as plain text).
- The cleaner (`clean_prelims.py`) is **not** reliable enough to certify text as clean on its own; its output should be treated as "rule-cleaned, unverified".
- This approach (read each page image) does not scale to the other ten years of Prelims and the CSAT papers by hand. For those, the next step is better automatic segmentation (one OCR region per question), with image checks only for what the validator flags.
- The PDF has no answer key, so no answers are recorded.

## Not done / not verified

- Question counts for the Mains and Anthropology pilots were not machine-checked.
- Only 2026 Prelims GS-I English pages were counted and validated; its Hindi pages were not examined beyond a keyword check.
- Hindi text of the 2026 Prelims paper, and every other paper.
- Only one Markdown question file exists (2026 Prelims GS-I). The other 120 papers have none.
- Nothing has been committed.
