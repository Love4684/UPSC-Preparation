#!/usr/bin/env python3
"""Run the OCR + extraction pipeline over the PDF corpus listed in docs/pyq/audit_data/pdf_audit.json, with honest failure accounting.

  python run_corpus.py mains   [--years 2016-2026] [--codes GS1,GS2,...] [--skip-ocr] [--fail-fast] [--report FILE]
  python run_corpus.py prelims [--years ...] [--papers GS1,CSAT]

Mains stages (a failure skips that paper's later stages, never the other papers unless --fail-fast):
  inventory (global) ; per paper: input_check -> ocr_lines -> ocr_cache_check -> extract_mains -> validate_output -> publish
  then, unless --no-diagnostics, an independent `repo_checks` diagnostic that runs even after failures; it can add a failure but can
  never hide one.
Prelims stages per paper: prelims_pages -> validate_prelims -> build_prelims_records (output freshness checked for each).

Mains output docs/pyq/extracted/mains/<year>_<code>.json is written only after validation passes, by an atomic replace.  An existing
file is never replaced by fewer records, lower verification statuses or lost manual checks (see mains_validation.guard_existing).
Working data lives in PYQ_WORK (git-ignored).  Every run writes a JSON report (--report, default
<PYQ_WORK>/run_reports/<pipeline>_<run-id>.json) and full subprocess logs beside it.

Exit codes
  0  every required stage succeeded and final validation passed
  1  one or more stages or validation checks failed (the report lists each failure once)
  2  invalid command-line arguments or configuration (bad --years/--codes/--jobs/--timeout, nothing matched)
  3  required input or dependency unavailable: audit file unreadable, PDF folder missing, Tesseract missing when OCR is needed, or
     nothing could be processed and every failure is an unavailable input
  4  unexpected internal runner error (a bug here; traceback on stderr) or the run report could not be written
The Prelims validator exits 1 when it finds content problems (e.g. missing question numbers); that is recorded data, not a failed
stage, so 0 and 1 are both accepted for it and any other code fails.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mains_validation as mv  # noqa: E402
import ocr_config as cfg  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
AUDIT = ROOT / "docs/pyq/audit_data/pdf_audit.json"
CACHE = cfg.work_dir()  # working data (git-ignored .pyq_work by default; override with PYQ_WORK)
PDF_DIR = "Previous Year Question Papers"
MAINS = mv.MAINS
PRE = {"Prelims GS Paper I": ("GS1", 100), "Prelims CSAT (GS Paper II)": ("CSAT", 80)}
VALIDATOR_OK = (0, 1)
SCHEMA_VERSION = 1
EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_UNAVAILABLE, EXIT_INTERNAL = 0, 1, 2, 3, 4


# ------------------------------------------------------------------ structured results
@dataclass
class StageResult:
    name: str
    paper: str | None
    status: str  # success | failed | skipped
    category: str = ""  # failure / skip category, empty on success
    returncode: int | None = None
    error: str = ""
    started: str = ""
    ended: str = ""
    duration_s: float = 0.0
    inputs: list = field(default_factory=list)
    outputs: list = field(default_factory=list)
    summary: str = ""
    errors: int = 0  # validation ERROR findings behind this result
    warnings: int = 0
    skipped_checks: int = 0
    diagnostic: bool = False
    log: str = ""


@dataclass
class Outcome:
    """What a stage function reports back; the runner turns it into a StageResult."""
    ok: bool = True
    category: str = ""
    returncode: int | None = None
    error: str = ""
    inputs: list = field(default_factory=list)
    outputs: list = field(default_factory=list)
    summary: str = ""
    findings: list = field(default_factory=list)
    log: str = ""


def from_findings(findings, **kw) -> Outcome:
    errs = [f for f in findings if f.level == "ERROR"]
    o = Outcome(findings=findings, **kw)
    if errs:
        o.ok, o.category = False, errs[0].category or "validation_failed"
        o.error = "; ".join(f"{f.code}: {f.message}" for f in errs[:3]) + (f" (+{len(errs) - 3} more)" if len(errs) > 3 else "")
    return o


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(cmd, timeout=None):
    """Run a child Python script. Returns (returncode, combined output). Module-level so tests can replace it."""
    r = subprocess.run([sys.executable, "-X", "utf8", *map(str, cmd)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def last_line(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def check_output_file(path, started: float, kind="json"):
    """Return (category, message) when an expected output is missing, empty, unparseable or older than the stage start."""
    path = Path(path)
    if not path.is_file():
        return "output_missing", f"expected output missing: {path.name}"
    if path.stat().st_size == 0:
        return "output_empty", f"expected output is empty: {path.name}"
    if path.stat().st_mtime < started - 2:  # 2 s of filesystem timestamp slack
        return "output_stale", f"output was not written by this run (older than the stage start): {path.name}"
    if kind == "json":
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return "output_malformed", f"output is not valid JSON: {path.name}: {e}"
    return None


class Runner:
    def __init__(self, conf):
        self.c = conf
        self.results: list[StageResult] = []
        self.papers: dict[str, dict] = {}  # paper id -> {"pdf", "published", "output"}
        self.stop = False

    def rel(self, p) -> str:
        p = Path(p)
        for base in (self.c["root"], self.c["work"]):
            try:
                return p.resolve().relative_to(Path(base).resolve()).as_posix()
            except (ValueError, OSError):
                continue
        return p.name  # never record an absolute machine path

    def scrub(self, text: str) -> str:
        """Replace absolute repository/work paths in messages destined for the report, so it carries no machine-specific path."""
        for base, label in ((self.c["work"], "<work>"), (self.c["root"], "<repo>")):  # work first: it is usually inside the repo
            for form in {str(base), Path(base).as_posix(), str(Path(base).resolve()), Path(base).resolve().as_posix()}:
                text = text.replace(form, label)
        return text

    def stage(self, name, paper, fn, *, diagnostic=False) -> StageResult:
        t0, s0 = time.time(), now_iso()
        try:
            o = fn()
        except Exception as e:  # noqa: BLE001 - becomes a failed stage with its traceback in the log; never converted to success
            o = Outcome(ok=False, category="exception", error=f"{type(e).__name__}: {e}", log=traceback.format_exc())
        r = StageResult(name=name, paper=paper, status="success" if o.ok else "failed", category="" if o.ok else (o.category or "failed"),
                        returncode=o.returncode, error=self.scrub(o.error), started=s0, ended=now_iso(), duration_s=round(time.time() - t0, 3),
                        inputs=[self.rel(p) for p in o.inputs], outputs=[self.rel(p) for p in o.outputs], summary=self.scrub(o.summary),
                        errors=sum(f.level == "ERROR" for f in o.findings), warnings=sum(f.level == "WARN" for f in o.findings),
                        skipped_checks=sum(f.level == "SKIP" for f in o.findings), diagnostic=diagnostic)
        r.log = self.save_log(name, paper, o)
        self.results.append(r)
        print(f"[{'ok' if o.ok else 'FAIL'}] {paper or '-'} / {name}" + (f": {o.summary}" if o.ok and o.summary else f": {o.error}" if not o.ok else ""), flush=True)
        return r

    def skip(self, name, paper, why, category="skipped_dependency"):
        now = now_iso()
        self.results.append(StageResult(name=name, paper=paper, status="skipped", category=category, error=why, started=now, ended=now))

    def save_log(self, name, paper, o: Outcome) -> str:
        lines = [f"[{f.level}] {f.code}: {f.message}" for f in o.findings if f.level != "SKIP"]
        text = "\n".join([t for t in (o.log, *lines) if t])
        if not text:
            return ""
        try:
            d = Path(self.c["logs"])
            d.mkdir(parents=True, exist_ok=True)
            f = d / f"{paper or 'global'}__{name}.log"
            f.write_text(text, encoding="utf-8")
            return self.rel(f)
        except OSError:
            return ""

    def sub(self, cmd, ok=(0,), expect=None, inputs=(), outputs=()):
        """Body of a subprocess stage: checks the return code and, when given, the freshness/validity of the expected output."""
        started = time.time()
        try:
            rc, out = run(cmd, timeout=self.c["timeout"]) if self.c["timeout"] else run(cmd)
        except subprocess.TimeoutExpired:
            return Outcome(False, "timeout", None, f"timed out after {self.c['timeout']}s", list(inputs), list(outputs))
        except OSError as e:
            return Outcome(False, "subprocess_failed", None, f"could not start {Path(str(cmd[0])).name}: {e}", list(inputs), list(outputs))
        o = Outcome(True, "", rc, "", list(inputs), list(outputs), last_line(out), log=out)
        if rc not in ok:
            o.ok, o.category, o.error = False, "subprocess_failed", f"{Path(str(cmd[0])).name} exited {rc}: {last_line(out)}"
        elif expect is not None:
            bad = check_output_file(expect, started)
            if bad:
                o.ok, o.category, o.error = False, bad[0], bad[1]
        return o


def run_steps(runner: Runner, pid, steps):
    failed_at = None
    for name, fn in steps:
        if runner.stop:
            runner.skip(name, pid, "not run: --fail-fast stopped the run after an earlier failure", "skipped_fail_fast")
        elif failed_at:
            runner.skip(name, pid, f"not run: {failed_at} failed earlier for this paper")
        elif runner.stage(name, pid, fn).status == "failed":
            failed_at = name
            runner.stop = bool(runner.c["fail_fast"])


# ------------------------------------------------------------------ Mains pipeline
def run_inventory(runner: Runner, y0, y1, codes):
    holder = {}

    def inv():
        sel, findings = mv.inventory(runner.c["rows"], runner.c["root"], y0, y1, codes)
        holder["sel"], holder["findings"] = sel, findings
        return from_findings(findings, summary=f"{len(sel)} paper(s) selected")

    runner.stage("inventory", None, inv)
    return holder.get("sel", []), holder.get("findings", [])


def run_mains_paper(runner: Runner, item):
    c = runner.c
    pid, pdf_rel, year, code = item["paper_id"], item["pdf"], item["year"], item["code"]
    pdf = Path(c["root"]) / pdf_rel
    cand = Path(c["work"]) / "mains_candidates" / f"{year}_{code}.json"
    final = Path(c["out_mains"]) / f"{year}_{code}.json"
    ocr_cache = Path(c["ocr_cache"])
    state: dict = {}
    runner.papers[pid] = {"pdf": pdf_rel, "published": False, "output": final}

    def input_check():
        f, n = mv.check_pdf(Path(c["root"]), item)
        state["pages"] = n or item["row"].get("pages")
        return from_findings(f, inputs=[pdf], summary=f"{n} page(s)" if n else "")

    def ocr():
        if c["skip_ocr"]:
            return Outcome(True, summary="OCR skipped (--skip-ocr); using the existing cache", inputs=[pdf])
        return runner.sub([HERE / "ocr_lines.py", pdf_rel, pid, "--langs", "eng", "--psm", "6", "--tag", "eng", "--jobs", c["jobs"],
                           "--cache", ocr_cache], inputs=[pdf], outputs=[ocr_cache / pid])

    def cache_check():
        f = mv.check_ocr_cache(ocr_cache, pid, item["row"].get("sha256"), state.get("pages") or 0)
        return from_findings(f, inputs=[ocr_cache / pid], summary="OCR cache complete")

    def extract():
        cand.parent.mkdir(parents=True, exist_ok=True)
        cand.unlink(missing_ok=True)  # a leftover candidate from an earlier run must never pass as this run's output
        return runner.sub([HERE / "extract_mains.py", pid, pdf_rel, year, code, "--out", cand, "--cache", ocr_cache],
                          expect=cand, inputs=[ocr_cache / pid], outputs=[cand])

    def validate_output():
        try:
            doc = json.loads(cand.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return Outcome(False, "output_malformed", error=f"candidate unreadable: {e}", inputs=[cand])
        findings = mv.check_output(doc, year, code, pdf_rel, state.get("pages"))
        existing = None
        if final.is_file():
            try:
                existing = json.loads(final.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                findings.append(mv.err("existing_output_unreadable", f"{final.name} exists but is not valid JSON; refusing to replace it unseen", "regression", final))
        findings += mv.guard_existing(existing, doc)
        n = len(doc.get("questions", [])) if isinstance(doc, dict) else 0
        return from_findings(findings, inputs=[cand, final] if existing else [cand], summary=f"{n} record(s)")

    def publish():
        final.parent.mkdir(parents=True, exist_ok=True)
        tmp = final.with_name(final.name + ".tmp")
        tmp.write_bytes(cand.read_bytes())
        os.replace(tmp, final)
        cand.unlink(missing_ok=True)
        runner.papers[pid]["published"] = True
        return Outcome(True, inputs=[cand], outputs=[final], summary="published")

    run_steps(runner, pid, [("input_check", input_check), ("ocr_lines", ocr), ("ocr_cache_check", cache_check),
                            ("extract_mains", extract), ("validate_output", validate_output), ("publish", publish)])


# ------------------------------------------------------------------ Prelims pipeline (same machinery)
def run_prelims_paper(runner: Runner, r, code, n):
    c = runner.c
    root, work_root = Path(c["root"]), Path(c["work"])
    year, pdf_rel = r["year"], r["path"]
    pid = f"{code}_{year}"
    work = work_root / "prelims" / f"{code.lower()}_{year}"
    out = root / f"docs/pyq/extracted/prelims/validator/{year}_{code}"
    rec_out = root / f"docs/pyq/extracted/prelims/{year}_{code}.json"
    corr = root / "docs/pyq/corrections/2026_prelims_gs1_transcription.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    runner.papers[pid] = {"pdf": pdf_rel, "published": False, "output": rec_out}

    def pages():
        return runner.sub([HERE / "prelims_pages.py", pdf_rel, work, "--jobs", c["jobs"]], inputs=[root / pdf_rel], outputs=[work])

    def validator():
        cmd = [root / "scripts/pdf_validator/validate_prelims.py", work, "--expected", n, "--out", out, "--source", pdf_rel]
        if year == 2026 and code == "GS1" and corr.exists():
            cmd += ["--corrections", corr]  # earlier AI visual transcription of the whole paper (labelled as such)
        return runner.sub(cmd, ok=VALIDATOR_OK, expect=Path(str(out) + ".json"), inputs=[work], outputs=[Path(str(out) + ".json")])

    def records():
        o = runner.sub([HERE / "build_prelims_records.py", str(out) + ".json", year, code, "--out", rec_out], expect=rec_out,
                       inputs=[Path(str(out) + ".json")], outputs=[rec_out])
        runner.papers[pid]["published"] = o.ok
        return o

    run_steps(runner, pid, [("prelims_pages", pages), ("validate_prelims", validator), ("build_prelims_records", records)])


# ------------------------------------------------------------------ report and exit code
def exit_code_for(runner: Runner) -> int:
    """Derived from every stage result, not from the last stage executed."""
    failed = [r for r in runner.results if r.status == "failed"]
    if not failed:
        return EXIT_OK
    processed = any(p["published"] for p in runner.papers.values())
    if not processed and all(r.category in ("input_unavailable", "dependency_unavailable") for r in failed):
        return EXIT_UNAVAILABLE
    return EXIT_FAILED


def summarize(runner: Runner, kind: str, exit_code: int, extra: dict) -> dict:
    rs = runner.results
    failed = [r for r in rs if r.status == "failed"]
    files = {}
    for pid, info in runner.papers.items():
        mine = [r for r in rs if r.paper == pid]
        st = "failed" if any(r.status == "failed" for r in mine) else "success" if mine and all(r.status == "success" for r in mine) else "not_run"
        files[pid] = {"pdf": info["pdf"], "status": st, "published": bool(info["published"])}
    counts = {
        "total_stages": len(rs), "successful_stages": sum(r.status == "success" for r in rs), "failed_stages": len(failed),
        "skipped_stages": sum(r.status == "skipped" for r in rs), "warnings": sum(r.warnings for r in rs),
        "validation_errors": sum(r.errors for r in rs), "skipped_checks": sum(r.skipped_checks for r in rs),
        "input_files": len(files),
        "processed_files": sum(f["status"] == "success" for f in files.values()),
        "failed_files": sum(f["status"] == "failed" for f in files.values()),
        "not_run_files": sum(f["status"] == "not_run" for f in files.values()),
        "generated_outputs": sum(f["published"] for f in files.values()),
        "missing_outputs": sum(not f["published"] for f in files.values()),
    }
    return {
        "schema_version": SCHEMA_VERSION, "run_id": extra["run_id"], "pipeline": kind, "arguments": extra["arguments"],
        "started": extra["started"], "ended": now_iso(), "duration_s": round(time.time() - extra["t0"], 3),
        "overall_status": {EXIT_OK: "success", EXIT_FAILED: "failed"}.get(exit_code, "aborted"), "exit_code": exit_code,
        "counts": counts,
        "failures": [{"stage": r.name, "paper": r.paper, "category": r.category, "error": r.error, "returncode": r.returncode,
                      "inputs": r.inputs, "outputs": r.outputs, "log": r.log, "diagnostic": r.diagnostic} for r in failed],
        "inventory": extra.get("inventory", {}), "files": files, "stages": [asdict(r) for r in rs],
    }


def write_report(report: dict, path: Path) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError as e:
        print(f"error: could not write run report {path}: {e}", file=sys.stderr)
        return False


def print_summary(report: dict, path):
    c = report["counts"]
    print(f"\n== {report['pipeline']} run {report['run_id']}: {report['overall_status'].upper()} (exit {report['exit_code']}) ==")
    print(f"stages: {c['total_stages']} total, {c['successful_stages']} ok, {c['failed_stages']} failed, {c['skipped_stages']} skipped | "
          f"files: {c['input_files']} in, {c['processed_files']} ok, {c['failed_files']} failed, {c['not_run_files']} not run | "
          f"outputs: {c['generated_outputs']} generated, {c['missing_outputs']} missing | "
          f"validation errors {c['validation_errors']}, warnings {c['warnings']}, skipped checks {c['skipped_checks']}")
    for f in report["failures"]:
        rc = f" rc={f['returncode']}" if f["returncode"] is not None else ""
        print(f"  FAILED {f['paper'] or '-'} / {f['stage']} [{f['category']}]{rc}: {f['error']}", file=sys.stderr)
    if path:
        print(f"report: {path}")


# ------------------------------------------------------------------ CLI
class Usage(Exception):
    pass


def parse_args(argv):
    ap = argparse.ArgumentParser(description="OCR + extraction pipeline runner (see the module docstring for stages and exit codes)")
    ap.add_argument("stage", choices=["mains", "prelims"])
    ap.add_argument("--years", default="2016-2026")
    ap.add_argument("--codes", "--papers", dest="codes", default=None, help="comma-separated paper codes")
    ap.add_argument("--jobs", default="6")
    ap.add_argument("--fail-fast", action="store_true", help="stop after the first failed stage (remaining work is reported as skipped)")
    ap.add_argument("--skip-ocr", action="store_true", help="Mains: reuse the existing OCR cache instead of running Tesseract")
    ap.add_argument("--no-diagnostics", action="store_true", help="do not run the independent repo_checks diagnostic (Mains)")
    ap.add_argument("--timeout", type=int, default=0, help="seconds allowed per subprocess (0 = no limit)")
    ap.add_argument("--report", type=Path, default=None, help="where to write the JSON run report")
    try:
        return ap.parse_args(argv)
    except SystemExit as e:  # argparse exits 2 on bad usage (0 for --help); surface it as a return code
        raise Usage(e.code if isinstance(e.code, int) else 2)


def main(argv=None) -> int:
    t0, started = time.time(), now_iso()
    try:
        a = parse_args(argv)
    except Usage as u:
        return int(u.args[0])
    try:
        return _main(a, argv, t0, started)
    except Exception:  # noqa: BLE001 - a bug in the runner itself: say so loudly and exit 4, never 0
        print("internal runner error:", file=sys.stderr)
        traceback.print_exc()
        return EXIT_INTERNAL


def _main(a, argv, t0, started) -> int:
    try:
        y0, y1 = mv.parse_years(a.years)
    except ValueError:
        print(f"error: --years must look like 2016-2026 or 2024, got {a.years!r}", file=sys.stderr)
        return EXIT_USAGE
    codes = {x for x in a.codes.split(",") if x} if a.codes is not None else None
    valid = set(MAINS.values()) if a.stage == "mains" else {v[0] for v in PRE.values()}
    if codes is not None and (not codes or not codes <= valid):
        print(f"error: unknown --codes {sorted((codes or set()) - valid) or '(empty)'}; valid for {a.stage}: {sorted(valid)}", file=sys.stderr)
        return EXIT_USAGE
    if a.timeout < 0 or not str(a.jobs).isdigit() or int(a.jobs) < 1:
        print("error: --timeout must be >= 0 and --jobs a positive integer", file=sys.stderr)
        return EXIT_USAGE
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    work = Path(CACHE)
    report_path = a.report or work / "run_reports" / f"{a.stage}_{run_id}.json"
    ocr_cache = cfg.cache_dir() if os.environ.get("PYQ_CACHE") else work / "ocr_cache"
    conf = {"root": ROOT, "work": work, "ocr_cache": ocr_cache, "out_mains": ROOT / "docs/pyq/extracted/mains",
            "logs": report_path.parent / f"{report_path.stem}_logs", "jobs": a.jobs, "fail_fast": a.fail_fast,
            "skip_ocr": a.skip_ocr, "timeout": a.timeout, "rows": []}
    runner = Runner(conf)
    extra = {"run_id": run_id, "arguments": [runner.scrub(str(x)) for x in (argv if argv is not None else sys.argv[1:])], "started": started, "t0": t0}

    def finish(code):
        report = summarize(runner, a.stage, code, extra)
        ok = write_report(report, report_path)
        print_summary(report, report_path if ok else None)
        return code if ok else EXIT_INTERNAL

    # -- preflight: conditions that make the whole run impossible (exit 3)
    try:
        conf["rows"] = json.loads(Path(AUDIT).read_text(encoding="utf-8"))
        if not isinstance(conf["rows"], list):
            raise ValueError("audit file is not a list")
    except (OSError, ValueError) as e:
        runner.stage("preflight", None, lambda: Outcome(False, "input_unavailable", error=f"cannot read audit file {Path(AUDIT).name}: {e}"))
        return finish(EXIT_UNAVAILABLE)
    if not (Path(ROOT) / PDF_DIR).is_dir():
        runner.stage("preflight", None, lambda: Outcome(False, "input_unavailable", error=f"source PDF folder '{PDF_DIR}' not found"))
        return finish(EXIT_UNAVAILABLE)
    if not (a.stage == "mains" and a.skip_ocr):
        try:
            cfg.tesseract_cmd()
        except cfg.ConfigError as e:
            runner.stage("preflight", None, lambda: Outcome(False, "dependency_unavailable", error=str(e)))
            return finish(EXIT_UNAVAILABLE)

    if a.stage == "mains":
        sel, findings = run_inventory(runner, y0, y1, codes)
        extra["inventory"] = {"selected": len(sel),
                              "missing_expected_papers": [f.message for f in findings if f.code == "missing_expected_paper"],
                              "duplicates": [f.message for f in findings if f.code == "duplicate_input"],
                              "unsupported": [f.message for f in findings if f.code == "unsupported_file"]}
        for item in sel:
            run_mains_paper(runner, item)
        if not a.no_diagnostics:  # independent repository check: runs even after failures, can only add one
            runner.stage("repo_checks", None, lambda: runner.sub([ROOT / "scripts/quality/run_quality_checks.py", "--quiet"]), diagnostic=True)
    else:
        done = 0
        for r in sorted(conf["rows"], key=lambda r: (r["year"], r["paper"])):
            if not (y0 <= r["year"] <= y1) or r.get("stage") != "Preliminary" or r.get("paper") not in PRE:
                continue
            code, n = PRE[r["paper"]]
            if codes and code not in codes:
                continue
            done += 1
            run_prelims_paper(runner, r, code, n)
        if done == 0:
            print("error: no papers matched --years/--codes for this stage", file=sys.stderr)
            return EXIT_USAGE
    return finish(exit_code_for(runner))


if __name__ == "__main__":
    sys.exit(main())
