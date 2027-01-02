#!/usr/bin/env python3
"""Fail-fast validation for the Mains PYQ pipeline (inputs, PDFs, OCR cache, extracted records, regression guard).

Pure functions that return `Finding`s; nothing here writes data.  Levels:
  ERROR  processing cannot be considered successful
  WARN   known limitation; recorded, does not fail the run
  SKIP   a check that could not run (reason in the message); never counted as a pass

Each finding has a stable `code` (used in the run report) and a `category` that the runner maps to an exit code:
  input_unavailable   required file/dependency is missing from this machine (runner exit 3 when nothing can run, else the paper fails)
  input_invalid       the input exists but is unusable (corrupt PDF, wrong page count, duplicate, unsupported type)
  cache_invalid       OCR cache is missing, partial, empty or belongs to another PDF
  record_invalid      extracted records are malformed or inconsistent
  output_invalid      output file missing, empty, unparseable or stale
  regression          new output would overwrite existing data with less/lower-status data

CLI (validate what is already committed, no OCR):
  python mains_validation.py [--years 2016-2026] [--codes GS1,GS2] [--no-pdf-checks] [--json OUT]
  exit 0 no errors · 1 errors · 2 bad arguments · 3 inputs unavailable (audit file unreadable)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "docs/pyq/audit_data/pdf_audit.json"
OUT_DIR = ROOT / "docs/pyq/extracted/mains"
MAINS = {"Essay": "ESSAY", "GS I": "GS1", "GS II": "GS2", "GS III": "GS3", "GS IV": "GS4",
         "Anthropology Paper I": "AN1", "Anthropology Paper II": "AN2"}
CODE_TO_AUDIT = {v: k for k, v in MAINS.items()}
STATUS_RANK = {"ocr_unverified": 0, "ai_visual_checked": 1, "ai_reviewed": 1, "human_verified": 2}
REQUIRED_FIELDS = ("qid", "year", "paper", "number", "part", "section", "is_stem", "text_ocr", "text_checked",
                   "marks", "marks_source", "word_limit", "pdf", "pdf_page", "flags", "status")
SOURCE_SIDECAR = "source.json"


@dataclass
class Finding:
    level: str  # ERROR | WARN | SKIP
    code: str
    message: str
    category: str = ""
    path: str | None = None

    def as_dict(self):
        return asdict(self)


def err(code, msg, category, path=None):
    return Finding("ERROR", code, msg, category, str(path) if path else None)


def warn(code, msg, category="", path=None):
    return Finding("WARN", code, msg, category, str(path) if path else None)


def skip(code, msg):
    return Finding("SKIP", code, msg, "", None)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_years(spec: str) -> tuple[int, int]:
    a, _, b = spec.partition("-")
    y0, y1 = int(a), int(b or a)
    if y0 > y1:
        raise ValueError(spec)
    return y0, y1


# ---------------------------------------------------------------- 1. inputs
def inventory(rows, root: Path, y0: int, y1: int, codes=None):
    """Select the Mains papers for the year/code range and report input problems.

    Returns (selected, findings).  `selected` is one entry per (year, code) that has exactly one usable audit row.
    Missing expected papers are reported separately from duplicates and unsupported files.
    """
    findings: list[Finding] = []
    want_codes = [c for c in MAINS.values() if not codes or c in codes]
    by_key: dict[tuple, list] = {}
    for r in rows:
        if r.get("stage") == "Main" and r.get("paper") in MAINS and y0 <= r["year"] <= y1:
            by_key.setdefault((r["year"], MAINS[r["paper"]]), []).append(r)
    selected = []
    seen_paths: dict[str, tuple] = {}
    seen_hash: dict[str, tuple] = {}
    for year in range(y0, y1 + 1):
        for code in want_codes:
            rs = by_key.get((year, code), [])
            if not rs:
                findings.append(err("missing_expected_paper", f"no audit row for {year} {code} ({CODE_TO_AUDIT[code]})", "input_unavailable"))
                continue
            if len(rs) > 1:
                findings.append(err("duplicate_input", f"{len(rs)} audit rows for {year} {code}: {[r['path'] for r in rs]}", "input_invalid"))
                continue
            r = rs[0]
            path = r["path"]
            if not path.lower().endswith(".pdf"):
                findings.append(err("unsupported_file", f"{year} {code}: not a .pdf file: {path}", "input_invalid", path))
                continue
            if path in seen_paths:
                findings.append(err("duplicate_input", f"{path} is used for both {seen_paths[path]} and {(year, code)}", "input_invalid", path))
                continue
            seen_paths[path] = (year, code)
            h = r.get("sha256")
            if h and h in seen_hash:
                findings.append(err("duplicate_input", f"identical PDF content (sha256) for {seen_hash[h]} and {(year, code)}", "input_invalid", path))
                continue
            if h:
                seen_hash[h] = (year, code)
            selected.append({"year": year, "code": code, "paper_id": f"mains_{year}_{code.lower()}", "pdf": path, "row": r})
    return selected, findings


# ---------------------------------------------------------------- 2. PDF
def check_pdf(root: Path, item):
    """Open the PDF and compare with the audit row.  Returns (findings, page_count or None)."""
    r, path = item["row"], root / item["pdf"]
    if not root.is_dir():
        return [err("input_dir_missing", f"repository root not found: {root}", "input_unavailable")], None
    if not path.is_file():
        return [err("input_missing", f"{item['year']} {item['code']}: PDF not found: {item['pdf']}", "input_unavailable", item["pdf"])], None
    if path.stat().st_size == 0:
        return [err("pdf_empty_file", f"{item['pdf']} is 0 bytes", "input_invalid", item["pdf"])], None
    out: list[Finding] = []
    expect = r.get("sha256")
    if expect and sha256_file(path) != expect:
        out.append(err("pdf_changed", f"{item['pdf']}: sha256 differs from the audit record (file replaced or corrupted)", "input_invalid", item["pdf"]))
    try:
        import pymupdf
    except ImportError:
        return out + [skip("pymupdf_unavailable", "PyMuPDF not installed; PDF open/page-count checks skipped")], None
    try:
        doc = pymupdf.open(str(path))
    except Exception as e:  # noqa: BLE001 - any open failure means the PDF is unusable; reported, never swallowed
        return out + [err("pdf_corrupt", f"{item['pdf']} cannot be opened: {type(e).__name__}: {e}", "input_invalid", item["pdf"])], None
    try:
        if doc.needs_pass or doc.is_encrypted:
            out.append(err("pdf_encrypted", f"{item['pdf']} is encrypted", "input_invalid", item["pdf"]))
        n = len(doc)
    finally:
        doc.close()
    if n <= 0:
        out.append(err("pdf_no_pages", f"{item['pdf']} has no pages", "input_invalid", item["pdf"]))
        return out, 0
    if r.get("pages") is not None and r["pages"] != n:
        out.append(err("pdf_page_count_mismatch", f"{item['pdf']}: {n} pages, audit says {r['pages']}", "input_invalid", item["pdf"]))
    return out, n


# ---------------------------------------------------------------- 3. OCR cache
def write_source_sidecar(cache: Path, paper_id: str, pdf_rel: str, sha: str, pages: int, provenance: str):
    d = cache / paper_id
    d.mkdir(parents=True, exist_ok=True)
    (d / SOURCE_SIDECAR).write_text(json.dumps({"paper_id": paper_id, "pdf": pdf_rel, "sha256": sha, "pages": pages,
                                                "provenance": provenance}, indent=1), encoding="utf-8")


def check_ocr_cache(cache: Path, paper_id: str, pdf_sha: str | None, pages: int, tag: str = "eng"):
    """The per-page OCR line files must exist for every page, parse, carry text and belong to this PDF."""
    d = cache / paper_id
    if not d.is_dir():
        return [err("ocr_cache_missing", f"{paper_id}: no OCR cache directory {d}", "cache_invalid", d)]
    out: list[Finding] = []
    side = d / SOURCE_SIDECAR
    if side.is_file():
        try:
            s = json.loads(side.read_text(encoding="utf-8"))
            if pdf_sha and s.get("sha256") != pdf_sha:
                out.append(err("ocr_cache_wrong_source", f"{paper_id}: OCR cache was made from a different PDF (sha256 mismatch); delete {d} and re-run", "cache_invalid", d))
            if s.get("provenance") == "adopted_existing_cache":
                out.append(warn("ocr_cache_adopted", f"{paper_id}: cache pages existed before the source sidecar was written; their origin is not proven", "cache_invalid", d))
            if s.get("pages") not in (None, pages):
                out.append(err("ocr_cache_wrong_source", f"{paper_id}: OCR cache covers {s.get('pages')} pages, the PDF has {pages}", "cache_invalid", d))
        except (OSError, json.JSONDecodeError) as e:
            out.append(err("ocr_cache_sidecar_unreadable", f"{paper_id}: {e}", "cache_invalid", side))
    else:
        out.append(warn("ocr_cache_provenance_unknown", f"{paper_id}: OCR cache has no {SOURCE_SIDECAR}; cannot prove it belongs to this PDF", "cache_invalid", d))
    with_text = empty = 0
    for n in range(1, pages + 1):
        f = d / f"page_{n:03d}.{tag}.json"
        if not f.is_file():
            out.append(err("ocr_page_missing", f"{paper_id}: OCR output missing for page {n}", "cache_invalid", f))
            continue
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
            if doc.get("page") != n or not isinstance(doc.get("lines"), list):
                raise ValueError("unexpected structure")
        except (OSError, ValueError) as e:
            out.append(err("ocr_page_malformed", f"{paper_id}: page {n} OCR file unusable: {e}", "cache_invalid", f))
            continue
        if doc["lines"]:
            with_text += 1
        else:
            empty += 1
    if pages and with_text == 0 and not any(x.code in ("ocr_page_missing", "ocr_page_malformed") for x in out):
        out.append(err("ocr_empty", f"{paper_id}: OCR produced no text on any of {pages} pages", "cache_invalid", d))
    elif empty:
        out.append(warn("ocr_blank_pages", f"{paper_id}: {empty} of {pages} page(s) have no OCR lines", "cache_invalid", d))
    return out


# ---------------------------------------------------------------- 4. records / output
def qid_ok(q) -> bool:
    """qid = <year>-M-<paper>-Q<number>[-<part>]; Essay topics are <year>-M-ESSAY-<number> where number is section letter + index (e.g. A1)."""
    qid = str(q.get("qid", ""))
    if q.get("paper") == "ESSAY":
        return qid == f"{q.get('year')}-M-ESSAY-{q.get('number')}" and str(q.get("number", ""))[:1] == q.get("section")
    m = re.fullmatch(r"(\d{4})-M-([A-Z0-9]+)-Q(\d+)(?:-([a-z]))?", qid)
    if not m:
        return False
    y, code, num, part = m.groups()
    return (int(y) == q.get("year") and code == q.get("paper") and num.lstrip("0") == str(q.get("number")).lstrip("0")
            and (part or None) == (q.get("part") or None))


def check_output(doc, year: int, code: str, pdf_rel: str, pages: int | None):
    """Validate one extracted-paper document (the JSON written by extract_mains.py)."""
    out: list[Finding] = []
    if not isinstance(doc, dict) or not isinstance(doc.get("questions"), list):
        return [err("output_malformed", "output is not an object with a 'questions' list", "output_invalid")]
    recs = doc["questions"]
    pid = f"mains_{year}_{code.lower()}"
    if doc.get("paper_id") != pid:
        out.append(err("paper_id_mismatch", f"paper_id {doc.get('paper_id')!r} != {pid!r}", "record_invalid"))
    if not isinstance(doc.get("problems"), list):
        out.append(err("output_malformed", "'problems' missing or not a list", "output_invalid"))
    elif doc["problems"]:
        out.append(warn("paper_level_validation", f"{pid}: {doc['problems']}", "record_invalid"))
    if not recs:
        return out + [err("no_records", f"{pid}: zero question records", "output_invalid")]
    seen_q, seen_text = {}, {}
    for i, q in enumerate(recs):
        tag = q.get("qid", f"#{i}") if isinstance(q, dict) else f"#{i}"
        if not isinstance(q, dict):
            out.append(err("record_malformed", f"{pid}[{i}] is not an object", "record_invalid"))
            continue
        missing = [k for k in REQUIRED_FIELDS if k not in q]
        if missing:
            out.append(err("record_missing_fields", f"{tag}: missing {missing}", "record_invalid"))
            continue
        if not qid_ok(q):
            out.append(err("qid_invalid", f"{tag}: qid does not match year/paper/number/part", "record_invalid"))
        if q["qid"] in seen_q:
            out.append(err("duplicate_qid", f"{tag} appears twice", "record_invalid"))
        seen_q[q["qid"]] = i
        if q["year"] != year or q["paper"] != code:
            out.append(err("metadata_mismatch", f"{tag}: year/paper {q['year']}/{q['paper']} != {year}/{code}", "record_invalid"))
        if q["pdf"] != pdf_rel:
            out.append(err("source_mismatch", f"{tag}: pdf {q['pdf']!r} != {pdf_rel!r}", "record_invalid"))
        pg = q["pdf_page"]
        if not isinstance(pg, int) or isinstance(pg, bool) or pg < 1 or (pages and pg > pages):
            out.append(err("page_reference_invalid", f"{tag}: pdf_page {pg!r} outside 1..{pages}", "record_invalid"))
        if not isinstance(q["text_ocr"], str) or not q["text_ocr"].strip():
            out.append(warn("empty_text", f"{tag}: empty text_ocr", "record_invalid"))
        elif not q["is_stem"]:
            key = (q["number"], q["part"], re.sub(r"\s+", " ", q["text_ocr"]).strip().lower())
            if key in seen_text:
                out.append(warn("duplicate_text", f"{tag} repeats the text of {seen_text[key]}", "record_invalid"))
            seen_text.setdefault(key, q["qid"])
        if q["status"] not in STATUS_RANK:
            out.append(err("status_unknown", f"{tag}: status {q['status']!r}", "record_invalid"))
        elif q["status"] != "ocr_unverified" and q.get("text_checked") in (None, ""):
            out.append(warn("status_without_check", f"{tag}: status {q['status']} but text_checked empty", "record_invalid"))
        if not isinstance(q["flags"], list):
            out.append(err("record_malformed", f"{tag}: flags is not a list", "record_invalid"))
    counts = check_expected_count(recs, code, pid)
    # a layout mismatch that extract_mains already reported in `problems` is the same finding: do not count it twice
    out += [f for f in counts if f.level != "WARN" or not doc.get("problems")]
    return out


def check_expected_count(recs, code, pid):
    """Compare the number of distinct question numbers with the paper layout that extract_mains.EXPECTED documents.

    A count below the documented minimum is a known limitation (21 committed papers) and only warns; a count below half of it means the
    extraction is plainly incomplete and is an error.  The committed data's worst paper is at 67 %.
    """
    try:
        from extract_mains import EXPECTED
    except ImportError:
        return [skip("expected_counts_unavailable", "extract_mains.EXPECTED could not be imported; record-count check skipped")]
    lo, hi, _ = EXPECTED.get(code, (None, None, None))
    if not lo:
        return []
    n = len({str(q.get("number")) for q in recs if isinstance(q, dict)})
    if n < lo * 0.5:
        return [err("record_count_implausible", f"{pid}: {n} distinct question number(s), the paper layout has {lo}-{hi}", "record_invalid")]
    if not lo <= n <= hi:
        return [warn("record_count_outside_layout", f"{pid}: {n} distinct question number(s), expected {lo}-{hi}", "record_invalid")]
    return []


def guard_existing(existing: dict | None, new: dict):
    """Refuse to replace an existing output with less data, lower statuses or lost manual checks."""
    if not existing:
        return []
    out: list[Finding] = []
    old = {q["qid"]: q for q in existing.get("questions", []) if isinstance(q, dict) and "qid" in q}
    new_q = {q["qid"]: q for q in new.get("questions", []) if isinstance(q, dict) and "qid" in q}
    lost = sorted(set(old) - set(new_q))
    if lost:
        out.append(err("regression_records_lost", f"new output lacks {len(lost)} existing record(s), e.g. {lost[:3]}; existing file left untouched", "regression"))
    changed_text = 0
    for qid, o in old.items():
        n = new_q.get(qid)
        if n is None:
            continue
        if STATUS_RANK.get(n.get("status"), -1) < STATUS_RANK.get(o.get("status"), 0):
            out.append(err("regression_status_downgrade", f"{qid}: {o.get('status')} -> {n.get('status')}", "regression"))
        if o.get("text_checked") not in (None, "") and n.get("text_checked") != o.get("text_checked"):
            out.append(err("regression_text_checked_lost", f"{qid}: existing text_checked would be overwritten", "regression"))
        if o.get("text_ocr") != n.get("text_ocr"):
            if STATUS_RANK.get(o.get("status"), 0) > 0 or o.get("text_checked") not in (None, ""):
                out.append(err("regression_checked_text_changed", f"{qid}: OCR text of a checked/verified record changed", "regression"))
            else:
                changed_text += 1
    if changed_text:
        out.append(warn("ocr_text_changed", f"{changed_text} unverified record(s) have different OCR text than the existing output", "regression"))
    return out


# ---------------------------------------------------------------- CLI: validate what is committed
def validate_committed(rows, root: Path, out_dir: Path, y0, y1, codes=None, pdf_checks=True):
    sel, findings = inventory(rows, root, y0, y1, codes)
    per_paper = {}
    for item in sel:
        f: list[Finding] = []
        pages = item["row"].get("pages")
        if pdf_checks:
            f, n = check_pdf(root, item)
            pages = n if n else pages
        else:
            f.append(skip("pdf_checks_skipped", f"{item['paper_id']}: PDF checks disabled"))
        p = out_dir / f"{item['year']}_{item['code']}.json"
        if not p.is_file():
            f.append(err("output_missing", f"{p.name} not found", "output_invalid", p))
        else:
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                f.append(err("output_malformed", f"{p.name}: {e}", "output_invalid", p))
            else:
                f += check_output(doc, item["year"], item["code"], item["pdf"], pages)
        per_paper[item["paper_id"]] = f
    return sel, findings, per_paper


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--codes")
    ap.add_argument("--no-pdf-checks", action="store_true", help="do not open PDFs (use when the PDFs are not on this machine)")
    ap.add_argument("--json", type=Path, help="write the findings as JSON")
    ap.add_argument("--audit", type=Path, default=AUDIT)
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    try:
        y0, y1 = parse_years(a.years)
    except ValueError:
        print(f"error: --years must look like 2016-2026 or 2024, got {a.years!r}", file=sys.stderr)
        return 2
    codes = set(a.codes.split(",")) if a.codes else None
    if codes and not codes <= set(MAINS.values()):
        print(f"error: unknown --codes {sorted(codes - set(MAINS.values()))}; valid: {sorted(MAINS.values())}", file=sys.stderr)
        return 2
    try:
        rows = json.loads(a.audit.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"error: cannot read audit file {a.audit}: {e}", file=sys.stderr)
        return 3
    sel, findings, per_paper = validate_committed(rows, a.root, a.root / "docs/pyq/extracted/mains", y0, y1, codes, not a.no_pdf_checks)
    allf = findings + [x for v in per_paper.values() for x in v]
    n = {lv: sum(1 for x in allf if x.level == lv) for lv in ("ERROR", "WARN", "SKIP")}
    for x in allf:
        if x.level == "ERROR":
            print(f"[ERROR] {x.code}: {x.message}")
    by_code = {}
    for x in allf:
        by_code.setdefault((x.level, x.code), 0)
        by_code[(x.level, x.code)] += 1
    for (lv, c), k in sorted(by_code.items()):
        if lv in ("WARN", "SKIP"):
            print(f"[{lv:5}] {c}: {k}" + (" (check not run; see --no-pdf-checks)" if lv == "SKIP" else ""))
    print(f"mains validation: papers={len(sel)} errors={n['ERROR']} warnings={n['WARN']} skipped_checks={n['SKIP']}")
    if a.json:
        a.json.write_text(json.dumps({"papers": len(sel), "counts": n, "findings": [x.as_dict() for x in allf]}, indent=1), encoding="utf-8")
    return 1 if n["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main())
