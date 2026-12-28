"""Unit tests for the syllabus tools (run: python -m unittest discover -s scripts/syllabus_tools/tests)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_official as eo  # noqa: E402
from syllabus_lib import build_matrix, parse_topic_file  # noqa: E402

SAMPLE = """## OFF-X-01

### T1-AA-01 · Title one
- Paper: Test · Prelims: High · Mains: Low · Status: Not started
- Static: s
- Current affairs: c
- Concepts: k
- Related: r
- Subtopics:
  - T1-AA-01.1 · Sub — m1; m2 ; m3
  - T1-AA-01.2 · Sub two — only
"""


class ParserTests(unittest.TestCase):
    def _topics(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "01_x.md"
            p.write_text(text, encoding="utf-8")
            return parse_topic_file(p)

    def test_topic_fields_and_micro_split(self):
        t = self._topics(SAMPLE)[0]
        self.assertEqual((t.id, t.clause, t.prelims, t.mains, t.status), ("T1-AA-01", "OFF-X-01", "High", "Low", "Not started"))
        self.assertEqual([len(s.micro) for s in t.subtopics], [3, 1])
        self.assertEqual(t.fields["Related"], "r")

    def test_matrix_flags_unmapped_clause(self):
        off = {"notice": "N", "clauses": [
            {"id": "OFF-X-01", "paper": "p", "kind": "clause", "printed_page": 1, "text": "a"},
            {"id": "OFF-X-02", "paper": "p", "kind": "clause", "printed_page": 1, "text": "b"}]}
        m = build_matrix(off, self._topics(SAMPLE))
        self.assertIn("UNMAPPED", m)
        self.assertIn("INCOMPLETE", m)

    def test_matrix_complete(self):
        off = {"notice": "N", "clauses": [{"id": "OFF-X-01", "paper": "p", "kind": "clause", "printed_page": 1, "text": "a"}]}
        self.assertNotIn("UNMAPPED", build_matrix(off, self._topics(SAMPLE)))


class ExtractorTests(unittest.TestCase):
    def test_join_hyphen_wrap(self):
        self.assertEqual(eo.join(["Indian sub-", "continent"]), "Indian sub-continent")
        self.assertEqual(eo.join(["a", "b"]), "a b")

    def test_bullets_and_footers(self):
        lines = ["x", "\uf0b7 First clause", "continues here", "", "34", "\uf0b7 Second clause"]
        c, _ = eo.parse_bullets(lines, 0, len(lines), "OFF-T", "T", "S", meta_first=False)
        self.assertEqual([x["id"] for x in c], ["OFF-T-00", "OFF-T-01", "OFF-T-02"])
        self.assertEqual(c[1]["text"], "First clause continues here")

    def test_numbered_clause_with_subitems(self):
        lines = ["1.1 Alpha :", "   (a) one", "   (b) two", "2.  Beta", "continued"]
        c = eo.parse_numbered(lines, 0, len(lines), "OFF-N", "P", "S")
        self.assertEqual([x["id"] for x in c], ["OFF-N-1.1", "OFF-N-2"])
        self.assertEqual(c[0]["text"].split("\n"), ["1.1 Alpha :", "(a) one", "(b) two"])


if __name__ == "__main__":
    unittest.main()
