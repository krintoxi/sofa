"""Sofa 1.5.52: when Live TV's channel lists can't be fetched, the Server page and the activity list say why, once.

The case, on a household's iMac: one evening its internet (its name lookups) was down for two and a half hours. Every
list said "the site in its link doesn't exist any more (gone, or a typo in the link)", each took a minute and a half
to give up, and each said it again every hour. One list whose site really is gone wrote the same line every hour
for days: a thousand Live TV lines in the activity list. Now a lookup that fails is checked against names that
always exist: if those fail too, it's this computer's internet, said once, and the other lists wait for the next
round. A list's own trouble is written down when it starts or changes, and when the list works again.

No real network: the lists' downloads and the lookups are stood in for."""
import os
import shutil
import socket
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)
from sofa import live

M3U = "#EXTM3U\n#EXTINF:-1 group-title=\"News\",Stand-in News\nhttp://192.0.2.1/news.m3u8\n"
LISTS = [{"name": "News", "url": "https://lists.example/news.m3u"},
         {"name": "Movies", "url": "https://lists.example/movies.m3u"},
         {"name": "Hidden", "url": "https://other.example/late.m3u", "adult": True}]


def no_name(*args, **kwargs):
    raise urllib.error.URLError(socket.gaierror(8, "nodename nor servname provided, or not known"))


class Trouble(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sofa-lists-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.logged, self.fetched = [], []
        live._errors.clear()
        live._said.clear()
        for p in (mock.patch.object(live, "playlists", return_value=LISTS),
                  mock.patch.object(live, "_saved_as", lambda url: os.path.join(self.dir, url.rsplit("/", 1)[1])),
                  mock.patch.object(live, "at_home", return_value=False),
                  mock.patch.object(live.store, "log", lambda kind, message, detail=None: self.logged.append(message))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(live._errors.clear)
        self.addCleanup(live._said.clear)

    def fetch(self, answer):
        def fetch(url, *args, **kwargs):
            self.fetched.append(url)
            return answer(url)
        return mock.patch.object(live, "fetch", fetch)

    def round(self, answer, names_work=True):
        with self.fetch(answer), mock.patch.object(live, "_names_work", return_value=names_work):
            live._fetch_lists(True, None)

    def test_the_internet_down_is_said_once_and_the_other_lists_wait(self):
        self.round(no_name, names_work=False)
        self.assertEqual(self.fetched, [LISTS[0]["url"]])              # the first tells: the others aren't tried
        for pl in LISTS:
            self.assertIn("couldn't look up", live._errors[pl["url"]])
            self.assertNotIn("doesn't exist any more", live._errors[pl["url"]])
        self.assertEqual(len(self.logged), 1)
        self.assertIn("couldn't look up", self.logged[0])
        self.assertNotIn("News", self.logged[0])
        self.round(no_name, names_work=False)                         # an hour later, still down: nothing new to say
        self.assertEqual(len(self.logged), 1)
        self.round(lambda url: Answer(M3U))                           # and back
        self.assertEqual(live._errors, {})
        self.assertEqual(len(self.logged), 2)
        self.assertIn("again", self.logged[1])

    def test_a_list_whose_site_is_gone_is_said_once(self):
        def gone_one(url):
            if "other.example" in url:
                no_name()
            return Answer(M3U)
        for _hour in range(5):
            self.round(gone_one)
        self.assertEqual(self.fetched.count(LISTS[2]["url"]), 5)       # (still tried each time)
        self.assertEqual(self.logged, ["Couldn't update an adult channel list: " + live._errors[LISTS[2]["url"]]])
        self.assertIn("doesn't exist any more", live._errors[LISTS[2]["url"]])
        self.round(lambda url: Answer(M3U))
        self.assertEqual(self.logged[-1], "An adult channel list updates again")   # (no names of those)
        self.assertEqual(len(self.logged), 2)

    def test_a_new_kind_of_trouble_is_said(self):
        def refused(url):
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        self.round(lambda url: no_name() if "news" in url else Answer(M3U))
        self.round(lambda url: refused(url) if "news" in url else Answer(M3U))
        said = [m for m in self.logged if "News" in m]
        self.assertEqual(len(said), 2)
        self.assertIn("doesn't exist any more", said[0])
        self.assertIn("answered 404", said[1])

    def test_names_that_always_exist(self):
        with mock.patch.object(live.socket, "getaddrinfo", side_effect=socket.gaierror(8, "no")):
            self.assertFalse(live._names_work())
        with mock.patch.object(live.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("192.0.2.9", 443))]):
            self.assertTrue(live._names_work())

    def test_a_lookup_that_hangs_counts_as_failing(self):
        with mock.patch.object(live.socket, "getaddrinfo", side_effect=lambda *a, **k: time.sleep(3)):
            started = time.time()
            self.assertFalse(live._names_work(wait=0.3))
            self.assertLess(time.time() - started, 2)


class Answer:
    def __init__(self, text):
        self.text = text.encode()

    def read(self, n=-1):
        return self.text

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


if __name__ == "__main__":
    unittest.main()
