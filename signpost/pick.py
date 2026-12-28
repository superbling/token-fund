"""Point a donor at one project and the jobs it has open.

There is no server and no queue. Every donor draws from the same public list, and the draw is weighted by grade, so
capacity spreads over the projects by itself. Jobs this computer has no tools for are left out, and what is drawn is
checked against GitHub as it is now.
"""
import argparse
import json
import random
import sys

from . import DATA, config
from .github import GitHubError, RateLimited, fetch_text, graphql, rest
from .rate import FIELDS, OPEN_AT_ONCE, SHARE, WAYS
from .scan import HELP, TRACES, free
from .triage import NEEDS, can, machine

TRIES = 25
DOORS = """query($owner:String!,$name:String!){repository(owner:$owner,name:$name){pullRequestCreationPolicy isArchived
 issues(states:OPEN,labels:HELP,first:50,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{number
 assignees{totalCount} closedByPullRequestsReferences(first:1,includeClosedPrs:false){totalCount} TRACES}}}}""".replace("HELP", HELP).replace("TRACES", TRACES)


def todays_list():
    """As it is on GitHub, for a donor whose copy is older. The code and the instructions in that copy stay as they are."""
    return fetch_text(f"https://raw.githubusercontent.com/{config()['repo']}/main/data/signpost.json")


def choose(listed, tools, way=None, field=None, language=None, repo=None):
    """The listed projects that fit the donor's wishes, each with the jobs this computer can do."""
    fitting = []
    for entry in listed:
        doors = [door for door in entry["doors"] if can(door["needs"], tools)]
        if (doors and (not way or way in entry["ways"]) and (not field or entry["field"] == field)
                and (not language or (entry["language"] or "").lower() == language.lower())
                and (not repo or entry["repo"].lower() == repo.lower())):
            fitting.append({**entry, "doors": doors})
    return fitting


def draw(listed, rng):
    """Every project once, in random order, higher grades sooner (Efraimidis and Spirakis)."""
    keyed = sorted(((rng.random() ** (1 / SHARE[e["grade"]]), i) for i, e in enumerate(listed)), reverse=True)
    return (listed[i] for _, i in keyed)


def doors_now(repo):
    owner, name = repo.split("/")
    now = graphql(DOORS, owner=owner, name=name)["repository"]
    if now["isArchived"] or now["pullRequestCreationPolicy"] != "ALL":
        return []
    return [issue["number"] for issue in now["issues"]["nodes"] if free(issue)]


def donated_now(repo):
    """Who has a donated change open here."""
    found = rest("search/issues", q=f'repo:{repo} is:pr is:open "{config()["marker"]}" in:body', per_page=50)
    return [item["user"]["login"] for item in found["items"]]


def still_open(entry, me, doors=None, donated=None):
    doors, donated = doors or doors_now, donated or donated_now
    numbers = set(doors(entry["repo"]))
    free = [door for door in entry["doors"] if door["number"] in numbers]
    if not free:
        return {"skip": "its jobs are taken or closed by now"}
    open_changes = donated(entry["repo"])
    if me.lower() in (login.lower() for login in open_changes):
        return {"skip": "a change of yours is still open there; see that one through first"}
    if len(open_changes) >= OPEN_AT_ONCE[entry["grade"]]:
        return {"skip": f"{len(open_changes)} donated changes are already waiting there"}
    return {"doors": free, "waiting": len(open_changes)}


def show(entry, found):
    repo = entry["repo"]
    rules = f"it takes help made with AI. {entry['ai_rule']}" if entry["ai"] == "rules" else "it says nothing about help made with AI"
    if entry["agents_guide"]:
        rules += "; its AGENTS.md says how to work in the code"
    if entry["invites_agents"]:
        rules += "; its AGENTS-CONTRIBUTING.md says what help it wants, and where that is less than you would do, keep to it"
    lines = [f"project   https://github.com/{repo}  (grade {entry['grade']})", f"what      {entry['what']}",
             "worth     " + "; ".join(words for words, points in entry["worth_points"] if points),
             "room      " + "; ".join(words for words, _ in entry["room_points"]),
             f"guide     {entry['guide'] or 'none'}", f"AI        {rules}", "", "Its open jobs. Choose one:"]
    for door in found["doors"]:
        lines += ["", f"  {door['job']}", f"    {door['url']}", f"    “{door['title']}”, asked {door['since']}, needs {', '.join(door['needs'])}",
                  f"    in the code on {door['looked']}: {door['found']}",
                  f"    read it: gh api repos/{repo}/issues/{door['number']} && gh api repos/{repo}/issues/{door['number']}/comments --paginate"]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--way", choices=WAYS)
    parser.add_argument("--field", choices=FIELDS)
    parser.add_argument("--language")
    parser.add_argument("--repo", help="a project you already have in mind, as owner/name")
    parser.add_argument("--can", default="", help="tools to count in although they were not found, as in docker,dotnet")
    parser.add_argument("--fresh", action="store_true", help="draw from today's list on GitHub, not from the one in this folder")
    parser.add_argument("--json", action="store_true")
    wishes = parser.parse_args(argv)
    more = {tool.strip() for tool in wishes.can.split(",") if tool.strip()}
    if more - set(NEEDS):
        parser.error(f"--can knows {', '.join(NEEDS)}")
    tools = machine() | more
    try:
        listed = json.loads(todays_list() if wishes.fresh else (DATA / "signpost.json").read_text(encoding="utf-8"))["projects"]
    except GitHubError as error:
        raise SystemExit(str(error))
    fitting = choose(listed, tools, wishes.way, wishes.field, wishes.language, wishes.repo)
    print(f"This computer has {', '.join(sorted(tools))}. {len(fitting)} projects on the list ask for something these can do.", file=sys.stderr)
    if not fitting:
        raise SystemExit("Nothing on the list fits that. Try with fewer wishes.")
    unanswered = tries = 0
    try:
        me = rest("user")["login"]
        for entry in draw(fitting, random.SystemRandom()):
            tries += 1
            try:
                found = still_open(entry, me)
            except RateLimited:
                unanswered += 1
                found = {"skip": "GitHub gave no answer for it just now"}
            if "doors" in found:
                print(json.dumps({**entry, **found}, ensure_ascii=False, indent=1) if wishes.json else show(entry, found))
                return
            print(f"skipped {entry['repo']}: {found['skip']}", file=sys.stderr)
            if tries == TRIES:
                break
    except GitHubError as error:
        raise SystemExit(str(error))
    if unanswered == tries:
        raise SystemExit(f"GitHub answered for none of the {tries} projects drawn: its hourly allowance for this account is used up. Try again in an hour.")
    raise SystemExit("Every job drawn was taken by now. Run this again for another draw.")


if __name__ == "__main__":
    main()
