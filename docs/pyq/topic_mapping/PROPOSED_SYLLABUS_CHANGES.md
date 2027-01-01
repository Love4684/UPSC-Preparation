# Proposed syllabus-architecture changes (NOT applied)

Source: unmatched and low-confidence PYQ mappings plus `quality_reports/syllabus_architecture_audit.md`. All evidence is AI-mapped and unverified, so **no file under `Syllabus/` was edited and the coverage matrix was not changed**. A proposal should be adopted only after a human confirms (a) the question text against the PDF and (b) that the official syllabus wording supports the addition. New subtopics below are AI elaboration under existing official clauses, not new official clauses.

Evidence counts are questions that mapped as unmatched or low-confidence forced fits in this corpus.

## A. Missing subtopics (strongest evidence)

| Proposed subtopic | Where | Evidence (qids) | Note |
|---|---|---|---|
| Astronomy and space-science basics (light-year, stars, nebulae, Cepheids, planetary missions) | Prelims science or GS-III S&T | 2021-P-GS1-Q076, 2023-P-GS1-Q056, 2024-P-GS1-Q032, 2017-M-GS1-Q05 | four unmatched across 2017-2024 |
| Basic microeconomics (demand, opportunity cost, free goods) | Prelims economy | 2018-P-GS1-Q047, 2021-P-GS1-Q004 | plus low-confidence corporate-finance items (capital vs revenue, fixed vs working capital) |
| Political theory concepts (liberty, law, rule of law, democracy's virtues) | Prelims polity | 2017-P-GS1-Q042, 2018-P-GS1-Q040 | |
| Social capital, trust and distributive justice | GS-IV ethics / Prelims economy | 2023-M-GS4-Q06-b, 2017-M-GS4-Q07-b, 2019-P-GS1-Q080 | same concept in three papers |
| Tribal and nomadic/pastoral communities: youth dormitory, social institutions, nomadic and semi-nomadic groups | Anthropology Paper II | 2018-M-AN2-Q05-a, 2019-M-AN2-Q07-c, 2022-M-AN2-Q05-c | also low-confidence multiculturalism item 2021-M-AN2-Q05-c |
| Ethics and digital technology in anthropological research (AI, genetics); digitisation of rural economy | Anthropology Paper II | 2024-M-AN2-Q04-a, 2024-M-AN2-Q01-a | both 2024 |
| Recent legislation on public examinations / criminal-law reform philosophy (BNS) | GS-II / GS-IV | 2024-M-GS2-Q11, 2024-M-GS4-Q04-b | current-affairs dependent |
| Global order trends (waning globalisation, sovereign nationalism); maritime geopolitics (South China Sea) | GS-II IR / GS-I | 2025-M-GS2-Q10, 2016-M-GS1-Q16 | |
| Water-conservation missions; crop insurance and farm risk; mob violence / public order | GS-III | 2020-M-GS3-Q08, 2016-M-GS3-Q10, 2017-M-GS3-Q19 | probably belong to existing subtopic wording, not new topics: check the nearest existing subtopic first |
| Historical sources: foreign travellers' accounts; early-medieval dynasties (Pala) | GS-I / Prelims history | 2018-M-GS1-Q02, 2020-M-GS1-Q02 | |
| National symbols and Flag Code; historical places and present location; regions of India (Bundelkhand, etc.); locational map-work | Prelims polity/history/geography | 2023-P-GS1-Q084, 2020-P-GS1-Q097, 2016-P-GS1-Q094, 2018-P-GS1-Q029 | |
| Geospatial technology (GIS, RS, AI, drones) in planning; cryptocurrency and society | GS-I / GS-III | 2025-M-GS1-Q15, 2021-M-GS1-Q19 | |
| Abstract themes for essays (irony, expression, reason and logic) | Essay | 2022-M-ESSAY-B3, 2023-M-ESSAY-B2, 2026-M-ESSAY-A1 | add to the `ES-THM-01` theme list; the essay group is a theme bank, not a syllabus |

Recurring low-confidence themes under Anthropology Paper I (totemism/clan religion, glottochronology, linguistic relativity, contemporary ethnography approaches; non-Indian scholars in Paper II) suggest those subtopics need clearer microtopics; see `low_confidence_clusters.md`.

## B. Architecture-audit findings (mechanical, from `audit_architecture.py`)

- Broad topics to consider splitting: `P1-CUR-01`, `P1-HIS-02`, `P1-POL-01`, `ES-THM-01`, `G1-MOD-01`, `AN1-C6`.
- Single-subtopic topics that may merge: `QL-IL-04`, `QL-N1-01`, `QL-N2-01`, `AN2-C8.2`, `AN2-C9.2`.
- 82 subtopics have at most one microtopic; 7 contain only generic microtopics.
- Lexical clause gaps reported by the audit are mostly false positives; `AN1-C5.2` lacks the explicit phrase "tribal and peasant societies".

## C. CSAT

CSAT mappers had to place calendar and clock puzzles, cryptarithms, puzzle-style arithmetic and Venn word problems in nearest subtopics (`CS-LOG-01.3`, `CS-NUM-01.3`, `CS-NUM-01.4`, `CS-DEC-01.3`). If the Master Books will cover CSAT, add subtopics for calendar/clock problems and for puzzle-style quantitative reasoning.

## D. Evidence not yet usable

Six topics have no PYQ evidence at all, but these are overview/purpose entries (`G1-OVR-01` ... `G4-PRE-01`, `ES-SKL-01`) that are not examinable content. Topics whose Prelims evidence looks thin may reflect the 207 missing Prelims numbers.
