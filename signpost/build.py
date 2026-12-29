"""Turn facts, descriptions and receipts into everything people see: the sign, the lists, badges, certificates."""
import datetime
import json
import re
import shutil
import statistics

from . import DATA, ROOT, config
from .describe import described
from .draw import LEVEL_WORDS, badge, certificate, example, sign, wait
from .rate import GRADES, WAYS, answers_soon, rate, takes
from .scan import load
from .sources import by_hand
from .triage import sort_doors, triaged

ORDER = {name: rank for rank, (name, _) in enumerate(GRADES)}
FIELD_ZH = {"health": "医疗", "education": "教育", "science": "科研", "culture": "文化", "environment": "环境",
            "accessibility": "无障碍", "civic": "公共事务", "safety": "安全"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WORDS = {
    "en": {
        "raised-hand": "Raised hands", "public-good": "Public goods", "load-bearing": "Load-bearing",
        "raised-hand-is": "Small projects, kept for three years or more, whose owner put a “help wanted” label on an issue.",
        "public-good-is": "Health, schools, science, climate, public services. On the [Digital Public Goods](https://www.digitalpublicgoods.net) registry, or doing the same kind of good.",
        "load-bearing-is": "Packages a lot of software depends on, which one person alone can release.",
        "way": "{projects:,} projects with {jobs:,} open jobs. The typical one has waited {wait}.",
        "read": "An AI read every job before it went on the list, and held it against the code as it is now. Of {read:,} “help wanted” issues read so far, "
                "{ready:,} passed; the others were finished long ago, wait for a decision, or say too little.",
        "asked": "asked in {since}", "more": "{n} more", "open": "open jobs: {n}", "between": " · ",
        "title": "Sorted by grade, then by how long they have waited.",
        "none": "Nobody has given yet. Certificate No. 0001 is still free.",
        "donors": "| No. | Donor | Mark | Taken | Sent |", "sum": "Donors so far: {donors}. Changes taken: {accepted} of {sent}.", "begun": "Just begun. Donors so far: {donors}. Changes sent: {sent}; the projects are still looking at them.",
        "ours": "Just begun. Whoever runs this went first with {sent} changes; the projects are still looking at them.",
        "taken": "taken in {on}", "untaken": "None yet.",
    },
    "zh": {
        "raised-hand": "挂求助牌的小项目", "public-good": "公益项目", "load-bearing": "一个人撑着的底层库",
        "raised-hand-is": "做了三年以上的小项目，主人自己给问题挂了“求助”（help wanted）标签。",
        "public-good-is": "医疗、教育、科研、气候、公共服务。在[数字公益产品登记册](https://www.digitalpublicgoods.net)上，或者做的是同一类好事。",
        "load-bearing-is": "很多软件都依赖它，却只有一个人能发新版。",
        "way": "{projects:,} 个项目，{jobs:,} 件活，一般等了 {wait}。",
        "read": "每件活上名单之前，都由 AI 读过求助，再对过现在的代码。目前读了 {read:,} 条，留下 {ready:,} 条；其余的早就做完了，在等项目主人拿主意，或者说得太少。",
        "asked": "{since}开始求助", "more": "还有 {n} 件", "open": "{n} 件活等人做", "between": " · ",
        "title": "先按等级排，同级的谁等得久谁在前。",
        "none": "还没有人捐过。0001 号证书还空着。",
        "donors": "| 编号 | 捐的人 | 标记 | 被收下 | 共交出 |", "sum": "{donors} 个人捐过，交出 {sent} 份，被收下 {accepted} 份。", "begun": "刚开张：{donors} 个人捐过，交出 {sent} 份，对方还在看。",
        "ours": "刚开张：办这件事的人自己先捐了 {sent} 份，对方还在看。",
        "taken": "{on}收下", "untaken": "还没有。",
    },
}


def cell(words):
    """Words from strangers' projects, made safe for a Markdown table."""
    words = re.sub(r"[\r\n\t]+", " ", str(words or ""))
    return re.sub(r"([\\`*_{}\[\]<>|#@~])", r"\\\1", words).strip()


def projects(today):
    """The rated projects, best first, and a count of why the others are not on the list."""
    about, read, listed, others = described(), triaged(), {}, {}
    off = {repo.lower(): "asked to be left off" for repo in by_hand("off.txt")}
    for row in load().values():
        if row["repo"].lower() in off:
            reason = off[row["repo"].lower()]
            others[reason] = others.get(reason, 0) + 1
            continue
        note = about.get(row["repo"].lower())
        result = rate(row, note, today)
        if not result["grade"]:
            others[result["left_out"]] = others.get(result["left_out"], 0) + 1
            continue
        ready, closed = sort_doors(row, read)
        ways = [way for way in WAYS if way in row["ways"] or (way == "public-good" and note["field"])]
        listed[row["repo"].lower()] = {
            "repo": row["repo"], "grade": result["grade"], "ways": ways, "field": note["field"],
            "what": note["en"], "what_zh": note["zh"],
            "language": row["language"], "asked_since": min((d["since"] for d in ready), default=row["asked_since"]), "doors": ready, "not_offered": closed,
            "guide": row["guide"], "agents_guide": row.get("agents_guide", False),
            "worth": result["worth"], "room": result["room"], "worth_points": result["worth_points"], "room_points": result["room_points"],
            "ai": row["ai"], "ai_rule": note.get("ai_rule"), "invites_agents": row["invites_agents"], "terms": row.get("terms"),
            "answers_soon": answers_soon(row, today), "takes": takes(row), "checked": row["checked"]}
    ranked = sorted(listed.values(), key=lambda e: (ORDER[e["grade"]], -min(e["worth"], e["room"]), -e["worth"], e["asked_since"] or "9", e["repo"].lower()))
    return ranked, others


def arms(listed, today):
    result = []
    for way in WAYS:
        open_now = [e for e in listed if way in e["ways"] and e["doors"]]
        waits = [(today - datetime.date.fromisoformat(e["asked_since"])).days for e in open_now]
        result.append((way, len(open_now), statistics.median(waits) if waits else 0, sum(len(e["doors"]) for e in open_now)))
    return result


def month(day, lang):
    year, number, _ = day.split("-")
    return f"{year} 年 {int(number)} 月" if lang == "zh" else f"{MONTHS[int(number) - 1]} {year}"


def item(entry, lang, jobs=True):
    """One project as a list item: unlike a table, it fits any width. Without its jobs for the front page, where people see what the projects are for."""
    words, repo = WORDS[lang], entry["repo"]
    what = (entry["what_zh"] or entry["what"]) if lang == "zh" else entry["what"]
    notes = [FIELD_ZH[entry["field"]] if lang == "zh" else entry["field"]] if entry["field"] else []
    if entry["asked_since"]:
        notes.append(words["asked"].format(since=month(entry["asked_since"], lang)))
    shown = entry["doors"][:2] if jobs else []
    if len(entry["doors"]) > len(shown):
        notes.append(words["more" if jobs else "open"].format(n=len(entry["doors"]) - len(shown)))
    lines = [f"**{entry['grade']}** [{cell(repo)}](https://github.com/{repo})", cell(what[:140]), *(f"→ [{cell(door['job_zh' if lang == 'zh' else 'job'])}]({door['url']})" for door in shown), words["between"].join(notes)]
    return "- " + "<br>".join(line for line in lines if line)


def listing(entries, lang):
    return "\n".join(item(e, lang) for e in entries)


def suffix(lang):
    return ".zh-CN" if lang == "zh" else ""


def lists(listed, today):
    folder = ROOT / "lists"
    for way in WAYS:
        here = [e for e in listed if way in e["ways"] and e["doors"]]
        for lang in ("en", "zh"):
            words, other = WORDS[lang], "en" if lang == "zh" else "zh"
            switch = f"[{'English' if lang == 'zh' else '简体中文'}]({way}{suffix(other)}.md)"
            page = f"# {words[way]}\n\n{words[way + '-is']} {words['title']} {switch}\n\n{listing(here, lang)}\n\n{today.isoformat()}\n"
            (folder / f"{way}{suffix(lang)}.md").write_text(page, encoding="utf-8")


def block(page, name, body):
    pattern = re.compile(rf"(<!-- {name} -->).*?(<!-- /{name} -->)", re.S)
    if not pattern.search(page):
        raise SystemExit(f"README has no place marked {name}")
    return pattern.sub(lambda m: f"{m[1]}\n{body}\n{m[2]}", page)


def showcase(listed, count=12):
    """The best of each kind first, so the front page is not twelve of the same."""
    chosen, owners = [], set()
    for entry in listed:
        owner = entry["repo"].split("/")[0].lower()
        if entry["doors"] and entry["field"] and owner not in owners:
            fields = [e["field"] for e in chosen]
            if fields.count(entry["field"]) < 3:
                chosen.append(entry)
                owners.add(owner)
        if len(chosen) == count:
            break
    return chosen


def taken(rows, read, about, lang, count=3):
    """The latest changes a project took in, told by what it had asked for."""
    words, lines = WORDS[lang], []
    latest = sorted((r for r in rows if r["counts"] and r["accepted"]), key=lambda r: (r["accepted"], r["url"]), reverse=True)[:count]
    for row in latest:
        what, job = about.get(row["repo"].lower()) or {}, read.get(row.get("issue")) or {}
        notes = [words["asked"].format(since=month(row["asked"], lang))] if row.get("asked") else []
        notes.append(words["taken"].format(on=month(row["accepted"], lang)))
        parts = [f"[{cell(row['repo'])}]({row['url']})", cell((what.get(lang) or what.get("en") or "")[:140]),
                 "→ " + cell(job.get(lang) or job.get("en") or row["title"]), words["between"].join(notes)]
        lines.append("- " + "<br>".join(part for part in parts if part))
    return "\n".join(lines) or words["untaken"]


def many(count, one, more):
    return f"{count} {one if count == 1 else more}"


def donor_page(login, entry, rows, about, today):
    """What whoever checks a certificate wants to know: who it is, what became of the changes, and every one of them to open."""
    date = lambda iso: f"{int(iso[8:])} {month(iso, 'en')}"
    name, told = about["donors"].get(login), [about["projects"].get(row["repo"], {}) for row in rows]
    countries, fields = (len({place[part] for place in told if place.get(part)}) for part in ("country", "field"))
    projects, merged, waiting = len({row["repo"] for row in rows}), sum(bool(row["accepted"]) for row in rows), sum(row["state"] == "open" for row in rows)
    numbers = [many(countries, "country", "countries"), many(fields, "field", "fields")] if countries else []
    lines = []
    for row in sorted(rows, key=lambda row: (not row["accepted"], row["state"] != "open")):
        place = about["projects"].get(row["repo"], {})
        where = place.get("country") or place.get("organization") or "country not stated"
        became = "**Merged**" if row["accepted"] else "In review" if row["state"] == "open" else "Closed, not merged"
        what = " · ".join([f"[{cell(row['repo'])}](https://github.com/{row['repo']})", *filter(None, [place.get("field")])])
        lines.append(f"| {became}<br>{where} | {what}<br>[{cell(row['title'])}]({row['url']}) |")  # two columns: a phone has no room for a third
    return "\n".join([
        f"# {name['en'] + f' (@{login})' if name else '@' + login} contributed to {many(projects, 'open-source project', 'open-source projects')}", "",
        f"**{' · '.join([*numbers, f'{merged} merged', f'{waiting} in review'])}** · as of {date(today)}", "",
        "| Status | Project and change |", "|---|---|", *lines, "",
        "The second link of a line opens the change in the project's own repository, with everything that was said about it. "
        "The country is the one the project or whoever keeps it states.", "",
        f"{name['zh'] + f'（@{login}）' if name else f'@{login} '}参与建设了 {projects} 个开源项目{f'，{countries} 个国家，{fields} 个行业' if countries else ''}。"
        f"对方收下了 {merged} 件，还有 {waiting} 件在等对方看。每一行的第二个链接，点开就是对方仓库里的那次改动。国家以项目或作者自己写明的为准。", "",
        f"![Certificate No. {entry['number']:04d}](../certificates/{login}.svg)"]) + "\n"


def donor_pages(book, rows, today):
    about = json.loads((DATA / "about.json").read_text(encoding="utf-8"))
    for folder in ("donors", "certificates"):
        shutil.rmtree(ROOT / folder, ignore_errors=True)
        (ROOT / folder).mkdir()
    (ROOT / "donors" / "README.md").write_text("# Donors 捐的人\n\n" + donor_table(book, "en", limit=None) + "\n", encoding="utf-8")
    (ROOT / "certificates" / "README.md").write_text(
        "# Certificates 捐赠证书\n\nOne file for every donor, drawn again whenever something changes. 每个捐的人一张，有变化就重画。\n", encoding="utf-8")
    for login, entry in book.items():
        mine = [r for r in rows if r["donor"] == login and r["counts"]]
        (ROOT / "certificates" / f"{login}.svg").write_text(certificate(login, entry, mine), encoding="utf-8")
        (ROOT / "donors" / f"{login}.md").write_text(donor_page(login, entry, mine[::-1], about, today), encoding="utf-8")


def donor_table(book, lang, limit=10):
    words = WORDS[lang]
    if not book:
        return words["none"]
    ranked = sorted(book.items(), key=lambda item: (-item[1]["accepted"], item[1]["number"]))[:limit]
    rows = [f"| {e['number']:04d} | [{cell(login)}]({'' if limit is None else 'donors/'}{login}.md) | {LEVEL_WORDS[e['level']][lang == 'zh']} | {e['accepted']} | {e['sent']} |"
            for login, e in ranked]
    accepted = sum(e["accepted"] for e in book.values())
    alone = {login.lower() for login in book} == {config()["repo"].split("/")[0].lower()}
    total = words["sum" if accepted else "ours" if alone else "begun"].format(donors=len(book), accepted=accepted, sent=sum(e["sent"] for e in book.values()))
    return "\n".join([total, "", words["donors"], "|---|---|---|---|---|"] + rows)


def badges(listed):
    folder = ROOT / "badges"
    wanted = {}
    for entry in listed:
        wanted[folder / f"{entry['repo'].lower()}.svg"] = badge(entry["grade"])
    for old in folder.rglob("*.svg"):
        if old not in wanted:
            old.write_text(badge(None), encoding="utf-8")
    for path, picture in wanted.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != picture:
            path.write_text(picture, encoding="utf-8")


def build():
    today = datetime.datetime.now(datetime.timezone.utc).date()
    listed, others = projects(today)
    if not listed:
        raise SystemExit("Nothing was rated. Run signpost.sources and signpost.scan first.")
    pointing, read, about = arms(listed, today), triaged(), described()
    (DATA / "signpost.json").write_text(json.dumps({"made": today.isoformat(), "projects": listed}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DATA / "grades.json").write_text(json.dumps({e["repo"]: e["grade"] for e in sorted(listed, key=lambda e: e["repo"].lower())}, indent=0) + "\n", encoding="utf-8")
    lists(listed, today)
    badges(listed)
    rows = json.loads((DATA / "receipts.json").read_text(encoding="utf-8")) if (DATA / "receipts.json").exists() else []
    book = json.loads((DATA / "donors.json").read_text(encoding="utf-8")) if (DATA / "donors.json").exists() else {}
    donor_pages(book, rows, datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat())  # the day it is where the fund is run
    (ROOT / "assets" / "certificate-example.svg").write_text(example("2026-12-28"), encoding="utf-8")
    for lang in ("en", "zh"):
        words = WORDS[lang]
        (ROOT / "assets" / f"sign-{lang}.svg").write_text(sign([arm[:3] for arm in pointing], lang), encoding="utf-8")
        ways = "\n".join(f"- **[{words[way]}](lists/{way}{suffix(lang)}.md)**<br>{words[way + '-is']}<br>"
                         + words["way"].format(projects=count, jobs=jobs, wait=wait(days, lang)) for way, count, days, jobs in pointing)
        ways += "\n\n" + words["read"].format(read=len(read), ready=sum(bool(v["verdict"] == "ready" and v.get("looked")) for v in read.values()))
        path = ROOT / f"README{suffix(lang)}.md"
        page = path.read_text(encoding="utf-8")
        page = block(page, "ways", ways)
        page = block(page, "top", "\n".join(item(entry, lang, jobs=False) for entry in showcase(listed)))
        page = block(page, "taken", taken(rows, read, about, lang))
        page = block(page, "donors", donor_table(book, lang))
        path.write_text(page.replace("superbling/token-fund", config()["repo"]), encoding="utf-8")
    counts = {name: sum(e["grade"] == name for e in listed) for name, _ in GRADES}
    print(f"rated {len(listed)}: {counts}; with open jobs: {[(w, c) for w, c, _, _ in pointing]}")
    print("not on the list:", dict(sorted(others.items(), key=lambda item: -item[1])))


if __name__ == "__main__":
    build()
