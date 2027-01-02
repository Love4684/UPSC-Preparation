"""Tests for the repository consistency checks, built on a tiny synthetic repository (no OCR, no PDFs)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repo_checks as rc  # noqa: E402
import run_quality_checks as cli  # noqa: E402

PDF = "Previous Year Question Papers/Civil Services Examination, 2024/Main/General/gs2.pdf"
PPDF = "Previous Year Question Papers/Civil Services Examination, 2024/Preliminary/gs1.pdf"


def write(root: Path, rel: str, data):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def mains_rec(n, marks):
    return {"qid": f"2024-M-GS2-Q{n:02d}", "year": 2024, "paper": "GS2", "number": str(n), "part": None, "is_stem": False, "marks": marks,
            "marks_source": "read", "word_limit": 150, "pdf": PDF, "pdf_page": 2, "text_ocr": f"Question {n}", "text_checked": None,
            "flags": [], "status": "ocr_unverified"}


def pre_rec(n, options="abcd", flags=()):
    return {"qid": f"2024-P-GS1-Q{n:03d}", "year": 2024, "stage": "Prelims", "paper": "GS1", "number": n, "text_ocr": f"Q {n}",
            "options_ocr": {k: "x" for k in options}, "text_checked": None, "marks": 2, "marks_source": "scheme_constant", "pdf": PPDF,
            "pdf_page": 3, "flags": list(flags), "status": "ocr_unverified"}


def map_rec(qid, primary="T-1.1", **kw):
    r = {"qid": qid, "primary_topic": primary, "secondary_topics": [], "dimension": "static", "theme": "t", "confidence": "high",
         "unmatched": False, "unmatched_note": None, "text_issue": None, "reason": "r", "mapping_status": "ai_mapped_unverified", "is_stem": False}
    r.update(kw)
    return r


def build_repo(root: Path):
    write(root, "Syllabus/Detailed_Topic_Wise_Syllabus/topic_index.json", [{"topic_id": "T-1", "title": "t", "subtopics": [{"id": "T-1.1"}, {"id": "T-1.2"}]}])
    write(root, "docs/pyq/audit_data/pdf_audit.json", [{"path": PDF, "pages": 5}, {"path": PPDF, "pages": 10}])
    mains = [mains_rec(n, 10 if n <= 10 else 15) for n in range(1, 21)]
    write(root, "docs/pyq/extracted/mains/2024_GS2.json", {"paper_id": "mains_2024_gs2", "problems": [], "questions": mains})
    pre = [pre_rec(1), pre_rec(2), pre_rec(3)]
    write(root, "docs/pyq/extracted/prelims/2024_GS1.json", {"expected": 3, "found": 3, "missing": [], "validator_passed": True, "questions": pre})
    maps = [map_rec(r["qid"]) for r in mains + pre]
    write(root, "docs/pyq/topic_mapping/GS2.json", maps)
    write(root, "docs/pyq/quality_reports/EXTRACTION_QUALITY.md",
          "Mains papers processed: **1**; passing all checksums: **1**; records: **20**.\nPrelims questions expected **3**, recovered **3** (100%).")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        build_repo(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def checks(self, findings, name, severity=None):
        return [f for f in findings if f.check == name and (severity is None or f.severity == severity)]

    def edit(self, rel, fn):
        p = self.tmp / rel
        d = json.loads(p.read_text(encoding="utf-8"))
        fn(d)
        p.write_text(json.dumps(d), encoding="utf-8")


class CleanRepo(Base):
    def test_clean_synthetic_repo_has_no_findings(self):
        findings, metrics = rc.run_all(self.tmp)
        self.assertEqual([str(f) for f in findings], [])
        self.assertEqual(metrics["extraction"]["mains_records"], 20)
        self.assertEqual(metrics["mapping"]["records"], 23)

    def test_cli_exit_codes(self):
        self.assertEqual(cli.main(["--root", str(self.tmp), "--quiet"]), 0)
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"].append(d["questions"][0]))
        self.assertEqual(cli.main(["--root", str(self.tmp), "--quiet"]), 1)  # duplicate qid
        self.assertEqual(cli.main(["--root", str(self.tmp / "nowhere"), "--quiet"]), 2)


class JsonAndSchema(Base):
    def test_invalid_json_is_reported(self):
        write(self.tmp, "docs/pyq/extracted/bad.json", "{not json")
        self.assertTrue(self.checks(rc.check_json(self.tmp), "json_valid", "ERROR"))

    def test_missing_schema_key(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d.pop("problems"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "schema", "ERROR"))

    def test_duplicate_question_ids(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][1].update(qid=d["questions"][0]["qid"]))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "duplicate_qid", "ERROR"))

    def test_bad_qid_format_and_paper_metadata(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(qid="oops", paper="GS3"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "qid_format", "ERROR"))
        self.assertTrue(self.checks(f, "paper_metadata", "ERROR"))


class PrelimsChecks(Base):
    def test_missing_question_numbers_are_recomputed_and_warned(self):
        def drop(d):
            d["questions"] = d["questions"][:2]
            d["found"] = 2
            d["missing"] = [3]
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", drop)
        f, m = rc.check_extraction(self.tmp)
        self.assertEqual(m["prelims_missing"], 1)
        self.assertTrue(self.checks(f, "missing_numbers", "WARN"))
        self.assertFalse(self.checks(f, "missing_numbers", "ERROR"))

    def test_missing_field_that_disagrees_with_recomputed_is_error(self):
        def drop(d):
            d["questions"] = d["questions"][:2]
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", drop)  # 'missing' field still []
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "missing_numbers", "ERROR"))

    def test_incomplete_options_must_be_flagged(self):
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", lambda d: d["questions"][0].update(options_ocr={"a": "x", "b": "x"}))
        f, m = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "options", "ERROR"))
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", lambda d: d["questions"][0].update(flags=["options_incomplete"]))
        f, m = rc.check_extraction(self.tmp)
        self.assertFalse(self.checks(f, "options", "ERROR"))
        self.assertEqual(m["prelims_options_incomplete"], 1)

    def test_flag_without_incomplete_options_is_error(self):
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", lambda d: d["questions"][0].update(flags=["options_incomplete"]))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "options", "ERROR"))

    def test_qid_must_agree_with_number(self):
        self.edit("docs/pyq/extracted/prelims/2024_GS1.json", lambda d: d["questions"][0].update(number=2))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "numbering", "ERROR") or self.checks(f, "duplicate_number", "ERROR"))


class MainsMarks(Base):
    def test_checksum_failure_in_a_paper_claiming_pass(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(marks=15))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "marks_checksum", "ERROR"))

    def test_failing_paper_must_flag_every_record(self):
        def fail(d):
            d["problems"] = ["marks sum 240 != 250"]
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", fail)
        f, m = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "flag_consistency", "ERROR"))
        self.assertEqual(m["mains_papers_failing_checksums"], 1)

    def test_marks_without_source_and_implausible_marks(self):
        def bad(d):
            d["questions"][0].update(marks_source=None)
            d["questions"][1].update(marks=-3)
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", bad)
        f, _ = rc.check_extraction(self.tmp)
        self.assertGreaterEqual(len(self.checks(f, "marks", "ERROR")), 2)

    def test_stem_marks_dict_is_accepted_only_when_consistent(self):
        def stem(d):
            d["questions"][0].update(is_stem=True, marks={"each": 10, "count": 5, "total": 50})
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", stem)
        f, _ = rc.check_extraction(self.tmp)
        self.assertFalse(self.checks(f, "marks", "ERROR"))
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(marks={"each": 10, "count": 5, "total": 40}))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "marks", "ERROR"))


class SourceReferences(Base):
    def test_missing_page_reference(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(pdf_page=None))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "page_reference", "ERROR"))

    def test_page_beyond_pdf_length_and_unknown_pdf(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(pdf_page=99))
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][1].update(pdf="other.pdf"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertEqual(len(self.checks(f, "page_reference", "ERROR")), 2)


class VerificationStatus(Base):
    def test_unknown_status(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(status="verified"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "status_vocabulary", "ERROR"))

    def test_human_verified_requires_evidence(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(status="human_verified"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "verification_evidence", "ERROR"))
        self.edit("docs/pyq/extracted/mains/2024_GS2.json",
                  lambda d: d["questions"][0].update(status="human_verified", verified_by="ref-1", verified_on="2027-01-02", text_checked="Question 1"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertFalse(self.checks(f, "verification_evidence", "ERROR"))

    def test_text_checked_with_unverified_status_is_inconsistent(self):
        self.edit("docs/pyq/extracted/mains/2024_GS2.json", lambda d: d["questions"][0].update(text_checked="fixed text"))
        f, _ = rc.check_extraction(self.tmp)
        self.assertTrue(self.checks(f, "verification_consistency", "ERROR"))

    def test_downgrade_detection(self):
        vocab = rc.EXTRACTION_STATUSES
        self.assertEqual(rc.find_downgrades({"a": "human_verified"}, {"a": "human_verified"}, vocab), [])
        self.assertTrue(rc.find_downgrades({"a": "human_verified"}, {"a": "ocr_unverified"}, vocab))
        self.assertTrue(rc.find_downgrades({"a": "ocr_unverified"}, {}, vocab))  # removal counts
        self.assertEqual(rc.find_downgrades({"a": "ocr_unverified"}, {"a": "human_verified", "b": "ocr_unverified"}, vocab), [])

    def test_base_ref_unavailable_is_warning_not_pass(self):
        f = rc.check_no_downgrade(self.tmp, "no-such-ref")
        self.assertTrue(f and all(x.severity == "WARN" for x in f))


class MappingChecks(Base):
    def test_invalid_topic_id(self):
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[0].update(primary_topic="T-9.9"))
        f, _ = rc.check_mapping(self.tmp)
        self.assertTrue(self.checks(f, "topic_id", "ERROR"))

    def test_invalid_secondary_duplicate_and_too_many(self):
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[0].update(secondary_topics=["T-1.1"]))  # equals primary
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[1].update(secondary_topics=["T-1", "T-1.2", "T-1.2"]))
        f, _ = rc.check_mapping(self.tmp)
        self.assertGreaterEqual(len(self.checks(f, "duplicate_mapping", "ERROR")), 2)

    def test_duplicate_mapping_record_and_orphan_and_missing(self):
        def mutate(d):
            d.append(dict(d[0]))                           # duplicate
            d.append(map_rec("2099-M-GS2-Q01"))             # orphan
            d.pop(2)                                       # leaves one extracted record unmapped
        self.edit("docs/pyq/topic_mapping/GS2.json", mutate)
        f, _ = rc.check_mapping(self.tmp)
        for name in ("duplicate_mapping", "mapping_orphan", "mapping_missing"):
            self.assertTrue(self.checks(f, name, "ERROR"), name)

    def test_unmatched_rules(self):
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[0].update(unmatched=True))
        f, _ = rc.check_mapping(self.tmp)
        self.assertGreaterEqual(len(self.checks(f, "mapping_unmatched", "ERROR")), 2)  # primary present and note missing

    def test_no_primary_and_not_unmatched(self):
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[0].update(primary_topic=None))
        f, _ = rc.check_mapping(self.tmp)
        self.assertTrue(self.checks(f, "mapping_unmatched", "ERROR"))

    def test_bad_confidence_dimension_status(self):
        self.edit("docs/pyq/topic_mapping/GS2.json", lambda d: d[0].update(confidence="certain", dimension="x", mapping_status="verified"))
        f, _ = rc.check_mapping(self.tmp)
        for name in ("confidence", "dimension", "status_vocabulary"):
            self.assertTrue(self.checks(f, name, "ERROR"), name)


class LinksPortabilityReports(Base):
    def test_markdown_link_extraction_ignores_code_and_images(self):
        text = "[a](x.md) `[b](nope.md)` ![i](img.png)\n```\n[c](nope2.md)\n```\n[d](https://example.com) [e](#top)"
        self.assertEqual(rc.markdown_links(text), ["x.md", "https://example.com", "#top"])

    def test_broken_and_valid_links(self):
        write(self.tmp, "docs/a.md", "[ok](b.md) [anchor](b.md#sec) [bad](missing.md) [space](my%20file.md)")
        write(self.tmp, "docs/b.md", "# b")
        write(self.tmp, "docs/my file.md", "# f")
        f = rc.check_markdown_links(self.tmp)
        self.assertEqual([x.message for x in f], ["broken link -> missing.md"])

    def test_personal_paths_in_scripts_are_errors(self):
        write(self.tmp, "scripts/tool.py", 'TESS = r"C:\\Users\\someone\\AppData\\Local\\tesseract.exe"\n')
        write(self.tmp, "scripts/ok.py", 'import os\nx = os.environ.get("LOCALAPPDATA")\n')
        f = rc.check_portability(self.tmp)
        self.assertEqual({x.path.split(":")[0] for x in f}, {"scripts/tool.py"})

    def test_real_repository_has_no_personal_paths(self):
        self.assertEqual([str(f) for f in rc.check_portability(rc.ROOT)], [])

    def test_quality_report_numbers_must_match_data(self):
        self.assertEqual(rc.check_quality_report(self.tmp), [])
        write(self.tmp, "docs/pyq/quality_reports/EXTRACTION_QUALITY.md",
              "Mains papers processed: **2**; passing all checksums: **1**; records: **20**.\nPrelims questions expected **3**, recovered **3** (100%).")
        self.assertTrue(rc.check_quality_report(self.tmp))


class RegisterChecks(Base):
    def corr(self, **kw):
        c = {"correction_id": "AIC-001", "qid": "2024-M-GS2-Q01", "field": "text", "ocr_value": "Question 1", "checked_value": "Question one",
             "evidence": {"pdf": PDF, "pdf_page": 2}, "reviewer_kind": "ai", "status": "ai_reviewed", "human_verified": False}
        c.update(kw)
        write(self.tmp, "docs/pyq/corrections/ai_visual_corrections.json", {"corrections": [c]})

    def test_valid_correction_preserving_original(self):
        self.corr()
        self.assertEqual(rc.check_registers(self.tmp), [])

    def test_correction_must_keep_original_ocr_value(self):
        self.corr(ocr_value="something else")
        self.assertTrue(self.checks(rc.check_registers(self.tmp), "corrections", "ERROR"))

    def test_unknown_qid_and_wrong_page(self):
        self.corr(qid="1999-M-GS2-Q01")
        self.assertTrue(self.checks(rc.check_registers(self.tmp), "corrections", "ERROR"))
        self.corr(evidence={"pdf": PDF, "pdf_page": 4})
        self.assertTrue(self.checks(rc.check_registers(self.tmp), "corrections", "ERROR"))

    def test_ai_review_cannot_be_labelled_human_verified(self):
        self.corr(human_verified=True)
        self.assertTrue(self.checks(rc.check_registers(self.tmp), "corrections", "ERROR"))

    def test_register_items_and_owner_attestation_rules(self):
        write(self.tmp, "docs/pyq/verification_register.json", {"owner_attestation": {"record_level_evidence": False, "verifier_identity": "Someone"},
              "ai_reviews": [{"review_id": "R1", "items": [{"qid": "2024-M-GS2-Q01", "pdf_page": 3}, {"qid": "nope", "pdf_page": 1}]}]})
        f = rc.check_registers(self.tmp)
        self.assertEqual(len(self.checks(f, "register", "ERROR")), 3)  # invented verifier, wrong page, unknown qid


class RealRepository(unittest.TestCase):
    """Guards on the committed data (these fail when a committed file becomes inconsistent)."""

    def test_no_errors_in_committed_data(self):
        findings, _ = rc.run_all(rc.ROOT)
        errors = [str(f) for f in findings if f.severity == "ERROR"]
        self.assertEqual(errors, [])

    def test_all_relative_markdown_links_resolve(self):
        self.assertEqual([str(f) for f in rc.check_markdown_links(rc.ROOT)], [])

    def test_json_files_parse(self):
        self.assertEqual([str(f) for f in rc.check_json(rc.ROOT)], [])


if __name__ == "__main__":
    unittest.main()


class GeneratedReportsCurrent(unittest.TestCase):
    def test_paper_quality_report_is_current(self):
        import paper_quality_report as pq
        self.assertEqual(pq.main(["--check"]), 0, "run scripts/quality/paper_quality_report.py")
