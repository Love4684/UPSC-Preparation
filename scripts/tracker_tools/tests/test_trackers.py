import datetime as dt
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import tracker_lib as T  # noqa: E402
import build_trackers as B  # noqa: E402

ROWS = [
    {"id": "A-1", "title": "a", "topic_id": "A", "topic": "A", "paper": "p", "file": "01_Prelims_GS_Paper_I.md", "group": "Prelims GS-I", "study_unit": True, "micro": 0},
    {"id": "EX-1", "title": "rule", "topic_id": "EX-1", "topic": "r", "paper": "p", "file": "00_Exam_Scheme_Reference.md", "group": None, "study_unit": False, "micro": 0},
]


def chap(tmp, status="ai_draft", ids=("A-1",), text="AI-drafted\n", cid="C1"):
    f = Path(tmp) / "c.md"
    f.write_text(text, encoding="utf-8")
    return {"chapters": [{"chapter_id": cid, "file": "c.md", "subtopic_ids": list(ids), "status": status}]}


def entry(**kw):
    e = {"subtopic_id": "A-1", "track": "notes_learner_reviewed", "date": "2027-01-01", "evidence": "log.md#1"}
    e.update(kw)
    return e


class DeriveStatus(unittest.TestCase):
    def st(self, chs, prog, pyq=None):
        return T.derive_status(ROWS[0], chs, prog, pyq or {})[0]

    def test_not_started(self):
        self.assertEqual(self.st([], {}), "Not Started")

    def test_file_existence_alone_is_only_ai_draft(self):
        self.assertEqual(self.st([{"status": "ai_draft"}], {}), "AI Draft Completed")

    def test_learner_review_needs_entry(self):
        self.assertEqual(self.st([{"status": "ai_draft"}], {"notes_learner_reviewed": entry()}), "Learner Reviewed")

    def test_review_with_pyqs_is_verification_pending(self):
        s = self.st([{"status": "ai_draft"}], {"notes_learner_reviewed": entry()}, {"primary": 3, "secondary": 0})
        self.assertEqual(s, "PYQ Verification Pending")

    def test_practice_without_revision_is_revision_pending(self):
        prog = {"notes_learner_reviewed": entry(), "prelims_practice": entry(track="prelims_practice")}
        self.assertEqual(self.st([{"status": "ai_draft"}], prog), "Revision Pending")

    def test_completed_needs_everything(self):
        prog = {k: entry(track=k) for k in ("notes_learner_reviewed", "pyq_verification", "prelims_practice", "revision_done")}
        self.assertEqual(self.st([{"status": "ai_draft"}], prog), "Completed and Verified")
        del prog["pyq_verification"]
        self.assertNotEqual(self.st([{"status": "ai_draft"}], prog), "Completed and Verified")

    def test_precedence_list_has_all_required_statuses(self):
        for s in ("Not Started", "Learning", "Notes in Progress", "AI Draft Completed", "Learner Reviewed",
                  "PYQ Verification Pending", "PYQ Verified", "Practice Completed", "Revision Pending", "Completed and Verified"):
            self.assertIn(s, T.STATUSES)


