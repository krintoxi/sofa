"""Sofa Shield: known ad and tracker sites kept out of the whole box, by name, in its hosts file (`sofa-box shield`).

Its list is StevenBlack's unified hosts list, kept to the sites that lists whose licences let a product carry them name
too (the card carries the list); sites are let through from shield-allow.txt and from Settings; it stays off when
switched off, through updates of the box; and Settings → Sofa Shield says how it is, from the hosts file itself."""
import gc
import http.server
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tracemalloc
import unittest
import urllib.error
import urllib.request

import tests  # noqa: F401  (sets Sofa up for the tests)
from tests import test_box_ui_pass as ui
from tests import test_sofa_box as box_tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = os.path.join(ROOT, "deploy", "sofa-box")
SOFA_BOX = os.path.join(BOX, "sofa-box")
FREE = ["StevenBlack", "adaway.org", "add.2o7Net", "add.Dead", "add.Risk", "add.Spam", "UncheckyAds", "Badd-Boyz-Hosts",
        "hostsVN", "tiuxo", "minecraft-hosts"]
NOT_FOR_A_PRODUCT = ["mvps.org", "someonewhocares.org", "yoyo.org", "KADhosts"]


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def load(name, mod, **env):
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        spec = importlib.util.spec_from_file_location(mod, os.path.join(BOX, name))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        for k, v in old.items():
            os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)


boxos = load("boxos.py", "boxos_shield")


