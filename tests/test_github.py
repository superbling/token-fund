import http.client
import io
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


if __name__ == "__main__":
    unittest.main()
