import contextlib
import datetime
import io
import pathlib
import tempfile
import unittest
from unittest import mock

from signpost import build, describe

TODAY = datetime.date(2026, 12, 27)


def entry(repo="a/b", grade="AA", ways=("raised-hand",), field=None, since="2023-12-27", doors=1, **more):
    return {"repo": repo, "grade": grade, "ways": list(ways), "field": field, "what": "Reads things", "what_zh": "读东西", "asked_since": since,
            "doors": [{"number": n, "title": "t", "url": f"https://github.com/{repo}/issues/{n}", "since": since, "job": f"Do {n}", "job_zh": f"做 {n}",
                       "needs": ["none"]} for n in range(1, doors + 1)], **more}


class Safety(unittest.TestCase):
    def test_strangers_words_cannot_break_out_of_a_table(self):
        shown = build.cell("a | b\n<img src=x onerror=y> [x](javascript:1) `c` @someone #12 ~~d~~")
        self.assertNotIn("\n", shown)
        for sign in ("|", "<", "[", "`", "@", "#", "~"):
            self.assertNotRegex(shown, rf"(?<!\\)\{sign}", sign)

    def test_descriptions_are_checked(self):
        good = {"repo": "a/b", "en": "Reads the headers of scans", "zh": "读扫描文件的文件头", "field": "health", "serves": "others"}
        known, ruled = {"a/b": {"ai": "none"}}, {"a/b": {"ai": "rules"}}
        self.assertEqual(describe.problems(good, known), [])
        for change in ({"repo": "x/y"}, {"en": ""}, {"en": "see https://x.y"}, {"zh": "x" * 60}, {"en": "a|b table"}, {"field": "crypto"}, {"zh": None}, {"serves": None}, {"serves": "itself"}):
            self.assertTrue(describe.problems({**good, **change}, known), change)
        self.assertEqual(describe.problems({**good, "field": None, "serves": "itself"}, known), [])
        self.assertTrue(describe.problems(good, ruled))
        self.assertTrue(describe.problems({**good, "takes_ai": True}, ruled))
        self.assertEqual(describe.problems({**good, "takes_ai": True, "ai_rule": "Say which AI helped"}, ruled), [])
        self.assertEqual(describe.problems({**good, "takes_ai": False}, ruled), [])


class Keeping(unittest.TestCase):
    """What a reader says about a project's rules on AI is kept with a mark of the words that were read."""

    def add(self, batch):
        good = {"repo": "a/b", "en": "Reads the headers of scans", "zh": "读扫描文件的文件头", "field": None, "serves": "others", "takes_ai": True, "ai_rule": "Say which AI helped"}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(describe, "DATA", pathlib.Path(folder)), \
                mock.patch.object(describe, "load", lambda: {"a/b": {"repo": "a/b", "ai": "rules", "ai_mark": "123"}}), contextlib.redirect_stdout(io.StringIO()):
            refused = describe.add([good], "a reader", batch)
            return refused, describe.described().get("a/b")

    def test_the_mark_comes_from_the_batch(self):
        refused, kept = self.add([{"repo": "a/b", "ai_read": "123", "about_ai": "Say which AI helped."}])
        self.assertEqual((refused, kept["takes_ai"], kept["ai_read"]), ([], True, "123"))

    def test_without_the_batch_nothing_is_kept(self):
        refused, kept = self.add(())
        self.assertEqual((len(refused), kept), (1, None))


class Pages(unittest.TestCase):
    def test_an_item(self):
        self.assertEqual(build.item(entry(field="health"), "zh"),
                         "- **AA** [a/b](https://github.com/a/b)<br>读东西<br>→ [做 1](https://github.com/a/b/issues/1)<br>医疗 · 2023 年 12 月开始求助")
        self.assertEqual(build.item(entry(doors=4), "en"),
                         "- **AA** [a/b](https://github.com/a/b)<br>Reads things<br>→ [Do 1](https://github.com/a/b/issues/1)<br>"
                         "→ [Do 2](https://github.com/a/b/issues/2)<br>asked in Dec 2023 · 2 more")

    def test_blocks_are_replaced_and_missing_ones_are_an_error(self):
        page = "x\n<!-- top -->\nold\n<!-- /top -->\ny"
        self.assertEqual(build.block(page, "top", "new"), "x\n<!-- top -->\nnew\n<!-- /top -->\ny")
        with self.assertRaises(SystemExit):
            build.block(page, "nowhere", "new")

    def test_arms_count_projects_with_open_jobs_only(self):
        listed = [entry(doors=2), entry("c/d", doors=0), entry("e/f", ways=("raised-hand", "public-good"), since="2025-12-27")]
        self.assertEqual(build.arms(listed, TODAY)[0], ("raised-hand", 2, (1096 + 365) / 2, 3))
        self.assertEqual(build.arms(listed, TODAY)[2], ("load-bearing", 0, 0, 0))

    def test_the_front_page_shows_different_owners_and_fields(self):
        listed = [entry(f"same/{n}", field="health") for n in range(5)] + [entry(f"o{n}/p", field="health") for n in range(9)] + [entry("z/z", field="culture")]
        shown = [e["repo"] for e in build.showcase(listed)]
        self.assertEqual(shown, ["same/0", "o0/p", "o1/p", "z/z"])

    def test_what_was_taken_is_told_by_what_was_asked_for(self):
        def row(number, accepted="2026-12-29", **more):
            return {"repo": "a/b", "url": f"https://github.com/a/b/pull/{number}", "title": "Mend [it]", "counts": True, "accepted": accepted,
                    "issue": f"https://github.com/a/b/issues/{number}", "asked": "2022-10-08", **more}
        read, about = {"https://github.com/a/b/issues/1": {"en": "Keep the plugins", "zh": "把插件存起来"}}, {"a/b": {"en": "Reads things", "zh": "读东西"}}
        self.assertEqual(build.taken([row(1), row(2, accepted=None), row(3, counts=False)], read, about, "zh"),
                         "- [a/b](https://github.com/a/b/pull/1)<br>读东西<br>→ 把插件存起来<br>2022 年 10 月开始求助 · 2026 年 12 月收下")
        # Nobody read this one, or it answers no issue: the change speaks for itself.
        self.assertEqual(build.taken([row(4, issue=None, asked=None)], read, {}, "en"), "- [a/b](https://github.com/a/b/pull/4)<br>→ Mend \\[it\\]<br>taken in Dec 2026")
        newest = build.taken([row(n, accepted=f"2026-12-0{n}") for n in range(1, 6)], read, about, "en").splitlines()
        self.assertEqual([line.split("/pull/")[1][0] for line in newest], ["5", "4", "3"])
        self.assertEqual(build.taken([row(1, accepted=None)], read, about, "en"), build.WORDS["en"]["untaken"])

    def test_no_donors_yet(self):
        self.assertIn("0001", build.donor_table({}, "zh"))

    def test_nothing_taken_yet_is_no_verdict(self):
        entry = {"number": 1, "level": "start", "since": "2026-12-28", "sent": 5, "accepted": 0}
        self.assertTrue(build.donor_table({"ann": entry}, "zh").startswith("刚开张：1 个人捐过，交出 5 份，对方还在看。"))
        self.assertTrue(build.donor_table({"ann": {**entry, "accepted": 2}}, "zh").startswith("1 个人捐过，交出 5 份，被收下 2 份。"))
        self.assertTrue(build.donor_table({build.config()["repo"].split("/")[0]: entry}, "zh").startswith("刚开张：办这件事的人自己先捐了 5 份，对方还在看。"))


if __name__ == "__main__":
    unittest.main()
