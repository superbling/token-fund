"""Read the facts a rating rests on, one project at a time, from GitHub."""
import argparse
import datetime
import json
import re
import statistics
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from . import DATA, terms
from .github import GitHubError, RateLimited, fetch_text, graphql
from .rate import mark

HELP = json.dumps(["help wanted", "help-wanted", "help welcome", "status: help wanted", "E-help-wanted", "E-help-wanted 📣", "contribution welcome",
                   "contributions welcome", "PR welcome", "PRs welcome", "E-PR-welcome", "token-fund"], ensure_ascii=False)
# Work that names an issue without closing it: a commit, or a pull request that is open or was merged.
TRACES = """timelineItems(itemTypes:[REFERENCED_EVENT,CROSS_REFERENCED_EVENT],last:15){nodes{
   ...on ReferencedEvent{isCrossRepository commit{oid}} ...on CrossReferencedEvent{isCrossRepository source{...on PullRequest{state}}}}}"""
# What an owner says for all its projects at once. Most have no such project; GitHub then calls that an error beside the rest.
SHARED = """shared:repository(name:".github"){policy1:object(expression:"HEAD:AI_POLICY.md"){...on Blob{text}}
  policy2:object(expression:"HEAD:.github/AI_POLICY.md"){...on Blob{text}}}"""
QUERY = """query($owner:String!,$name:String!,$since:GitTimestamp!){ repository(owner:$owner,name:$name){
 nameWithOwner description isArchived isFork stargazerCount createdAt pushedAt hasPullRequestsEnabled pullRequestCreationPolicy
 owner{__typename ...on User{SHARED} ...on Organization{SHARED}} pullRequestTemplates{body} licenseInfo{spdxId} primaryLanguage{name} repositoryTopics(first:30){nodes{topic{name}}}
 issues(states:OPEN){totalCount}
 asked:issues(states:OPEN,labels:HELP,first:1,orderBy:{field:CREATED_AT,direction:ASC}){totalCount nodes{createdAt}}
 doors:issues(states:OPEN,labels:HELP,first:12,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{
   number title url createdAt updatedAt author{__typename login} comments{totalCount} assignees{totalCount} labels(first:12){nodes{name}}
   closedByPullRequestsReferences(first:1,includeClosedPrs:false){totalCount} TRACES}}
 waiting:pullRequests(states:OPEN,first:100){totalCount nodes{isDraft author{__typename login}}}
 pulls:pullRequests(first:100,orderBy:{field:CREATED_AT,direction:DESC}){nodes{
   createdAt mergedAt closedAt authorAssociation author{__typename login} mergedBy{login}}}
 policy1:object(expression:"HEAD:AI_POLICY.md"){...on Blob{text}}
 policy2:object(expression:"HEAD:.github/AI_POLICY.md"){...on Blob{text}}
 guide1:object(expression:"HEAD:CONTRIBUTING.md"){...on Blob{text}}
 guide2:object(expression:"HEAD:.github/CONTRIBUTING.md"){...on Blob{text}}
 guide:contributingGuidelines{url body}
 readme1:object(expression:"HEAD:README.md"){...on Blob{text}}
 readme2:object(expression:"HEAD:README.rst"){...on Blob{text}}
 welcome:object(expression:"HEAD:AGENTS-CONTRIBUTING.md"){...on Blob{text}}
 agents:object(expression:"HEAD:AGENTS.md"){__typename}
 terms:object(expression:"HEAD:.github/token-fund.yml"){...on Blob{text}}
 workflows:object(expression:"HEAD:.github/workflows"){...on Tree{entries{name}}}
 travis:object(expression:"HEAD:.travis.yml"){__typename} circle:object(expression:"HEAD:.circleci/config.yml"){__typename}
 gitlab:object(expression:"HEAD:.gitlab-ci.yml"){__typename} azure:object(expression:"HEAD:azure-pipelines.yml"){__typename}
 defaultBranchRef{target{...on Commit{statusCheckRollup{state} history(first:100,since:$since){nodes{committedDate author{name email user{login}}}}}}}
}}""".replace("HELP", HELP).replace("TRACES", TRACES).replace("SHARED", SHARED)

# Labels that say an issue is not ready to be worked on, whatever else it carries.
PARKED = re.compile(r"(?i)discuss|question|won.?t.?fix|on.?hold|blocked|upstream|duplicate|invalid|\bepic\b|tracking|\brfc\b|stale"
                    r"|needs?[ :/-]*(?:decision|design|info|more info|feedback|triage|investigation|approval)")
