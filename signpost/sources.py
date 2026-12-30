"""Where candidates come from: a search for raised hands, two public lists, and the causes projects say they serve."""
import datetime
import itertools
import json
import re
import time

from . import DATA
from .github import GitHubError, fetch, rest

PUBLIC_GOODS = "https://app.digitalpublicgoods.net/api/dpgs"
SOLE_MAINTAINERS = "https://packages.ecosyste.ms/api/v1/critical/sole_maintainers"
AGENT = {"User-Agent": "token-fund (public project directory)"}
SEARCH_CAP = 1000
# Topics that stand for a public cause. Whether a project really serves it, a reader decides (signpost.describe).
CAUSES = """humanitarian civic-tech civictech social-good social-impact nonprofit ngo volunteering homelessness human-rights legal-aid democracy elections transparency
 govtech open-government open-data opendata public-transport transit gtfs disaster-response earthquake emergency
 public-health global-health epidemiology medical healthcare health mental-health fhir medical-imaging cancer genomics bioinformatics neuroscience
 climate climate-change energy renewable-energy energy-efficiency sustainability biodiversity ecology conservation wildlife agriculture air-quality water
 accessibility a11y assistive-technology screen-reader sign-language dyslexia education edtech open-education teaching language-learning
 open-science research-software open-access digital-humanities cultural-heritage museum libraries digital-preservation anti-censorship""".split()


def repo_of(url):
    found = re.match(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/#?].*)?$", (url or "").strip())
    return f"{found[1]}/{found[2]}" if found else None


def years_before(day, years):
    return day - datetime.timedelta(days=round(365.25 * years))


def raised_hands(today=None, max_stars=200, min_years=3, active_days=30):
    """Small, long-kept projects whose owner put a help-wanted label on an open issue."""
    today = today or datetime.date.today()
    newest = years_before(today, min_years)
    since = today - datetime.timedelta(days=active_days)
    found = {}

    def search(start, end):
        query = (f"stars:0..{max_stars} fork:false archived:false created:{start}..{end} "
                 f"pushed:>{since} help-wanted-issues:>0")
        page = 1
        while True:
            answer = rest("search/repositories", q=query, per_page=100, page=page)
            total = answer["total_count"]
            if total > SEARCH_CAP:
                middle = start + (end - start) / 2
                if middle in (start, end):
                    raise GitHubError(f"More than {SEARCH_CAP} results for a single day: {start}")
                time.sleep(2)
                search(start, middle)
                search(middle + datetime.timedelta(days=1), end)
                return
            for item in answer["items"]:
                found[item["full_name"].lower()] = item["full_name"]
            if page * 100 >= total or not answer["items"]:
                break
            page += 1
            time.sleep(2)
        time.sleep(2)

    year = datetime.date(2008, 1, 1)
    while year < newest:
        end = min(datetime.date(year.year + 1, 12, 31), newest)
        search(year, end)
        year = end + datetime.timedelta(days=1)
    return {repo: {} for repo in found.values()}


def public_goods():
    """Projects on the Digital Public Goods registry."""
    found = {}
    for entry in fetch(PUBLIC_GOODS, headers=AGENT):
        for link in entry.get("repositories") or []:
            repo = repo_of(link.get("url"))
            if repo:
                goals = [re.sub(r"&#\d+;", ",", goal).split(":")[0].strip()
                         for goal in (entry.get("sdgs") or {}).get("sdg", [])]
                found.setdefault(repo, {"public_good": entry["name"], "goals": goals})
                break
    if not found:
        raise GitHubError("The public goods registry answered, but no GitHub project was read from it")
    return found


def load_bearing(per_owner=3):
    """Packages much software depends on, which one person alone can release."""
    found, owners = {}, {}
    for page in itertools.count(1):
        packages = fetch(f"{SOLE_MAINTAINERS}?per_page=100&page={page}", headers=AGENT, timeout=120)
        if not packages:
            break
        for package in packages:
            repo = repo_of(package.get("repository_url"))
            if not repo or repo in found:
                continue
            owner = repo.split("/")[0].lower()
            if owners.get(owner, 0) >= per_owner:
                continue
            owners[owner] = owners.get(owner, 0) + 1
            found[repo] = {"package": package["name"], "registry": package["ecosystem"],
                           "dependents": package.get("dependent_repos_count") or 0}
    if not found:
        raise GitHubError("The package list answered, but no GitHub project was read from it")
    return found


def causes(today=None, min_years=1, active_days=30):
    """Projects of any size that name a public cause among their topics and ask for help. Young ones are left out: many are course work."""
    today = today or datetime.date.today()
    oldest, since = years_before(today, min_years), today - datetime.timedelta(days=active_days)
    found = {}
    for topic in CAUSES:
        for page in itertools.count(1):
            answer = rest("search/repositories", q=f"topic:{topic} help-wanted-issues:>0 archived:false fork:false created:<{oldest} pushed:>{since}", per_page=100, page=page)
            found.update({item["full_name"].lower(): item["full_name"] for item in answer["items"]})
            time.sleep(2)
            if page * 100 >= min(answer["total_count"], SEARCH_CAP) or not answer["items"]:
                break
    if not found:
        raise GitHubError("GitHub's search answered, but named no project for any cause")
    return {repo: {} for repo in found.values()}


def by_hand(name):
    lines = (DATA / name).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def collect():
    candidates = {}
    for way, read in (("raised-hand", raised_hands), ("public-good", public_goods), ("load-bearing", load_bearing), ("cause", causes)):
        projects = read()
        print(f"{way}: {len(projects)}", flush=True)
        for repo, extra in projects.items():
            entry = candidates.setdefault(repo.lower(), {"repo": repo, "ways": []})
            entry["ways"].append(way)
            entry.update(extra)
    for repo in by_hand("added.txt"):
        entry = candidates.setdefault(repo.lower(), {"repo": repo, "ways": []})
        entry["ways"] = entry["ways"] or ["raised-hand"]
    for repo in by_hand("off.txt"):
        candidates.pop(repo.lower(), None)
    path = DATA / "candidates.json"
    path.write_text(json.dumps(sorted(candidates.values(), key=lambda c: c["repo"].lower()),
                               ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"candidates: {len(candidates)} -> {path.name}")


if __name__ == "__main__":
    collect()
