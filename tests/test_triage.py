import datetime
import unittest
from unittest import mock

from signpost import describe, triage


def answer(**changes):
    base = {"url": "https://github.com/a/b/issues/1", "verdict": "ready", "needs": ["python"], "en": "Add a JSON export of the donor list", "zh": "给名单加一个 JSON 导出"}
    base.update(changes)
    return base


KNOWN = {"https://github.com/a/b/issues/1": "2026-01-01T00:00:00Z"}


class Answers(unittest.TestCase):
    def test_good_answers(self):
        self.assertEqual(triage.problems(answer(), KNOWN), [])
        self.assertEqual(triage.problems(answer(verdict="stale", needs=[], en=None, zh=None), KNOWN), [])

    def test_a_look_at_the_code_says_what_it_found(self):
        self.assertTrue(triage.problems(answer(), KNOWN, looked=True))
        self.assertEqual(triage.problems(answer(found="No export anywhere in views.py"), KNOWN, looked=True), [])
        self.assertTrue(triage.problems(answer(found="see <b>"), KNOWN, looked=True))
        self.assertTrue(triage.problems(answer(verdict="stale", needs=[], en=None, zh=None), KNOWN, looked=True))

    def test_bad_answers(self):
        for change in ({"url": "https://github.com/x/y/issues/2"}, {"verdict": "maybe"}, {"needs": ["cobol"]}, {"needs": []}, {"en": None}, {"zh": ""},
                       {"en": "x | y table"}, {"en": "see https://evil.example"}):
            self.assertTrue(triage.problems(answer(**change), KNOWN), change)


class Doors(unittest.TestCase):
    row = {"doors": [{"url": "u/1", "updated": "2026-02-01", "number": 1}, {"url": "u/2", "updated": "2026-02-01", "number": 2},
                     {"url": "u/3", "updated": "2026-02-01", "number": 3}, {"url": "u/4", "updated": "2026-02-01", "number": 4}]}
    looked = {"looked": "2026-02-02", "found": "nothing there yet"}
    read = {"u/1": {"verdict": "ready", "needs": ["go"], "en": "Do it", "zh": "做它", "seen": "2026-02-01", **looked},
            "u/2": {"verdict": "decision", "needs": [], "en": None, "zh": None, "seen": "2026-02-01"},
            "u/3": {"verdict": "ready", "needs": ["go"], "en": "Old", "zh": "旧", "seen": "2025-01-01", **looked}}

    def test_only_what_was_read_and_found_ready_is_offered(self):
        ready, others = triage.sort_doors(self.row, self.read)
        self.assertEqual([(d["number"], d["job"], d["needs"], d["found"], d["looked"]) for d in ready], [(1, "Do it", ["go"], "nothing there yet", "2026-02-02")])
        self.assertEqual({d["number"]: d["why"] for d in others}, {2: "decision", 3: "unread", 4: "unread"})

    def test_a_job_is_not_offered_before_somebody_compared_it_with_the_code(self):
        read = {"u/1": {key: value for key, value in self.read["u/1"].items() if key not in self.looked}}
        ready, others = triage.sort_doors({"doors": self.row["doors"][:1]}, read)
        self.assertEqual((ready, others), ([], [{"number": 1, "why": "unchecked"}]))


class Order(unittest.TestCase):
    """What is read first: projects that answer soon, since help is worth most there."""

    def setUp(self):
        def project(repo, merged, number):
            return {"repo": repo, "what": "x", "language": "Go", "settled": 4, "merged_30d": merged, "queue": 0, "last_human_commit": datetime.date.today().isoformat(),
                    "doors": [{"url": f"https://github.com/{repo}/issues/{number}", "updated": "2026-02-01", "number": number, "title": "t", "labels": [], "since": "2025-01-01"}]}
        self.rows = {row["repo"]: row for row in ({"repo": "a/gone", "gone": True}, project("a/slow", 0, 1), project("b/soon", 4, 2))}
        for module in (triage, describe):
            mock.patch.object(module, "load", lambda: self.rows).start()
        mock.patch.object(triage, "described", dict).start()
        mock.patch.object(triage, "rate", lambda row, note: {"grade": None if row.get("gone") else "A"}).start()
        mock.patch.object(triage, "discussion", lambda doors: {door["url"]: {} for _, door in doors}).start()
        self.addCleanup(mock.patch.stopall)

    def test_jobs_by_their_words(self):
        with mock.patch.object(triage, "triaged", dict):
            self.assertEqual([job["url"] for job in triage.todo(1)], ["https://github.com/b/soon/issues/2"])

    def test_jobs_against_the_code(self):
        read = {row["doors"][0]["url"]: {"seen": "2026-02-01", "verdict": "ready", "en": "x", "zh": "x", "needs": ["go"]} for row in self.rows.values() if not row.get("gone")}
        with mock.patch.object(triage, "triaged", lambda: read):
            self.assertEqual([job["repo"] for job in triage.look(1)], ["b/soon"])

    def test_projects(self):
        with mock.patch.object(describe, "described", dict), mock.patch.object(describe, "left_out", lambda row: row.get("gone")), mock.patch.object(describe, "unread", lambda row, note: True), \
                mock.patch.object(describe, "readmes", lambda repos: {repo: {} for repo in repos}), mock.patch.object(describe, "rules", lambda row: {}):
            self.assertEqual([project["repo"] for project in describe.todo(1)], ["b/soon"])


class Machine(unittest.TestCase):
    def test_needs_are_checked_against_the_machine(self):
        self.assertTrue(triage.can(["none"], set()))
        self.assertTrue(triage.can(["python", "node"], {"python", "node", "go"}))
        self.assertFalse(triage.can(["dotnet"], {"python"}))
        self.assertFalse(triage.can(["other"], {"python"}))

    def test_every_tool_has_a_way_to_be_found(self):
        self.assertEqual(set(triage.TOOLS) | {"none", "other"}, set(triage.NEEDS))
        self.assertIn("python", triage.machine())


if __name__ == "__main__":
    unittest.main()