BOT_NAMES = {"dependabot", "renovate", "renovate-bot", "pre-commit-ci", "github-actions", "snyk-bot", "greenkeeper",
             "allcontributors", "imgbot", "weblate", "copilot", "copilot-swe-agent", "google-labs-jules", "actions-user"}
MENTIONS_AI = re.compile(r"\b(?:AI|GenAI|LLMs?|Copilot|ChatGPT|Claude|Codex|generative|[Ll]arge [Ll]anguage [Mm]odels?|[Aa]utomated (?:contributions?|pull requests?|PRs?))\b")
SENTENCE = re.compile(r"[.!?][*_)\"'\]]*\s+|\n\s*\n|\n\s*[-*#>]+\s+|:\s*\n")
# Only what is beyond doubt. Everything else a project says about AI goes to a reader (signpost.describe) before anyone is
# sent there: "until further notice we will not" and "leave the implementation to us" are refusals no pattern sees.
REFUSES_AI = re.compile(
    r"(?i)\b(?:contributions?|code|submissions?|pull requests?|PRs?|patch(?:es)?)\b[^.]*\bnot (?:be )?(?:accepted|welcome|allowed|permitted)\b"
    r"|\b(?:do|does|will|are|is)(?: not|n.t) (?:currently )?(?:accept|accepting|allow|want|take|taking|merge)\b"
    r"|\b(?:do not?|don.t|never) (?:post|submit|send|open|contribute|use)\b[^.]*\b(?:output|code|contributions?|pull requests?|PRs?)\b"
    r"|^\W*no (?:AI|LLMs?)(?:\W*$|[- ](?:agents?|generated|written|assisted|contributions?|code|pull requests?|PRs?)\b)"
    r"|\bavoid\b[^.]*\b(?:AI|LLM)\b[^.]*\bcode\b")
# A condition is not a refusal, and neither is a rule about words and pictures alone.
CONDITION = re.compile(r"(?i)\b(?:unless|without|autonomous|not ban|even with|understand|explain|reviewed|tested|verif(?:y|ied)|disclos\w+|media|descriptions?|your human)\b")
WORDS_ONLY = re.compile(r"(?i)\b(?:images?|comments?|summar\w+|translations?)\b")
ABOUT_CODE = re.compile(r"(?i)\b(?:code|contributions?)\b")

FORMAT = 4  # raise it when a reading gains or changes a field: old readings are then taken again first


def when(stamp):
    return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None


def machine(name):
    """Is this the name of a program? Talbot and Abbott are people."""
    return name.lower() in BOT_NAMES or bool(re.search(r"\[bot\]$|(?i:(?:^|[-_ \d])bot$|^bot[-_ ]|\bgithub actions?\b)|[a-z]Bot$", name))


def is_bot(author):
    return not author or author.get("__typename", "User") != "User" or machine(author.get("login", ""))


def human_commit(commit):
    author = commit["author"]
    return not machine((author.get("user") or {}).get("login") or author.get("name") or "")


def refusal(sentence):
    return bool(REFUSES_AI.search(sentence)) and not CONDITION.search(sentence) and (not WORDS_ONLY.search(sentence) or bool(ABOUT_CODE.search(sentence)))


def about_ai(text, before=200, after=700):
    """The parts of a text that speak of AI, with the words around them."""
    parts = []
    for spot in MENTIONS_AI.finditer(text or ""):
        start, end = max(0, spot.start() - before), spot.end() + after
        if parts and start <= parts[-1][1]:
            parts[-1][1] = end
        else:
            parts.append([start, end])
    return [text[start:end].strip() for start, end in parts]


def ai_stance(texts, readme=None):
    """no: the project says it does not take AI help. rules: it says something about AI, for a reader to judge. none: it is silent."""
    # Plenty of projects are about AI, so a README only counts where it refuses.
    for text in [*texts, readme]:
        for sentence in SENTENCE.split(text or ""):
            if MENTIONS_AI.search(sentence) and refusal(sentence):
                return "no", " ".join(sentence.split())[:260]
    said = [part for text in texts for part in about_ai(text)]
    return ("rules", "\n…\n".join(said)[:5000]) if said else ("none", "")


def guide_text(guide):
    """The contributing guide, wherever GitHub found it: in the project, in docs/, or in the owner's shared .github project."""
    if not guide:
        return None
    if guide["body"]:
        return guide["body"]
    raw = re.sub(r"^https://github\.com/([^/]+/[^/]+)/blob/", r"https://raw.githubusercontent.com/\1/", guide["url"])
    return fetch_text(raw)


