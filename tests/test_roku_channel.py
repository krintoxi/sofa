"""Sofa for Roku (roku/) against this Sofa: the channel's own calls, made the way it makes them, and every field it reads.
A Roku can't run in the tests, so when the server changes in a way the channel would trip on, this is where it shows.
Also the package a Roku's developer page takes (/roku.zip): what it holds, and Roku's 4 MB limit.

The channel's BrightScript has its own checks: roku/tests/run.sh (brs-node and the BrighterScript compiler)."""
import io
import json
import os
import re
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from tests import LIBRARY, video
from sofa import auth, config, store, web
from sofa.library import LIBRARY as LIB

ROKU = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "roku")
CAPS = "mkv=1&hevc=0&hevc10=0&ac3=1&vp9=0&maxh=1080"          # what an HD Roku sends (Logic.brs, capsQuery)


def channel_code():
    out = []
    for folder, _dirs, names in os.walk(os.path.join(ROKU, "components")):
        out += [open(os.path.join(folder, n), encoding="utf-8").read() for n in sorted(names) if n.endswith(".brs")]
    return "\n".join(out)


class Roku:
    """The channel's ApiTask: X-Sofa on everything, JSON bodies on POST, the token as a Bearer header."""

    def __init__(self, base, token=None):
        self.base, self.token = base, token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, path, body=None):
        headers = {"X-Sofa": "1"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        data = None
        if method == "POST":
            headers["Content-Type"] = "application/json"
            data = json.dumps(body if body is not None else {}).encode()
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw or b"null")
            except ValueError:
                return e.code, None


class Fonts(unittest.TestCase):
    def test_a_font_node_names_a_file(self):
        """A Font node's uri takes a font file in the channel. Given one of Roku's own fonts by name, the words aren't drawn."""
        for name in sorted(os.listdir(os.path.join(ROKU, "components"))):
            if name.endswith(".xml"):
                with open(os.path.join(ROKU, "components", name), encoding="utf-8") as f:
                    for uri in re.findall(r'<Font\b[^>]*\buri="([^"]*)"', f.read()):
                        self.assertTrue(uri.startswith("pkg:/"), "%s: %s" % (name, uri))


def esc(text):
    """roUrlTransfer.Escape: everything but letters, digits and -_.~ escaped."""
    return urllib.parse.quote(text, safe="-_.~")


