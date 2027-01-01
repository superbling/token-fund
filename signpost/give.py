"""Give a larger amount: one job after the other, or several at once, until it is used up.

  python3 -m signpost.give go 100M             begin a gift, or go on with the one begun
  python3 -m signpost.give go 100M --daily     the same amount again every day
  python3 -m signpost.give status              what has become of it, and what waits for your yes
  python3 -m signpost.give send <job> ...      your yes: opens the pull requests
  python3 -m signpost.give drop <job> ...      your no
  python3 -m signpost.give answers             what the projects said to what was sent

It goes round: draw a job, do it, have another model look for faults, wait for the owner's yes, send it, hear what the project
says, draw the next. It stops by itself: when the amount is used up, when enough waits for the owner, when the plan is nearly
used up, and when three projects in a row said no.

The agents work in a fence and never hold the owner's sign-ins; this program reads GitHub for them and sends nothing without a
yes. A stranger's code ran in the folder they leave behind, so nothing in it is trusted: git is never run there, only on a copy
made by fetching from it, which git is built to survive, and no link in it is followed.
"""
import argparse
import contextlib
import datetime
import json
import locale
import math
import os
import pathlib
import queue
import random
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

from . import ROOT, agents, config
from .agents import AgentError, agent, end_together
from .github import GitHubError, graphql, rest, token
from .pick import choose, draw, needed_mark, show, still_open, todays_list
from .triage import NEEDS, machine

