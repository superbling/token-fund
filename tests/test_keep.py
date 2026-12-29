"""What the workflows read reaches the repository, also when somebody else pushed while they were reading."""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

KEEP = pathlib.Path(__file__).parents[1] / ".github" / "keep.sh"
NOBODY = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@example.com",
          "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@example.com"}
BUILD = """import pathlib
lines = pathlib.Path("data/facts.jsonl").read_text().split()
pathlib.Path("README.md").write_text(f"{sum('new' in line for line in lines)} new\\n")
"""


@unittest.skipIf(sys.platform == "win32", "the workflows run on Linux")
class Keep(unittest.TestCase):
    def setUp(self):
        self.folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        first, self.remote = self.folder / "first", self.folder / "remote.git"
        for name in ("data", "lists", "badges", "donors", "certificates", "assets", "signpost", ".github"):
            (first / name).mkdir(parents=True)
            (first / name / "README.md").write_text("here\n")
        (first / "README.md").write_text("0 new\n")
        (first / "README.zh-CN.md").write_text("here\n")
        (first / "data" / "facts.jsonl").write_text("".join(f"row{n}\n" for n in range(30)))
        (first / "signpost" / "build.py").write_text(BUILD)
        shutil.copy(KEEP, first / ".github" / "keep.sh")
        self.git(first, "init", "-q", "-b", "main")
        self.git(first, "add", ".")
        self.git(first, "commit", "-q", "-m", "first")
        self.git(self.folder, "clone", "-q", "--bare", str(first), str(self.remote))
        # A workflow's checkout knows the last commit only.
        self.git(self.folder, "clone", "-q", "--depth", "1", self.remote.as_uri(), "reader")
        self.git(self.folder, "clone", "-q", self.remote.as_uri(), "other")

    def git(self, where, *words):
        return subprocess.run(["git", *words], cwd=where, env={**os.environ, **NOBODY}, check=True, capture_output=True, text=True).stdout

    def reads(self, who, *numbers):
        path = self.folder / who / "data" / "facts.jsonl"
        path.write_text("".join(f"{line}{f'-new-{who}' if n in numbers else ''}\n" for n, line in enumerate(path.read_text().split())))
        subprocess.run([sys.executable, "-m", "signpost.build"], cwd=self.folder / who, check=True)

    def keep(self):
        return subprocess.run([".github/keep.sh", "What was read"], cwd=self.folder / "reader", env={**os.environ, **NOBODY}, capture_output=True, text=True)

    def test_what_both_read_is_there(self):
        self.reads("reader", 2, 20)
        self.reads("other", 10, 20)
        (self.folder / "other" / "signpost" / "more.py").write_text("")
        self.git(self.folder / "other", "add", "data", "README.md", "signpost/more.py")
        self.git(self.folder / "other", "commit", "-q", "-m", "other")
        self.git(self.folder / "other", "push", "-q")
        done = self.keep()
        self.assertEqual(done.returncode, 0, done.stderr)
        facts = self.git(self.remote, "show", "main:data/facts.jsonl").split()
        self.assertEqual([facts[n] for n in (2, 10, 20)], ["row2-new-reader", "row10-new-other", "row20-new-reader"])
        self.assertEqual(self.git(self.remote, "show", "main:README.md"), "3 new\n")
        self.assertIn("more.py", self.git(self.remote, "ls-tree", "--name-only", "-r", "main"))

    def test_nothing_new_is_nothing_pushed(self):
        self.assertIn("Nothing changed", self.keep().stdout)
        self.assertEqual(self.git(self.remote, "log", "--format=%s", "main"), "first\n")

    def test_a_refusal_for_another_reason_is_loud(self):
        hook = self.remote / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.reads("reader", 2)
        done = self.keep()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("not because of another push", done.stderr)


if __name__ == "__main__":
    unittest.main()
