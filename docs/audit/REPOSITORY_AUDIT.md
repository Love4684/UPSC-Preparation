# Repository audit (read-only) - UPSC-Preparation

- **Audit date:** 2027-01-02
- **Audited state:** branch `repo-audit-architecture`, created from upstream `Love4684/UPSC-Preparation` `main` at `5814b91` (merge of PR #3). The tree is byte-identical to the fork branch `pyq-topic-mapping` (`06ea85d`); `git diff HEAD FETCH_HEAD` is empty.
- **Scope rule:** nothing existing was modified. The only changes in this phase are the four new files in `docs/audit/`. Nothing is committed.
- **Method:** every figure below was recomputed on 2027-01-02 from the files in the working tree (JSON extraction, mapping, syllabus index, PDF audit data) and from fresh test runs. Earlier reports were not trusted.

## 1. Repository identity and git state

| Item | State |
|---|---|
| Upstream (target) | `Love4684/UPSC-Preparation`, `main` = `5814b91`; PRs #1, #2, #3 (from the fork) are merged |
| Fork | `lovekumar8884/UPSC-Preparation`; local `origin` points here |
| Fork `main` | **stale** at `c3686f6` (Initial commit). The three merged PRs never reached it. Branches `pyq-audit-and-ocr-pilot`, `syllabus-architecture`, `pyq-topic-mapping` exist on the fork |
| Root `README.md` | one line: `# UPSC-Preparation` |
| `.gitignore`, `.gitattributes`, CI config | **none** |
| Untracked | `Previous Year Question Papers/` - 121 PDFs, **663 MB**. Nothing stops `git add .` from committing it |
| Tracked files | 233 (143 extraction JSON, 14 mapping files, 8 analysis reports, 13 other `docs/` files, 29 `Syllabus/` files, 25 in `scripts/`, 1 root README) |
| Repo sizes | `docs/` 11 MB, `scripts/` 232 KB, `Syllabus/` 668 KB |

## 2. Inventory by area

| Area | Path | Contents | State |
|---|---|---|---|
| Official syllabus | `Syllabus/Official_Syllabus/` | 12 files + `official_clauses.json`: 164 clauses from UPSC Examination Notice No. 05/2026-CSE (dated 04.02.2026) | Complete for the 2026 notice. **Not the 2027 notice** |
| Detailed syllabus | `Syllabus/Detailed_Topic_Wise_Syllabus/` | 11 topic files + `topic_index.json`: 203 topics, 670 subtopics, 2,032 microtopics (microtopics have no IDs) | AI-organised; labelled as such. All 203 topics are `Not started` |
| Coverage matrix / register | `Syllabus/Syllabus_Coverage_Matrix.md`, `Syllabus_Source_Register.md` | generated matrix; 164/164 clauses mapped to at least one topic | Up to date (validator passes) |
| PYQ extraction | `docs/pyq/extracted/` | 77 Mains + 22 Prelims paper files | All `ocr_unverified` |
| PYQ mapping | `docs/pyq/topic_mapping/` | 9 group files (3,381 records), unmatched and low-confidence lists, `topic_coverage.json`, proposals | All `ai_mapped_unverified`; proposals not applied |
| PYQ analysis | `docs/pyq/analysis/` | 8 reports | Descriptive only; depend on unverified data |
| Quality reports | `docs/pyq/quality_reports/` | extraction quality (generated), pilot assessment, verification queue, syllabus architecture audit | Current |
| Earlier audits | `docs/pyq/REPO_AUDIT_REPORT.md`, `PDF_INVENTORY.md`, `OCR_PILOT_REPORT.md`, `PILOT_2026_Prelims_GS1_validation.md` | milestone-1 reports | Historical; partly superseded (see F-12) |
| 2026 Prelims GS-I | `docs/pyq/Prelims/GS_Paper_1/2026.md`, `docs/pyq/corrections/2026_prelims_gs1_transcription.json` | 100 questions transcribed by an AI reader from page images | Labelled "not yet human-verified" |
| Scripts | `scripts/pdf_extractor`, `pdf_validator`, `pyq_pipeline`, `syllabus_tools` | OCR, validators, extraction, mapping tools, syllabus tools | 24 Python files; 42 unit tests |
| **Study notes** | - | **none exist** | see section 6 |
| **Trackers / progress** | - | **none exist** outside the per-topic `Status:` field in the syllabus files | see section 6 |
| **Answer writing, essay, language, current affairs, interview material** | - | **none exist** | |

## 3. Recalculated PYQ numbers (previous figures checked)

| Figure | Previously reported | Recomputed 2027-01-02 | Method |
|---|---|---|---|
| Source PDFs present | 121 | **121** (11 years x 11 kinds; 663 MB) | glob on disk; `pdf_audit.json` agrees |
| Mains papers in extraction DB | 77 | **77** | `extracted/mains/*.json` |
| Prelims papers in extraction DB | 22 | **22** | `extracted/prelims/*.json` |
| Qualifying English and Hindi papers extracted | 0 | **0** (22 PDFs untouched beyond inventory) | |
| Mains records | 1,608 | **1,608**, all `ocr_unverified` | |
| Prelims records | 1,773 | **1,773**, all `ocr_unverified` | |
| Prelims question numbers expected / recovered / missing | 1,980 / 1,773 / 207 | **1,980 / 1,773 / 207** (recovery 89.5%) | `expected`, `found`, `missing` fields |
| Mains papers failing their own checksums | 21 | **21**: GS-IV 2016-2020, 2022, 2024, 2025 (8); Anthropology AN1 2016, 2018, 2021, 2022, 2025, 2026 and AN2 2016-2020, 2025, 2026 (13) | `problems` field non-empty |
| Mapped records | 3,381 (3,336 + 45 stems) | **3,381**, all `ai_mapped_unverified` | |
| Mapping confidence | 1,990 high / 1,173 medium / 173 low | **same** | |
| Unmatched | 44 | **44** | |
| Human-verified records of any kind | 0 | **0** | no record has `text_checked`; no status other than the two above exists |

The figures have not drifted. They are computed from files, not re-verified against the PDFs.

### Data-quality detail not in the earlier headline numbers

- **354 of 1,773 Prelims records (20%) carry `options_incomplete`**, so they cannot be used as MCQs yet. 2016 GS-I alone has 89 of 91 recovered records affected, which points to a systematic layout problem in that paper, not random noise.
- Other Prelims flags: 668 `roman_numeral_suspect`, 404 `footer_residue_removed`, 317 single-pass OCR, 49 table-in-stem (scrambled), 6 passes disagree, 100 `manual_transcription` (2026 GS-I).
- Mains flags: 570 records numbered by the fixed Anthropology template; 533 records sit in a paper that failed validation; 151 marks inferred from word limit; 63 marks not read; 44 `word_limit_not_read` (text tail may be cut).
- **No official answer keys** are in the repository. Prelims PYQs cannot be self-scored until the official UPSC keys are added from UPSC's own publication.
- Hindi text is not extracted anywhere. Hindi paragraphs of bilingual Mains papers were discarded by design.

## 4. Verification-status ledger (nothing promoted)

| Layer | Status now | What would be needed to change it |
|---|---|---|
| Question text (Mains, Prelims) | OCR, unverified | a person compares each record with its PDF page and sets `text_checked` |
| 2026 Prelims GS-I text | AI visual transcription, unverified | same |
| Marks / word limits | read, inferred or derived (see `marks_source`) | human check against the PDF |
| Paper-level checksums | structural validation only | not evidence of text accuracy |
| Topic mapping | AI judgement, unverified | human review of each mapping; the mapper worked from OCR text, not images |
| Syllabus topic lists | AI-authored organisation of official wording | human review; re-check against the CSE 2027 notice |
| Study status of all 203 topics | `Not started` | real study evidence per the completion rules in the roadmap |

## 5. Syllabus architecture summary

| Group | Topics | Subtopics |
|---|--:|--:|
| Exam rules (information only) | 14 | 23 |
| Prelims GS-I | 22 | 111 |
| Prelims CSAT | 8 | 28 |
| Qualifying papers A, B (and combined entries) | 13 | 30 |
| Mains Essay | 2 | 12 |
| Mains GS-I / II / III / IV | 23 / 26 / 26 / 11 | 88 / 87 / 78 / 35 |
| Anthropology Paper-I / Paper-II | 32 / 23 | 118 / 56 |
| Other (Mains general, optional header entries) | 3 | 4 |
| **Total** | **203** | **670** |

- PYQ evidence reaches every topic except 6 overview/purpose entries (`ES-SKL-01`, `G1-OVR-01`, `G2-OVR-01`, `G3-OVR-01`, `G4-OVR-01`, `G4-PRE-01`), none of which is examinable content. Evidence is thinner than it looks where Prelims numbers are missing.
- Architecture audit (regenerated, unchanged): 6 broad topics, 5 single-subtopic topics, 82 subtopics with at most one microtopic, 7 with only generic microtopics. Proposals are in `docs/pyq/topic_mapping/PROPOSED_SYLLABUS_CHANGES.md` and have not been applied.
- **Granularity consequence for trackers:** the unit that has a stable ID and is small enough to study and revise is the **subtopic (670)**; microtopics (2,032) are bullet text with no ID.
- Anthropology is the best-structured area (55 topics, 174 subtopics, 613 mapped questions) but has no notes, no diagram inventory, no thinker register and no answer-writing material yet.

## 6. What does not exist yet (compared with the stated goal)

Study notes of any kind; topic note template; trackers (master, Prelims, Mains, Anthropology, essay, language, current affairs, revision); MCQ bank; mock-test records; answer-writing material and evaluation rubrics; English writing error log; essay material; Hindi and English qualifying material (paper-A/B content, grammar, precis, translation); current-affairs system; interview preparation; revision scheduler; a meaningful root README. The `Syllabus/` and `docs/pyq/` folders are infrastructure for these; none of the learning content has been produced.

## 7. Scripts, tests and validation (run 2027-01-02)

| Check | Result |
|---|---|
| `python -m unittest discover -s scripts/pyq_pipeline/tests` | 23 tests, OK |
| `python -m unittest discover -s scripts/pdf_validator/tests` | 13 tests, OK |
| `python -m unittest discover -s scripts/syllabus_tools/tests` | 6 tests, OK |
| `python scripts/syllabus_tools/validate_syllabus.py` | 19 passed, 0 failed, **3 skipped** (verbatim-text, PDF hash and fresh-extraction checks need the notice PDF via `--pdf`; not run because the notice PDF is not in the repository) |
| `python scripts/syllabus_tools/audit_architecture.py` | runs; output identical to the committed report |
| Whole-corpus re-extraction | **not run** (needs Tesseract and the PDFs; out of scope for a read-only audit) |

Not covered by any test: validity of the committed JSON data (schema, unique IDs, status values, record counts vs the quality report), `analyze_mapping.py`, `merge_mapping.py` join logic, `run_corpus.py`, the OCR wrappers.

## 8. Findings

Severity: **P0** wrong or dangerous now; **P1** blocks the next milestone; **P2** should be fixed soon.

| ID | Sev | Finding | Evidence |
|---|---|---|---|
| F-01 | P0 | 663 MB of source PDFs sit untracked with no `.gitignore`; one `git add .` would commit them | `git status`; audit bytes sum |
| F-02 | P0 | Machine-specific defaults, including the user's Windows username, are hard-coded in 9 script files (Tesseract path, tessdata path, a session scratch directory used as cache) in a public repository | `ocr_columns.py`, `ocr_pages.py`, `extract_mains.py`, `ocr_lines.py`, `prelims_pages.py`, `run_corpus.py` |
| F-03 | P0 | 354 Prelims records have incomplete options, 207 question numbers are missing, 21 Mains papers fail their checksums, 44 questions are unmatched, and 0 of 3,381 records are human-verified. Downstream use (MCQ bank, frequency-based priorities) must carry these caveats | section 3 |
| F-04 | P0 | No official answer keys exist in the repository; any future MCQ bank or PYQ score built without them would be invented | none found |
| F-05 | P1 | The syllabus basis is Examination Notice 05/2026-CSE. The CSE 2027 notification was not yet published on 2027-01-02 (UPSC calendar reports notification 13.01.2027, Prelims 23.05.2027, Mains 20.08.2027 - dates from a web search of upsc.gov.in, not yet checked against the notice itself) | section 9 |
| F-06 | P1 | The fork's `main` is stale and lacks all merged work; working from it would lose three milestones | section 1 |
| F-07 | P1 | Qualifying language papers: syllabus entries exist but no PYQ text was extracted (22 PDFs) and no study material exists. Hindi Paper A eligibility and exemption rules are to be checked in the notice | |
| F-08 | P1 | Microtopics have no IDs; trackers and notes need a stable unit (subtopic) and a rule for microtopic-level notes | section 5 |
| F-09 | P1 | No data validator for the committed JSON; statistics in README/report files are written by scripts but counts are not asserted by any test | section 7 |
| F-10 | P1 | No `.gitattributes`; git warns that LF will become CRLF on Windows for generated files, which will create noisy diffs | git warnings |
| F-11 | P2 | Root README is one line; `docs/pyq/README.md` is the de-facto entry point | section 1 |
| F-12 | P2 | `docs/pyq/REPO_AUDIT_REPORT.md` is a milestone-1 document and partly stale (no syllabus or mapping layer); it should be marked historical, not rewritten | |
| F-13 | P2 | Some generated reports embed "read with care" banners correctly, but `docs/pyq/README.md` hand-copies headline numbers that will drift | |
| F-14 | P2 | Hindi text of bilingual Mains papers is not captured; needed only if Hindi-medium cross-checking is wanted | |

Subprocess handling was reviewed: Tesseract calls use `check=True` or check `returncode`; `run_corpus.py` propagates return codes; `audit_pdfs.py` records `pdftotext` return codes. No silent-failure pattern was found. The hard-coded paths above are the gap.

## 9. Exam calendar note (not verified against the notice)

A web search of upsc.gov.in returned: Civil Services (Preliminary) Examination 2027 - notification 13 January 2027 (another UPSC page lists 12 January for the Forest Service cycle), exam 23 May 2027; Mains 2027 from 20 August 2027 (five days). These come from UPSC's calendar dated 20.05.2026 and may change. **The roadmap must be rebuilt once the official 2027 notice is read**, including the Paper-A/B eligibility rules, number of attempts, and any change in syllabus wording.

## 10. What is already good

- Reproducible, tested syllabus pipeline with a verbatim-text check against the notice (when the PDF is supplied).
- Honest status vocabulary throughout; no record is falsely marked verified.
- Every PYQ record carries PDF path, page, flags and original OCR text next to normalised text.
- Unit tests pass; validators fail loudly on structural problems.
