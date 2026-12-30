import contextlib
import datetime
import io
import json
import pathlib
import tempfile
import unittest
import xml.dom.minidom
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
        self.assertEqual(build.donor_table({}, "zh"), build.WORDS["zh"]["none"])

    def test_nobody_is_a_number(self):
        book = {"zoe": {"level": "start", "since": "2026-12-28", "sent": 1, "accepted": 0}, "ann": {"level": "start", "since": "2026-12-29", "sent": 1, "accepted": 0}}
        for lang, words in build.WORDS.items():
            self.assertNotRegex(build.donor_table({}, lang) + build.donor_table(book, lang), r"000\d|No\.|编号")
            self.assertRegex(build.donor_table(book, lang), r"(?s)\| \[zoe\].*\| \[ann\]")  # as many taken: whoever began first

    def test_nothing_taken_yet_is_no_verdict(self):
        entry = {"level": "start", "since": "2026-12-28", "sent": 5, "accepted": 0}
        self.assertTrue(build.donor_table({"ann": entry}, "zh").startswith("刚开张：1 个人捐过，交出 5 份，对方还在看。"))
        self.assertTrue(build.donor_table({"ann": {**entry, "accepted": 2}}, "zh").startswith("1 个人捐过，交出 5 份，被收下 2 份。"))
        self.assertTrue(build.donor_table({build.config()["repo"].split("/")[0]: entry}, "zh").startswith("刚开张：办这件事的人自己先捐了 5 份，对方还在看。"))


class DonorPage(unittest.TestCase):
    """What whoever checks a certificate finds."""
    ABOUT = {"donors": {"ann": {"en": "Ann", "zh": "安"}},
             "projects": {"a/b": {"country": "🇮🇹 Italy", "field": "Health"}, "c/d": {"organization": "🇺🇳 United Nations", "field": "Health"}, "e/f": {"country": "🇯🇵 Japan", "field": "Games"}}}

    def page(self, *rows, about=ABOUT):
        def row(repo, number, state="open"):
            return {"repo": repo, "url": f"https://github.com/{repo}/pull/{number}", "title": "Mend [it]", "opened": "2026-12-28", "accepted": "2026-12-29" if state == "merged" else None, "state": state}
        return build.donor_page("ann", [row(*each) for each in rows], about, "2026-12-30").splitlines()

    def test_who_and_how_much_come_first(self):
        page = self.page(("a/b", 1, "merged"), ("a/b", 2), ("c/d", 3), ("e/f", 4), ("g/h", 5))
        self.assertEqual(page[0], "# Ann (@ann) contributed to 4 open-source projects")
        self.assertEqual(page[2], "**2 countries · 2 fields · 1 merged · 4 in review** · as of 30 Dec 2026 · [passport](#passport)")
        self.assertIn("安（@ann）参与建设了 4 个开源项目，2 个国家，2 个行业。对方收下了 1 件，还有 4 件在等对方看。", "\n".join(page))

    def test_every_change_can_be_opened_and_the_merged_ones_come_first(self):
        lines = [line for line in self.page(("g/h", 1), ("c/d", 2, "closed"), ("a/b", 3, "merged")) if "/pull/" in line]
        self.assertEqual(lines, [
            "| **Merged**<br>🇮🇹 Italy | [a/b](https://github.com/a/b) · Health<br>[Mend \\[it\\]](https://github.com/a/b/pull/3) |",
            "| In review<br>country not stated | [g/h](https://github.com/g/h)<br>[Mend \\[it\\]](https://github.com/g/h/pull/1) |",
            "| Closed, not merged<br>🇺🇳 United Nations | [c/d](https://github.com/c/d) · Health<br>[Mend \\[it\\]](https://github.com/c/d/pull/2) |"])

    def test_what_was_turned_down_is_shown_but_adds_to_no_number(self):
        page = self.page(("a/b", 1, "merged"), ("c/d", 2, "closed"), ("e/f", 3, "closed"))
        self.assertEqual(page[0], "# Ann (@ann) contributed to 1 open-source project")
        self.assertTrue(page[2].startswith("**1 country · 1 field · 1 merged · 0 in review**"), page[2])
        self.assertEqual(sum("Closed, not merged" in line for line in page), 2)

    def test_of_somebody_nobody_has_told_us_about(self):
        page = self.page(("a/b", 1), about={"donors": {}, "projects": {}})
        self.assertEqual((page[0], page[2]), ("# @ann contributed to 1 open-source project", "**0 merged · 1 in review** · as of 30 Dec 2026 · [passport](#passport)"))
        self.assertIn("@ann 参与建设了 1 个开源项目。对方收下了 0 件，还有 1 件在等对方看。", "\n".join(page))

    def test_every_donor_gets_a_page_and_the_passport_it_shows(self):
        rows = [{"donor": who, "repo": repo, "url": f"https://github.com/{repo}/pull/1", "title": "Mend it", "opened": "2026-12-28", "accepted": None, "state": state, "counts": True}
                for who, repo, state in (("ann", "a/b", "open"), ("zoe", "g/h", "open"), ("eve", "c/d", "closed"))]  # eve: nothing left but what was turned down
        book = {who: {"since": "2026-12-28", "sent": 1, "accepted": 0, "level": "start"} for who in ("ann", "zoe", "eve")}
        about = {**self.ABOUT, "places": {"🇮🇹 Italy": ["ITALIA", "意大利"], "": ["GITHUB", "五湖四海"]}, "fields": {"Health": "医疗"}}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(build, "ROOT", pathlib.Path(folder)), mock.patch.object(build, "DATA", pathlib.Path(folder)):
            (build.DATA / "about.json").write_text(json.dumps(about), encoding="utf-8")
            build.donor_pages(book, rows, "2026-12-30")
            for who in book:
                self.assertIn(f'src="../certificates/{who}.svg"', (build.ROOT / "donors" / f"{who}.md").read_text(encoding="utf-8"))
                xml.dom.minidom.parseString((build.ROOT / "certificates" / f"{who}.svg").read_bytes())


if __name__ == "__main__":
    unittest.main()
