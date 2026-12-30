import hashlib
import json
import random
import re
import unittest
import xml.dom.minidom

from signpost import DATA, passport, qr

ABOUT = {"donors": {"ann": {"en": "Ann", "zh": "安"}},
         "places": {"🇮🇹 Italy": ["ITALIA", "意大利"], "🇯🇵 Japan": ["NIPPON", "日本"], "🇺🇳 United Nations": ["FAO · ROMA", "联合国"], "": ["GITHUB", "五湖四海"]},
         "fields": {"Health": "医疗", "Games": "游戏"},
         "projects": {"a/clinic": {"country": "🇮🇹 Italy", "field": "Health", "zh": "献血者网页"}, "b/dice": {"country": "🇮🇹 Italy", "field": "Games", "zh": "掷骰子"},
                      "c/forest": {"organization": "🇺🇳 United Nations", "field": "Health", "zh": "看森林"}, "d/cards": {"country": "🇯🇵 Japan", "field": "Games", "zh": "纸牌"}}}


def row(repo, state="open", number=1, opened="2026-12-28"):
    return {"repo": repo, "url": f"https://github.com/{repo}/pull/{number}", "title": "Mend it", "opened": opened, "state": state,
            "accepted": "2026-12-29" if state == "merged" else None}


def drawn(*rows, login="ann", level="yellow", about=ABOUT, **more):
    return passport.passport(login, {"level": level, **more}, list(rows), about, "2026-12-30")


def words(picture):
    return ["".join(node.data for node in text.childNodes) for text in xml.dom.minidom.parseString(picture.encode("utf-8")).getElementsByTagName("text")]


class Code(unittest.TestCase):
    def test_the_code_is_the_one_a_reader_understood(self):
        """A phone's reader got this very address out of the code with this fingerprint. If the drawing changes, have a reader read it again."""
        grid = qr.modules("https://github.com/superbling/token-fund/blob/main/donors/superbling.md")
        self.assertEqual((len(grid), hashlib.sha256("".join(str(bit) for line in grid for bit in line).encode()).hexdigest()[:16]), (33, "e945feddf0f7f6c0"))

    def test_the_longest_name_github_allows_still_fits(self):
        self.assertEqual(len(qr.modules(passport.page("b" * 39))), 37)
        with self.assertRaises(ValueError):
            qr.modules("https://github.com/" + "x" * 100)


class Facts(unittest.TestCase):
    def test_a_stamp_for_every_country_and_none_twice(self):
        said = words(drawn(row("a/clinic"), row("a/clinic", number=2), row("b/dice"), row("c/forest"), row("d/cards"), row("e/unknown")))
        self.assertEqual({one: said.count(one) for one in ("意大利", "日本", "联合国", "五湖四海", "clinic", "dice", "unknown")},
                         {"意大利": 1, "日本": 1, "联合国": 1, "五湖四海": 1, "clinic": 1, "dice": 1, "unknown": 1})
        self.assertIn("医疗 · 游戏", said)  # several projects: their fields
        self.assertIn("纸牌", said)  # one alone: what it is
        self.assertIn("5 open-source projects 2 countries 2 fields Merged 0 In review 6 ", " ".join(said))

    def test_the_numbers_are_those_of_the_donors_page(self):
        """An organization is no country, a project helped twice is one project, and a change that was turned down is not in review."""
        said = words(drawn(row("a/clinic", "merged"), row("a/clinic", "closed", 2), row("c/forest")))
        self.assertIn("2 open-source projects 1 country 1 field Merged 1 In review 1 ", " ".join(said))
        self.assertIn("2PROJECTS<<1COUNTRY<<1FIELD<<1MERGED".ljust(48, "<"), said)

    def test_yellow_is_for_what_was_merged(self):
        self.assertEqual(words(drawn(row("d/cards"))).count("MERGED"), 0)
        self.assertEqual(words(drawn(row("d/cards", "merged"), row("c/forest"))).count("MERGED"), 1)
        partly = drawn(row("a/clinic", "merged"), row("b/dice"))  # one of two in Italy: that name alone
        self.assertEqual((words(partly).count("MERGED"), partly.count('class="taken"')), (0, 1))

    def test_the_day_on_a_stamp(self):
        """Of a merged one the day it was merged, whatever was sent since; of any other the last day something was sent."""
        said = words(drawn(row("d/cards", "merged"), row("d/cards", number=2, opened="2026-12-30"), row("a/clinic"), row("b/dice", opened="2026-12-27")))
        self.assertEqual([one for one in said if one.endswith(" DEC 2026")], ["28 DEC 2026", "29 DEC 2026"])  # Italy, then what lies on top: Japan

    def test_what_was_turned_down_leaves_no_stamp(self):
        said = words(drawn(row("a/clinic"), row("d/cards", "closed")))
        self.assertNotIn("日本", said)
        self.assertIn("意大利", said)

    def test_many_projects_in_a_country_do_not_make_an_endless_stamp(self):
        rows = [row(f"x/p{number}", "merged" if number == 40 else "open") for number in range(41)]
        said = words(drawn(*rows))
        self.assertIn("p40", said)  # what was merged comes first
        self.assertIn("+ 37 more", said)
        self.assertEqual(sum(bool(re.fullmatch(r"p\d+", one)) for one in said), 4)

    def test_somebody_nobody_has_told_us_about(self):
        said = words(drawn(row("a/clinic"), login="some-very-long-name-39-characters-long-", about={**ABOUT, "projects": {}}))
        self.assertIn("@some-very-long-name-39-characters-long-", said)
        self.assertIn("1 open-source project Merged 0 In review 1 ", " ".join(said))

    def test_the_avatar_is_the_pattern_github_gives_an_account(self):
        self.assertEqual(passport.pattern(200555048), ["#####", ".....", "#...#", ".....", "##.##"])


