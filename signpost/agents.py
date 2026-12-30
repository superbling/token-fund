"""Run an AI agent on one folder, without a person and without the owner's sign-ins, and count what it used.

Everything the agent runs happens inside its own sandbox, set so that it can write to that folder alone and cannot read the
owner's home folder, the keychain or the agent's own sign-in. The network stays open, because builds fetch things.
"""
import atexit
import contextlib
import dataclasses
import json
import os
import pathlib
import platform
import signal
import subprocess
import sys
import tempfile
import threading
import time

# Tools people keep in their home folder: the programs are let in, not the settings and secrets beside them.
TOOLS = (".cargo/bin", ".rustup", ".nvm", ".fnm", ".volta", ".bun/bin", ".deno/bin", ".pyenv", ".rbenv", ".asdf", ".sdkman", ".local/bin", ".local/share/uv",
         ".local/share/mise", ".juliaup", ".ghcup", "go/bin")
SYSTEM = {"Darwin": ("/opt/homebrew", "/usr/local", "/Library/Developer", "/Library/Java", "/Applications/Xcode.app"), "Linux": ("/opt", "/usr/local", "/home/linuxbrew")}

# What common build tools take as the number of cores. Not every tool asks here, so the agent is told as well.
CORES = ("CARGO_BUILD_JOBS", "RUST_TEST_THREADS", "CMAKE_BUILD_PARALLEL_LEVEL", "GOMAXPROCS", "DOTNET_PROCESSOR_COUNT", "PYTEST_XDIST_AUTO_NUM_WORKERS")

# Looking in on a slow test run once a minute was two fifths of what checking a change used.
WAIT = """

Every call you make is paid for again with all you have read so far. So put what belongs together into one call, and wait for a build or a test run to its end in one go, not by looking in on it: an empty `write_stdin` waits up to 300000 ms at a time, and a script in `exec` can repeat that until the command has ended, while `wait` with a `yield_time_ms` of 1800000 waits for the script. Look in after five minutes only on one that fetches or unpacks something, which may hang for good: `playwright install` older than 1.60 does so on Node 26 once it has fetched the browser, and `unzip` then does the rest.
"""


class AgentError(RuntimeError):
    """What went wrong, and what had been used by then."""

    def __init__(self, words, tokens=0):
        super().__init__(words)
        self.tokens = tokens


@dataclasses.dataclass
class Run:
    tokens: int
    said: str
    cut: bool  # stopped by us, because the plan was nearly used up


WORKING, GATE = set(), threading.Lock()  # the agents at work, each a process group of its own


def end_together():
    """Told to end, end by way of the code and take every agent at work along, so that none goes on using the plan."""
    def end():
        GATE.acquire()  # and never given back: no other begins
        for group in WORKING:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(group, signal.SIGKILL)
    atexit.register(end)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))


def quoted(value):
    return json.dumps(str(value))


