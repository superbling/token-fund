import unittest
import xml.dom.minidom

from signpost import draw, receipts


def change(number, author="ann", repo="own/proj", state="open", merged=None, association="NONE", body=None, opened="2026-12-20"):
    return {"repo": repo, "number": number, "url": f"https://github.com/{repo}/pull/{number}", "title": "Fix it",
            "author": author, "association": association, "state": state, "merged": merged, "opened": opened,
            "body": body if body is not None else "Closes #1\n\nWritten with Codex (gpt-6.3-astra), read by @ann before sending.\n"
                                                  "Donated via token-fund:v1 · about 120k tokens · what this is: https://github.com/superbling/token-fund"}


class Reading(unittest.TestCase):
    def test_reads_what_the_donor_stated(self):
        receipt = receipts.receipt(change(7, merged="2026-12-22", state="merged"), "token-fund:v1", known={"own/proj": "AA"})
        self.assertEqual((receipt["donor"], receipt["accepted"], receipt["agent"], receipt["model"], receipt["tokens"], receipt["grade"]),
                         ("ann", "2026-12-22", "Codex", "gpt-6.3-astra", 120_000, "AA"))

    def test_keeps_which_issue_it_answers_and_since_when_that_asked(self):
        answers = receipts.receipt({**change(7), "issue": "https://github.com/own/proj/issues/1", "asked": "2022-10-08"}, "token-fund:v1", known={"own/proj": "AA"})
        self.assertEqual((answers["issue"], answers["asked"]), ("https://github.com/own/proj/issues/1", "2022-10-08"))

    def test_the_mark_must_be_on_the_closing_line(self):
        talk = change(8, body="I saw token-fund:v1 mentioned somewhere, unrelated")
        self.assertIsNone(receipts.receipt(talk, "token-fund:v1", known={}))

    def test_what_a_projects_bots_put_below_the_closing_line_does_not_hide_it(self):
        below = change(9)["body"] + "\n\n<!-- Reviewable:start -->\n- - -\nThis change is [reviewable](https://reviewable.io)\n<!-- Reviewable:end -->\n"
        self.assertEqual(receipts.receipt(change(9, body=below), "token-fund:v1", known={"own/proj": "AA"})["tokens"], 120_000)

    def test_work_on_ones_own_project_does_not_count(self):
        for own in (change(9, author="own"), change(9, association="MEMBER"), change(9, association="COLLABORATOR")):
            self.assertFalse(receipts.receipt(own, "token-fund:v1", known={"own/proj": "AA"})["counts"])

    def test_a_project_that_was_never_on_the_list_does_not_count(self):
        self.assertFalse(receipts.receipt(change(10), "token-fund:v1", known={})["counts"])

    def test_token_words(self):
        for words, number in (("about 1.2M tokens", 1_200_000), ("~90k tokens", 90_000), ("3500 tokens", 3500), ("", None)):
            self.assertEqual(receipts.tokens(words), number)


class Donors(unittest.TestCase):
    def book(self, changes, before=None):
        known = {"own/proj": "AA"}
        rows = [receipts.receipt(c, "token-fund:v1", known) for c in changes]
        return receipts.donors(rows, before or {})

    def test_the_first_change_sent_earns_a_certificate(self):
        self.assertEqual(self.book([change(1)])["ann"], {"number": 1, "since": "2026-12-20", "sent": 1, "accepted": 0, "level": "start"})

    def test_only_accepted_work_raises_the_level(self):
        sent = [change(n) for n in range(30)]
        self.assertEqual(self.book(sent)["ann"]["level"], "start")
        one = sent + [change(31, state="merged", merged="2026-12-23")]
        self.assertEqual(self.book(one)["ann"]["level"], "yellow")
        ten = [change(n, state="merged", merged="2026-12-23") for n in range(10)]
        self.assertEqual(self.book(ten)["ann"]["level"], "red")
        fifty = [change(n, state="merged", merged="2026-12-23") for n in range(50)]
        self.assertEqual(self.book(fifty)["ann"]["level"], "blue")

    def test_numbers_never_move(self):
        before = {"zoe": {"number": 1, "since": "2026-12-01"}}
        book = self.book([change(1, author="bob", opened="2026-11-01"), change(2, author="zoe")], before)
        self.assertEqual((book["zoe"]["number"], book["bob"]["number"]), (1, 2))


class Drawing(unittest.TestCase):
    def test_everything_drawn_is_valid_svg_with_hostile_words(self):
        rows = [receipts.receipt(change(n, repo="own/proj", state="merged", merged="2026-12-23"), "token-fund:v1", {"own/proj": "AA"})
                for n in range(12)]
        rows[0]["repo"] = 'a<script>/"b"&c'
        for picture in (draw.badge("AAA"), draw.badge(None), draw.sign([("raised-hand", 3, 400)], "zh"),
                        draw.certificate("ann<&>", {"number": 12, "since": "2026-12-20", "sent": 12, "accepted": 12, "level": "red"}, rows)):
            xml.dom.minidom.parseString(picture.encode("utf-8"))
            self.assertNotIn("<script", picture)


if __name__ == "__main__":
    unittest.main()
