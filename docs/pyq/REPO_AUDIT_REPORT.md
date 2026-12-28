# Repository & PDF Audit Report (Milestone 1, Phase 0)

Audit date: 2026-12-28. Everything below is a measured filesystem finding made at the time of the audit. **Later update:** PyMuPDF and Tesseract (English + Hindi) have since been installed and a pilot run; see [OCR_PILOT_REPORT.md](OCR_PILOT_REPORT.md). The tooling and open-decision notes in sections 5-7 describe the state before that work. Source PDFs were opened read-only; nothing was moved, renamed, converted or deleted. Bulk conversion has **not** been started.

Companion files: [PDF_INVENTORY.md](PDF_INVENTORY.md) (per-file table) and [audit_data/pdf_audit.json](audit_data/pdf_audit.json) (raw data incl. SHA-256 and per-page character counts). Reproduce with `scripts/pdf_validator/audit_pdfs.py`.

## 1. Git / repository verification

| Check | Result |
|---|---|
| Working directory | `C:\UPSC-Preparation` (git repository) |
| `origin` (fetch and push) | `https://github.com/lovekumar8884/UPSC-Preparation.git` - the intended **fork** |
| GitHub check (`gh repo view`) | `isFork: true`, parent `Love4684/UPSC-Preparation`, public, default branch `main` |
| Local branch | `main`, one commit (`c3686f6 Initial commit`), matches `origin/main` |
| `upstream` remote | **Not configured.** Fine: this is deliberately safe (nothing here can push to the main repo). |
| Repo contents before audit | `README.md` (one line) + untracked `Previous Year Question Papers/` (the PDFs). No scripts, docs or configs existed. |

## 2. Collection overview

- **121 PDFs, 1,619 pages, 633 MB**, all under `Previous Year Question Papers/Civil Services Examination, <year>/`.
- Exactly **11 papers x 11 years = 121**: nothing missing, nothing extra.
- No encrypted, corrupt or unparsable files. **No exact duplicates** (SHA-256 compared across all files).
- Per paper set: Prelims GS Paper I, Prelims CSAT (GS Paper II), Essay, GS I-IV, Anthropology Paper I and II, English (qualifying), Hindi (qualifying).
- The only non-GS optional present is Anthropology. No other optional subjects are in the collection.

### Pages per year

| 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 134 | 133 | 145 | 144 | 148 | 146 | 150 | 154 | 154 | 152 | 159 |

Pages by category: Prelims GS-I + CSAT (22 files) 1,040; Mains GS I-IV + Essay (55 files) 311; qualifying English + Hindi (22 files) 168; Anthropology I + II (22 files) 100. Total 1,619. The per-paper page matrix is in [PDF_INVENTORY.md](PDF_INVENTORY.md).

## 3. Text-extraction and OCR findings

Method: `pdftotext -layout` (Poppler 4.00) per page, with non-whitespace character counts; `pypdf` for page and embedded-image counts.

| Finding | Count |
|---|---|
| PDFs with **zero** extractable text (pure image scans) | **120** |
| PDFs with an embedded text layer | **1** - `2023/Preliminary/general-studies-paper-i-6-1.pdf` |
| PDFs where every page has an image and no text | 120 |

- **The one text-layer file** (2023 Prelims GS Paper I) has an OCR layer of mixed quality: page 1 is visibly garbled (Hindi header text such as `ftlql~ ~t~`). Pages 44-46 are blank "space for rough work" pages and legitimately have almost no text. English-body accuracy has **not** yet been assessed; do not trust this layer without validation. Treat it as needing OCR too.
- **Consequence: OCR is required for essentially the entire corpus (120/121, 1,571 of 1,619 pages).** Text extraction alone cannot convert these.
- Scan quality (visual inspection of page 1 of four files): 2026 pages are single clean ~300 dpi images (~2400x3200 px), bilingual Hindi + English. 2016-2018 files are different: each page is stored as **4-5 stacked horizontal image strips** (about 1700x500 px each), so pages must be re-assembled before OCR. 2019, 2021, 2022, 2024, 2025 and 2026 have exactly one image per page. 2020 (1-4 images on some pages) and 2023 (up to 12 on one paper) are mixed and need a per-page render rather than image extraction.
- Papers are **bilingual** (Hindi and English printed in the same booklet). The OCR language set must cover both English and Devanagari, and the Markdown must keep original wording.

