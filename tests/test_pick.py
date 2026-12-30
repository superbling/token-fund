import collections
import contextlib
import io
import json
import pathlib
import random
import tempfile
import unittest
from unittest import mock

from signpost import pick, terms
from signpost.github import GitHubError, RateLimited


def entry(repo, grade, way="raised-hand", **more):
    return {"repo": repo, "grade": grade, "ways": [way], "language": "Python", "field": None,
            "doors": [{"number": 1, "title": "t", "url": f"https://github.com/{repo}/issues/1", "needs": ["python"]}], **more}


class Weights(unittest.TestCase):
    def test_a_higher_grade_is_pointed_at_more_often(self):
        listed = [entry("a/top", "AAA"), entry("b/low", "B")]
        rng = random.Random(1)
        first = collections.Counter(next(pick.draw(listed, rng))["repo"] for _ in range(4000))
        self.assertAlmostEqual(first["a/top"] / first["b/low"], 8, delta=1.6)

    def test_one_that_answers_soon_is_pointed_at_four_times_as_often(self):
        listed, rng = [entry("a/soon", "A", answers_soon=True), entry("b/late", "A", answers_soon=False)], random.Random(4)
        first = collections.Counter(next(pick.draw(listed, rng))["repo"] for _ in range(4000))
        self.assertAlmostEqual(first["a/soon"] / first["b/late"], 4, delta=0.6)

    def test_every_project_is_drawn_once_before_the_list_runs_out(self):
        listed = [entry(f"x/{n}", "A") for n in range(20)]
        drawn = [e["repo"] for e in pick.draw(listed, random.Random(2))]
        self.assertEqual(sorted(drawn), sorted(e["repo"] for e in listed))


class Filters(unittest.TestCase):
    listed = [entry("a/a", "AA"), entry("b/b", "A", way="public-good", field="health", language="Go"), entry("c/c", "B", doors=[]),
              entry("d/d", "AAA", doors=[{"number": 1, "needs": ["dotnet"]}, {"number": 2, "needs": ["none"]}, {"number": 3, "needs": ["python", "docker"]}])]

    def names(self, tools=("python",), **wanted):
        return [e["repo"] for e in pick.choose(self.listed, set(tools), **wanted)]

    def test_no_wish_gives_everything_this_computer_can_do(self):
        self.assertEqual(self.names(), ["a/a", "b/b", "d/d"])

    def test_wishes(self):
        self.assertEqual(self.names(way="public-good"), ["b/b"])
        self.assertEqual(self.names(field="health"), ["b/b"])
        self.assertEqual(self.names(language="python", repo="a/a"), ["a/a"])
        self.assertEqual(self.names(repo="B/b"), ["b/b"])

    def test_jobs_this_computer_has_no_tools_for_are_left_out(self):
        jobs = lambda *tools: [d["number"] for d in pick.choose(self.listed, set(tools), repo="d/d")[0]["doors"]]
        self.assertEqual(jobs("python"), [2])
        self.assertEqual(jobs("python", "docker"), [2, 3])
        self.assertEqual(self.names(tools=()), ["d/d"])


