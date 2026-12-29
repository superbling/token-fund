"""Read every job before it goes on the list, twice.

A “help wanted” label says that help was wanted once. Whether the job can still be done, by someone who does not know the
project, takes reading. First only the words of the issue, many to a batch: that weeds out most. Then what is left is held
against the code as it is today, because half of what sounds open was settled long ago, or has a pull request nobody linked.
Like describing, this is work for a reader: an agent reads a batch, a person looks it over, and the verdicts are kept in
data/triaged.json. Only a job that passed both is offered, and one that changes starts again.

  python3 -m signpost.triage todo --count 150 --out batch.json       jobs nobody has read yet, with their discussion
  python3 -m signpost.triage look --count 12 --out batch.json        jobs that sound ready and wait for a look at the code
  python3 -m signpost.triage add answers.json --batch batch.json --by "Claude Code"     check verdicts and keep them
"""
import argparse
import datetime
import json
import platform
import re
import shutil
import subprocess

from . import DATA
from .github import graphql
from .describe import described, plain
from .rate import GRADES, answers_soon, rate, soonest
from .scan import load

VERDICTS = {
    "ready": "clear, still wanted, and can be finished without asking anyone",
    "decision": "waits for a decision of the project's own people",
    "stale": "settled, overtaken, or could not be reproduced",
    "unclear": "says too little to start from",
    "big": "more than one sitting of work",
    "access": "needs hardware, accounts, data or people a donor does not have",
    "refused": "the text says that help made with AI is not wanted here, even if only in a note to AI agents",
}
# What a job needs to be built and tested, and the commands that show a machine has it.
TOOLS = {
    "python": ["python3"], "node": ["node", "npm"], "go": ["go"], "rust": ["cargo"], "java": ["java"], "dotnet": ["dotnet"], "ruby": ["ruby", "bundle"],
    "php": ["php", "composer"], "r": ["Rscript"], "julia": ["julia"], "c": ["cc", "make"], "swift": ["swift"], "haskell": ["ghc"], "elixir": ["mix"],
    "perl": ["perl"], "clojure": ["clojure"], "scala": ["sbt"], "dart": ["dart"], "lua": ["lua"], "docker": ["docker"], "latex": ["latexmk"], "shell": ["bash"],
    "android": ["adb"], "mac": [], "linux": [], "windows": [],
}
NEEDS = (*TOOLS, "none", "other")
SYSTEMS = {"mac": "Darwin", "linux": "Linux", "windows": "Windows"}


def machine():
    """The tools this computer has."""
    found = {tool for tool, commands in TOOLS.items() if commands and all(shutil.which(command) for command in commands)}
    found |= {tool for tool, system in SYSTEMS.items() if platform.system() == system}
    # macOS ships a java that only says there is none, and docker is of no use while its service is off.
    for tool, probe in (("java", ["java", "-version"]), ("docker", ["docker", "info"])):
        if tool in found:
            try:
                works = subprocess.run(probe, capture_output=True, timeout=15).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                works = False
            if not works:
                found.discard(tool)
    return found


def can(needs, tools):
    return all(need == "none" or need in tools for need in needs)


def triaged():
    path = DATA / "triaged.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def sort_doors(row, read):
    """Jobs that may be offered, and why the others are not."""
    ready, others = [], []
    for door in row["doors"]:
        verdict = read.get(door["url"])
        if not verdict or verdict["seen"] != door["updated"]:
            others.append({"number": door["number"], "why": "unread"})
        elif verdict["verdict"] != "ready":
            others.append({"number": door["number"], "why": verdict["verdict"]})
        elif not verdict.get("looked"):
            others.append({"number": door["number"], "why": "unchecked"})
        else:
            ready.append({**door, "job": verdict["en"], "job_zh": verdict["zh"], "needs": verdict["needs"], "found": verdict["found"], "looked": verdict["looked"]})
    return ready, others


def discussion(doors, size=15):
    found = {}
    for start in range(0, len(doors), size):
        part = doors[start:start + size]
        fields = []
        for index, (repo, door) in enumerate(part):
            owner, name = repo.split("/")
            fields.append(f"i{index}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{issue(number:{door['number']}){{"
                          "bodyText authorAssociation comments(last:5){nodes{bodyText createdAt authorAssociation}}}}")
        answer = graphql("query{" + " ".join(fields) + "}")
        for index, (repo, door) in enumerate(part):
            issue = (answer.get(f"i{index}") or {}).get("issue")
            if issue:
                found[door["url"]] = {
                    "text": " ".join(issue["bodyText"].split())[:1100],
                    "comments": [f"{c['createdAt'][:10]} {c['authorAssociation'].lower()}: {' '.join(c['bodyText'].split())[:330]}" for c in issue["comments"]["nodes"]]}
    return found