Not yet measured (would need OCR): question counts per paper, accuracy of OCR, and whether any internal pages are missing/illegible inside a file. Page counts above are the PDF's own page counts only.

## 4. Classification confidence

Year, stage and paper come from folder and file names. Because the files have no text, this could not be cross-checked automatically. I looked at page 1 of four files (2017 English, 2017 Hindi, 2026 GS-IV, 2026 Prelims Paper 1) and all matched their names. The other 117 are **name-based only** until OCR lets a script read each paper's title block.

Naming issues found (no files were renamed):

- `2017/english-20-1.pdf` and `2017/HINDI_1.pdf` sit at the year folder root, not under `Main/` (every other year keeps them in `Main/`). Page-1 stamps read "CS (MAIN) Exam: 2017", so they are the 2017 Mains qualifying papers.
- 2026 uses `Main 2026/` and `Preliminary 2026/` folder names and generic file names (`GS - 1.pdf`, `GS -  4.pdf` with a double space, `Paper 1.pdf`, `Paper 2.pdf`). Only `GS - 4` and `Paper 1` were visually confirmed; GS-1/2/3 and Paper 2 should be confirmed after OCR.
- Many files use opaque suffixes (`-18-1`, `-9-1`, `-0`) that carry no meaning; do not rely on them.
- Folder `Main/General/` holds Essay and GS I-IV. Anthropology is under `Main/Optional/`.
- Files marked Prelims "Paper II" are the CSAT paper.

## 5. Practical issues

1. **Repository size.** 633 MB of PDFs are currently untracked. GitHub rejects single files over 100 MB (largest is 34 MB, so each file is allowed), but committing 633 MB makes the fork heavy and cloning slow, and git history cannot be shrunk later without rewriting it. Decide before the first commit: (a) keep PDFs out of git (`.gitignore`) and commit only generated Markdown/inventory, or (b) use Git LFS. The repository is public.
2. **Tooling on this machine.** Available: Python 3.12, `pdftotext` (Poppler), `pypdf`, `Pillow`. **Not installed:** PyMuPDF, pdfplumber, Tesseract, OCRmyPDF, `pdftoppm`/`pdfimages`, Ghostscript, any OCR Python package. Windows' built-in OCR has only `en-GB`/`en-US` (no Hindi), so it cannot read Devanagari. PyPI is reachable (PyMuPDF 2.3 is offered).
3. **No Hindi OCR is available yet**, which matters because every booklet is bilingual.

## 6. Recommended conversion strategy (for your approval - not started)

1. **Install tools** (needs your OK; all are user-level installs): `pymupdf` for page rendering, plus Tesseract with `eng` and `hin` models (via `winget`), or an alternative such as `rapidocr`/`easyocr` if you prefer a pip-only route.
2. **Render pages to images** at 300 dpi into a git-ignored work folder (re-assemble the 5-strip pages for 2016-2018 first). Never write into `Previous Year Question Papers/`.
3. **Pilot on 3 papers** before anything else: 2026 Prelims GS-I (dense MCQs), 2019 Anthropology Paper I (diagrams/word limits), 2016 GS-II (strip-built page, oldest scan). Measure question-count accuracy against the printed numbering and review the output by eye. Choose the OCR engine/settings from that evidence.
4. **English-first extraction.** Each question is printed in Hindi and English; capture the English text for question banks (your Mains medium is English) and keep the Hindi OCR as a secondary, lower-priority layer.
5. **Per-page provenance.** Every extracted question records source PDF, page and question number, as required.
6. **Automated validation** in `scripts/pdf_validator/`: expected question count per paper (Prelims GS = 100, CSAT = 80; Mains counts from the instruction page), number sequence gaps, option A-D presence, duplicate detection, low-confidence flags. Anything that fails stays flagged, never silently dropped.
7. **Human spot-check** of flagged items, then process the remaining papers in order: Prelims (22), Mains GS and Essay (55), Anthropology (22), qualifying papers (22).
8. **Answers** (explanations, model answers) come only after the question bank is verified, and are labelled as AI-generated analysis, not UPSC answer keys.

## 7. Open decisions for you

- Commit PDFs to git, use Git LFS, or keep them local only (section 5.1).
- Approve installing PyMuPDF and Tesseract (eng + hin) (section 6.1).
- Whether to also OCR the Hindi text or capture English only for now.
- Whether to add an `upstream` remote (read-only fetches from `Love4684/UPSC-Preparation`).
