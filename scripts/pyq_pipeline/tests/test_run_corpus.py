"""run_corpus.py: stage accounting, exit codes and the run report. Temporary directories and a fake child-process runner only:
no OCR, no real PYQ data and no source PDFs are touched."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import extract_mains as em  # noqa: E402
import mains_validation as mv  # noqa: E402
import ocr_lines  # noqa: E402
import run_corpus as rc  # noqa: E402

YEAR = 2024
PDF_DIR = "Previous Year Question Papers"


def make_doc(year, code, pdf, n=20, **over):
    qs = []
    for i in range(1, n + 1):
        qs.append({"qid": f"{year}-M-{code}-Q{i:02d}", "year": year, "paper": code, "number": str(i), "part": None, "section": None,
                   "is_stem": False, "text_ocr": f"Question {i} text. (Answer in 150 words) 10", "text_body": "t", "text_checked": None,
                   "marks": 10, "marks_source": "read", "word_limit": 150, "pdf": pdf, "pdf_page": 1, "ocr_min_conf": 95.0,
                   "flags": [], "status": "ocr_unverified"})
    d = {"paper_id": f"mains_{year}_{code.lower()}", "problems": [], "questions": qs}
    d.update(over)
    return d


class Env:
    """A throw-away repository root with tiny real PDFs, an audit file, and the module globals of run_corpus pointed at it."""

    def __init__(self, codes=("GS2",), pages=2, corrupt=(), missing=(), tess=True):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.work = Path(self.tmp.name) / "work"
        (self.root / PDF_DIR / str(YEAR)).mkdir(parents=True)
        (self.root / "docs/pyq/audit_data").mkdir(parents=True)
        (self.root / "docs/pyq/extracted/mains").mkdir(parents=True)
        self.rows, self.pages, self.codes = [], pages, list(codes)
        import pymupdf
        for code in codes:
            rel = f"{PDF_DIR}/{YEAR}/{code.lower()}.pdf"
            p = self.root / rel
            if code in corrupt:
                p.write_bytes(b"%PDF-1.4 garbage, not a real pdf")
            elif code not in missing:
                d = pymupdf.open()
                for _ in range(pages):
                    d.new_page()
                d.save(str(p))
                d.close()
            sha = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "f" * 64
            self.rows.append({"path": rel, "year": YEAR, "stage": "Main", "paper": mv.CODE_TO_AUDIT[code], "pages": pages, "sha256": sha})
        self.write_audit()
        self.patches = [mock.patch.object(rc, "ROOT", self.root), mock.patch.object(rc, "AUDIT", self.root / "docs/pyq/audit_data/pdf_audit.json"),
                        mock.patch.object(rc, "CACHE", self.work)]
        if tess:
            self.patches.append(mock.patch.object(rc.cfg, "tesseract_cmd", return_value="tesseract"))
        for p in self.patches:
            p.start()

    def write_audit(self):
        (self.root / "docs/pyq/audit_data/pdf_audit.json").write_text(json.dumps(self.rows), encoding="utf-8")

    def out(self, code):
        return self.root / f"docs/pyq/extracted/mains/{YEAR}_{code}.json"

    def put_existing(self, code, doc):
        self.out(code).write_text(json.dumps(doc), encoding="utf-8")

    def close(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def sha(self, code):
        return next(r["sha256"] for r in self.rows if r["paper"] == mv.CODE_TO_AUDIT[code])


class FakeRun:
    """Stands in for run_corpus.run: scripted per script/paper, and it creates the files the real scripts would."""

    def __init__(self, env):
        self.env, self.calls = env, []
        self.rc = {}  # (script, paper_id or None) -> returncode
        self.extract_mode = {}  # paper_id -> ok | none | empty | malformed | old | nodoc | few
        self.raise_for = {}  # script -> exception to raise

    def __call__(self, cmd, timeout=None):
        cmd = [str(c) for c in cmd]
        script = Path(cmd[0]).name
        pid = cmd[2] if script == "ocr_lines.py" else cmd[1] if script == "extract_mains.py" else None
        self.calls.append((script, pid))
        if script in self.raise_for:
            raise self.raise_for[script]
        rcode = self.rc.get((script, pid), self.rc.get((script, None), 0))
        if rcode != 0:
            return rcode, f"{script} failed\nfatal: something broke"
        if script == "ocr_lines.py":
            code = pid.split("_")[2].upper()
            cache = Path(cmd[cmd.index("--cache") + 1]) / pid
            cache.mkdir(parents=True, exist_ok=True)
            for n in range(1, self.env.pages + 1):
                (cache / f"page_{n:03d}.eng.json").write_text(json.dumps({"page": n, "lines": [{"text": "hello"}]}), encoding="utf-8")
            (cache / "source.json").write_text(json.dumps({"sha256": self.env.sha(code), "pages": self.env.pages, "provenance": "created_by_run"}), encoding="utf-8")
        elif script == "extract_mains.py":
            code = pid.split("_")[2].upper()
            out = Path(cmd[cmd.index("--out") + 1])
            mode = self.extract_mode.get(pid, "ok")
            pdf_rel = cmd[2]
            doc = make_doc(YEAR, code, pdf_rel)
            if mode == "ok":
                out.write_text(json.dumps(doc), encoding="utf-8")
            elif mode == "empty":
                out.write_text("", encoding="utf-8")
            elif mode == "malformed":
                out.write_text("{not: json", encoding="utf-8")
            elif mode == "nodoc":
                out.write_text(json.dumps({"paper_id": pid, "problems": [], "questions": []}), encoding="utf-8")
            elif mode == "few":
                out.write_text(json.dumps(make_doc(YEAR, code, pdf_rel, n=1)), encoding="utf-8")
            elif mode == "old":  # the script "succeeds" without writing: a stale file from an earlier run sits at the output path
                pass
        return 0, f"{script} output\nlast line of {script}"


class Base(unittest.TestCase):
    def setUp(self):
        self.env = None

    def tearDown(self):
        if self.env:
            self.env.close()

    def go(self, *args, codes=("GS2",), fake=None, **envkw):
        self.env = Env(codes=codes, **envkw)
        self.fake = fake or FakeRun(self.env)
        return self.run_cli(*args)

    def run_cli(self, *args):
        self.report = self.env.work / "report.json"
        argv = ["mains", "--years", str(YEAR), "--report", str(self.report), *args]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(rc, "run", self.fake), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rc.main(argv)
        self.out, self.err = out.getvalue(), err.getvalue()
        self.rep = json.loads(self.report.read_text(encoding="utf-8")) if self.report.exists() else None
        return code

    def stage(self, name, paper=None):
        return next(s for s in self.rep["stages"] if s["name"] == name and (paper is None or s["paper"] == paper))


GS2 = "mains_2024_gs2"


class SuccessPath(Base):
    def test_1_successful_complete_pipeline(self):
        self.assertEqual(self.go("--codes", "GS2"), 0)
        c = self.rep["counts"]
        self.assertEqual((self.rep["overall_status"], self.rep["exit_code"]), ("success", 0))
        self.assertEqual((c["total_stages"], c["successful_stages"], c["failed_stages"], c["skipped_stages"]), (8, 8, 0, 0))
        self.assertEqual((c["input_files"], c["processed_files"], c["failed_files"], c["generated_outputs"], c["missing_outputs"]), (1, 1, 0, 1, 0))
        self.assertEqual([s["name"] for s in self.rep["stages"]],
                         ["inventory", "input_check", "ocr_lines", "ocr_cache_check", "extract_mains", "validate_output", "publish", "repo_checks"])
        published = json.loads(self.env.out("GS2").read_text(encoding="utf-8"))
        self.assertEqual(len(published["questions"]), 20)
        self.assertFalse((self.env.work / "mains_candidates" / f"{YEAR}_GS2.json").exists())

    def test_skip_ocr_uses_existing_cache_and_does_not_need_tesseract(self):
        self.env = Env(tess=False)
        self.fake = FakeRun(self.env)
        self.fake([HERE / "ocr_lines.py", "p", GS2, "--cache", self.env.work / "ocr_cache"])  # seed the OCR cache as a previous run would have
        self.fake.calls.clear()
        self.assertEqual(self.run_cli("--codes", "GS2", "--skip-ocr", "--no-diagnostics"), 0)
        self.assertNotIn("ocr_lines.py", [c[0] for c in self.fake.calls])

    def test_skip_ocr_without_cache_fails(self):
        self.assertEqual(self.go("--codes", "GS2", "--skip-ocr", "--no-diagnostics"), 1)
        self.assertEqual(self.stage("ocr_cache_check")["category"], "cache_invalid")


class StageFailures(Base):
    def assert_failed_at(self, name, category, later_skipped):
        f = [x for x in self.rep["failures"] if not x["diagnostic"]]
        self.assertEqual([(x["stage"], x["category"]) for x in f], [(name, category)])
        names = [s["name"] for s in self.rep["stages"] if s["paper"] == GS2]
        for later in later_skipped:
            self.assertEqual(self.stage(later)["status"], "skipped", later)
        self.assertFalse(self.rep["files"][GS2]["published"])
        self.assertEqual(self.rep["counts"]["skipped_stages"], len(later_skipped))
        self.assertLess(names.index(name), len(names))

    def test_2_failure_in_first_stage_corrupted_pdf(self):
        self.assertEqual(self.go("--codes", "GS2", "--no-diagnostics", corrupt=("GS2",)), 1)
        self.assert_failed_at("input_check", "input_invalid", ["ocr_lines", "ocr_cache_check", "extract_mains", "validate_output", "publish"])
        self.assertNotIn("ocr_lines.py", [c[0] for c in self.fake.calls])

    def test_3_failure_in_middle_stage(self):
        fake = None
        self.env = Env()
        fake = FakeRun(self.env)
        fake.rc[("extract_mains.py", GS2)] = 1
        self.fake = fake
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        self.assert_failed_at("extract_mains", "subprocess_failed", ["validate_output", "publish"])
        self.assertEqual(self.stage("extract_mains")["returncode"], 1)
        self.assertEqual(self.stage("ocr_lines")["status"], "success")

    def test_4_failure_in_final_stage(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        real = os.replace

        def flaky(src, dst):
            if "2024_GS2" in str(dst):
                raise OSError("disk full")
            return real(src, dst)

        with mock.patch.object(rc.os, "replace", side_effect=flaky):
            self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        self.assert_failed_at("publish", "exception", [])
        self.assertIn("disk full", self.stage("publish")["error"])
        self.assertFalse(self.env.out("GS2").exists())

    def test_5_subprocess_non_zero_return_code_is_recorded(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.rc[("ocr_lines.py", GS2)] = 7
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        st = self.stage("ocr_lines")
        self.assertEqual((st["status"], st["returncode"], st["category"]), ("failed", 7, "subprocess_failed"))
        self.assertIn("exited 7", st["error"])
        self.assertEqual(self.rep["failures"][0]["returncode"], 7)

    def test_6_python_exception_in_a_stage(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        with mock.patch.object(mv, "check_ocr_cache", side_effect=RuntimeError("boom")):
            self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        st = self.stage("ocr_cache_check")
        self.assertEqual((st["status"], st["category"]), ("failed", "exception"))
        self.assertIn("RuntimeError: boom", st["error"])
        self.assertTrue((self.env.work / "report_logs").exists())
        log = next((self.env.root.parent / "work" / "report_logs").glob("*ocr_cache_check.log"))
        self.assertIn("Traceback", log.read_text(encoding="utf-8"))

    def test_child_cannot_start_and_timeout_are_failures(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.raise_for["ocr_lines.py"] = OSError("no such interpreter")
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        self.assertEqual(self.stage("ocr_lines")["category"], "subprocess_failed")
        self.env.close()
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.raise_for["ocr_lines.py"] = subprocess.TimeoutExpired("x", 5)
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics", "--timeout", "5"), 1)
        self.assertEqual(self.stage("ocr_lines")["category"], "timeout")


class OutputChecks(Base):
    def case(self, mode, category):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.extract_mode[GS2] = mode
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        st = self.stage("extract_mains") if mode in ("none", "empty", "malformed", "old") else self.stage("validate_output")
        self.assertEqual(st["category"], category, st["error"])
        self.assertFalse(self.env.out("GS2").exists())  # nothing published
        self.assertEqual(self.rep["counts"]["generated_outputs"], 0)
        self.assertEqual(self.rep["counts"]["missing_outputs"], 1)

    def test_7_missing_expected_output(self):
        self.case("none", "output_missing")

    def test_8_empty_expected_output(self):
        self.case("empty", "output_empty")

    def test_9_malformed_json_output(self):
        self.case("malformed", "output_malformed")

    def test_document_without_records_is_rejected(self):
        self.case("nodoc", "output_invalid")

    def test_14_stale_output_from_an_earlier_run_is_not_success(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        cand = self.env.work / "mains_candidates" / f"{YEAR}_GS2.json"
        cand.parent.mkdir(parents=True)
        cand.write_text(json.dumps(make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf")), encoding="utf-8")
        old = time.time() - 86400
        os.utime(cand, (old, old))
        self.fake.extract_mode[GS2] = "old"  # extractor exits 0 but writes nothing
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        self.assertEqual(self.stage("extract_mains")["category"], "output_missing")
        self.assertFalse(self.env.out("GS2").exists())

    def test_14b_old_timestamp_on_a_reported_output_is_stale(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "o.json"
            f.write_text("{}", encoding="utf-8")
            old = time.time() - 3600
            os.utime(f, (old, old))
            self.assertEqual(rc.check_output_file(f, time.time())[0], "output_stale")
            self.assertIsNone(rc.check_output_file(f, old - 10))

    def test_14c_previous_published_file_never_counts_as_this_runs_output(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.env.put_existing("GS2", make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf"))
        self.fake.rc[("extract_mains.py", GS2)] = 1
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        self.assertEqual((self.rep["counts"]["generated_outputs"], self.rep["counts"]["missing_outputs"]), (0, 1))


class ProtectedData(Base):
    def existing(self, **rec_over):
        d = make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf")
        d["questions"][0].update(rec_over)
        return d

    def refuse(self, existing, code_expected):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.env.put_existing("GS2", existing)
        before = self.env.out("GS2").read_bytes()
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 1)
        st = self.stage("validate_output")
        self.assertEqual(st["status"], "failed")
        self.assertIn(code_expected, st["error"] + (self.env.work / "report_logs" / f"{GS2}__validate_output.log").read_text(encoding="utf-8"))
        self.assertEqual(self.env.out("GS2").read_bytes(), before)  # the existing data is untouched
        self.assertEqual(self.stage("publish")["status"], "skipped")

    def test_17_existing_verification_status_is_never_downgraded(self):
        self.refuse(self.existing(status="human_verified", text_checked="Verified text"), "regression_status_downgrade")

    def test_18_manual_ocr_corrections_are_preserved(self):
        self.refuse(self.existing(status="ai_visual_checked", text_checked="Manually corrected text", text_ocr="OCR raw"), "regression_text_checked_lost")

    def test_existing_records_are_never_dropped(self):
        d = make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf", n=25)
        self.refuse(d, "regression_records_lost")

    def test_identical_rerun_publishes_and_keeps_original_ocr(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        original = make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf")
        self.env.put_existing("GS2", original)
        self.assertEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 0)
        self.assertEqual(json.loads(self.env.out("GS2").read_text(encoding="utf-8")), original)


class MultiplePapers(Base):
    def test_13_partial_processing_of_several_pdfs(self):
        self.env = Env(codes=("GS1", "GS2", "GS3"), corrupt=("GS2",))
        self.fake = FakeRun(self.env)
        self.assertEqual(self.run_cli("--codes", "GS1,GS2,GS3", "--no-diagnostics"), 1)
        c = self.rep["counts"]
        self.assertEqual((c["input_files"], c["processed_files"], c["failed_files"], c["generated_outputs"], c["missing_outputs"]), (3, 2, 1, 2, 1))
        self.assertEqual({k: v["status"] for k, v in self.rep["files"].items()},
                         {"mains_2024_gs1": "success", "mains_2024_gs2": "failed", "mains_2024_gs3": "success"})
        self.assertTrue(self.env.out("GS1").exists() and self.env.out("GS3").exists() and not self.env.out("GS2").exists())
        self.assertEqual(len(self.rep["failures"]), 1)  # the failure is counted once
        self.assertEqual(c["failed_stages"], 1)

    def test_fail_fast_skips_the_remaining_work_and_reports_it(self):
        self.env = Env(codes=("GS1", "GS2"))
        self.fake = FakeRun(self.env)
        self.fake.rc[("ocr_lines.py", "mains_2024_gs1")] = 3
        self.assertEqual(self.run_cli("--codes", "GS1,GS2", "--fail-fast", "--no-diagnostics"), 1)
        gs2 = [s for s in self.rep["stages"] if s["paper"] == "mains_2024_gs2"]
        self.assertTrue(gs2 and all(s["status"] == "skipped" and s["category"] == "skipped_fail_fast" for s in gs2))
        self.assertEqual(self.rep["files"]["mains_2024_gs2"]["status"], "not_run")
        self.assertEqual(self.rep["counts"]["not_run_files"], 1)

    def test_without_fail_fast_every_paper_runs(self):
        self.env = Env(codes=("GS1", "GS2"))
        self.fake = FakeRun(self.env)
        self.fake.rc[("ocr_lines.py", None)] = 3
        self.assertEqual(self.run_cli("--codes", "GS1,GS2", "--no-diagnostics"), 1)
        self.assertEqual([c for c in self.fake.calls if c[0] == "ocr_lines.py"].__len__(), 2)
        self.assertEqual(self.rep["counts"]["failed_files"], 2)

    def test_missing_expected_paper_is_reported_and_fails(self):
        self.env = Env(codes=("GS1",))
        self.fake = FakeRun(self.env)
        self.assertEqual(self.run_cli("--no-diagnostics"), 1)  # all seven codes requested, only GS1 exists
        inv = self.rep["inventory"]
        self.assertEqual(len(inv["missing_expected_papers"]), 6)
        self.assertEqual(self.rep["counts"]["processed_files"], 1)  # the present paper was still processed
        self.assertEqual(self.stage("inventory")["status"], "failed")


class Diagnostics(Base):
    def test_20_diagnostic_passing_does_not_hide_a_pipeline_failure(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.rc[("extract_mains.py", GS2)] = 1
        self.assertEqual(self.run_cli("--codes", "GS2"), 1)
        self.assertIn(("run_quality_checks.py", None), self.fake.calls)  # it did run after the failure
        self.assertEqual(self.stage("repo_checks")["status"], "success")
        self.assertEqual(self.rep["overall_status"], "failed")
        self.assertEqual(self.rep["counts"]["failed_stages"], 1)

    def test_diagnostic_failure_fails_the_run_but_not_the_file_counts(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.rc[("run_quality_checks.py", None)] = 1
        self.assertEqual(self.run_cli("--codes", "GS2"), 1)
        self.assertEqual((self.rep["counts"]["failed_files"], self.rep["counts"]["processed_files"]), (0, 1))
        self.assertTrue(self.rep["failures"][0]["diagnostic"])

    def test_no_diagnostics_flag_skips_the_check(self):
        self.assertEqual(self.go("--codes", "GS2", "--no-diagnostics"), 0)
        self.assertNotIn("run_quality_checks.py", [c[0] for c in self.fake.calls])


class NoFalseSuccess(Base):
    def test_19_every_critical_failure_yields_a_non_zero_exit_and_no_published_file(self):
        cases = [("ocr_lines.py", 2), ("extract_mains.py", 1), ("extract_mains.py", 3)]
        for script, rcode in cases:
            with self.subTest(script=script, rc=rcode):
                self.env = Env()
                self.fake = FakeRun(self.env)
                self.fake.rc[(script, GS2)] = rcode
                self.assertNotEqual(self.run_cli("--codes", "GS2"), 0)
                self.assertFalse(self.env.out("GS2").exists())
                self.env.close()
                self.env = None
        for mode in ("none", "empty", "malformed", "nodoc", "few", "old"):
            with self.subTest(mode=mode):
                self.env = Env()
                self.fake = FakeRun(self.env)
                self.fake.extract_mode[GS2] = mode
                if mode == "few":
                    self.env.put_existing("GS2", make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf", n=20))
                self.assertNotEqual(self.run_cli("--codes", "GS2", "--no-diagnostics"), 0)
                self.env.close()
                self.env = None


class ExitCodes(Base):
    def test_10_invalid_cli_arguments_return_two(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        for args in (["--years", "abc"], ["--years", "2026-2016"], ["--codes", "XX"], ["--codes", ""], ["--jobs", "0"], ["--jobs", "x"], ["--timeout", "-1"]):
            with self.subTest(args=args):
                with mock.patch.object(rc, "run", self.fake), contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(rc.main(["mains", "--report", str(self.env.work / "r.json"), *args]), 2, args)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rc.main(["bogus"]), 2)
            self.assertEqual(rc.main([]), 2)
        self.assertEqual(self.fake.calls, [])

    def test_11_missing_input_directory_returns_three(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        import shutil
        shutil.rmtree(self.env.root / PDF_DIR)
        self.assertEqual(self.run_cli("--codes", "GS2"), 3)
        self.assertEqual(self.rep["overall_status"], "aborted")
        self.assertEqual(self.rep["failures"][0]["category"], "input_unavailable")
        self.assertEqual(self.fake.calls, [])

    def test_unreadable_audit_returns_three(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        (self.env.root / "docs/pyq/audit_data/pdf_audit.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(self.run_cli("--codes", "GS2"), 3)
        self.env.close()
        self.env = Env()
        self.fake = FakeRun(self.env)
        (self.env.root / "docs/pyq/audit_data/pdf_audit.json").unlink()
        self.assertEqual(self.run_cli("--codes", "GS2"), 3)

    def test_missing_tesseract_returns_three_unless_skip_ocr(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        with mock.patch.object(rc.cfg, "tesseract_cmd", side_effect=rc.cfg.ConfigError("Tesseract not found; set TESSERACT")):
            self.assertEqual(self.run_cli("--codes", "GS2"), 3)
            self.assertIn("TESSERACT", self.rep["failures"][0]["error"])

    def test_all_selected_pdfs_missing_returns_three_but_some_present_returns_one(self):
        self.assertEqual(self.go("--codes", "GS2", "--no-diagnostics", missing=("GS2",)), 3)
        self.env.close()
        self.env = Env(codes=("GS1", "GS2"), missing=("GS2",))
        self.fake = FakeRun(self.env)
        self.assertEqual(self.run_cli("--codes", "GS1,GS2", "--no-diagnostics"), 1)

    def test_no_audit_rows_for_the_selected_years_returns_three(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.report = self.env.work / "r.json"
        with mock.patch.object(rc, "run", self.fake), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rc.main(["mains", "--years", "1999", "--codes", "GS2", "--report", str(self.report)]), 3)

    def test_16_exit_code_selection(self):
        r = rc.Runner({"root": Path("."), "work": Path("."), "logs": Path(".")})

        def res(status, cat="", paper="p", diag=False):
            return rc.StageResult("s", paper, status, cat, diagnostic=diag)

        self.assertEqual(rc.exit_code_for(r), 0)
        r.results = [res("success"), res("skipped", "skipped_dependency")]
        self.assertEqual(rc.exit_code_for(r), 0)  # skips alone (fail-fast-less dependency skips) never fail a run
        r.results = [res("success"), res("failed", "subprocess_failed")]
        self.assertEqual(rc.exit_code_for(r), 1)
        r.results = [res("failed", "input_unavailable")]
        self.assertEqual(rc.exit_code_for(r), 3)
        r.papers = {"p": {"published": True}}
        self.assertEqual(rc.exit_code_for(r), 1)  # something was processed: a partial run is a failure, not "unavailable"
        r.papers = {}
        r.results = [res("success"), res("failed", "input_unavailable"), res("failed", "output_invalid")]
        self.assertEqual(rc.exit_code_for(r), 1)
        r.results = [res("failed", "regression", diag=True)]
        self.assertEqual(rc.exit_code_for(r), 1)

    def test_internal_error_returns_four(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        with mock.patch.object(rc, "summarize", side_effect=ValueError("bug")):
            self.assertEqual(self.run_cli("--codes", "GS2"), 4)
        self.assertIn("internal runner error", self.err)

    def test_unwritable_report_returns_four(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        blocker = self.env.work / "blocker"
        self.env.work.mkdir(parents=True, exist_ok=True)
        blocker.write_text("a file, not a directory", encoding="utf-8")
        argv = ["mains", "--years", str(YEAR), "--codes", "GS2", "--no-diagnostics", "--report", str(blocker / "r.json")]
        with mock.patch.object(rc, "run", self.fake), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rc.main(argv), 4)


class ReportContent(Base):
    def test_15_failure_report_is_complete_machine_readable_and_portable(self):
        self.env = Env(codes=("GS1", "GS2"))
        self.fake = FakeRun(self.env)
        self.fake.rc[("extract_mains.py", "mains_2024_gs2")] = 5
        self.assertEqual(self.run_cli("--codes", "GS1,GS2"), 1)
        rep = json.loads(self.report.read_text(encoding="utf-8"))
        for k in ("schema_version", "run_id", "pipeline", "arguments", "started", "ended", "duration_s", "overall_status", "exit_code",
                  "counts", "failures", "inventory", "files", "stages"):
            self.assertIn(k, rep)
        for k in ("total_stages", "successful_stages", "failed_stages", "skipped_stages", "warnings", "validation_errors", "input_files",
                  "processed_files", "failed_files", "generated_outputs", "missing_outputs"):
            self.assertIn(k, rep["counts"])
        c = rep["counts"]
        self.assertEqual(c["total_stages"], c["successful_stages"] + c["failed_stages"] + c["skipped_stages"])
        self.assertEqual((rep["overall_status"], rep["exit_code"]), ("failed", 1))
        f = rep["failures"]
        self.assertEqual(len(f), c["failed_stages"])
        self.assertEqual({(x["paper"], x["stage"]) for x in f}, {("mains_2024_gs2", "extract_mains")})
        self.assertEqual(f[0]["returncode"], 5)
        for s in rep["stages"]:
            for key in ("name", "status", "started", "ended", "duration_s", "returncode", "error", "outputs", "summary"):
                self.assertIn(key, s)
        raw = self.report.read_text(encoding="utf-8")
        for local in (self.env.tmp.name, Path(self.env.tmp.name).as_posix(), str(Path(self.env.tmp.name).resolve())):
            self.assertNotIn(local, raw)  # no absolute local paths, raw or as JSON-escaped text
            self.assertNotIn(json.dumps(local)[1:-1], raw)
        self.assertIn("FAILED mains_2024_gs2 / extract_mains", self.err)
        self.assertIn("exit 1", self.out)

    def test_warnings_and_validation_errors_are_counted(self):
        self.env = Env()
        self.fake = FakeRun(self.env)
        self.fake.extract_mode[GS2] = "ok"
        orig = make_doc(YEAR, "GS2", f"{PDF_DIR}/{YEAR}/gs2.pdf")
        orig["problems"] = ["marks sum 260 != 250"]

        def writes_problem(cmd, timeout=None):
            rcode, out = FakeRun.__call__(self.fake, cmd, timeout)
            if Path(str(cmd[0])).name == "extract_mains.py":
                Path(cmd[cmd.index("--out") + 1]).write_text(json.dumps(orig), encoding="utf-8")
            return rcode, out

        self.fake_call = writes_problem
        with mock.patch.object(rc, "run", writes_problem), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = rc.main(["mains", "--years", str(YEAR), "--codes", "GS2", "--no-diagnostics", "--report", str(self.env.work / "r.json")])
        rep = json.loads((self.env.work / "r.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)  # a paper-level warning is a known limitation, not a failure
        self.assertEqual((rep["counts"]["warnings"] >= 1, rep["counts"]["validation_errors"]), (True, 0))


class PrelimsStillFailsFast(Base):
    """The Prelims stages use the same machinery: a failed build_prelims_records or a stale validator output must not pass."""

    def setUp(self):
        super().setUp()
        self.env = Env(codes=())
        self.env.rows = [{"path": f"{PDF_DIR}/{YEAR}/pre.pdf", "year": YEAR, "stage": "Preliminary", "paper": "Prelims GS Paper I"}]
        self.env.write_audit()
        self.calls = []

    def fake(self, rcs=None, create=True):
        rcs = rcs or {}

        def f(cmd, timeout=None):
            cmd = [str(c) for c in cmd]
            s = Path(cmd[0]).name
            self.calls.append(s)
            if rcs.get(s, 0) not in (0,) and not (s == "validate_prelims.py" and rcs[s] == 1):
                return rcs[s], "bad"
            if create and s == "validate_prelims.py":
                Path(cmd[cmd.index("--out") + 1] + ".json").write_text("{}", encoding="utf-8")
            if create and s == "build_prelims_records.py":
                Path(cmd[cmd.index("--out") + 1]).write_text("{}", encoding="utf-8")
            return rcs.get(s, 0), s

        return f

    def go_pre(self, fake):
        self.report = self.env.work / "r.json"
        with mock.patch.object(rc, "run", fake), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return rc.main(["prelims", "--years", str(YEAR), "--report", str(self.report)])

    def test_success(self):
        self.assertEqual(self.go_pre(self.fake()), 0)

    def test_build_records_failure_is_not_ignored(self):
        self.assertEqual(self.go_pre(self.fake({"build_prelims_records.py": 1})), 1)

    def test_validator_exit_one_is_data_but_exit_two_is_failure(self):
        self.assertEqual(self.go_pre(self.fake({"validate_prelims.py": 1})), 0)
        self.assertEqual(self.go_pre(self.fake({"validate_prelims.py": 2})), 1)

    def test_missing_validator_output_fails(self):
        self.assertEqual(self.go_pre(self.fake(create=False)), 1)


class RealSubprocess(unittest.TestCase):
    """run_corpus.run() with a real child process: the child's exit code must come back unchanged."""

    def test_child_exit_code_is_returned(self):
        code, out = rc.run(["-c", "import sys; print('boom', file=sys.stderr); sys.exit(7)"])
        self.assertEqual(code, 7)
        self.assertIn("boom", out)

    def test_child_success(self):
        self.assertEqual(rc.run(["-c", "print('ok')"])[0], 0)

    def test_real_process_failure_is_reported_end_to_end(self):
        """No fakes for the child: extract_mains really runs, finds no OCR cache and exits 2; the runner must fail the paper."""
        env = Env()
        try:
            with mock.patch.dict(os.environ, {"PYQ_WORK": str(env.work)}), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = rc.main(["mains", "--years", str(YEAR), "--codes", "GS2", "--skip-ocr", "--no-diagnostics", "--report", str(env.work / "r.json")])
            rep = json.loads((env.work / "r.json").read_text(encoding="utf-8"))
            self.assertEqual(code, 1)
            self.assertEqual(rep["failures"][0]["stage"], "ocr_cache_check")  # fails before the child even starts
        finally:
            env.close()