class Validate(unittest.TestCase):
    def errs(self, ch, prog, repo):
        return [m for s, m in T.validate(ROWS, ch, {"entries": prog}, Path(repo)) if s == "ERROR"]

    def test_clean(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.errs(chap(d), [], d), [])

    def test_unknown_subtopic(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("unknown subtopic" in e for e in self.errs(chap(d, ids=("Z-9",)), [], d)))

    def test_exam_rule_topic_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("not a study unit" in e for e in self.errs(chap(d, ids=("EX-1",)), [], d)))

    def test_missing_file_and_duplicate_id(self):
        with tempfile.TemporaryDirectory() as d:
            ch = chap(d)
            ch["chapters"].append(dict(ch["chapters"][0], file="nope.md"))
            e = self.errs(ch, [], d)
            self.assertTrue(any("duplicate chapter_id" in x for x in e))
            self.assertTrue(any("file missing" in x for x in e))

    def test_registry_cannot_claim_learner_status(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("not allowed in registry" in e for e in self.errs(chap(d, status="learner_reviewed"), [], d)))

    def test_ai_draft_needs_label(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("AI-drafted label" in e for e in self.errs(chap(d, text="plain"), [], d)))

    def test_progress_needs_evidence_and_date(self):
        with tempfile.TemporaryDirectory() as d:
            e = self.errs(chap(d), [entry(evidence="")], d)
            self.assertTrue(any("no evidence" in x for x in e))
            e = self.errs(chap(d), [entry(date="not-a-date")], d)
            self.assertTrue(any("bad or missing date" in x for x in e))

    def test_future_date_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fut = (dt.date.today() + dt.timedelta(days=3)).isoformat()
            self.assertTrue(any("future" in x for x in self.errs(chap(d), [entry(date=fut)], d)))

    def test_review_without_chapter_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(any("no chapter exists" in x for x in self.errs({"chapters": []}, [entry()], d)))

    def test_pyq_verification_needs_qids(self):
        with tempfile.TemporaryDirectory() as d:
            e = self.errs(chap(d), [entry(track="pyq_verification")], d)
            self.assertTrue(any("needs the verified qids" in x for x in e))

    def test_bad_revision_day(self):
        with tempfile.TemporaryDirectory() as d:
            e = self.errs(chap(d), [entry(track="revision_done", revision_day=5)], d)
            self.assertTrue(any("revision_day" in x for x in e))


class Revision(unittest.TestCase):
    def test_days_and_overdue(self):
        prog = {"entries": [entry(date="2027-01-01"), entry(track="revision_done", revision_day=1, date="2027-01-02")]}
        s = T.revision_schedule(prog, today=dt.date(2027, 1, 10))
        self.assertEqual([r["day"] for r in s], [1, 3, 7, 21, 60])
        self.assertEqual(s[0]["due"], "2027-01-02")
        self.assertTrue(s[0]["done"] and not s[0]["overdue"])
        self.assertTrue(s[1]["overdue"] and s[2]["overdue"])
        self.assertFalse(s[3]["overdue"])

    def test_no_review_no_schedule(self):
        self.assertEqual(T.revision_schedule({"entries": []}), [])


class RealRepo(unittest.TestCase):
    def test_index_has_670_subtopics_and_exam_rules_excluded(self):
        rows = T.subtopic_rows()
        self.assertEqual(len(rows), 670)
        self.assertTrue(all(not r["study_unit"] for r in rows if r["topic_id"].startswith("EX-")))
        self.assertGreater(sum(r["study_unit"] for r in rows), 600)

    def test_real_registry_and_progress_validate(self):
        errs = [m for s, m in T.validate() if s == "ERROR"]
        self.assertEqual(errs, [])

    def test_pyq_counts_never_claim_human_verification(self):
        self.assertEqual(sum(v["human_verified"] for v in T.pyq_counts().values()), 0)

    def test_no_fabricated_progress(self):
        # Human progress is recorded only by the learner with evidence; the committed file may not pre-fill completion.
        for e in T.load_json(T.PROGRESS, {"entries": []})["entries"]:
            self.assertTrue(e.get("evidence"))

    def test_generated_trackers_are_current(self):
        files = B.build()
        for name, text in files.items():
            p = B.OUT / name
            self.assertTrue(p.exists(), name)
            self.assertEqual(p.read_text(encoding="utf-8"), text, f"{name} is stale; run build_trackers.py")

    def test_master_tracker_counts_match_index(self):
        rows, ch, prog, pyq = B.state()
        n, by_group, tracks = T.summarize(rows, ch, prog, pyq)
        self.assertEqual(sum(c["_total"] for c in by_group.values()), n)
        self.assertEqual(tracks["notes_created"], len(ch))
        text = (B.OUT / "MASTER_TRACKER.md").read_text(encoding="utf-8")
        self.assertIn(f"({n} study subtopics", text)

    def test_cli_check_exit_code(self):
        r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "build_trackers.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
