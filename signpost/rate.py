"""From facts to a grade. No network, no model: anyone can redo the sum by hand.

Two scores out of ten. worth: how much a project deserves help; half of it is whether the project matters to anyone but its
owner. room: whether help that arrives will be looked at. The lower one decides the grade, because help nobody can review is
not help.
"""
import datetime
import hashlib

FIELDS = ("health", "education", "science", "culture", "environment", "accessibility", "civic", "safety")
GRADES = (("AAA", 8), ("AA", 6), ("A", 4), ("B", 2))
# Whom a project serves, as somebody read it, and why the last three are not on the list.
SERVES = {
    "others": None,
    "itself": "made for its owner's own use",
    "company": "belongs to a business that can pay for it",
    "coin": "to do with cryptocurrency",
}
WAYS = ("raised-hand", "public-good", "load-bearing")
# How often a project is pointed at, and how many donated changes may lie open there at once.
SHARE = {"AAA": 8, "AA": 4, "A": 2, "B": 1}
SOON = 4  # times that for one that answers soon: about half the gifts then go where somebody is waiting for them
OPEN_AT_ONCE = {"AAA": 3, "AA": 2, "A": 1, "B": 1}


def left_out(facts):
    """Why a project is not on the list, or None when it is."""
    if facts.get("gone"):
        return "gone"
    if facts.get("off") or not (facts.get("terms") or {"welcome": True})["welcome"]:
        return "asked to be left off"
    if facts["archived"]:
        return "archived"
    if facts["fork"]:
        return "a fork"
    if not facts["license"] or facts["license"] == "NOASSERTION":
        return "no open source license"
    if facts["gate"] != "open":
        return "takes changes from its own team only" if facts["gate"] == "collaborators" else "takes no pull requests"
    if facts["ai"] == "no":
        return "does not take AI help"
    if not facts["human_commits_90d"]:
        return "no person has worked on it for 90 days"
    return None


def mark(words):
    """Tells whether a text is still the one somebody read."""
    return hashlib.sha256(words.encode("utf-8")).hexdigest()[:12]


def unread(facts, note):
    if not note:
        return "nobody has read yet what it does"
    if facts["ai"] == "rules" and note.get("ai_read") != facts["ai_mark"]:
        return "nobody has read yet what it says about AI"
    return None


def not_for_the_list(facts, note):
    """Why a project is left out after what somebody read about it, or None."""
    if unread(facts, note):
        return unread(facts, note)
    if facts["ai"] == "rules" and not note["takes_ai"]:
        return "does not take AI help"
    if SERVES[note["serves"]]:
        return SERVES[note["serves"]]
    if not note["field"] and not set(facts["ways"]) & set(WAYS):
        return "tagged with a public cause, but does no public good"
    return None


def _matters(facts, field):
    dependents = facts.get("dependents") or 0
    if facts.get("public_good"):
        return "on the Digital Public Goods registry", 5
    for floor, points in ((1_000_000, 5), (100_000, 4), (10_000, 3), (1_000, 2)):
        if dependents >= floor and points >= (3 if field else 0):
            return f"{dependents:,} repositories depend on it", points
    if field:
        return f"does public good: {field}", 3
    return "public good not established", 0


def _alone(facts):
    came = facts["outside_people"]
    full = facts["window_days"] >= 365
    if came == 0 and full:
        return "nobody from outside came in a year", 2
    if came <= 2:
        return f"{came} from outside came lately" if came else "nobody from outside came lately", 1
    if facts.get("package"):
        return "one person alone can release it", 1
    return f"{came} from outside came lately", 0


def _asked(facts, today):
    if not facts["asked"]:
        return "has not asked for help", 0
    days = (today - datetime.date.fromisoformat(facts["asked_since"])).days
    return f"asked for help {days} days ago", 2 if days >= 365 else 1


def _queue(facts):
    waiting = facts["queue"]
    for ceiling, points in ((1, 4), (3, 3), (9, 2), (24, 1)):
        if waiting <= ceiling:
            return f"{waiting} waiting for review", points
    return f"{waiting} waiting for review", 0


def _record(facts):
    settled, merged = facts["settled"], facts["merged_30d"]
    if settled < 3:
        return "too few came from outside to tell", 2
    share = merged / settled
    for floor, points in ((0.6, 4), (0.4, 3), (0.2, 2)):
        if share >= floor:
            break
    else:
        points = 1 if merged else 0
    return f"{merged} of {settled} people from outside had their changes merged within 30 days", points


def answers_soon(facts, today):
    """Its owner was at it in the last two weeks, and takes the changes of most people from outside within a month."""
    settled, merged = facts["settled"], facts["merged_30d"]
    return bool(merged and merged / settled > 0.5 and facts["queue"] <= 5 and facts["last_human_commit"]
                and (today - datetime.date.fromisoformat(facts["last_human_commit"])).days <= 14)


def takes(facts):
    """The odds that it takes the change of somebody from outside within a month, going by the last ones; even odds where there were none."""
    return round((facts["merged_30d"] + 1) / (facts["settled"] + 2), 2)


def soonest(rows, today=None):
    """Rows in the order to read them: first the projects that answer soon and take the most, since help is worth most there."""
    today = today or datetime.date.today()
    return sorted(rows, key=lambda row: (1, 0, row["repo"]) if row.get("gone") or not answers_soon(row, today) else (0, -takes(row), row["repo"]))


def rate(facts, note, today=None):
    """note is what somebody who read about the project kept in data/described.json, or None."""
    today = today or datetime.date.today()
    reason = left_out(facts) or not_for_the_list(facts, note)
    if reason:
        return {"grade": None, "left_out": reason}
    worth = [_matters(facts, note["field"]), _alone(facts), _asked(facts, today), ("its owner is still at it", 1)]
    room = [_queue(facts), _record(facts), ("has automatic checks", 1) if facts["checks"] else ("no automatic checks", 0),
            ("says how to contribute", 1) if facts["guided"] else ("does not say how to contribute", 0)]
    result = {"worth": sum(p for _, p in worth), "room": sum(p for _, p in room), "worth_points": worth, "room_points": room}
    low = min(result["worth"], result["room"])
    result["grade"] = next((name for name, floor in GRADES if low >= floor), None)
    if result["grade"] is None:
        result["left_out"] = "score too low to publish"
    return result
