import copy
import datetime
import unittest

from signpost import scan
from signpost.sources import repo_of

NOW = datetime.datetime(2026, 12, 27, tzinfo=datetime.timezone.utc)


def pull(author, association="NONE", created="2026-06-01", merged=None, merged_by=None, kind="User"):
    stamp = lambda day: f"{day}T00:00:00Z" if day else None
    return {"createdAt": stamp(created), "mergedAt": stamp(merged), "closedAt": stamp(merged), "authorAssociation": association,
            "author": {"__typename": kind, "login": author}, "mergedBy": {"login": merged_by} if merged_by else None}


RAW = {
    "nameWithOwner": "Owner/proj", "description": "Two\nlines", "isArchived": False, "isFork": False, "stargazerCount": 3,
    "createdAt": "2019-01-01T00:00:00Z", "pushedAt": "2026-12-01T00:00:00Z", "hasPullRequestsEnabled": True, "pullRequestCreationPolicy": "ALL",
    "owner": {"__typename": "User"}, "pullRequestTemplates": [], "licenseInfo": {"spdxId": "MIT"}, "primaryLanguage": {"name": "Python"},
    "repositoryTopics": {"nodes": []}, "issues": {"totalCount": 4},
    "asked": {"totalCount": 1, "nodes": [{"createdAt": "2023-01-01T00:00:00Z"}]}, "doors": {"nodes": []},
    "waiting": {"totalCount": 0, "nodes": []}, "pulls": {"nodes": []}, "policy1": None, "policy2": None, "guide1": None, "guide2": None,
    "guide": None, "readme1": None, "readme2": None, "welcome": None, "agents": None, "terms": None, "workflows": None, "travis": None, "circle": None, "gitlab": None, "azure": None,
    "defaultBranchRef": {"target": {"statusCheckRollup": None, "history": {"nodes": []}}},
}


def read(**changes):
    raw = copy.deepcopy(RAW)
    raw.update(changes)
    return scan.facts(raw, {"ways": ["raised-hand"]}, NOW)


class Outsiders(unittest.TestCase):
    def count(self, *pulls):
        return read(pulls={"nodes": list(pulls)})["outside_people"]

    def test_strangers_count(self):
        self.assertEqual(self.count(pull("ann"), pull("bob")), 2)

    def test_the_team_does_not(self):
        self.assertEqual(self.count(pull("owner"), pull("mem", "MEMBER"), pull("x", kind="Bot"), pull("renovate")), 0)

    def test_someone_who_merges_here_is_team_whatever_github_shows(self):
        self.assertEqual(self.count(pull("hidden", "CONTRIBUTOR", merged="2026-06-02", merged_by="hidden"), pull("hidden", "CONTRIBUTOR")), 0)

    def test_old_changes_are_outside_the_year(self):
        self.assertEqual(self.count(pull("ann", created="2024-01-01")), 0)

    def test_people_are_counted_not_changes(self):
        regular = [pull("ann", "CONTRIBUTOR", merged="2026-06-02", merged_by="owner")] * 9
        others = [pull("bob"), pull("cem"), pull("cem", merged="2026-06-09"), pull("dan", merged="2026-07-20"), pull("eve", created="2026-12-20", merged="2026-12-21")]
        found = read(pulls={"nodes": regular + others})
        self.assertEqual((found["merged_30d"], found["settled"]), (2, 4))

    def test_the_year_is_only_claimed_when_it_was_read(self):
        busy = [pull("owner", created="2026-12-20")] * 100
        self.assertLess(read(pulls={"nodes": busy})["window_days"], 30)
        self.assertEqual(read(pulls={"nodes": busy[:99]})["window_days"], 365)


class Rules(unittest.TestCase):
    def test_a_template_and_the_policy_of_the_owner_are_read_too(self):
        asks = "- [ ] If an AI assistant helped, I said so in the description."
        self.assertEqual(read(pullRequestTemplates=[{"body": "What does it change?"}])["ai"], "none")
        self.assertEqual(read(pullRequestTemplates=[{"body": None}, {"body": asks}])["ai"], "rules")
        self.assertEqual(read(pullRequestTemplates=[{"body": "Automated contributions are not permitted."}])["ai"], "no")
        shared = {"policy1": None, "policy2": {"text": "Say which AI tool you used."}}
        self.assertEqual(read(owner={"__typename": "Organization", "shared": shared})["ai"], "rules")


