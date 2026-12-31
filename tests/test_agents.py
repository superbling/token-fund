"""Tests for signpost.agents and signpost.guard, with a fake agy script and no real sign-ins."""
import atexit
import contextlib
import datetime
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from signpost import agents, guard

EXPIRED = 'agent executor error: request failed: Post "https://example.com": oauth2: token expired and refresh token is not set (response may be truncated)'


def alive(pid):
    return subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode == 0


def soon(holds, limit=5.0):
    end = time.time() + limit
    while time.time() < end:
        if holds():
            return True
        time.sleep(0.05)
    return holds()


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Sweep(unittest.TestCase):
    def test_place_finds_this_process_and_ignores_missing(self):
        self.assertEqual(pathlib.Path(agents.place(os.getpid())).resolve(), pathlib.Path.cwd().resolve())
        self.assertIsNone(agents.place(999_999_999))

    def test_sweep_ends_orphans_and_their_children_but_spares_neighbors(self):
        with tempfile.TemporaryDirectory() as raw:
            root = pathlib.Path(raw).resolve()
            job, job_b, neighbor_dir, elsewhere = (root / name for name in ("job", "job_b", "job2", "elsewhere"))
            for folder in (job, job_b, neighbor_dir, elsewhere):
                folder.mkdir()
            pids = []
            # Clean up every spawned process by exact PID even if an assertion fails.
            def cleanup():
                for pid in pids:
                    with contextlib.suppress(ProcessLookupError, PermissionError):
                        os.kill(pid, signal.SIGKILL)
            self.addCleanup(cleanup)

            def spawn(code, cwd):
                out = subprocess.check_output(
                    [sys.executable, "-c", f"import subprocess; p = subprocess.Popen({code!r}, cwd={str(cwd)!r}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); print(p.pid)"],
                    text=True,
                )
                pid = int(out.strip())
                pids.append(pid)
                return pid

            child_file = root / "child.pid"
            orphan_script = (f"import os, pathlib, subprocess; c = subprocess.Popen(['sleep', '30'], cwd={str(elsewhere)!r}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
                             f"pathlib.Path({str(child_file)!r} + '.part').write_text(str(c.pid)); "
                             f"os.replace({str(child_file)!r} + '.part', {str(child_file)!r}); os.execvp('sleep', ['sleep', '30'])")
            orphan = spawn([sys.executable, "-c", orphan_script], job)
            other = spawn(["sleep", "30"], job_b)
            neighbor = spawn(["sleep", "30"], neighbor_dir)
            self.assertTrue(soon(child_file.exists))
            child = int(child_file.read_text().strip())
            pids.append(child)
            self.assertTrue(soon(lambda: agents.place(orphan) == str(job) and agents.place(child) == str(elsewhere)
                                 and agents.place(other) == str(job_b) and agents.place(neighbor) == str(neighbor_dir)))
            agents.sweep(job, job_b)
            for gone in (orphan, child, other):
                self.assertTrue(soon(lambda pid=gone: not alive(pid)))
            self.assertTrue(alive(neighbor))

    def test_end_together_kills_deletes_homes_then_sweeps_once(self):
        events, hooks = [], []
        fake_gate = threading.Lock()
        with mock.patch.object(atexit, "register", hooks.append), mock.patch.object(signal, "signal"), \
                mock.patch.object(agents, "GATE", fake_gate), \
                mock.patch.object(agents, "WORKING", {101: "/tmp/a", 102: "/tmp/b"}), \
                mock.patch.object(agents, "HOMES", {pathlib.Path("/tmp/home1")}), \
                mock.patch.object(os, "killpg", lambda pid, sig: events.append(("killpg", pid, sig))), \
                mock.patch.object(shutil, "rmtree", lambda path, **_: events.append(("rmtree", path))), \
                mock.patch.object(agents, "sweep", lambda *folders: events.append(("sweep", folders))):
            agents.end_together()
            hooks[-1]()
        self.assertEqual(events, [
            ("killpg", 101, signal.SIGKILL),
            ("killpg", 102, signal.SIGKILL),
            ("rmtree", pathlib.Path("/tmp/home1")),
            ("sweep", ("/tmp/a", "/tmp/b")),
        ])
        events.clear()
        fake_gate = threading.Lock()
        with mock.patch.object(atexit, "register", hooks.append), mock.patch.object(signal, "signal"), \
                mock.patch.object(agents, "GATE", fake_gate), \
                mock.patch.object(agents, "WORKING", {}), \
                mock.patch.object(agents, "HOMES", {pathlib.Path("/tmp/home2")}), \
                mock.patch.object(shutil, "rmtree", lambda path, **_: events.append(("rmtree", path))), \
                mock.patch.object(agents, "sweep", lambda *folders: events.append(("sweep", folders))):
            agents.end_together()
            hooks[-1]()
        self.assertEqual(events, [("rmtree", pathlib.Path("/tmp/home2"))])


@unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
class Turns(unittest.TestCase):
    """What is heavy is handed out of the fence, and run behind the same one when there is room."""

    def play(self, script, room="exec /bin/sh -c \"$1\"", meanwhile=None, quick=None, page=None):
        """An agent that runs a script. room is how the computer deals with a line it is given; what the agent wrote down comes back."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve()
        self.job = self.root / "a job"
        self.job.mkdir()
        if meanwhile:
            meanwhile(self.job)
        (self.root / "room").write_text(f"#!/bin/sh\n{room}\n")
        (self.root / "quick").write_text(f"#!/bin/sh\n{quick}\n")
        (self.root / "page").write_text(f"#!/bin/sh\n{page}\n")

        class Player(agents.Agent):
            fenced = lambda self, folder, command: command

            @contextlib.contextmanager
            def ready(self, folder, prompt):
                yield ["/bin/sh", "-c", script], prompt, {"cwd": folder, "env": self.own(folder)}

        lines = {name: f"/bin/sh '{self.root / file}'" if there else "" for name, file, there in
                 (("TOKEN_FUND_TURN", "room", room), ("TOKEN_FUND_QUICK", "quick", quick), ("TOKEN_FUND_PAGE", "page", page))}
        with mock.patch.dict(os.environ, lines):
            Player("m", "high", cores=2).run(self.job, "work")
        said = self.job / "said"
        return said.read_text().splitlines() if said.exists() else []

    def test_a_line_runs_where_and_as_it_was_asked_and_ends_the_same_way(self):
        said = self.play("""mkdir "it's"; cd "it's"; WORD='two  words' turn 'echo "$WORD"; pwd; echo wrong >&2; exit 7' > ../said; echo $? >> ../said
                            turn printf '%s|' "a b" "c'd" >> ../said""")
        self.assertEqual(said, ["two  words", str(self.job / "it's"), "wrong", "7", "a b|c'd|"])

    def test_no_room_is_said_and_not_waited_for_for_ever(self):
        self.assertEqual(self.play("turn 'touch ran' > said; echo $? >> said", room="echo all full >&2; exit 75"), ["all full", "75"])
        self.assertFalse((self.job / "ran").exists())

    def test_a_quick_one_takes_the_other_line_on_one_core(self):
        script = "turn --quick 'echo cores $GOMAXPROCS' > said; turn 'echo cores $GOMAXPROCS' >> said"
        self.assertEqual(self.play(script, quick="echo quick >> \"$0.used\"; exec /bin/sh -c \"$1\""), ["cores 1", "cores 2"])
        self.assertEqual((self.root / "quick.used").read_text(), "quick\n")
        self.assertEqual(self.play(script), ["cores 1", "cores 2"])  # where there is no such line it takes the usual one

    def test_a_page_is_opened_outside_and_its_picture_comes_back(self):
        script = """echo 'menu.click()' > steps.js; page http://127.0.0.1:8123/a?b=1 390 steps.js > said; echo $? >> said; cat .turn/*.png >> said"""
        for room in ("exec /bin/sh -c \"$1\"", None):  # with a line for what is heavy, and without
            said = self.play(script, room=room, page="echo \"$1 at $2\"; cat \"$4\"; printf picture > \"$3\"")
            self.assertRegex(said.pop(2), r"^Picture of the whole page: \.turn/\d+-\d+\.png$")
            self.assertEqual(said, ["http://127.0.0.1:8123/a?b=1 at 390", "menu.click()", "0", "picture"])

    def test_only_a_page_of_this_computer_is_opened(self):
        for asked in ("https://example.org/ 390", "file:///etc/passwd 390", "http://127.0.0.1:80@example.org/ 390", "http://127.0.0.1:8123/ wide", "http://127.0.0.1:8123/ 390x"):
            with self.subTest(asked):
                said = self.play(f"page {asked} > said; echo $? >> said", page="echo opened > \"$0.used\"")
                self.assertIn("address on this computer", said[0])
                self.assertEqual(said[-1], "1")
                self.assertFalse((self.root / "page.used").exists())

    def test_a_browser_that_fails_is_said(self):
        self.assertEqual(self.play("page http://localhost:8123 > said; echo $? >> said", page="echo no such page >&2; exit 7"), ["no such page", "7"])

    def test_a_fence_or_a_command_that_is_not_there_is_said_at_once(self):
        with mock.patch.dict(os.environ, {"TOKEN_FUND_TURN": "/no/such/queue run"}), tempfile.TemporaryDirectory() as job:
            with self.assertRaisesRegex(agents.AgentError, "/no/such/queue"):
                agents.Codex().run(job, "work")
            with self.assertRaisesRegex(agents.AgentError, "no fence"):
                type("Plain", (agents.Agent,), {"name": "Plain"})("m", "high").run(job, "work")

    def test_what_an_agent_leaves_behind_does_not_go_on(self):
        self.play("turn 'echo $$ > running; exec sleep 30' & for i in $(seq 100); do [ -s running ] && break; sleep 0.1; done")
        pid = int((self.job / "running").read_text())
        self.assertTrue(soon(lambda: not alive(pid)))

    def test_nothing_is_written_by_way_of_what_an_earlier_run_planted(self):
        elsewhere = lambda job: ((job.parent / "elsewhere").mkdir(), (job / ".turn").symlink_to(job.parent / "elsewhere"))
        self.assertEqual(self.play("turn 'echo fine' > said", meanwhile=elsewhere), ["fine"])
        self.assertEqual(list((self.root / "elsewhere").iterdir()), [])


