# How to use the Master Book

## What it is
A set of **AI-drafted** study chapters, one per official-syllabus subtopic (or a declared slice of one), traceable to the syllabus through IDs in [INDEX](../INDEX.md). It is not an official UPSC or government document.

## What it is not
- It is not finished. Only two pilot chapters exist (see INDEX). Everything else is "not written".
- It does not contain UPSC answer keys. AI MCQs and model-answer frames are labelled as AI-made.
- PYQs inside chapters are OCR-extracted and AI-mapped; none is human-verified (`docs/pyq/verification_register.json`).

## Reading a chapter
1. Read the banner and `verification_summary` in the front matter.
2. Facts are marked **V1** (checked against a named source on the date given) or **V0** (drafting-model knowledge, not re-checked). **Check V0 facts against the primary source before you memorise them.**
3. Use the simple-Hindi section for understanding and the English-terminology section for exam language. Write Mains answers in English.
4. Do the active-recall questions with the page closed.
5. Copy the one-page summary (section 19) to `13_Revision_Notes` only after **you** have reviewed the chapter.

## Recording progress
Only you can mark a chapter reviewed: add an entry to `Trackers/progress.json` with evidence (see `Trackers/README.md`). Run `python scripts/tracker_tools/build_trackers.py` afterwards.

## Reporting an error
Correct the chapter, change `last_verified` only if you re-checked the source, and keep the original sentence in the git history.
