# Detailed Topic-wise Syllabus - Format, IDs and Legend

**Everything in this folder is AI-authored organisation of the official syllabus - it is not official wording.** Official wording lives only in
[`../Official_Syllabus/`](../Official_Syllabus/). Each topic is attached to exactly one official clause (its `## OFF-…` heading), and the
[coverage matrix](../Syllabus_Coverage_Matrix.md) is generated from these files.

## Files

| File | Covers | Official clauses |
|---|---|---|
| [`00_Exam_Scheme_Reference.md`](00_Exam_Scheme_Reference.md) | Scheme, language-paper conditions, eligibility, CSAT notes (information topics) | `OFF-SCH-*`, `OFF-ELG-*`, `OFF-PRE2-N1..N3` |
| [`01_Prelims_GS_Paper_I.md`](01_Prelims_GS_Paper_I.md) | Prelims GS Paper I | `OFF-PRE1-01..07` |
| [`02_Prelims_CSAT_Paper_II.md`](02_Prelims_CSAT_Paper_II.md) | Prelims CSAT Paper II | `OFF-PRE2-01..06` |
| [`03_Mains_Qualifying_Language_Papers.md`](03_Mains_Qualifying_Language_Papers.md) | Qualifying Paper-A (Indian language) and Paper-B (English) | `OFF-QUAL-*`, `OFF-QEN-*`, `OFF-QIL-*` |
| [`04_Mains_Essay.md`](04_Mains_Essay.md) | Essay and the Mains general statements | `OFF-ESS-01`, `OFF-MAINS-INTRO-1..3` |
| [`05_Mains_GS_I.md`](05_Mains_GS_I.md) | GS-I (Mains Paper-II) | `OFF-GS1-*` |
| [`06_Mains_GS_II.md`](06_Mains_GS_II.md) | GS-II (Mains Paper-III) | `OFF-GS2-*` |
| [`07_Mains_GS_III.md`](07_Mains_GS_III.md) | GS-III (Mains Paper-IV) | `OFF-GS3-*` |
| [`08_Mains_GS_IV.md`](08_Mains_GS_IV.md) | GS-IV (Mains Paper-V) | `OFF-GS4-*` |
| [`09_Optional_Anthropology_Paper_I.md`](09_Optional_Anthropology_Paper_I.md) | Anthropology Paper-I | `OFF-AN1-*` |
| [`10_Optional_Anthropology_Paper_II.md`](10_Optional_Anthropology_Paper_II.md) | Anthropology Paper-II | `OFF-AN2-*` |
| [`topic_index.json`](topic_index.json) | Machine-readable index of all topics/subtopics/microtopics (generated) | - |

## Entry format (strictly parsed by the scripts)

```
## OFF-GS1-03                                  <- official clause this block belongs to
### G1-FRE-01 · Topic title                    <- topic (stable ID)
- Paper: … · Prelims: High|Medium|Low|None · Mains: … · Status: Not started
- Static: …            static dimension
- Current affairs: …   current-affairs dimension (what to track, never claimed facts)
- Concepts: …          important concepts
- Related: …           related GS / optional papers
- Subtopics:
  - G1-FRE-01.1 · Subtopic title — microtopic; microtopic; microtopic
```

## Stable IDs

* **Topic ID** = `<paper-code>-<area>-<nn>` (e.g. `G2-FED-01`); Anthropology uses the notice's own clause numbers (`AN1-C6`, `AN2-C3.2`).
* **Subtopic ID** = topic ID + `.n` (e.g. `G2-FED-01.2`). **Microtopics** are the semicolon-separated items after the dash and have no separate ID.
* **IDs never change and are never reused.** To add content, append new numbers; to retire a topic, keep it and note it as merged - never renumber.
* Paper codes: `P1` Prelims GS-I · `CS` CSAT · `QL` qualifying languages · `ES` Essay/Mains statements · `G1..G4` GS-I..IV · `AN1/AN2` Anthropology · `EX` exam rules.

## Legend

* **Prelims / Mains relevance:** *High* = regularly examined or central to the clause; *Medium* = examined occasionally or as supporting knowledge; *Low* = marginal or indirect;
  *None* = not examined at that stage. These are the author's judgement from the clause wording and general knowledge of the paper pattern, **not** derived from an
  analysis of previous-year questions (the PYQ analysis milestone has not yet been done and may revise them).
* **Status** (edit in the topic's `Status:` field, then regenerate the matrix): `Not started` → `Material pending` (sources being collected) → `In progress` (notes being written) →
  `Completed` → `Revision pending` (needs re-check after an update or revision cycle).
* **Static / Current affairs lines** name *what to study and track*; they contain no dated facts.

## Editing workflow

1. Edit a topic file (never the generated matrix).
2. `python scripts/syllabus_tools/build_matrix.py`
3. `python scripts/syllabus_tools/validate_syllabus.py [--pdf <notice.pdf>]`
