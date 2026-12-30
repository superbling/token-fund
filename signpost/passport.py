"""Draw a donor's passport: who it is and what became of the work on top, and below it a stamp for every country the work went to.

It shows only what GitHub confirms, and the same facts always give the same picture. The stamps are the one place with Chinese on them.
"""
import hashlib
import math
import random
import re
import unicodedata
from html import escape

from . import config, qr
from .draw import FONT, INK, YELLOW, mark

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
PAGE, LEFT, RIGHT, FOLD, EDGE = 1080, 36, 1044, 580, 9  # EDGE: as far as the edge of one stamp may lie on another, as on a real page
ISSUED = "Issued by the Trillion Token Club"
SHEET, GREY, INKS = "#F7F2E4", "#555555", ("#B3261E", "#5C2F86", "#1F4391", "#1D6A45")
MONO = "font-family=\"Menlo,Consolas,'DejaVu Sans Mono',monospace\""
# How wide bold Helvetica draws each sign from the space to the tilde, in thousandths of its size.
BOLD = dict(zip(map(chr, range(32, 127)), map(int, (
    "278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 333 333 584 584 584 611 "
    "975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 556 "
    "333 556 611 556 611 556 333 611 611 278 278 556 278 889 611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584").split())))


def page(login):
    """Where the code leads: every change, to open and check."""
    return f"https://github.com/{config()['repo']}/blob/main/donors/{login}.md"


def day(iso):
    return f"{int(iso[8:])} {MONTHS[int(iso[5:7]) - 1]} {iso[:4]}"


def many(count, one, more):
    return f"{count} {one if count == 1 else more}"


def tally(rows, about):
    """What the passport and the donor's page both count. A change that was turned down is on the page, but nothing is counted for it."""
    alive = [row for row in rows if row["accepted"] or row["state"] == "open"]
    told = [about["projects"].get(row["repo"], {}) for row in alive]
    merged = sum(bool(row["accepted"]) for row in alive)
    return {"projects": len({row["repo"] for row in alive}), **{more: len({place[one] for place in told if place.get(one)}) for one, more in (("country", "countries"), ("field", "fields"))},
            "merged": merged, "waiting": len(alive) - merged}


def spelled(count):
    """23 open-source projects, 11 countries, 13 fields; without the last two while nobody has said where the projects are from."""
    return [many(count["projects"], "open-source project", "open-source projects"),
            *([many(count["countries"], "country", "countries"), many(count["fields"], "field", "fields")] if count["countries"] else [])]


def wide(words, size):
    """How much room words take. Chinese is square; an accent does not make a letter wider."""
    return size * sum(1000 if sign >= "⺀" else BOLD.get(unicodedata.normalize("NFD", sign)[0], 278) for sign in words) / 1000


def put(x, y, words, size, fill=INK, weight=700, anchor=0.0, spacing=0.0, length=None, more=""):
    """Words held to the width they have in Helvetica, so that whatever font the viewer has does not push them over an edge."""
    length = length or wide(words, size) * (1 if weight > 400 else .92) + spacing * len(words)
    apart = f' letter-spacing="{spacing:g}"' if spacing else ""
    return (f'<text x="{x - anchor * length:.1f}" y="{y:.1f}" font-size="{size:.4g}" font-weight="{weight}" fill="{fill}" textLength="{length:.1f}" '
            f'lengthAdjust="spacingAndGlyphs"{apart}{" " + more if more else ""}>{escape(words)}</text>')


# Stamps ---------------------------------------------------------------------

def frame(kind, w, h, inset=0):
    """An oval, a rectangle, one with its corners cut, or a hexagon, centred on nothing."""
    x, y = w / 2 - inset, h / 2 - inset
    if kind == "oval":
        return f'<ellipse rx="{x:g}" ry="{y:g}"/>'
    if kind == "square":
        return f'<rect x="{-x:g}" y="{-y:g}" width="{2 * x:g}" height="{2 * y:g}" rx="{max(2, 16 - inset)}"/>'
    return "<path d=\"M" + "L".join(f"{a:g} {b:g}" for a, b in outline(kind, 2 * x, 2 * y, 34 - inset * .4)) + "Z\"/>"


