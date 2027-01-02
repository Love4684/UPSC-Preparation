# Implementation roadmap

Status: **proposal; nothing started.** Priorities follow the request (P0-P8). Each task lists existing state, required changes, files affected, dependencies, acceptance criteria and priority. "A" = acceptance criteria. No task may mark learning or verification status without evidence.

Sequencing rule: P0 must finish before any learning content is generated. P1-P2 are prerequisites for everything else. Inside P3-P8 work is ordered by exam proximity (see section 10), not by folder order.

## P0 - Critical correctness and data quality

| ID | Task | Existing state | Required changes | Files | Depends on | Acceptance criteria |
|---|---|---|---|---|---|---|
| P0-1 | Protect against committing PDFs | 663 MB untracked, no ignore | add `.gitignore` (PDF folder, OCR caches, `__pycache__`), `.gitattributes` (LF for text, binary for PDFs) | `.gitignore`, `.gitattributes` | none | `git status` no longer lists the PDF folder; `git add -n .` adds no PDF |
| P0-2 | Remove machine-specific paths | 9 files default to `C:\Users\<username>\...` | tool and cache paths from env vars / `shutil.which`; clear error if missing; document in `scripts/README.md` | `scripts/pdf_extractor/*.py`, `scripts/pyq_pipeline/{ocr_lines,prelims_pages,extract_mains,run_corpus}.py` | none | a search of `scripts/` for the username or `AppData` returns nothing; all suites still pass |
| P0-3 | Data validator and CI check | no test reads committed JSON | add `validate_pyq_data.py`: unique qids, allowed statuses (`ocr_unverified`, `ai_mapped_unverified` only), counts equal `EXTRACTION_QUALITY.md`, mapping IDs exist in `topic_index.json`, no `text_checked` without a verifier field | `scripts/pyq_pipeline/validate_pyq_data.py`, tests | P0-1 | validator passes today; fails on a seeded bad record |
| P0-4 | Official answer keys | none in repo | download UPSC answer keys (Prelims 2016-2026, CSAT) with URL, retrieval date and SHA-256; store as data with status `official_key_unverified_transcription` until a person compares; never derive keys | `docs/pyq/answer_keys/` | user approval to download (per-file) | each key has source URL and hash; no key without a source |
| P0-5 | Sync the fork's `main` | stale at `c3686f6` | user decision: fast-forward fork `main` to upstream `main` | none in repo | user approval | fork `main` = upstream `main` |
| P0-6 | CI | none | GitHub Actions: run the three test suites and `validate_syllabus.py`, `validate_pyq_data.py` | `.github/workflows/ci.yml` | P0-3 | CI green on the branch |
| P0-7 | Mark historical reports | `docs/pyq/REPO_AUDIT_REPORT.md` is milestone-1 | add a header note pointing to `docs/audit/`; do not rewrite | that file | none | banner present; body unchanged |

## P1 - Root README and master architecture

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P1-1 | Root README | one line | router to Syllabus, PYQ, Trackers, Study; generated progress block; verification legend; link to `NEXT_ACTION.md` | `README.md` | P0-1 | every number in the README comes from a generated block; no hand-typed counts |
| P1-2 | Standards | policies only inside reports | `docs/standards/`: completion rules, verification policy, source policy, note style guide, naming | `docs/standards/*.md` | none | each rule testable or checkable by a reviewer |
| P1-3 | 2027 notice refresh | syllabus = 2026 notice | when the CSE 2027 notice is published: add PDF hash to source register, run `validate_syllabus.py --pdf`, diff clauses, list changes, update only after review | `Syllabus/` (after review), register | notice published (reported 13.01.2027) | clause diff report exists; zero silent changes |
| P1-4 | Architecture adoption | proposal only | user approves or edits section 3 of `GAPS_AND_RECOMMENDATIONS.md` | none | user review | decision recorded |

