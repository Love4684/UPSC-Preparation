# Syllabus Source Register

Every source used for the syllabus architecture, what was taken from it, how it was checked, and what still needs confirmation.
Retrieval date for all online sources: **2026-12-28**. Nothing here is taken from coaching material, blogs or search-engine summaries;
search-result summaries were used only to *locate* official URLs and were then checked against the official documents themselves.

## 1. Sources actually read

| ID | Source | Official reference | URL | Retrieved | Integrity | Used for |
|---|---|---|---|---|---|---|
| S1 | UPSC Civil Services Examination 2026 notice (English) - primary source of every official syllabus clause | Examination Notice No. 05/2026-CSE dated 04.02.2026 (last date for applications 24.02.2026); Appendix I, Sections I-III; eligibility paras | https://www.upsc.gov.in/uploads/2026/05/Civil-Services-Preliminary-Examination-2026-Notice-E.pdf | 2026-12-28 | 159 pages; 2,895,151 bytes; SHA-256 `f68a7de905ff05c6ab76c6bc03ddd5ee2b835e5150f46c8760fd6eb4df82dce2` | All files under `Official_Syllabus/` |
| S2 | UPSC annual programme of examinations for 2027 (tentative calendar, "As on 20.05.2026") | UPSC Programme of Examinations/Recruitment Tests 2027 | https://upsc.gov.in/uploads/2026/06/Calendar-Year-2027-Engl-200526.pdf | 2026-12-28 | 1 page; 214,984 bytes; SHA-256 `74c527732da5ed206b1b675229f7e43d4be51a260f785f307d4b2679cdc90b97` | Timing of the 2027 notification and exams (see section 3) |

The PDFs themselves are **not** stored in this repository (they are public UPSC documents and large); the SHA-256 values above let anyone re-download and confirm
they are checking the same file. `scripts/syllabus_tools/validate_syllabus.py --pdf <file>` re-verifies every official clause against the PDF.

## 2. Official sources located but not (fully) read

| Source | URL | Status |
|---|---|---|
| UPSC page "Civil Services (Preliminary) Examination, 2026" | https://www.upsc.gov.in/examinations/Civil%20Services%20(Preliminary)%20Examination,%202026 | Found via search only; not opened. |
| UPSC page "Civil Services (Main) Examination, 2026" | https://www.upsc.gov.in/examinations/Civil%20Services%20%28Main%29%20Examination%2C%202026 | Found via search only; not opened. |
| UPSC "Revised Syllabus and Scheme" page | https://www.upsc.gov.in/revised-syllabus-and-scheme/ | Found via search; search tool reported no syllabus documents on it; not independently opened. |
| UPSC 2025 CSE notice (`.../sites/default/files/Notif-CSP-2025-Engl-220125.pdf`) | as listed | Returned HTTP 404 on 2026-12-28, so **no year-on-year syllabus comparison (2025 vs 2026) was possible**. |
| Direct UPSC URLs guessed (`/examinations/syllabus`, `/examinations/exam-notification`) | - | Returned HTTP 404; not used. |

## 3. What the sources say about 2027, and what is not confirmed

* The **CSE 2027 notice has not been located**. As of 2026-12-28 the only 2027 source is the tentative calendar (S2).
* S2 lists *Civil Services (Preliminary) Examination, 2027* for **23.05.2027** and *Civil Services (Main) Examination, 2027* for **20.08.2027**. The calendar's
  columns extract in a scrambled order from the PDF, so the **notification date and last-date-for-applications for the Prelims row could not be read
  reliably from the extracted text** (the web-search summary quoted 13 January 2027 for the notification; that figure was *not* verified by me from the PDF layout). Open S2
  visually and confirm before relying on it.
* Therefore **every official syllabus file is the 2026 notice's text** and is labelled as such. The 2027 notice must be read when released and the files
  regenerated (`extract_official.py`), after which `validate_syllabus.py` will show any clause that changed.

## 4. Verification status of each paper

