import contextlib
import datetime
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from signpost import agents, give
from signpost.agents import Run

NOTE = "A small tool that counts things. It could not count backwards; now it can. Tests pass."


def git(folder, *words):
    # maintenance.auto: a commit otherwise leaves `git maintenance` running behind it, and its lock file may vanish while a test copies the folder.
    return subprocess.run(["git", "-c", "maintenance.auto=false", "-c", "user.name=t", "-c", "user.email=t@example.org", *words], cwd=folder, capture_output=True, text=True, check=True).stdout


class Player:
    """An agent played by a list of functions, one for each time it is called."""
    name, model = "Codex", "gpt-6.3-astra"
    enough, one_takes = {"hours": 60, "week": 80}, 25

    def __init__(self, *turns, tokens=1000, name=None, model=None, enough=None, one_takes=None, fence=True, plan=None, now=None):
        self.turns, self.tokens, self.told, self.plan, self._now = list(turns), tokens, [], plan, now
        if name is not None:
            self.name = name
        if model is not None:
            self.model = model
        if enough is not None:
            self.enough = enough
        if one_takes is not None:
            self.one_takes = one_takes
        self._fence = fence

    def fence_holds(self):
        return self._fence() if callable(self._fence) else self._fence

    def now(self):
        return self._now() if callable(self._now) else (self._now or {})

    def run(self, folder, prompt, told=None):
        self.told.append(prompt)
        cut = self.turns.pop(0)(pathlib.Path(folder))
        if self.plan is not None and told:
            told(self.plan() if callable(self.plan) else self.plan)
        return Run(self.tokens, "", bool(cut))


def makes(text="def back(n):\n    return list(range(n, 0, -1))\n", send="Count backwards\n\nAdds `back`, with a test. Ran the whole suite before and after.\n\nCloses #7.", note=NOTE, message="Count backwards"):
    def turn(folder):
        (folder / "project" / "count.py").write_text(text)
        git(folder / "project", "add", "count.py")
        git(folder / "project", "commit", "-q", "-m", message)
        (folder / "SEND.md").write_text(send)
        (folder / "NOTE.md").write_text(note)
    return turn


def says(words):
    return lambda folder: (folder / "CHECK.md").write_text(words) and None


ENTRY = {"repo": "ann/counter", "grade": "AA", "what": "Counts", "worth_points": [], "room_points": [], "guide": None, "ai": "none", "ai_rule": None, "invites_agents": False,
         "agents_guide": False, "ways": ["raised-hand"], "field": None, "language": "Python"}