## P2 - Master syllabus and progress trackers

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P2-1 | Tracker generator | none | `build_trackers.py` reads `topic_index.json` and PYQ evidence, writes per-subtopic rows with all dimensions = "Not started", preserves human-entered columns on regeneration | `scripts/tracker_tools/`, `Trackers/*.md` | P0-3, P1-2 | row count equals 670 subtopics; regeneration idempotent; no row above "Not started" |
| P2-2 | Tracker set | none | master, Prelims GS-I, CSAT, Mains GS, Anthropology, Essay, Language, Current Affairs, revision schedule, mock log, English mistake log | `Trackers/` | P2-1 | all statuses start at zero; counters separate |
| P2-3 | Next-action file | none | `Trackers/NEXT_ACTION.md` | that file | P2-2 | names one next subtopic and one next task |
| P2-4 | Evidence rule enforcement | none | validator: a non-zero cell must have an evidence pointer | `scripts/tracker_tools/validate_trackers.py` | P2-1 | fails when evidence is absent |

## P3 - Topic learning templates

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P3-1 | Core template | outline in the audit only | `Templates/topic_note_core.md` with tags R/C/D | `Templates/` | P1-2 | passes a lint that rejects empty headings |
| P3-2 | Specialised templates | none | Anthropology, Ethics, CSAT, Essay, Language, Current Affairs, Interview | `Templates/*.md` | P3-1 | each has a worked **empty** example, no filler |
| P3-3 | Note linter | none | checks required sections, source lines, labels for AI content, unresolved TODOs | `scripts/note_tools/lint_note.py` | P3-1 | rejects a note missing sources; accepts a compliant sample |
| P3-4 | One pilot note | none | one topic (recommend `P1-POL-01` Article 14 area) written fully, learner-reviewed | `Study/Prelims_GS1/...` | P3-1..3 | note passes lint; facts sourced; learner review recorded |

## P4 - Prelims and Mains GS material structure

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P4-1 | Folder skeleton and index | none | create `Study/` folders and per-paper index generated from topic index | `Study/*/INDEX.md` | P2-1 | index lists all topics with note path or "not written" |
| P4-2 | Prelims GS-I build order | frequency analysis exists (unverified, Prelims undercounted) | rank topics by `topic_frequency.md` and syllabus weight, listing caveats; user confirms order | `docs/audit` update or `Trackers/BUILD_ORDER.md` | P6-1 | user-approved order |
| P4-3 | CSAT | 8 topics / 28 subtopics; 777 mapped questions | topic notes + drill sets; mostly Class X-level quantitative and reasoning | `Study/Prelims_CSAT/` | P3-2 | as P3 |
| P4-4 | Mains GS I-IV | syllabus only | notes after Prelims-critical topics; GS-IV uses Ethics template | `Study/Mains_GS*/` | P3 | as P3 |
| P4-5 | Language papers | 4+5+4 topics | extract qualifying PYQs (22 PDFs) after pilot; build grammar, comprehension, precis, translation; confirm Paper-A eligibility in the notice | `docs/pyq/extracted/qualifying/`, `Study/Language_*` | P1-3 | PYQ extraction with the same status vocabulary |

## P5 - Anthropology complete preparation structure

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P5-1 | Registers | none | thinkers register, diagram inventory, Indian tribal/case bank, terminology glossary | `Study/Anthropology_*/` | P3-2 | each entry sourced |
| P5-2 | Paper notes | syllabus: AN1 32 topics / 118 subtopics; AN2 23 / 56 | notes in syllabus order; PYQ evidence per topic (613 mapped questions, unverified) | `Study/Anthropology_P1/`, `_P2/` | P3-2, P6 | as P3 |
| P5-3 | Answer bank | 613 PYQs, unverified | 10/15/20-mark frames; 50-mark question builder; marks only where `marks_source` is read | `Practice/Answer_Writing/` | P5-2 | frames carry AI label |
| P5-4 | Anthropology extraction fixes | 13 papers fail checksum (marks / numbering) | targeted human check of flagged papers | `docs/pyq/extracted/mains/*AN*.json` | P6-1 | each fixed record marks verifier and date |