def outline(kind, w, h, cut=34):
    """Corners around a stamp, clockwise. Those of an oval and of round corners lie just outside the line."""
    x, y = w / 2, h / 2
    if kind == "oval":
        out = 1 / math.cos(math.pi / 24)
        return [(x * out * math.cos(turn), y * out * math.sin(turn)) for turn in (math.pi * step / 12 for step in range(24))]
    if kind == "six":
        return [(-x + 40, -y), (x - 40, -y), (x, 0), (x - 40, y), (-x + 40, y), (-x, 0)]
    k = 9 if kind == "square" else cut
    return [(-x + k, -y), (x - k, -y), (x, -y + k), (x, y - k), (x - k, y), (-x + k, y), (-x, y - k), (-x, -y + k)]


def room(kind, w, h, y):
    """How wide the inside of a stamp is at a height above or below its middle."""
    x, high = w / 2 - 9, h / 2 - 9
    if kind == "oval":
        x *= math.sqrt(max(0, 1 - (y / high) ** 2))
    if kind == "cut":
        x -= max(0, y - (high - 30))
    if kind == "six":
        x -= 40 * y / high
    return 2 * x - 14


def reach(words, size, what):
    """How long a line of a stamp is. The day is set in letters of one width, the country's own name wider apart."""
    return size * .602 * len(words) if what == "day" else wide(words, size) + (2.4 * len(words) if what == "native" else 0)


class Stamp:
    """What a stamp says, from top to bottom, as (size, words, what they are); the shape it gets, and how big the words make that."""

    def __init__(self, lines, index, merged):
        self.merged, self.lines, self.turn = merged, [], (4 + index * 7 % 4 * .8) * (-1) ** index
        tall = [size * (.88 if re.search("[⺀-￿]", words) else .74) for size, words, _ in lines]  # Chinese fills more of its height
        full = sum(tall) + 12 * (len(lines) - 1)
        y = -full / 2
        for (size, words, what), high in zip(lines, tall):
            y += high
            self.lines.append((y - (size * .08 if high > size * .8 else 0), size, words, what))
            y += 12
        spans = [(reach(words, size, what), max(abs(base), abs(base - size * .74))) for base, size, words, what in self.lines]
        self.kind = "square" if len(lines) > 6 else ("oval", "cut", "square", "six")[index % 4]
        fits = []
        for pad in range(20, 64, 4) if self.kind == "oval" else (34,):
            h = full + 2 * pad
            w = next(w for w in range(200, 2000, 4) if all(room(self.kind, w, h, y) >= length for length, y in spans))
            fits.append((w * h + 90 * max(0, h - w * .95) ** 2, w, round(h)))
        _, self.w, self.h = min(fits)
        side = (-1) ** index
        self.label = (side * (self.w / 2 - 62), max(self.h / 2 - 2, self.lines[-1][0] + 37), -7 * side)  # its inner end hangs lower, clear of the words
        self.columns = self.covered()

    def clear(self):
        """The shapes nothing else may cover, turned, around its middle: all within the frame, and the label of one that is merged."""
        shapes = [outline(self.kind, self.w - 2 * EDGE, self.h - 2 * EDGE)]
        if self.merged:
            x, y, turn = self.label
            turn = math.radians(turn)
            shapes.append([(x + a * math.cos(turn) - b * math.sin(turn), y + a * math.sin(turn) + b * math.cos(turn)) for a, b in ((-87, -30), (87, -30), (87, 30), (-87, 30))])
        turn = math.radians(self.turn)
        return [[(x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)) for x, y in shape] for shape in shapes]

    def covered(self, step=4):
        """For every column of the page it touches, counted from its middle: how far up and how far down it goes."""
        found = {}
        for shape in self.clear():
            for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
                (ax, ay), (bx, by) = sorted(((ax, ay), (bx, by)))
                for column in range(math.floor(ax / step), math.floor(bx / step) + 1):
                    for x in (max(ax, column * step), min(bx, (column + 1) * step)):
                        y = ay + (by - ay) * (x - ax) / (bx - ax) if bx - ax > 1e-9 else ay
                        high, low = found.get(column, (y, y))
                        found[column] = (min(high, y, by if bx - ax <= 1e-9 else y), max(low, y, by if bx - ax <= 1e-9 else y))
        return found


