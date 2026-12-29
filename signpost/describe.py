"""Say in plain words what a project does, whether it does public good, whom it serves, and whether it takes help made with AI.

A program can count; it cannot tell a scanner for medical images from a chat bot. This step needs a reader, so it is
work like any other here: an agent reads a batch, a person looks it over, and the result is kept in data/described.json.

  python3 -m signpost.describe todo --count 100 --out batch.json     what still needs describing, with the start of each README
  python3 -m signpost.describe add answers.json --batch batch.json --by "Claude Code"   check answers and keep them
"""
import argparse
import datetime
import json
import re

from . import DATA
from .github import graphql
from .rate import FIELDS, SERVES, left_out, mark, soonest, unread
from .scan import load, rules_on_ai

READMES = ("README.md", "readme.md", "Readme.md", "README.rst", "README", "README.txt", "README.adoc", "docs/README.md", ".github/README.md")


def described():
    path = DATA / "described.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def excerpt(text, length=900):
    text = re.sub(r"(?s)<!--.*?-->|```.*?```", " ", text or "")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>|https?://\S+", " ", text)
    return " ".join(text.split())[:length]


def readmes(repos, size=20):
    found = {}
    for start in range(0, len(repos), size):
        part = repos[start:start + size]
        fields = []
        for index, repo in enumerate(part):
            owner, name = repo.split("/")
            files = " ".join(f'f{n}:object(expression:"HEAD:{path}"){{...on Blob{{text}}}}' for n, path in enumerate(READMES))
            fields.append(f"r{index}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{"
                          f"repositoryTopics(first:10){{nodes{{topic{{name}}}}}} homepageUrl {files}}}")
        answer = graphql("query{" + " ".join(fields) + "}")
        for index, repo in enumerate(part):
            node = answer.get(f"r{index}") or {}
            text = next((node[f"f{n}"]["text"] for n in range(len(READMES)) if (node.get(f"f{n}") or {}).get("text")), "")
            found[repo] = {"readme": excerpt(text), "homepage": node.get("homepageUrl") or "",
                           "topics": [t["topic"]["name"] for t in (node.get("repositoryTopics") or {}).get("nodes", [])]}
    return found


def rules(row):
    if row["ai"] != "rules":
        return {}
    words = rules_on_ai(row["repo"])
    return {"about_ai": words, "guide": row["guide"], "ai_read": mark(words)}


def todo(count):
    done = described()
    open_rows = soonest(row for row in load().values() if not left_out(row) and row["doors"] and unread(row, done.get(row["repo"].lower())))
    rows = open_rows[:count]
    about = readmes([row["repo"] for row in rows])
    print(f"{len(open_rows)} projects without a description, {len(rows)} in this batch")
    return [{"repo": row["repo"], "stated": row["what"], "language": row["language"], "registry_name": row.get("public_good"), **about[row["repo"]],
             **rules(row)} for row in rows]


def plain(words, longest):
    if not isinstance(words, str) or not 4 <= len(words) <= longest:
        return f"must be 4 to {longest} characters"
    return "must be plain words" if re.search(r"https?://|[<>|\n`]", words) else None


def problems(answer, known):
    """known: the facts of every project, by name in lower case."""
    wrong, facts = [], known.get(answer.get("repo", "").lower())
    if not facts:
        return ["unknown project"]
    for key, longest in (("en", 110), ("zh", 48)):
        if plain(answer.get(key), longest):
            wrong.append(f"{key} {plain(answer.get(key), longest)}")
    if answer.get("field") not in (None, *FIELDS):
        wrong.append(f"field must be null or one of {', '.join(FIELDS)}")
    if answer.get("serves") not in SERVES:
        wrong.append(f"serves must be one of {', '.join(SERVES)}")
    elif answer.get("field") and answer["serves"] != "others":
        wrong.append("a project that does public good serves others")
    if facts["ai"] == "rules":
        if not isinstance(answer.get("takes_ai"), bool):
            wrong.append("it says something about AI: takes_ai must be true or false")
        elif answer["takes_ai"] and plain(answer.get("ai_rule"), 200):
            wrong.append(f"ai_rule {plain(answer.get('ai_rule'), 200)}")
    return wrong


def add(answers, by, batch=()):
    """batch: the entries the answers belong to. It is needed where a project says something about AI, to keep which words were read."""
    was_read = {entry["repo"].lower(): entry["ai_read"] for entry in batch if "ai_read" in entry}
    known, kept, refused = {row["repo"].lower(): row for row in load().values()}, described(), []
    for answer in answers:
        wrong = problems(answer, known)
        if not wrong and known[answer["repo"].lower()]["ai"] == "rules" and answer["repo"].lower() not in was_read:
            wrong = ["it says something about AI: give the batch with --batch"]
        if wrong:
            refused.append(f"{answer.get('repo')}: {'; '.join(wrong)}")
            continue
        said = {"takes_ai": answer["takes_ai"], "ai_rule": answer.get("ai_rule"), "ai_read": was_read[answer["repo"].lower()]} if answer["repo"].lower() in was_read else {}
        kept[answer["repo"].lower()] = {"en": answer["en"].strip().rstrip("."), "zh": answer["zh"].strip().rstrip("。"), "field": answer["field"],
                                        "serves": answer["serves"], **said, "by": by, "on": datetime.date.today().isoformat()}
    (DATA / "described.json").write_text(json.dumps(dict(sorted(kept.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"kept {len(answers) - len(refused)}, refused {len(refused)}")
    for line in refused:
        print("  " + line)
    return refused


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    first = steps.add_parser("todo")
    first.add_argument("--count", type=int, default=100)
    first.add_argument("--out", required=True)
    second = steps.add_parser("add")
    second.add_argument("answers")
    second.add_argument("--batch", help="the batch the answers belong to; needed where a project says something about AI")
    second.add_argument("--by", required=True, help="the agent and model that read the batch")
    options = parser.parse_args()
    if options.step == "todo":
        with open(options.out, "w", encoding="utf-8") as file:
            json.dump(todo(options.count), file, ensure_ascii=False, indent=1)
    else:
        batch = json.loads(open(options.batch, encoding="utf-8").read()) if options.batch else ()
        with open(options.answers, encoding="utf-8") as file:
            if add(json.load(file), options.by, batch):
                raise SystemExit(1)
