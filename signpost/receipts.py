"""Find donated changes on GitHub, check them there, and keep the books: receipts, donors, levels.

Donors never sign up. A change that carries our mark is looked up on GitHub; what GitHub says of it is what counts.
"""
import json
import re

from . import DATA, config
from .github import graphql

LEVELS = (("blue", 50), ("red", 10), ("yellow", 1), ("start", 0))
QUERY = """query($q:String!,$after:String){search(type:ISSUE,query:$q,first:50,after:$after){pageInfo{hasNextPage endCursor}
 nodes{...on PullRequest{number url title body createdAt mergedAt state authorAssociation author{login}
 repository{nameWithOwner isFork} closingIssuesReferences(first:1){nodes{url createdAt}}}}}}"""
OURS = ("OWNER", "MEMBER", "COLLABORATOR")


def tokens(words):
    """The donor's own estimate. Nobody can check it, so nothing depends on it."""
    found = re.search(r"([\d.,]+)\s*([kKmM])?\s*tokens", words or "")
    if not found:
        return None
    return round(float(found[1].replace(",", "")) * {"k": 1_000, "m": 1_000_000}.get((found[2] or "").lower(), 1))


def receipt(change, marker, known):
    """One donated change, or None when the mark is only mentioned in passing."""
    # Not only at the very end: some projects have bots that add to the text.
    lines = [line.strip() for line in (change["body"] or "").splitlines()]
    closing = next((line for line in reversed(lines) if line.lower().startswith("donated via") and marker in line), None)
    if not closing:
        return None
    written = re.search(r"Written with ([^(\n]+?) \(([^)\n]+)\)", change["body"])
    owner = change["repo"].split("/")[0].lower()
    listed = change["repo"].lower() in known
    own = change["association"] in OURS or change["author"].lower() == owner
    return {"donor": change["author"], "repo": change["repo"], "number": change["number"], "url": change["url"], "title": change["title"],
            "opened": change["opened"], "accepted": change["merged"], "state": change["state"], "counts": listed and not own,
            "grade": known.get(change["repo"].lower()), "agent": written[1] if written else None, "model": written[2] if written else None,
            "tokens": tokens(closing), "issue": change.get("issue"), "asked": change.get("asked")}


def donors(rows, before):
    """Everyone who has sent something that counts. Certificate numbers are given once and never move."""
    book = {}
    for row in sorted((r for r in rows if r and r["counts"]), key=lambda r: (r["opened"], r["url"])):
        entry = book.setdefault(row["donor"], {"number": None, "since": row["opened"], "sent": 0, "accepted": 0})
        entry["sent"] += 1
        entry["accepted"] += bool(row["accepted"])
    last = max((entry["number"] for entry in before.values()), default=0)
    for login, entry in book.items():
        if login in before:
            entry["number"] = before[login]["number"]
            entry["since"] = min(entry["since"], before[login]["since"])
        else:
            last += 1
            entry["number"] = last
        entry["level"] = next(name for name, floor in LEVELS if entry["accepted"] >= floor)
    return book


def find(marker):
    after = None
    while True:
        page = graphql(QUERY, q=f'"{marker}" in:body is:pr is:public sort:created-asc', after=after)["search"]
        for node in page["nodes"]:
            if node and node.get("author"):
                answers = next(iter(node["closingIssuesReferences"]["nodes"]), None) or {"url": None, "createdAt": ""}
                yield {"repo": node["repository"]["nameWithOwner"], "number": node["number"], "url": node["url"], "title": node["title"],
                       "author": node["author"]["login"], "association": node["authorAssociation"], "state": node["state"].lower(),
                       "merged": (node["mergedAt"] or "")[:10] or None, "opened": node["createdAt"][:10], "body": node["body"],
                       "issue": answers["url"], "asked": answers["createdAt"][:10] or None}
        if not page["pageInfo"]["hasNextPage"]:
            return
        after = page["pageInfo"]["endCursor"]


def read(name, empty):
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def update():
    marker = config()["marker"]
    known = {repo.lower(): grade for repo, grade in read("grades.json", {}).items()}
    kept = {row["url"]: row for row in read("receipts.json", [])}
    for change in find(marker):
        # A grade is kept as it was when the change was first seen, and so is the fact that the project was on the sign.
        old = kept.get(change["url"])
        row = receipt(change, marker, {change["repo"].lower(): old["grade"]} if old and old["counts"] else known)
        if row:
            kept[row["url"]] = row
    rows = sorted(kept.values(), key=lambda r: (r["opened"], r["url"]))
    (DATA / "receipts.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    book = donors(rows, read("donors.json", {}))
    (DATA / "donors.json").write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"receipts: {len(rows)}, donors: {len(book)}, accepted: {sum(bool(r['accepted']) for r in rows)}")


if __name__ == "__main__":
    update()