def broken(stamps, across):
    """Which stamps share a row, so that the rows are about equally full."""
    widths = [max(stamp.columns) - min(stamp.columns) + 1 for stamp in stamps]
    best = [(0, 0)]
    for end in range(1, len(stamps) + 1):
        tries = []
        for start in range(end - 1, -1, -1):
            left = across - sum(widths[start:end])
            if left < 0 and end - start > 1:
                break
            tries.append((best[start][0] + max(0, left) ** 2 * (.3 if end == len(stamps) else 1), start))
        best.append(min(tries))
    rows, end = [], len(stamps)
    while end:
        rows.append(stamps[best[end][1]:end])
        end = best[end][1]
    return rows[::-1]


def fallen(rows, step=4):
    """Every row side by side, each stamp pushed up until it meets what is above it."""
    first, last = LEFT // step, RIGHT // step
    floor, placed = [FOLD + 24] * (last - first), []
    for row in rows:
        between = (last - first - sum(max(stamp.columns) - min(stamp.columns) + 1 for stamp in row)) / (len(row) + 1)
        at = first + between
        for stamp in row:
            middle = round(at) - min(stamp.columns)
            y = max(floor[middle + column - first] - up for column, (up, _) in stamp.columns.items()) + 2
            for column, (_, down) in stamp.columns.items():
                floor[middle + column - first] = y + down
            placed.append((stamp, middle * step, math.ceil(y)))
            at += max(stamp.columns) - min(stamp.columns) + 1 + between
    return placed, floor