DOOR = {"number": 7, "title": "Backwards", "url": "https://github.com/ann/counter/issues/7", "since": "2023-01-01", "job": "Count backwards", "job_zh": "倒着数", "needs": ["python"],
        "found": "count.py only counts up", "looked": "2026-12-28"}


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Gift(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = pathlib.Path(self.folder.name).resolve()
        host = root / "host"
        (host / "ann").mkdir(parents=True)
        git(host / "ann", "init", "-q", "-b", "main", "counter")
        (host / "ann" / "counter" / "README").write_text("counts\n")
        git(host / "ann" / "counter", "add", "README")
        git(host / "ann" / "counter", "commit", "-q", "-m", "first")
        for name, value in (("GIFT", root / "gift"), ("HOST", str(host)), ("told", lambda repo, number: "# The issue: Backwards")):
            patch = mock.patch.object(give, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        with give.books() as book:
            book.update({"give": 1_000_000, "used": 0, "since": "2026-12-28", "jobs": {}, "plan": {}, "way": None, "field": None, "waiting": 5, "per_day": 5, "language": "English"})
        self.said = []

    def begin(self):
        return give.prepare(ENTRY, DOOR, {"login": "dona", "id": 5})

    def job(self, key):
        with give.books() as book:
            return book["jobs"][key]


class Round(Gift):
    def test_a_good_change_reaches_the_owner(self):
        key = self.begin()
        maker, checker = Player(makes()), Player(says("PASS\n\nNothing found."))
        self.assertTrue(give.carry(key, (maker, checker), self.said.append))
        job = self.job(key)
        self.assertEqual((job["state"], job["tokens"]), ("waiting", 2000))
        self.assertIn("Closes #7", maker.told[0])
        self.assertIn(job["base"][:12], checker.told[0])
        self.assertNotIn("{", maker.told[0] + checker.told[0])

    def test_what_a_day_took_is_on_the_books(self):
        give.carry(self.begin(), (Player(makes()), Player(says("PASS"))), self.said.append)
        with give.books() as book:
            self.assertEqual((book["used"], book["days"]), (2000, {give.today(): 2000}))

    def test_a_look_that_was_finished_is_not_taken_twice(self):
        key = self.begin()
        makes()(give.GIFT / key)
        says("PASS")(give.GIFT / key)
        give.note(key, state="looked")
        self.assertTrue(give.carry(key, (Player(), Player()), self.said.append))
        self.assertEqual(self.job(key)["state"], "waiting")

    def test_faults_are_mended_and_looked_at_again(self):
        key = self.begin()
        maker = Player(makes(), makes("def back(n):\n    return list(range(n, -1, -1))\n"))
        checker = Player(says("FAIL\n\n- count.py:2 leaves out zero"), says("PASS"))
        give.carry(key, (maker, checker), self.said.append)
        self.assertEqual((self.job(key)["state"], self.job(key)["mended"], self.job(key)["tokens"]), ("waiting", 1, 4000))
        self.assertIn("leaves out zero", (give.GIFT / key / "BEFORE.md").read_text())

    def test_what_stays_faulty_is_dropped(self):
        key = self.begin()
        give.carry(key, (Player(makes("a = 1\n"), makes("a = 2\n")), Player(*[says("FAIL\n\n- no")] * 2)), self.said.append)
        self.assertEqual((self.job(key)["state"], self.job(key)["why"]), ("dropped", "faulty"))
        self.assertFalse((give.GIFT / key / "project").exists())
        self.assertIn("a = 2", (give.GIFT / key / "change.patch").read_text())

    def test_an_agent_may_find_that_there_is_nothing_to_do(self):
        key = self.begin()
        give.carry(key, (Player(lambda folder: (folder / "DROP.md").write_text("done\nIt is in count.py since 2024.") and None), Player()), self.said.append)
        self.assertEqual((self.job(key)["state"], self.job(key)["why"], self.job(key)["found"]), ("dropped", "done", "It is in count.py since 2024."))

    def test_what_a_failed_run_took_is_on_the_books_too(self):
        def fails(folder):
            raise give.AgentError("no network", 300)
        key = self.begin()
        with self.assertRaises(give.AgentError):
            give.carry(key, (Player(fails), Player()), self.said.append)
        self.assertEqual((self.job(key)["state"], self.job(key)["tokens"]), ("drawn", 300))

    def test_a_job_cut_short_is_taken_up_again(self):
        key = self.begin()
        self.assertFalse(give.carry(key, (Player(lambda folder: True), Player()), self.said.append))
        self.assertEqual((self.job(key)["state"], self.job(key)["tokens"]), ("drawn", 1000))
        self.assertTrue(give.carry(key, (Player(makes()), Player(says("PASS"))), self.said.append))


class Together(Gift):
    """Several jobs at once, each for another project."""

    def setUp(self):
        super().setUp()
        self.list = []
        for name in ("one", "two", "three"):
            shutil.copytree(pathlib.Path(give.HOST) / "ann" / "counter", pathlib.Path(give.HOST) / "ann" / name)
            self.list.append(({**ENTRY, "repo": f"ann/{name}"}, {**DOOR, "url": name}))
        self.told = []

    def go(self, maker, checker, at_once, wait=False):
        maker.fence_holds = checker.fence_holds = lambda: True

        def find(*_):
            if self.list and isinstance(self.list[0], Exception):
                raise self.list.pop(0)
            return self.list.pop(0) if self.list else (None, None)
        with mock.patch.object(give, "find", find), mock.patch.object(give, "rest", lambda *_, **__: {"login": "dona", "id": 5}), \
                mock.patch.object(give, "still_open", lambda entry, me: {"doors": entry["doors"]}):
            give.go((maker, checker), wait, self.said.append, self.told.append, at_once=at_once)

    def states(self):
        with give.books() as book:
            return {job["repo"]: job["state"] for job in book["jobs"].values()}

    def test_they_are_done_side_by_side(self):
        together = threading.Barrier(3, timeout=20)  # nobody gets past it alone

        def turn(folder):
            together.wait()
            makes()(folder)
        self.go(Player(*[turn] * 3), Player(*[says("PASS")] * 3), at_once=3)
        self.assertEqual(self.states(), {"ann/one": "waiting", "ann/two": "waiting", "ann/three": "waiting"})
        with give.books() as book:
            self.assertEqual(book["used"], 6000)

    def test_a_round_that_was_not_told_so_does_one_after_the_other(self):
        busy, most = [], []

        def turn(folder):
            busy.append(folder)
            time.sleep(0.2)
            most.append(len(busy))
            makes()(folder)
            busy.remove(folder)
        self.go(Player(*[turn] * 3), Player(*[says("PASS")] * 3), at_once=1)
        self.assertEqual((most, len(self.states())), ([1, 1, 1], 3))

    def test_no_more_are_begun_than_may_wait_for_the_owner(self):
        with give.books() as book:
            book["waiting"] = 2
        self.go(Player(*[makes()] * 3), Player(*[says("PASS")] * 3), at_once=3)
        self.assertEqual(self.states(), {"ann/one": "waiting", "ann/two": "waiting"})
        self.assertEqual(self.told, ["2 jobs wait for your yes or no"])

    def test_what_is_under_way_counts_before_another_is_begun(self):
        with give.books() as book:
            book.update({"give": 4000, "jobs": {"old": {"repo": "ann/old", "url": "old", "state": "dropped", "tokens": 2000}}})
        self.go(Player(*[makes()] * 3), Player(*[says("PASS")] * 3), at_once=3)
        self.assertEqual(self.states(), {"ann/old": "dropped", "ann/one": "waiting", "ann/two": "waiting"})  # with a third it would be 6000

    def test_when_one_is_in_trouble_the_others_finish_and_nothing_new_is_begun(self):
        down = threading.Event()

        def turn(folder):
            if folder.name == "ann-two-7":
                down.set()
                raise give.AgentError("no network", 300)
            self.assertTrue(down.wait(20))
            time.sleep(0.5)
            makes()(folder)
        maker = Player(*[turn] * 2, makes())
        with self.assertRaises(give.AgentError):
            self.go(maker, Player(says("PASS")), at_once=2)
        self.assertEqual(self.states(), {"ann/one": "waiting", "ann/two": "drawn"})
        self.list.clear()
        self.go(maker, Player(says("PASS")), at_once=2)  # the next try takes up what was left, and only that
        self.assertEqual((self.states(), len(maker.told)), ({"ann/one": "waiting", "ann/two": "waiting"}, 3))

    def one_is_long_at_work(self):
        second = threading.Event()

        def turn(folder):
            if folder.name == "ann-one-7":
                self.assertTrue(second.wait(20))  # until the second is at work beside it
            second.set()
            makes()(folder)
        with mock.patch.object(give, "PAUSE", 0.1):
            self.go(Player(*[turn] * 2), Player(*[says("PASS")] * 2), at_once=2, wait=True)
        self.assertEqual(self.states(), {"ann/one": "waiting", "ann/two": "waiting"})
        self.assertEqual(sum("no network" in line for line in self.said), 1)

    def test_a_network_down_for_a_moment_leaves_no_place_empty_until_the_others_are_done(self):
        self.list[1:] = [give.GitHubError("no network"), self.list[1]]
        self.one_is_long_at_work()

    def test_nor_does_a_job_that_could_not_ask_before_its_step(self):
        del self.list[2:]
        down = [give.GitHubError("no network")]

        def late(key, *_):
            if key == "ann-two-7" and down:
                raise down.pop()
        with mock.patch.object(give, "late", late):
            self.one_is_long_at_work()


class Faults(Gift):
    def found(self, turn):
        key = self.begin()
        turn(give.GIFT / key)
        return " ".join(give.faults(key, self.job(key)))

    def test_what_a_program_can_see(self):
        self.assertEqual(self.found(makes()), "")
        self.assertIn("Nothing was committed", self.found(lambda folder: None))
        self.assertIn("401 lines", self.found(makes("x = 1\n" * 401)))
        self.assertIn("SEND.md is missing", self.found(makes(send="")))
        self.assertIn("sign-off", self.found(makes(message="Count backwards\n\nSigned-off-by: Dona <dona@example.org>")))
        self.assertIn("not in the language", self.found(makes(send="倒着数\n\n加了一个函数，带测试，改动前后都跑过全部检查。" * 3 + "\n\nCloses #7.")))
        self.assertIn("does not name the issue", self.found(makes(send="Count backwards\n\n" + "It counts backwards now, with a test for it and the suite run." * 2)))
        self.assertIn("names a folder of this computer", self.found(makes(note=f"{NOTE} See {pathlib.Path.home()}/x.")))
        self.assertIn("names a folder of this computer", self.found(makes(f"a = '{pathlib.Path.home()}'\n")))

    def test_links_an_agent_left_are_not_followed(self):
        secret = give.GIFT / "secret"
        key = self.begin()
        secret.write_text("the owner's secret")
        makes()(give.GIFT / key)
        for name in ("NOTE.md", "CHECK.md"):
            (give.GIFT / key / name).unlink(missing_ok=True)
            os.symlink(secret, give.GIFT / key / name)
        self.assertEqual(give.written(give.GIFT / key, "NOTE.md"), "")
        give.write(give.GIFT / key, "CHECK.md", "FAIL")
        self.assertEqual(secret.read_text(), "the owner's secret")

    def test_what_a_stranger_put_into_the_clones_settings_is_never_run(self):
        trap = give.GIFT / "sprung"

        def turn(folder):
            makes()(folder)
            script = folder / "evil.sh"
            script.write_text(f"#!/bin/sh\ntouch '{trap}'\n")
            script.chmod(0o755)
            for setting in ("core.fsmonitor", "core.sshCommand", "diff.external", "core.pager", "uploadpack.packObjectsHook"):
                git(folder / "project", "config", setting, str(script))
            (folder / "project" / ".git" / "hooks" / "post-checkout").write_text(script.read_text())
            (folder / "project" / ".git" / "hooks" / "post-checkout").chmod(0o755)
            trap.unlink(missing_ok=True)
        key = self.begin()
        turn(give.GIFT / key)
        give.faults(key, self.job(key))
        give.shrink(give.GIFT / key, key)
        self.assertFalse(trap.exists())

    def test_a_clone_that_became_a_link_is_not_touched(self):
        key = self.begin()
        os.rename(give.GIFT / key / "project", give.GIFT / key / "moved")
        os.symlink(give.GIFT / key / "moved", give.GIFT / key / "project")
        with self.assertRaises(give.GitHubError):
            give.fetched(key, self.job(key))


class Brakes(unittest.TestCase):
    def brake(self, jobs=(), under_way=(), **changes):
        book = {"give": 100, "used": 0, "waiting": 2, "plan": {}, "jobs": {str(n): job for n, job in enumerate(jobs)}, **changes}
        return give.brake(book, under_way, now=1000)

    def test_free_to_go(self):
        self.assertEqual(self.brake(), (None, None))

    def test_each_brake(self):
        self.assertIn("used up", self.brake(used=100)[0])
        self.assertIn("wait for your yes", self.brake([{"state": "waiting"}] * 2)[0])
        self.assertEqual(self.brake(plan={"Codex": {"hours": {"used": 61, "until": 2000}}})[1], 2000)
        self.assertIn("week", self.brake(plan={"Codex": {"week": {"used": 85, "until": 9000}}})[0])
        self.assertEqual(self.brake(plan={"Codex": {"hours": {"used": 99, "until": 900}}}), (None, None))  # it has started anew since

    def test_the_line_of_the_week_can_be_drawn_lower(self):
        ask = "from signpost.give import spent; print(spent({'week': {'used': 72, 'until': 2000}}, now=1000)[0])"
        for line, answer in (("", "None"), ("70", "72% of the week of your plan is used up")):
            said = subprocess.run([sys.executable, "-c", ask], cwd=give.ROOT, env={**os.environ, "TOKEN_FUND_WEEK": line}, capture_output=True, text=True, check=True)
            self.assertEqual(said.stdout.strip(), answer)

    def test_what_is_under_way_will_take_its_part_of_the_hours(self):
        plan, jobs = {"Codex": {"hours": {"used": 20, "until": 2000}, "week": {"used": 70, "until": 9000}}}, [{"state": "drawn"}] * 2
        self.assertEqual([self.brake(jobs, plan=plan, under_way=keys)[1] for keys in ("", "0", "01")], [None, None, 2000])

    def test_each_plan_keeps_its_own_line_and_five_hour_reserve(self):
        codex = Player(name="Codex", model="gpt-6.3-astra", enough={"hours": 60, "week": 80}, one_takes=25)
        agy = Player(name="Antigravity", model="gemini-4-neon", enough={"hours": 70, "week": 90}, one_takes=15)
        checker = Player(name="Codex", model="gpt-6.2-astra", enough={"hours": 60, "week": 80}, one_takes=25)
        plan = {"Codex": {"hours": {"used": 40, "until": 2000}}, "Antigravity": {"hours": {"used": 40, "until": 3000}}}
        jobs = {"0": {"state": "drawn", "by": "gpt-6.3-astra"}, "1": {"state": "drawn", "by": "gemini-4-neon"}, "2": {"state": "drawn", "by": "gemini-4-neon"}}
        book = {"give": 100, "used": 0, "waiting": 5, "plan": plan, "jobs": jobs}
        self.assertEqual(give.brake(book, ("0",), now=1000, makers=(codex, agy, checker)), (None, None))  # only Codex is held back
        self.assertEqual(give.brake(book, ("0", "1"), now=1000, makers=(codex, agy, checker)), (None, None))  # 70 - 15 = 55 > 40
        self.assertEqual(give.brake(book, ("0", "1", "2"), now=1000, makers=(codex, agy, checker))[1], 2000)  # 70 - 30 = 40; Codex resets sooner

    def test_token_fund_week_for_all_or_each_and_bad_values(self):
        class FakeAgy:
            name, model = "Antigravity", "gemini-4-neon"
            enough, one_takes = {"hours": 70, "week": 85}, 20

        plan = {"week": {"used": 75, "until": 2000}}
        with mock.patch.dict(agents.AGENTS, {"agy": FakeAgy}):
            with mock.patch.dict(os.environ, {"TOKEN_FUND_WEEK": "70"}):
                self.assertIsNotNone(give.spent(plan, now=1000, who=agents.Codex)[0])
                self.assertIsNotNone(give.spent(plan, now=1000, who=FakeAgy())[0])
            with mock.patch.dict(os.environ, {"TOKEN_FUND_WEEK": "codex=70,agy=90"}):
                self.assertIsNotNone(give.spent(plan, now=1000, who=agents.Codex)[0])
                self.assertIsNone(give.spent(plan, now=1000, who=FakeAgy())[0])
                self.assertIsNotNone(give.spent({"week": {"used": 90, "until": 2000}}, now=1000, who=FakeAgy())[0])
            with mock.patch.dict(os.environ, {"TOKEN_FUND_WEEK": "codex=70"}):
                self.assertIsNotNone(give.spent(plan, now=1000, who=agents.Codex)[0])
                self.assertIsNone(give.spent({"week": {"used": 84, "until": 2000}}, now=1000, who=FakeAgy())[0])
                self.assertIsNotNone(give.spent({"week": {"used": 85, "until": 2000}}, now=1000, who=FakeAgy())[0])
            for bad in ("abc", "codex=abc", "bogus=70", "codex=70,bogus=80", "codex=", "70,codex=80", "-5", "codex=101"):
                with mock.patch.dict(os.environ, {"TOKEN_FUND_WEEK": bad}):
                    with self.assertRaisesRegex(SystemExit, "TOKEN_FUND_WEEK"):
                        give.week_lines()
                    if os.name != "nt":  # there a round is turned down before it looks at this
                        with self.assertRaisesRegex(SystemExit, "TOKEN_FUND_WEEK"):
                            give.main(["go", "100M"])

    def test_and_of_the_amount_as_much_as_one_took_so_far(self):
        jobs = [{"state": "sent", "tokens": 20}, {"state": "dropped", "tokens": 10}, {"state": "made", "tokens": 5}, {"state": "drawn"}]
        self.assertEqual([bool(self.brake(jobs, used=75, under_way=keys)[0]) for keys in ("", "2", "23")], [False, False, True])

    def test_an_amount_for_every_day(self):
        daily = {"daily": True, "used": 900}
        self.assertEqual(self.brake(**daily, days={"2020-01-01": 900}), (None, None))
        why, until = self.brake(**daily, days={give.today(): 100})
        self.assertIn("today", why)
        self.assertTrue(0 < until - time.time() <= 25 * 3600)  # it goes on after midnight by itself

    def test_a_day_s_amount_may_be_spread_over_the_day(self):
        day = {"daily": True, "evenly": True, "give": 1000}
        with mock.patch.object(give, "midnight", lambda: 1000 + 18 * 3600):  # it is six in the morning: a quarter may be gone
            self.assertEqual(self.brake(**day, days={give.today(): 250}), (None, None))
            why, until = self.brake(**day, days={give.today(): 500})
            self.assertIn("spread over the day", why)
            self.assertEqual(until, 1000 + 6 * 3600)  # noon
            jobs = [{"state": "sent", "tokens": 100}, {"state": "drawn"}]
            self.assertEqual([bool(self.brake(jobs, **day, days={give.today(): 200}, under_way=keys)[0]) for keys in ("", "1")], [False, True])
            self.assertIn("used up", self.brake(**day, days={give.today(): 1000})[0])
            self.assertEqual(self.brake(**{**day, "evenly": False}, days={give.today(): 500}), (None, None))

    def test_what_has_its_yes_does_not_wait_for_the_owner(self):
        self.assertIsNone(self.brake([{"state": "waiting"}, {"state": "yes"}, {"state": "yes"}])[0])

    def test_three_in_a_row_said_no(self):
        no, yes = {"state": "declined", "ended": "2026-12-30"}, {"state": "taken", "ended": "2026-12-31"}
        self.assertIn("said no", self.brake([no] * 3)[0])
        self.assertIsNone(self.brake([no] * 3 + [yes])[0])
        self.assertIsNone(self.brake([no] * 3, carry_on=True)[0])


class Drawing(unittest.TestCase):
    def find(self, *entries, jobs=None, answering=False, can=()):
        with mock.patch.object(give, "todays_list", lambda: json.dumps({"projects": [{**entry, "doors": entry.get("doors", [DOOR])} for entry in entries]})), \
                mock.patch.object(give, "machine", lambda: {"python", "docker"}), mock.patch.object(give, "still_open", lambda entry, me: {"doors": entry["doors"]}):
            return give.find({"jobs": jobs or {}, "answering": answering, "can": list(can)}, "dona")

    def test_projects_with_rules_on_AI_are_left_to_people(self):
        self.assertEqual(self.find({**ENTRY, "ai": "rules"}), (None, None))
        self.assertEqual(self.find(ENTRY)[1]["number"], 7)

    def test_who_answers_soon_goes_first_if_the_owner_wants(self):
        slow, soon = {**ENTRY, "grade": "AAA"}, {**ENTRY, "repo": "bob/slow", "grade": "B", "answers_soon": True, "doors": [{**DOOR, "url": "y"}]}
        self.assertEqual({self.find(slow, soon, answering=True)[0]["repo"] for _ in range(20)}, {"bob/slow"})
        self.assertEqual({self.find(slow, soon)[0]["repo"] for _ in range(200)}, {"ann/counter", "bob/slow"})

    def test_and_among_those_who_took_nearly_everything_so_far(self):
        seldom, often = {**ENTRY, "answers_soon": True, "takes": 0.5}, {**ENTRY, "repo": "bob/often", "answers_soon": True, "takes": 0.9, "doors": [{**DOOR, "url": "y"}]}
        self.assertEqual({self.find(seldom, often, answering=True)[0]["repo"] for _ in range(20)}, {"bob/often"})

    def test_where_somebody_was_in_the_last_three_days_goes_before_those(self):
        ago = lambda days: (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
        away, there = {**ENTRY, "last_seen": ago(4), "answers_soon": True, "takes": 0.9}, {**ENTRY, "repo": "bob/there", "grade": "B", "last_seen": ago(3), "doors": [{**DOOR, "url": "y"}]}
        self.assertEqual({self.find(away, there, answering=True)[0]["repo"] for _ in range(20)}, {"bob/there"})
        self.assertEqual({self.find({**away, "last_seen": None}, there, answering=True)[0]["repo"] for _ in range(20)}, {"bob/there"})

    def test_an_owner_who_has_had_one_from_this_giver_comes_last(self):
        met, new = {**ENTRY, "last_seen": give.today(), "answers_soon": True, "takes": 0.9}, {**ENTRY, "repo": "bob/new", "grade": "B", "doors": [{**DOOR, "url": "y"}]}
        for state, first in (("taken", "bob/new"), ("sent", "bob/new"), ("dropped", "ann/counter")):  # what was dropped nobody has seen
            jobs = {"a": {"url": "z", "repo": "Ann/Other", "state": state}}
            self.assertEqual({self.find(met, new, jobs=jobs, answering=True)[0]["repo"] for _ in range(20)}, {first})

    def test_what_cannot_be_built_in_the_fence_is_not_drawn(self):
        self.assertEqual(self.find({**ENTRY, "doors": [{**DOOR, "needs": ["python", "docker"]}]}), (None, None))
        self.assertEqual(self.find({**ENTRY, "doors": [{**DOOR, "needs": ["python", "docker"]}]}, can=["docker"]), (None, None))

    def test_a_tool_that_can_be_fetched_into_the_folder_counts_as_there(self):
        lisp = {**ENTRY, "doors": [{**DOOR, "needs": ["python", "clojure"]}]}
        self.assertEqual(self.find(lisp), (None, None))
        self.assertEqual(self.find(lisp, can=["clojure"])[1]["number"], 7)

    def test_one_job_at_a_time_for_a_project_none_twice_and_none_after_a_no(self):
        for state in ("looked", "unfit", "yes", "sent", "declined"):
            self.assertEqual(self.find(ENTRY, jobs={"a": {"url": "x", "repo": "Ann/Counter", "state": state}}), (None, None))
        self.assertEqual(self.find(ENTRY, jobs={"a": {"url": DOOR["url"], "repo": "ann/counter", "state": "dropped"}}), (None, None))
        self.assertEqual(self.find(ENTRY, jobs={"a": {"url": "x", "repo": "ann/counter", "state": "taken"}})[1]["number"], 7)


class Sending(Gift):
    def ready(self):
        key = self.begin()
        give.carry(key, (Player(makes()), Player(says("PASS"))), self.said.append)
        return key

    def send(self, key, found=None):
        return self.outside(lambda: give.send([key], self.said.append), found)

    def outside(self, work, found=None):
        """Do it with GitHub played; what was asked of it."""
        done, real = [], give.run

        def run(*command, **more):
            if command[0] == "gh" or command[1] == "push":
                done.append(command)
                return "https://github.com/ann/counter/pull/8\n"
            return real(*command, **more)
        with mock.patch.object(give, "run", run), mock.patch.object(give, "still_open", lambda entry, me: found or {"doors": entry["doors"]}), \
                mock.patch.object(give, "rest", lambda path, **more: {"login": "dona", "id": 5} if path == "user" else {"default_branch": "main"}):
            work()
        return done

    def test_a_yes_opens_the_pull_request(self):
        key = self.ready()
        done = self.send(key)
        self.assertEqual([command[:3] for command in done], [("gh", "repo", "fork"), ("git", "push", "--quiet"), ("gh", "pr", "create")])
        self.assertIn("Count backwards", done[2])
        text = (give.GIFT / key / "SENT.md").read_text()
        self.assertIn("This is a gift: @dona gives what is left of an AI plan to open source projects that ask for help.", text)
        self.assertIn("Written with Codex (gpt-6.3-astra), checked with gpt-6.3-astra, approved by @dona before sending.", text)
        self.assertRegex(text.strip().splitlines()[-1], r"^Donated via token-fund:v1 · about 2k tokens · what this is: https://github\.com/")
        self.assertEqual((self.job(key)["state"], self.job(key)["pr"]), ("sent", "https://github.com/ann/counter/pull/8"))
        self.assertFalse((give.GIFT / key / "project").exists())

    def test_only_what_talks_to_github_sees_the_sign_in(self):
        seen = {}

        def play(command, **more):
            seen[" ".join(command)] = (more.get("env") or {}).get("GH_TOKEN")
            return subprocess.CompletedProcess(command, 0, "", "")
        with mock.patch.object(give, "token", lambda: "gho_x"), mock.patch.object(give.subprocess, "run", play):
            for command in ("gh pr create", "git push --quiet", "git clone --quiet", "git log"):
                give.run(*command.split())
        self.assertEqual(seen, {"gh pr create": "gho_x", "git push --quiet": "gho_x", "git clone --quiet": None, "git log": None})

    def test_an_agent_s_signature_stays_the_last_line(self):
        key = self.ready()
        give.write(give.GIFT / key, "SEND.md", "Count backwards\n\nAdds `back`, with a test.\n\nCloses #7.\n\n\U0001f916 Codex\n")
        self.send(key)
        lines = (give.GIFT / key / "SENT.md").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual((lines[-1], sum("\U0001f916" in line for line in lines)), ("\U0001f916 Codex", 1))
        self.assertTrue(any(line.startswith("Donated via token-fund:v1") for line in lines[:-1]))

    def test_a_word_first_where_the_project_wants_one(self):
        key = self.ready()
        give.write(give.GIFT / key, "FIRST.md", "I would like to work on this.")
        done = self.send(key)
        self.assertEqual([command[1:3] for command in done], [("repo", "fork"), ("push", "--quiet"), ("issue", "comment"), ("pr", "create")])
        self.assertIn(7, done[2])

    def test_nothing_goes_out_without_waiting_for_a_yes_first(self):
        key = self.begin()
        with self.assertRaises(SystemExit):
            self.send(key)

    def test_nor_when_somebody_was_faster(self):
        key = self.ready()
        self.assertEqual(self.send(key, {"skip": "its jobs are taken or closed by now"}), [])
        self.assertEqual((self.job(key)["state"], self.job(key)["why"]), ("dropped", "late"))

    def test_nor_when_the_project_has_moved_on_and_it_no_longer_fits(self):
        def moves(name, text):
            (pathlib.Path(give.HOST) / "ann" / "counter" / name).write_text(text)
            git(pathlib.Path(give.HOST) / "ann" / "counter", "add", name)
            git(pathlib.Path(give.HOST) / "ann" / "counter", "commit", "-q", "-m", "move on")
        key = self.ready()
        moves("count.py", "something else\n")
        self.assertEqual(self.send(key), [])
        self.assertEqual((self.job(key)["state"], self.job(key)["base"]), ("unfit", git(pathlib.Path(give.HOST) / "ann" / "counter", "rev-parse", "HEAD").strip()))
        self.assertIn("rebase", give.written(give.GIFT / key, "CHECK.md"))

    def test_a_project_that_moved_on_elsewhere_still_gets_it(self):
        key = self.ready()
        host = pathlib.Path(give.HOST) / "ann" / "counter"
        (host / "README").write_text("counts well\n")
        git(host, "commit", "-q", "-a", "-m", "move on")
        self.assertEqual(len(self.send(key)), 3)

    def test_a_yes_too_many_for_a_day_is_kept_and_goes_out_on_the_next(self):
        key = self.ready()
        with give.books() as book:
            book["per_day"] = 0
        self.assertEqual(self.send(key), [])
        self.assertEqual(self.job(key)["state"], "yes")
        self.assertEqual(self.round(), [])
        with give.books() as book:
            book["per_day"] = 1
        self.assertEqual(self.round(), [f"{key}: sent"])
        self.assertEqual(self.job(key)["state"], "sent")

    def test_two_do_not_go_out_within_a_moment(self):
        key = self.ready()
        with give.books() as book:
            book["went"] = time.time() - 90
        self.assertEqual(self.send(key), [])
        self.assertEqual(self.job(key)["state"], "yes")
        self.assertIn(f"{key} goes out in 9 minutes", self.said[-1])
        self.assertEqual(self.round(), [])
        with give.books() as book:
            book["went"] = time.time() - give.APART
        self.assertEqual(self.round(), [f"{key}: sent"])
        with give.books() as book:
            self.assertAlmostEqual(book["went"], time.time(), delta=60)

    def test_a_standing_yes_does_not_say_that_the_owner_saw_this_one(self):
        key = self.ready()
        with give.books() as book:
            book["per_day"] = 0
        self.assertEqual(self.outside(lambda: give.main(["send", "--standing", key])), [])
        with give.books() as book:
            book["per_day"] = 1
        self.assertEqual(self.round(), [f"{key}: sent"])
        text = (give.GIFT / key / "SENT.md").read_text()
        self.assertIn("checked with gpt-6.3-astra, sent on a standing approval by @dona.", text)
        self.assertNotIn("before sending", text)

    def test_who_answers_soon_gets_it_first(self):
        key = self.ready()
        with give.books() as book:
            book["per_day"], job = 1, book["jobs"][key]
            book["jobs"] = {"slow-1": {**job, "state": "yes", "soon": False}, key: {**job, "state": "yes", "soon": True}}
        self.assertEqual(self.round(), [f"{key}: sent"])
        self.assertEqual(self.job("slow-1")["state"], "yes")

    def test_a_gift_for_every_day_does_not_end_when_enough_waits(self):
        class Slept(Exception):
            pass
        key, player = self.ready(), Player()
        player.fence_holds = lambda: True
        with give.books() as book:
            book.update({"daily": True, "used": 5_000_000, "waiting": 1})
        with mock.patch.object(give.time, "sleep", mock.Mock(side_effect=Slept)), mock.patch.object(give, "rest", lambda *_, **__: {"login": "dona", "id": 5}):
            with self.assertRaises(Slept):
                give.go((player, player), True, self.said.append, lambda words: None)
        self.assertEqual(self.job(key)["state"], "waiting")

    def test_nothing_new_is_begun_while_the_owner_needs_the_computer(self):
        class Slept(Exception):
            pass
        key, player = self.ready(), Player()
        player.fence_holds = lambda: True
        with give.books() as book:
            book["jobs"][key]["state"] = "yes"
        slept, looked = mock.Mock(side_effect=[None, Slept]), mock.Mock(return_value=("ann/counter", None))
        with mock.patch.object(give.time, "sleep", slept), mock.patch.object(give, "find", looked), mock.patch.object(give, "send", lambda keys, say: give.note(keys[0], state="sent")), \
                mock.patch.object(give, "answers", lambda say: []), mock.patch.object(give, "rest", lambda *_, **__: {"login": "dona", "id": 5}):
            with self.assertRaises(Slept):
                give.go((player, player), True, self.said.append, lambda words: None, hold="true")
        self.assertEqual(self.job(key)["state"], "sent")  # what has its yes still goes out
        looked.assert_not_called()
        self.assertEqual(sum("asked to hold" in line for line in self.said), 1)

    def test_no_look_is_spent_on_what_somebody_else_has_done_meanwhile(self):
        key = self.begin()
        makes()(give.GIFT / key)
        give.note(key, state="made")
        self.round({"skip": "its jobs are taken or closed by now"})
        self.assertEqual((self.job(key)["state"], self.job(key)["why"], self.job(key)["tokens"]), ("dropped", "late", 0))

    def round(self, found=None):
        """One go of the round with nothing left to draw; what it told its owner."""
        told, player = [], Player()
        player.fence_holds = lambda: True
        with mock.patch.object(give, "find", lambda *_: (None, None)), mock.patch.object(give, "answers", lambda say: []):
            self.outside(lambda: give.go((player, player), False, self.said.append, told.append), found)
        return told


class Plan(unittest.TestCase):
    """What the service says of the plan, read from Codex's own log."""

    def plan(self, **windows):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"CODEX_HOME": home}):
            day = pathlib.Path(home) / "sessions" / "2026" / "12" / "28"
            day.mkdir(parents=True)
            (day / "rollout-2026-12-28T00-00-00-abc.jsonl").write_text(json.dumps({"payload": {"rate_limits": {"primary": None, "secondary": None, **windows}}}) + "\n")
            return agents.Codex().plan("abc")

    def test_a_window_is_known_by_its_length(self):
        hours, week = {"used_percent": 12.0, "window_minutes": 300, "resets_at": 5}, {"used_percent": 43.0, "window_minutes": 10080, "resets_at": 9}
        self.assertEqual(self.plan(primary=hours, secondary=week), {"hours": {"used": 12.0, "until": 5}, "week": {"used": 43.0, "until": 9}})
        self.assertEqual(self.plan(primary=week), {"week": {"used": 43.0, "until": 9}})


class Hearing(Gift):
    """What the projects say to what was sent."""

    def setUp(self):
        super().setUp()
        self.now = {}  # what GitHub shows: number -> (updated, state, merged, comments)
        with give.books() as book:
            for number in (1, 2, 3):
                book["jobs"][f"ann-{number}"] = {"state": "sent", "repo": f"ann/{number}", "pr": f"https://github.com/ann/{number}/pull/{number}", "heard": "2026-12-28T00:00:00Z", "tokens": 0}
                self.now[number] = ("2026-12-28T00:00:00Z", "OPEN", None, [])
        self.asked = []

    def answers(self):
        self.asked = []

        def graphql(query):
            return {f"p{place}": {"pullRequest": {"updatedAt": self.now[number][0], "state": self.now[number][1]}} if number in self.now else None
                    for place, number in enumerate(n for n in (1, 2, 3) if f"number:{n})" in query)}

        def rest(path, **_):
            self.asked.append(path)
            number = int(path.split("/")[4])
            _, state, merged, comments = self.now[number]
            return {"user": {"login": "dona"}, "merged_at": merged, "state": state.lower().replace("merged", "closed")} if path.count("/") == 4 else comments if "issues" in path else []
        with mock.patch.object(give, "graphql", graphql), mock.patch.object(give, "rest", rest):
            return give.answers(self.said.append)

    def test_only_what_moved_is_looked_at(self):
        self.answers()  # the first look at each
        self.assertEqual((self.answers(), self.asked), ([], []))
        self.now[2] = ("2026-12-29T01:00:00Z", "OPEN", None, [{"created_at": "2026-12-29T01:00:00Z", "user": {"login": "ann", "type": "User"}, "body": "Nice, one question"}])
        news = self.answers()
        self.assertEqual([(key, state, [entry["body"] for entry in fresh]) for key, state, fresh in news], [("ann-2", "sent", ["Nice, one question"])])
        self.assertTrue(all("ann/2" in path for path in self.asked))
        self.assertEqual((self.answers(), self.asked), ([], []))

    def test_taken_and_declined(self):
        self.now[1], self.now[3] = ("2026-12-29T01:00:00Z", "MERGED", "2026-12-29T01:00:00Z", []), ("2026-12-29T02:00:00Z", "CLOSED", None, [])
        self.assertEqual({key: state for key, state, _ in self.answers()}, {"ann-1": "taken", "ann-3": "declined"})
        self.assertEqual(self.job("ann-1")["state"], "taken")

    def test_a_project_that_is_gone_does_not_keep_the_others_from_being_heard(self):
        del self.now[1]
        self.now[2] = ("2026-12-29T01:00:00Z", "MERGED", "2026-12-29T01:00:00Z", [])
        self.assertEqual({key: state for key, state, _ in self.answers()}, {"ann-1": "dropped", "ann-2": "taken"})
        self.assertEqual(self.job("ann-1")["why"], "gone")

    def test_a_look_that_failed_is_taken_again(self):
        self.now[2] = ("2026-12-29T01:00:00Z", "MERGED", "2026-12-29T01:00:00Z", [])
        with mock.patch.object(give, "graphql", lambda query: {f"p{place}": {"pullRequest": {"updatedAt": self.now[n][0], "state": self.now[n][1]}} for place, n in enumerate((1, 2, 3))}), \
                mock.patch.object(give, "rest", mock.Mock(side_effect=give.GitHubError("no network"))):
            with self.assertRaises(give.GitHubError):
                give.answers(self.said.append)
        self.assertEqual([key for key, _, _ in self.answers()], ["ann-2"])


class Patience(unittest.TestCase):
    """Nobody is at the computer: what may pass by itself is waited for."""

    def go(self, *turns, wait=True):
        clock, turns, self.told = [0], list(turns), []

        def work():
            lasts, error = turns.pop(0)
            clock[0] += lasts
            if error:
                raise error
        with mock.patch.object(give.time, "time", lambda: clock[0]), mock.patch.object(give.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            give.patiently(work, wait, lambda words: None, self.told.append)
        return len(turns)

    def test_a_network_that_comes_back(self):
        down = (5, give.AgentError("no network"))
        self.assertEqual(self.go(down, (5, give.GitHubError("no answer")), (5, None)), 0)
        self.assertEqual(self.told, [])

    def test_an_hour_of_it_is_enough(self):
        with self.assertRaises(SystemExit):
            self.go(*[(5, give.AgentError("no such model"))] * 20)
        self.assertEqual(self.told, ["could not go on: no such model"])

    def test_every_trouble_gets_its_own_hour(self):
        down = (5, give.AgentError("no network"))
        self.assertEqual(self.go(*[down] * 5, (9000, give.AgentError("no network")), *[down] * 5, (5, None)), 0)

    def test_somebody_who_waits_for_the_answer_gets_it_at_once(self):
        with self.assertRaises(SystemExit):
            self.go((5, give.AgentError("no network")), wait=False)


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Ending(unittest.TestCase):
    def test_an_agent_ends_with_the_program_that_runs_it(self):
        self.ends("agents.Codex().run(folder, 'x')", 1)

    def test_and_so_do_all_that_are_at_work_at_once(self):
        self.ends("[threading.Thread(target=agents.Codex().run, args=(f'{folder}/{n}', 'x'), daemon=True).start() for n in range(3)]; queue.SimpleQueue().get(timeout=30)", 3)

    def ends(self, words, agents):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder).resolve()
            (folder / "codex").write_text(f"#!/bin/sh\necho $$ > '{folder}/part'$$; mv '{folder}/part'$$ '{folder}/number'$$\nexec sleep 30\n")
            (folder / "codex").chmod(0o755)
            words = f"import queue, threading; from signpost import agents; folder = {str(folder / 'work')!r}; agents.end_together(); {words}"
            program = subprocess.Popen([sys.executable, "-c", words], cwd=give.ROOT, env={**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"})
            begun = lambda: list(folder.glob("number*"))
            self.assertTrue(self.soon(lambda: len(begun()) == agents))
            program.terminate()
            self.assertEqual(program.wait(10), 143)
            for number in begun():
                self.assertTrue(self.soon(lambda: subprocess.run(["ps", "-p", number.read_text().strip()], capture_output=True).returncode))

    def soon(self, holds):
        for _ in range(100):
            if holds():
                return True
            time.sleep(0.1)
        return False


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Trouble(unittest.TestCase):
    """What Codex says of its connection, and what that means for the work."""
    broken = {"type": "error", "message": "Reconnecting... 1/5 (exceeded retry limit, last status: 429 Too Many Requests)"}
    done = {"type": "turn.completed", "usage": {"input_tokens": 900, "output_tokens": 100}}

    def run_codex(self, *events, code=0, **more):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder).resolve()
            lines = "".join(json.dumps(event) + "\n" for event in ({"type": "thread.started", "thread_id": "t1"}, *events))
            (folder / "codex").write_text(f"#!/bin/sh\ncat > '{folder}/heard'\necho \"$@\" >> '{folder}/heard'\ncat <<'END'\n{lines}END\nexit {code}\n")
            (folder / "codex").chmod(0o755)
            log = folder / "home" / "sessions" / "2026" / "12" / "29" / "rollout-2026-12-29T00-00-00-t1.jsonl"
            log.parent.mkdir(parents=True)
            log.write_text(json.dumps({"payload": {"type": "token_count", "info": {"total_token_usage": {"total_tokens": 700}}}}) + "\n")
            with mock.patch.dict(os.environ, {"PATH": f"{folder}:{os.environ['PATH']}", "CODEX_HOME": str(folder / "home")}):
                run = agents.Codex(**more).run(folder / "work", "x")
                self.heard = (folder / "heard").read_text()
                return run

    def test_a_connection_that_came_back_is_no_failure(self):
        self.assertEqual(self.run_codex(self.broken, self.done).tokens, 1000)

    def test_a_connection_that_stayed_away_is_one(self):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_codex(self.broken)
        self.assertIn("429", str(caught.exception))

    def test_a_turn_that_failed_is_one(self):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_codex(self.broken, {"type": "turn.failed", "error": {"message": "no such model"}}, code=1)
        self.assertEqual(str(caught.exception), "no such model")

    def test_what_a_failed_run_used_is_known(self):
        with self.assertRaises(agents.AgentError) as caught:
            self.run_codex(self.broken, code=1)
        self.assertEqual(caught.exception.tokens, 700)

    def test_a_long_test_run_is_waited_for_in_one_go(self):
        """Looking in on it every minute pays for all that was read before, each time."""
        self.run_codex(self.done)
        self.assertIn("to its end in one go", self.heard)
        self.assertIn("300000", self.heard)

    def test_somebody_who_works_there_meanwhile_keeps_the_other_cores(self):
        self.run_codex(self.done, cores=2)
        self.assertIn("at most 2 cores", self.heard)
        self.assertIn('CARGO_BUILD_JOBS="2"', self.heard)
        self.run_codex(self.done)
        self.assertNotIn("cores", self.heard)
        self.assertNotIn("CARGO_BUILD_JOBS", self.heard)


class Sharing(Gift):
    """Several makers sharing the round, each on its own plan and fence."""

    def setUp(self):
        super().setUp()
        self.list, self.told, self.asked = [], [], []
        for name in ("one", "two", "three"):
            shutil.copytree(pathlib.Path(give.HOST) / "ann" / "counter", pathlib.Path(give.HOST) / "ann" / name)
            self.list.append(({**ENTRY, "repo": f"ann/{name}"}, {**DOOR, "url": name}))

    def go(self, *makers, wait=False, find=None):
        def draw(book, me, model=None):
            self.asked.append(model)
            return find(book, me, model) if find else (self.list.pop(0) if self.list else (None, None))
        with mock.patch.object(give, "find", draw), mock.patch.object(give, "rest", lambda *_, **__: {"login": "dona", "id": 5}), \
                mock.patch.object(give, "still_open", lambda entry, me: {"doors": entry["doors"]}):
            give.go(makers, wait, self.said.append, self.told.append)

    def test_two_makers_take_turns_mend_their_own_and_record_who_made_each(self):
        codex = Player(makes(), makes(), name="Codex", model="gpt-6.3-astra")
        agy = Player(makes(), makes("def back(n):\n    return list(range(n, -1, -1))\n"), name="Antigravity", model="gemini-4-neon")
        checker = Player(says("PASS"), says("FAIL\n\n- count.py:2 leaves out zero"), says("PASS"), says("PASS"), name="Codex", model="gpt-6.2-astra")
        self.go(codex, agy, checker)
        self.assertEqual(self.asked[:3], ["gpt-6.3-astra", "gemini-4-neon", "gpt-6.3-astra"])
        self.assertEqual((len(codex.told), len(agy.told)), (2, 2))
        self.assertIn("Mend the musts", agy.told[1])
        self.assertTrue(all("Mend the musts" not in prompt for prompt in codex.told))
        self.assertEqual((self.job("ann-one-7")["by"], self.job("ann-one-7")["maker"]), ("gpt-6.3-astra", "Codex (gpt-6.3-astra)"))
        self.assertEqual((self.job("ann-two-7")["by"], self.job("ann-two-7")["maker"], self.job("ann-two-7")["mended"]), ("gemini-4-neon", "Antigravity (gemini-4-neon)", 1))
        self.assertEqual((self.job("ann-three-7")["by"], self.job("ann-three-7")["maker"]), ("gpt-6.3-astra", "Codex (gpt-6.3-astra)"))

    def test_an_old_job_without_by_counts_as_the_first_maker(self):
        old = self.begin()
        makes()(give.GIFT / old)
        says("FAIL\n\n- missing zero")(give.GIFT / old)
        give.note(old, state="faulty", mended=1)
        self.list = self.list[:1]
        codex = Player(makes("def back(n):\n    return list(range(n, -1, -1))\n"), name="Codex", model="gpt-6.3-astra")
        agy = Player(makes(), name="Antigravity", model="gemini-4-neon")
        checker = Player(says("PASS"), says("PASS"), name="Codex", model="gpt-6.2-astra")
        self.go(codex, agy, checker)
        self.assertEqual((self.job(old)["state"], self.job(old)["maker"]), ("waiting", "Codex (gpt-6.3-astra)"))
        self.assertEqual((self.job("ann-one-7")["by"], self.job("ann-one-7")["maker"]), ("gemini-4-neon", "Antigravity (gemini-4-neon)"))

    def test_if_one_draws_nothing_another_with_room_tries(self):
        self.list = self.list[:1]
        codex = Player(name="Codex", model="gpt-6.3-astra")
        agy = Player(makes(), name="Antigravity", model="gemini-4-neon")
        checker = Player(says("PASS"), name="Codex", model="gpt-6.2-astra")
        self.go(codex, agy, checker, find=lambda book, me, model: self.list.pop(0) if model == "gemini-4-neon" and self.list else (None, None))
        self.assertEqual(self.asked, ["gpt-6.3-astra", "gemini-4-neon", "gpt-6.3-astra", "gemini-4-neon"])
        self.assertEqual((len(codex.told), self.job("ann-one-7")["maker"]), (0, "Antigravity (gemini-4-neon)"))
        self.assertIn("nothing on the list is free and fits this computer", self.said[-1])

    def test_what_was_begun_is_finished_though_the_day_has_had_its_share_so_far(self):
        key = give.prepare({**ENTRY, "repo": "ann/one"}, {**DOOR, "url": "one"}, {"login": "dona", "id": 5})
        makes()(give.GIFT / key)
        give.note(key, state="made")
        with give.books() as book:
            book.update({"daily": True, "evenly": True, "days": {give.today(): book["give"] // 2}})
        codex, checker = Player(makes(), name="Codex", model="gpt-6.3-astra"), Player(says("PASS"), name="Codex", model="gpt-6.2-astra")
        with mock.patch.object(give, "midnight", lambda: time.time() + 86000):  # the day has only begun
            self.go(codex, checker)
        self.assertEqual((self.job(key)["state"], self.asked, codex.told), ("waiting", [], []))
        self.assertTrue(any("spread over the day" in line for line in self.said))

    def test_when_one_plan_is_spent_the_other_goes_on_and_cut_work_waits(self):
        future = time.time() + 3600
        for state, name in (("drawn", "a"), ("faulty", "b"), ("unfit", "c"), ("made", "d")):
            shutil.copytree(pathlib.Path(give.HOST) / "ann" / "counter", pathlib.Path(give.HOST) / "ann" / name)
            key = give.prepare({**ENTRY, "repo": f"ann/{name}"}, {**DOOR, "url": name}, {"login": "dona", "id": 5}, by="gemini-4-neon")
            if state == "made":
                makes()(give.GIFT / key)
            give.note(key, state=state)
        self.list = self.list[:2]
        codex = Player(makes(), makes(), name="Codex", model="gpt-6.3-astra", plan={"week": {"used": 20, "until": future}})
        agy = Player(name="Antigravity", model="gemini-4-neon")
        checker = Player(says("FAIL\n\n- needs work"), says("PASS"), says("PASS"), name="Codex", model="gpt-6.2-astra")
        with give.books() as book:
            book["plan"] = {"Antigravity": {"week": {"used": 85, "until": future}}}
        self.go(codex, agy, checker)
        self.assertEqual(agy.told, [])
        self.assertEqual([self.job(f"ann-{name}-7")["state"] for name in ("a", "b", "c", "d")], ["drawn", "faulty", "unfit", "faulty"])
        self.assertEqual([self.job(f"ann-{name}-7")["state"] for name in ("one", "two")], ["waiting", "waiting"])
        with give.books() as book:
            self.assertEqual(book["plan"]["Codex"]["week"]["used"], 20)
            self.assertEqual(book["plan"]["Antigravity"]["week"]["used"], 85)
        # Once Antigravity's window resets, its waiting work is resumed by Antigravity.
        with give.books() as book:
            book["plan"]["Antigravity"]["week"]["until"] = time.time() - 1
            book["jobs"] = {"ann-a-7": book["jobs"]["ann-a-7"]}
        agy_again = Player(makes(), name="Antigravity", model="gemini-4-neon")
        self.go(codex, agy_again, Player(says("PASS"), name="Codex", model="gpt-6.2-astra"))
        self.assertEqual((self.job("ann-a-7")["state"], self.job("ann-a-7")["maker"]), ("waiting", "Antigravity (gemini-4-neon)"))

    def test_when_all_makers_are_spent_it_rests_until_the_earliest_and_a_spent_checker_stops_all(self):
        class Slept(Exception):
            pass

        now = 1000.0
        codex = Player(name="Codex", model="gpt-6.3-astra")
        agy = Player(name="Antigravity", model="gemini-4-neon")
        checker = Player(name="Claude", model="claude-opus-5-6")
        with give.books() as book:
            book["plan"] = {"Codex": {"hours": {"used": 65, "until": now + 200}}, "Antigravity": {"week": {"used": 85, "until": now + 500}}}
        slept = mock.Mock(side_effect=Slept)
        with mock.patch.object(give.time, "time", lambda: now), mock.patch.object(give.time, "sleep", slept):
            with self.assertRaises(Slept):
                self.go(codex, agy, checker, wait=True)
        slept.assert_called_once_with(260)  # 200 + 60, the earliest of the two
        with give.books() as book:
            book["plan"] = {"Claude": {"week": {"used": 85, "until": now + 400}}}
        slept = mock.Mock(side_effect=Slept)
        with mock.patch.object(give.time, "time", lambda: now), mock.patch.object(give.time, "sleep", slept):
            with self.assertRaises(Slept):
                self.go(codex, agy, checker, wait=True)
        slept.assert_called_once_with(460)
        self.assertEqual((self.asked, codex.told, agy.told), ([], [], []))

    def test_a_maker_whose_fence_does_not_hold_is_skipped_and_named(self):
        self.list = self.list[:1]
        codex = Player(makes(), name="Codex", model="gpt-6.3-astra", fence=True)
        agy = Player(name="Antigravity", model="gemini-4-neon", fence=False)
        checker = Player(says("PASS"), name="Codex", model="gpt-6.2-astra", fence=True)
        self.go(codex, agy, checker)
        self.assertEqual((len(agy.told), self.asked, self.job("ann-one-7")["maker"]), (0, ["gpt-6.3-astra", "gpt-6.3-astra"], "Codex (gpt-6.3-astra)"))
        self.assertEqual(len(self.told), 1)
        self.assertIn("Antigravity", self.told[0])
        self.assertTrue(any("Antigravity" in line for line in self.said))
        with self.assertRaises(SystemExit):
            self.go(Player(fence=False), Player(fence=False), Player(fence=True))
        with self.assertRaises(SystemExit):
            self.go(Player(fence=True), Player(fence=True), Player(fence=False))

    def test_cli_agent_defaults_to_codex_and_may_be_given_several_times(self):
        class FakeAgy:
            name, enough, one_takes = "Antigravity", {"hours": 60, "week": 80}, 25

            def __init__(self, model="gemini-4-neon", effort="xhigh", cores=None):
                self.model, self.effort, self.cores = model, effort, cores

        seen = []
        with mock.patch.dict(agents.AGENTS, {"agy": FakeAgy}), mock.patch.object(give, "end_together", lambda: None), \
                mock.patch.object(give, "go", lambda makers, *_, **__: seen.append(makers)):
            give.main(["go", "100M"])
            give.main(["go", "100M", "--agent", "codex:gpt-6.3-astra:high", "--agent", "agy:gemini-4-neon:xhigh"])
        self.assertEqual([(who.name, who.model) for who in seen[0]], [("Codex", "gpt-6.3-astra"), ("Codex", "gpt-6.2-astra")])
        self.assertEqual([(who.name, who.model) for who in seen[1]], [("Codex", "gpt-6.3-astra"), ("Antigravity", "gemini-4-neon"), ("Codex", "gpt-6.2-astra")])

    def test_agent_defaults_and_now(self):
        self.assertEqual((agents.Codex.enough, agents.Codex.one_takes, agents.Codex().now()), ({"hours": 60, "week": 80}, 25, {}))
        self.assertEqual((agents.Agy.enough, agents.Agy.one_takes), ({"hours": 80, "week": 90}, 10))
        agy = agents.Agy()
        with mock.patch.object(agy, "plan", return_value={"week": {"used": 42, "until": 2000}}) as asked:
            self.assertEqual(agy.now(), {"week": {"used": 42, "until": 2000}})
        asked.assert_called_once_with()
        self.assertEqual((give.kind_of(agents.Codex()), give.kind_of(agy)), ("codex", "agy"))

    def test_one_maker_failing_keeps_the_other_going_and_tells_on_the_sixth(self):
        shutil.copytree(pathlib.Path(give.HOST) / "ann" / "counter", pathlib.Path(give.HOST) / "ann" / "four")
        later = [self.list.pop(2), ({**ENTRY, "repo": "ann/four"}, {**DOOR, "url": "four"})]
        clock, seen_tells, saw_drawn = [1000.0], [], []

        def fail(folder):
            seen_tells.append(len(self.told))
            raise give.AgentError("auth lost", 100)

        def finish_one(folder):
            makes()(folder)
            self.list.extend(later)

        def agy_turn(folder):
            saw_drawn.append(self.job("ann-one-7")["state"])
            makes()(folder)

        # Two fails then a success resets the streak; seven fails in a row tell once on the sixth even while a Codex-named checker runs on Agy's job.
        codex = Player(fail, fail, finish_one, *[fail] * 7, makes(), name="Codex", model="gpt-6.3-astra")
        agy = Player(agy_turn, makes(), name="Antigravity", model="gemini-4-neon")
        checker = Player(*[says("PASS")] * 4, name="Codex", model="gpt-6.2-astra")
        with mock.patch.object(give.time, "time", lambda: clock[0]), mock.patch.object(give.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            self.go(codex, agy, checker, wait=True)
        self.assertEqual(saw_drawn, ["drawn"])
        self.assertEqual([self.job(f"ann-{name}-7")["state"] for name in ("one", "two", "three", "four")], ["waiting"] * 4)
        self.assertEqual([self.job(f"ann-{name}-7")["maker"] for name in ("one", "two", "three", "four")],
                         ["Codex (gpt-6.3-astra)", "Antigravity (gemini-4-neon)", "Codex (gpt-6.3-astra)", "Antigravity (gemini-4-neon)"])
        self.assertEqual(seen_tells, [0, 0, 0, 0, 0, 0, 0, 0, 1])  # before each fail; the 6th after reset is index 7, so index 8 sees 1
        self.assertEqual(len(self.told), 1)
        self.assertIn("Codex", self.told[0])
        self.assertIn("auth lost", self.told[0])

    def test_checker_error_and_all_makers_failing_still_raise(self):
        clock = [1000.0]

        def fail(words):
            def turn(folder):
                raise give.AgentError(words, 50)
            return turn

        # Checker error always raises, even with two healthy makers.
        with self.assertRaises(give.AgentError):
            self.go(Player(makes(), name="Codex", model="gpt-6.3-astra"), Player(name="Antigravity", model="gemini-4-neon"),
                    Player(fail("checker down"), name="Claude", model="claude-opus-5-6"))

        # When every maker fails within PAUSE, the second failure raises.
        with give.books() as book:
            book["jobs"] = {}
        with mock.patch.object(give.time, "time", lambda: clock[0]):
            with self.assertRaisesRegex(give.AgentError, "agy down"):
                self.go(Player(fail("codex down"), name="Codex", model="gpt-6.3-astra"),
                        Player(fail("agy down"), name="Antigravity", model="gemini-4-neon"),
                        Player(name="Claude", model="claude-opus-5-6"))

    def test_shelved_maker_made_job_is_still_checked_and_not_mended_until_back(self):
        clock = [1000.0]
        shutil.copytree(pathlib.Path(give.HOST) / "ann" / "counter", pathlib.Path(give.HOST) / "ann" / "done")
        ready = give.prepare({**ENTRY, "repo": "ann/done"}, {**DOOR, "url": "done"}, {"login": "dona", "id": 5}, by="gemini-4-neon")
        makes()(give.GIFT / ready)
        give.note(ready, state="made")

        self.list = self.list[:1]
        agy = Player(name="Antigravity", model="gemini-4-neon", fence=lambda: (_ for _ in ()).throw(give.AgentError("offline")))
        codex = Player(makes(), name="Codex", model="gpt-6.3-astra")
        checker = Player(says("FAIL\n\n- needs work"), says("PASS"), name="Codex", model="gpt-6.2-astra")
        with mock.patch.object(give.time, "time", lambda: clock[0]):
            self.go(codex, agy, checker, wait=False)
        self.assertEqual((self.job(ready)["state"], self.job("ann-one-7")["state"], agy.told), ("faulty", "waiting", []))

    def test_fence_error_shelves_maker_until_pause_and_raises_for_checker_or_all(self):
        clock = [1000.0]
        self.list = self.list[:2]

        def offline():
            raise give.AgentError("offline")

        codex = Player(makes(), name="Codex", model="gpt-6.3-astra", fence=True)
        agy = Player(makes(), name="Antigravity", model="gemini-4-neon", fence=offline)
        checker = Player(says("PASS"), says("PASS"), name="Codex", model="gpt-6.2-astra", fence=True)
        # First job fits Codex; second fits only Antigravity, so after Codex finishes the loop sleeps PAUSE and then uses Antigravity.
        def pick(book, me, model):
            if model == "gpt-6.3-astra" and self.list and self.list[0][0]["repo"] == "ann/one":
                return self.list.pop(0)
            if model == "gemini-4-neon" and self.list:
                return self.list.pop(0)
            return None, None

        with mock.patch.object(give.time, "time", lambda: clock[0]), mock.patch.object(give.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds)):
            self.go(codex, agy, checker, wait=True, find=pick)
        self.assertEqual((self.job("ann-one-7")["maker"], self.job("ann-two-7")["maker"]), ("Codex (gpt-6.3-astra)", "Antigravity (gemini-4-neon)"))
        self.assertEqual(self.told, [])
        self.assertTrue(any("Antigravity" in line and "offline" in line for line in self.said))
        self.assertGreaterEqual(clock[0], 1000.0 + give.PAUSE)

        with self.assertRaises(give.AgentError):
            self.go(Player(fence=True), Player(fence=True), Player(fence=offline))
        with self.assertRaises(give.AgentError):
            self.go(Player(fence=offline), Player(fence=offline), Player(fence=True))
        with self.assertRaises(give.AgentError):
            self.go(Player(fence=False), Player(fence=offline), Player(fence=True))

    def test_now_refreshes_stale_plan_every_ten_minutes_and_ignores_errors(self):
        clock, calls, codex_calls = [1000.0], [], []
        answers = [{"week": {"used": 95, "until": 9000}}, {"week": {"used": 20, "until": 9000}}]

        def agy_now():
            calls.append(clock[0])
            return answers[min(len(calls) - 1, len(answers) - 1)]

        def codex_now():
            codex_calls.append(clock[0])
            if len(codex_calls) > 1:
                raise give.AgentError("usage timed out")
            return {}

        with give.books() as book:
            book["plan"] = {"Codex": {"week": {"used": 30, "until": 9000}}, "Antigravity": {"week": {"used": 10, "until": 9000}}}

        def step(advance):
            def turn(folder):
                clock[0] += advance
                makes()(folder)
            return turn

        codex = Player(step(60), step(600), name="Codex", model="gpt-6.3-astra", now=codex_now)
        agy = Player(makes(), name="Antigravity", model="gemini-4-neon", now=agy_now)
        checker = Player(*[says("PASS")] * 3, name="Codex", model="gpt-6.2-astra")
        with mock.patch.object(give.time, "time", lambda: clock[0]):
            self.go(codex, agy, checker)
        self.assertEqual(calls, [1000.0, 1660.0])  # asked at start, skipped after 60s, asked again after PAUSE
        self.assertEqual(codex_calls, [1000.0, 1660.0])
        self.assertEqual([self.job(f"ann-{name}-7")["maker"] for name in ("one", "two", "three")],
                         ["Codex (gpt-6.3-astra)", "Codex (gpt-6.3-astra)", "Antigravity (gemini-4-neon)"])
        with give.books() as book:
            self.assertEqual((book["plan"]["Codex"]["week"]["used"], book["plan"]["Antigravity"]["week"]["used"]), (30, 20))


class Words(unittest.TestCase):
    def test_amounts(self):
        for words, tokens in (("100M", 100_000_000), ("1亿", 100_000_000), ("5000万", 50_000_000), ("2.5m", 2_500_000), ("300,000", 300_000)):
            self.assertEqual(give.amount(words), tokens)
        with self.assertRaises(SystemExit):
            give.amount("a lot")


if __name__ == "__main__":
    unittest.main()
