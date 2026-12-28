import unittest

from signpost import triage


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
