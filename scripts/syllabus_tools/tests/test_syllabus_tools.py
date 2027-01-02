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


class CompareNoticesTests(unittest.TestCase):
    def setUp(self):
        import compare_notices  # noqa: F401  (scripts/syllabus_tools is on sys.path for this suite)

    def doc(self, *clauses, notice="N"):
        return {"notice": notice, "clauses": [{"id": i, "paper": "P", "text": t} for i, t in clauses]}

    def test_identical_documents_have_no_differences(self):
        import compare_notices as cn
        a = self.doc(("A", "Indian  Polity\n and Governance"), ("B", "History"))
        b = self.doc(("A", "Indian Polity and Governance"), ("B", "History"))
        r = cn.compare(a, b)
        self.assertEqual((r["added"], r["removed"], r["changed"]), ([], [], []))

    def test_added_removed_and_changed_clauses(self):
        import compare_notices as cn
        old = self.doc(("A", "Indian Polity"), ("B", "History of India"), ("C", "Geography"))
        new = self.doc(("A", "Indian Polity and Governance"), ("C", "Geography"), ("D", "Ethics"))
        r = cn.compare(old, new)
        self.assertEqual([x["id"] for x in r["added"]], ["D"])
        self.assertEqual([x["id"] for x in r["removed"]], ["B"])
        self.assertEqual([x["id"] for x in r["changed"]], ["A"])
        self.assertIn("Governance", cn.render(r))

    def test_cli_exit_codes(self):
        import compare_notices as cn
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            same, other, bad = Path(d, "a.json"), Path(d, "b.json"), Path(d, "bad.json")
            same.write_text(json.dumps(self.doc(("A", "x"))), encoding="utf-8")
            other.write_text(json.dumps(self.doc(("A", "y"))), encoding="utf-8")
            bad.write_text("{}", encoding="utf-8")
            self.assertEqual(cn.main([str(same), str(same), "--out", str(Path(d, "r.md"))]), 0)
            self.assertEqual(cn.main([str(same), str(other), "--out", str(Path(d, "r.md"))]), 1)
            self.assertEqual(cn.main([str(same), str(bad)]), 2)
            self.assertEqual(cn.main([str(same), str(Path(d, "missing.json"))]), 2)

    def test_duplicate_ids_rejected(self):
        import compare_notices as cn
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "dup.json")
            p.write_text(json.dumps(self.doc(("A", "x"), ("A", "y"))), encoding="utf-8")
            with self.assertRaises(ValueError):
                cn.load(p)

    def test_committed_official_file_compares_equal_to_itself(self):
        import compare_notices as cn
        from pathlib import Path
        f = Path(__file__).resolve().parents[3] / "Syllabus/Official_Syllabus/official_clauses.json"
        d = cn.load(f)
        self.assertEqual(cn.compare(d, d)["changed"], [])