def todo(count, per_project=5):
    read, about, waiting = triaged(), described(), []
    for row in soonest(load().values()):
        if rate(row, about.get(row["repo"].lower()))["grade"]:
            new = [d for d in row["doors"] if (read.get(d["url"]) or {}).get("seen") != d["updated"]]
            waiting += [(row, door) for door in new[:per_project]]
    part = waiting[:count]
    said = discussion([(row["repo"], door) for row, door in part])
    print(f"{len(waiting)} jobs nobody has read, {len(part)} in this batch")
    return [{"url": door["url"], "project": row["what"][:120], "language": row["language"], "title": door["title"], "labels": door["labels"],
             "asked": door["since"], "last_activity": door["updated"][:10], "seen": door["updated"], **said[door["url"]]}
            for row, door in part if door["url"] in said]


def look(count):
    """Jobs that sound ready, for somebody to hold against the code: first from projects that answer soon, then from the best graded."""
    read, about, waiting = triaged(), described(), []
    order = [name for name, _ in GRADES]
    rows = soonest(load().values())
    place = {row["repo"]: (not answers_soon(row, datetime.date.today())) for row in rows}
    for row in rows:
        grade = rate(row, about.get(row["repo"].lower()))["grade"]
        for door in row["doors"] if grade else []:
            verdict = read.get(door["url"]) or {}
            if verdict.get("seen") == door["updated"] and verdict["verdict"] == "ready" and not verdict.get("looked"):
                waiting.append({"url": door["url"], "repo": row["repo"], "grade": grade, "language": row["language"], "title": door["title"], "asked": door["since"],
                                "job": verdict["en"], "job_zh": verdict["zh"], "needs": verdict["needs"], "seen": door["updated"], "looked": True})
    waiting.sort(key=lambda job: (place[job["repo"]], order.index(job["grade"])))
    print(f"{len(waiting)} jobs wait for a look at the code, {min(count, len(waiting))} in this batch")
    return waiting[:count]


def problems(answer, known, looked=False):
    wrong = []
    if answer.get("url") not in known:
        wrong.append("unknown job")
    if answer.get("verdict") not in VERDICTS:
        wrong.append(f"verdict must be one of {', '.join(VERDICTS)}")
    needs = answer.get("needs")
    if not isinstance(needs, list) or any(need not in NEEDS for need in needs):
        wrong.append(f"needs must be a list out of {', '.join(NEEDS)}")
    if answer.get("verdict") == "ready":
        if not needs:
            wrong.append("a ready job says what it needs, or none")
        for key, longest in (("en", 130), ("zh", 56)):
            if plain(answer.get(key), longest):
                wrong.append(f"{key} {plain(answer.get(key), longest)}")
    if looked and plain(answer.get("found"), 400):
        wrong.append(f"found {plain(answer.get('found'), 400)}")
    return wrong


def add(answers, by, batch):
    known, looked, kept, refused = {job["url"]: job["seen"] for job in batch}, {job["url"] for job in batch if job.get("looked")}, triaged(), []
    for answer in answers:
        wrong = problems(answer, known, answer.get("url") in looked)
        if wrong:
            refused.append(f"{answer.get('url')}: {'; '.join(wrong)}")
            continue
        ready, today = answer["verdict"] == "ready", datetime.date.today().isoformat()
        kept[answer["url"]] = {"verdict": answer["verdict"], "needs": answer["needs"], "en": answer["en"].strip().rstrip(".") if ready else None,
                               "zh": answer["zh"].strip().rstrip("。") if ready else None, "seen": known[answer["url"]],
                               **({"looked": today, "found": answer["found"].strip()} if answer["url"] in looked else {}), "by": by, "on": today}
    (DATA / "triaged.json").write_text(json.dumps(dict(sorted(kept.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"kept {len(answers) - len(refused)}, refused {len(refused)}")
    for line in refused:
        print("  " + line)
    return refused


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    first = steps.add_parser("todo")
    first.add_argument("--count", type=int, default=150)
    first.add_argument("--out", required=True)
    closer = steps.add_parser("look")
    closer.add_argument("--count", type=int, default=12)
    closer.add_argument("--out", required=True)
    second = steps.add_parser("add")
    second.add_argument("answers")
    second.add_argument("--batch", required=True, help="the batch the answers belong to")
    second.add_argument("--by", required=True, help="the agent and model that read the batch")
    options = parser.parse_args()
    if options.step in ("todo", "look"):
        batch = todo(options.count) if options.step == "todo" else look(options.count)
        with open(options.out, "w", encoding="utf-8") as file:
            json.dump(batch, file, ensure_ascii=False, indent=1)
    else:
        with open(options.answers, encoding="utf-8") as file, open(options.batch, encoding="utf-8") as asked:
            if add(json.load(file), options.by, json.load(asked)):
                raise SystemExit(1)
