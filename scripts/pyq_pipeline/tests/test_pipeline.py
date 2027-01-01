"""Unit tests for the PYQ extraction pipeline (no OCR, no PDFs needed).  Run: python -m unittest discover -s scripts/pyq_pipeline/tests"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "pdf_validator"))

import build_prelims_records as bp  # noqa: E402
import extract_mains as em  # noqa: E402
import validate_mapping as vm  # noqa: E402
import validate_prelims as vp  # noqa: E402


def item(raw, text, page=2, section="A"):
    return {"raw": raw, "page": page, "y0": 0, "E": [(page, 95.0, text)], "section": section}


def rec(year, paper, number, part=None, marks=None, wl=None, stem=False, text="x"):
    return {"qid": f"{year}-{paper}-{number}{part or ''}", "year": year, "paper": paper, "number": str(number), "part": part,
            "is_stem": stem, "marks": marks, "marks_source": "read" if marks is not None else None, "word_limit": wl, "flags": [],
            "text_ocr": text, "section": "A"}


class MarksTests(unittest.TestCase):
    def test_parse_marks_variants(self):
        self.assertEqual(em.parse_marks("15"), 15)
        self.assertEqual(em.parse_marks("12½"), 12.5)
        self.assertEqual(em.parse_marks("10x5=50"), {"each": 10, "count": 5, "total": 50})

    def test_word_limit_infers_marks_and_is_flagged(self):
        out = em.infer_marks([rec(2024, "GS2", 3, wl=150), rec(2024, "GS2", 14, wl=250)])
        self.assertEqual([r["marks"] for r in out], [10, 15])
        self.assertTrue(all("marks_inferred_from_word_limit" in r["flags"] for r in out))

    def test_misread_marks_outside_scheme_rejected(self):
        out = em.infer_marks([rec(2017, "GS1", 4, marks=1, wl=150)])
        self.assertEqual(out[0]["marks"], 10)
        self.assertTrue(any(f.startswith("marks_ocr_read_1_rejected") for f in out[0]["flags"]))

    def test_stem_marks_inherited_by_parts(self):
        stem = rec(2024, "AN1", 1, stem=True, marks={"each": 10, "count": 5, "total": 50})
        parts = [rec(2024, "AN1", 1, part=c) for c in "ab"]
        out = em.infer_marks([stem] + parts)
        self.assertEqual([r["marks"] for r in out[1:]], [10, 10])
        self.assertEqual(out[1]["marks_source"], "inherited_from_stem")

    def test_anthropology_single_bad_part_derived_from_total(self):
        rs = [rec(2024, "AN1", 2, "a", 20), rec(2024, "AN1", 2, "b", 15), rec(2024, "AN1", 2, "c", None)]
        em.repair_an_marks(rs)
        self.assertEqual(rs[2]["marks"], 15)
        self.assertIn("marks_derived_from_question_total_50", rs[2]["flags"])

    def test_anthropology_two_unreadable_parts_are_flagged_not_guessed(self):
        rs = [rec(2024, "AN1", 2, "a", 20), rec(2024, "AN1", 2, "b", None), rec(2024, "AN1", 2, "c", None)]
        em.repair_an_marks(rs)
        self.assertIsNone(rs[1]["marks"])
        self.assertTrue(any(f.startswith("question_marks_sum_") for f in rs[1]["flags"]))

    def test_word_limit_digit_repair(self):
        self.assertEqual(em.WL_DIGIT_FIX.sub(lambda m: "150" + m.group(1), "(Answer in I50 words)"), "(Answer in 150 words)")


class StructureTests(unittest.TestCase):
    def test_gs_items_numbered_sequentially(self):
        recs = em.assign_labels([item("7", "q one"), item("garbled", "q two"), item("9", "q three")], "GS2")
        self.assertEqual([r["number"] for r in recs], ["1", "2", "3"])

    def test_anthropology_template_used_when_30_items(self):
        recs = em.assign_labels([item("x", f"part {i}") for i in range(30)], "AN1")
        self.assertEqual(recs[0]["is_stem"], True)
        self.assertEqual((recs[6]["number"], recs[6]["part"]), ("2", "a"))
        self.assertEqual((recs[-1]["number"], recs[-1]["part"]), ("8", "c"))
        self.assertTrue(all("numbered_by_fixed_template" in r["item_flags"] for r in recs))

    def test_fragment_without_word_limit_is_merged_forward(self):
        items = [item("Q1", "(Rule of Law) (Participatory Governance)"), item("", "Comment the statement. (Answer in 250 words) 15")]
        out = em.merge_fragments(items, need_wl=True)
        self.assertEqual(len(out), 1)

    def test_essay_instruction_dropped_and_labels_by_section(self):
        o = [{"year": 2024, "section": None, "text_ocr": "Write two essays, choosing one topic from each", "flags": []},
             {"year": 2024, "section": "A", "text_ocr": "Forests precede civilizations.", "flags": []},
             {"year": 2024, "section": "B", "text_ocr": "Social media and youth.", "flags": []}]
        t = em.essay_records(o)
        self.assertEqual([x["qid"] for x in t], ["2024-M-ESSAY-A1", "2024-M-ESSAY-B1"])

    def test_gs_checksum_detects_wrong_total(self):
        recs = [rec(2024, "GS2", n, marks=10 if n <= 10 else 15, wl=None) for n in range(1, 21)]
        self.assertEqual(em.validate(recs, "GS2"), [])
        recs[0]["marks"] = 15
        self.assertTrue(em.validate(recs, "GS2"))


class PrelimsTests(unittest.TestCase):
    def test_roman_numeral_ocr_fixed_and_logged(self):
        t, ch = bp.normalize("Il. Hedge Funds Ill. Stocks")
        self.assertEqual(t, "II. Hedge Funds III. Stocks")
        self.assertEqual(ch, ["roman:Il->II", "roman:Ill->III"])

    def test_footer_residue_removed(self):
        t, ch = bp.normalize("I, II and III [P:T;0:")
        self.assertEqual(t, "I, II and III")
        self.assertIn("footer_residue_removed", ch)

    def test_roman_token_is_not_a_question_number(self):
        self.assertIsNone(vp.norm_number("Il"))
        self.assertEqual(vp.norm_number("12"), 12)

    def test_inline_options_split_with_ocr_confusion(self):
        lines = [(3, "1. Consider the following :"), (3, "(a) Only one (b) Only two"), (3, "(c) Only three (da) All the four"),
                 (3, "2. Next question text here")]
        qs, _ = vp.parse_pass(lines, 100)
        self.assertEqual(qs[1]["options"], {"a": "Only one", "b": "Only two", "c": "Only three", "d": "All the four"})

    def test_dash_prefixed_question_number_found(self):
        qs, _ = vp.parse_pass([(1, "1. Q text"), (1, "(a) x (b) y"), (1, "(c) z (d) w"), (1, "-2. Which one of the following")], 100)
        self.assertIn(2, qs)


class MappingValidationTests(unittest.TestCase):
    IDS = {"T-1", "T-1.1", "T-2"}
    CHUNK = {"questions": [{"qid": "q1", "is_stem": False}]}

    def m(self, **kw):
        base = {"qid": "q1", "primary": "T-1.1", "secondary": [], "dimension": "static", "theme": "t", "confidence": "high",
                "unmatched": False, "unmatched_note": None, "text_issue": None, "reason": "r"}
        base.update(kw)
        return [base]

    def test_valid_record_passes(self):
        self.assertEqual(vm.check(self.CHUNK, self.m(), self.IDS), [])

    def test_unknown_topic_id_rejected(self):
        self.assertTrue(any("unknown topic id" in e for e in vm.check(self.CHUNK, self.m(primary="T-9"), self.IDS)))

    def test_unmatched_needs_note_and_no_primary(self):
        errs = vm.check(self.CHUNK, self.m(primary=None, unmatched=True), self.IDS)
        self.assertTrue(any("unmatched without note" in e for e in errs))
        errs = vm.check(self.CHUNK, self.m(unmatched=True, unmatched_note="n"), self.IDS)
        self.assertTrue(any("unmatched but primary set" in e for e in errs))

    def test_missing_primary_without_unmatched_rejected_unless_stem_theme(self):
        self.assertTrue(vm.check(self.CHUNK, self.m(primary=None), self.IDS))
        self.assertEqual(vm.check(self.CHUNK, self.m(primary=None, theme="stem"), self.IDS), [])

    def test_primary_repeated_in_secondary_rejected(self):
        self.assertTrue(any("repeated" in e for e in vm.check(self.CHUNK, self.m(secondary=["T-1.1"]), self.IDS)))


class WordLimitFlagTests(unittest.TestCase):
    def test_flag_constant_present_in_extractor(self):
        self.assertIn("word_limit_not_read", Path(em.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
