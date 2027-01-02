# Syllabus audit (2027-01-02)

Scope: the three layers that the repository keeps apart, and the tools that check them. Nothing in the 2026 official wording was replaced.

| Layer | Where | What it is | Checked by |
|---|---|---|---|
| 1. Official wording | `Syllabus/Official_Syllabus/*.md`, `Syllabus/Detailed_Topic_Wise_Syllabus/...` → `official_clauses.json` | 164 clauses from Notice 05/2026-CSE, kept verbatim | `validate_syllabus.py` |
| 2. AI study structure | `Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json` | 203 topics, 670 subtopics, 2,032 microtopics (AI-made; microtopics have no IDs) | `validate_syllabus.py`, `audit_architecture.py` |
| 3. Learning material | `Master_Book/` | 2 AI-drafted pilot chapters (of 647 study subtopics) | `lint_chapter.py`, `validate_trackers.py` |

## Results
- `scripts/syllabus_tools/validate_syllabus.py`: **19 passed, 0 failed, 3 skipped.** The 3 skipped checks need the original notice PDF via `--pdf`; the PDF is not in the repository, so verbatim-against-PDF was **not re-run** in this audit. The source register records the notice SHA-256.
- Every topic points to an existing official clause and every clause has at least one topic (both PASS).
- 203 topics = 189 study topics + 14 exam-rule (`EX-*`) topics; 670 subtopics = 647 study + 23 exam-rule. Every study topic is mapped to one Master Book folder (`build_index.py` reports no unmapped topic).
- PYQ mapping: 44 unmatched questions and 136 low-confidence matches suggest structure gaps; proposals are in `docs/pyq/topic_mapping/PROPOSED_SYLLABUS_CHANGES.md`. They are **proposals**, not applied.

## CSE 2027 notification
The UPSC calendar (source S2 in the register) gives Prelims 23 May 2027 and Mains from 20 August 2027. A notification was reported for 13 January 2027 and **had not been published on 2027-01-02**, so the syllabus basis stays Notice 05/2026-CSE. When the notice arrives:
```powershell
python -X utf8 scripts/syllabus_tools/compare_notices.py <old official_clauses.json> <new official_clauses.json>
```
The tool reports added, removed and changed clauses (exit 0 identical, 1 differences, 2 bad input); apply changes by hand, clause by clause, never by silent replacement. It is covered by 5 unit tests.

## Open items
1. Re-run verbatim checks with the notice PDF (`--pdf`) on a machine that has it.
2. Microtopics have no stable IDs, so chapters and trackers work at subtopic level.
3. Review the proposed structure changes (owner decision).