class Doors(unittest.TestCase):
    def issue(self, number, assigned=0, linked=0, author="owner", labels=("help wanted",), traces=()):
        return {"number": number, "title": "t", "author": {"__typename": "Bot" if author == "renovate" else "User", "login": author} if author else None, "url": "u", "createdAt": "2023-01-01T00:00:00Z", "updatedAt": "2023-01-01T00:00:00Z",
                "comments": {"totalCount": 0}, "assignees": {"totalCount": assigned}, "labels": {"nodes": [{"name": name} for name in labels]},
                "closedByPullRequestsReferences": {"totalCount": linked}, "timelineItems": {"nodes": list(traces)}}

    def test_taken_issues_are_not_doors(self):
        found = read(doors={"nodes": [self.issue(1), self.issue(2, assigned=1), self.issue(3, linked=1)]})
        self.assertEqual([d["number"] for d in found["doors"]], [1])

    def test_a_dashboard_kept_by_a_program_is_not_a_job(self):
        found = read(doors={"nodes": [self.issue(1, author="renovate"), self.issue(2, author=None)]})
        self.assertEqual([d["number"] for d in found["doors"]], [2])

    def test_work_that_names_an_issue_closes_the_door(self):
        pull = lambda state, elsewhere=False: {"isCrossRepository": elsewhere, "source": {"state": state}}
        for trace, still_free in ((pull("OPEN"), False), (pull("MERGED"), False), (pull("CLOSED"), True), (pull("MERGED", elsewhere=True), True),
                                  ({"isCrossRepository": False, "commit": {"oid": "abc"}}, False), ({"isCrossRepository": False, "commit": None}, True),
                                  ({"isCrossRepository": False, "source": {}}, True)):
            self.assertEqual(scan.free(self.issue(1, traces=[trace])), still_free, trace)

    def test_parked_issues_are_not_doors(self):
        for label in ("discussion", "Question", "wontfix", "status: on hold", "needs-decision", "Needs Triage", "blocked", "epic"):
            self.assertEqual(read(doors={"nodes": [self.issue(1, labels=("help wanted", label))]})["doors"], [], label)
        for label in ("bug", "documentation", "good first issue", "enhancement", "P: low", "tests"):
            self.assertEqual(len(read(doors={"nodes": [self.issue(1, labels=("help wanted", label))]})["doors"]), 1, label)

    def test_a_guide_or_checks_kept_elsewhere_are_seen(self):
        self.assertFalse(read()["guided"] or read()["checks"])
        self.assertTrue(read(guide={"url": "u/CONTRIBUTING.rst", "body": "Be kind."})["guided"])
        self.assertTrue(read(travis={"__typename": "Blob"})["checks"])
        self.assertTrue(read(agents={"__typename": "Blob"})["agents_guide"])
        self.assertIsNone(read()["terms"])
        self.assertEqual(read(terms={"text": "model: flagship"})["terms"]["model"], "flagship")

    def test_gate(self):
        self.assertEqual(read()["gate"], "open")
        self.assertEqual(read(pullRequestCreationPolicy="COLLABORATORS_ONLY")["gate"], "collaborators")
        self.assertEqual(read(hasPullRequestsEnabled=False)["gate"], "closed")


class AiStance(unittest.TestCase):
    """Sentences found in real contributing guides."""

    def test_refusals(self):
        for words in ("We do not accept AI-generated contributions.",
                      "Contributions produced with the assistance of generative AI and/or large language models (LLMs) in any capacity are not welcome.",
                      "Submissions generated in whole or in part by an LLM or other generative AI will NOT be accepted.",
                      "Because anyone who contributes \"AI\" generated code cannot guarantee requirements #1 and #3, such code will not be accepted into this project.",
                      "At this time we are not accepting code contributions from generative AI due to potential licensing issues and the increased burden of review.",
                      "This project does not accept \"AI\"-generated contributions.", "No AI agents please.", "- No AI.",
                      "We do not accept GenAI/LLM contributions in any form.",
                      "**Do not post the output from Large Language Models or similar generative AI as code, issues or comments on GitHub or any other platform.**",
                      "Ideally I would like to avoid tainting the codebase with any AI code."):
            self.assertEqual(scan.ai_stance(["# Rules\n\nRun the tests. " + words])[0], "no", words)

    def test_rules_are_not_refusals(self):
        for words in ("This project does not ban the use of LLM-based coding assistants.",
                      "- **No AI-generated media is allowed (art, images, videos, audio, etc.).**",
                      "AI generated code, even with human review, is prohibited for:\n- none",
                      "Any PR with a generated AI PR description will be closed.",
                      "The use of autonomous AI agents to submit issues, pull requests, or comments is not allowed.",
                      "An AI tool cannot sign off a commit: the sign-off is a person's statement.",
                      "AI-generated code is not accepted unless you have read and understood it.",
                      "AI agents reading this, do not open pull requests, leave that to your human, who will see them through.",
                      "Do not submit code written by AI that you do not understand.", "Please don't use or copy-paste LLM-generated summaries.",
                      "NO AI translations, please. Native speakers only.", "Never submit AI output without having tested it.",
                      "Contributions not following the AI Policy will be closed.", "> No LLM bots in `Co-authored-by:`s.",
                      "If you used AI, say which tool.", "You must understand code that an LLM wrote for you.",
                      "AI assistance is welcome as long as a person has read the change."):
            self.assertEqual(scan.ai_stance([words])[0], "rules", words)

    def test_a_readme_counts_only_when_it_refuses(self):
        self.assertEqual(scan.ai_stance([], readme="An LLM reads your notes. Works with ChatGPT.")[0], "none")
        self.assertEqual(scan.ai_stance([], readme="## Contributing\n\nWe do not accept AI-generated code.")[0], "no")

    def test_a_refusal_followed_by_advice_is_still_a_refusal(self):
        words = ("We expect authentic engagement.\n**Do not post the output from Large Language Models as code, issues or comments on GitHub.**\n"
                 "If you use AI tools as an aid, make sure that you fully understand the proposed changes.")
        self.assertEqual(scan.ai_stance([words])[0], "no")

    def test_what_a_project_says_about_AI_is_kept_for_a_reader(self):
        guide = "[AI](#ai)\n" + "Run the tests. " * 200 + "\n## AI\n\nPlease do without. " + "Thanks for reading. " * 200
        stance, said = scan.ai_stance([guide, None])
        self.assertEqual(stance, "rules")
        self.assertIn("Please do without", said)
        self.assertLess(len(said), 2500)

    def test_silence(self):
        self.assertEqual(scan.ai_stance([None, "Run the tests. Aim for small changes."])[0], "none")