# Some build tools cannot bear a long path or one with other than plain letters; TOKEN_FUND_GIFT puts the work elsewhere.
GIFT = pathlib.Path(os.environ.get("TOKEN_FUND_GIFT") or ROOT / "gift").resolve()
PROMPTS = pathlib.Path(__file__).parent / "prompts"
HOST = "https://github.com"
UNITS = {"": 1, "k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "万": 10_000, "亿": 100_000_000}
BUSY, WITH_OWNER, YES, OUT = ("drawn", "made", "faulty"), "waiting", "yes", "sent"
BEGUN = (*BUSY, "looked", "unfit")  # with the two a job passes through between two steps
LISTEN = 3 * 3600  # seconds between two looks at what the projects said
PATIENCE, PAUSE = 3600, 600  # seconds a trouble is waited out, and between two tries
APART = 600  # seconds between two that go out: an account was suspended right after the same words on three pull requests within seconds (news.ycombinator.com/item?id=50259246)
CHANGED_LINES = 400
EAST_ASIAN = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
MENDS = 1  # what is not right after that is dropped: a change that needs three looks is not a small one
MADE_BY_TOOLS = re.compile(r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|[\w.-]+\.lock|go\.sum|[^/]*\.min\.(?:js|css)|[^/]*\.snap)$|(?:^|/)(?:dist|build|vendor)/")


def amount(words):
    """100M, 2.5m, 1亿, 5000万 or a plain number."""
    found = re.fullmatch(r"([\d.,]+)\s*([kKmMbB万亿]?)", words.strip())
    if not found:
        raise SystemExit(f"How much is {words}? Say it like 100M or 1亿.")
    return round(float(found[1].replace(",", "")) * UNITS[found[2].lower()])


def short(tokens):
    return f"{tokens / 1_000_000:.1f}M" if tokens >= 1_000_000 else f"{round(tokens / 1000)}k"


def run(*command, folder=None, check=True):
    """What talks to GitHub as the owner is handed the sign-in, which gh would otherwise read from the keychain every time; nothing else gets to see it."""
    signed = {**os.environ, "GH_TOKEN": token()} if command[0] == "gh" or command[:2] == ("git", "push") else None
    done = subprocess.run([str(part) for part in command], cwd=folder, env=signed, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and done.returncode:
        raise GitHubError(f"{shlex.join(map(str, command[:4]))}: {(done.stderr or done.stdout).strip()[-400:]}")
    return done.stdout


@contextlib.contextmanager
def books():
    """The books of the gift, open to one program at a time: the round goes on while the owner sends or drops."""
    import fcntl
    GIFT.mkdir(exist_ok=True)
    with open(GIFT / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = GIFT / "gift.json"
        book = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        yield book
        draft = GIFT / "gift.json.part"
        draft.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        draft.replace(path)


def note(key, tokens=0, **changes):
    with books() as book:
        job = book["jobs"][key]
        job["tokens"] = job.get("tokens", 0) + tokens
        book["used"] += tokens
        if tokens:
            days = book.setdefault("days", {})
            days[today()] = days.get(today(), 0) + tokens
        job.update(changes)
        return dict(job)


def written(folder, name):
    """A text an agent left. Never through a link: that could lead out of the folder, to something private."""
    try:
        with open(os.open(folder / name, os.O_RDONLY | os.O_NOFOLLOW), encoding="utf-8", errors="replace") as file:
            return file.read().strip()
    except OSError:
        return ""


def write(folder, name, text):
    """Into a folder an agent worked in: whatever lies there under that name is taken away first, not written through."""
    (folder / name).unlink(missing_ok=True)
    with open(os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "w", encoding="utf-8") as file:
        file.write(text)


def today():
    return datetime.date.today().isoformat()


def midnight():
    return datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=1), datetime.time()).timestamp()


def in_state(book, *states):
    return {key: job for key, job in book.get("jobs", {}).items() if job["state"] in states}


def full(book):
    """When the next may go out, if not now. Many at once look like spam, to GitHub and to the projects."""
    if sum(job.get("sent") == today() for job in book["jobs"].values()) >= book["per_day"]:
        return f"on another day, {book['per_day']} a day is the most"
    left = book.get("went", 0) + APART - time.time()
    return f"in {math.ceil(left / 60)} minutes, since another went out a moment ago" if left > 0 else None


def week_lines():
    """Percent of the week from TOKEN_FUND_WEEK: one number for all plans, or name=number pairs separated by commas."""
    raw = os.environ.get("TOKEN_FUND_WEEK", "").strip()
    if not raw:
        return {}
    def percent(words, label):
        try:
            value = int(words)
        except ValueError:
            raise SystemExit(f"TOKEN_FUND_WEEK{label} must be a number, not {words!r}.")
        if not 0 <= value <= 100:
            raise SystemExit(f"TOKEN_FUND_WEEK{label} must be between 0 and 100, not {words!r}.")
        return value
    if "=" not in raw and "," not in raw:
        return {None: percent(raw, "")}
    lines = {}
    for item in raw.split(","):
        if "=" not in item:
            raise SystemExit(f"TOKEN_FUND_WEEK must be a number or name=number pairs (as in 70 or codex=70), not {raw!r}.")
        kind, words = (part.strip() for part in item.split("=", 1))
        if kind not in agents.AGENTS:
            raise SystemExit(f"TOKEN_FUND_WEEK does not know {kind!r}; known agents: {', '.join(agents.AGENTS)}.")
        lines[kind] = percent(words, f" for {kind}")
    return lines


def kind_of(who):
    return next((kind for kind, cls in agents.AGENTS.items() if cls.name == who.name), None)


def plan_of(book, who):
    return (book.get("plan") or {}).get(who.name) or {}


def maker_of(job, builders):
    by = job.get("by")
    return next((who for who in builders if by and getattr(who, "model", None) == by), builders[0])


def on_plan(book, under_way, who, builders):
    return sum(maker_of(book["jobs"][key], builders).name == who.name for key in under_way)


def drawn_today(book, who, first):
    day = today()
    return sum(job.get("drawn") == day and (job.get("by") or first.model) == who.model for job in book["jobs"].values())


def spent(plan, under_way=0, now=None, who=None):
    """Why nothing new should begin on this plan, and when it starts anew. What is left is for its owner's own work."""
    who = who or agents.Codex
    lines, limits = week_lines(), dict(who.enough)
    if None in lines:
        limits["week"] = lines[None]
    elif (kind := kind_of(who)) in lines:
        limits["week"] = lines[kind]
    if "hours" in limits:
        limits["hours"] -= who.one_takes * under_way
    hit = [(f"{state['used']:.0f}% of the {'five hours' if part == 'hours' else 'week'} of your plan is used up", state["until"])
           for part, line in limits.items() if (state := plan.get(part)) and state["used"] >= line and state["until"] > (now or time.time())]
    return max(hit, key=lambda pair: pair[1]) if hit else (None, None)


def coming(book, under_way):
    """What the jobs under way will still take, if each takes what one took so far on average."""
    took = [job["tokens"] for job in book["jobs"].values() if job["state"] not in BEGUN and job.get("tokens")]
    return sum(max(0, sum(took) / len(took) - book["jobs"][key].get("tokens", 0)) for key in under_way) if took else 0


def unavailable(book, under_way, who, builders, aside=None, now=None):
    now = now or time.time()
    why, until = spent(plan_of(book, who), on_plan(book, under_way, who, builders), now, who)
    rest = (aside or {}).get(who.name, 0)
    if rest > now and (not until or rest > until):
        return f"{who.name} is resting after an error", rest
    return why, until


def brake(book, under_way=(), now=None, makers=None, aside=None):
    """Why no new job should begin, and until when, if that is known. What is under way is finished, so it counts as used."""
    if book.get("daily"):
        used = book.get("days", {}).get(today(), 0) + coming(book, under_way)
        if used >= book["give"]:
            return f"today's {short(book['give'])} tokens are used up", midnight()
        if book.get("evenly") and (begin := midnight() - 86400 * (1 - used / book["give"])) > (now or time.time()):
            return f"today's {short(book['give'])} tokens are spread over the day", begin
    elif book["used"] + coming(book, under_way) >= book["give"]:
        return f"the gift of {short(book['give'])} tokens is used up", None
    waiting = in_state(book, WITH_OWNER)
    if len(waiting) >= book["waiting"]:
        return f"{len(waiting)} jobs wait for your yes or no", None
    *builders, checker = makers or (agents.Codex, agents.Codex)
    why, until = spent(plan_of(book, checker), 0, now, checker)
    if why:
        return why, until
    stopped = [unavailable(book, under_way, who, builders, aside, now) for who in builders]
    if all(why for why, _ in stopped):
        return min(stopped, key=lambda pair: pair[1])
    ended = sorted((job for job in book["jobs"].values() if job["state"] in ("taken", "declined")), key=lambda job: job["ended"])[-3:]
    if len(ended) == 3 and all(job["state"] == "declined" for job in ended) and not book.get("carry_on"):
        return "three projects in a row said no; look into why before you go on", None
    return None, None


def find(book, me, model=None):
    """Draw a job that is free, from a project where nothing of this gift is under way."""
    tools = (machine() | set(book.get("can", []))) - {"docker", "android"}  # neither can be reached from inside the fence
    # Where a project has rules about AI, they ask for more of a person than a yes to a summary.
    free = [entry for entry in json.loads(todays_list())["projects"] if entry["ai"] == "none"]
    listed = choose(free, tools, way=book.get("way"), field=book.get("field"), model=model, mark=needed_mark(free, me))
    seen = {job["url"] for job in book["jobs"].values()}
    not_now = {job["repo"].lower() for job in in_state(book, *BEGUN, WITH_OWNER, YES, OUT, "declined").values()}  # who said no is not asked again
    drawn = draw(listed, random.SystemRandom())
    owner = lambda one: one["repo"].split("/")[0].lower()
    met = {owner(job) for job in book["jobs"].values() if job["state"] != "dropped"}
    lately = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    # In bands rather than by the odds themselves: givers who all drew the likeliest project first would do the same job.
    likely = lambda entry: (owner(entry) in met, (entry.get("last_seen") or "") < lately, not entry.get("answers_soon"), entry.get("takes", 0) < 0.75)
    for entry in sorted(drawn, key=likely) if book.get("answering") else drawn:
        doors = [door for door in entry["doors"] if door["url"] not in seen]
        if not doors or entry["repo"].lower() in not_now:
            continue
        found = still_open({**entry, "doors": doors}, me)
        if "doors" in found:
            return entry, random.SystemRandom().choice(found["doors"])
    return None, None


def told(repo, number):
    """The issue and what was said about it, for an agent that cannot ask GitHub itself."""
    issue = rest(f"repos/{repo}/issues/{number}")
    notes = rest(f"repos/{repo}/issues/{number}/comments", per_page=100) if issue["comments"] else []
    pulls = rest(f"repos/{repo}/pulls", state="open", per_page=50)
    said = lambda who, when, text: f"**@{who}, {when[:10]}**\n\n{(text or '').strip()[:6000]}\n"
    parts = [f"# The issue: {issue['title']}\n", said(issue["user"]["login"], issue["created_at"], issue["body"])]
    parts += [said(comment["user"]["login"], comment["created_at"], comment["body"]) for comment in notes[-20:]]
    parts += ["# Pull requests open there now\n", "\n".join(f"- #{pull['number']} {pull['title']}" for pull in pulls) or "None"]
    return "\n".join(parts)


def prepare(entry, door, me, by=None):
    key = f"{entry['repo'].replace('/', '-')}-{door['number']}"
    folder = GIFT / key
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    clean = GIFT / "clean" / f"{key}.git"
    shutil.rmtree(clean, ignore_errors=True)
    run("git", "clone", "--quiet", "--bare", f"{HOST}/{entry['repo']}", clean)
    base = run("git", "rev-parse", "HEAD", folder=clean).strip()
    project = folder / "project"
    run("git", "clone", "--quiet", "--no-hardlinks", clean, project)
    run("git", "remote", "set-url", "origin", f"{HOST}/{entry['repo']}", folder=project)
    run("git", "checkout", "--quiet", "-b", f"issue-{door['number']}", folder=project)
    run("git", "config", "user.name", me["login"], folder=project)
    run("git", "config", "user.email", f"{me['id']}+{me['login']}@users.noreply.github.com", folder=project)
    about = "\n".join(line for line in show(entry, {"doors": [door]}).splitlines() if "read it: gh api" not in line)
    write(folder, "JOB.md", f"{about}\n\n{told(entry['repo'], door['number'])}\n")
    with books() as book:
        book["jobs"][key] = {"state": "drawn", "repo": entry["repo"], "number": door["number"], "url": door["url"], "grade": entry["grade"], "job": door["job"],
                             "job_zh": door["job_zh"], "soon": bool(entry.get("answers_soon")), "base": base, "tokens": 0, "drawn": today(), **({"by": by} if by else {})}
    return key


def fetched(key, job):
    """The change, taken over into the copy no stranger's code has touched."""
    clean, branch, project = GIFT / "clean" / f"{key}.git", f"issue-{job['number']}", GIFT / key / "project"
    if project.is_symlink() or (project / ".git").is_symlink() or not (project / ".git").is_dir():
        raise GitHubError(f"{key}: the clone is no longer an ordinary one; look at it before you do anything else")
    run("git", "fetch", "--quiet", "--no-tags", project, f"+refs/heads/{branch}:refs/heads/{branch}", folder=clean)
    return clean, branch


def moved_on(clean, branch):
    """The project's main branch as it is now, if the change no longer goes together with it."""
    run("git", "fetch", "--quiet", "--no-tags", "origin", "+HEAD:refs/heads/now", folder=clean)
    merged = subprocess.run(["git", "merge-tree", "--write-tree", "now", branch], cwd=clean, capture_output=True)
    return run("git", "rev-parse", "now", folder=clean).strip() if merged.returncode == 1 else None


def faults(key, job):
    """What a program can see is wrong with a finished change."""
    folder, found = GIFT / key, []
    clean, branch = fetched(key, job)
    if run("git", "rev-list", "--count", f"{job['base']}..{branch}", folder=clean).strip() == "0":
        return ["Nothing was committed on the branch."]
    rows = [line.split("\t") for line in run("git", "diff", "--numstat", job["base"], branch, folder=clean).splitlines()]
    lines = sum(int(row[0]) + int(row[1]) for row in rows if row[0] != "-" and not MADE_BY_TOOLS.search(row[2]))
    if lines > CHANGED_LINES:
        found.append(f"The change has {lines} lines; {CHANGED_LINES} is the most a maintainer can be asked to read.")
    if re.search(r"^signed-off-by:", run("git", "log", "--format=%B", f"{job['base']}..{branch}", folder=clean), re.I | re.M):
        found.append("The commit carries a sign-off, which only a person can give.")
    added = "\n".join(line for line in run("git", "diff", job["base"], branch, folder=clean).splitlines() if line.startswith("+"))
    texts = {name: written(folder, name) for name in ("SEND.md", "NOTE.md")}
    for name, text in texts.items():
        if len(text) < 60:
            found.append(f"{name} is missing or says nothing.")
    title = texts["SEND.md"].split("\n", 1)[0]
    if title and not 8 <= len(title) <= 100:
        found.append("The first line of SEND.md must be a title of at most 100 characters.")
    if EAST_ASIAN.search(texts["SEND.md"]) and not EAST_ASIAN.search(written(folder, "JOB.md")):
        found.append("SEND.md is not in the language of the project.")
    if f"#{job['number']}" not in texts["SEND.md"]:
        found.append(f"SEND.md does not name the issue, #{job['number']}.")
    for where, text in (("The commit", added), *texts.items()):
        if any(str(place) in text for place in (pathlib.Path.home(), ROOT, GIFT)):
            found.append(f"{where} names a folder of this computer.")
    return found


def verdict(folder):
    return written(folder, "CHECK.md").split("\n", 1)[0].strip("#* ").upper().startswith("PASS")


def dropped(key, folder):
    """Did an agent find that this is not a job to do?"""
    words = written(folder, "DROP.md").split("\n", 1)
    if not words[0]:
        return False
    note(key, state="dropped", why=words[0].strip().strip("#* `").lower()[:20], found=" ".join(words[1].split())[:600] if len(words) > 1 else "", ended=today())
    shrink(folder, key)
    return True


def shrink(folder, key):
    """Keep what was written and the change itself, not the clone and what was built in it."""
    with books() as book:
        job = book["jobs"][key]
    if (folder / "project").exists():
        clean, branch = fetched(key, job)
        write(folder, "change.patch", run("git", "format-patch", "--stdout", f"{job['base']}..{branch}", folder=clean))
    for place in (folder / "project", folder / ".home", folder / ".tmp", folder / ".turn", GIFT / "clean" / f"{key}.git"):
        shutil.rmtree(place, ignore_errors=True)


def late(key, job, me, say):
    """Dropped, and True, when somebody was faster or enough waits there already."""
    found = still_open({"repo": job["repo"], "grade": job["grade"], "doors": [{"number": job["number"]}]}, me)
    if "skip" in found:
        note(key, state="dropped", why="late", found=found["skip"], ended=today())
        shrink(GIFT / key, key)
        say(f"dropped {key}: {found['skip']}")
    return "skip" in found


def carry(key, makers, say, holds=lambda: False, gone=lambda key, job: False, ok=lambda who: None, aside=None):
    """Bring one job from where it stands to the owner, or drop it. False when the plan ran out on the way."""
    *builders, checker = makers
    folder = GIFT / key
    with books() as book:
        job, language = dict(book["jobs"][key]), book["language"]
    maker = maker_of(job, builders)

    def ask(who, prompt, state):
        words = (PROMPTS / prompt).read_text(encoding="utf-8").replace("{language}", language).replace("{base}", job["base"][:12]).replace("<number>", str(job["number"]))

        def plan(news):
            with books() as book:
                book.setdefault("plan", {})[who.name] = news
        try:
            done = who.run(folder, words, plan)
        except AgentError as error:
            error.who = who
            note(key, error.tokens)
            raise
        ok(who)
        job.update(note(key, done.tokens, **({} if done.cut else {"state": state})))
        return not done.cut

    while True:
        while holds():
            time.sleep(60)
        if job["state"] in BUSY and gone(key, job):  # asked before every step: a step takes a million tokens or more
            return True
        if job["state"] in ("drawn", "faulty"):
            with books() as book:
                if spent(plan_of(book, maker), who=maker)[0] or (aside or {}).get(maker.name, 0) > time.time():
                    return False
            say(f"{'doing' if job['state'] == 'drawn' else 'mending'} {key}: {job['job']}")
            if not ask(maker, "make.md" if job["state"] == "drawn" else "mend.md", "made"):
                return False
            if dropped(key, folder):
                say(f"dropped {key}: {' '.join(written(folder, 'DROP.md').split())[:200]}")
                return True
            seen = faults(key, job)
            if seen:
                write(folder, "CHECK.md", "FAIL\n\n" + "\n".join(f"- {line}" for line in seen) + "\n")
                job.update(note(key, state="unfit"))
        if job["state"] == "made":
            before = written(folder, "CHECK.md")
            (folder / "CHECK.md").unlink(missing_ok=True)
            if before:
                write(folder, "BEFORE.md", before)
            say(f"looking for faults in {key}")
            if not ask(checker, "check.md", "looked"):
                return False
        if job["state"] == "looked":
            if verdict(folder):
                note(key, state=WITH_OWNER, made=today(), maker=f"{maker.name} ({maker.model})", checker=checker.model)
                say(f"ready for your yes: {key}")
                return True
            job.update(note(key, state="unfit"))
        if job["state"] == "unfit":
            if job.get("mended", 0) >= MENDS:
                note(key, state="dropped", why="faulty", found="still faulty after it was mended", ended=today())
                shrink(folder, key)
                say(f"dropped {key}: still faulty after it was mended")
                return True
            job.update(note(key, state="faulty", mended=job.get("mended", 0) + 1))


def can_resume(book, under_way, job, makers, aside=None, now=None):
    *builders, checker = makers
    if spent(plan_of(book, checker), 0, now, checker)[0]:
        return False
    if job["state"] in ("drawn", "faulty", "unfit"):
        who = maker_of(job, builders)
        if unavailable(book, under_way, who, builders, aside, now)[0]:
            return False
    return True


def holder(command, say):
    """Does the owner need the computer just now? Their own command says so, by succeeding. Said once, not every minute."""
    before, one_asks = [False], threading.Lock()

    def holds():
        with one_asks:
            now = bool(command) and subprocess.run(command, shell=True, capture_output=True).returncode == 0
            if now != before[0]:
                say("asked to hold: the owner needs the computer" if now else "going on")
            before[0] = now
            return now
    return holds


def go(makers, wait, say, tell, hold=None, at_once=1):
    """Listen, send and draw, and have every job that was drawn carried on in a thread of its own. This one alone draws, so none is drawn twice."""
    week_lines()
    me, holds = rest("user"), holder(hold, say)
    *builders, checker = makers
    kept, broken, errored = [], [], []
    for who in builders:
        try:
            (kept if who.fence_holds() else broken).append(who)
        except AgentError as error:
            kept.append(who)
            errored.append((who, error))
    if not checker.fence_holds() or not kept:
        raise SystemExit("The fence does not hold on this computer: from inside, an agent could read your home folder. Nothing was run.")
    if not any(who.name not in {bad.name for bad, _ in errored} for who in kept):
        raise errored[0][1]
    if broken:
        words = f"not using {', '.join(f'{who.name} ({who.model})' for who in broken)}: the fence does not hold on this computer"
        say(words)
        tell(words)
    aside, misses, asked = {}, {}, {}

    def shelve(who, error):
        until = time.time() + PAUSE
        aside[who.name] = until
        misses[who.name] = misses.get(who.name, 0) + 1
        say(f"{who.name} ({who.model}) in trouble: {error}; resting it until {datetime.datetime.fromtimestamp(until):%H:%M}")
        if misses[who.name] == 6:
            tell(f"{who.name} ({who.model}) failed 6 times in a row: {error}")

    for who, error in errored:
        shelve(who, error)
    builders = kept
    makers = (*builders, checker)
    # Not a SimpleQueue: before Python 3.11 its get(timeout=0) may wait until something is put in, and the second job would begin only after the first.
    under_way, ended = set(), queue.Queue()

    def bring(key):
        trouble, done = None, set()
        try:
            carry(key, makers, say, holds, lambda key, job: late(key, job, me["login"], say), lambda who: done.add(who.name) if who is not checker else None, aside)
        except BaseException as error:
            trouble = error
        ended.put((key, trouble, done))

    last, listened, look, bare = None, 0, 0, False
    while True:
        try:
            if under_way:
                with contextlib.suppress(queue.Empty):
                    key, trouble, done = ended.get(timeout=look)
                    under_way.remove(key)
                    bare = False
                    for name in done:
                        misses.pop(name, None)
                    if trouble:
                        who = getattr(trouble, "who", None) if isinstance(trouble, AgentError) else None
                        if who in builders and who is not checker and any(other.name != who.name and aside.get(other.name, 0) <= time.time() for other in builders):
                            shelve(who, trouble)
                        else:
                            raise trouble
            look = 0
            with books() as book:
                pass
            if in_state(book, OUT) and time.time() - listened > LISTEN:
                for key, state, fresh in answers(say):
                    tell(f"{key}: " + (f"{fresh[-1]['user']['login']} wrote" if state == OUT else state))
                listened = time.time()
                continue
            # Who answers soon gets it first: while a job waits, somebody else may do it.
            held = next(iter(sorted(in_state(book, YES), key=lambda key: not book["jobs"][key].get("soon"))), None)
            if held and not full(book):
                send([held], say)
                tell(f"{held}: {note(held)['state']}")
                continue
            now, fresh = time.time(), {}
            for who in builders:
                if who.name not in asked or now - asked[who.name] >= PAUSE:
                    asked[who.name] = now
                    with contextlib.suppress(AgentError):
                        if news := who.now():
                            fresh[who.name] = news
            if fresh:
                with books() as book:
                    book.setdefault("plan", {}).update(fresh)
            why, until = brake(book, under_way, makers=makers, aside=aside)
            begun = [key for key in in_state(book, *BEGUN) if key not in under_way]
            going = next((key for key in begun if can_resume(book, under_way, book["jobs"][key], makers, aside)), None)
            daily_hit = book.get("daily") and book.get("days", {}).get(today(), 0) + coming(book, under_way) >= book["give"]
            stop = bool(why) and not (going and not daily_hit)  # what was begun is finished first
            enough = not going and (bare or len(in_state(book, WITH_OWNER)) + len(under_way) >= book["waiting"])
            if under_way and (len(under_way) >= at_once or stop or enough or holds()):
                look = 60
                continue
            if stop:
                if why != last:
                    say(f"resting: {why}" + (f", until {datetime.datetime.fromtimestamp(until):%a %H:%M}" if until else ""))
                    if until is None:
                        tell(why)
                last = why
                if not wait or not book.get("daily") and book["used"] >= book["give"] and not held:
                    return
                time.sleep(min(600, max(5, until - time.time() + 60)) if until else 60)
                continue
            if holds():
                last = None
                if not wait:
                    return
                time.sleep(60)
                continue
            if not going:
                now = time.time()
                ready = [who for who in builders if not unavailable(book, under_way, who, builders, aside, now)[0]]
                entry, door, chosen = None, None, None
                for who in sorted(ready, key=lambda who: drawn_today(book, who, builders[0])):
                    entry, door = find(book, me["login"], who.model)
                    if entry:
                        chosen = who
                        break
                if not entry and under_way:
                    bare = True  # until one of them has ended
                    continue
                if not entry:
                    waiting_on = [pair for who in builders if (pair := unavailable(book, (), who, builders, aside, now))[0]]
                    if waiting_on and (begun or any(aside.get(who.name, 0) > now for who in builders)):
                        why, until = min(waiting_on, key=lambda pair: pair[1])
                        if why != last:
                            say(f"resting: {why}, until {datetime.datetime.fromtimestamp(until):%a %H:%M}")
                        last = why
                        if not wait:
                            return
                        time.sleep(min(600, max(5, until - now + 60)))
                        continue
                    say("nothing on the list is free and fits this computer")
                    return
                going = prepare(entry, door, me, chosen.model)
                say(f"drew {going} (grade {entry['grade']})")
            last = None
            under_way.add(going)
            threading.Thread(target=bring, args=(going,), daemon=True).start()
        except (AgentError, GitHubError) as error:
            if wait and under_way and isinstance(error, GitHubError):  # those at work can do without it for hours, and the free places would stay empty as long
                say(f"could not go on, trying again in {PAUSE // 60} minutes: {error}")
                look = PAUSE
                continue
            while under_way:  # what the others have begun they finish first: the next try would take it up a second time
                key, trouble, _ = ended.get()
                under_way.remove(key)
                if trouble:
                    say(f"in trouble too, {key}: {trouble!r}")
            raise


def patiently(work, wait, say, tell):
    """Nobody is at the computer. What may pass by itself, such as a network that is down, is waited for, an hour at most."""
    since = None
    while True:
        begun = time.time()
        try:
            return work()
        except (AgentError, GitHubError) as error:
            now = time.time()
            if since is None or now - begun > PATIENCE:
                since = now
            if not wait or now - since >= PATIENCE:
                tell(f"could not go on: {error}")
                raise SystemExit(f"could not go on: {error}")
            say(f"could not go on, trying again in {PAUSE // 60} minutes: {error}")
            time.sleep(PAUSE)


def closing(book, job, login):
    yes = f"sent on a standing approval by @{login}" if job.get("standing") else f"approved by @{login} before sending"
    return (f"This is a gift: @{login} gives what is left of an AI plan to open source projects that ask for help.\n"
            f"Written with {job['maker']}, checked with {job['checker']}, {yes}.\n"
            f"Donated via {config()['marker']} · about {short(job['tokens'])} tokens · what this is: https://github.com/{config()['repo']}")


def send(keys, say, standing=False):
    """The owner's yes. What is too much for one day is kept, and the round sends it when there is room."""
    me = rest("user")
    for key in keys:
        with books() as book:
            job = dict(book["jobs"].get(key) or {})
        if job.get("state") not in (WITH_OWNER, YES):
            raise SystemExit(f"{key} is not waiting for your yes")
        if standing:
            job["standing"] = True
            note(key, standing=True)
        if when := full(book):
            note(key, state=YES)
            say(f"{key} goes out {when}. The round sends it then; without a round, say this again")
            continue
        if late(key, job, me["login"], say):
            continue
        folder, (clean, branch) = GIFT / key, fetched(key, job)
        now = moved_on(clean, branch)
        if now:
            write(folder, "CHECK.md", f"FAIL\n\n- The project has moved on, and the change no longer goes together with it. In `project/`, fetch the main branch from origin, rebase "
                  f"the one commit on `{now[:12]}` and run the checks again. Keep what the change does as it is.\n")
            note(key, state="unfit", mended=0, base=now)
            say(f"not sent, {key}: the project has moved on; the round fits the change to it and asks you again")
            continue
        title, text = written(folder, "SEND.md").split("\n", 1)
        text, signed = re.fullmatch(r"(.*?)(\n+\U0001f916[^\n]*)?", text.strip(), re.S).groups("")  # some projects want an agent's texts to end with it
        write(folder, "SENT.md", f"{text}\n\n{closing(book, job, me['login'])}{signed}\n")
        run("gh", "repo", "fork", job["repo"], "--clone=false", "--default-branch-only")
        fork = f"{me['login']}/{job['repo'].split('/')[1]}"
        run("git", "push", "--quiet", f"{HOST}/{fork}.git", branch, folder=clean)
        base = rest(f"repos/{job['repo']}")["default_branch"]
        if written(folder, "FIRST.md"):
            run("gh", "issue", "comment", job["number"], "-R", job["repo"], "--body-file", folder / "FIRST.md")
        url = run("gh", "pr", "create", "-R", job["repo"], "--base", base, "--head", f"{me['login']}:{branch}", "--title", title.strip("# ").strip(),
                  "--body-file", folder / "SENT.md").strip().splitlines()[-1]
        with books() as book:
            book["went"] = time.time()
        note(key, state=OUT, pr=url, sent=today(), heard=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        shrink(folder, key)
        say(f"sent {key}: {url}")


def drop(keys, say):
    for key in keys:
        note(key, state="dropped", why="owner said no", ended=today())
        shrink(GIFT / key, key)
        say(f"dropped {key}")


def stirred(out, size=40):
    """When each sent change was last touched, for those that were since the last look; None where the project is gone. All are asked
    after at once: with many of them out, a look at every single one takes minutes."""
    found, keys = {}, list(out)
    for start in range(0, len(keys), size):
        part, fields = keys[start:start + size], ["viewer{login}"]  # so that an answer without a single project is still an answer
        for place, key in enumerate(part):
            owner, name, _, number = out[key]["pr"].split("/")[3:7]
            fields.append(f"p{place}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{pullRequest(number:{number}){{updatedAt state}}}}")
        answer = graphql("query{" + " ".join(fields) + "}")
        for place, key in enumerate(part):
            pull = (answer.get(f"p{place}") or {}).get("pullRequest")
            if not pull or pull["state"] != "OPEN" or pull["updatedAt"] != out[key].get("stir"):
                found[key] = pull and pull["updatedAt"]
    return found


def answers(say):
    """What became of what was sent, and what people wrote since the last look."""
    with books() as book:
        out = in_state(book, OUT)
    news = []
    for key, stir in stirred(out).items():
        job = out[key]
        if not stir:
            note(key, state="dropped", why="gone", ended=today())
            news.append((key, "dropped", []))
            say(f"{key}: the project is gone, or no longer open to see {job['pr']}")
            continue
        repo, number = "/".join(job["pr"].split("/")[3:5]), job["pr"].rsplit("/", 1)[1]
        pull = rest(f"repos/{repo}/pulls/{number}")
        said = [entry for path in (f"issues/{number}/comments", f"pulls/{number}/comments", f"pulls/{number}/reviews") for entry in rest(f"repos/{repo}/{path}", per_page=100)]
        fresh = [entry for entry in said if (entry.get("created_at") or entry.get("submitted_at") or "") > job["heard"] and entry["user"]["type"] == "User"
                 and entry["user"]["login"] != pull["user"]["login"] and (entry.get("body") or entry.get("state") not in (None, "COMMENTED"))]
        state = "taken" if pull["merged_at"] else "declined" if pull["state"] == "closed" else OUT
        when = max((entry.get("created_at") or entry.get("submitted_at") for entry in fresh), default=job["heard"])
        note(key, state=state, heard=when, stir=stir, **({"ended": today()} if state != OUT else {}))
        if fresh or state != OUT:
            news.append((key, state, fresh))
            say(f"{key}: {state} {job['pr']}")
            for entry in fresh:
                say(f"  @{entry['user']['login']}: {' '.join((entry.get('body') or entry.get('state', '')).split())[:600]}")
    if not news:
        say(f"nothing new from {len(out)} projects")
    return news


def status(say):
    with books() as book:
        pass
    if not book:
        raise SystemExit("No gift has begun. Start one with: python3 -m signpost.give go 100M")
    count = lambda *states: len(in_state(book, *states))
    used = f"{short(book.get('days', {}).get(today(), 0))} of today's {short(book['give'])} tokens used, {short(book['used'])} in all" if book.get("daily") \
        else f"{short(book['used'])} of {short(book['give'])} tokens used"
    say(f"{used}; {count(OUT, 'taken', 'declined')} sent, {count('taken')} taken, {count('declined')} declined, "
        f"{count('dropped')} dropped; {count(*BEGUN)} under way" + "".join(f"\n{key} has your yes and goes out when there is room" for key in in_state(book, YES)))
    for key, job in in_state(book, WITH_OWNER).items():
        say(f"\n{key}  ({job['repo']}, grade {job['grade']}, {short(job['tokens'])} tokens)\n{written(GIFT / key, 'NOTE.md')}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    start = steps.add_parser("go")
    start.add_argument("amount", nargs="?", help="how many tokens, everything counted, as in 100M; only to begin")
    start.add_argument("--daily", action="store_true", help="the amount is for every day, not for the whole gift")
    start.add_argument("--evenly", action="store_true", help="with --daily: spread the amount over the day, or a few hours of the night take it all")
    start.add_argument("--agent", action="append", help="who does the work, as in codex:gpt-6.3-astra:high; give more than once to share the work")
    start.add_argument("--checker", default="codex:gpt-6.2-astra:medium", help="who looks for faults; another model sees other things")
    start.add_argument("--way", choices=("raised-hand", "public-good", "load-bearing"))
    start.add_argument("--field")
    start.add_argument("--answering", action="store_true", help="first the projects where somebody was at work in the last three days, then those that soon take changes from outside; an owner who had one of yours comes last")
    start.add_argument("--can", default="", help="tools this computer lacks but the agent may fetch into the folder of the job, as in clojure,php")
    start.add_argument("--waiting", type=int, default=5, help="how many finished jobs may wait for your yes")
    start.add_argument("--per-day", type=int, default=5, help="how many may be sent in a day")
    start.add_argument("--at-once", type=int, default=1, help="how many jobs to do side by side, each for another project")
    start.add_argument("--language", default="简体中文" if (locale.getlocale()[0] or "").startswith("zh") else "English", help="what the notes for you are written in")
    start.add_argument("--wait", action="store_true", help="do not end when it has to rest; go on by itself")
    start.add_argument("--hold", help="a command that succeeds while you need the computer for yourself; nothing new is begun then")
    start.add_argument("--cores", type=int, help="how many cores the builds and tests of a job may use, if you work on the computer meanwhile; all of them, if you do not say")
    start.add_argument("--tell", help="a command that gets a line of text when the round needs you")
    chosen = {name: steps.add_parser(name) for name in ("send", "drop")}
    for step in chosen.values():
        step.add_argument("jobs", nargs="+")
    chosen["send"].add_argument("--standing", action="store_true", help="your yes was for work of this kind, not for this very job; what goes out then says so")
    steps.add_parser("status")
    steps.add_parser("answers")
    wishes = parser.parse_args(argv)
    if os.name == "nt":
        raise SystemExit("A round needs macOS or Linux; on Windows run it in WSL. One job at a time works on any computer: see start.md.")
    say = lambda words: print(f"{datetime.datetime.now():%H:%M} {words}\n" if wishes.step == "go" else f"{words}\n", end="", flush=True)  # in one piece: several may speak at once
    if wishes.step == "go":
        week_lines()
        can = sorted({tool.strip() for tool in wishes.can.split(",") if tool.strip()})
        if set(can) - set(NEEDS):
            raise SystemExit(f"--can knows {', '.join(NEEDS)}")
        if wishes.evenly and not wishes.daily:
            raise SystemExit("--evenly goes with --daily")
        end_together()
        try:
            makers = (*(agent(words, cores=wishes.cores) for words in (wishes.agent or ["codex"])), agent(wishes.checker, cores=wishes.cores))
        except AgentError as error:
            raise SystemExit(str(error))
        with books() as book:
            if not book and not wishes.amount:
                raise SystemExit("How much do you want to give? For example: python3 -m signpost.give go 100M")
            if not book:
                book.update({"give": amount(wishes.amount), "used": 0, "since": today(), "jobs": {}, "plan": {}})
            elif wishes.amount:
                book["give"] = amount(wishes.amount)
            book["plan"] = {}  # it may be another account now; the first job tells
            book.update({"daily": wishes.daily, "evenly": wishes.evenly, "way": wishes.way, "field": wishes.field, "answering": wishes.answering, "can": can, "waiting": wishes.waiting, "per_day": wishes.per_day, "language": wishes.language})
        tell = lambda words: wishes.tell and subprocess.run([*shlex.split(wishes.tell), words])
        patiently(lambda: go(makers, wishes.wait, say, tell, wishes.hold, wishes.at_once), wishes.wait, say, tell)
        return
    try:
        {"send": lambda: send(wishes.jobs, say, wishes.standing), "drop": lambda: drop(wishes.jobs, say), "status": lambda: status(say), "answers": lambda: answers(say)}[wishes.step]()
    except GitHubError as error:
        raise SystemExit(str(error))


if __name__ == "__main__":
    main()
