"""Repository-wide consistency checks (pure functions; each returns a list of Finding).

Severity: ERROR = the repository is inconsistent or a rule is broken (CI fails);
          WARN  = a documented data limitation that is still visible in the data (reported, never hidden, does not fail CI).
Checks never modify files.  Nothing here verifies the *text accuracy* of a PYQ: structural validation is not proof of accuracy.
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]

# Verification vocabularies, lowest to highest.  A status may never move to a lower rank.
EXTRACTION_STATUSES = ["ocr_unverified", "ai_reviewed", "human_verified"]
MAPPING_STATUSES = ["ai_mapped_unverified", "ai_reviewed", "human_verified"]
CONFIDENCE = {"high", "medium", "low"}
DIMENSIONS = {"static", "current_affairs", "mixed"}
MAINS_CODES = {"GS1", "GS2", "GS3", "GS4", "ESSAY", "AN1", "AN2"}
QID_MAINS = re.compile(r"^(\d{4})-M-(GS[1-4]|ESSAY|AN[12])-(Q\d{2}(?:-[a-h])?|[AB]\d)$")
QID_PRE = re.compile(r"^(\d{4})-P-(GS1|CSAT)-Q(\d{3})$")
PERSONAL_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]|/home/[a-z][\w.-]*/|[\\/]AppData[\\/]|scratchpad", re.I)
SKIP_DIRS = {".git", "Previous Year Question Papers", ".pyq_work", "__pycache__", "node_modules"}


@dataclass
class Finding:
    severity: str  # ERROR | WARN
    check: str
    path: str
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.check}: {self.path}: {self.message}"


def _walk(root: Path, suffixes: tuple[str, ...]):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in suffixes and not (set(p.relative_to(root).parts) & SKIP_DIRS):
            yield p


def _rel(p: Path, root: Path) -> str:
    return p.relative_to(root).as_posix()


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------------------------- inventory
def inventory(root: Path = ROOT) -> dict:
    """Actual file counts (working tree, excluding .git and the source-PDF folder)."""
    by_ext: dict[str, int] = {}
    by_top: dict[str, int] = {}
    total = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or (set(p.relative_to(root).parts) & SKIP_DIRS):
            continue
        total += 1
        by_ext[p.suffix.lower() or "(none)"] = by_ext.get(p.suffix.lower() or "(none)", 0) + 1
        top = p.relative_to(root).parts[0] if len(p.relative_to(root).parts) > 1 else "(root)"
        by_top[top] = by_top.get(top, 0) + 1
    pdf_dir = root / "Previous Year Question Papers"
    pdfs = list(pdf_dir.rglob("*.pdf")) if pdf_dir.is_dir() else []
    return {"files_excluding_pdf_folder": total, "by_extension": by_ext, "by_top_folder": by_top, "source_pdfs_on_disk": len(pdfs)}


# ---------------------------------------------------------------------------------------------- JSON and links
def check_json(root: Path = ROOT) -> list[Finding]:
    out = []
    for p in _walk(root, (".json",)):
        try:
            _load(p)
        except (ValueError, OSError) as e:
            out.append(Finding("ERROR", "json_valid", _rel(p, root), f"invalid JSON: {e}"))
    return out


_FENCE = re.compile(r"^\s*(```|~~~)")
_LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def markdown_links(text: str) -> list[str]:
    links, fenced = [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        line = re.sub(r"`[^`]*`", "", line)  # inline code is not a link
        links += _LINK.findall(line)
    return links


def check_markdown_links(root: Path = ROOT, only: list[Path] | None = None) -> list[Finding]:
    out = []
    files = only if only is not None else list(_walk(root, (".md",)))
    for p in files:
        for target in markdown_links(p.read_text(encoding="utf-8")):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
                continue  # external URL, mailto or in-page anchor
            path = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not path:
                continue
            dest = (root / path.lstrip("/")) if path.startswith("/") else (p.parent / path)
            if not dest.exists():
                out.append(Finding("ERROR", "markdown_links", _rel(p, root), f"broken link -> {target}"))
    return out


# ---------------------------------------------------------------------------------------------- PYQ extraction
def _audit_pages(root: Path) -> dict[str, int]:
    f = root / "docs/pyq/audit_data/pdf_audit.json"
    if not f.is_file():
        return {}
    return {r["path"].replace("\\", "/"): r["pages"] for r in _load(f)}


def extraction_files(root: Path = ROOT):
    return sorted((root / "docs/pyq/extracted/mains").glob("*.json")), sorted((root / "docs/pyq/extracted/prelims").glob("*.json"))


def check_extraction(root: Path = ROOT) -> tuple[list[Finding], dict]:
    """Schema, duplicate ids, numbering, page references, marks and verification statuses of the extraction JSON."""
    out: list[Finding] = []
    pages = _audit_pages(root)
    seen: dict[str, str] = {}
    m = {"mains_papers": 0, "mains_records": 0, "mains_papers_failing_checksums": 0, "prelims_papers": 0, "prelims_records": 0,
         "prelims_expected": 0, "prelims_missing": 0, "prelims_options_incomplete": 0, "statuses": {}}
    mains, pre = extraction_files(root)

    def common(rec: dict, rel: str, kind: str):
        qid = rec.get("qid", "")
        rx = QID_MAINS if kind == "mains" else QID_PRE
        if not rx.match(qid):
            out.append(Finding("ERROR", "qid_format", rel, f"bad qid {qid!r}"))
        if qid in seen:
            out.append(Finding("ERROR", "duplicate_qid", rel, f"{qid} also in {seen[qid]}"))
        seen[qid] = rel
        st = rec.get("status")
        m["statuses"][st] = m["statuses"].get(st, 0) + 1
        if st not in EXTRACTION_STATUSES:
            out.append(Finding("ERROR", "status_vocabulary", rel, f"{qid}: unknown status {st!r}"))
        if st == "human_verified" and not (rec.get("verified_by") and rec.get("verified_on") and rec.get("text_checked")):
            out.append(Finding("ERROR", "verification_evidence", rel, f"{qid}: human_verified without verified_by/verified_on/text_checked"))
        if st != "human_verified" and rec.get("text_checked"):
            out.append(Finding("ERROR", "verification_consistency", rel, f"{qid}: text_checked set but status is {st!r}"))
        pdf, pg = rec.get("pdf"), rec.get("pdf_page")
        if not pdf or not isinstance(pg, int) or pg < 1:
            out.append(Finding("ERROR", "page_reference", rel, f"{qid}: missing pdf/pdf_page"))
        elif pages and pdf.replace("\\", "/") in pages and pg > pages[pdf.replace("\\", "/")]:
            out.append(Finding("ERROR", "page_reference", rel, f"{qid}: page {pg} beyond PDF length {pages[pdf.replace(chr(92), '/')]}"))
        elif pages and pdf.replace("\\", "/") not in pages:
            out.append(Finding("ERROR", "page_reference", rel, f"{qid}: pdf not in audit list: {pdf}"))
        if not (rec.get("text_ocr") or "").strip():
            out.append(Finding("WARN", "empty_text", rel, f"{qid}: empty text_ocr"))

    for f in mains:
        rel = _rel(f, root)
        d = _load(f)
        m["mains_papers"] += 1
        for k in ("paper_id", "problems", "questions"):
            if k not in d:
                out.append(Finding("ERROR", "schema", rel, f"missing key {k}"))
        recs = d.get("questions", [])
        m["mains_records"] += len(recs)
        year, code = f.stem.split("_")
        for r in recs:
            common(r, rel, "mains")
            if str(r.get("year")) != year or r.get("paper") != code:
                out.append(Finding("ERROR", "paper_metadata", rel, f"{r.get('qid')}: year/paper do not match the file name"))
            mk = r.get("marks")
            if isinstance(mk, dict):  # stem line such as "10x5=50": {'each','count','total'}
                if not (r.get("is_stem") and mk.get("each", 0) * mk.get("count", 0) == mk.get("total")):
                    out.append(Finding("ERROR", "marks", rel, f"{r.get('qid')}: inconsistent stem marks {mk!r}"))
            elif mk is not None and (not isinstance(mk, (int, float)) or mk <= 0 or mk > 250):
                out.append(Finding("ERROR", "marks", rel, f"{r.get('qid')}: implausible marks {mk!r}"))
            if r.get("marks") is not None and not r.get("marks_source"):
                out.append(Finding("ERROR", "marks", rel, f"{r.get('qid')}: marks without marks_source"))
        problems = d.get("problems", [])
        flagged = [r for r in recs if "paper_level_validation_failed" in r.get("flags", [])]
        if problems:
            m["mains_papers_failing_checksums"] += 1
            if len(flagged) != len(recs):
                out.append(Finding("ERROR", "flag_consistency", rel, "paper has validation problems but not every record carries paper_level_validation_failed"))
        elif flagged:
            out.append(Finding("ERROR", "flag_consistency", rel, "records flagged paper_level_validation_failed but the paper reports no problems"))
        if not problems and code in ("GS1", "GS2", "GS3"):  # recompute the checksum that the extractor claims passed
            tot = sum(r["marks"] for r in recs if r.get("marks") and not r.get("is_stem"))
            if abs(tot - 250) > 0.01:
                out.append(Finding("ERROR", "marks_checksum", rel, f"marks sum {tot} != 250 although the paper reports no problems"))
        if not problems and code in ("AN1", "AN2"):
            per: dict[str, float] = {}
            for r in recs:
                if r.get("marks") and not r.get("is_stem"):
                    per[r["number"]] = per.get(r["number"], 0) + r["marks"]
            bad = {k: v for k, v in per.items() if abs(v - 50) > 0.01}
            if bad:
                out.append(Finding("ERROR", "marks_checksum", rel, f"question marks != 50 although the paper reports no problems: {bad}"))
        if problems:
            out.append(Finding("WARN", "paper_validation", rel, "; ".join(problems)[:200]))

    for f in pre:
        rel = _rel(f, root)
        d = _load(f)
        m["prelims_papers"] += 1
        for k in ("expected", "found", "missing", "validator_passed", "questions"):
            if k not in d:
                out.append(Finding("ERROR", "schema", rel, f"missing key {k}"))
        recs = d.get("questions", [])
        m["prelims_records"] += len(recs)
        m["prelims_expected"] += d.get("expected", 0)
        nums = [r.get("number") for r in recs]
        if len(nums) != len(set(nums)):
            out.append(Finding("ERROR", "duplicate_number", rel, "a question number appears twice"))
        missing = sorted(set(range(1, d.get("expected", 0) + 1)) - set(nums))
        if missing != sorted(d.get("missing", [])):
            out.append(Finding("ERROR", "missing_numbers", rel, f"'missing' field {d.get('missing')} disagrees with recomputed {missing}"))
        m["prelims_missing"] += len(missing)
        if missing:
            out.append(Finding("WARN", "missing_numbers", rel, f"{len(missing)} question numbers not recovered: {missing[:12]}{'...' if len(missing) > 12 else ''}"))
        year, code = f.stem.split("_")
        for r in recs:
            common(r, rel, "prelims")
            if str(r.get("year")) != year or r.get("paper") != code:
                out.append(Finding("ERROR", "paper_metadata", rel, f"{r.get('qid')}: year/paper do not match the file name"))
            if not isinstance(r.get("number"), int) or not (1 <= r["number"] <= d.get("expected", 0)):
                out.append(Finding("ERROR", "numbering", rel, f"{r.get('qid')}: number {r.get('number')!r} outside 1..{d.get('expected')}"))
            elif r.get("qid", "")[-3:] != f"{r['number']:03d}":
                out.append(Finding("ERROR", "numbering", rel, f"{r.get('qid')}: qid disagrees with number {r['number']}"))
            opts = r.get("options_ocr") or {}
            flagged = "options_incomplete" in r.get("flags", [])
            incomplete = set(opts) != set("abcd")
            if incomplete and not flagged:
                out.append(Finding("ERROR", "options", rel, f"{r.get('qid')}: options {sorted(opts)} but record not flagged options_incomplete"))
            if not incomplete and flagged:
                out.append(Finding("ERROR", "options", rel, f"{r.get('qid')}: flagged options_incomplete but options a-d are all present"))
            if incomplete:
                m["prelims_options_incomplete"] += 1
    return out, m


# ---------------------------------------------------------------------------------------------- topic ids and mapping
def topic_ids(root: Path = ROOT) -> tuple[set[str], set[str]]:
    idx = _load(root / "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json")
    topics = {t["topic_id"] for t in idx}
    subs = {s["id"] for t in idx for s in t["subtopics"]}
    return topics, subs


def check_mapping(root: Path = ROOT) -> tuple[list[Finding], dict]:
    out: list[Finding] = []
    topics, subs = topic_ids(root)
    valid = topics | subs
    ext_ids: set[str] = set()
    stems: set[str] = set()
    mains, pre = extraction_files(root)
    for f in mains + pre:
        for r in _load(f)["questions"]:
            ext_ids.add(r["qid"])
            if r.get("is_stem"):
                stems.add(r["qid"])
    mapped: dict[str, str] = {}
    m = {"records": 0, "unmatched": 0, "low_confidence_matched": 0, "confidence": {}, "statuses": {}}
    for f in sorted((root / "docs/pyq/topic_mapping").glob("*.json")):
        d = _load(f)
        if not (isinstance(d, list) and d and isinstance(d[0], dict) and "qid" in d[0]):
            continue  # topic_coverage.json and other summaries
        rel = _rel(f, root)
        for r in d:
            m["records"] += 1
            q = r.get("qid")
            if q in mapped:
                out.append(Finding("ERROR", "duplicate_mapping", rel, f"{q} also mapped in {mapped[q]}"))
            mapped[q] = rel
            if q not in ext_ids:
                out.append(Finding("ERROR", "mapping_orphan", rel, f"{q} has no extracted record"))
            st = r.get("mapping_status")
            m["statuses"][st] = m["statuses"].get(st, 0) + 1
            if st not in MAPPING_STATUSES:
                out.append(Finding("ERROR", "status_vocabulary", rel, f"{q}: unknown mapping_status {st!r}"))
            for key in ("primary_topic", *[]):
                pt = r.get(key)
                if pt and pt not in valid:
                    out.append(Finding("ERROR", "topic_id", rel, f"{q}: unknown primary topic {pt!r}"))
            sec = r.get("secondary_topics") or []
            for s in sec:
                if s not in valid:
                    out.append(Finding("ERROR", "topic_id", rel, f"{q}: unknown secondary topic {s!r}"))
            if len(sec) != len(set(sec)) or r.get("primary_topic") in sec:
                out.append(Finding("ERROR", "duplicate_mapping", rel, f"{q}: repeated topic id in primary/secondary"))
            if len(sec) > 3:
                out.append(Finding("ERROR", "topic_id", rel, f"{q}: more than 3 secondary topics"))
            if q in stems or r.get("is_stem"):
                if r.get("primary_topic"):
                    out.append(Finding("ERROR", "mapping_stem", rel, f"{q}: a stem must not carry a primary topic"))
                continue
            conf = r.get("confidence")
            m["confidence"][conf] = m["confidence"].get(conf, 0) + 1
            if conf not in CONFIDENCE:
                out.append(Finding("ERROR", "confidence", rel, f"{q}: bad confidence {conf!r}"))
            if r.get("dimension") not in DIMENSIONS:
                out.append(Finding("ERROR", "dimension", rel, f"{q}: bad dimension {r.get('dimension')!r}"))
            if r.get("unmatched"):
                m["unmatched"] += 1
                if r.get("primary_topic"):
                    out.append(Finding("ERROR", "mapping_unmatched", rel, f"{q}: unmatched but has a primary topic"))
                if not r.get("unmatched_note"):
                    out.append(Finding("ERROR", "mapping_unmatched", rel, f"{q}: unmatched without note"))
            elif not r.get("primary_topic") and r.get("theme") != "stem":
                out.append(Finding("ERROR", "mapping_unmatched", rel, f"{q}: no primary topic and not marked unmatched"))
            elif conf == "low":
                m["low_confidence_matched"] += 1
    for q in sorted(ext_ids - set(mapped)):
        out.append(Finding("ERROR", "mapping_missing", "docs/pyq/topic_mapping", f"{q} is extracted but not mapped"))
    return out, m


# ---------------------------------------------------------------------------------------------- no status downgrade
def _rank(status, vocab):
    return vocab.index(status) if status in vocab else -1


def find_downgrades(base: dict[str, str], current: dict[str, str], vocab: list[str]) -> list[str]:
    """qids whose status in `current` ranks below `base`, or that disappeared."""
    bad = []
    for q, s in base.items():
        if q not in current:
            bad.append(f"{q}: record removed (was {s})")
        elif _rank(current[q], vocab) < _rank(s, vocab):
            bad.append(f"{q}: {s} -> {current[q]}")
    return bad


def _statuses_in_tree(read, files, key_status, qkey="qid") -> dict[str, str]:
    out = {}
    for name in files:
        d = json.loads(read(name))
        recs = d["questions"] if isinstance(d, dict) else d
        for r in recs:
            if qkey in r:
                out[r[qkey]] = r.get(key_status)
    return out


def check_no_downgrade(root: Path = ROOT, base_ref: str = "origin/main") -> list[Finding]:
    """Compare every extraction/mapping status with the same file at `base_ref` (git). Skips with a WARN when git/ref is unavailable."""
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")
    probe = git("rev-parse", "--verify", "--quiet", base_ref)
    if probe.returncode != 0:
        return [Finding("WARN", "no_downgrade", base_ref, "base ref not available; downgrade check skipped (CI must fetch it)")]
    ls = git("ls-tree", "-r", "--name-only", base_ref, "docs/pyq/extracted", "docs/pyq/topic_mapping")
    if ls.returncode != 0:
        return [Finding("ERROR", "no_downgrade", base_ref, f"git ls-tree failed: {ls.stderr.strip()[:120]}")]
    out = []
    for name in sorted(n for n in ls.stdout.splitlines() if n.endswith(".json") and "/validator/" not in n):
        show = git("show", f"{base_ref}:{name}")
        if show.returncode != 0:
            out.append(Finding("ERROR", "no_downgrade", name, "cannot read base version"))
            continue
        cur = root / name
        if not cur.is_file():
            out.append(Finding("ERROR", "no_downgrade", name, "file removed relative to base"))
            continue
        b, c = json.loads(show.stdout), _load(cur)
        is_map = "topic_mapping" in name
        brecs = b["questions"] if isinstance(b, dict) and "questions" in b else b
        crecs = c["questions"] if isinstance(c, dict) and "questions" in c else c
        if not (isinstance(brecs, list) and brecs and isinstance(brecs[0], dict) and "qid" in brecs[0]):
            continue
        key, vocab = ("mapping_status", MAPPING_STATUSES) if is_map else ("status", EXTRACTION_STATUSES)
        key_c = key if is_map else "status"
        bm = {r["qid"]: r.get(key) for r in brecs if "qid" in r}
        cm = {r["qid"]: r.get(key_c) for r in crecs if "qid" in r}
        for msg in find_downgrades(bm, cm, vocab):
            out.append(Finding("ERROR", "no_downgrade", name, msg))
    return out


# ---------------------------------------------------------------------------------------------- portability
def check_portability(root: Path = ROOT) -> list[Finding]:
    """No personal/machine-specific paths in code or CI config."""
    out = []
    for p in list(_walk(root / "scripts", (".py",))) + list(_walk(root / ".github", (".yml", ".yaml"))) if (root / ".github").exists() else list(_walk(root / "scripts", (".py",))):
        if "tests" in p.relative_to(root).parts or p.name == "repo_checks.py":
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if PERSONAL_PATH.search(line):
                out.append(Finding("ERROR", "portability", f"{_rel(p, root)}:{i}", line.strip()[:100]))
    return out


# ---------------------------------------------------------------------------------------------- generated report consistency
def check_quality_report(root: Path = ROOT, metrics: dict | None = None) -> list[Finding]:
    """The numbers quoted in EXTRACTION_QUALITY.md must equal the numbers recomputed from the JSON."""
    f = root / "docs/pyq/quality_reports/EXTRACTION_QUALITY.md"
    if not f.is_file():
        return [Finding("ERROR", "report_consistency", "docs/pyq/quality_reports/EXTRACTION_QUALITY.md", "missing")]
    if metrics is None:
        metrics = check_extraction(root)[1]
    t = f.read_text(encoding="utf-8")
    out = []
    mm = re.search(r"Mains papers processed: \*\*(\d+)\*\*; passing all checksums: \*\*(\d+)\*\*; records: \*\*(\d+)\*\*", t)
    pm = re.search(r"Prelims questions expected \*\*(\d+)\*\*, recovered \*\*(\d+)\*\*", t)
    if not mm or not pm:
        return [Finding("ERROR", "report_consistency", _rel(f, root), "headline sentences not found")]
    want_m = (metrics["mains_papers"], metrics["mains_papers"] - metrics["mains_papers_failing_checksums"], metrics["mains_records"])
    if tuple(map(int, mm.groups())) != want_m:
        out.append(Finding("ERROR", "report_consistency", _rel(f, root), f"Mains line {mm.groups()} != recomputed {want_m}"))
    want_p = (metrics["prelims_expected"], metrics["prelims_records"])
    if tuple(map(int, pm.groups())) != want_p:
        out.append(Finding("ERROR", "report_consistency", _rel(f, root), f"Prelims line {pm.groups()} != recomputed {want_p}"))
    return out


# ---------------------------------------------------------------------------------------------- corrections layer and evidence register
def _all_records(root: Path) -> dict[str, dict]:
    out = {}
    for f in sum(extraction_files(root), []):
        for r in _load(f).get("questions", []):
            out[r["qid"]] = r
    return out


def check_registers(root: Path = ROOT) -> list[Finding]:
    """Corrections keep the original OCR value; the register refers to real records and real pages; AI work is never labelled human."""
    out: list[Finding] = []
    recs = _all_records(root)
    cf = root / "docs/pyq/corrections/ai_visual_corrections.json"
    if cf.is_file():
        d = _load(cf)
        ids = set()
        for c in d.get("corrections", []):
            cid, q = c.get("correction_id"), c.get("qid")
            if cid in ids:
                out.append(Finding("ERROR", "corrections", _rel(cf, root), f"duplicate correction_id {cid}"))
            ids.add(cid)
            r = recs.get(q)
            if r is None:
                out.append(Finding("ERROR", "corrections", _rel(cf, root), f"{cid}: unknown qid {q}"))
                continue
            field = c.get("field", "")
            stored = r.get("text_ocr") if field == "text" else (r.get("options_ocr") or {}).get(field.split(":")[-1]) if field.startswith("option:") else None
            if stored is None or c.get("ocr_value") != stored:
                out.append(Finding("ERROR", "corrections", _rel(cf, root), f"{cid}: ocr_value does not equal the stored original for {q} {field} (originals must be preserved)"))
            if c.get("evidence", {}).get("pdf_page") != r.get("pdf_page"):
                out.append(Finding("ERROR", "corrections", _rel(cf, root), f"{cid}: page reference differs from the record"))
            if c.get("reviewer_kind") == "ai" and (c.get("human_verified") or c.get("status") == "human_verified"):
                out.append(Finding("ERROR", "corrections", _rel(cf, root), f"{cid}: AI review labelled human verified"))
    rf = root / "docs/pyq/verification_register.json"
    if rf.is_file():
        d = _load(rf)
        att = d.get("owner_attestation", {})
        if att and not att.get("record_level_evidence") and (att.get("verifier_identity") or att.get("verification_dates")):
            out.append(Finding("ERROR", "register", _rel(rf, root), "owner attestation without record-level evidence must not name verifiers or dates"))
        for rev in d.get("ai_reviews", []):
            for it in rev.get("items", []):
                r = recs.get(it.get("qid"))
                if r is None:
                    out.append(Finding("ERROR", "register", _rel(rf, root), f"{rev.get('review_id')}: unknown qid {it.get('qid')}"))
                elif it.get("pdf_page") != r.get("pdf_page"):
                    out.append(Finding("ERROR", "register", _rel(rf, root), f"{it['qid']}: pdf_page differs from the record"))
    return out


def run_all(root: Path = ROOT, base_ref: str | None = None) -> tuple[list[Finding], dict]:
    findings: list[Finding] = []
    findings += check_json(root)
    ext_f, ext_m = check_extraction(root)
    map_f, map_m = check_mapping(root)
    findings += ext_f + map_f
    findings += check_quality_report(root, ext_m)
    findings += check_portability(root)
    findings += check_registers(root)
    if base_ref:
        findings += check_no_downgrade(root, base_ref)
    return findings, {"extraction": ext_m, "mapping": map_m}
