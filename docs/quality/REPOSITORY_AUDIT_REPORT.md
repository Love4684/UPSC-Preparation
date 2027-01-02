# Repository audit report (2027-01-02)

Base: upstream `main` at `9d031a6` (includes merged PR #4, the earlier read-only audit in `docs/audit/`). Branch: `feature/upsc-2027-master-book-foundation`.

## 1. Scope and method — what was and was not reviewed
- **Automated, whole repository:** every tracked/untracked non-ignored file was counted and the data files were validated by `scripts/quality/run_quality_checks.py` (schema, IDs, marks, links, portability, status consistency).
- **Manual review:** only the files that this work touched or depended on were read by hand (pipeline scripts, corrections layer, pilot PYQ pages, new documents). **I did not read every file manually**, and this report does not claim so. The 121 source PDFs were not re-read; 10 PYQ pages were compared with page images (AI visual check, not human verification).

## 2. Inventory (recomputed 2027-01-02, git-visible files excluding ignored paths)
| Measure | Count |
|---|---|
| Files (excluding the ignored PDF folder) | 351 before the final report files were added |
| By type | 163 `.json`, 140 `.md`, 44 `.py`, 1 `.yml`, 1 `.txt`, 2 others |
| By top folder | docs 218, scripts 46, Master_Book 39, Syllabus 29, Trackers 14 |
| Source PDFs on disk (ignored) | 121 (about 663 MB), none tracked |
| PYQ | 77 Mains + 22 Prelims papers; 1,608 Mains + 1,773 Prelims records (3,381 mapped); 22 qualifying papers (page-level) |
| Syllabus | 164 clauses, 203 topics, 670 subtopics, 2,032 microtopics |

## 3. Issues found
| # | Severity | Where | Issue | Status |
|---|---|---|---|---|
| 1 | High | `scripts/pyq_pipeline/run_corpus.py` | Always returned 0; ignored the return code of `build_prelims_records.py`; never checked other stages | **Fixed**, 16 tests |
| 2 | High | repo root | No `.gitignore`; 663 MB of PDFs untracked and one `git add .` away from a commit | **Fixed** |
| 3 | Medium | 6 scripts | Hard-coded `C:\Users\<name>\...` Tesseract/work paths | **Fixed** via `scripts/common/ocr_config.py` (env vars / PATH) |
| 4 | Medium | repo | No CI | **Fixed** (`.github/workflows/ci.yml`) |
| 5 | Medium | `README.md` | Root README was empty | **Fixed** |
| 6 | Medium | repo | No consistency checker for data, links, status downgrades | **Fixed** (`scripts/quality/`, 42 tests) |
| 7 | Medium | `2018-P-GS1-Q045` | OCR options merged with Q46 text | **Corrected in a separate layer**; OCR untouched |
| 8 | Medium | qualifying papers | Never extracted | **Fixed at page level** (22 files); 19 pages flagged low quality |
| 9 | High | Prelims | 207 question numbers missing; 354 records with incomplete options | **Open** (needs re-OCR/manual work) |
| 10 | High | Mains | 21 papers fail checksums (8 GS-IV, 13 Anthropology) | **Open** |
| 11 | Medium | mapping | 44 unmatched, 173 low confidence (136 matched) | **Open** |
| 12 | Medium | all PYQs | None human-verified in the data | **Open**; owner's statement recorded (section 5) |
| 13 | Low | `docs/pyq/OCR_PILOT_REPORT.md` | Historical report still shows the pilot machine's user path | Left as history, documented |
| 14 | Low | tests | Some quality tests print CLI output | Open (cosmetic) |
| 15 | Medium | Master Book | Official Constitution text could not be fetched by automated tools (403); Polity chapter section 6 is a paraphrase | **Open**, flagged in the chapter |
| 16 | Low | syllabus | Microtopics have no IDs | Open |

## 4. Fixes implemented (summary)
Pipeline exit codes and portability; CI; `.gitignore`/`.gitattributes`/`requirements.txt`; repository checker with no-downgrade and original-OCR-preservation rules; paper-wise quality report; qualifying-paper extraction; verification register and AI corrections layer; syllabus notice comparator; subject-wise and Anthropology distribution and cross-paper consistency report; trackers; Master Book framework and two pilot chapters; standards; README; reports.

## 5. Owner-verified work
The owner states that existing work and corrections are human-verified. No record-level evidence exists in the data, so (1) every existing status is preserved unchanged, (2) the statement is recorded in `docs/pyq/verification_register.json` as a blanket attestation with `verifier_identity: null`, and (3) no verifier name or date was invented. CI fails any change that lowers a status.

## 6. Preserved
No PDF, source record, OCR text, historical report or Hello-JAVA file was modified or deleted; all changes are additions except edits to six scripts, one existing test file and the previously empty root `README.md`.