| Paper | Official clauses (IDs) | Source | Verbatim check vs PDF | Cross-year check |
|---|---|---|---|---|
| Prelims GS Paper I | `OFF-PRE1-01..07` | S1, notice p. 33 | Pass (automated) | Not possible (see section 2) |
| Prelims CSAT Paper II | `OFF-PRE2-01..06`, `-N1..N3` | S1, p. 33 | Pass | Not possible |
| Mains qualifying Paper-A (Indian language) | `OFF-QUAL-*`, `OFF-QIL-1..5` (+ scheme `OFF-SCH-MAINS`) | S1, pp. 27-29, 34 | Pass | Not possible |
| Mains qualifying Paper-B (English) | `OFF-QUAL-*`, `OFF-QEN-1..4` | S1, p. 34 | Pass | Not possible |
| Mains Paper-I Essay | `OFF-ESS-01` | S1, p. 34 | Pass | Not possible |
| Mains GS-I / II / III / IV | `OFF-GS1-*`, `OFF-GS2-*`, `OFF-GS3-*`, `OFF-GS4-*` | S1, pp. 34-37 | Pass | Not possible |
| Optional Anthropology Paper-I and II | `OFF-AN1-*` (32), `OFF-AN2-*` (23) | S1, pp. 44-49 | Pass | Not possible |
| Scheme, language-paper conditions, eligibility | `OFF-SCH-*`, `OFF-ELG-*`, `OFF-MAINS-INTRO-*` | S1, various | Pass | Not possible |

"Pass" means: the clause text, whitespace-normalised, was found as a contiguous string in the text extracted from the notice PDF
(`validate_syllabus.py --pdf`). It does not check that PDF text extraction itself is error-free: **no visual comparison against the PDF page images was done**, so a rare extraction fault (e.g. a mis-read glyph) could still exist and would be repeated in the check.

## 5. Ambiguities, oddities and gaps

1. **2027 syllabus unconfirmed** (section 3).
2. **Typographical slips are in the official text** and are preserved on purpose: e.g. "Structural-Functionlism", "Decent and Alliance", "Complimentary Filiation", "L'evi-Strauss", "Gurumukhi", "honours degree 1evel", "Anthroplogy". Do not "correct" them in the official files.
3. **Notice URL folder vs date**: the URL path contains `uploads/2026/05` while the notice is dated 04.02.2026. The document's own header is what is cited; the path is simply how UPSC hosts it.
4. **Page numbers** quoted in the official files are the notice's *printed* page numbers (read from page footers), not PDF page indexes.
5. **Eligibility extracts are partial**: only nationality, the first age clause, education, attempts and Note 4 were extracted (`OFF-ELG-*`); relaxations, fees, PwBD rules, reservation rules and others are in the notice but not captured. The extracts are for orientation only.
6. **Other optional subjects** appear in the notice but were deliberately not extracted (candidate's optional is Anthropology; optional choice to be confirmed at application).
7. **Paper-A language** is not yet chosen; the qualifying-language topic file is language-neutral with Hindi examples only where marked.
8. **Optional-paper numbering**: the notice labels the optional papers "PAPER-VI & PAPER VII", while within Anthropology the sub-papers are headed "PAPER-I" and "PAPER-II"; this repository uses Anthropology Paper-I/II for those and Mains Paper-I..V for Essay and GS.
9. **Interview/Personality Test** has no syllabus; only the scheme text is mapped (`OFF-SCH-INTERVIEW`).

## 6. Status of AI-authored content (not an official source)

The topic/subtopic/microtopic lists in `Detailed_Topic_Wise_Syllabus/` are AI-authored study-planning structures derived from the official clauses.
They contain **no statistics, dates or quotations presented as fact**. Named acts, bodies, schemes, thinkers and conventions in them are *things to learn*
and are **unverified against primary sources until study notes are written**; each such note must cite its own source (URL, year) in the Source Register's
note-level extension or in the note itself. No answers or model answers are included.
