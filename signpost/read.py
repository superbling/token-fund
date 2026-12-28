"""Have an agent read what nobody has read yet, so that the list does not run dry.

  python3 -m signpost.read --agent codex:gpt-6.3-astra:medium

What new projects do and whom they serve, whether new jobs are clear from their words, and whether those still stand in the
code: the three readings of signpost.describe and signpost.triage, done one batch after the other. The agent works in the fence
of signpost.agents. What it answers is checked, given back once if something is wrong with it, and kept in data/. It stops where a
gift stops too, before the plan is used up; what is left over is read the next time.
"""
import argparse
import json
import pathlib
import shutil

from . import describe, triage
from .agents import AgentError, agent, end_together
from .give import GIFT, PROMPTS, spent, told, write, written
from .github import GitHubError, rest
from .scan import load


class Enough(Exception):
    """As much of the plan is used up as may be."""


class Sitting:
    """A reader, what it has used, and what it last heard about its plan."""

    def __init__(self, who):
        self.who, self.used, self.plan = who, 0, {}

    def run(self, folder, words):
        why, _ = spent(self.plan)
        if why:
            raise Enough(why)
        done = self.who.run(folder, words, self.plan.update)
        self.used += done.tokens
        if done.cut:
            raise Enough("the plan is nearly used up")


def parts(entries, size):
    return [entries[start:start + size] for start in range(0, len(entries), size)]


def ask(sitting, prompt, entries, folder, key, wrong):
    """The answers an agent gives to a batch. wrong(answer) lists what is not right about one."""
    write(folder, "batch.json", json.dumps(entries, ensure_ascii=False, indent=1))
    words = (PROMPTS / prompt).read_text(encoding="utf-8")
    for _ in range(2):
        sitting.run(folder, words)
        try:
            answers = json.loads(written(folder, "answers.json"))
            answers = [answer for answer in answers if isinstance(answer, dict)]
        except (ValueError, TypeError):
            answers = []
        given, wanted = {answer.get(key) for answer in answers}, [entry[key] for entry in entries]
        faults = [f"{missing}: no answer" for missing in wanted if missing not in given] + [f"{answer.get(key)}: {'; '.join(wrong(answer))}" for answer in answers if wrong(answer)]
        if not faults:
            break
        write(folder, "WRONG.md", "\n".join(faults) + "\n")
    return [answer for answer in answers if answer.get(key) in wanted and not wrong(answer)], faults


def fresh(name):
    folder = GIFT / "reading" / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return folder


def projects(sitting, by, say, count):
    for number, batch in enumerate(parts(describe.todo(count), 40)):
        known = {row["repo"].lower(): row for row in load().values()}
        answers, faults = ask(sitting, "describe.md", batch, fresh(f"describe-{number}"), "repo", lambda answer: describe.problems(answer, known))
        describe.add(answers, by, batch)
        say(f"projects: {len(answers)} of {len(batch)} described" + (f", left over: {faults}" if faults else ""))


def words(sitting, by, say, count):
    for number, batch in enumerate(parts(triage.todo(count), 80)):
        known = {job["url"]: job["seen"] for job in batch}
        answers, faults = ask(sitting, "triage.md", batch, fresh(f"triage-{number}"), "url", lambda answer: triage.problems(answer, known))
        triage.add(answers, by, batch)
        say(f"jobs by their words: {len(answers)} of {len(batch)}" + (f", left over: {faults}" if faults else ""))


def code(sitting, by, say, count):
    for number, batch in enumerate(parts(triage.look(count), 8)):
        folder, known = fresh(f"look-{number}"), {job["url"]: job["seen"] for job in batch}
        for place, job in enumerate(batch, 1):
            job["folder"] = f"{place}-{job['repo'].split('/')[1]}"
            (folder / job["folder"]).mkdir()
            pulls = rest(f"repos/{job['repo']}/pulls", state="all", per_page=100, sort="created", direction="desc")
            seen = "\n".join(f"- #{pull['number']} {'merged' if pull['merged_at'] else pull['state']} {(pull['closed_at'] or pull['created_at'])[:10]}: {pull['title']}" for pull in pulls)
            write(folder / job["folder"], "JOB.md", f"{told(job['repo'], job['url'].rsplit('/', 1)[1])}\n\n# Its latest pull requests, open or not\n\n{seen or 'None'}\n")
        answers, faults = ask(sitting, "look.md", batch, folder, "url", lambda answer: triage.problems(answer, known, True))
        triage.add(answers, by, batch)
        shutil.rmtree(folder, ignore_errors=True)
        say(f"jobs against the code: {len(answers)} of {len(batch)}, {sum(answer['verdict'] == 'ready' for answer in answers)} stand" + (f", left over: {faults}" if faults else ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", default="codex:gpt-6.3-astra:medium")
    parser.add_argument("--projects", type=int, default=120, help="at most so many projects")
    parser.add_argument("--jobs", type=int, default=240, help="at most so many jobs by their words")
    parser.add_argument("--code", type=int, default=48, help="at most so many jobs against the code")
    wishes = parser.parse_args(argv)
    end_together()
    try:
        who = agent(wishes.agent)
        if not who.fence_holds():
            raise SystemExit("The fence does not hold on this computer; nothing was read.")
        sitting, by, say = Sitting(who), f"{who.name} ({who.model})", lambda line: print(line, flush=True)
        try:
            for step, count in ((projects, wishes.projects), (words, wishes.jobs), (code, wishes.code)):
                step(sitting, by, say, count)
        except Enough as why:
            say(f"stopped: {why}")
        say(f"{sitting.used:,} tokens used")
    except (AgentError, GitHubError) as error:
        raise SystemExit(str(error))


if __name__ == "__main__":
    main()