def arranged(stamps, seed, tries=400):
    """Where each stamp goes, as (stamp, x, y), then where the last words and the page end.

    The merged ones come first. Of many orders it is the one that makes the shortest page, with no two alike side by side if that can be had.
    """
    dice, best, words = random.Random(seed), None, slice((54 - LEFT) // 4, int(54 + wide(ISSUED, 26) - LEFT) // 4)
    first, rest = [stamp for stamp in stamps if stamp.merged], [stamp for stamp in stamps if not stamp.merged]
    for _ in range(tries if len(stamps) > 2 else 1):
        rows = broken(first + rest, (RIGHT - LEFT) // 4)
        placed, floor = fallen(rows)
        last = math.ceil(max(floor[words])) + EDGE + 44
        height = max(last + 54, math.ceil(max(floor)) + EDGE + 40)
        alike = sum((one.turn > 0) == (other.turn > 0) or one.kind == other.kind for row in rows for one, other in zip(row, row[1:]))
        if best is None or height + 12 * alike < best[0]:
            best = height + 12 * alike, placed, last, height
        dice.shuffle(first)
        dice.shuffle(rest)
    return best[1:]


def stamped(where, rows, about, index):
    """The stamp of one country: its name in its own language and in Chinese, the projects, what they are, and a day.

    Merged means that every project there has taken something, and the day is the last one on which it did; else it is the last day something was sent.
    """
    names = list(dict.fromkeys(row["repo"] for row in sorted(rows, key=lambda row: not row["accepted"])))
    taken, told = {row["repo"] for row in rows if row["accepted"]}, [about["projects"].get(repo, {}) for repo in names]
    native, chinese = about["places"][where]
    merged = len(taken) == len(names)
    lines = [(22, native, "native"), (46, chinese, "chinese")]
    for repo in names[:5 if len(names) == 5 else 4]:
        name = repo.split("/")[-1]
        name = name if len(name) <= 34 else name[:33] + "…"
        lines.append((min(25, 25 * 286 / wide(name, 25)), name, "taken" if repo in taken and len(taken) < len(names) else "name"))
    if len(names) > 5:
        lines.append((23, f"+ {len(names) - 4} more", "name"))
    fields = [about["fields"][field] for field in dict.fromkeys(place["field"] for place in told if place.get("field"))]
    if what := told[0].get("zh") if len(names) == 1 else " · ".join(fields[:3]) if len(names) < 4 else None:
        lines.append((23, what, "what"))
    lines.append((22, day(max((row["accepted"] or "") if merged else row["opened"] for row in rows)).upper(), "day"))
    return Stamp(lines, index, merged)


def pressed(stamp, x, y, ink):
    """Yellow and black once everything on it is merged, else the ink of a stamp pad, a little worn."""
    ink, out = INK if stamp.merged else ink, []
    for base, size, words, what in stamp.lines:
        if what == "taken":
            length = wide(words, size) + 18
            out.append(f'<rect class="taken" x="{-length / 2:.1f}" y="{base - size * .94:.1f}" width="{length:.1f}" height="{size * 1.26:.1f}" fill="{YELLOW}"/>')
        out.append(put(0, base, words, size, INK if what == "taken" else ink, 600 if what in ("what", "day") else 700, .5, 2.4 if what == "native" else 0,
                       reach(words, size, what), MONO if what == "day" else ""))
    place = f'<g transform="translate({x} {y}) rotate({stamp.turn:g})">'
    if stamp.merged:
        a, b, turn = stamp.label
        return (f'{place}<g fill="{YELLOW}" stroke="{INK}" stroke-width="7">{frame(stamp.kind, stamp.w, stamp.h)}</g><g fill="none" stroke="{INK}" stroke-width="2.5">'
                f'{frame(stamp.kind, stamp.w, stamp.h, 11)}</g>{"".join(out)}<g transform="translate({a:g} {b:.1f}) rotate({turn})"><rect x="-84" y="-27" width="168" height="54" '
                f'fill="{INK}" stroke="{SHEET}" stroke-width="5"/>{put(0, 12, "MERGED", 34, YELLOW, anchor=.5, spacing=1)}</g></g>')
    return (f'{place}<g fill="none" stroke="{ink}" stroke-width="4">{frame(stamp.kind, stamp.w, stamp.h)}</g><g fill="none" stroke="{ink}" stroke-width="1.6">'
            f'{frame(stamp.kind, stamp.w, stamp.h, 9)}</g>{"".join(out)}<g fill="url(#worn)">{frame(stamp.kind, stamp.w + 6, stamp.h + 6)}</g></g>')


def inked(placed):
    """An ink for each stamp, as far as can be from the last one in that ink."""
    used = []
    for stamp, x, y in placed:
        ink = max(INKS, key=lambda ink: min((math.hypot(x - a, y - b) for other, a, b in used if other == ink), default=9999))
        used.append((None if stamp.merged else ink, x, y))
        yield stamp, x, y, ink


# The page itself ------------------------------------------------------------

def pattern(account):
    """The picture GitHub gives an account that has not chosen one: five by five, mirrored, from the number of the account."""
    marks = hashlib.md5(str(account).encode()).hexdigest()
    on = [[int(marks[5 * abs(column - 2) + row], 16) % 2 == 0 for column in range(5)] for row in range(5)]
    return ["".join("#" if filled else "." for filled in line) for line in on]


def waves(name, high, long):
    """One line of the paper's pattern. Drawn many times, each a little further along, it makes all of it."""
    points = [(x, high * math.sin(2 * math.pi * x / long) + high / 2 * math.sin(5 * math.pi * x / long)) for x in range(-24, PAGE + 2 * long + 24, 12)]
    middle = [((ax + bx) / 2, (ay + by) / 2) for (ax, ay), (bx, by) in zip(points, points[1:])]
    return f'<path id="{name}" d="M{middle[0][0]:g} {middle[0][1]:.1f}' + "".join(f"Q{x:g} {y:.1f} {a:g} {b:.1f}" for (x, y), (a, b) in zip(points[1:], middle[1:])) + '"/>'


def paper(height):
    lines = [f'<use href="#near" x="{-(index * 17 % 520)}" y="{30 + 16 * index}"/>' for index in range(34)]
    lines += [f'<use href="#far" x="{-(index * 22 % 660)}" y="{FOLD + 24 + 16 * index}"/>' for index in range((height - FOLD - 24) // 16)]
    return f'<g fill="none" stroke="#C79A00" stroke-width="1.1" opacity=".27">{"".join(lines)}</g>'


def worn():
    """Where the ink did not take."""
    dice = random.Random(3)
    specks = "".join(f"M{dice.uniform(0, 157):.1f} {dice.uniform(0, 157):.1f}l{dice.uniform(.6, 2.6):.1f} {dice.uniform(-.9, .9):.1f} {dice.uniform(-1.2, .3):.1f} {dice.uniform(.7, 2.2):.1f}z" for _ in range(620))
    return f'<pattern id="worn" width="160" height="160" patternUnits="userSpaceOnUse"><path d="{specks}" fill="{SHEET}"/></pattern>'


def code(x, y, side, words):
    """Four modules of white around it, or a phone takes long to find it."""
    grid = qr.modules(words)
    unit = side / (len(grid) + 8)
    dark = "".join(f"M{x + (c + 4) * unit:.2f} {y + (r + 4) * unit:.2f}h{unit:.2f}v{unit:.2f}h{-unit:.2f}z" for r, line in enumerate(grid) for c, bit in enumerate(line) if bit)
    return (f'<rect x="{x}" y="{y}" width="{side}" height="{side}" fill="#FFFFFF" stroke="{INK}" stroke-width="3"/>'
            f'<path d="{dark}" fill="{INK}" stroke="{INK}" stroke-width=".25"/>')


def machine(*parts):
    """A line as at the foot of a real passport: capitals and digits, the rest filled up."""
    line = "<<".join(re.sub("[^A-Z0-9]", "<", part.upper()) for part in parts)[:48]
    return line.ljust(48, "<")


def passport(login, entry, rows, about, today, leads=None):
    """entry: the donor's level, and the number of the account if known. leads: where the code goes if not to the donor's page."""
    name, count = (about["donors"].get(login) or {}).get("en"), tally(rows, about)
    first, *others = spelled(count)
    number, *projects = first.split()
    places = {}
    for row in rows:
        if row["accepted"] or row["state"] == "open":
            told = about["projects"].get(row["repo"], {})
            places.setdefault(told.get("country") or told.get("organization") or "", []).append(row)
    ordered = sorted(places.items(), key=lambda place: not all(row["accepted"] for row in place[1]))
    placed, last, height = arranged([stamped(where, here, about, index) for index, (where, here) in enumerate(ordered)], login)
    handle = "@" + login
    big, small = (name, handle) if name else (handle, "")
    shrink = min(1, 440 / (wide(big, 66) + (20 + wide(small, 32) * .92 if small else 0)))
    beside = 338 + wide(number, 122 * min(1, 3 / len(number))) - 4 * len(number)
    says = ", ".join([f"{name} ({handle})" if name else handle, first, *others, f"{count['merged']} merged", f"{count['waiting']} in review", f"as of {day(today)}"])
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PAGE} {height}" width="{PAGE}" height="{height}" role="img" aria-label="Contributor passport: {escape(says)}" {FONT}>',
        f'<defs>{worn()}{waves("near", 9, 260)}{waves("far", 11, 330)}<linearGradient id="fold" x2="0" y2="1"><stop stop-opacity="0"/><stop offset=".5" stop-opacity=".2"/>'
        f'<stop offset="1" stop-opacity="0"/></linearGradient><clipPath id="sheet"><rect x="24" y="24" width="{PAGE - 48}" height="{height - 48}" rx="20"/></clipPath></defs>',
        f'<rect width="{PAGE}" height="{height}" fill="{YELLOW}"/><g clip-path="url(#sheet)"><rect width="{PAGE}" height="{height}" fill="{SHEET}"/>{paper(height)}'
        f'<rect y="{FOLD - 22}" width="{PAGE}" height="44" fill="url(#fold)"/><path d="M0 {FOLD}H{PAGE}" stroke="#8B7A45" stroke-width="1.5"/></g>',
        f'<path d="M54 50H738L771 83L738 116H54Z" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>', put(74, 98, config()["name"].upper(), 42), put(372, 97, "Contributor Passport", 36, weight=400),
        f'<rect x="54" y="138" width="240" height="240" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>',
        f'<path d="{"".join(f"M{74 + 40 * c} {158 + 40 * r}h40v40h-40z" for r, line in enumerate(pattern(entry.get("account") or login)) for c, on in enumerate(line) if on == "#")}" fill="{INK}"/>',
        code(784, 138, 242, leads or page(login)),
        put(322, 192, big, 66 * shrink), put(322 + wide(big, 66 * shrink) + 20 * shrink, 192, small, 32 * shrink, GREY, 400) if small else "",
        put(318, 306, number, 122 * min(1, 3 / len(number)), spacing=-4), put(beside, 258, projects[0], 41), put(beside, 304, projects[1], 41)]
    x = 322
    for number, words in (each.split() for each in others):
        parts += [put(x, 374, number, 56), put(x + wide(number, 56) + 11, 374, words, 37)]
        x += wide(number, 56) + wide(words, 37) + 35
    merged, waiting = f"Merged {count['merged']}", f"In review {count['waiting']}"
    x = 104 + wide(merged, 31) + 58
    parts += [mark(74, 422, entry["level"], .57), put(104, 433, merged, 31), f'<path d="M{x:.0f} 409L{x + 19:.0f} 422L{x:.0f} 435L{x - 19:.0f} 422Z" fill="none" stroke="#666666" stroke-width="3"/>',
              put(x + 30, 433, waiting, 31, GREY), put(1026, 433, f"As of {day(today)}", 30, "#444444", 400, 1),
              put(54, 480, "Verify every contribution at", 31, weight=400, spacing=1.5), put(1026, 480, f"github.com/{config()['repo']}", 31, anchor=1, spacing=1.5),
              put(54, 526, machine(config()["name"].replace(" ", ""), *([name] if name else []), login), 33, "#222222", 400, length=972, more=MONO),
              put(54, 563, machine(*(each.replace(" ", "") for each in (f"{count['projects']} {projects[1]}", *others, f"{count['merged']} merged"))), 33, "#222222", 400, length=972, more=MONO),
              *(pressed(*each) for each in sorted(inked(placed), key=lambda each: each[0].merged)), put(54, last, ISSUED, 26, "#333333", 400), "</svg>"]
    return "\n".join(part for part in parts if part) + "\n"


def example(today):
    """The passport shown on the front page, of nobody, with projects that do not exist."""
    about = {"donors": {"your-name": {"en": "Your Name"}},
             "places": {"Kenya": ["KENYA", "肯尼亚"], "Portugal": ["PORTUGAL", "葡萄牙"], "India": ["INDIA", "印度"], "Chile": ["CHILE", "智利"]},
             "fields": {"Health": "医疗", "Environment": "环境", "Education": "教育", "Transport": "交通"},
             "projects": {"village/clinic-records": {"country": "Kenya", "field": "Health", "zh": "乡村诊所病历"}, "harbour/tide-tables": {"country": "Portugal", "field": "Environment", "zh": "潮汐表"},
                          "school/large-print": {"country": "India", "field": "Education", "zh": "大字课本"}, "valley/bus-times": {"country": "Chile", "field": "Transport", "zh": "山谷班车"},
                          "meadow/bird-counts": {"country": "Portugal", "field": "Environment", "zh": "数鸟"}}}
    merged = ("village/clinic-records", "school/large-print", "meadow/bird-counts")
    rows = [{"repo": repo, "opened": today, "accepted": today if repo in merged else None, "state": "merged" if repo in merged else "open"} for repo in about["projects"]]
    return passport("your-name", {"level": "yellow"}, rows, about, today, "https://github.com/" + config()["repo"])