def guidance(raw):
    """What a project tells people who want to contribute, wherever it says it."""
    texts = [(raw[k] or {}).get("text") for k in ("policy1", "policy2", "welcome", "guide1", "guide2")]
    if not any(texts[3:]):
        texts.append(guide_text(raw["guide"]))
    texts += [template["body"] for template in raw["pullRequestTemplates"] or []]
    texts += [(policy or {}).get("text") for policy in (raw["owner"].get("shared") or {}).values()]
    return ai_stance(texts, readme=(raw["readme1"] or raw["readme2"] or {}).get("text"))


def free(issue):
    """Is this job still nobody's? Many are finished, or being worked on, without anyone closing or assigning the issue."""
    traced = any(not trace.get("isCrossRepository") and (trace.get("commit") or (trace.get("source") or {}).get("state") in ("OPEN", "MERGED"))
                 for trace in issue["timelineItems"]["nodes"] if trace)
    return not (traced or issue["assignees"]["totalCount"] or issue["closedByPullRequestsReferences"]["totalCount"])


def facts(raw, extra, now):
    owner = raw["nameWithOwner"].split("/")[0].lower()
    people = [p for p in raw["pulls"]["nodes"] if not is_bot(p["author"])]
    # Anyone who has merged here can merge, whatever their public membership says.
    insiders = {owner} | {p["author"]["login"].lower() for p in people
                          if p["authorAssociation"] in ("OWNER", "MEMBER", "COLLABORATOR")}
    insiders |= {p["mergedBy"]["login"].lower() for p in raw["pulls"]["nodes"] if p.get("mergedBy")}
    year = now - datetime.timedelta(days=365)
    outside = [p for p in people if p["author"]["login"].lower() not in insiders and when(p["createdAt"]) >= year]
    # Each person counts once, going by most of what they sent: how a regular fares with many changes says little about somebody new.
    fared = {}
    for p in outside:
        if (now - when(p["createdAt"])).days >= 30:
            fared.setdefault(p["author"]["login"], []).append(bool(p["mergedAt"]) and (when(p["mergedAt"]) - when(p["createdAt"])).days <= 30)
    pulls = raw["pulls"]["nodes"]
    window = 365 if len(pulls) < 100 else min(365, (now - when(pulls[-1]["createdAt"])).days)
    tip = (raw["defaultBranchRef"] or {}).get("target") or {}
    commits = tip.get("history", {}).get("nodes", [])
    human = [c for c in commits if human_commit(c)]
    stance, said = guidance(raw)
    doors = [{"number": i["number"], "title": i["title"], "url": i["url"], "since": i["createdAt"][:10],
              "updated": i["updatedAt"], "comments": i["comments"]["totalCount"], "labels": [label["name"] for label in i["labels"]["nodes"]]}
             for i in raw["doors"]["nodes"]
             if free(i) and not (i["author"] and is_bot(i["author"])) and not any(PARKED.search(label["name"]) for label in i["labels"]["nodes"])]
    if not raw["hasPullRequestsEnabled"]:
        gate = "closed"
    elif raw["pullRequestCreationPolicy"] == "COLLABORATORS_ONLY":
        gate = "collaborators"
    else:
        gate = "open"
    oldest = raw["asked"]["nodes"][0]["createdAt"][:10] if raw["asked"]["nodes"] else None
    result = {
        "repo": raw["nameWithOwner"], "what": " ".join((raw["description"] or "").split()),
        "language": (raw["primaryLanguage"] or {}).get("name"), "license": (raw["licenseInfo"] or {}).get("spdxId"),
        "stars": raw["stargazerCount"], "created": raw["createdAt"][:10], "archived": raw["isArchived"], "fork": raw["isFork"],
        "gate": gate, "human_commits_90d": len(human), "last_human_commit": human[0]["committedDate"][:10] if human else None,
        "open_issues": raw["issues"]["totalCount"], "asked": raw["asked"]["totalCount"], "asked_since": oldest, "doors": doors,
        "queue": sum(1 for p in raw["waiting"]["nodes"] if not is_bot(p["author"]) and not p["isDraft"]),
        "outside": len(outside), "outside_people": len({p["author"]["login"] for p in outside}),
        "settled": len(fared), "merged_30d": sum(2 * sum(each) >= len(each) for each in fared.values()), "window_days": window,
        "checks": bool((raw["workflows"] or {}).get("entries") or tip.get("statusCheckRollup") or raw["travis"] or raw["circle"] or raw["gitlab"] or raw["azure"]),
        "guide": (raw["guide"] or {}).get("url"), "guided": bool(raw["guide"] or raw["agents"] or raw["welcome"]),
        "off": any(t["topic"]["name"] == "no-token-fund" for t in raw["repositoryTopics"]["nodes"]),
        "terms": terms.read(raw["terms"]["text"]) if raw["terms"] else None, "invites_agents": bool(raw["welcome"]), "agents_guide": bool(raw["agents"]), "ai": stance,
        # Rules are for a reader; what is kept of them is only whether they are still the ones that were read.
        "ai_quote": said if stance == "no" else "", "ai_mark": mark(said) if stance == "rules" else None,
        "checked": now.date().isoformat(), "format": FORMAT,
    }
    result.update(extra)
    return result