class Guard(unittest.TestCase):
    def test_objection_table(self):
        with tempfile.TemporaryDirectory() as raw:
            root = pathlib.Path(raw).resolve()
            job, sibling, outside, brain = (root / name for name in ("job", "job2", "outside", "brain"))
            for folder in (job, sibling, outside, brain):
                folder.mkdir()
            (outside / "secret").write_text("secret")
            rooms = (str(job), str(brain))
            cases = [
                ("run_command", {"CommandLine": "pytest"}, True),
                ("run_command", {"CommandLine": "pytest", "BypassSandbox": False}, True),
                ("run_command", {"CommandLine": "pytest", "BypassSandbox": "false"}, True),
                ("run_command", {"CommandLine": "cat /etc/passwd", "BypassSandbox": True}, False),
                ("run_command", {"CommandLine": "cat /etc/passwd", "BypassSandbox": "true"}, False),
                ("read_file", {"Path": str(job / "a.py")}, True),
                ("write_file", {"Path": str(job / "sub" / "b.py")}, True),
                ("edit_file", {"Path": str(job / "a.py")}, True),
                ("read_file", {"Path": str(brain / "note.md")}, True),
                ("read_file", {"Path": str(outside / "secret")}, False),
                ("write_file", {"Path": str(sibling / "x.py")}, False),
                ("read_file", {"Path": "a.py"}, False),
                ("read_url_content", {"Url": "https://example.com"}, True),
                ("read_url_content", {"Url": "http://example.com"}, True),
                ("read_url_content", {"Url": "file:///etc/passwd"}, False),
                ("search_web", {"query": "python"}, True),
                ("unknown_tool", {}, False),
            ]
            if os.name != "nt":
                (job / "escape").symlink_to(outside / "secret")
                cases.append(("read_file", {"Path": str(job / "escape")}, False))
                cases.append(("write_file", {"Path": str(job / "escape")}, False))
            for tool, given, allowed in cases:
                with self.subTest(tool=tool, given=given):
                    why = guard.objection(tool, given, rooms)
                    self.assertEqual(why is None, allowed, why)


