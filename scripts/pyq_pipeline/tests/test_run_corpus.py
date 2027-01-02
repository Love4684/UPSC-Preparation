"""Exit-code behaviour of run_corpus.py and of the small OCR entry points (no OCR, no PDFs needed)."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import extract_mains as em  # noqa: E402
import ocr_lines  # noqa: E402
import run_corpus as rcorp  # noqa: E402

ROWS = [
    {"path": "pdfs/gs2.pdf", "year": 2024, "stage": "Main", "paper": "GS II"},
    {"path": "pdfs/pre.pdf", "year": 2024, "stage": "Preliminary", "paper": "Prelims GS Paper I"},
]


class Fake:
    """Replacement for run_corpus.run: records calls, returns scripted (rc, output), and can create output files."""

    def __init__(self, rc_by_script=None, create=True):
        self.rc_by_script = rc_by_script or {}
        self.create = create
        self.calls = []

    def __call__(self, cmd):
        cmd = [str(c) for c in cmd]
        script = Path(cmd[0]).name
        self.calls.append(script)
        rc = self.rc_by_script.get(script, 0)
        if rc == 0 or (script == "validate_prelims.py" and rc == 1):
            if self.create:
                if script == "extract_mains.py":
                    self._touch(cmd[cmd.index("--out") + 1])
                elif script == "validate_prelims.py":
                    self._touch(cmd[cmd.index("--out") + 1] + ".json")
                elif script == "build_prelims_records.py":
                    self._touch(cmd[cmd.index("--out") + 1])
        return rc, f"{script} output\nlast line of {script}"

    @staticmethod
    def _touch(path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("{}", encoding="utf-8")


class RunCorpusExitCodes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        audit = self.tmp / "docs/pyq/audit_data/pdf_audit.json"
        audit.parent.mkdir(parents=True)
        audit.write_text(json.dumps(ROWS), encoding="utf-8")
        self.patches = [mock.patch.object(rcorp, "ROOT", self.tmp), mock.patch.object(rcorp, "AUDIT", audit), mock.patch.object(rcorp, "CACHE", self.tmp / "work")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def call(self, fake, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(rcorp, "run", fake), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = rcorp.main(list(args))
        return rc, out.getvalue(), err.getvalue()

    def test_all_stages_ok_returns_zero(self):
        fake = Fake()
        rc, out, _ = self.call(fake, "mains", "--years", "2024")
        self.assertEqual(rc, 0)
        self.assertEqual(fake.calls, ["ocr_lines.py", "extract_mains.py"])

    def test_ocr_failure_returns_nonzero_and_skips_extraction(self):
        fake = Fake({"ocr_lines.py": 2})
        rc, _, err = self.call(fake, "mains", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertIn("ocr_lines", err)
        self.assertNotIn("extract_mains.py", fake.calls)

    def test_extract_failure_returns_nonzero(self):
        rc, _, err = self.call(Fake({"extract_mains.py": 1}), "mains", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertIn("extract_mains", err)

    def test_missing_expected_output_is_a_failure_even_with_rc_zero(self):
        rc, _, err = self.call(Fake(create=False), "mains", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertIn("expected output missing", err)

    def test_prelims_build_records_failure_is_not_ignored(self):
        rc, _, err = self.call(Fake({"build_prelims_records.py": 1}), "prelims", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertIn("build_prelims_records", err)

    def test_validator_exit_one_is_a_data_finding_not_a_failure(self):
        fake = Fake({"validate_prelims.py": 1})
        rc, _, _ = self.call(fake, "prelims", "--years", "2024")
        self.assertEqual(rc, 0)
        self.assertIn("build_prelims_records.py", fake.calls)

    def test_validator_bad_input_exit_two_is_a_failure(self):
        fake = Fake({"validate_prelims.py": 2})
        rc, _, err = self.call(fake, "prelims", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertNotIn("build_prelims_records.py", fake.calls)

    def test_prelims_pages_failure_skips_later_stages(self):
        fake = Fake({"prelims_pages.py": 1})
        rc, _, _ = self.call(fake, "prelims", "--years", "2024")
        self.assertEqual(rc, 1)
        self.assertEqual(fake.calls, ["prelims_pages.py"])

    def test_usage_errors_return_two(self):
        self.assertEqual(self.call(Fake(), "mains", "--years", "abc")[0], 2)
        self.assertEqual(self.call(Fake(), "mains", "--years", "2030-2031")[0], 2)   # nothing selected
        self.assertEqual(self.call(Fake(), "mains", "--years", "2024", "--codes", "GS9")[0], 2)

    def test_unreadable_audit_file_returns_two(self):
        Path(rcorp.AUDIT).write_text("{broken", encoding="utf-8")
        self.assertEqual(self.call(Fake(), "mains")[0], 2)

    def test_fail_fast_stops_after_first_failed_paper(self):
        rows = [{"path": f"p{y}.pdf", "year": y, "stage": "Main", "paper": "GS II"} for y in (2023, 2024)]
        Path(rcorp.AUDIT).write_text(json.dumps(rows), encoding="utf-8")
        fake = Fake({"ocr_lines.py": 1})
        rc, _, _ = self.call(fake, "mains", "--years", "2023-2024", "--fail-fast")
        self.assertEqual(rc, 1)
        self.assertEqual(fake.calls.count("ocr_lines.py"), 1)

    def test_without_fail_fast_every_paper_runs_and_all_failures_are_reported(self):
        rows = [{"path": f"p{y}.pdf", "year": y, "stage": "Main", "paper": "GS II"} for y in (2023, 2024)]
        Path(rcorp.AUDIT).write_text(json.dumps(rows), encoding="utf-8")
        fake = Fake({"ocr_lines.py": 1})
        rc, _, err = self.call(fake, "mains", "--years", "2023-2024")
        self.assertEqual(rc, 1)
        self.assertEqual(fake.calls.count("ocr_lines.py"), 2)
        self.assertIn("2 failed stage", err)


class RealSubprocess(unittest.TestCase):
    """run_corpus.run() with a real child process: the child's exit code must come back unchanged."""

    def test_child_exit_code_is_returned(self):
        rc, out = rcorp.run(["-c", "import sys; print('boom', file=sys.stderr); sys.exit(7)"])
        self.assertEqual(rc, 7)
        self.assertIn("boom", out)

    def test_child_success(self):
        self.assertEqual(rcorp.run(["-c", "print('ok')"])[0], 0)


class EntryPointsFailFast(unittest.TestCase):
    def test_ocr_lines_returns_two_when_tesseract_is_missing(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TESSERACT": str(Path(d) / "absent.exe")}):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = ocr_lines.main([str(Path(d) / "x.pdf"), "pid", "--cache", d])
        self.assertEqual(rc, 2)
        self.assertIn("TESSERACT", err.getvalue())

    def test_extract_mains_returns_two_without_ocr_cache(self):
        with tempfile.TemporaryDirectory() as d:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = em.main(["mains_2024_gs2", "x.pdf", "2024", "GS2", "--out", str(Path(d) / "o.json"), "--cache", d])
            self.assertEqual(rc, 2)
            self.assertFalse((Path(d) / "o.json").exists())
        self.assertIn("no OCR line cache", err.getvalue())


if __name__ == "__main__":
    unittest.main()


class SubjectDistributionCurrent(unittest.TestCase):
    def test_committed_report_is_current(self):
        import subject_distribution as sd
        self.assertEqual(sd.main(["--check"]), 0, "run scripts/pyq_pipeline/subject_distribution.py")