class Helper(unittest.TestCase):
    """`sofa-box shield`, run for real against a hosts file of its own and lists served from a folder (file://)."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.hosts = os.path.join(self.d, "hosts")
        self.mine = "127.0.0.1 localhost\n192.168.1.20 imac\n"
        write(self.hosts, self.mine)
        self.kept = os.path.join(self.d, "lib", "shield.hosts")
        self.allow = os.path.join(self.d, "shield-allow.txt")
        write(self.allow, "# the box's own\nnetflix.com   # why it's here\n")
        self.serve(["ads%d.example.com" % i for i in range(1500)])
        self.env = dict(os.environ, SOFA_BOX_HOSTS=self.hosts, SOFA_BOX_SHIELD_FROM="file://" + os.path.join(self.d, "from"),
                        SOFA_BOX_SHIELD_KEPT=self.kept, SOFA_BOX_SHIELD_ALLOW=self.allow)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def serve(self, ads):
        """StevenBlack's unified list, and its sources each in data/<source>/hosts, the way GitHub serves them."""
        unified = ["# Title: StevenBlack/hosts", "127.0.0.1 localhost", "::1 localhost", "0.0.0.0 0.0.0.0"]
        unified += ["0.0.0.0 " + a for a in ads] + ["0.0.0.0 only-in-a-noncommercial-list.example.net", "0.0.0.0 Logs.Netflix.COM",
                                                    "0.0.0.0 ads.letthrough.example.org"]
        write(os.path.join(self.d, "from", "hosts"), "\n".join(unified) + "\n")
        for s in FREE:
            write(os.path.join(self.d, "from", "data", s, "hosts"), "# %s\n" % s)
        write(os.path.join(self.d, "from", "data", "adaway.org", "hosts"),          # AdAway's own way: 127.0.0.1, two spaces
              "# AdAway default blocklist\n127.0.0.1  localhost\n" + "".join("127.0.0.1  %s\n" % a for a in ads))
        write(os.path.join(self.d, "from", "data", "minecraft-hosts", "hosts"),     # names alone, Windows line ends
              "logs.netflix.com\r\nads.letthrough.example.org\r\nnot-in-the-unified-list.example.com\r\n")
        write(os.path.join(self.d, "from", "data", "someonewhocares.org", "hosts"), "0.0.0.0 only-in-a-noncommercial-list.example.net\n")

    def shield(self, *args, env=None, ok=True):
        r = subprocess.run(["sh", SOFA_BOX, "shield"] + list(args), env=env or self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def block(self):
        text = read(self.hosts)
        self.assertTrue(text.startswith(self.mine))                                 # the box's own lines, untouched
        return [l.split()[1] for l in text.splitlines() if l.startswith("0.0.0.0 ")]

    def test_only_the_lists_a_product_may_carry(self):
        self.shield("on")
        names = self.block()
        self.assertEqual(len(names), 1501)
        self.assertIn("ads7.example.com", names)
        self.assertIn("ads.letthrough.example.org", names)
        self.assertNotIn("only-in-a-noncommercial-list.example.net", names)       # on StevenBlack's list, but not from a list we may carry
        self.assertNotIn("not-in-the-unified-list.example.com", names)            # StevenBlack's list leaves it out: so do we
        self.assertNotIn("logs.netflix.com", names)                                # shield-allow.txt: netflix.com and all under it
        self.assertNotIn("localhost", names)
        head = [l for l in read(self.hosts).splitlines() if l.startswith("# >>> Sofa Shield")]
        self.assertEqual(len(head), 1)
        self.assertRegex(head[0], r"^# >>> Sofa Shield \(1501 sites, \d{4}-\d\d-\d\d, 1 let through\): sofa-box shield off takes it out$")
        self.assertEqual(boxos.shield_status(self.hosts), {"on": True, "sites": 1501, "day": re.search(r"\d{4}-\d\d-\d\d", head[0]).group(0),
                                                           "let_through": 1})

    def test_on_twice_is_one_list(self):
        self.shield("on")
        self.shield("update")
        self.assertEqual(read(self.hosts).count("# >>> Sofa Shield"), 1)
        self.assertEqual(len(self.block()), 1501)

    def test_sites_let_through_from_settings(self):
        self.shield("on")
        self.shield("allow", "letthrough.example.org", "ads3.example.com")
        names = self.block()
        self.assertNotIn("ads.letthrough.example.org", names)                     # a site, and everything under it
        self.assertNotIn("ads3.example.com", names)
        self.assertIn("ads33.example.com", names)                                  # (a name, not the start of one)
        self.assertEqual(boxos.shield_status(self.hosts)["let_through"], 3)
        self.shield("allow")                                                       # none: all kept out again (Netflix's stays out)
        self.assertEqual(len(self.block()), 1501)

    def test_what_settings_sends_is_only_ever_a_site_let_through(self):
        """The helper runs as root (sudoers: `sofa-box shield *`), so what comes after `allow` can only take names off
        the list: never write a line of its own into the hosts file."""
        self.shield("on")
        self.shield("allow", "evil.example\n6.6.6.6 bank.example.com", "6.6.6.6 bank.example.com", "$(touch /tmp/x)", "-rf", "../../etc")
        text = read(self.hosts)
        self.assertNotIn("6.6.6.6", text)
        self.assertNotIn("bank", text)
        self.assertEqual(read(self.kept[:-6] + ".allow"), "evil.example\n")          # (a name, so let through: harmless)
        self.assertEqual(len(self.block()), 1501)

    def test_no_list_now_keeps_the_one_it_has(self):
        self.shield("on")
        before = self.block()
        r = self.shield("update", env=dict(self.env, SOFA_BOX_SHIELD_FROM="file://" + os.path.join(self.d, "nowhere")))
        self.assertIn("keeps the one from", r.stdout)
        self.assertEqual(self.block(), before)
        os.remove(os.path.join(self.d, "from", "data", "tiuxo", "hosts"))          # one of the lists missing: all or nothing
        self.shield("update")
        self.assertEqual(self.block(), before)
        self.serve(["ads%d.example.com" % i for i in range(10)])                   # a list that looks wrong: left as it was
        self.shield("update")
        self.assertEqual(self.block(), before)

    def test_off_stays_off(self):
        self.shield("on")
        self.shield("off")
        self.assertEqual(read(self.hosts), self.mine)
        self.shield("update")                                                      # the weekly update: nothing to do
        self.shield("back")                                                        # at every start: nothing to put back
        self.assertEqual(read(self.hosts), self.mine)
        self.assertTrue(os.path.exists(self.kept[:-6] + ".off"))                   # (so an update of the box leaves it off)

    def test_never_on_is_not_turned_on_by_the_weekly_update(self):
        self.shield("update")
        self.assertEqual(read(self.hosts), self.mine)

    def test_a_list_from_before_is_still_updated(self):
        """A box from before this kept only the block: its weekly update and Settings' sites still work."""
        write(self.hosts, self.mine + "# >>> Sofa Shield (2 sites, 2026-11-01): sofa-box shield off takes it out\n"
                          "0.0.0.0 a.example.com\n0.0.0.0 only-in-a-noncommercial-list.example.net\n# <<< Sofa Shield\n")
        self.shield("update")
        self.assertEqual(len(self.block()), 1501)
        write(self.hosts, self.mine + "# >>> Sofa Shield (1 sites, 2026-11-01): x\n0.0.0.0 a.example.com\n# <<< Sofa Shield\n")
        os.remove(self.kept[:-6] + ".names")
        self.shield("allow", "ads1.example.com")
        self.assertNotIn("ads1.example.com", self.block())
        self.assertIn("ads2.example.com", self.block())

    def test_the_box_s_own_sites_are_never_kept_out(self):
        own = set(boxos.shield_site(l.split("#")[0]) for l in read(BOX, "shield-allow.txt").splitlines() if l.split("#")[0].strip())
        self.assertTrue({"github.com", "githubusercontent.com"} <= own)
        for path in ("sofa-box-agent.py", "boxos.py", "sofa-box", "install.sh"):
            for host in set(re.findall(r"https://([a-z0-9.-]+\.[a-z]+)/", read(BOX, path))):
                if host.endswith(("github.com", "githubusercontent.com")):
                    self.assertIn(boxos.shield_site(host), own, host)


class Gate:
    """The lists served over HTTP, held back until open(): what happens while a list is on its way, with no guessed waits."""

    def __init__(self, folder):
        self.asked, self.let = threading.Event(), threading.Event()
        gate = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=folder, **k)

            def do_GET(self):
                gate.asked.set()
                gate.let.wait(60)
                try:
                    super().do_GET()
                except OSError:                                                     # (the one asking has been stopped)
                    pass

            def log_message(self, *a):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.let.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class LongRun(Helper):
    """A box runs for years: the switch, the weekly update, an update of the box and a start can meet, a run can be cut
    short, and nothing may pile up."""

    def setUp(self):
        super().setUp()
        self.lib = os.path.dirname(self.kept)

    def fetching(self, word):
        """`sofa-box shield <word>` in the middle of its fetch: (the process, its gate)."""
        gate = Gate(os.path.join(self.d, "from"))
        self.addCleanup(gate.close)
        p = subprocess.Popen(["sh", SOFA_BOX, "shield", word], env=dict(self.env, SOFA_BOX_SHIELD_FROM=gate.url, no_proxy="127.0.0.1"),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.addCleanup(lambda: (p.poll() is None and p.kill(), p.stdout.close(), p.wait()))
        self.assertTrue(gate.asked.wait(50), "it never asked for the list")
        return p, gate

    def finish(self, p, gate):
        gate.let.set()
        out = p.communicate(timeout=50)[0]
        self.assertEqual(p.returncode, 0, out)
        return out

    def files(self):
        return sorted(f for f in os.listdir(self.lib) if f != "shield.lock")        # (the lock: an empty file, always one)

    def test_switched_off_while_the_weekly_update_fetches(self):
        self.shield("on")
        p, gate = self.fetching("update")
        self.shield("off")                                                          # (done while the list is still held back)
        self.assertEqual(read(self.hosts), self.mine)
        self.assertIsNone(p.poll())
        self.assertIn("switched off meanwhile", self.finish(p, gate))
        self.assertEqual(read(self.hosts), self.mine)
        self.assertEqual(self.files(), ["shield.off"])
        self.shield("update")                                                       # and next week's too
        self.assertEqual(read(self.hosts), self.mine)

    def test_switched_on_then_off_before_the_list_came(self):
        p, gate = self.fetching("on")
        self.shield("off")
        self.finish(p, gate)
        self.assertEqual(read(self.hosts), self.mine)
        self.assertEqual(self.files(), ["shield.off"])

    def test_a_site_let_through_while_the_list_is_on_its_way(self):
        self.shield("on")
        p, gate = self.fetching("update")
        self.shield("allow", "ads3.example.com")
        self.assertNotIn("ads3.example.com", self.block())
        self.finish(p, gate)
        self.assertNotIn("ads3.example.com", self.block())
        self.assertEqual(len(self.block()), 1500)

    def test_put_back_by_an_older_update_after_it_was_switched_off(self):
        """How a box from before 1.1.119 can be: off, with the block there (its weekly update crossed the switch)."""
        self.shield("on")
        os.remove(os.path.join(self.lib, "shield.on"))
        write(os.path.join(self.lib, "shield.off"), "")
        self.shield("update")
        self.assertEqual(read(self.hosts), self.mine)
        self.assertEqual(self.files(), ["shield.off"])

    def test_cut_short_leaves_nothing_for_long(self):
        self.shield("on")
        tidy = self.files()
        p, gate = self.fetching("update")
        os.killpg(p.pid, signal.SIGKILL)                                            # (no chance to clean up)
        p.wait()
        self.assertEqual(len([f for f in self.files() if ".work." in f]), 1)
        self.assertEqual(len(self.block()), 1501)
        self.shield("allow")
        self.assertEqual([f for f in self.files() if f != "shield.allow"], tidy)

    def test_a_list_far_too_long_is_left(self):
        """Every program reads the whole hosts file to look a name up: a list gone wrong mustn't slow the box down."""
        self.shield("on")
        self.serve(["ads%d.example.com" % i for i in range(60001)])
        self.assertIn("looks wrong", self.shield("update").stdout)
        self.assertEqual(len(self.block()), 1501)

    def test_a_full_card_leaves_the_hosts_file(self):
        self.shield("on")
        was = read(self.hosts)
        for word in (["update"], ["allow", "ads1.example.com"]):                    # (no file over 19 KB, or 38: a shell's own unit)
            subprocess.run(["sh", "-c", 'ulimit -f 38; exec sh "$0" shield "$@"', SOFA_BOX] + word, env=self.env, capture_output=True)
            self.assertEqual(read(self.hosts), was)
        self.shield("allow")
        self.assertEqual(self.block(), [l.split()[1] for l in was.splitlines() if l.startswith("0.0.0.0 ")])

    def test_no_list_writes_nothing(self):
        self.shield("on")
        was = os.stat(self.hosts)
        self.shield("update", env=dict(self.env, SOFA_BOX_SHIELD_FROM="file://" + os.path.join(self.d, "nowhere")))
        now = os.stat(self.hosts)
        self.assertEqual((was.st_ino, was.st_mtime_ns), (now.st_ino, now.st_mtime_ns))

    def test_the_hosts_file_is_never_half_written(self):
        """Whoever reads it, or a box switched off at the wall, finds the old one or the new one."""
        real = os.path.join(self.d, "etc-hosts")
        os.rename(self.hosts, real)
        os.symlink(real, self.hosts)
        os.chmod(real, 0o644)
        self.shield("on")
        whole, stop = {read(self.hosts)}, threading.Event()
        seen = set()

        def look():
            while not stop.is_set():
                seen.add(read(self.hosts))
        t = threading.Thread(target=look)
        t.start()
        try:
            for i in range(4):
                self.shield("allow", "ads%d.example.com" % i)
                whole.add(read(self.hosts))
        finally:
            stop.set()
            t.join()
        self.assertEqual(seen - whole, set())
        self.assertTrue(os.path.islink(self.hosts))
        self.assertEqual(os.stat(real).st_mode & 0o777, 0o644)
        self.assertEqual(sorted(f for f in os.listdir(self.d) if "sofa-new" in f), [])

    @unittest.skipUnless(shutil.which("flock"), "needs flock (a box has it: util-linux)")
    def test_several_at_once(self):
        """Settings, the weekly update, a start and an update of the box, all together: one block, whole, and the box's own
        lines, whoever came last."""
        self.shield("on")
        for last in ("on", "off"):
            ps = [subprocess.Popen(["sh", SOFA_BOX, "shield"] + w, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                  for w in (["update"], ["allow", "ads1.example.com"], ["back"], ["update"], ["allow", "ads2.example.com"], ["on"])]
            outs = [p.communicate(timeout=50)[0] for p in ps]
            self.assertEqual([p.returncode for p in ps], [0] * len(ps), outs)
            self.shield(last)
            text = read(self.hosts)
            self.assertTrue(text.startswith(self.mine))
            self.assertEqual((text.count("# >>> Sofa Shield"), text.count("# <<< Sofa Shield")), (1, 1) if last == "on" else (0, 0))
            self.assertEqual(len(self.block()), 1500 if last == "on" else 0)
            self.assertEqual([f for f in self.files() if ".work." in f], [])

    def test_nothing_piles_up(self):
        """Weeks of updates, sites let through, off and on, and the hosts file written afresh by something else: the same
        files, the same size, one block. (SHIELD_CYCLES=200 for a long one: docs/capabilities.md.)"""
        cycles = int(os.environ.get("SHIELD_CYCLES", "3"))
        self.shield("on")
        self.shield("allow")

        def sizes():
            return dict({f: os.path.getsize(os.path.join(self.lib, f)) for f in self.files()}, hosts=os.path.getsize(self.hosts))
        first = sizes()
        for i in range(cycles):
            self.shield("allow", "ads%d.example.com" % i, "another%d.example.org" % i)
            write(self.hosts, self.mine)
            self.shield("back")
            self.shield("update")
            self.shield("off")
            self.shield("update")
            self.shield("on")
            self.shield("allow")
        self.assertEqual(sizes(), first)
        self.assertEqual(read(self.hosts).count("# >>> Sofa Shield"), 1)


# (the same checks aren't run twice: LongRun only borrows Helper's box)
for _name in [n for n in dir(Helper) if n.startswith("test_")]:
    setattr(LongRun, _name, None)


class Status(unittest.TestCase):
    def test_from_the_first_line_and_only_when_the_file_changes(self):
        d = tempfile.mkdtemp()
        try:
            hosts = os.path.join(d, "hosts")
            write(hosts, "127.0.0.1 localhost\n")
            self.assertEqual(boxos.shield_status(hosts), {"on": False, "sites": 0, "day": None, "let_through": 0})
            write(hosts, "127.0.0.1 localhost\n# >>> Sofa Shield (87679 sites, 2026-12-09, 4 let through): x\n0.0.0.0 a.b\n# <<< Sofa Shield\n")
            self.assertEqual(boxos.shield_status(hosts), {"on": True, "sites": 87679, "day": "2026-12-09", "let_through": 4})
            write(hosts, "# >>> Sofa Shield (12 sites, 2026-11-01): sofa-box shield off takes it out\n0.0.0.0 a.b\n# <<< Sofa Shield\n")
            self.assertEqual(boxos.shield_status(hosts), {"on": True, "sites": 12, "day": "2026-11-01", "let_through": 0})   # (before)
            write(hosts, "# >>> Sofa Shield\n0.0.0.0 a.b\n0.0.0.0 c.d\n# <<< Sofa Shield\n")
            self.assertEqual(boxos.shield_status(hosts)["sites"], 2)
            write(hosts, "# >>> Sofa Shield (5 sites, 2026-11-01): cut short\n0.0.0.0 a.b\n")
            self.assertFalse(boxos.shield_status(hosts)["on"])
        finally:
            shutil.rmtree(d)

    def test_a_site_from_what_was_typed_or_picked(self):
        for typed, site in [("https://www.netflix.com/browse", "netflix.com"), ("tv.apple.com", "apple.com"),
                            ("Smartlock.Google.com.", "google.com"), ("news.bbc.co.uk", "bbc.co.uk"), ("example.com:8080/x", "example.com"),
                            ("co.uk", None), ("netflix", None), ("192.168.1.20", None), ("localhost", None), ("a b.com", None),
                            ("", None), (None, None), ("ex ample.com\n1.2.3.4 bank.com", None)]:
            self.assertEqual(boxos.shield_site(typed), site, typed)


class Licences(unittest.TestCase):
    """The card carries the list, and boxes may be sold: every list it's made from lets a product carry it, and each
    is named in the credits."""

    def test_the_helper_and_boxos_name_the_same_lists(self):
        line = re.search(r'^SHIELD_SOURCES="([^"]+)"', read(SOFA_BOX), re.M).group(1)
        self.assertEqual(line.split(), [s for s, _, _ in boxos.SHIELD_SOURCES])
        self.assertEqual(line.split(), FREE)
        self.assertIn('SHIELD_FROM="${SOFA_BOX_SHIELD_FROM:-%s}"' % boxos.SHIELD_FROM, read(SOFA_BOX))

    def test_each_licence_lets_a_product_carry_it(self):
        for folder, name, licence in boxos.SHIELD_SOURCES:
            self.assertIn(licence, ("MIT", "CC BY 3.0", "CC BY 4.0", "CC0-1.0"), name)
        for folder in NOT_FOR_A_PRODUCT:
            self.assertNotIn(folder, [s for s, _, _ in boxos.SHIELD_SOURCES])

    def test_named_in_the_credits(self):
        credits = json.loads(read(BOX, "home", "credits.json"))
        parts = [p for g in credits["groups"] for p in g["parts"]]
        text = json.dumps(parts)
        for who in ("StevenBlack/hosts", "AdAway", "tiuxo", "FadeMind", "Mitchell Krog", "hostsVN", "minecraft-hosts"):
            self.assertIn(who, text)
        for p in parts:
            if "Sofa Shield" in p["what"]:
                self.assertNotRegex(p["licence"], r"(?i)\bNC\b|non-?commercial")


class Installer(unittest.TestCase):
    def test_an_update_of_the_box_leaves_it_off(self):
        text = read(BOX, "install.sh")
        part = text[text.index("# Sofa Shield: on with a new box."):]
        part = part[:part.index("\nfi\n") + 4]
        self.assertTrue(part.split("\n")[2].startswith("if [ -e /var/lib/sofa-box/shield.off ]; then :"), part)
        self.assertIn('"$LIB/sofa-box" shield on', part)
        self.assertIn('"$LIB/sofa-box" shield update', part)                       # a list from before: to the new lists now

    def test_the_weekly_update_asks_the_helper(self):
        text = read(BOX, "install.sh")
        self.assertIn("ExecStart=$LIB/sofa-box shield update\n", text)              # (it knows whether it's wanted)


class Agent(unittest.TestCase):
    """/box/api/shield: how it is (from the hosts file, not the switch), Home's apps offered, sites let through."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.hosts = os.path.join(cls.dir, "hosts")
        write(cls.hosts, "127.0.0.1 localhost\n")
        cls.port = cls.free_port()
        cls.was = os.environ.get("SOFA_BOX_HOSTS")
        os.environ["SOFA_BOX_HOSTS"] = cls.hosts                                    # (read at each call: never this computer's own)
        cls.agent = load("sofa-box-agent.py", "sofa_box_agent_shield", SOFA_BOX_CONF=cls.dir, SOFA_BOX_DEVTOOLS="0",
                         SOFA_BOX_CAPTIVE_PORT="0", SOFA_BOX_UINPUT="0", SOFA_BOX_HOSTS=cls.hosts, SOFA_BOX_PORT=str(cls.port))
        cls.ran = []
        cls.agent.run = lambda cmd, timeout=20: (cls.ran.append(cmd[3:]), (0, ""))[1]
        cls.agent.apps.listing = lambda: []                                         # (the real ones fetch their icons)
        cls.agent.ON_A_BOX = True                                                   # (as if installed: its helper stood in for)
        cls.httpd = cls.agent.Server(("127.0.0.1", cls.port), cls.agent.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        os.environ.pop("SOFA_BOX_HOSTS") if cls.was is None else os.environ.__setitem__("SOFA_BOX_HOSTS", cls.was)
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        write(self.hosts, "127.0.0.1 localhost\n")

    @staticmethod
    def free_port():
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        p = s.getsockname()[1]
        s.close()
        return p

    def test_the_sofa_bar_is_told_how_it_is_when_it_opens(self):
        a, told = self.agent, []
        was = a.browser, a.now_card, a.now_playing
        self.addCleanup(lambda: [setattr(a, k, v) for k, v in zip(("browser", "now_card", "now_playing"), was)])
        a.browser = type("Front", (), {"front": "t"})()
        a.now_card, a.now_playing = (lambda v, **how: told.append(how)), (lambda fresh=False: None)
        a.page_message({"a": "now"}, "t", {})
        write(self.hosts, "127.0.0.1 localhost\n# >>> Sofa Shield (1 sites)\n0.0.0.0 ads.example\n# <<< Sofa Shield\n")
        a.page_message({"a": "now"}, "t", {})
        self.assertEqual(told, [{"quiet": True, "shield": False}, {"quiet": True, "shield": True}])

    def ask(self, body=None, status=200):
        req = urllib.request.Request("http://127.0.0.1:%d/box/api/shield" % self.port, method="POST" if body is not None else "GET",
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "X-Sofa-Box": "1"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(req, timeout=10) as r:
                self.assertEqual(r.status, status)
                return json.load(r)
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, status)
            return json.load(e)

    def test_how_it_is_and_sites_let_through(self):
        a = self.agent
        a.apps.listing = lambda: [{"kind": "web", "name": "Netflix", "url": "https://www.netflix.com"},
                                  {"kind": "web", "name": "Hulu", "url": "https://www.hulu.com"},
                                  {"kind": "native", "name": "Sofa Craft"}]
        got = self.ask()
        self.assertEqual((got["on"], got["wanted"], got["allowed"]), (False, True, []))   # wanted, but the list isn't there
        self.assertEqual([x["site"] for x in got["apps"]], ["netflix.com", "hulu.com"])
        self.assertEqual(len(got["sources"]), len(a.boxos.SHIELD_SOURCES))
        self.assertFalse(a.browser_start()["shield"])                               # the Browser says what is, not the switch
        write(self.hosts, "127.0.0.1 localhost\n# >>> Sofa Shield (1501 sites, 2026-12-11, 1 let through): x\n0.0.0.0 a.b\n# <<< Sofa Shield\n")
        self.assertTrue(self.ask()["on"])
        self.assertTrue(a.browser_start()["shield"])

        got = self.ask({"allow": "https://www.Netflix.com/browse"})
        self.assertEqual(got["allowed"], ["netflix.com"])
        self.assertEqual([x["site"] for x in got["apps"]], ["hulu.com"])             # (offered no more)
        self.assertEqual(self.ran[-1], ["shield", "allow", "netflix.com"])
        self.ask({"allow": "hulu.com"})
        self.assertEqual(self.ran[-1], ["shield", "allow", "hulu.com", "netflix.com"])
        self.assertEqual(a.settings()["shield_allow"], ["hulu.com", "netflix.com"])
        self.assertIn("isn't a site", self.ask({"allow": "1.2.3.4 bank.com"}, status=400)["error"])
        got = self.ask({"unallow": "netflix.com"})
        self.assertEqual(got["allowed"], ["hulu.com"])
        self.assertEqual(self.ran[-1], ["shield", "allow", "hulu.com"])

    def test_off_is_done_when_it_says_so_and_on_is_fetching(self):
        self.assertTrue(self.ask({"on": True})["busy"])
        self.ask({"on": False})
        self.assertEqual(self.ran[-1], ["shield", "off"])
        self.assertEqual(self.agent._shield["busy"], 0)
        self.ask({"on": True})

    def test_an_old_list_is_fetched_again(self):
        a = self.agent
        day = lambda n: time.strftime("%Y-%m-%d", time.gmtime(time.time() - n * 86400))
        self.assertEqual([a.shield_old(d) for d in (day(0), day(7), day(10), None, "x")], [False, False, True, False, False])
        a.save_settings(shield=True)
        block = "127.0.0.1 localhost\n# >>> Sofa Shield (1501 sites, %s, 1 let through): x\n0.0.0.0 a.b\n# <<< Sofa Shield\n"
        for hosts, on, does, again in ((block % day(1), True, None, 6 * 3600), (block % day(20), True, "update", 6 * 3600),
                                       ("127.0.0.1 localhost\n", True, "on", 3600), (block % day(20), False, "off", 6 * 3600)):
            write(self.hosts, hosts)
            a.save_settings(shield=on)
            del self.ran[:]
            self.assertEqual(a.shield_look(), again)
            self.assertEqual(self.ran, [["shield", does]] if does else [])
        a.save_settings(shield=True)

    def test_asked_for_days_it_keeps_nothing(self):
        """Home and the Sofa bar ask how it is all day, and the hosts file changes every week."""
        a = self.agent
        block = "# >>> Sofa Shield (%d sites, 2026-12-11, 1 let through): x\n" + "0.0.0.0 a.b\n" * 2000 + "# <<< Sofa Shield\n"

        def days(n):
            for i in range(n):
                write(self.hosts, block % (1000 + i % 1000))
                for _ in range(10):
                    a.shield_info()
        days(20)
        tracemalloc.start()
        ours = [tracemalloc.Filter(True, os.path.join(BOX, "*"))]                   # (not what other tests' threads hold)
        try:
            gc.collect()
            was = tracemalloc.take_snapshot().filter_traces(ours)
            days(200)
            gc.collect()
            grew = tracemalloc.take_snapshot().filter_traces(ours).compare_to(was, "lineno")
            self.assertLess(sum(g.size_diff for g in grew), 50000, "\n".join(map(str, grew[:5])))
        finally:
            tracemalloc.stop()

    def test_only_on_a_box(self):
        """Never run on a computer that runs the tests (GitHub's machines run sudo without asking)."""
        text = read(BOX, "sofa-box-agent.py")
        self.assertIn('ON_A_BOX = os.path.realpath(HERE) == "/usr/local/lib/sofa-box"', text)
        self.assertIn('    if ON_A_BOX:\n        threading.Thread(target=shield_keep, daemon=True, name="shield").start()', text)
        self.agent.ON_A_BOX = False
        try:
            self.assertEqual(self.agent.shield_run("on"), (1, "not on a box"))
        finally:
            self.agent.ON_A_BOX = True


@unittest.skipUnless(box_tests.chrome(), "needs Chrome or Chromium")
class SettingsPage(unittest.TestCase):
    """Settings → Sofa Shield on the box's own home screen, in Chromium."""
    setUpClass = box_tests.BoxBrowser.__dict__["setUpClass"]
    tearDownClass = box_tests.BoxBrowser.__dict__["tearDownClass"]
    apps = box_tests.BoxBrowser.__dict__["apps"]
    page_value = box_tests.BoxBrowser.page_value

    def until(self, expression, want, seconds=20):
        end, got = time.time() + seconds, None
        while time.time() < end:
            try:
                got = self.page_value("/box/home", expression)
                if got == want:
                    return got
            except (StopIteration, OSError):
                pass
            time.sleep(0.3)
        self.assertEqual(got, want, expression)

    def test_how_it_is_the_sites_let_through_and_its_lists(self):
        self.until("!!window.document.querySelector('.tabs a')", True, 90)
        self.page_value("/box/home", "location.hash = '#/settings/shield'")
        self.until("!!document.querySelector('#shieldAllow')", True)
        self.assertEqual(self.page_value("/box/home", "document.querySelector('[data-shield]').getAttribute('aria-checked')"), "true")
        self.assertEqual(self.page_value("/box/home", "document.querySelector('#shieldAllow h3').textContent"), "Sites let through")
        self.assertEqual(self.page_value("/box/home", "document.querySelector('#shieldAllow .applist').textContent.trim()"), "None yet.")
        self.assertTrue(self.page_value("/box/home", "!!document.querySelector('#shieldSite') && !!document.querySelector('[data-allow-typed]')"))
        text = self.page_value("/box/home", "document.querySelector('#setPane').textContent")
        self.assertIn("AdAway (CC BY 3.0)", text)
        self.assertIn("tiuxo's ads list (CC BY 4.0)", text)
        sites = []
        for a in self.apps()["apps"]:                                             # (Home's own pages, /box/music/, have no site)
            site = boxos.shield_site(a.get("url")) if a.get("kind") == "web" else None
            if site and site not in sites:
                sites.append(site)
        offered = self.page_value("/box/home", "[...document.querySelectorAll('#shieldAllow [data-allow]')].map(b => b.dataset.allow).join(' ')")
        self.assertEqual(offered.split(), sites[:40])


# Settings → Sofa Shield before a box that answers as told: S is how Shield is, P what was asked, D how long an answer
# takes, ERR what goes wrong. (The page is the real one; only the answers of /box/api/shield are stood in for.)
STAND_IN = """(() => { const real = window.fetch.bind(window); window.P = []; window.D = 0; window.ERR = "";
window.S = { on: true, sites: 18963, day: new Date().toISOString().slice(0, 10), wanted: true, busy: false, allowed: ["one.example", "two.example"],
  apps: [{ name: "Netflix", site: "netflix.com" }, { name: "YouTube", site: "youtube.com" }], sources: [{ name: "AdAway", licence: "CC BY 3.0" }] };
window.fetch = async (u, o) => { if (!String(u).includes("/box/api/shield")) return real(u, o);
  if (o && o.body) { const b = JSON.parse(o.body); P.push(b); if (D) await new Promise(r => setTimeout(r, D));
    if (ERR) return new Response(JSON.stringify({ error: ERR }), { status: 400 });
    if ("on" in b) Object.assign(S, { wanted: b.on, on: false, busy: b.on, sites: 0 });
    if (b.allow) { S.allowed = [b.allow, ...S.allowed]; S.apps = S.apps.filter(a => a.site !== b.allow); }
    if (b.unallow) S.allowed = S.allowed.filter(x => x !== b.unallow); }
  return new Response(JSON.stringify(S), { status: 200 }); }; })()"""


class OnTheTV(unittest.TestCase):
    """Settings → Sofa Shield worked with the remote: what it says is so, and the remote keeps its place."""
    setUpClass = ui.OnTheScreen.__dict__["setUpClass"]
    tearDownClass = ui.OnTheScreen.__dict__["tearDownClass"]
    until, tv = ui.OnTheScreen.until, ui.OnTheScreen.tv
    ON = ("(e => e ? e.dataset.setTab ? 'the list' : e.dataset.shield ? 'the switch' : e.dataset.unallow || e.dataset.allow || e.id || e.textContent.trim() : '')"
          "(document.querySelector('.f'))")
    SAYS = "document.querySelector('#shieldState h3').textContent"

    def setUp(self):
        got = self.page.call("Page.addScriptToEvaluateOnNewDocument", {"source": STAND_IN})
        self.addCleanup(self.page.call, "Page.removeScriptToEvaluateOnNewDocument", got)
        self.open()

    def open(self):
        p = self.tv("#/settings/shield")
        self.until("!!document.querySelector('#shieldAllow')")
        p.press("Enter", 13)                                                  # from the list into the page
        self.assertEqual(p.value(self.ON), "the switch")

    def test_the_switch_says_what_is_so_and_keeps_the_remote(self):
        p = self.page
        self.assertEqual(p.value("document.querySelector('#shield').getAttribute('aria-label')"), "Sofa Shield is on: 18,963 sites kept out")
        p.value("D = 1200; 0")
        p.press("Enter", 13)
        self.assertEqual(p.value(self.SAYS), "Switching off…")
        p.press("Enter", 13)                                                  # (an impatient second press)
        self.until(self.SAYS + " === 'Off'")
        self.assertEqual(json.loads(p.value("JSON.stringify(P)")), [{"on": False}])
        self.assertEqual(p.value(self.ON), "the switch")                      # (it went to the list on the left)
        self.assertTrue(p.value("document.querySelector('#shield').hidden"))  # (the top bar went on saying 19k)
        p.value("D = 0; 0")
        p.press("Enter", 13)
        self.until(self.SAYS + " === 'Switching on…'")
        self.assertNotIn("is on", p.value("document.querySelector('#toast.on') ? document.querySelector('#toast').textContent : ''"))
        p.press("Enter", 13)                                                  # off again while its list is on its way: at once
        self.until(self.SAYS + " === 'Off'")
        p.press("Enter", 13)
        self.until(self.SAYS + " === 'Switching on…'")
        p.value("Object.assign(S, { on: true, busy: false, sites: 18963 }); 0")
        self.until(self.SAYS + " === 'On'")
        self.assertIn("Sofa Shield is on: 18,963 sites", p.value("document.querySelector('#toast').textContent"))
        self.assertFalse(p.value("document.querySelector('#shield').hidden"))
        self.assertEqual(p.value(self.ON), "the switch")

    def test_a_press_that_failed_shows_how_it_really_is(self):
        p = self.page
        p.value("ERR = 'no'; 0")
        p.press("Enter", 13)
        self.until("document.querySelector('#shieldState p').textContent.startsWith(\"That didn't work\")")
        self.assertEqual(p.value(self.SAYS), "On")
        self.assertEqual(p.value("document.querySelector('[data-shield]').getAttribute('aria-checked')"), "true")

    def test_typing_with_the_remote_outlives_the_page_looking_again(self):
        p = self.page
        p.press("Enter", 13)
        self.until(self.SAYS + " === 'Off'")
        p.press("Enter", 13)                                                  # switched on: the page looks again and again
        self.until(self.SAYS + " === 'Switching on…'")
        p.value("document.querySelector('#shieldSite').dataset.mark = 'same'; 0")
        for _ in range(3):                                                    # past the two sites, to Let through, and beside it
            p.press("ArrowDown", 40)
        p.press("ArrowLeft", 37)
        self.assertEqual(p.value(self.ON), "shieldSite")
        p.press("Enter", 13)                                                  # the TV's keyboard
        self.until("!!document.querySelector('.sheet .kb-target')")
        p.value("document.querySelector('#kbText').value = 'bank.example'; 0")
        time.sleep(3.5)                                                       # (two looks or more meanwhile)
        self.assertEqual(p.value("document.querySelector('#shieldSite').dataset.mark"), "same")
        p.value("document.querySelector('.sheet [data-kb=ok], .sheet [data-sheet=ok]').click(); 0")
        self.until("S.allowed[0] === 'bank.example'")

    def test_letting_through_and_keeping_out_keep_the_remote_in_the_card(self):
        p = self.page
        p.press("ArrowDown", 40)
        self.assertEqual(p.value(self.ON), "one.example")
        p.press("Enter", 13)
        self.until("S.allowed.length === 1")
        self.until(self.ON + " === 'two.example'")                            # the next one's
        p.press("Enter", 13)
        self.until("S.allowed.length === 0")
        self.until(self.ON + " === 'netflix.com'")                            # none left: the first app
        p.press("Enter", 13)
        self.until("S.allowed[0] === 'netflix.com'")
        self.until("document.querySelector('.f').dataset.unallow === 'netflix.com'")   # where it can be taken back

    def test_down_at_the_end_shows_the_rest_of_the_page(self):
        p = self.page
        for _ in range(7):
            p.press("ArrowDown", 40)
        self.assertEqual(p.value("location.hash"), "#/settings/shield")       # (it went to the list, and on to the other settings)
        self.assertEqual(p.value(self.ON), "Let through")
        self.until("scrollY + innerHeight >= document.documentElement.scrollHeight - 2")
        p.press("Escape", 27)
        self.assertEqual(p.value(self.ON), "the list")                        # Back goes there

    def test_a_wrong_name_is_said_by_the_field(self):
        p = self.page
        p.value("ERR = \"That isn't a site's name (like example.com).\"; document.querySelector('#shieldSite').value = 'nope';"
                " document.querySelector('[data-allow-typed]').click(); 0")
        self.until("document.querySelector('#shieldSaid').textContent.startsWith(\"That isn't\")")
        self.assertEqual(p.value("document.querySelector('#shieldSite').value"), "nope")
        self.assertEqual(p.value("document.querySelector('#shieldSite').getAttribute('aria-invalid')"), "true")
        gap = p.value("document.querySelector('#shieldSaid').getBoundingClientRect().top - document.querySelector('.add-site').getBoundingClientRect().bottom")
        self.assertTrue(0 <= gap < 40, gap)
        look = json.loads(p.value("(c => JSON.stringify([c.color, c.fontSize]))(getComputedStyle(document.querySelector('#shieldSaid')))"))
        self.assertGreaterEqual(ui.contrast(ui.colour(look[0]), (28, 28, 34)), 4.5)
        self.assertGreaterEqual(float(look[1][:-2]), 23)
        p.value("document.querySelector('#shieldSite').value = ' '; P.length = 0; document.querySelector('[data-allow-typed]').click(); 0")
        self.until("document.querySelector('#shieldSaid').textContent.startsWith('Type a site')")
        self.assertEqual(p.value("P.length"), 0)

    def test_the_switch_can_be_seen_when_it_is_off(self):
        css = ui.read("home", "home.css")
        self.assertIn("outline: .12rem solid var(--mist)", ui.rule(css, '.switch[aria-checked="false"]'))
        for theme in (":root", '[data-theme="terminal"]', '[data-theme="pirate"]', '[data-theme="sofa"]'):
            body = ui.rule(css, theme)
            mist, card = (ui.colour(re.search(r"%s:\s*(#[0-9A-Fa-f]{6})" % n, body).group(1)) for n in ("--mist", "--bg2"))
            self.assertGreaterEqual(ui.contrast(mist, card), 3, theme)

    def test_the_bar_on_a_page_that_was_open_already(self):
        p = self.page
        p.value("(f => { Element.prototype.attachShadow = function (o) { const r = f.call(this, { mode: 'open' }); return r; }; })(Element.prototype.attachShadow);"
                "window.__sofaBoxVars = { shield: true };" + ui.read("home", "inject.js") + "; 0")
        p.press("ContextMenu", 93)
        b = "document.querySelector('sofa-box-bar').shadowRoot.querySelector('button.shield')"
        self.until("!!document.querySelector('sofa-box-bar')")
        self.assertEqual(p.value(b + ".textContent"), "Shield on")
        p.value("window.__sofaBoxNow(null, { quiet: true, shield: false }); 0")
        self.assertEqual(p.value(b + ".textContent"), "Shield off")
        self.assertTrue(p.value(b + ".classList.contains('off')"))
        p.value("window.__sofaBoxNow(null, { quiet: true }); 0")              # (an answer that doesn't say leaves it)
        self.assertEqual(p.value(b + ".textContent"), "Shield off")


if __name__ == "__main__":
    unittest.main()