class Channel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for p in ("Shows/Roku Test Show/Season 1/Roku Test Show S01E01.mkv", "Shows/Roku Test Show/Season 1/Roku Test Show S01E02.mkv",
                  "Shows/Roku Test Show/Season 2/Roku Test Show S02E01.mp4", "Movies/Roku Test Film (1999)/Roku Test Film (1999).mkv"):
            video(os.path.join(LIBRARY, p))
        LIB.scan("tests")
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        for name, admin in (("roku-admin", True), ("roku-viewer", False), ("roku-kid", False)):
            if not store.q1("SELECT 1 FROM users WHERE name = ?", name):
                auth.create_user(name, "password123", admin=admin)
        cls.ids = {r["name"]: r["id"] for r in store.q("SELECT id, name FROM users WHERE name LIKE 'roku-%'")}
        auth.set_kids(cls.ids["roku-kid"], True)
        cls.admin = Roku(cls.base)
        cls.admin.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor())
        status, _ = cls.admin.call("POST", "/api/login", {"name": "roku-admin", "password": "password123"})
        assert status == 200

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def paired(self, profile="roku-viewer"):
        """MainScene's showPair / onPairPoll: a code, approved on a phone, then the token."""
        tv = Roku(self.base)
        status, start = tv.call("POST", "/api/pair/start", {"name": "Roku Ultra"})
        self.assertEqual(status, 200)
        self.assertRegex(start["code"], r"^\d{6}$")                    # shown as "482 917": Left(3), Mid(3)
        self.assertTrue(start["poll"] and start["url"])
        self.assertEqual(start["qr"], "/api/pair/qr.png?code=" + start["code"])     # pairQrUrl: the pairing screen's picture
        with tv.opener.open(urllib.request.Request(self.base + start["qr"]), timeout=30) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.read()[:4]), (200, "image/png", b"\x89PNG"))
        self.assertEqual(tv.call("GET", "/api/pair/poll?poll=" + esc(start["poll"]))[1], {"state": "waiting"})
        self.assertEqual(self.admin.call("POST", "/api/pair/approve", {"code": start["code"], "profile": self.ids[profile]})[0], 200)
        status, done = tv.call("GET", "/api/pair/poll?poll=" + esc(start["poll"]))
        self.assertEqual((status, done["state"]), (200, "approved"))
        tv.token = done["token"]
        return tv

    def library(self, tv):
        status, lib = tv.call("GET", "/api/library")
        self.assertEqual(status, 200)
        return lib

    def test_finding_and_signing_in(self):
        tv = Roku(self.base)
        status, info = tv.call("GET", "/api/info")                       # DiscoveryTask and a typed address
        self.assertEqual((status, info["sofa"], info["api"]), (200, True, 1))
        self.assertEqual(tv.call("GET", "/api/pair/poll?poll=nothing")[1], {"state": "expired"})    # (start again)
        tv = self.paired()
        status, session = tv.call("GET", "/api/session")
        self.assertEqual(status, 200)
        self.assertEqual(session["user"]["name"], "roku-viewer")
        # signed out on the Server page: /api/session answers, without a user (onSession: a new code)
        status, session = Roku(self.base, token="signed-out").call("GET", "/api/session")
        self.assertEqual(status, 200)
        self.assertIsNone(session["user"])
        self.assertEqual(Roku(self.base, token="signed-out").call("GET", "/api/library")[0], 401)   # (failed: pair again)

    def test_the_library_has_what_home_and_a_show_read(self):
        tv = self.paired()
        lib = self.library(tv)
        self.assertIsInstance(lib["generated"], int)                    # (?since= is its ToStr())
        self.assertIn(lib.get("reading", False), (True, False))
        show = next(s for s in lib["shows"] if s["name"] == "Roku Test Show")
        self.assertTrue(show["id"])
        self.assertEqual([se["n"] for se in show["seasons"]], [1, 2])
        ep = show["seasons"][0]["episodes"][0]
        self.assertEqual((ep["kind"], ep["s"], ep["e"]), ("episode", 1, 1))
        self.assertTrue(ep["id"])
        self.assertNotIn("ext", ep)          # (not in the library: the channel asks /api/details, test_a_file_plays_as_it_is)
        film = next(m for m in lib["movies"] if m["title"] == "Roku Test Film")
        self.assertEqual(film["kind"], "movie")
        for x in (show, film):
            if x.get("poster"):
                self.assertTrue(x["poster"].startswith("/art/"))
        status, same = tv.call("GET", "/api/library?since=%d" % lib["generated"])
        self.assertEqual((status, same), (200, {"same": True}))         # the once-a-minute check on Home

    def test_a_file_plays_as_it_is(self):
        """/api/play, then (the library doesn't say the file's kind) /api/details for it: an MKV plays as MKV."""
        tv = self.paired()
        film = next(m for m in self.library(tv)["movies"] if m["title"] == "Roku Test Film")
        status, plan = tv.call("GET", "/api/play/%s?%s" % (esc(film["id"]), CAPS))
        self.assertEqual(status, 200)
        self.assertIn(plan["mode"], ("direct", "remux", "transcode", "unsupported"))
        self.assertIsInstance(plan["subtitles"], list)
        self.assertIn("duration", plan)
        self.assertIn(plan.get("ahead"), (True, False))
        self.assertTrue(plan["url"].startswith("/media/"))
        status, details = tv.call("GET", "/api/details/%s?%s" % (esc(film["id"]), CAPS))
        self.assertEqual(status, 200)
        self.assertEqual(details["file"]["ext"], "mkv")

    def test_an_episode_id_in_the_address(self):
        """Episode ids have colons ("e:roku-test-show:1:1"): escaped the way roUrlTransfer.Escape does it."""
        tv = self.paired()
        show = next(s for s in self.library(tv)["shows"] if s["name"] == "Roku Test Show")
        ep = show["seasons"][0]["episodes"][1]
        self.assertIn(":", ep["id"])
        self.assertEqual(tv.call("GET", "/api/play/%s?%s" % (esc(ep["id"]), CAPS))[0], 200)
        self.assertEqual(tv.call("GET", "/api/details/%s?%s" % (esc(ep["id"]), CAPS))[1]["file"]["ext"], "mkv")

    def test_watch_progress(self):
        tv = self.paired()
        show = next(s for s in self.library(tv)["shows"] if s["name"] == "Roku Test Show")
        ep = show["seasons"][0]["episodes"][0]
        self.assertEqual(tv.call("POST", "/api/progress/" + esc(ep["id"]), {"t": 600.5, "d": 1200, "done": False})[0], 200)
        status, places = tv.call("GET", "/api/progress")
        self.assertEqual(status, 200)
        mine = places[ep["id"]]
        self.assertEqual((mine["t"], mine["d"], mine["done"]), (600.5, 1200, False))
        self.assertIsInstance(mine["at"], int)                           # (Continue watching: latest first)

    def test_converting_stops_when_the_player_does(self):
        tv = self.paired()
        self.assertEqual(tv.call("POST", "/api/hls/stop", {}), (200, {"ok": True}))

    def test_live_tv(self):
        """Home's Live TV row: a list (empty here) for a profile, a refusal for a Kids profile (no row, Home as it was)."""
        status, live = self.paired().call("GET", "/api/live")
        self.assertEqual(status, 200)
        self.assertIsInstance(live["channels"], list)
        for c in live["channels"]:
            self.assertTrue(c["id"] and c["name"])
        self.assertEqual(self.paired("roku-kid").call("GET", "/api/live")[0], 403)
        status, _ = self.paired().call("GET", "/api/live/archive/ia-nothing/now")
        self.assertEqual(status, 404)                                    # (onNow: "isn't on just now")

    def test_every_call_the_channel_makes_is_covered_here(self):
        """A new call in the channel gets a check in this file: its path's start is listed below."""
        covered = ("/api/session", "/api/info", "/api/pair/start", "/api/pair/qr", "/api/pair/poll?poll=", "/api/library", "/api/library?since=",
                   "/api/progress", "/api/progress/", "/api/live", "/api/play/", "/api/details/", "/api/hls/", "/api/hls/stop",
                   "/api/live/archive/")
        made = set(re.findall(r'"(/api/[a-z/]*(?:\?[a-z]+=)?)', channel_code()))
        self.assertTrue(made)
        self.assertEqual(sorted(made - set(covered)), [])


