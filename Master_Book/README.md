# Master Book

AI-drafted, syllabus-traceable study chapters for UPSC CSE 2027 (Prelims, Mains GS, Essay, Anthropology optional, qualifying papers).

**Honest status (2027-01-02):** 2 pilot chapters exist out of 647 study subtopics. Both are AI drafts, not reviewed by the learner, and only partly source-checked (see each chapter's `verification_summary`).

- [INDEX.md](INDEX.md): every official topic mapped to a folder; which subtopics have a chapter.
- [chapters.json](chapters.json): machine-readable chapter registry.
- [templates/](templates/README.md): core (20-section) and Anthropology (18-section) templates.
- [00_Study_Guide/](00_Study_Guide/README.md): how to use, roadmap, revision method.
- Pilots: [Right to Equality, Arts. 14–18](01_Prelims_GS1/Polity/P1-POL-01.2_right_to_equality_articles_14_18.md) · [Classical evolutionism](07_Anthropology/Paper_1/AN1-C6.1_classical_evolutionism.md).

Rules: one chapter = one subtopic or a declared slice; file name `<SUBTOPIC-ID>_<slug>.md`; facts marked V0/V1; PYQs listed with QID, year, paper and verification status; AI MCQs and answer frames labelled; nothing is marked reviewed or verified without evidence in `Trackers/progress.json`.

Checks: `python scripts/master_book_tools/lint_chapter.py` and `python scripts/master_book_tools/build_index.py --check`.