def ask(repo, now):
    owner, name = repo.split("/")
    since = (now - datetime.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return graphql(QUERY, owner=owner, name=name, since=since)["repository"]


def rules_on_ai(repo):
    """What a project says about AI, as it is now."""
    return guidance(ask(repo, datetime.datetime.now(datetime.timezone.utc)))[1]


def read(candidate, now):
    raw = ask(candidate["repo"], now)
    return facts(raw, {k: v for k, v in candidate.items() if k != "repo"}, now)


def load():
    path = DATA / "facts.jsonl"
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line)
    return {row["asked_for"].lower(): row for row in rows}


def save(known):
    lines = [json.dumps(known[key], ensure_ascii=False, sort_keys=True) for key in sorted(known)]
    draft = DATA / "facts.jsonl.part"
    draft.write_text("\n".join(lines) + "\n", encoding="utf-8")
    draft.replace(DATA / "facts.jsonl")


def scan(limit, workers, days=None, offered=False):
    now = datetime.datetime.now(datetime.timezone.utc)
    candidates = json.loads((DATA / "candidates.json").read_text(encoding="utf-8"))
    known = {key: row for key, row in load().items()}
    wanted = {c["repo"].lower() for c in candidates}
    known = {key: row for key, row in known.items() if key in wanted}
    def last_read(candidate):
        row = known.get(candidate["repo"].lower(), {})
        return row["checked"] if row.get("format") == FORMAT else ""

    order = sorted(candidates, key=last_read)
    if offered:
        path = DATA / "triaged.json"
        verdicts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        on_offer = {"/".join(url.split("/")[3:5]).lower() for url, verdict in verdicts.items() if verdict["verdict"] == "ready"}
        order = [c for c in order if c["repo"].lower() in on_offer]
    if days is not None:
        fresh = (now.date() - datetime.timedelta(days=days)).isoformat()
        order = [c for c in order if last_read(c) <= fresh]
    order = order[:limit]
    lock, failures, count, limited = threading.Lock(), [], [0], threading.Event()

    def work(candidate):
        if limited.is_set():
            return
        key = candidate["repo"].lower()
        try:
            row = read(candidate, now)
        except RateLimited:
            limited.set()
            return
        except GitHubError as error:
            gone = "Could not resolve to a Repository" in str(error)
            row = {"repo": candidate["repo"], "gone": True, "checked": now.date().isoformat(), "format": FORMAT} if gone else None
            if not gone:
                failures.append(f"{candidate['repo']}: {error}")
        with lock:
            count[0] += 1
            if row:
                row["asked_for"] = candidate["repo"]
                known[key] = row
            if count[0] % 50 == 0:
                save(known)
                print(f"{count[0]}/{len(order)} read, {len(failures)} failed", flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(work, order))
    save(known)
    print(f"done: {count[0]} of {len(order)} read, {len(failures)} failed, {len(known)} on file")
    if limited.is_set():
        print("stopped early: GitHub's hourly allowance is used up; the oldest readings come first next time")
    for failure in failures[:20]:
        print("  " + failure, file=sys.stderr)
    # A handful of failures is weather; many means something is wrong and nobody should trust the day's ratings.
    if len(failures) > max(5, len(order) // 20):
        raise SystemExit("Too many projects could not be read")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=600, help="projects to read, oldest reading first")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--days", type=int, help="only projects last read at least this many days ago")
    parser.add_argument("--offered", action="store_true", help="only projects with a job on offer; worth doing daily")
    options = parser.parse_args()
    scan(options.limit, options.workers, options.days, options.offered)