class Codex:
    """OpenAI Codex, on the plan it is signed in to."""
    name = "Codex"

    def __init__(self, model="gpt-6.3-astra", effort="high", line=95, cores=None):
        self.model, self.effort, self.line, self.cores = model, effort, line, cores
        self.home = pathlib.Path(os.environ.get("CODEX_HOME") or pathlib.Path.home() / ".codex")

    def options(self, folder):
        home = pathlib.Path.home()
        open_paths = [path for path in SYSTEM.get(platform.system(), ()) if os.path.exists(path)] + [str(home / tool) for tool in TOOLS if (home / tool).exists()]
        files = ",".join([':root="deny"'.replace(":root", '":root"'), '":minimal"="read"'] + [f'{quoted(path)}="read"' for path in open_paths])
        own = {"PATH": os.environ["PATH"], "HOME": folder / ".home", "TMPDIR": folder / ".tmp", "LANG": os.environ.get("LANG", "en_US.UTF-8")}
        if (home / ".rustup").exists():
            own["RUSTUP_HOME"] = home / ".rustup"
        if self.cores:
            own.update(dict.fromkeys(CORES, self.cores))
        settings = ['default_permissions="fund"', f'permissions.fund={{extends=":workspace",filesystem={{{files}}},network={{enabled=true}}}}',
                    'shell_environment_policy={inherit="none",set={' + ",".join(f"{key}={quoted(value)}" for key, value in own.items()) + "}}"]
        return [part for setting in settings for part in ("-c", setting)]

    def fence_holds(self):
        """Try to read a file in the home folder from inside. Nothing is run for a stranger before this has failed."""
        with tempfile.TemporaryDirectory(prefix=".token-fund-", dir=pathlib.Path.home()) as hidden, tempfile.TemporaryDirectory() as folder:
            secret, inside = pathlib.Path(hidden) / "secret", pathlib.Path(folder).resolve()
            secret.write_text("secret")
            look = lambda path: subprocess.run(["codex", "sandbox", *self.options(inside), "/bin/cat", str(path)], cwd=inside, capture_output=True, text=True)
            (inside / "open").write_text("open")
            return look(inside / "open").stdout == "open" and "secret" not in look(secret).stdout

    def plan(self, thread):
        """What is used up of the plan, as the service last told this session: percent and when it starts anew."""
        logs = sorted((self.home / "sessions").glob(f"*/*/*/rollout-*{thread}.jsonl"))
        found = None
        for line in logs[-1].read_text(encoding="utf-8", errors="replace").splitlines() if logs else ():
            if '"rate_limits"' in line:
                try:
                    found = json.loads(line)["payload"]["rate_limits"] or found
                except (ValueError, KeyError, TypeError):
                    continue
        # Smaller plans have a window of hours and one of a week, larger ones only the week.
        windows = [found[key] for key in ("primary", "secondary") if found and found.get(key)]
        return {"week" if window["window_minutes"] >= 1440 else "hours": {"used": window["used_percent"], "until": window["resets_at"]} for window in windows}

    def run(self, folder, prompt, told=None):
        """told is called with the state of the plan whenever there is news of it."""
        folder = pathlib.Path(folder).resolve()
        prompt += WAIT
        if self.cores:
            prompt += f"\n\nSomebody works on this computer meanwhile. Run one build or one test run at a time, never two side by side, each on at most {self.cores} cores, as with `-j{self.cores}`.\n"
        for name in (".home", ".tmp"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        command = ["codex", "exec", "--json", "--skip-git-repo-check", "--ignore-user-config", "-C", str(folder), "-m", self.model,
                   "-c", f"model_reasoning_effort={quoted(self.effort)}", "-c", 'approval_policy="never"', *self.options(folder), "-"]
        with GATE:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", start_new_session=True)
            WORKING.add(process.pid)
        state = {"thread": None, "cut": False, "over": False}

        def watch():
            while not state["over"]:
                time.sleep(15)
                plan = self.plan(state["thread"]) if state["thread"] else {}
                if plan and told:
                    told(plan)
                if any(part["used"] >= self.line for part in plan.values()) and not state["over"]:
                    state["cut"] = True
                    os.killpg(process.pid, signal.SIGTERM)
                    return

        def feed():
            process.stdin.write(prompt)
            process.stdin.close()

        errors = []
        for work in (watch, feed, lambda: errors.extend(process.stderr)):
            threading.Thread(target=work, daemon=True).start()
        tokens, said, failed = 0, "", None
        try:
            for line in process.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get("type") == "thread.started":
                    state["thread"] = event["thread_id"]
                elif event.get("type") == "turn.completed":
                    tokens += event["usage"]["input_tokens"] + event["usage"]["output_tokens"]
                    failed = None  # a connection that broke on the way and came back is told as an error too
                elif event.get("type") in ("turn.failed", "error"):
                    failed = (event.get("error") or {}).get("message") or event.get("message")
                elif event.get("type") == "item.completed" and event["item"].get("type") == "agent_message":
                    said = event["item"].get("text", "")
            code = process.wait()
        finally:
            state["over"] = True
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)  # nothing it started may go on writing while its work is looked at
            with GATE:
                WORKING.remove(process.pid)
        if state["thread"]:
            plan = self.plan(state["thread"])
            if plan and told:
                told(plan)
            tokens = tokens or self.counted(state["thread"])
        if not state["cut"] and (failed or code):
            raise AgentError(failed or "".join(errors)[-600:] or f"codex ended with {code}", tokens)
        return Run(tokens, said, state["cut"])

    def counted(self, thread):
        """Tokens of a run that was cut short, from its own log."""
        logs, total = sorted((self.home / "sessions").glob(f"*/*/*/rollout-*{thread}.jsonl")), 0
        for line in logs[-1].read_text(encoding="utf-8", errors="replace").splitlines() if logs else ():
            if '"total_token_usage"' in line:
                try:
                    total = json.loads(line)["payload"]["info"]["total_token_usage"]["total_tokens"]
                except (ValueError, KeyError, TypeError):
                    continue
        return total


AGENTS = {"codex": Codex}


def agent(words, **more):
    """codex, codex:gpt-6.3-astra or codex:gpt-6.3-astra:high"""
    kind, *rest = words.split(":")
    if kind not in AGENTS:
        raise AgentError(f"Only {', '.join(AGENTS)} can be run without a person so far, not {kind}")
    return AGENTS[kind](*rest, **more)
