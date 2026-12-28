import os
import subprocess
import sys
import unittest

from signpost import ROOT, pick

ENTRY = {
    "repo": "a/b", "grade": "AA", "what": "Reads scans", "worth_points": [["nobody from outside came in a year", 3], ["public good not established", 0]],
    "room_points": [["0 waiting for review", 4]], "guide": None, "ai": "none", "invites_agents": False, "agents_guide": False,
}
DOOR = {"number": 7, "title": "Export", "url": "https://github.com/a/b/issues/7", "since": "2022-07-05", "job": "Add an export", "needs": ["python"],
        "found": "views.py has no export", "looked": "2026-12-27"}


class Show(unittest.TestCase):
    def test_a_donor_sees_what_to_do_and_where_to_read(self):
        shown = pick.show(ENTRY, {"doors": [DOOR]})
        for words in ("https://github.com/a/b", "grade AA", "Add an export", "needs python", "gh api repos/a/b/issues/7/comments --paginate", "says nothing about help made with AI", "in the code on 2026-12-27: views.py has no export",
                      "nobody from outside came in a year"):
            self.assertIn(words, shown)
        self.assertNotIn("not established", shown)

    def test_words_a_console_does_not_know_do_not_end_the_draw(self):
        for console in ("cp1252", "cp936"):
            done = subprocess.run([sys.executable, "-c", "from signpost import pick; pick.plain(); print('caf\u00e9 \u2192 \u0939 done')"], cwd=ROOT, capture_output=True,
                                  env={**os.environ, "PYTHONIOENCODING": console, "PYTHONUTF8": "0"})
            self.assertEqual((done.returncode, done.stdout.rstrip()[-4:]), (0, b"done"), done.stderr.decode("ascii", "replace"))

    def test_rules_about_ai_are_pointed_out(self):
        self.assertIn("Write the text yourself", pick.show({**ENTRY, "ai": "rules", "ai_rule": "Write the text yourself"}, {"doors": [DOOR]}))
        self.assertIn("its AGENTS.md says how to work", pick.show({**ENTRY, "agents_guide": True}, {"doors": [DOOR]}))
        self.assertIn("AGENTS-CONTRIBUTING.md", pick.show({**ENTRY, "invites_agents": True}, {"doors": [DOOR]}))


if __name__ == "__main__":
    unittest.main()
