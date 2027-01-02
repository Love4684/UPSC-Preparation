# Gaps, risks and the proposed UPSC learning architecture

Status: **proposal for review.** Nothing below has been built. Evidence for the gaps is in `REPOSITORY_AUDIT.md`; the comparison with the DSA system is in `REFERENCE_COMPARISON.md`; tasks and order are in `IMPLEMENTATION_ROADMAP.md`.

## 1. Gap register

| ID | Gap | Risk if left | Recommendation | Roadmap |
|---|---|---|---|---|
| A1 | PDFs untracked, no `.gitignore` | accidental 663 MB commit | add `.gitignore` for the PDF folder and caches; keep hashes in `pdf_audit.json` | P0-1 |
| A2 | Hard-coded personal paths in 9 scripts | scripts fail on any other machine; username public | read tool paths from env vars or `PATH`, fail with a clear message | P0-2 |
| A3 | Data unverified (0 of 3,381 records); 354 incomplete Prelims options; 207 missing question numbers; 21 failing Mains papers | wrong PYQ wording studied as "original" | data validator + verification workflow; visible status in every consumer | P0-3, P6 |
| A4 | No official answer keys | invented keys | add only keys downloaded from UPSC with URL and hash | P0-4, P6 |
| A5 | Syllabus tied to the 2026 notice | stale scope after the 2027 notice | re-run the validator against the 2027 notice PDF; diff clauses | P1-3 |
| A6 | Fork `main` stale | lost work | user decision: fast-forward the fork's `main` to upstream `main` | P0-5 |
| A7 | No trackers, templates, notes, practice, revision, answer-writing, essay, language, current-affairs, interview material | no learning happens | phases below | P1-P8 |
| A8 | Microtopics have no IDs | tracking and de-duplication ambiguity | track at subtopic level; give microtopics no IDs unless a note needs them | P2 |
| A9 | Qualifying language papers: no PYQ text, no material | risk of failing a qualifying paper | extract and study; check Paper-A eligibility in the notice | P4 |
| A10 | No tests on data or on generated docs | silent drift | `validate_pyq_data.py`, doc-number checks in CI | P0-3 |
| A11 | No CI, no `.gitattributes` | noisy diffs, unchecked merges | add GitHub Actions running the three test suites and the syllabus validator | P0-6 |

## 2. Guiding decisions

1. **Syllabus IDs are the only taxonomy.** Every note, question, tracker row and revision entry carries a topic or subtopic ID from `topic_index.json`. No second subject-based taxonomy.
2. **Unit sizes.** *Note unit* = topic ID (203 files at most; split a file by subtopic only if it exceeds about 3,000 words). *Tracker unit* = subtopic ID (670 rows). Microtopics stay as bullet text.
3. **Separate three kinds of content** inside a note, visibly labelled: (a) official wording (linked to clause IDs, never edited), (b) sourced facts (each with source, year, URL or citation), (c) AI explanation and analysis. AI model answers are labelled "AI model answer - not an official key".
4. **Evidence-based progress.** A tracker cell changes only when an evidence pointer is recorded (date plus a file, test id, or written-answer path). An AI may propose a status; only the learner confirms it.
5. **Generated, not typed.** Tracker skeletons are generated from `topic_index.json` and the mapping data so denominators cannot drift. Human-entered columns are preserved on regeneration.
6. **Priority over completeness before Prelims.** With about 20 weeks to Prelims (reported as 23.05.2027; verify against the notice) the repository must be ordered so that the most valuable subtopics become usable first, and every dashboard says what fraction is done rather than implying completeness.
7. **No filler.** A template section that has nothing to say is written "Not applicable: reason" or removed in a one-line note. An empty heading or generic paragraph fails review.

## 3. Proposed final directory structure

Existing paths are untouched; new paths are added beside them.

```text
UPSC-Preparation/
├── README.md                    router: what exists, current progress numbers (generated), next action
├── Syllabus/                    (exists) official + detailed syllabus, coverage matrix
├── docs/
│   ├── audit/                   (this phase) audit, comparison, gaps, roadmap
│   ├── pyq/                     (exists) extracted, topic_mapping, analysis, quality_reports, corrections
│   └── standards/               completion rules, verification policy, source policy, note style guide
├── Templates/                   one template file per note family (section 4)
├── Study/                       learning content; folders follow the syllabus papers
│   ├── Prelims_GS1/             <TOPIC_ID>_<slug>.md  (P1-POL-01 ... P1-CUR-02)
│   ├── Prelims_CSAT/            CS-NUM-01 ... CS-INT-01
│   ├── Mains_GS1/ Mains_GS2/ Mains_GS3/ Mains_GS4/
│   ├── Anthropology_P1/ Anthropology_P2/
│   │      (+ Thinkers_Register.md, Diagram_Inventory.md, Case_Study_Bank.md)
│   ├── Essay/                   theme banks, frameworks, verified-quotation register
│   ├── Language_Hindi_PaperA/   Language_English_PaperB/
│   ├── Current_Affairs/         Daily/ Monthly/ Static_Linkage/ Reports_Indices_Judgments/
│   └── Interview/               DAF/ Question_Bank/ Mock_Log/
├── Practice/
│   ├── PYQ/                     generated, read-only views of verified questions by topic ID
│   ├── MCQ_Bank/                source-tagged; AI-written MCQs labelled as such
│   ├── Answer_Writing/          questions, learner answers, evaluations, rubric
│   └── Mock_Tests/              test log, score, error analysis
├── Trackers/
│   ├── MASTER_TRACKER.md        roll-up, generated
│   ├── Prelims_GS1_Tracker.md   Prelims_CSAT_Tracker.md
│   ├── Mains_GS_Tracker.md      Anthropology_Tracker.md   Essay_Tracker.md
│   ├── Language_Tracker.md      Current_Affairs_Tracker.md
│   ├── Revision_Schedule.md     Mock_Test_Log.md   English_Mistake_Log.md
│   └── NEXT_ACTION.md           the single next task
└── scripts/                     existing tools + tracker generator + data validators
```