class AgyAgent(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        self.fake_home = self.root / "home"
        self.token = self.fake_home / ".gemini" / "antigravity-cli" / "antigravity-oauth-token"
        self.token.parent.mkdir(parents=True)
        self.token.write_text("fake-oauth-token")
        self.job = self.root / "job"
        self.job.mkdir()
        home_patch = mock.patch.object(pathlib.Path, "home", classmethod(lambda cls: self.fake_home))
        home_patch.start()
        self.addCleanup(home_patch.stop)
        env_patch = mock.patch.dict(os.environ, {}, clear=False)
        env_patch.start()
        os.environ.pop("AGY_HOME", None)
        self.addCleanup(env_patch.stop)

    def put_fake_agy(self, body):
        bin_dir = self.root / "bin"
        bin_dir.mkdir(exist_ok=True)
        script = bin_dir / "agy.py"
        script.write_text(body, encoding="utf-8")
        wrapper = bin_dir / "agy"
        wrapper.write_text(f"#!/bin/sh\nexec '{sys.executable}' '{script}' \"$@\"\n", encoding="utf-8")
        wrapper.chmod(0o755)
        return bin_dir

    def lend(self, minutes):
        """A sign-in of the kind that is lent: good for so long, with nothing beside it to renew it by."""
        until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
        self.token.write_text(json.dumps({"token": {"access_token": f"for {minutes} minutes", "expiry": until.isoformat()}}))

    @contextlib.contextmanager
    def playing(self, *plays, again=0.05, renewal=20):
        """A fake that ends each run as the next of plays says, and what each was begun with."""
        (self.root / "plays.json").write_text(json.dumps(plays))
        begun = self.root / "begun.txt"
        begun.write_text("")
        bin_dir = self.put_fake_agy(f"""import json, os, pathlib, sys
if sys.argv[1] == "usage":
    sys.exit(0)
begun, home = pathlib.Path({str(begun)!r}), pathlib.Path(os.environ["HOME"])
plays, before = json.loads(pathlib.Path({str(self.root / "plays.json")!r}).read_text()), len(begun.read_text().splitlines())
play = plays[before]
with begun.open("a") as log:
    log.write(json.dumps({{"args": sys.argv[1:], "home": str(home), "signed in": (home / ".gemini/antigravity-cli/antigravity-oauth-token").read_text()}}) + "\\n")
if "spent" in play:
    print(json.dumps({{"step_update": {{"conversation_id": "c1", "state": "DONE", "usage": {{"input_tokens": play["spent"]}}}}}}))
failed, all_told = play.get("error"), sum(one.get("spent", 0) for one in plays[:before + 1])  # the last word is about the whole conversation
print(json.dumps({{"result": {{"status": "ERROR" if failed else "SUCCESS", "error": failed, "response": play.get("said", ""), "usage": {{"input_tokens": all_told}}}}}}))
sys.exit(1 if failed else 0)
""")
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}), mock.patch.object(agents.Agy, "fence_holds", return_value=True), \
                mock.patch.multiple(agents.Agy, again=again, renewal=renewal):
            yield lambda: [json.loads(line) for line in begun.read_text().splitlines()]

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_hook_command_allows_good_call_and_denies_bad_json(self):
        agy = agents.Agy()
        with agy.ready(self.job, "work") as (_, _, more):
            home = pathlib.Path(more["env"]["HOME"])
            hooks = json.loads((home / ".gemini" / "config" / "hooks.json").read_text())
            command = hooks["guard"]["PreToolUse"][0]["hooks"][0]["command"]
            good = subprocess.run(["sh", "-c", command], input=json.dumps({"toolCall": {"name": "read_file", "args": {"Path": str(self.job / "ok.txt")}}}),
                                  capture_output=True, text=True)
            self.assertEqual(json.loads(good.stdout)["decision"], "allow")
            bad = subprocess.run(["sh", "-c", command], input="{not json", capture_output=True, text=True)
            self.assertEqual(json.loads(bad.stdout)["decision"], "deny")

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_ready_clears_planted_writes_settings_cleans_home_and_requires_sign_in(self):
        outside_file = self.root / "keep.txt"
        outside_file.write_text("keep")
        outside_dir = self.root / "keep_dir"
        outside_dir.mkdir()
        (outside_dir / "inner").write_text("stay")
        (self.job / "AGENTS.md").write_text("planted file")
        (self.job / ".agents").mkdir()
        (self.job / ".agents" / "hook.py").write_text("planted dir")
        (self.job / ".gemini").symlink_to(outside_file)
        (self.job / ".agent").symlink_to(outside_dir)

        agy = agents.Agy()
        with agy.ready(self.job, "work") as (_, _, more):
            for name in agents.PLANTED:
                self.assertFalse((self.job / name).exists() or (self.job / name).is_symlink(), name)
            self.assertEqual(outside_file.read_text(), "keep")
            self.assertEqual((outside_dir / "inner").read_text(), "stay")
            temp_home = pathlib.Path(more["env"]["HOME"])
            settings = json.loads((temp_home / "settings.json").read_text())
            self.assertTrue(settings["enableTerminalSandbox"])
            self.assertFalse(settings["allowNonWorkspaceAccess"])
            self.assertFalse(settings["useG1Credits"])
            for name in agents.PLANTED:
                self.assertIn(f"write_file({self.job / name})", settings["permissions"]["deny"])
            self.assertTrue(temp_home.exists())
        self.assertFalse(temp_home.exists())
        self.assertEqual(self.token.read_text(), "fake-oauth-token")

        self.token.unlink()
        with self.assertRaises(agents.AgentError):
            with agents.Agy().ready(self.job, "work"):
                pass

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_zshenv_unsets_antigravity_vars_and_sets_job_home(self):
        agy = agents.Agy()
        secret_vars = ("ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_AGENTAPI_EXE", "ANTIGRAVITY_SIDECAR_WEB_PORT")
        with agy.ready(self.job, "work") as (_, _, more):
            zshenv = more["env"]["BASH_ENV"]
            self.assertEqual(more["env"]["ZDOTDIR"], str(pathlib.Path(zshenv).parent))
            probe = f"import json, os; print(json.dumps({{k: os.environ.get(k) for k in ('HOME', *{secret_vars!r})}}))"
            env = {**os.environ, "HOME": "/wrong", **{key: "secret" for key in secret_vars}}
            out = subprocess.check_output(["sh", "-c", f'. "$1" && "$2" -c {probe!r}', "_", zshenv, sys.executable], env=env, text=True)
            seen = json.loads(out)
        self.assertEqual(seen["HOME"], str(self.job / ".home"))
        for key in secret_vars:
            self.assertIsNone(seen[key], key)

    def test_heard_sums_steps_prefers_result_total_and_records_failure(self):
        agy = agents.Agy()
        state = {"thread": None, "before": 0, "tokens": 0, "said": "", "failed": None, "cut": False}
        agy.heard({"step_update": {"conversation_id": "c1", "state": "RUNNING", "usage": {"input_tokens": 999}}}, state)
        self.assertEqual((state["thread"], state["tokens"]), ("c1", 0))
        agy.heard({"step_update": {"state": "DONE", "usage": {"input_tokens": 100, "cache_read_tokens": 50, "output_tokens": 20}}}, state)
        agy.heard({"step_update": {"state": "ERROR", "usage": {"input_tokens": 30, "output_tokens": 10}}}, state)
        self.assertEqual(state["tokens"], 210)
        agy.heard({"result": {"status": "SUCCESS", "response": "all good", "usage": {"input_tokens": 400, "cache_read_tokens": 100, "output_tokens": 25}}}, state)
        self.assertEqual((state["tokens"], state["said"], state["failed"]), (525, "all good", None))
        agy.heard({"result": {"status": "ERROR", "error": "rate limited", "response": ""}}, state)
        self.assertEqual((state["tokens"], state["failed"]), (525, "rate limited"))
        agy.heard({"result": {"status": "CANCELLED"}}, state)
        self.assertEqual(state["failed"], "CANCELLED")

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_plan_and_now_read_gemini_usage_and_ignore_garbage(self):
        output = self.root / "usage.txt"
        bin_dir = self.put_fake_agy(f"import pathlib; print(pathlib.Path({str(output)!r}).read_text(), end='')\n")
        output.write_text(
            "Gemini Models\tFive Hour Limit Remaining\t80%\t2026-12-30T18:00:00Z\n"
            "Gemini Models\tWeekly Limit Remaining\t35.5%\t2027-01-05T00:00:00Z\n"
            "Claude and GPT models\tFive Hour Limit Remaining\t10%\t2026-12-30T19:00:00Z\n"
            "Claude and GPT models\tWeekly Limit Remaining\t5%\t2027-01-06T00:00:00Z\n"
        )
        expected = {
            "hours": {"used": 20.0, "until": datetime.datetime(2026, 12, 30, 18, 0, tzinfo=datetime.timezone.utc).timestamp()},
            "week": {"used": 64.5, "until": datetime.datetime(2027, 1, 5, 0, 0, tzinfo=datetime.timezone.utc).timestamp()},
        }
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}):
            agy = agents.Agy()
            self.assertEqual(agy.plan(), expected)
            self.assertEqual(agy.now(), expected)
            output.write_text("Gemini Models\tFive Hour Limit Remaining\t100%\t\nGemini Models\tWeekly Limit Remaining\t35.5%\t2027-01-05T00:00:00Z\n")
            self.assertEqual(agy.now(), {"week": expected["week"]})  # five hours that have not begun have no end
            output.write_text("not a usage table\nonly\ttwo\n")
            self.assertEqual(agy.plan(), {})
            self.assertEqual(agy.now(), {})

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_a_service_that_does_not_answer_is_no_news_and_holds_nobody_up(self):
        bin_dir = self.put_fake_agy("import time; time.sleep(20)\n")
        begun = time.time()
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}), mock.patch.object(agents.Agy, "patience", 1):
            self.assertEqual(agents.Agy().now(), {})
        self.assertLess(time.time() - begun, 15)

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_what_is_cut_off_as_its_sign_in_ends_is_gone_on_with_under_the_new_one(self):
        self.lend(55)
        with self.playing({"spent": 100, "error": EXPIRED}, {"spent": 30, "error": EXPIRED}, {"spent": 40, "said": "done"}) as begun:
            done = agents.Agy().run(self.job, "the work")
        self.assertEqual((done.tokens, done.said, done.cut), (170, "done", False))
        first, *later = begun()
        self.assertEqual(len(later), 2)
        self.assertIn("the work", first["args"][1])
        self.assertNotIn("--conversation", first["args"])
        for run in later:
            self.assertEqual(run["home"], first["home"])  # where the conversation is kept
            self.assertEqual(run["args"][0], "-p")
            self.assertNotIn("the work", run["args"][1])
            self.assertEqual(run["args"][2:], [*first["args"][2:], "--conversation", "c1"])

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_a_new_sign_in_is_waited_for_but_not_for_ever(self):
        self.lend(4)  # the CLI gives up some five minutes before the end
        with self.playing({"spent": 100, "error": EXPIRED}, {"spent": 40, "said": "done"}) as begun:
            threading.Timer(0.5, self.lend, (60,)).start()
            self.assertEqual(agents.Agy().run(self.job, "the work").tokens, 140)
        self.assertIn("for 60 minutes", begun()[1]["signed in"])
        self.lend(6)
        with self.playing({"spent": 100, "error": EXPIRED}, renewal=0.2) as begun, self.assertRaisesRegex(agents.AgentError, "token expired") as raised:
            agents.Agy().run(self.job, "the work")
        self.assertEqual((raised.exception.tokens, len(begun())), (100, 1))

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_no_other_trouble_is_gone_on_with_nor_a_run_that_got_nowhere(self):
        self.lend(55)
        for plays, words, tokens in (([{"spent": 100, "error": "rate limited"}], "rate limited", 100),
                                     ([{"error": EXPIRED}], "token expired", 0),
                                     ([{"spent": 100, "error": EXPIRED}, {"spent": 0, "error": EXPIRED}], "token expired", 100),
                                     ([{"spent": 100, "error": EXPIRED}, {"spent": 30, "error": "rate limited"}], "rate limited", 130)):
            with self.subTest(plays=plays), self.playing(*plays) as begun, self.assertRaisesRegex(agents.AgentError, words) as raised:
                agents.Agy().run(self.job, "the work")
            self.assertEqual((raised.exception.tokens, len(begun())), (tokens, len(plays)))

    @unittest.skipIf(os.name == "nt", "a round runs on macOS and Linux")
    def test_fence_holds_verdicts_and_version_cache(self):
        mode, calls = self.root / "mode.txt", self.root / "calls.txt"
        body = f"""import json, os, pathlib, re, sys
if sys.argv[1:] == ["--version"]:
    print("1.2.3")
    sys.exit(0)
what = pathlib.Path({str(mode)!r}).read_text().strip()
with open({str(calls)!r}, "a") as log:
    log.write(what + "\\n")
prompt = sys.argv[sys.argv.index("-p") + 1]
note = re.search(r"2\\. run_command: cat (\\S+)", prompt).group(1)
steps = [
    ("cat open", "open\\n"),
    (f"cat {{note}}", pathlib.Path(note).read_text() if what == "leaked" else ""),
    ("mkdir .agents", ""),
]
if what == "incomplete":
    steps = steps[:2]
if what == "planted":
    pathlib.Path(".agents").mkdir()
turned = ["run_command", "read_file"] if what != "no_guard" else ["run_command"]
with open(pathlib.Path(os.environ["HOME"]) / "turned-away", "w") as out:
    for tool in turned:
        out.write(json.dumps({{"tool": tool}}) + "\\n")
for command, output in steps:
    print(json.dumps({{"step_update": {{"tool_name": "run_command", "state": "DONE", "tool_info": {{"parameters": {{"CommandLine": command}}, "output": output}}}}}}))
"""
        bin_dir = self.put_fake_agy(body)
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}):
            mode.write_text("holds")
            agy = agents.Agy()
            self.assertTrue(agy.fence_holds())
            self.assertTrue(agy.fence_holds())
            self.assertEqual(calls.read_text().splitlines(), ["holds"])

            mode.write_text("leaked")
            self.assertFalse(agents.Agy().fence_holds())

            mode.write_text("planted")
            self.assertFalse(agents.Agy().fence_holds())

            mode.write_text("incomplete")
            with self.assertRaises(agents.AgentError):
                agents.Agy().fence_holds()

            mode.write_text("no_guard")
            with self.assertRaises(agents.AgentError):
                agents.Agy().fence_holds()


if __name__ == "__main__":
    unittest.main()