## P6 - PYQ verification and integration

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P6-1 | Verification workflow | queue exists | verification tool: show page image beside text; record verifier, date, result; never overwrite `text_ocr` | `scripts/pyq_pipeline/verify_records.py` | P0-3 | a verified record keeps OCR text plus `text_checked` |
| P6-2 | Prelims gaps | 207 missing numbers, 354 incomplete options | re-extract or hand-enter from PDFs, recording source page | `docs/pyq/extracted/prelims/` | P6-1 | missing count drops; every new record has a page reference |
| P6-3 | Flagged Mains | 21 papers | verify GS-IV and Anthropology | as above | P6-1 | papers pass checksums with verified marks |
| P6-4 | Mapping review | 44 unmatched, 173 low confidence | human review, then apply `PROPOSED_SYLLABUS_CHANGES.md` selectively | mapping files, `Syllabus/` | P6-1 | changes logged with reviewer |
| P6-5 | PYQ views | none | generated per-topic PYQ lists with status badges for inclusion in notes | `Practice/PYQ/` | P6-1 | every displayed question shows its status |

## P7 - Current affairs and answer-writing systems

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P7-1 | Current-affairs template and log | none | daily item format, monthly consolidation, static linkage by ID, source and "as of" | `Study/Current_Affairs/`, `Trackers/Current_Affairs_Tracker.md` | P3-2 | each item has date, source, syllabus IDs |
| P7-2 | Answer-writing system | none | rubric, question pool from verified Mains PYQs, learner answer folder, evaluation log | `Practice/Answer_Writing/` | P6-1 | rubric applied to one sample answer |
| P7-3 | English improvement log | template exists only in Hello-JAVA | original sentence, correction, error type, Hindi explanation, re-practice | `Trackers/English_Mistake_Log.md` | P2-2 | preserves learner's original sentences |

## P8 - Revision, mock tests and interview

| ID | Task | Existing state | Required changes | Files | Depends on | A |
|---|---|---|---|---|---|---|
| P8-1 | Revision scheduler | none | from tracker dates compute R1/R2/R3/R4/R5 due lists | `scripts/tracker_tools/due_revisions.py`, `Trackers/Revision_Schedule.md` | P2-1 | correct due list for a seeded example |
| P8-2 | Mock tests | none | test log, topic-wise accuracy, error analysis; tests are learner-entered | `Practice/Mock_Tests/` | P2-2 | scores entered only with a date and source |
| P8-3 | Interview | none | DAF template, question bank (B.Tech CS/IT, home state/district, current affairs), mock log | `Study/Interview/` | P3-2 | questions labelled AI-written |

## 9. Dependency picture

```text
P0-1 -> P0-2/P0-3 -> P0-6 (CI)
P0-3 -> P2-1 -> P2-2 -> P2-3/P2-4 -> P8-1
P1-2 -> P3-1 -> P3-2 -> P3-3 -> P3-4 (pilot note) -> P4/P5/P7
P6-1 (verification tool) -> P6-2..P6-5 -> P4-2, P5-2/P5-3
P1-3 (2027 notice) -> P4-5 and any syllabus edit
```

## 10. Suggested ordering for the next weeks (with about 20 weeks to Prelims)

1. P0-1, P0-2, P0-3, P0-7 (one sitting; no content).
2. P1-1, P1-2, P2-1 to P2-3 (trackers and README with zero progress shown honestly).
3. P3-1 to P3-4 (template plus one note, reviewed by the learner before scaling).
4. P6-1 and the highest-value slice of P6-2 (Prelims missing numbers, options) because PYQ practice depends on it.
5. Begin P4-2 to P4-3 (Prelims GS-I and CSAT) in the order approved by the learner.
6. P1-3 as soon as the 2027 notice is out; adjust before anything else depends on 2026 wording.
7. P5, P7, P8 run in parallel at small scale from the start (Anthropology and English writing daily), with full build after Prelims.

## 11. What this roadmap does not promise

Full coverage of all 203 topics before Prelims 2027; verified PYQs without a person comparing them with the PDFs; model answers as official keys; any completion status produced without learner evidence.
