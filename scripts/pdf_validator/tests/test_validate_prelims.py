import os, subprocess, sys, tempfile, unittest, json

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "validate_prelims.py")
sys.path.insert(0, os.path.dirname(HERE))
import validate_prelims as v  # noqa: E402


def lines(text, page=1):
    return [(page, l) for l in text.splitlines()]


TOPICS = ["monsoon winds", "Mughal revenue", "Fundamental Rights", "repo rate", "Ramsar wetlands",
          "gravitational waves", "Quit India", "Finance Commission", "tiger reserves", "Dravidian temples"]
Q = lambda n, extra="": (f"{n}. Which of the following statements about {TOPICS[(n - 1) % 10]} is correct ?\n{extra}"
                         "(a) first option\n(b) second option\n(c) third option\n(d) fourth option\n")


class ParseTests(unittest.TestCase):
    def test_clean_sequence(self):
        qs, jumps = v.parse_pass(lines(Q(1) + Q(2) + Q(3)), 3)
        self.assertEqual(sorted(qs), [1, 2, 3]); self.assertEqual(jumps, [])
        self.assertEqual(sorted(qs[2]["options"]), list("abcd"))

    def test_statements_are_not_questions(self):
        # Q1 has statements 1-3 before options; Q2 has statements too.
        s = Q(1, "1. alpha claim\n2. beta claim\n3. gamma claim\nSelect the code:\n") + Q(2, "1. x\n2. y\n")
        qs, _ = v.parse_pass(lines(s), 2)
        self.assertEqual(sorted(qs), [1, 2])
        self.assertIn("beta claim", " ".join(qs[1]["text"]))

    def test_missing_question_detected(self):
        qs, jumps = v.parse_pass(lines(Q(1) + Q(3) + Q(4)), 4)
        self.assertEqual(sorted(qs), [1, 3, 4]); self.assertEqual(jumps, [2])

    def test_ocr_confusable_digits(self):
        s = Q(1).replace("1.", "l.", 1) + Q(2)
        qs, _ = v.parse_pass(lines(s), 2)
        self.assertEqual(sorted(qs), [1, 2])

    def test_wrapped_option_stays_with_option(self):
        s = ("1. Which of the following temples is correct ?\n(a) first\n(b) second\n(c) The depiction of Shiva on\nKailasha\n(d) fourth\n")
        qs, _ = v.parse_pass(lines(s), 1)
        self.assertEqual(qs[1]["options"]["c"], "The depiction of Shiva on Kailasha")
        self.assertNotIn("Kailasha", " ".join(qs[1]["text"]))

    def test_numbers_beyond_expected_ignored(self):
        qs, _ = v.parse_pass(lines(Q(1) + "150. stray line\n"), 100)
        self.assertEqual(sorted(qs), [1])

    def test_stray_number_in_text_does_not_derail(self):
        s = Q(1) + "5. page footer\n" + Q(2)
        qs, jumps = v.parse_pass(lines(s), 2)
        self.assertIn(2, qs)


class CliTests(unittest.TestCase):
    def run_cli(self, files, expected):
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                open(os.path.join(d, name), "w", encoding="utf-8").write(text)
            r = subprocess.run([sys.executable, SCRIPT, d, "--expected", str(expected)], capture_output=True, text=True)
            rep = json.load(open(os.path.join(d, "validation.json"), encoding="utf-8")) if r.returncode in (0, 1) else None
            return r.returncode, rep

    def test_pass(self):
        rc, rep = self.run_cli({"page_001.psm6.txt": Q(1) + Q(2), "page_001.psm4.txt": Q(1) + Q(2)}, 2)
        self.assertEqual(rc, 0); self.assertTrue(rep["passed"])

    def test_merge_recovers_question_from_other_pass(self):
        rc, rep = self.run_cli({"page_001.psm6.txt": Q(1) + Q(3), "page_001.psm4.txt": Q(1) + Q(2) + Q(3)}, 3)
        self.assertEqual(rc, 0); self.assertEqual(rep["found"], 3)
        kinds = {i["kind"] for i in rep["issues"]}
        self.assertIn("single_pass", kinds)  # Q2 only seen once -> lower confidence, flagged

    def test_fail_on_missing_and_bad_options(self):
        bad = "2. Which of the following is the correct answer for this one ?\n(a) one\n(b) two\n"
        rc, rep = self.run_cli({"page_001.psm6.txt": Q(1) + bad + Q(4)}, 4)
        self.assertEqual(rc, 1)
        kinds = {(i["n"], i["kind"]) for i in rep["issues"]}
        self.assertIn((3, "missing"), kinds); self.assertIn((2, "options"), kinds)

    def test_manual_correction_replaces_and_clears_issue(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "page_001.psm6.txt"), "w", encoding="utf-8").write(Q(1) + Q(3))
            corr = os.path.join(d, "c.json")
            json.dump({"2": {"page": 1, "stem": "Which of the following statements about Mughal revenue is correct ?",
                             "options": {k: "x" for k in "abcd"}}}, open(corr, "w", encoding="utf-8"))
            r = subprocess.run([sys.executable, SCRIPT, d, "--expected", "3", "--corrections", corr],
                               capture_output=True, text=True)
            rep = json.load(open(os.path.join(d, "validation.json"), encoding="utf-8"))
        self.assertEqual(r.returncode, 0); self.assertEqual(rep["manual_corrections"], [2])
        self.assertTrue(rep["questions"][1]["manual"])

    def test_no_input_is_usage_error(self):
        rc, _ = self.run_cli({}, 10)
        self.assertEqual(rc, 2)

    def test_duplicate_text_flagged(self):
        s = Q(1) + Q(2).replace(TOPICS[1], TOPICS[0])
        rc, rep = self.run_cli({"page_001.psm6.txt": s}, 2)
        self.assertIn("duplicate", {i["kind"] for i in rep["issues"]})


if __name__ == "__main__":
    unittest.main()
