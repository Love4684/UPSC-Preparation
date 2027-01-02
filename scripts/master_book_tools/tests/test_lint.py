import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import lint_chapter as L  # noqa: E402
import build_index as BI  # noqa: E402

REPO = L.REPO


def make_chapter(tmp, tpl="core", drop=None, extra_body="", **fm_over):
    heads = L.TEMPLATES[tpl]
    fm = {"chapter_id": "X-S1", "title": "t", "template": tpl, "subtopic_ids": "[A-1]", "slice": "whole",
          "syllabus_clause": "OFF-1", "paper": "p", "status": "ai_draft", "learner_reviewed": "false",
          "last_verified": "2027-01-02", "verification_summary": "none"}
    fm.update(fm_over)
    front = "---\n" + "\n".join(f"{k}: {v}" for k, v in fm.items()) + "\n---\n"
    body = "> **AI-drafted chapter.**\nfact V0\n" + extra_body + "\n"
    for i, h in enumerate(heads, 1):
        if h == drop:
            continue
        body += f"## {i}. {h}\ntext\n"
    p = Path(tmp) / "c.md"
    p.write_text(front + body, encoding="utf-8")
    return p


class Lint(unittest.TestCase):
    def run_lint(self, p, qids=("2021-P-GS1-Q091",)):
        return L.lint(p, study_ids={"A-1"}, qids=set(qids), registered=None)

    def test_clean_core_and_anthropology(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for tpl in ("core", "anthropology"):
                self.assertEqual(self.run_lint(make_chapter(d, tpl)), [], tpl)

    def test_missing_heading_detected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(self.run_lint(make_chapter(d, drop="Active recall")))

    def test_unknown_subtopic(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = self.run_lint(make_chapter(d, subtopic_ids="[Z-9]"))
            self.assertTrue(any("not a study subtopic" in x for x in f))

    def test_learner_review_flag_not_allowed_in_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = self.run_lint(make_chapter(d, learner_reviewed="true"))
            self.assertTrue(any("learner_reviewed" in x for x in f))

    def test_status_cannot_exceed_ai_draft(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = self.run_lint(make_chapter(d, status="verified"))
            self.assertTrue(any("status must be" in x for x in f))

    def test_unknown_qid_and_answer_key_claims(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = self.run_lint(make_chapter(d, extra_body="2020-P-GS1-Q999 is in the official answer key"))
            self.assertTrue(any("not found in the mapping" in x for x in f))
            self.assertTrue(any("unnegated claim" in x for x in f))

    def test_negated_statements_allowed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = self.run_lint(make_chapter(d, extra_body="This is not an UPSC answer key and not human-verified."))
            self.assertEqual(f, [])

    def test_missing_banner_and_fact_marks(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = make_chapter(d)
            p.write_text(p.read_text(encoding="utf-8").replace("AI-drafted chapter", "chapter").replace("V0", "v"), encoding="utf-8")
            f = self.run_lint(p)
            self.assertTrue(any("banner" in x for x in f))
            self.assertTrue(any("V0/V1" in x for x in f))


class RealRepo(unittest.TestCase):
    def test_registered_chapters_pass_lint(self):
        reg = json.loads((REPO / "Master_Book" / "chapters.json").read_text(encoding="utf-8"))
        registered = {c["file"] for c in reg["chapters"]}
        for c in reg["chapters"]:
            self.assertEqual(L.lint(REPO / c["file"], registered=registered), [], c["chapter_id"])

    def test_every_chapter_file_is_registered(self):
        reg = json.loads((REPO / "Master_Book" / "chapters.json").read_text(encoding="utf-8"))
        registered = {c["file"] for c in reg["chapters"]}
        on_disk = {p.relative_to(REPO).as_posix() for p in (REPO / "Master_Book").rglob("*.md")
                   if L.parse_front_matter(p.read_text(encoding="utf-8"))[0] and "templates" not in p.parts}
        self.assertEqual(on_disk - registered, set())

    def test_every_topic_maps_to_one_folder(self):
        files, orphan = BI.build()
        self.assertEqual(orphan, [])
        self.assertIn("INDEX.md", files)

    def test_generated_index_is_current(self):
        files, _ = BI.build()
        for rel, text in files.items():
            p = BI.MB / rel
            self.assertTrue(p.exists(), rel)
            self.assertEqual(p.read_text(encoding="utf-8"), text, f"{rel} is stale; run build_index.py")

    def test_required_structure_exists(self):
        need = ["00_Study_Guide", "01_Prelims_GS1/Polity", "01_Prelims_GS1/History", "01_Prelims_GS1/Geography",
                "01_Prelims_GS1/Economy", "01_Prelims_GS1/Environment", "01_Prelims_GS1/Science_Technology",
                "01_Prelims_GS1/Current_Affairs", "02_Prelims_CSAT/Mathematics", "02_Prelims_CSAT/Reasoning",
                "02_Prelims_CSAT/Comprehension", "03_Mains_GS1", "04_Mains_GS2", "05_Mains_GS3", "06_Mains_GS4",
                "07_Anthropology/Paper_1", "07_Anthropology/Paper_2", "07_Anthropology/Thinkers",
                "07_Anthropology/Diagrams", "07_Anthropology/Case_Studies", "08_Essay", "09_Hindi_Qualifying",
                "10_English_Qualifying", "11_Current_Affairs", "12_Answer_Writing", "13_Revision_Notes"]
        for n in need:
            self.assertTrue((REPO / "Master_Book" / n).is_dir(), n)
            self.assertTrue((REPO / "Master_Book" / n / "README.md").is_file(), n + "/README.md")
        for n in ("How_To_Use_Master_Book.md", "UPSC_2027_Roadmap.md", "Revision_Method.md"):
            self.assertTrue((REPO / "Master_Book" / "00_Study_Guide" / n).is_file(), n)

    def test_no_empty_markdown_files(self):
        for p in (REPO / "Master_Book").rglob("*.md"):
            self.assertGreater(len(p.read_text(encoding="utf-8").strip()), 80, str(p))


if __name__ == "__main__":
    unittest.main()
