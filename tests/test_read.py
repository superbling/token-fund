import json
import pathlib
import tempfile
import unittest

from signpost import read
from signpost.agents import Run


class Reader:
    name, model = "Codex", "gpt-6.3-astra"

    def __init__(self, *turns):
        self.turns = list(turns)

    def run(self, folder, prompt, told=None):
        self.turns.pop(0)(pathlib.Path(folder))
        return Run(100, "", False)


class Asking(unittest.TestCase):
    entries = [{"url": "u/1"}, {"url": "u/2"}]

    def ask(self, *turns):
        with tempfile.TemporaryDirectory() as folder:
            self.folder = pathlib.Path(folder).resolve()
            result = read.ask(Reader(*turns), "triage.md", self.entries, self.folder, "url", lambda answer: [] if answer.get("ok") else ["not ok"])
            self.told = (self.folder / "WRONG.md").read_text() if (self.folder / "WRONG.md").exists() else ""
        return result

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


if __name__ == "__main__":
    unittest.main()
