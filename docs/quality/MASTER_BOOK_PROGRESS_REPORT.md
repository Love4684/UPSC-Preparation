# Master Book progress report (2027-01-02)

## Architecture
`Master_Book/` has the 14 required top-level areas and all required sub-folders; each folder has a README. Generated files: `INDEX.md` (189 study topics / 647 subtopics mapped to folders) and per-folder topic tables; hand-written: study guide, templates, English improvement system, answer-writing method, Anthropology registers.

| Piece | Location |
|---|---|
| Chapter registry | `Master_Book/chapters.json` |
| Templates (20-section core; 18-section Anthropology) | `Master_Book/templates/` |
| Linter and index generator | `scripts/master_book_tools/` |
| Trackers | `Trackers/` (generated) + `Trackers/progress.json` (learner) |

## Chapters actually created (2 of 647 study subtopics)
| Chapter | Subtopic | Draft status | Source check |
|---|---|---|---|
| Right to Equality, Arts. 14–18 (slice of `P1-POL-01.2`) | Polity | AI draft | Case facts marked V1 for Balaji Raghavan, Shayara Bano (date/vote), Janhit Abhiyan, Davinder Singh and the Bharat Ratna cap via web search; **Constitution text not checked against the official source (blocked)**; the rest V0 |
| Classical evolutionism (`AN1-C6.1`) | Anthropology Paper-I | AI draft | **All V0**, not web-verified |

Neither chapter is learner-reviewed. Both contain PYQs flagged `ocr_unverified`; PYQ rows carry QIDs validated against the mapping corpus.

## Progress by track (from `Trackers/MASTER_TRACKER.md`)
Syllabus coverage 2/647 · notes created 2/647 · learner-reviewed 0 · PYQ coverage 569/647 (AI-mapped) · PYQ verification 0 · practice 0 · revision 0 · mock tests none logged. Overall: 2 subtopics at "AI Draft Completed", 645 "Not Started".

## Not done (by design or capacity)
- The other 645 subtopics have no chapter. No batch of additional Prelims chapters was written: quality of source checking mattered more than volume, and the official Constitution text could not be fetched.
- No CSAT or language templates; no current-affairs notes; the English improvement system has no learner data yet.
- Next chapters are queued by AI-mapped PYQ frequency in `Trackers/NEXT_ACTION.md`.

## Risks
AI-drafted text can contain errors; V0 facts need checking; a chapter file is not learning — only `progress.json` entries with evidence move status.