class Drawing(unittest.TestCase):
    def test_hostile_words_stay_words(self):
        about = {**ABOUT, "donors": {"ann<&>": {"en": "<b>\"Ann'", "zh": ""}}}
        picture = drawn(row('a<script>/"b"&c<script>', "merged"), row("a/clinic"), login="ann<&>", about=about)
        self.assertNotIn("<script", picture)
        self.assertNotIn("<b>", picture)
        self.assertIn("<b>\"Ann'", words(picture))

    def test_the_same_facts_give_the_same_picture(self):
        rows = [row("a/clinic", "merged"), row("b/dice"), row("c/forest"), row("d/cards"), row("e/unknown")]
        self.assertEqual(drawn(*rows), drawn(*rows))

    def test_no_stamp_covers_another_or_leaves_the_page(self):
        """Their edges may lie on one another, as on a real page; what is within them may not."""
        dice = random.Random(7)
        for count in (1, 2, 3, 5, 9, 14, 30):
            stamps = [passport.Stamp([(22, "X" * dice.randint(3, 10), "native"), (46, "国" * dice.randint(2, 4), "chinese"), *[(25, "n" * dice.randint(3, 24), "name") for _ in range(dice.randint(1, 5))]],
                                     index, dice.random() < .3) for index in range(count)]
            placed, last, height = passport.arranged(stamps, "ann", tries=20)
            self.assertEqual(len(placed), count)
            shapes = [[[(x + cx, y + cy) for x, y in corners] for corners in stamp.clear()] for stamp, cx, cy in placed]
            footer = [(54, last - 30), (54 + passport.wide(passport.ISSUED, 26), last - 30), (54 + passport.wide(passport.ISSUED, 26), last + 10), (54, last + 10)]
            for shape in shapes:
                for x, y in (point for corners in shape for point in corners):
                    self.assertTrue(24 + passport.EDGE <= x <= 1056 - passport.EDGE and passport.FOLD + passport.EDGE < y <= height - 24 - passport.EDGE, (count, x, y))
                self.assertTrue(all(apart(corners, footer) for corners in shape), count)
            for index, one in enumerate(shapes):
                for other in shapes[index + 1:]:
                    self.assertTrue(all(apart(a, b) for a in one for b in other), count)


def apart(one, other):
    """Two convex shapes do not overlap if some side of either has the other wholly beyond it."""
    for shape in (one, other):
        for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
            across = lambda point: (point[0] - ax) * (by - ay) - (point[1] - ay) * (bx - ax)
            here, there = [across(p) for p in one], [across(p) for p in other]
            if max(here) <= min(there) + 1e-6 or max(there) <= min(here) + 1e-6:
                return True
    return False


class KeptByHand(unittest.TestCase):
    """data/about.json has a word for whatever a stamp needs."""

    def test_every_place_and_field_has_its_words(self):
        about = json.loads((DATA / "about.json").read_text(encoding="utf-8"))
        told = about["projects"].values()
        self.assertLessEqual({place.get("country") or place.get("organization") or "" for place in told} | {""}, set(about["places"]))
        self.assertLessEqual({place["field"] for place in told}, set(about["fields"]))
        for repo, place in about["projects"].items():
            self.assertTrue(re.fullmatch(r"[一-鿿]{2,8}", place["zh"]), repo)


if __name__ == "__main__":
    unittest.main()
