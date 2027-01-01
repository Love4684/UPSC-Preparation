# What a human must verify first

Nothing has been human-verified. Suggested order (highest value for the next milestone):

1. **Flagged Mains papers** (21 of 77: 8 GS-IV + 13 Anthropology) - list in `EXTRACTION_QUALITY.md` (status FLAGGED): GS-IV 2016-2020, 2022, 2024, 2025; Anthropology 2016-2022, 2025, 2026 (13 papers; mostly marks/numbering).
2. **Prelims gaps** - 207 missing question numbers; worst papers 2024 GS-I (33 missing), 2020 GS-I (27), 2019 CSAT (24), 2018 CSAT (19), 2021 CSAT (18), 2016 CSAT (16), 2017 GS-I (15). Use the official PDFs; do not reconstruct from memory.
3. **Unreadable/empty records**: `2017-P-GS1-Q008`, `2017-P-GS1-Q080`, `2024-P-GS1-Q017`, `2024-P-GS1-Q097`, `2019-P-CSAT-Q038`, `2025-P-CSAT-Q033` and the other `ocr_unreadable` records.
4. **Records flagged `word_limit_not_read`** (44 in GS-I..III) - check the tail of the question.
5. **Mapping** - start with the 44 unmatched and the 136 low-confidence records, then sample 5% of the rest per paper. Set `text_checked` and a new `mapping_status: human_verified` only after checking against the PDF page.
6. **Prelims answer keys** are not in this database (the PDFs are question papers). Do not add AI-derived answers as keys.
