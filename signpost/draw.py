"""Draw the sign and the badges as plain SVG, and the trail marks that stand for a donor's level.

The look is the Swiss hiking sign: yellow boards that end in a point, black words, a destination and how long it takes;
the yellow diamond is the mark painted along the way between two signs.
"""
from html import escape

from . import config

YELLOW, INK, STEEL, PAPER = "#FFCC00", "#111111", "#8D9196", "#FFFFFF"
FONT = ("font-family=\"Frutiger,'Helvetica Neue',Helvetica,Arial,'PingFang SC','Hiragino Sans GB',"
        "'Microsoft YaHei','Noto Sans CJK SC',sans-serif\"")

WORDS = {
    "en": {
        "place": "Your leftover tokens", "height": "gone at the next reset",
        "raised-hand": "Raised hands", "public-good": "Public goods", "load-bearing": "Load-bearing",
        "raised-hand-line": "asked for help, waiting", "public-good-line": "health, schools, climate, waiting",
        "load-bearing-line": "kept up by one person, waiting",
        "alt": "A yellow hiking sign with three boards",
    },
    "zh": {
        "place": "你用不完的额度", "height": "每周清零",
        "raised-hand": "挂求助牌的小项目", "public-good": "公益项目", "load-bearing": "一个人撑着的底层库",
        "raised-hand-line": "自己开口求助，已经等了", "public-good-line": "医疗、教育、环保，已经等了",
        "load-bearing-line": "很多软件靠它，已经等了",
        "alt": "一块黄色的徒步路标，三个方向",
    },
}


def text(x, y, words, size, anchor="start", weight=400, fill=INK, extra=""):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{fill}" {extra}>{escape(str(words))}</text>')


def wait(days, lang):
    years, months = divmod(round(days / 30.44), 12)
    if lang == "zh":
        return (f"{years} 年" if years else "") + (f" {months} 个月" if months and years else f"{months} 个月" if months else "")
    return " ".join(part for part in (f"{years} yr" if years else "", f"{months} mo" if months else "") if part)


def board(y, right, title, count, line, waited, width=600, height=92, tip=44):
    """One arm. right: which way it points."""
    x = 118 if right else 42
    if right:
        shape = f"M{x} {y}H{x + width - tip}L{x + width} {y + height / 2}L{x + width - tip} {y + height}H{x}Z"
        left, end = x + 24, x + width - tip - 6
    else:
        shape = f"M{x + tip} {y}H{x + width}V{y + height}H{x + tip}L{x} {y + height / 2}Z"
        left, end = x + tip + 6, x + width - 24
    return (f'<path d="{shape}" fill="{YELLOW}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'
            + text(left, y + 42, title, 33, weight=700) + text(end, y + 42, count, 33, "end", 700)
            + text(left, y + 76, line, 25) + text(end, y + 76, waited, 25, "end"))


def sign(arms, lang="en"):
    """arms: [(way, how many projects, typical wait in days)]"""
    words = WORDS[lang]
    height = 172 + 112 * len(arms) + 74
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" width="760" height="{height}" '
             f'role="img" aria-label="{escape(words["alt"])}" {FONT}>',
             f'<rect x="371" y="18" width="18" height="{height - 18}" fill="{STEEL}"/>',
             f'<rect x="371" y="18" width="5" height="{height - 18}" fill="#B4B8BC"/>',
             f'<rect x="367" y="10" width="26" height="10" rx="2" fill="#6F7377"/>',
             f'<rect x="180" y="42" width="400" height="88" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>',
             text(380, 81, words["place"], 31, "middle", 700), text(380, 115, words["height"], 23, "middle")]
    for index, (way, projects, days) in enumerate(arms):
        parts.append(board(158 + 112 * index, index % 2 == 0, words[way], f"{projects:,}", words[way + "-line"], wait(days, lang)))
    y = 158 + 112 * len(arms) + 26
    parts.append(f'<path d="M380 {y - 20}L408 {y}L380 {y + 20}L352 {y}Z" fill="{YELLOW}" stroke="{INK}" stroke-width="2"/>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def badge(grade):
    """For a project's own README."""
    label = grade or "not rated"
    side = 20 + 13 * len(label) if grade else 92
    width = 98 + side
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="28" viewBox="0 0 {width} 28" role="img" '
            f'aria-label="{config()["name"]}: {escape(label)}" {FONT}>'
            f'<path d="M1 1H{width - 12}L{width - 1} 14L{width - 12} 27H1Z" fill="{YELLOW}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
            + text(11, 19, config()["name"], 14) + text(width - 16, 19.5, label, 16 if grade else 14, "end", 700) + "</svg>\n")


# The Swiss trail marks: yellow for walking paths, white-red-white for mountains, white-blue-white for alpine routes.
MARKS = {"start": None, "yellow": YELLOW, "red": "#D8232A", "blue": "#0A6EB4"}
LEVEL_WORDS = {"start": ("On the way", "已上路"), "yellow": ("Yellow mark", "黄标"), "red": ("Red mark", "红标"), "blue": ("Blue mark", "蓝标")}


def mark(x, y, level, size=1.0):
    """The trail mark of a level, centred on x, y."""
    if level in ("start", "yellow"):
        a, b = 34 * size, 22 * size
        fill = YELLOW if level == "yellow" else PAPER
        return (f'<path d="M{x:g} {y - b:g}L{x + a:g} {y:g}L{x:g} {y + b:g}L{x - a:g} {y:g}Z" fill="{fill}" stroke="{INK}" stroke-width="2" '
                f'stroke-linejoin="round"/>')
    w, h = 62 * size, 42 * size
    return (f'<rect x="{x - w / 2:g}" y="{y - h / 2:g}" width="{w:g}" height="{h:g}" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
            f'<rect x="{x - w / 2 + 1:g}" y="{y - h / 6:g}" width="{w - 2:g}" height="{h / 3:g}" fill="{MARKS[level]}"/>')