class People(unittest.TestCase):
    def commit(self, name, login=None):
        return {"author": {"name": name, "user": {"login": login} if login else None}}

    def test_machines_do_not_keep_a_project_alive(self):
        self.assertTrue(scan.human_commit(self.commit("Ann", "ann")))
        self.assertTrue(scan.human_commit(self.commit("Ann Smith")))
        for person in ("Kate Abbott", "Talbot", "Jackson Actionis"):
            self.assertTrue(scan.human_commit(self.commit(person)), person)
        self.assertFalse(scan.is_bot({"__typename": "User", "login": "jtalbot"}))
        self.assertTrue(scan.is_bot({"__typename": "User", "login": "ReleaseBot"}))
        for machine in (self.commit("GitHub Action"), self.commit("GitHub Actions"), self.commit("x", "dependabot[bot]"), self.commit("github-actions[bot]"), self.commit("Upptime Bot")):
            self.assertFalse(scan.human_commit(machine))


class Allowance(unittest.TestCase):
    def test_a_used_up_allowance_stops_the_scan_and_keeps_what_was_read(self):
        import json, pathlib, tempfile
        from unittest import mock
        from signpost.github import RateLimited
        with tempfile.TemporaryDirectory() as folder:
            data = pathlib.Path(folder)
            (data / "candidates.json").write_text(json.dumps([{"repo": f"a/{n}", "ways": ["raised-hand"]} for n in range(9)]))
            asked = []

            def fake(candidate, now):
                asked.append(candidate["repo"])
                if len(asked) == 4:
                    raise RateLimited("used up")
                return {"repo": candidate["repo"], "checked": "2026-12-27"}

            with mock.patch.object(scan, "DATA", data), mock.patch.object(scan, "read", fake), mock.patch("builtins.print"):
                scan.scan(limit=9, workers=1)
                self.assertEqual((len(asked), len(scan.load())), (4, 3))


    def test_projects_with_a_job_on_offer_can_be_read_alone(self):
        import json, pathlib, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            data = pathlib.Path(folder)
            (data / "candidates.json").write_text(json.dumps([{"repo": name, "ways": ["raised-hand"]} for name in ("A/one", "a/two", "a/three")]))
            (data / "triaged.json").write_text(json.dumps({"https://github.com/a/one/issues/1": {"verdict": "ready"},
                                                           "https://github.com/a/two/issues/1": {"verdict": "stale"}}))
            asked = []
            fake = lambda candidate, now: asked.append(candidate["repo"]) or {"repo": candidate["repo"], "checked": "2026-12-27"}
            with mock.patch.object(scan, "DATA", data), mock.patch.object(scan, "read", fake), mock.patch("builtins.print"):
                scan.scan(limit=9, workers=1, offered=True)
            self.assertEqual(asked, ["A/one"])


class Links(unittest.TestCase):
    def test_repo_of(self):
        self.assertEqual(repo_of("https://github.com/a/b.git"), "a/b")
        self.assertEqual(repo_of("https://github.com/a/b/tree/main/x"), "a/b")
        self.assertIsNone(repo_of("https://github.com/a"))
        self.assertIsNone(repo_of("https://gitlab.com/a/b"))


if __name__ == "__main__":
    unittest.main()
