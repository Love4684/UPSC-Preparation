# UPSC CSE Syllabus Architecture

Verifiable map of the UPSC Civil Services Examination syllabus for the **CSE 2027 attempt** (optional: Anthropology), built from the official UPSC notice.
Study material is *not* part of this milestone: this folder defines **what must be covered and how it is tracked**.

> **Read this first - three kinds of text, never mixed**
> 1. **Official UPSC text** → [`Official_Syllabus/`](Official_Syllabus/) only, copied programmatically from the notice (verbatim, typos included).
> 2. **AI-authored organisation** (topics, subtopics, microtopics, relevance ratings) → [`Detailed_Topic_Wise_Syllabus/`](Detailed_Topic_Wise_Syllabus/), clearly labelled as not official.
> 3. **Generated tracking** → [`Syllabus_Coverage_Matrix.md`](Syllabus_Coverage_Matrix.md), derived from 1 and 2 by script.
>
> **Important:** the official text here is from **Examination Notice No. 05/2026-CSE dated 04.02.2026** (the CSE 2026 notice). The CSE 2027 notice was not available
> on 2026-12-28; it must be checked when released (see [`Syllabus_Source_Register.md`](Syllabus_Source_Register.md)).

## Layout

| Path | What it holds |
|---|---|
| [`Official_Syllabus/`](Official_Syllabus/) | `00` scheme/eligibility, `01` Prelims GS-I, `02` CSAT, `03` Paper-A Indian language, `04` Paper-B English, `05` Essay, `06-09` GS-I..IV, `10-11` Anthropology Paper-I/II, plus `official_clauses.json` (machine-readable) |
| [`Detailed_Topic_Wise_Syllabus/`](Detailed_Topic_Wise_Syllabus/) | Topic → subtopic → microtopic trees with stable IDs, static/current-affairs dimensions, Prelims/Mains relevance, related papers ([format and legend](Detailed_Topic_Wise_Syllabus/README.md)) |
| [`Syllabus_Coverage_Matrix.md`](Syllabus_Coverage_Matrix.md) | Every official clause → topic IDs; every topic → status (Not started / Material pending / In progress / Completed / Revision pending) |
| [`Syllabus_Source_Register.md`](Syllabus_Source_Register.md) | Sources, URLs, notice reference, SHA-256, verification status, ambiguities |
| `../scripts/syllabus_tools/` | `extract_official.py` (notice → official files), `build_matrix.py`, `validate_syllabus.py`, tests |

## Where the syllabus stands (as of this commit)

| Item | Count |
|---|---|
| Papers covered | Prelims GS-I, CSAT; Mains Paper-A, Paper-B, Essay, GS-I, GS-II, GS-III, GS-IV; Anthropology Paper-I and II |
| Official clauses extracted | 164 (141 syllabus clauses + 5 notes + 4 paper headings + 3 Mains general statements + 11 scheme/eligibility blocks; full list in matrix §2) |
| Official clauses mapped to topics | 164 of 164 |
| Topics / subtopics / microtopics | 203 / 670 / 2,032 |
| Topics with any study status beyond *Not started* | 0 |

(Authoritative counts are regenerated in the matrix; this table can lag if topic files change.)

## How the pieces are checked

`python scripts/syllabus_tools/validate_syllabus.py --pdf <notice.pdf>` verifies, among other things: every official clause appears verbatim in the notice PDF; official files equal a
fresh extraction; clause/topic/subtopic IDs are unique; every clause has ≥1 topic and every topic points to a real clause; statuses and relevance values are valid;
the matrix is up to date; relative links resolve. The notice PDF itself is not committed (SHA-256 is in the source register).

## Limitations - please read

* **Mapping complete ≠ content complete.** "164/164 clauses mapped" means no official clause lacks a topic. It does not prove the topic lists contain everything UPSC could ask; the lists are a planning
  structure authored by an AI and must be reviewed by the candidate and refined against previous-year questions (next milestone) and standard sources.
* **2027 not confirmed.** Re-run the extractor and validator on the 2027 notice when it appears; diff the official files in git.
* **Relevance ratings are judgement,** not PYQ statistics.
* **Named items in topic lists are unverified** until notes are written with sources (no fact in this folder is presented as verified unless the Source Register says so).
* The candidate's language for Paper-A and the optional-subject choice are *assumptions to confirm at application time*.

## Updating when the CSE 2027 notice is released

```powershell
python scripts/syllabus_tools/extract_official.py --pdf <2027-notice.pdf> --out Syllabus/Official_Syllabus
git diff --stat Syllabus/Official_Syllabus
python scripts/syllabus_tools/build_matrix.py
python scripts/syllabus_tools/validate_syllabus.py --pdf <2027-notice.pdf>
```

Update `NOTICE_NO` / `NOTICE_URL` in `extract_official.py` and the Source Register first; any changed, added or removed clause shows as a diff and as a validator failure to resolve (the `EXPECTED` clause counts in
`validate_syllabus.py` are a deliberate regression guard).