class Terms(unittest.TestCase):
    """What a project's owner asks of donors in .github/token-fund.yml."""

    def test_the_file(self):
        self.assertEqual(terms.read("welcome: yes\nat once: 3  # three\nmodel: flagship\ndonor: yellow\n"), {"welcome": True, "at_once": 3, "model": "flagship", "donor": "yellow"})
        self.assertEqual(terms.read(""), {"welcome": True, "at_once": None, "model": "any", "donor": "start"})
        self.assertIsNone(terms.read(None))

    def test_what_nobody_can_make_sense_of_counts_as_the_strictest(self):
        self.assertEqual(terms.read("Model: the best\nat-once: many\ndonor: gold\nwelcome: perhaps"), {"welcome": False, "at_once": 1, "model": "flagship", "donor": "blue"})

    def fits(self, asked, **donor):
        return bool(pick.choose([entry("a/a", "AA", terms=terms.read(asked))], {"python"}, **donor))

    def test_the_model(self):
        for model, fits in (("claude-opus-5-5", True), ("gpt-6.3-astra", True), ("gemini-4-neon", True), ("gemini-4-carbon", True), ("gemini-4-hydrogen", False), ("claude-sonnet-5-5", False), ("gpt-6-luna", False), (None, False)):
            self.assertEqual(self.fits("model: flagship", model=model), fits, model)
        self.assertTrue(self.fits("model: middle", model="claude-sonnet-5-5"))
        self.assertTrue(self.fits("model: any"))

    def test_the_donors_mark(self):
        self.assertFalse(self.fits("donor: yellow", mark="start"))
        self.assertTrue(self.fits("donor: yellow", mark="red"))

    def test_a_project_that_said_what_it_wants_is_drawn_twice_as_often(self):
        listed, rng = [entry("a/a", "A", terms=terms.read("")), entry("b/b", "A")], random.Random(3)
        first = collections.Counter(next(pick.draw(listed, rng))["repo"] for _ in range(4000))
        self.assertAlmostEqual(first["a/a"] / first["b/b"], 2, delta=0.3)

    def test_its_own_number_goes_before_ours(self):
        check = lambda asked, already: pick.still_open(entry("a/a", "A", terms=terms.read(asked)), "me", lambda repo: [1], lambda repo: ["x"] * already)
        self.assertIn("doors", check("at once: 3", 2))
        self.assertIn("skip", check("at once: 3", 3))


class LiveCheck(unittest.TestCase):
    def check(self, doors=(1,), open_changes=(), me="donor", grade="AA"):
        return pick.still_open(entry("a/a", grade), me, lambda repo: list(doors), lambda repo: list(open_changes))

    def test_goes_ahead_when_the_door_is_open(self):
        self.assertEqual([d["number"] for d in self.check()["doors"]], [1])

    def test_skips_when_someone_took_the_issue(self):
        self.assertIn("taken or closed", self.check(doors=())["skip"])

    def test_skips_when_the_owner_has_enough_to_review(self):
        self.assertIn("2 donated changes", self.check(open_changes=("x", "y"))["skip"])

    def test_one_open_change_per_donor_and_project(self):
        self.assertIn("yours", self.check(open_changes=("Donor",), grade="AAA")["skip"])


class WithoutASignIn(unittest.TestCase):
    """Somebody new sees the work first and signs in only to send it. GitHub then answers few questions, about public things."""

    def free(self, *events, **issue):
        def rest(path, **params):
            return list(events) if path.endswith("/timeline") else {"state": "open", "assignees": [], **issue}
        with mock.patch.object(pick, "rest", rest):
            return pick.doors_unsigned("a/a", [1])

    def named(self, state="open", merged=None, repo="a/a", pull=True):
        return {"event": "cross-referenced", "source": {"issue": {"state": state, "repository": {"full_name": repo}, **({"pull_request": {"merged_at": merged}} if pull else {})}}}

    def test_whether_a_job_is_still_nobodys(self):
        self.assertEqual(self.free(), [1])
        self.assertEqual(self.free(state="closed"), [])
        self.assertEqual(self.free(assignees=[{"login": "x"}]), [])
        self.assertEqual(self.free(self.named()), [])
        self.assertEqual(self.free(self.named(state="closed", merged="2026-12-01T00:00:00Z")), [])
        for harmless in (self.named(state="closed"), self.named(pull=False), self.named(repo="b/b"), {"event": "labeled"},
                         {"event": "referenced", "commit_id": "c", "commit_url": "https://api.github.com/repos/b/b/commits/c"}):
            self.assertEqual(self.free(harmless), [1], harmless)
        self.assertEqual(self.free({"event": "referenced", "commit_id": "c", "commit_url": "https://api.github.com/repos/a/a/commits/c"}), [])

    def test_nobody_is_asked_who_they_are(self):
        found = pick.still_open(entry("a/a", "A"), None, lambda repo: [1], lambda repo: ["x"] * 0)
        self.assertEqual([door["number"] for door in found["doors"]], [1])


