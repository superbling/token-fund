import http.client
import io
import subprocess
import unittest
import urllib.error
from unittest import mock

from signpost import github


class Answer(io.BytesIO):
    pass


class Broken(io.BytesIO):
    def read(self, *_):
        raise http.client.IncompleteRead(b"half", 10)


class Fetching(unittest.TestCase):
    def fetch(self, *answers):
        with mock.patch.object(github.urllib.request, "urlopen", side_effect=list(answers)), mock.patch.object(github.time, "sleep"):
            return github.fetch("https://api.github.com/x", tries=3)

    def test_what_passes_by_itself_is_tried_again(self):
        for trouble in (Broken(), urllib.error.URLError("reset"), http.client.RemoteDisconnected("gone"), Answer(b"{half")):
            self.assertEqual(self.fetch(trouble, Answer(b'{"ok": 1}')), {"ok": 1})

    def test_public_things_can_be_asked_without_a_sign_in(self):
        asked = []
        with mock.patch.object(github, "token", side_effect=github.GitHubError("Not signed in")), \
                mock.patch.object(github.urllib.request, "urlopen", side_effect=lambda request, timeout: asked.append(request) or Answer(b'{"state": "open"}')):
            self.assertFalse(github.signed_in())
            self.assertEqual(github.rest("repos/a/a/issues/1"), {"state": "open"})
            self.assertIsNone(asked[0].get_header("Authorization"))
            for private in (lambda: github.rest("user"), lambda: github.graphql("query{viewer{login}}")):
                with self.assertRaisesRegex(github.GitHubError, "Not signed in"):
                    private()

    def test_it_gives_up_loudly(self):
        with self.assertRaises(github.GitHubError):
            self.fetch(Broken(), Broken(), Broken())


class SigningIn(unittest.TestCase):
    def token(self, *answers):
        """Ask for the sign-in while gh gives these answers, each after so many seconds."""
        clock, left = [0], list(answers)

        def run(command, **_):
            seconds, said = left.pop(0)
            clock[0] += seconds
            return subprocess.CompletedProcess(command, 0 if said else 1, said, "" if said else "no oauth token found for github.com")
        with mock.patch.object(github, "_token", None), mock.patch.dict(github.os.environ, {"GH_TOKEN": "", "GITHUB_TOKEN": ""}), \
                mock.patch.object(github.time, "monotonic", lambda: clock[0]), mock.patch.object(github.subprocess, "run", run):
            return github.token()

    def test_a_keychain_that_is_slow_is_asked_again(self):
        self.assertEqual(self.token((11, ""), (4, ""), (6, "gho_x\n")), "gho_x")

    def test_it_is_not_asked_for_ever(self):
        with self.assertRaisesRegex(github.GitHubError, "too busy"):
            self.token(*[(11, "")] * 5)

    def test_who_is_not_signed_in_hears_so_at_once(self):
        with self.assertRaisesRegex(github.GitHubError, "Not signed in"):
            self.token((0.2, ""))


if __name__ == "__main__":
    unittest.main()