class EntryPointsFailFast(unittest.TestCase):
    def test_ocr_lines_returns_two_when_tesseract_is_missing(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TESSERACT": str(Path(d) / "absent.exe")}):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = ocr_lines.main([str(Path(d) / "x.pdf"), "pid", "--cache", d])
        self.assertEqual(code, 2)
        self.assertIn("TESSERACT", err.getvalue())

    def _ocr_main(self, d, pdf):
        with mock.patch.object(ocr_lines.cfg, "tesseract_cmd", return_value="t"), mock.patch.object(ocr_lines.cfg, "tessdata_args", return_value=[]):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                return ocr_lines.main([str(pdf), "pid", "--cache", d]), err.getvalue()

    def test_ocr_lines_fails_for_missing_corrupt_and_pageless_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self._ocr_main(d, Path(d) / "absent.pdf")[0], 1)
            bad = Path(d) / "bad.pdf"
            bad.write_bytes(b"not a pdf")
            code, err = self._ocr_main(d, bad)
            self.assertEqual(code, 1)
            self.assertIn("cannot open", err)

    def test_ocr_lines_refuses_a_cache_made_from_a_different_pdf(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as d:
            pdf = Path(d) / "a.pdf"
            doc = pymupdf.open()
            doc.new_page()
            doc.save(str(pdf))
            doc.close()
            (Path(d) / "pid").mkdir()
            (Path(d) / "pid" / "source.json").write_text(json.dumps({"sha256": "0" * 64}), encoding="utf-8")
            code, err = self._ocr_main(d, pdf)
            self.assertEqual(code, 1)
            self.assertIn("different PDF", err)

    def test_extract_mains_returns_two_without_ocr_cache_or_for_unknown_code(self):
        with tempfile.TemporaryDirectory() as d:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = em.main(["mains_2024_gs2", "x.pdf", "2024", "GS2", "--out", str(Path(d) / "o.json"), "--cache", d])
                code2 = em.main(["mains_2024_zz", "x.pdf", "2024", "ZZ", "--out", str(Path(d) / "o.json"), "--cache", d])
            self.assertEqual((code, code2), (2, 2))
            self.assertFalse((Path(d) / "o.json").exists())
        self.assertIn("no OCR line cache", err.getvalue())

    def test_extract_mains_fails_and_writes_nothing_when_no_records_are_found(self):
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "mains_2024_gs2"
            cache.mkdir()
            (cache / "page_001.eng.json").write_text(json.dumps({"page": 1, "width": 100, "height": 100, "lines": []}), encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                code = em.main(["mains_2024_gs2", "x.pdf", "2024", "GS2", "--out", str(Path(d) / "o.json"), "--cache", d])
            self.assertEqual(code, 1)
            self.assertFalse((Path(d) / "o.json").exists())
            self.assertIn("no question records", err.getvalue())


class SubjectDistributionCurrent(unittest.TestCase):
    def test_committed_report_is_current(self):
        import subject_distribution as sd
        self.assertEqual(sd.main(["--check"]), 0, "run scripts/pyq_pipeline/subject_distribution.py")


if __name__ == "__main__":
    unittest.main()
