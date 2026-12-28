import json
import os
import pathlib
import tempfile
import time
import unittest

from signpost import read
from signpost.agents import Run


class Reader:
    name, model = "Codex", "gpt-6.3-astra"

    def __init__(self, *turns, week=0, cut=False):
        self.turns, self.week, self.cut = list(turns), week, cut

    def run(self, folder, prompt, told=None):
        self.turns.pop(0)(pathlib.Path(folder))
        told({"week": {"used": self.week, "until": time.time() + 3600}})
        return Run(100, "", self.cut)


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Asking(unittest.TestCase):
    entries = [{"url": "u/1"}, {"url": "u/2"}]

    def ask(self, *turns, times=1, **plan):
        self.sitting = read.Sitting(Reader(*turns, **plan))
        with tempfile.TemporaryDirectory() as folder:
            self.folder = pathlib.Path(folder).resolve()
            for _ in range(times):
                answers, faults = read.ask(self.sitting, "triage.md", self.entries, self.folder, "url", lambda answer: [] if answer.get("ok") else ["not ok"])
            self.told = (self.folder / "WRONG.md").read_text() if (self.folder / "WRONG.md").exists() else ""
        return answers, self.sitting.used, faults

    def writes(self, *answers):
        return lambda folder: (folder / "answers.json").write_text(json.dumps(list(answers)))

    def test_right_the_first_time(self):
        answers, tokens, faults = self.ask(self.writes({"url": "u/1", "ok": 1}, {"url": "u/2", "ok": 1}))
        self.assertEqual((len(answers), tokens, faults), (2, 100, []))

    def test_what_is_wrong_or_missing_is_given_back_once(self):
        answers, tokens, faults = self.ask(self.writes({"url": "u/1"}), self.writes({"url": "u/1", "ok": 1}, {"url": "u/2", "ok": 1}))
        self.assertEqual((len(answers), tokens, faults), (2, 200, []))
        self.assertIn("u/2: no answer", self.told)
        self.assertIn("u/1: not ok", self.told)

    def test_only_good_answers_to_what_was_asked_are_kept(self):
        turn = self.writes({"url": "u/1", "ok": 1}, {"url": "u/2"}, {"url": "u/9", "ok": 1}, "noise")
        answers, _, faults = self.ask(turn, turn)
        self.assertEqual([answer["url"] for answer in answers], ["u/1"])
        self.assertEqual(len(faults), 1)

    def test_no_answer_at_all(self):
        self.assertEqual(self.ask(lambda folder: None, lambda folder: (folder / "answers.json").write_text("not json"))[0], [])

    def test_what_is_left_of_the_plan_stays_with_its_owner(self):
        good = self.writes({"url": "u/1", "ok": 1}, {"url": "u/2", "ok": 1})
        self.assertEqual(len(self.ask(good, good, times=2, week=79)[0]), 2)
        with self.assertRaisesRegex(read.Enough, "80% of the week"):
            self.ask(good, good, times=2, week=80)
        self.assertEqual((self.sitting.used, len(self.sitting.who.turns)), (100, 1))

    def test_a_reader_that_was_cut_short_is_not_asked_again(self):
        nothing = lambda folder: None
        with self.assertRaises(read.Enough):
            self.ask(nothing, nothing, cut=True)
        self.assertEqual((self.sitting.used, len(self.sitting.who.turns)), (100, 1))


if __name__ == "__main__":
    unittest.main()