class Drawing(unittest.TestCase):
    """The whole command, with GitHub played by a function."""

    def setUp(self):
        self.asked_for = []

    def run_pick(self, answers, *wishes, today=None, signed_in=True):
        listed = [entry(f"o/{n}", "A", what="w", worth_points=[], room_points=[], guide=None, ai="none", invites_agents=False, agents_guide=False) for n in range(len(answers))]
        for e in listed:
            e["doors"][0].update(job="Do it", since="2023-01-01", found="Not there yet", looked="2026-12-27")
        asked = iter(answers)

        def doors(repo):
            answer = next(asked)
            if isinstance(answer, Exception):
                raise answer
            return answer

        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pick, "DATA", pathlib.Path(folder)), mock.patch.object(pick, "doors_now", doors), \
                mock.patch.object(pick, "signed_in", lambda: signed_in), mock.patch.object(pick, "doors_unsigned", lambda repo, numbers: doors(repo)), \
                mock.patch.object(pick, "donated_now", lambda repo: []), mock.patch.object(pick, "rest", lambda path: {"login": "me"}), \
                mock.patch.object(pick, "fetch_text", lambda url: self.asked_for.append(url) or json.dumps({"projects": today})), \
                mock.patch.object(pick, "machine", lambda: {"python"}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            (pathlib.Path(folder) / "signpost.json").write_text(json.dumps({"projects": listed}))
            kept = (pathlib.Path(folder) / "signpost.json").read_bytes()
            try:
                pick.main(list(wishes))
            except SystemExit as stop:
                return out.getvalue(), err.getvalue() + str(stop.code)
            self.assertEqual((pathlib.Path(folder) / "signpost.json").read_bytes(), kept)
        return out.getvalue(), err.getvalue()

    def test_a_project_github_will_not_answer_for_is_skipped(self):
        shown, said = self.run_pick([RateLimited("used up"), [], [1]])
        self.assertIn("Do it", shown)
        self.assertIn("GitHub gave no answer", said)
        self.assertIn("taken or closed", said)

    def test_a_draw_without_a_sign_in(self):
        shown, said = self.run_pick([[], [1]], signed_in=False)
        self.assertIn("curl -s https://api.github.com/repos/o/", shown)
        self.assertNotIn("gh api", shown)
        self.assertIn("needed only to send", said)

    def test_a_draw_when_github_will_not_say(self):
        shown, _ = self.run_pick([GitHubError("403 rate limit")], signed_in=False)
        self.assertIn("Do it", shown)
        self.assertIn("could not be asked", shown)

    def test_no_answer_at_all_is_said_plainly(self):
        shown, said = self.run_pick([RateLimited("used up")] * 3)
        self.assertEqual(shown, "")
        self.assertIn("answered for none of the 3 projects", said)

    def test_fresh_draws_from_the_list_on_github_and_leaves_the_folder_alone(self):
        new = {**entry("new/one", "A", what="w", worth_points=[], room_points=[], guide=None, ai="none", invites_agents=False, agents_guide=False)}
        new["doors"][0].update(job="Do the new one", since="2023-01-01", found="Not there yet", looked="2026-12-27")
        shown, _ = self.run_pick([[1]], "--fresh", today=[new])
        self.assertIn("Do the new one", shown)
        self.assertEqual(len(self.asked_for), 1)
        self.assertTrue(self.asked_for[0].endswith("/main/data/signpost.json"))

    def test_without_fresh_nothing_is_fetched(self):
        self.run_pick([[1]])
        self.assertEqual(self.asked_for, [])


if __name__ == "__main__":
    unittest.main()