class Package(unittest.TestCase):
    """What /roku.zip holds (sofa/web.py, roku_package)."""

    @classmethod
    def setUpClass(cls):
        with mock_app_dir():
            cls.data = web.roku_package()
        cls.zip = zipfile.ZipFile(io.BytesIO(cls.data))

    def test_under_roku_s_limit(self):
        self.assertLess(len(self.data), 4 * 2**20)                       # a channel package is 4 MB at most

    def test_every_file_it_names_is_in_it(self):
        names = set(self.zip.namelist())
        text = "\n".join(self.zip.read(n).decode("utf-8") for n in names if n == "manifest" or n.endswith((".brs", ".xml")))
        named = set(re.findall(r"pkg:/([\w/.-]+)", text))
        self.assertIn("components/Logic.brs", named)
        self.assertEqual(sorted(named - names), [])

    def test_the_manifest(self):
        lines = dict(line.split("=", 1) for line in self.zip.read("manifest").decode().splitlines() if "=" in line)
        for key in ("major_version", "minor_version", "build_version"):
            self.assertRegex(lines[key], r"^\d+$")
        self.assertEqual(lines["title"], "Sofa")
        self.assertEqual(lines["supports_input_launch"], "1")            # deep links while it runs (roInput)

    def test_only_the_channel(self):
        self.assertFalse([n for n in self.zip.namelist() if n.startswith("tests/") or n.endswith((".md", ".json", ".sh"))])


class mock_app_dir:
    def __enter__(self):
        self.was = config.APP_DIR
        config.APP_DIR = os.path.dirname(ROKU)

    def __exit__(self, *exc):
        config.APP_DIR = self.was


if __name__ == "__main__":
    unittest.main()
