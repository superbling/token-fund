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

    def test_it_gives_up_loudly(self):
        with self.assertRaises(github.GitHubError):
            self.fetch(Broken(), Broken(), Broken())


if __name__ == "__main__":
    unittest.main()
