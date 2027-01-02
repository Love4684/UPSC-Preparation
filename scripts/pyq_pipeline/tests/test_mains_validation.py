"""Mains fail-fast validation rules (no OCR, no real PDFs: temporary files only)."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import mains_validation as mv  # noqa: E402

PDF = "Previous Year Question Papers/2024/gs2.pdf"


def rec(n=1, **kw):
    r = {"qid": f"2024-M-GS2-Q{n:02d}", "year": 2024, "paper": "GS2", "number": str(n), "part": None, "section": None,
         "is_stem": False, "text_ocr": f"Discuss topic {n} in detail. (Answer in 150 words) 10", "text_body": "x", "text_checked": None,
         "marks": 10, "marks_source": "read", "word_limit": 150, "pdf": PDF, "pdf_page": 1, "ocr_min_conf": 95.0, "flags": [],
         "status": "ocr_unverified"}
    r.update(kw)
    return r


def doc(*recs, problems=()):
    return {"paper_id": "mains_2024_gs2", "problems": list(problems), "questions": list(recs)}


def codes(findings, level="ERROR"):
    return sorted(f.code for f in findings if f.level == level)


def audit_row(paper="GS II", year=2024, path=PDF, **kw):
    r = {"path": path, "year": year, "stage": "Main", "paper": paper, "pages": 2, "sha256": None}
    r.update(kw)
    return r


class Inventory(unittest.TestCase):
    def test_complete_selection(self):
        sel, f = mv.inventory([audit_row()], Path("."), 2024, 2024, {"GS2"})
        self.assertEqual((len(sel), f), (1, []))

    def test_missing_expected_papers_reported_separately(self):
        sel, f = mv.inventory([audit_row()], Path("."), 2024, 2024, None)
        self.assertEqual(len(sel), 1)
        self.assertEqual(codes(f), ["missing_expected_paper"] * 6)

    def test_duplicate_rows_and_duplicate_path_and_hash(self):
        _, f = mv.inventory([audit_row(), audit_row(path="Previous Year Question Papers/2024/other.pdf")], Path("."), 2024, 2024, {"GS2"})
        self.assertEqual(codes(f), ["duplicate_input"])
        rows = [audit_row(), audit_row(paper="GS III", path=PDF)]
        self.assertIn("duplicate_input", codes(mv.inventory(rows, Path("."), 2024, 2024, {"GS2", "GS3"})[1]))
        rows = [audit_row(sha256="ab"), audit_row(paper="GS III", path="Previous Year Question Papers/2024/gs3.pdf", sha256="ab")]
        self.assertIn("duplicate_input", codes(mv.inventory(rows, Path("."), 2024, 2024, {"GS2", "GS3"})[1]))

    def test_unsupported_file_type(self):
        sel, f = mv.inventory([audit_row(path="Previous Year Question Papers/2024/gs2.docx")], Path("."), 2024, 2024, {"GS2"})
        self.assertEqual((sel, codes(f)), ([], ["unsupported_file"]))


class PdfChecks(unittest.TestCase):
    def item(self, root, data=None, **row):
        p = root / PDF
        p.parent.mkdir(parents=True, exist_ok=True)
        if data is not None:
            p.write_bytes(data)
        return {"year": 2024, "code": "GS2", "paper_id": "mains_2024_gs2", "pdf": PDF, "row": audit_row(**row)}

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            f, n = mv.check_pdf(Path(d), self.item(Path(d)))
        self.assertEqual((codes(f), n), (["input_missing"], None))

    def test_zero_byte_file(self):
        with tempfile.TemporaryDirectory() as d:
            f, _ = mv.check_pdf(Path(d), self.item(Path(d), b""))
        self.assertEqual(codes(f), ["pdf_empty_file"])

    def test_corrupt_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            f, _ = mv.check_pdf(Path(d), self.item(Path(d), b"this is not a pdf"))
        self.assertIn("pdf_corrupt", codes(f))

    def test_changed_hash_and_page_count(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            it = self.item(root, None)
            doc_ = pymupdf.open()
            doc_.new_page()
            doc_.save(str(root / PDF))
            doc_.close()
            f, n = mv.check_pdf(root, it)  # audit says 2 pages, file has 1; sha256 None means no hash check
            self.assertEqual((codes(f), n), (["pdf_page_count_mismatch"], 1))
            it["row"]["sha256"] = "0" * 64
            self.assertIn("pdf_changed", codes(mv.check_pdf(root, it)[0]))


class OcrCache(unittest.TestCase):
    def make(self, d, pages=2, lines=True, sidecar=None):
        base = Path(d) / "mains_2024_gs2"
        base.mkdir(parents=True)
        for n in range(1, pages + 1):
            (base / f"page_{n:03d}.eng.json").write_text(json.dumps({"page": n, "lines": [{"text": "x"}] if lines else []}), encoding="utf-8")
        if sidecar:
            (base / "source.json").write_text(json.dumps(sidecar), encoding="utf-8")

    def test_good_cache(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, sidecar={"sha256": "h", "pages": 2, "provenance": "created_by_run"})
            self.assertEqual(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2), [])

    def test_missing_directory(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(codes(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)), ["ocr_cache_missing"])

    def test_wrong_source_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, sidecar={"sha256": "other", "pages": 2})
            self.assertIn("ocr_cache_wrong_source", codes(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)))

    def test_missing_and_malformed_pages(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, pages=1, sidecar={"sha256": "h", "pages": 3})
            (Path(d) / "mains_2024_gs2" / "page_002.eng.json").write_text("{not json", encoding="utf-8")
            c = codes(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 3))
            self.assertIn("ocr_page_missing", c)
            self.assertIn("ocr_page_malformed", c)
            self.assertNotIn("ocr_cache_wrong_source", c)  # sidecar agrees with the PDF (3 pages)

    def test_sidecar_page_count_must_match_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, sidecar={"sha256": "h", "pages": 5})
            self.assertIn("ocr_cache_wrong_source", codes(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)))

    def test_all_pages_empty_is_an_error_some_empty_is_a_warning(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, lines=False, sidecar={"sha256": "h", "pages": 2})
            self.assertEqual(codes(mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)), ["ocr_empty"])
        with tempfile.TemporaryDirectory() as d:
            self.make(d, sidecar={"sha256": "h", "pages": 2})
            (Path(d) / "mains_2024_gs2" / "page_002.eng.json").write_text(json.dumps({"page": 2, "lines": []}), encoding="utf-8")
            f = mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)
            self.assertEqual((codes(f), codes(f, "WARN")), ([], ["ocr_blank_pages"]))

    def test_unknown_provenance_is_a_warning_not_a_pass(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d)
            f = mv.check_ocr_cache(Path(d), "mains_2024_gs2", "h", 2)
            self.assertEqual((codes(f), codes(f, "WARN")), ([], ["ocr_cache_provenance_unknown"]))


class Records(unittest.TestCase):
    def check(self, d, pages=4, counts=False):
        f = mv.check_output(d, 2024, "GS2", PDF, pages)
        return f if counts else [x for x in f if not x.code.startswith("record_count")]

    def test_clean(self):
        self.assertEqual(self.check(doc(rec(1), rec(2))), [])

    def test_malformed_document(self):
        self.assertEqual(codes(self.check([])), ["output_malformed"])
        self.assertEqual(codes(self.check({"questions": "x"})), ["output_malformed"])

    def test_no_records(self):
        self.assertIn("no_records", codes(self.check(doc())))

    def test_missing_required_field_and_non_object(self):
        r = rec(1)
        del r["pdf_page"]
        self.assertIn("record_missing_fields", codes(self.check(doc(r))))
        self.assertIn("record_malformed", codes(self.check(doc("x"))))

    def test_qid_rules(self):
        self.assertIn("qid_invalid", codes(self.check(doc(rec(1, qid="2024-M-GS2-Q09")))))
        self.assertIn("duplicate_qid", codes(self.check(doc(rec(1), rec(1)))))
        essay = rec(1, qid="2024-M-ESSAY-A1", paper="ESSAY", number="A1", section="A")
        self.assertTrue(mv.qid_ok(essay))
        self.assertTrue(mv.qid_ok(rec(5, part="a", qid="2024-M-GS2-Q05-a")))

    def test_metadata_and_source_consistency(self):
        self.assertIn("metadata_mismatch", codes(self.check(doc(rec(1, year=2023, qid="2023-M-GS2-Q01")))))
        self.assertIn("source_mismatch", codes(self.check(doc(rec(1, pdf="other.pdf")))))
        d = doc(rec(1))
        d["paper_id"] = "mains_2023_gs2"
        self.assertIn("paper_id_mismatch", codes(self.check(d)))

    def test_page_references(self):
        for bad in (0, 5, "2", None, True):
            self.assertIn("page_reference_invalid", codes(self.check(doc(rec(1, pdf_page=bad)))), bad)

    def test_empty_text_and_duplicate_text_are_warnings(self):
        f = self.check(doc(rec(1, text_ocr="  "), rec(2, text_ocr="Same text", number="2"), rec(3, text_ocr="same  text", number="2", qid="2024-M-GS2-Q02-b", part="b")))
        self.assertEqual(codes(f), [])
        self.assertEqual(codes(f, "WARN"), ["empty_text"])
        f = self.check(doc(rec(2, text_ocr="Same text"), rec(2, text_ocr="same  text", qid="2024-M-GS2-Q02")))
        self.assertIn("duplicate_text", codes(f, "WARN"))

    def test_unknown_status_and_unchecked_upgrade(self):
        self.assertIn("status_unknown", codes(self.check(doc(rec(1, status="verified-ish")))))
        f = self.check(doc(rec(1, status="human_verified")))
        self.assertEqual(codes(f, "WARN"), ["status_without_check"])

    def test_record_count_against_the_paper_layout(self):
        few = self.check(doc(*[rec(i) for i in range(1, 6)]), counts=True)  # GS2 layout is 20 questions: 5 < half of 20
        self.assertEqual(codes(few), ["record_count_implausible"])
        some = self.check(doc(*[rec(i) for i in range(1, 15)]), counts=True)  # 14 >= 10 but < 20: a documented limitation only
        self.assertEqual((codes(some), codes(some, "WARN")), ([], ["record_count_outside_layout"]))
        full = self.check(doc(*[rec(i) for i in range(1, 21)]), counts=True)
        self.assertEqual((codes(full), codes(full, "WARN")), ([], []))

    def test_paper_level_problems_are_warnings(self):
        f = self.check(doc(rec(1), problems=["marks sum 260 != 250"]))
        self.assertEqual((codes(f), codes(f, "WARN")), ([], ["paper_level_validation"]))


class Guard(unittest.TestCase):
    def test_no_existing_output_is_fine(self):
        self.assertEqual(mv.guard_existing(None, doc(rec(1))), [])

    def test_fewer_records_refused(self):
        self.assertIn("regression_records_lost", codes(mv.guard_existing(doc(rec(1), rec(2)), doc(rec(1)))))

    def test_status_downgrade_refused(self):
        old = doc(rec(1, status="human_verified", text_checked="ok"))
        self.assertIn("regression_status_downgrade", codes(mv.guard_existing(old, doc(rec(1)))))

    def test_manual_check_and_checked_text_preserved(self):
        old = doc(rec(1, status="ai_visual_checked", text_checked="Corrected text"))
        new = doc(rec(1, status="ai_visual_checked", text_ocr="different OCR"))
        c = codes(mv.guard_existing(old, new))
        self.assertIn("regression_text_checked_lost", c)
        self.assertIn("regression_checked_text_changed", c)

    def test_changed_ocr_of_unverified_record_is_only_a_warning(self):
        f = mv.guard_existing(doc(rec(1)), doc(rec(1, text_ocr="new OCR")))
        self.assertEqual((codes(f), codes(f, "WARN")), ([], ["ocr_text_changed"]))

    def test_identical_output_is_clean_and_guard_does_not_mutate(self):
        old = doc(rec(1), rec(2))
        snap = copy.deepcopy(old)
        self.assertEqual(mv.guard_existing(old, copy.deepcopy(old)), [])
        self.assertEqual(old, snap)

    def test_upgrade_is_allowed(self):
        self.assertEqual(codes(mv.guard_existing(doc(rec(1)), doc(rec(1, status="ai_visual_checked", text_checked="x")))), [])


class CommittedData(unittest.TestCase):
    """The data in the repository must validate with no errors (PDF checks run only in test_cli_with_pdfs when the PDFs are present)."""

    def test_committed_mains_outputs_have_no_errors(self):
        rows = json.loads(mv.AUDIT.read_text(encoding="utf-8"))
        sel, inv, per = mv.validate_committed(rows, mv.ROOT, mv.OUT_DIR, 2016, 2026, None, pdf_checks=False)
        self.assertEqual(len(sel), 77)
        errs = [f.message for f in inv + [x for v in per.values() for x in v] if f.level == "ERROR"]
        self.assertEqual(errs, [])

    def test_cli_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mv.main(["--no-pdf-checks"]), 0)
            self.assertEqual(mv.main(["--years", "abc"]), 2)
            self.assertEqual(mv.main(["--codes", "XX"]), 2)
            self.assertEqual(mv.main(["--audit", str(Path(tempfile.gettempdir()) / "no_such_audit.json")]), 3)

    def test_cli_reports_errors_with_exit_one(self):
        with tempfile.TemporaryDirectory() as d:
            audit = Path(d) / "audit.json"
            audit.write_text(json.dumps([audit_row()]), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(mv.main(["--audit", audit.as_posix(), "--root", d, "--years", "2024", "--codes", "GS2", "--no-pdf-checks"]), 1)


if __name__ == "__main__":
    unittest.main()
