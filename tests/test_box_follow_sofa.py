"""Sofa Box OS 1.1.109: a Sofa whose computer got another address is followed there.

The home server's computer lost its network cable and went on over Wi-Fi with another address from the router
(2026-11-28). The box kept the old address: Sofa "wasn't answering" on the TV until someone typed the new one, and the
chooser hid the same Sofa at its new address as one already added. Now the box finds it again by its own id (Bonjour,
SSDP) and moves the entry there, keeping the entry's id, so its address on the box (<id>.localhost) and the sign-in
the box's browser keeps for it stay. Never to another Sofa, never to an address outside the home.

Also from report PCZ2UC: the check and the report said "hasn't found Sofa yet" while the Sofa picked from the list
played; they read only the first boxes' single Sofa setting. They name the Sofa the box opens with now.
"""
import http.client
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

from tests.test_box_apps_close import load
from tests.test_box_speed import free_port

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def agent_in(conf):
    return load("sofa-box-agent", SOFA_BOX_DEVTOOLS="0", SOFA_BOX_CAPTIVE_PORT="0", SOFA_BOX_CONF=conf,
                SOFA_BOX_PORT=str(free_port()))


@unittest.skipIf(os.name == "nt", "the box is Linux")
class WhoMovedWhere(unittest.TestCase):
    """The rules, with stand-ins for the Sofas on the network."""

    @classmethod
    def setUpClass(cls):
        cls.conf = tempfile.mkdtemp()
        cls.a = agent_in(cls.conf)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.conf, True)

    def setUp(self):
        for name in os.listdir(self.conf):                              # (a box fresh from the card each time)
            path = os.path.join(self.conf, name)
            shutil.rmtree(path, True) if os.path.isdir(path) else os.remove(path)
        self.answers = {}
        self.looks = []
        a = self.a
        patches = [mock.patch.object(a, "info", lambda base: self.answers.get(base.rstrip("/"))),
                   mock.patch.object(a, "bonjour", lambda: self.looks.append(1) or list(self.announced)),
                   mock.patch.object(a, "ssdp", lambda: []),
                   mock.patch.dict(a.found, {}, clear=True), mock.patch.dict(a.state, {"chosen": None})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        a.misses.clear()
        a.moves.clear()
        self.announced = []
        self.entry = a.servers.add({"id": "sofa-0a1b2c", "kind": "sofa", "name": "Living room", "url": "http://10.0.0.11:8090",
                                    "where": "home", "sofa_id": "aaa"})
        a.servers.choose(self.entry["id"], remember=True)
        a.save_settings(server="http://10.0.0.11:8090")

    def test_it_follows_its_own_sofa_to_the_new_address(self):
        a = self.a
        self.answers["http://10.0.0.24:8090"] = {"sofa": True, "id": "aaa", "name": "Living room"}
        self.announced = [("http://10.0.0.24:8090", "marielyss-imac.local")]
        self.assertEqual(a.follow_moved(), [])                          # one look unanswered: not yet
        self.assertEqual(a.servers.get("sofa-0a1b2c")["url"], "http://10.0.0.11:8090")
        self.assertEqual(a.follow_moved(), ["sofa-0a1b2c"])            # two: found by its id, followed
        x = a.servers.get("sofa-0a1b2c")
        self.assertEqual((x["id"], x["url"], x["sofa_id"]), ("sofa-0a1b2c", "http://10.0.0.24:8090", "aaa"))
        self.assertEqual(a.settings()["server"], "http://10.0.0.24:8090")   # (the first boxes' setting too)
        self.assertIn("http://10.0.0.24:8090", a.found)
        self.assertEqual(a.opens_with()["url"], "http://10.0.0.24:8090")
        self.assertEqual(len(a.moves), 1)
        self.assertEqual(a.follow_moved(), [])                          # there now: nothing more
        self.assertNotIn("sofa-0a1b2c", a.misses)

    def test_never_another_sofa_and_never_outside_the_home(self):
        a = self.a
        self.answers.update({"http://10.0.0.30:8090": {"sofa": True, "id": "bbb"},          # another Sofa at home
                             "http://93.184.216.34:8090": {"sofa": True, "id": "aaa"}})     # "it" on the internet
        self.announced = [("http://10.0.0.30:8090", "nas.local"), ("http://93.184.216.34:8090", None)]
        for _ in range(12):
            self.assertEqual(a.follow_moved(), [])
        self.assertEqual(a.servers.get("sofa-0a1b2c")["url"], "http://10.0.0.11:8090")

    def test_a_computer_asleep_is_looked_for_now_and_then(self):
        a = self.a
        for _ in range(12):
            a.follow_moved()
        self.assertEqual(len(self.looks), 4)                            # looks 2 and 3, then 5 and 10
        self.answers["http://10.0.0.11:8090"] = {"sofa": True, "id": "aaa"}     # awake, where it was
        self.assertEqual(a.follow_moved(), [])
        self.assertNotIn("sofa-0a1b2c", a.misses)
        self.assertEqual(a.servers.get("sofa-0a1b2c")["url"], "http://10.0.0.11:8090")

    def test_one_that_answers_learns_its_id(self):
        a = self.a
        a.servers.add({"id": "sofa-old000", "kind": "sofa", "name": "Den", "url": "http://10.0.0.40:8090", "where": "home"})
        self.answers["http://10.0.0.40:8090"] = {"sofa": True, "id": "ddd"}
        self.answers["http://10.0.0.11:8090"] = {"sofa": True, "id": "aaa"}
        a.follow_moved()
        self.assertEqual(a.servers.get("sofa-old000")["sofa_id"], "ddd")

    def test_the_check_and_the_report_name_the_sofa_it_opens_with(self):
        a = self.a
        state = a.box_state()
        self.assertEqual(state["opens"], {"name": "Living room", "url": "http://10.0.0.11:8090", "where": "home", "kind": "sofa"})
        said = a.sofas_said()
        self.assertEqual([(s["name"], s["opens"], s["answers"]) for s in said if s["where"] == "home"], [("Living room", True, False)])
        with open(os.path.join(APP, "deploy", "sofa-box", "sofa-box"), encoding="utf-8") as f:
            check = f.read()
        self.assertIn('o.get("url") or s.get("chosen")', check)
        self.assertIn("uses Sofa on this box", check)


class ARealSofa:
    """Sofa itself, in a process of its own, on a port that can change (its data stays)."""

    def __init__(self, folder):
        self.folder, self.proc = folder, None
        self.data = os.path.join(folder, "data")
        lib = os.path.join(folder, "Entertainment")
        os.makedirs(self.data)
        self.conf = {k: os.path.join(lib, v) for k, v in {
            "shows": "Shows", "movies": "Movies", "music": "Music", "musicvideos": "Music Videos", "inbox": "Inbox",
            "review": "Needs Review", "adult": "Adult", "originals": "Converted Originals"}.items()}
        self.conf.update(name="Living room", offline=True, tvmaze=False, free_movie_lookup=False, dlna=False, previews=False,
                         trickplay=False, detect_intros=False, auto_convert=False, keep_awake=False)
        self.shims = os.path.join(folder, "bin")
        os.makedirs(self.shims)
        for name in ("dns-sd", "avahi-publish-service"):          # (announced nowhere: the test says where it is)
            with open(os.path.join(self.shims, name), "w") as f:
                f.write("#!/bin/sh\nexec sleep 3600\n")
            os.chmod(os.path.join(self.shims, name), 0o755)

    def start(self, port):
        path = os.path.join(self.data, "config.json")
        conf = dict(self.conf)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                conf.update(json.load(f))
        conf["port"] = port
        with open(path, "w", encoding="utf-8") as f:
            json.dump(conf, f)
        env = dict(os.environ, SOFA_DATA=self.data, PATH=self.shims + os.pathsep + os.environ.get("PATH", ""))
        self.log = open(os.path.join(self.folder, "sofa-%d.log" % port), "wb")
        self.proc = subprocess.Popen([sys.executable, os.path.join(APP, "sofa.py"), "serve"], cwd=APP, env=env,
                                     stdout=self.log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        self.base = "http://127.0.0.1:%d" % port
        end = time.time() + 40
        while time.time() < end:
            if self.proc.poll() is not None:
                raise AssertionError("Sofa stopped")
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(self.base + "/api/info", timeout=2) as r:
                    return json.loads(r.read())
            except OSError:
                time.sleep(0.2)
        raise AssertionError("Sofa didn't answer on %s" % self.base)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if self.proc:
            self.log.close()


@unittest.skipIf(os.name == "nt", "the box is Linux")
class SignedInAfterTheMove(unittest.TestCase):
    """The whole way, with Sofa itself: signed in on the box, the computer's address changes, still signed in."""

    def test_the_sign_in_goes_with_it(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        sofa = ARealSofa(folder)
        self.addCleanup(sofa.stop)
        first = sofa.start(free_port())
        a = agent_in(os.path.join(folder, "box"))
        httpd = a.Server(("127.0.0.1", a.PORT), a.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.shutdown)
        for p in (mock.patch.dict(a.found, {}, clear=True), mock.patch.dict(a.state, {"chosen": None})):
            p.start()
            self.addCleanup(p.stop)
        entry = a.servers.add(a.boxservers.identify(sofa.base))
        self.assertEqual((entry["where"], entry["sofa_id"]), ("home", first["id"]))
        a.servers.choose(entry["id"], remember=True)

        def ask(method, path, body=None, cookie=""):                    # as the box's browser asks <id>.localhost
            conn = http.client.HTTPConnection("127.0.0.1", a.PORT, timeout=30)
            headers = {"Host": "%s.localhost:%d" % (entry["id"], a.PORT), "Cookie": cookie, "X-Sofa": "1"}
            if body is not None:
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
            r = conn.getresponse()
            out = (r.status, r.read(), r.getheader("Set-Cookie") or "")
            conn.close()
            return out

        status, _, set_cookie = ask("POST", "/api/setup", {"name": "boxtest", "password": "a long pass 123"})
        self.assertEqual(status, 200)
        cookie = set_cookie.split(";")[0]
        self.assertTrue(cookie.startswith("sofa_session="), set_cookie)
        status, body, _ = ask("GET", "/api/session", cookie=cookie)
        self.assertEqual(json.loads(body)["user"]["name"], "boxtest")

        sofa.stop()                                                       # the cable out: Wi-Fi, a new address
        second = sofa.start(free_port())
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(ask("GET", "/api/session", cookie=cookie)[0], 502)   # ("isn't answering. Trying again…")

        with mock.patch.object(a, "bonjour", lambda: [(sofa.base, "living-room-mac.local")]), \
                mock.patch.object(a, "ssdp", lambda: []):
            self.assertEqual(a.follow_moved(), [])
            self.assertEqual(a.follow_moved(), [entry["id"]])
        moved = a.servers.get(entry["id"])
        self.assertEqual(moved["url"], sofa.base)
        status, body, _ = ask("GET", "/api/session", cookie=cookie)       # same place on the box, same sign-in
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["user"]["name"], "boxtest")
        self.assertEqual(a.box_state()["opens"]["url"], sofa.base)


if __name__ == "__main__":
    unittest.main()
