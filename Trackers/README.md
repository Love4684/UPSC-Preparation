# Trackers

Progress tracking for the UPSC CSE 2027 plan. The unit is the **subtopic** from `Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json` (647 study subtopics; 23 exam-rule subtopics are information only).

## What is typed by hand and what is generated

| File | Who writes it | Notes |
|---|---|---|
| `progress.json` | **Learner** | Every entry needs a date and evidence (a file path, log entry or URL). Empty today: no learner progress has been recorded. |
| `Mock_Test_Log.md`, `English_Mistake_Log.md`, `Current_Affairs_Tracker.md` | **Learner** | Logs with templates; the learner's own words are never rewritten. |
| `MASTER_TRACKER.md`, `Prelims_GS1_Tracker.md`, `Prelims_CSAT_Tracker.md`, `Mains_GS_Tracker.md`, `Anthropology_Tracker.md`, `Essay_Tracker.md`, `Language_Tracker.md`, `Revision_Schedule.md`, `NEXT_ACTION.md` | **Script** | Regenerate with `python scripts/tracker_tools/build_trackers.py`. CI fails if they are stale. |

## Ten tracks
syllabus coverage · notes created · notes learner-reviewed · PYQ coverage · PYQ verification · Prelims practice · Mains answer writing · Anthropology practice · revision · mock-test performance.

## Statuses and how they are earned
`Not Started` → `Learning` → `Notes in Progress` → `AI Draft Completed` → `Learner Reviewed` → `PYQ Verification Pending` → `PYQ Verified` → `Practice Completed` → `Revision Pending` → `Completed and Verified`.

- A chapter file existing = **AI Draft Completed at most**. It never counts as learned.
- `Learner Reviewed` needs a `notes_learner_reviewed` entry in `progress.json`.
- `PYQ Verified` needs a `pyq_verification` entry listing the QIDs you checked against the printed paper.
- `Completed and Verified` needs learner review + PYQ verification + at least one practice entry + at least one revision entry.
- The validator (`python scripts/tracker_tools/validate_trackers.py`) rejects entries without evidence, with unknown subtopics, with future dates or with invalid revision days.

## Adding an entry to `progress.json`
```json
{"subtopic_id": "P1-POL-01.2", "track": "notes_learner_reviewed", "date": "2027-01-15",
 "evidence": "Trackers/Mock_Test_Log.md#2027-01-15 or a note path"}
```
Tracks: `learning`, `notes_learner_reviewed`, `pyq_verification` (+ `qids`), `prelims_practice`, `mains_answer_writing`, `anthropology_practice`, `revision_done` (+ `revision_day` 1/3/7/21/60).

## Revision cycle
Day 1, 3, 7, 21 and 60 after the review date (`Revision_Schedule.md`).