Folder names for `Study/` are inside-paper; the IDs inside file names keep them joinable to `Syllabus/`, PYQ records and trackers.

## 4. Note templates (design only; files come in roadmap P3)

### 4.1 Core template (GS, Prelims GS-I)

The 17 sections requested, each tagged **R** required, **C** conditional (only if the topic has it), or **D** derived (generated from data, not written):

| # | Section | Tag | Rule |
|--:|---|---|---|
| 1 | Syllabus mapping: clause ID, topic/subtopic IDs, official wording quoted | R, D | copied from `Syllabus/`, not rewritten |
| 2 | Simple explanation (simple Hindi, English terms) | R | what it is and why it exists |
| 3 | Conceptual understanding | R | mechanism, cause and effect, distinctions |
| 4 | Constitutional / legal / factual provisions (articles, acts, data) | C | each with source |
| 5 | Landmark judgments, committees, reports | C | official text cited; case name and year |
| 6 | Historical background | C | only when it explains the present |
| 7 | Prelims facts and traps | R for Prelims topics | short; statement-style |
| 8 | Mains dimensions | R for Mains topics | social, political, economic, ethical, environmental, technological as relevant |
| 9 | Current-affairs links | C | each dated and sourced; "as of" date |
| 10 | PYQs | D | generated from verified records only; unverified records shown with a visible warning |
| 11 | Examples and case studies | C | sourced |
| 12 | Diagrams / flowcharts / tables | C | text-based (Mermaid or tables) |
| 13 | Answer-writing framework | R for Mains | directive words, structure, way forward. AI model answer labelled |
| 14 | Practice MCQs | C | source-tagged; AI-written items marked |
| 15 | Active recall questions | R | answerable without notes |
| 16 | 30-second revision sheet | R | facts plus mnemonics |
| 17 | Mistakes and misconceptions | R | from learner error log plus known traps |
| - | Sources and verification | R | source, URL or citation, access date, last-verified date |

### 4.2 Specialised variants

| Family | Replace or add |
|---|---|
| **Anthropology** | thinker/theory card (proponent, period, central claim, evidence, criticism, Indian relevance); labelled diagram inventory; "established fact vs debated hypothesis" split; ethnographic and tribal case bank with Indian examples and sources; 10/15/20-mark answer frames; 50-mark question builder |
| **Ethics (GS-IV)** | concept definition, thinker and quotation (verified quotations only), case-study method (stakeholders, options, consequences, ethics test), civil-service examples, 10-mark and 20-mark frames |
| **CSAT** | concept and formula, worked examples at Class X level, speed drills, trap list, timed-set log, comprehension method; no current-affairs section |
| **Essay** | theme bank with dimensions (philosophical, social, political/governance, economic, science and technology, environment, ethics and society), verified-quotation register, introduction and conclusion patterns, outline-then-essay practice, evaluation rubric |
| **Language papers (A: Indian language, B: English)** | grammar rule with examples, simple Hindi explanation, exercises with answer key written by the tool only if labelled, comprehension set, precis, translation, essay; error log; eligibility note from the notice |
| **Current affairs** | item, date, source, static-syllabus IDs, Prelims facts, Mains dimensions, expiry/"as of" date, one-line recall |
| **Interview** | DAF line, likely questions, fact-check list, answer frame, mock log; B.Tech CS/IT, home state, district, current affairs and situational questions |

## 5. Tracker design

**Unit:** one row per subtopic ID, generated. **Independent dimensions** (columns), so that a note existing never implies learning:

| Dimension | Values |
|---|---|
| Syllabus coverage | Mapped (from generated matrix) / Gap proposed |
| Notes | Not started / Notes in progress / Notes completed (AI draft) / Notes reviewed (learner-checked) |
| PYQ | No PYQ evidence / PYQ unverified / PYQ verification pending / PYQ verified |
| Prelims practice | Pending / Completed, with score and date |
| Mains answer writing | Pending / Written / Evaluated, with path and date |
| Revision | R1 (1 day), R2 (3 days), R3 (7 days), R4 (21 days), R5 (60 days): dates done |
| Mock performance | link to test and topic-wise accuracy |
| Evidence | date plus file or test reference for every cell that is not "Not started" |

**Overall status (derived, never hand-typed):** Not Started / Learning / Notes in Progress / Notes Completed / PYQ Verification Pending / PYQ Verified / Practice Pending / Practice Completed / Revision Pending / **Completed and Verified**. The last requires: notes reviewed, recall demonstrated without notes, PYQs verified or explicitly "no PYQ evidence", practice completed with a recorded score, an answer evaluated where Mains applies, R1-R3 done, and evidence recorded.

**Counters (never merged):** notes written, learner-confirmed learning, PYQ verified, practice done, revision done.

**Trackers to create:** master roll-up; Prelims GS-I (22 topics / 111 subtopics); CSAT (8 / 28); Mains GS-I to IV (86 / 288); Anthropology (55 / 174); Essay; Language A and B; Current Affairs (monthly coverage, not subtopic); weekly and monthly revision schedule; mock-test log; English mistake log.

## 6. Quality gates

| Area | Gate |
|---|---|
| Syllabus | every topic maps to an official clause ID (already validated); official wording kept verbatim and separate; re-run `validate_syllabus.py --pdf` against the CSE 2027 notice when published and record the diff |
| PYQs | original wording and page reference kept; OCR text never overwritten; `text_checked` set only by a person comparing with the PDF; missing and unreadable questions stay listed; no invented questions or keys; keys only from UPSC with source URL and hash |
| Notes | one canonical note per topic ID; every fact sourced; facts separated from analysis; time-sensitive claims carry an "as of" date and are re-checked before revision; constitutional, legal and statistical claims checked against primary sources; AI content labelled |
| Progress | evidence pointer mandatory; AI cannot mark a row verified or completed; files existing never change a status |
| Scripts and tests | all three suites plus `validate_syllabus.py` pass in CI; subprocess return codes checked; no machine-specific paths; generated files validated (counts, IDs, statuses) before commit; failures reported explicitly, never swallowed |
| Repository | no PDFs committed; no force-push; no changes to Hello-JAVA; no push to the upstream repository without explicit approval |

## 7. Study workflow (per subtopic)

1. Understand the concept (read the syllabus wording and the short explanation).
2. Study the concise note (topic-level note, subtopic section).
3. Close the note and recall: answer the active-recall questions from memory; record misses.
4. Solve the relevant PYQs (verified ones first; unverified ones with the warning).
5. Practise Prelims MCQs.
6. Build the Mains answer framework.
7. Write one answer under time.
8. Evaluate it with the rubric (learner first, then AI feedback labelled as AI).
9. Write the 30-second revision sheet.
10. Schedule R1, R2, R3 (1, 3, 7 days), then R4, R5.
11. Update the tracker with evidence; update `NEXT_ACTION.md`.

### 7.1 Time model (proposal, to be confirmed by the learner)

Assumes 270 minutes on a working day (same total as the earlier plan). Phase dates must be fitted to the official 2027 notice; the UPSC calendar reports Prelims on 23.05.2027 and Mains from 20.08.2027 (not yet checked against the notice).

| Block (minutes) | A. Foundation + Prelims (to about March) | B. Prelims sprint (about April to 23 May) | C. Mains (after Prelims) |
|---|--:|--:|--:|
| GS static notes and recall | 90 | 60 | 60 |
| Prelims MCQs / PYQs / mocks | 30 | 90 | 15 |
| CSAT | 30 | 40 | 0 (qualifying papers practice instead) |
| Current affairs | 20 | 30 | 25 |
| Anthropology | 50 | 15 | 70 |
| English writing and language papers | 25 | 15 | 20 |
| Mains answer writing and essay | 10 | 0 | 55 |
| Revision (scheduled) | 15 | 20 | 25 |
| **Total** | **270** | **270** | **270** |

Weekly minimum outputs: one timed answer set, one Anthropology answer, one essay outline (full essay weekly in phase C), one sectional test, one revision review, one error-log review. On heavy workdays run a 90-minute minimum routine (recall + revision + current affairs) so the chain of revisions does not break.

## 8. Principal risks

| Risk | Control |
|---|---|
| Promising complete notes for 203 topics before Prelims | publish a prioritised build order; dashboards show percent done |
| AI-written facts that are wrong or outdated | primary-source gate, "as of" dates, review before memorisation |
| Progress theatre (files created, not learned) | evidence-based tracker, separate counters |
| Unverified PYQs treated as original | visible warnings; verified-only export for MCQ bank |
| Scope drift after the 2027 notice | clause diff step before further building |
| Over-engineering scripts instead of learning | each script must unlock a roadmap item; cap |
