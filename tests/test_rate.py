import datetime
import unittest

from signpost import rate

TODAY = datetime.date(2026, 12, 27)


def project(**changes):
    """A small project that asked for help three years ago and that nobody from outside came to."""
    base = {
        "repo": "someone/something", "ways": ["raised-hand"], "license": "MIT", "archived": False, "fork": False, "gate": "open",
        "ai": "none", "human_commits_90d": 5, "asked": 1, "asked_since": "2023-04-22",
        "doors": [{"number": 1}], "queue": 0, "outside": 0, "outside_people": 0, "settled": 0, "merged_30d": 0,
        "window_days": 365, "checks": True, "guided": True,
    }
    base.update(changes)
    return base


def rated(field=None, serves="others", **changes):
    return rate.rate(project(**changes), {"field": field, "serves": serves}, TODAY)


class Grades(unittest.TestCase):
    def grade(self, *args, **changes):
        return rated(*args, **changes)["grade"]

    def test_meaningful_neglected_and_ready_is_the_top_grade(self):
        self.assertEqual(self.grade(field="health"), "AAA")

    def test_the_lower_of_the_two_scores_decides(self):
        # Worth every point, but 86 pull requests are already waiting and none of 30 was merged in time.
        swamped = rated(ways=["public-good"], public_good="X", queue=86, outside=76, outside_people=42, settled=30, merged_30d=0)
        self.assertGreaterEqual(swamped["worth"], 6)
        self.assertLess(swamped["room"], 4)
        self.assertEqual(swamped["grade"], "B")

    def test_a_project_that_does_no_proven_good_never_gets_past_A(self):
        self.assertEqual(self.grade(), "A")
        for came in (1, 4, 20):
            self.assertIn(self.grade(outside_people=came), ("A", "B"))

    def test_whether_it_matters_is_half_of_what_help_is_worth(self):
        for much in ({"public_good": "X"}, {"dependents": 5_000_000}):
            self.assertEqual(rated(**much)["worth_points"][0][1], 5)
        self.assertEqual(rated()["worth_points"][0][1], 0)
        self.assertEqual(rated(field="health", public_good="X")["worth"], 10)

    def test_help_already_coming_lowers_the_grade(self):
        self.assertEqual(self.grade(outside=9, outside_people=7, settled=6, merged_30d=6), "B")

    def test_much_used_code_counts_as_mattering(self):
        few = rated(ways=["load-bearing"], dependents=2_000)
        many = rated(ways=["load-bearing"], dependents=2_000_000)
        self.assertGreater(many["worth"], few["worth"])

    def test_nobody_came_is_only_claimed_for_a_full_year(self):
        full = rated()
        partial = rated(window_days=40)
        self.assertLess(partial["worth"], full["worth"])


class LeftOut(unittest.TestCase):
    def reason(self, **changes):
        return rate.left_out(project(**changes))

    def test_a_listed_project_has_no_reason(self):
        self.assertIsNone(self.reason())

    def test_reasons(self):
        self.assertEqual(self.reason(ai="no"), "does not take AI help")
        self.assertEqual(self.reason(gate="collaborators"), "takes changes from its own team only")
        self.assertEqual(self.reason(license=None), "no open source license")
        self.assertEqual(self.reason(license="NOASSERTION"), "no open source license")
        self.assertEqual(self.reason(human_commits_90d=0), "no person has worked on it for 90 days")
        self.assertEqual(self.reason(archived=True), "archived")
        self.assertEqual(self.reason(off=True), "asked to be left off")
        self.assertEqual(self.reason(terms={"welcome": False}), "asked to be left off")
        self.assertEqual(rate.left_out({"repo": "a/b", "gone": True}), "gone")

    def test_left_out_projects_get_no_grade(self):
        self.assertIsNone(rated(ai="no")["grade"])

    def test_nothing_is_rated_before_somebody_read_what_it_does(self):
        self.assertEqual(rate.rate(project(), None, TODAY), {"grade": None, "left_out": "nobody has read yet what it does"})

    def test_help_goes_to_projects_that_serve_others(self):
        self.assertIsNotNone(rated(serves="others")["grade"])
        for serves in ("itself", "company", "coin"):
            self.assertEqual(rated(serves=serves), {"grade": None, "left_out": rate.SERVES[serves]})

    def test_rules_about_AI_are_read_before_anyone_is_sent(self):
        rules = {"ai": "rules", "ai_mark": rate.mark("Do not use LLMs for code.")}
        note = {"field": "health", "serves": "others"}
        reason = lambda **more: rate.rate(project(**rules), {**note, **more}, TODAY).get("left_out")
        self.assertEqual(reason(), "nobody has read yet what it says about AI")
        self.assertEqual(reason(takes_ai=True, ai_read=rate.mark("what it said last year")), "nobody has read yet what it says about AI")
        self.assertEqual(reason(takes_ai=False, ai_read=rules["ai_mark"]), "does not take AI help")
        self.assertIsNone(reason(takes_ai=True, ai_read=rules["ai_mark"]))

    def test_a_topic_alone_makes_no_public_good(self):
        self.assertEqual(rated(ways=["cause"])["left_out"], "tagged with a public cause, but does no public good")
        self.assertIsNotNone(rated(field="civic", ways=["cause"])["grade"])
        self.assertIsNotNone(rated(ways=["cause", "raised-hand"])["grade"])


class Answers(unittest.TestCase):
    def test_who_takes_changes_soon(self):
        soon = project(settled=4, merged_30d=2, queue=5, last_human_commit="2026-12-13")
        today = datetime.date(2026, 12, 27)
        self.assertTrue(rate.answers_soon(soon, today))
        for change in ({"settled": 0, "merged_30d": 0}, {"merged_30d": 1}, {"queue": 6}):
            self.assertFalse(rate.answers_soon({**soon, **change}, today), change)
        self.assertFalse(rate.answers_soon(soon, today + datetime.timedelta(days=1)))

    def test_nine_of_nine_says_more_than_one_of_one(self):
        odds = [rate.takes(project(settled=settled, merged_30d=merged)) for settled, merged in ((9, 9), (1, 1), (0, 0), (4, 0))]
        self.assertEqual(odds, sorted(odds, reverse=True))
        self.assertEqual(odds[2], 0.5)


class Reasons(unittest.TestCase):
    def test_every_point_is_accounted_for(self):
        result = rated(field="science")
        self.assertEqual(sum(points for _, points in result["worth_points"]), result["worth"])
        self.assertEqual(sum(points for _, points in result["room_points"]), result["room"])


if __name__ == "__main__":
    unittest.main()
