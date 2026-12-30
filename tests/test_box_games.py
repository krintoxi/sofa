"""Games on a Sofa Box: the open-source games it installs from its list (only those packages, through its root
helper), opens over the home screen and ends with Home held; and the controller daemon's game mode (every
controller the same in each game: keys and a mouse by the buttons' places)."""
import base64
import importlib.util
import json
import math
import re
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)

BOX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deploy", "sofa-box")


def load(name, as_name):
    spec = importlib.util.spec_from_file_location(as_name, os.path.join(BOX, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pads = load("sofa-box-input", "sofa_box_input_games")
with open(os.path.join(BOX, "games", "games.json"), encoding="utf-8") as f:
    CATALOG = json.load(f)
CONTROLS = CATALOG["controls"]


def script(path, body):
    with open(path, "w") as f:
        f.write("#!/bin/sh\n" + body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class TheList(unittest.TestCase):
    def test_every_game_is_complete(self):
        for g in CATALOG["native"]:
            for k in ("id", "name", "about", "packages", "run", "controls", "mb", "pi"):
                self.assertIn(k, g, g["id"])
            self.assertTrue(g["controls"] == "pad" or g["controls"] in CONTROLS, g["id"])
            if g.get("icon"):
                self.assertTrue(os.path.isfile(os.path.join(BOX, "games", g["icon"])), g["icon"])
        for g in CATALOG["games"]:                                   # our own games: played with a controller first
            with open(os.path.join(BOX, "games", g["id"], "index.html"), encoding="utf-8") as f:
                page = f.read()
            self.assertTrue("../pad.js" in page or "getGamepads" in page, g["id"] + " doesn't read the controller itself")
        for name, c in CONTROLS.items():
            for action in c["buttons"].values():                      # every key a real one
                for part in action.split("+"):
                    self.assertRegex(part, r"^(KEY|BTN)_[A-Z0-9]+$|^WHEEL_(UP|DOWN)$", name)

    def test_the_shooters(self):
        """AssaultCube and Sauerbraten (Debian's, non-free: Raspberry Pi OS has it on): walk with the left stick,
        look with the right, fire with RT; drawn small enough for a Pi 3, through XWayland."""
        native = {g["id"]: g for g in CATALOG["native"]}
        for gid, height in (("assaultcube", 720), ("sauerbraten", 576)):
            g = native[gid]
            self.assertEqual((g["pi"], g["pi3_height"], g["setup"]), (3, height, gid))
            self.assertEqual(g["env"], {"SDL_VIDEODRIVER": "x11"})
            c = CONTROLS[g["controls"]]
            self.assertEqual((c["left"], c["right"]), ("wasd", "mouse"))
            self.assertEqual((c["buttons"]["south"], c["buttons"]["rt"], c["buttons"]["lt"]), ("KEY_SPACE", "BTN_LEFT", "BTN_RIGHT"))
            self.assertNotIn("KEY_E", c["buttons"].values())             # (E is their map editor)
        self.assertEqual(native["sauerbraten"]["packages"], ["sauerbraten"])
        self.assertEqual(native["assaultcube"]["data"], "../lib/games/assaultcube/packages")
        for g in CATALOG["native"]:
            for k in g.get("env") or {}:
                self.assertRegex(k, r"^SDL_[A-Z0-9_]+$", g["id"])
            if g.get("data"):
                self.assertFalse(os.path.isabs(g["data"]), g["id"])     # (beside the program)


    def test_the_games_in_the_home_screen(self):
        """Each one ("games") is a page of its own in games/<id>/, all in one file, needing nothing from the internet."""
        self.assertIn("gloamwell", [g["id"] for g in CATALOG["games"]])
        for g in CATALOG["games"]:
            for k in ("id", "name", "emoji", "color", "about"):
                self.assertIn(k, g, g["id"])
            self.assertRegex(g["id"], r"^[a-z0-9-]+$")
            page = os.path.join(BOX, "games", g["id"], "index.html")
            self.assertTrue(os.path.isfile(page), page)
            with open(page, encoding="utf-8") as f:
                html = f.read()
            self.assertNotRegex(html, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""", g["id"])
        with open(os.path.join(BOX, "games", "gloamwell", "index.html"), encoding="utf-8") as f:
            html = f.read()
        for online in ("fetch(", "XMLHttpRequest", "WebSocket", "<link", "@import"):
            self.assertNotIn(online, html)                             # Gloamwell plays offline
        self.assertEqual(re.findall(r"<script src=\"([^\"]+)\"", html), ["../pad.js", "../low3d.js", "../low2d.js"])   # (a touch screen's controls; the engine, for its letters, its light and what the computer is)
        self.assertIn("navigator.getGamepads", html)                   # with a controller,
        self.assertNotRegex(html, r"buttons\[16\]")                    # never Home, which is the box's


# pad.js in node: a fake navigator.getGamepads() holding the controllers, frames stepped by hand
PADS_JS = r"""
const fs = require("fs");
let now = 1000, rafq = [];
const def = (k, v) => Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true });
const pads = [null, null, null, null], on = {}, shook = [];
def("window", globalThis); def("navigator", { getGamepads: () => pads }); def("performance", { now: () => now });
def("location", { hash: "" }); def("document", { hidden: false, createElement: () => ({ getContext: () => null }) });
def("addEventListener", (t, f) => (on[t] = on[t] || []).push(f));
def("requestAnimationFrame", cb => rafq.push(cb));
for (const f of process.argv.slice(1)) eval(fs.readFileSync(f, "utf8"));
const frame = (ms) => { now += ms || 16; const q = rafq; rafq = []; for (const cb of q) cb(now); };
const frames = (n, ms) => { for (let i = 0; i < n; i++) frame(ms); };
const mk = (index, id, mapping) => ({ index, id, mapping: mapping == null ? "standard" : mapping, connected: true, axes: [0, 0, 0, 0],
  buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })),
  vibrationActuator: { playEffect: (k, o) => { shook.push(index + ":" + o.strongMagnitude); return Promise.resolve(); } } });
const XBOX = "Xbox Wireless Controller (STANDARD GAMEPAD Vendor: 045e Product: 0b13)", PS = "DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)";
const PRO = "Pro Controller (STANDARD GAMEPAD Vendor: 057e Product: 2009)", BITDO = "8BitDo Ultimate (STANDARD GAMEPAD Vendor: 2dc8 Product: 3106)";
const P = window.SofaPad, out = {}, log = [];
"""


def pads_in_node(test, script, *files):
    """PADS_JS, then the files (from games/), then the script; what it prints last, as JSON."""
    r = subprocess.run(["node", "-e", PADS_JS + script] + [os.path.join(BOX, "games", f) for f in files],
                       capture_output=True, text=True, timeout=60)
    test.assertEqual(r.returncode, 0, r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class ThePads(unittest.TestCase):
    """pad.js: every controller a player (numbered as they come, joining at any time), while the one-player calls
    follow whichever controller was used last, exactly as before; the box's echo keys still dropped."""

    def node(self, script, *files):
        return pads_in_node(self, script, *files)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_several_controllers(self):
        out = self.node(r"""
P.on((b, how, p) => log.push(b + " " + how + " " + (p ? p.n : "-")));
P.on("joined", p => log.push("joined " + p.n)); P.on("left", p => log.push("left " + p.n));
const two = P.player(2), mine = { 1: [], 2: [] };              // held before anyone joins: the same object for good
P.player(1).on(b => mine[1].push(b)); two.on(b => mine[2].push(b));
out.before = [P.connected(), P.players().length, two.connected(), two.held("a"), P.held("a"), P.kind(), P.label("a"), P.stick().x];
const xbox = mk(0, XBOX), ps = mk(1, PS);                       // two at once (a page's first press shows them all):
pads[0] = xbox; pads[1] = ps; ps.buttons[0].pressed = true;     // the one pressed is player 1
frame(); out.first = log.splice(0);
out.numbers = P.players().map(p => p.n + " " + p.kind());
out.two = [P.player(2) === two, two.kind(), P.kind(), P.label("a")];
ps.buttons[0].pressed = false; frame(); log.length = 0;
xbox.buttons[14].pressed = true; xbox.axes[2] = 0.9; frame();  // the one-player calls follow the one used last
out.follow = [P.kind(), P.label("a"), P.held("left"), P.button("left"), P.stick2().x > 0.8, P.player(1).held("left"), two.held("left"), two.button("left")];
xbox.axes[2] = 0; frames(36);                                    // held: repeats after 380 ms, then every 120
xbox.buttons[14].pressed = false; frame(); out.held = log.splice(0);
xbox.axes[0] = -0.3; frame();                                    // (a stick at -0.3: in use, but no direction yet)
out.small = [P.held("left"), P.stick().x < -0.15 && P.stick().x > -0.2]; xbox.axes[0] = 0; frame();
pads[2] = mk(2, PRO); pads[2].axes[0] = 0.3; frame();            // someone joins later: player 3; a stick resting off
two.on(() => {}); xbox.buttons[1].pressed = true; frame(); xbox.buttons[1].pressed = false;   // the middle doesn't take over
frames(10); out.third = [log.filter(x => x.startsWith("joined")), P.kind(), P.players().length];
pads[2].axes[0] = -0.9; frame(); out.pushed = [P.kind(), P.held("left")]; pads[2].axes[0] = 0; frame();
const odd = mk(3, "USB Gamepad (Vendor: 0079 Product: 0006)", ""); pads[3] = odd; frame();   // a plain USB pad (its D-pad
odd.axes[0] = 0.9; frame(); out.odd = [P.players().length, P.kind(), P.held("right")];      // often an axis): player 4
odd.axes[0] = 0; frame(); pads[3] = null; frame();
xbox.buttons[16].pressed = true; log.length = 0; frames(3); out.home = [log.length, P.held("a")];   // Home: never read
xbox.buttons[16].pressed = false;
P.player(3).rumble(1, 0.5, 50); out.shook = shook.slice();
ps.buttons[1].pressed = true; frame(); log.length = 0;            // player 1 holding B, then gone
pads[1] = null; pads[0] = null; frame(); out.gone = [log.splice(0), P.player(1).connected(), P.players().length, P.connected(), P.kind()];
pads[1] = mk(1, XBOX); frame();                                  // back: the same kind takes its own place first,
pads[0] = mk(0, BITDO); frame();                                 // anyone else the first place free
out.back = [log.splice(0), P.players().map(p => p.n + " " + p.kind()), P.player(2) === two];
out.mine = [mine[1].join(" "), mine[2].join(" ")];
console.log(JSON.stringify(out));
""", "pad.js")
        self.assertEqual(out["before"], [False, 0, False, False, False, None, "A", 0])
        self.assertEqual(out["first"], ["joined 1", "joined 2", "a press 1"])
        self.assertEqual(out["numbers"], ["1 playstation", "2 xbox"])
        self.assertEqual(out["two"], [True, "xbox", "playstation", "✕"])
        self.assertEqual(out["follow"], ["xbox", "A", True, True, True, False, True, True])
        self.assertEqual(out["held"], ["left press 2", "left repeat 2", "left repeat 2", "left release 2"])
        self.assertEqual(out["small"], [False, True])
        self.assertEqual(out["third"], [["joined 3"], "xbox", 3])
        self.assertEqual(out["pushed"], ["nintendo", True])
        self.assertEqual(out["odd"], [4, "other", True])
        self.assertEqual(out["home"], [0, False])
        self.assertEqual(out["shook"], ["2:1"])
        gone, back = out["gone"], out["back"]
        self.assertEqual(gone[0], ["b release 1", "left 1", "left 2"])
        self.assertEqual(gone[1:], [False, 4, True, "nintendo"])
        self.assertEqual(back[0], ["joined 2", "joined 1"])
        self.assertEqual(back[1], ["1 other", "2 xbox", "3 nintendo", "4 null"])   # (player 4's went away)
        self.assertTrue(back[2])
        self.assertEqual(out["mine"], ["a a b b", "left left left left b b"])   # each player's own

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_boxs_echo_keys(self):
        """The box turns every controller's presses into keys too: dropped while any controller is in use, a held
        direction included (the box repeats its arrows), and kept when none is (a remote's keys)."""
        out = self.node(r"""
const key = k => ({ key: k });
const a = mk(0, XBOX), b = mk(1, PS); pads[0] = a; frame(); pads[1] = b; frame();
on.gamepadconnected.forEach(f => f());
out.connected = [P.active(), P.echo(key("ArrowLeft")), P.echo(key("Enter")), P.echo(key("a"))];
frames(30, 100); out.idle = [P.active(), P.echo(key("ArrowLeft"))];
b.buttons[13].pressed = true; frames(30, 100);                   // player 2 holds down for 3 s
out.holding = [P.active(), P.player(2).active(), P.player(1).active(), P.echo(key("ArrowDown"))];
b.buttons[13].pressed = false; frames(30, 100); out.after = P.active();
console.log(JSON.stringify(out));
""", "pad.js")
        self.assertEqual(out["connected"], [True, True, True, False])
        self.assertEqual(out["idle"], [False, False])
        self.assertEqual(out["holding"], [True, True, False, True])
        self.assertFalse(out["after"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_engines_input_reads_each_player(self):
        """Low3D's Input: who pressed (the player's number, 0 for a key), joined and left, and input.player(n)."""
        out = self.node(r"""
const got = [], kd = k => on.keydown.forEach(f => f({ key: k, code: k, repeat: false, preventDefault() {} }));
const input = new Low3D.Input({ keys: { ArrowLeft: "left", Enter: "a", x: "x" }, on: (b, how, who) => got.push(b + " " + how + " " + who),
  joined: n => got.push("joined " + n), left: n => got.push("left " + n) });
const a = mk(0, XBOX), b = mk(1, PS); pads[0] = a; pads[1] = b; frame();
out.players = [input.players(), input.player(2) === P.player(2), input.player(2).kind(), input.player(7).connected()];
b.buttons[0].pressed = true; frame(); b.buttons[0].pressed = false; frame();
kd("x");                                                           // a key of its own: the keyboard's, player 0
a.buttons[14].pressed = true; frame(); kd("ArrowLeft");            // the box's echo of that press: dropped
frames(10); input.tick(now); a.buttons[14].pressed = false; frame();
out.held = [input.player(1).held("left"), input.player(2).held("left")];
frames(40, 100); kd("ArrowLeft"); frames(6); input.tick(now);     // a remote's arrow, no controller in use: kept
pads[1] = null; frame();
out.got = got;
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        self.assertEqual(out["players"], [[1, 2], True, "playstation", False])
        self.assertEqual(out["held"], [False, False])
        self.assertEqual(out["got"], ["joined 1", "joined 2", "a press 2", "a release 2", "x press 0", "left press 1", "left release 1",
                                      "left press 0", "left 2"])


class ALeftGame(unittest.TestCase):
    """A game nobody is looking at (another tab, a phone locked) is quiet: its sound stops with its loop."""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_engines_sound_stops_when_hidden(self):
        out = touch_in_node(self, r"""
const asked = [], part = () => ({ gain: {}, delayTime: {}, connect() {} });
class AC { constructor() { this.state = "running"; this.sampleRate = 8; this.destination = {}; AC.last = this; }
  createGain() { return part(); } createDelay() { return part(); } createBuffer() { return { getChannelData: () => [] }; }
  suspend() { asked.push("suspend"); this.state = "suspended"; return Promise.resolve(); }
  resume() { asked.push("resume"); if (AC.refuse) return Promise.reject(new Error("not allowed")); this.state = "running"; return Promise.resolve(); } }
def("AudioContext", AC);
const s = new Low3D.Synth(), turn = h => { document.hidden = h; on["doc:visibilitychange"].forEach(f => f()); };
s.start(); out.made = AC.last.state;
turn(true); out.hidden = AC.last.state; s.start(); out.pressedHidden = AC.last.state;   // (a press that reaches a hidden page wakes nothing)
turn(false); out.back = AC.last.state; s.start();                    // running: nothing more asked
out.asked = asked.splice(0);
AC.refuse = true; turn(true); turn(false); out.refused = AC.last.state;                 // a browser that wants a press first:
AC.refuse = false; s.start(); out.press = AC.last.state;             // the next press brings it back
AC.last.state = "interrupted"; s.start(); out.call = AC.last.state;  // (an iPhone after a call)
setTimeout(() => console.log(JSON.stringify(out)), 5);
""", "pad.js", "low3d.js")
        self.assertEqual([out[k] for k in ("made", "hidden", "pressedHidden", "back")], ["running", "suspended", "suspended", "running"])
        self.assertEqual(out["asked"], ["suspend", "resume"])
        self.assertEqual([out[k] for k in ("refused", "press", "call")], ["suspended", "running", "running"])

    def test_a_sound_of_a_games_own_does_too(self):
        """Every page that makes a sound context itself stops it when hidden (the rest have the engine's)."""
        own = []
        for g in CATALOG["games"]:
            with open(os.path.join(BOX, "games", g["id"], "index.html"), encoding="utf-8") as f:
                html = f.read()
            if "AudioContext" in html:
                own.append(g["id"])
                self.assertRegex(html, r'"visibilitychange".*document\.hidden \? AC\.suspend\(\) : AC\.resume\(\)', g["id"])
        self.assertEqual(sorted(own), ["gloamwell"])


# a phone or a tablet for pad.js's touch controls: the page's size, its media queries, saved settings, a tilt sensor,
# vibration, and fingers (pointer events) put down, moved and lifted by hand
TOUCH_JS = r"""
const media = { coarse: false }, stored = {}, buzzed = [], fulls = [];
const node = () => ({ style: {}, classList: { add() {}, remove() {}, toggle() {} }, setAttribute() {}, appendChild() {}, getContext: () => null, querySelector: () => null });
def("document", { hidden: false, createElement: node, head: node(), body: node(), querySelector: () => null, addEventListener: (t, f) => (on["doc:" + t] = on["doc:" + t] || []).push(f),
  documentElement: Object.assign(node(), { requestFullscreen: () => { fulls.push(1); return Promise.resolve(); } }) });
def("getComputedStyle", () => ({ paddingTop: "0px", paddingRight: "0px", paddingBottom: "21px", paddingLeft: "0px" }));
def("innerWidth", 844); def("innerHeight", 390); def("devicePixelRatio", 3);
def("matchMedia", q => ({ matches: q === "(pointer: coarse)" ? media.coarse : false }));
def("localStorage", { getItem: k => k in stored ? stored[k] : null, setItem: (k, v) => { stored[k] = String(v); }, removeItem: k => { delete stored[k]; } });
def("screen", { orientation: { angle: 90 } }); def("removeEventListener", (t, f) => { on[t] = (on[t] || []).filter(g => g !== f); });
def("DeviceOrientationEvent", function () {}); navigator.vibrate = ms => { buzzed.push(ms); return true; };
location.pathname = "/box/games/test/";
"""
TOUCH_HELP = r"""
const T = P.touch, canvas = { getBoundingClientRect: () => ({ left: 75, top: 0, width: 693, height: 390 }) };
const finger = (type, id, x, y, kind) => (on[type] || []).forEach(f => f({ type, pointerType: kind || "touch", pointerId: id, clientX: x, clientY: y, target: {} }));
const tap = (x, y, kind) => { finger("pointerdown", 99, x, y, kind); finger("pointerup", 99, x, y, kind); };
const key = k => (on.keydown || []).forEach(f => f({ key: k, code: k, repeat: false, preventDefault() {} }));
const tilt = (beta, gamma) => (on.deviceorientation || []).forEach(f => f({ beta, gamma }));
const painter = () => { const d = []; return { d, disc: () => d.push("o"), ring: () => d.push("O"), bar: () => d.push("|"), text: s => d.push(s) }; };
"""


def touch_in_node(test, script, *files, hash=""):
    """PADS_JS with TOUCH_JS (and the address's #hash) before the files, then TOUCH_HELP and the script."""
    js = PADS_JS.replace('def("location", { hash: "" });', 'def("location", { hash: %s });' % json.dumps(hash), 1)
    js = js.replace("for (const f of process.argv", TOUCH_JS + "for (const f of process.argv", 1) + TOUCH_HELP + script
    r = subprocess.run(["node", "-e", js] + [os.path.join(BOX, "games", f) for f in files], capture_output=True, text=True, timeout=60)
    test.assertEqual(r.returncode, 0, r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class TheTouchScreen(unittest.TestCase):
    """pad.js's touch controls (SofaPad.touch): on a phone or a tablet the game's own controls are drawn on its picture
    and read as one more player under the button names the games already read; hidden without a touch screen, and
    again when a controller or a key is used; tilt as a stick, off until asked; vibration for rumble; every game with a
    layout of its own and a home-screen app; still offline."""
    GAMES = os.path.join(BOX, "games")

    def node(self, script, *files):
        return touch_in_node(self, script, *(files or ("pad.js",)))

    def read(self, *path):
        with open(os.path.join(self.GAMES, *path), encoding="utf-8") as f:
            return f.read()

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_what_a_game_writes_on_a_button_stays(self):
        """Where the controls go is worked out once a second: a button a game has written on keeps its letter, word and
        colour, moves with the screen, and is made afresh only for another layout."""
        out = self.node(r"""
T.layout({ stick: "stick", buttons: [["a", "HIT"], ["x", "ROLL"]], pause: "start", sets: { ride: { buttons: [["a", "HOP"], ["x", "TURN"]] } } }); T.attach(canvas); tap(700, 60); frame(); T.frame(false);
const A = T.ctl.find(c => c.label === "A"), x0 = A.x, words = () => T.ctl.filter(c => !c.pause).map(c => [c.label, c.word, c.col]);
A.label = ""; A.word = "OPEN"; A.col = 7; A.own = 1; T.placedAt = -1e9; T.frame(false);
out.kept = [T.ctl.includes(A), A.label, A.word, A.col, A.own, A.x === x0];
const was = canvas.getBoundingClientRect; canvas.getBoundingClientRect = () => { const r = was.call(canvas); return { left: r.left, top: r.top, width: r.width - 100, height: r.height }; }; T.placedAt = -1e9; T.frame(false);
out.moved = [T.ctl.includes(A), A.x < x0, A.word]; canvas.getBoundingClientRect = was;
T.use("ride"); out.ride = words().map(w => w.slice(0, 2)); T.use(null); out.back = words().map(w => w.slice(0, 2));
console.log(JSON.stringify(out));
""")
        self.assertEqual(out, {"kept": [True, "", "OPEN", 7, 1, True], "moved": [True, True, "OPEN"], "ride": [["A", "HOP"], ["X", "TURN"]], "back": [["A", "HIT"], ["X", "ROLL"]]})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_touch_source_gives_the_button_names(self):
        out = self.node(r"""
P.on((b, how, p) => log.push(b + " " + how + " " + (p ? p.n : "-"))); P.on("joined", p => log.push("joined " + p.n));
T.layout({ stick: "stick", buttons: [["a", "JUMP"], ["x", "HIT"], ["b", "DASH"], ["rt", "RUN"]], tilt: "x" }); T.attach(canvas);
tap(700, 60); frame();                                               // the first touch: shown, and a player of its own
out.shown = [T.on, P.connected(), P.real(), P.players().map(p => p.n + " " + p.kind()), log.splice(0)];
T.frame(false);                                                      // (drawn this frame: the controls take fingers now)
const at = n => T.ctl.find(c => c.label === n);
out.words = T.ctl.map(c => c.pause ? "II" : c.label + " " + c.word);
for (const n of ["A", "X", "B", "RT"]) { const c = at(n); finger("pointerdown", 2, c.x, c.y); frame(); finger("pointerup", 2, c.x, c.y); frame(); }
out.buttons = log.splice(0);
const A = at("A"), X = at("X"); finger("pointerdown", 3, A.x, A.y); finger("pointermove", 3, X.x, X.y); frame();   // a thumb rolls on to X
out.rolled = [P.held("a"), P.held("x")]; finger("pointerup", 3, X.x, X.y); frame(); log.length = 0;
finger("pointerdown", 4, 150, 300); finger("pointermove", 4, 210, 300); frame();   // the stick: where the thumb lands, pushed right
out.stick = [Math.round(P.stick().x * 10) / 10, Math.round(P.stick().y * 10) / 10, P.held("right"), log.splice(0)];
finger("pointerdown", 5, at("A").x, at("A").y); frame(); out.both = [P.held("a"), P.held("right")];   // two thumbs at once
finger("pointerup", 4, 210, 300); finger("pointerup", 5, 0, 0); frame(); out.let = [P.stick().x, P.held("a")]; log.length = 0;
const pz = T.ctl.find(c => c.pause); finger("pointerdown", 6, pz.x, pz.y); frame(); finger("pointerup", 6, pz.x, pz.y); frame();
out.pause = log.splice(0);
out.labels = [P.kind(), P.label("a"), P.label("start"), P.label("rt")];
T.press("x"); frame(); out.menuButton = log.splice(0);               // a menu's own button (Kharrow's Salvage): x pressed a moment
P.rumble(0.8, 0.3, 120); P.rumble(0.05, 0.05, 120); out.buzz = buzzed.slice();   // rumble: a buzz (a faint one: none)
const taps = []; T.onTap(t => { taps.push(t.kind + " " + Math.round(t.x) + " " + Math.round(t.dx)); return true; });
tap(600, 120); finger("pointerdown", 7, 560, 100); finger("pointermove", 7, 640, 104); finger("pointerup", 7, 640, 104);
tap(300, 120);                                                       // off the controls: a tap and a swipe, for the game; on the
finger("pointerdown", 9, 300, 200); finger("pointermove", 9, 340, 200); finger("pointerup", 9, 340, 200);   // stick's half a tap
out.taps = taps;                                                     // is still one, a push isn't
const pt = painter(); T.draw(pt, 480, 270); out.drawn = pt.d.filter(x => x.length > 1 && x !== "II").concat(pt.d.filter(x => x === "o").length);
T.layout({ stick: "dpad", buttons: [["a", "CHOOSE"]] }); T.frame(false); log.length = 0;   // a D-pad: four ways, for grids
finger("pointerdown", 8, T.R.sx - 40, T.R.sy + 5); frame(); out.dpad = [P.held("left"), P.button("left"), P.held("down")];
finger("pointermove", 8, T.R.sx + 3, T.R.sy + 40); frame(); out.dpad2 = [P.button("left"), P.button("down")]; finger("pointerup", 8, 0, 0); frame();
out.dlog = log.splice(0).filter(x => !x.startsWith("joined"));
T.layout({ stick: "lr", buttons: [["a", "GO"]] }); T.frame(false); log.length = 0;   // steering only: ◀ and ▶ in the corners
const Lb = T.ctl.find(c => c.label === "◀"), Rb = T.ctl.find(c => c.label === "▶"), Ab = T.ctl.find(c => c.label === "A");
out.lr = [Lb.x < T.area.l + 60, Rb.x > T.area.r - 60, Lb.y === Rb.y, Ab.y < Rb.y - Rb.r - Ab.r, Math.abs(Ab.x - Rb.x) < Ab.r];
finger("pointerdown", 10, Lb.x, Lb.y); frame(); finger("pointerup", 10, Lb.x, Lb.y); frame();
finger("pointerdown", 11, Rb.x, Rb.y); frame(); finger("pointerup", 11, Rb.x, Rb.y); frame();
out.lrlog = log.splice(0).filter(x => !x.startsWith("joined"));
console.log(JSON.stringify(out));
""")
        self.assertEqual(out["shown"], [True, True, False, ["1 touch"], ["joined 1"]])
        self.assertEqual(out["words"], ["A JUMP", "X HIT", "B DASH", "RT RUN", "II"])
        self.assertEqual(out["buttons"], ["a press 1", "a release 1", "x press 1", "x release 1", "b press 1", "b release 1", "rt press 1", "rt release 1"])
        self.assertEqual(out["rolled"], [False, True])
        self.assertEqual(out["stick"][:3], [1, 0, True])
        self.assertEqual(out["stick"][3], ["right press 1"])
        self.assertEqual(out["both"], [True, True])
        self.assertEqual(out["let"], [0, False])
        self.assertEqual(out["pause"], ["start press 1", "start release 1"])
        self.assertEqual(out["labels"], ["touch", "A", "II", "RT"])
        self.assertEqual(out["menuButton"], ["x press 1"])
        self.assertEqual(len(out["buzz"]), 1)
        self.assertEqual(out["taps"], ["tap 600 0", "swipe 640 80", "tap 300 0"])
        self.assertEqual(out["drawn"], ["JUMP", "HIT", "DASH", "RT", "RUN", 7])   # discs: the stick and its knob, 4 buttons, pause
        self.assertEqual(out["dpad"], [True, True, False])
        self.assertEqual(out["dpad2"], [False, True])
        self.assertEqual(out["dlog"], ["left press 1", "down press 1", "left release 1", "down release 1"])   # (in a frame: pad.js's order)
        self.assertEqual(out["lr"], [True, True, True, True, True])     # ◀ and ▶ in the corners, A over ▶ (off a road down the middle)
        self.assertEqual(out["lrlog"], ["left press 1", "left release 1", "right press 1", "right release 1"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_touch_beside_a_controller(self):
        """Two play, one by touch and one on a controller (stay): what the controller presses takes neither the controls
        nor a finger's tap away; with one playing, a controller used hides them as ever."""
        out = self.node(r"""
let heard = 0; T.onTap(() => { heard++; return true; }); media.coarse = true; T.layout({ stick: "none", buttons: [["a", "GO"]] }); T.attach(canvas); tap(400, 200); frames(2); heard = 0;
const xbox = mk(0, XBOX); pads[0] = xbox; frame();
const press = () => { xbox.buttons[0].pressed = true; frame(); xbox.buttons[0].pressed = false; frame(); };
T.stay = true; for (let i = 0; i < 5; i++) { press(); key("ArrowLeft"); tap(300, 100); frame(); } out.stay = [T.on, heard];
T.stay = false; press(); out.alone = T.on;
console.log(JSON.stringify(out));
""")
        self.assertEqual(out, {"stay": [True, 5], "alone": False})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_where_the_buttons_sit(self):
        """A layout may stack its buttons in a column at the side (column) and say how far across the top the pause button
        is (pauseAt); one that says neither keeps the corner and the middle."""
        out = self.node(r"""
const at = (o, set) => { T.layout(Object.assign({ stick: "none", buttons: [["a", "GO"], ["x", "HIT"], ["y", "HOLD"]] }, o)); T.use(set || null); T.attach(canvas); tap(400, 200); frame(); T.frame(false); const c = T.ctl; const [a, x, y] = c.filter(k => !k.pause), p = c.find(k => k.pause); return { a, x, y, p, w: T.area.r - T.area.l, l: T.area.l, r: T.area.r }; };
media.coarse = true;
let q = at({}); out.corner = [q.x.x < q.a.x - 20, Math.abs(q.p.x - (q.l + q.r) / 2) < 0.01];
q = at({ sets: { two: { column: true, pauseAt: 0 } } }, "two"); out.column = [q.x.x === q.a.x && q.y.x === q.a.x, q.a.y - q.x.y >= q.a.r + q.x.r, q.x.y - q.y.y >= q.x.r * 2, q.p.x - q.p.r >= q.l, q.p.x < q.l + q.w / 4];
q = at({ pauseAt: 1 }); out.right = [q.p.x + q.p.r <= q.r, q.p.x > q.l + q.w * 0.75];
console.log(JSON.stringify(out));
""")
        self.assertEqual(out, {"corner": [True, True], "column": [True] * 5, "right": [True, True]})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_hidden_without_a_touch_screen(self):
        """No touch screen (the box, a computer): nothing shown, drawn, joined or asked for; a mouse is no touch. A
        controller or a key used hides the controls again, and the next touch brings them back."""
        out = self.node(r"""
T.layout({ stick: "stick", buttons: [["a", "GO"]] }); T.attach(canvas);
const pt = painter(); if (T.frame(false)) T.draw(pt, 480, 270);
tap(400, 200, "mouse"); frames(3);
out.none = [T.on, T.frame(false), pt.d.length, P.connected(), P.players().length, T.can(), fulls.length, Object.keys(stored).length];
media.coarse = true; T.layout({ stick: "stick", buttons: [["a", "GO"]] }); frame();   // a phone: shown from the start
out.phone = [T.on, T.frame(false), P.players().map(p => p.kind()), T.can()];
const xbox = mk(0, XBOX); pads[0] = xbox; frame(); out.padIdle = T.on;   // a controller there but not used: still shown
xbox.buttons[0].pressed = true; frame(); xbox.buttons[0].pressed = false; frame();   // used: the controls go
out.pad = [T.on, T.frame(false), P.kind(), P.connected(), P.real()];
tap(400, 200); out.back = [T.on, P.kind() === "touch" || P.kind() === "xbox"];
key("ArrowLeft"); out.key = [T.on, T.frame(false)];
pads[0] = null; frame(); out.keyed = [P.connected(), P.real()];       // only the touch player, hidden: no controller to name
console.log(JSON.stringify(out));
""")
        self.assertEqual(out["none"], [False, False, 0, False, 0, False, 0, 0])
        self.assertEqual(out["phone"], [True, True, ["touch"], True])
        self.assertTrue(out["padIdle"])
        self.assertEqual(out["pad"], [False, False, "xbox", True, True])
        self.assertTrue(out["back"][0])
        self.assertEqual(out["key"], [False, False])
        self.assertEqual(out["keyed"], [False, False])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_demo_and_a_page_with_no_layout_show_nothing(self):
        out = self.node(r"""
media.coarse = true; tap(400, 200); frame(); out.nolayout = [T.on, P.players().length];   // (the graphics check: no layout)
console.log(JSON.stringify(out));
""")
        self.assertEqual(out["nolayout"], [False, 0])
        out = touch_in_node(self, r"""
media.coarse = true; T.layout({ buttons: [["a", "GO"]] }); tap(400, 200); frame(); out.demo = [T.on, P.players().length];
console.log(JSON.stringify(out));
""", "pad.js", hash="#demo")
        self.assertEqual(out["demo"], [False, 0])                         # the games check: the game plays itself

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_tilt_is_a_stick_when_asked(self):
        out = self.node(r"""
(async () => {
media.coarse = true; T.layout({ stick: "stick", buttons: [["a", "GO"]], tilt: "x" }); T.attach(canvas); frame();
tilt(5, -60); frame(); out.off = [T.wanted(), T.tilting(), P.stick().x];   // off until asked
let ok = null; T.tilt(true).then(v => { ok = v; }); await 0; await 0;
for (let i = 0; i < 20; i++) tilt(5, -60); frame(); const level = P.stick().x;   // held on its side (90°), level
for (let i = 0; i < 25; i++) tilt(22, -60); frame(); const right = P.stick();     // its right side tipped down
for (let i = 0; i < 25; i++) tilt(-12, -60); frame(); const left = P.stick().x;
out.on = [ok, T.tilting(), Math.abs(level) < 0.2, right.x > 0.6, right.y, left < -0.4, stored["sofa:tilt:/box/games/test/"]];
T.frame(false); finger("pointerdown", 1, 150, 300); finger("pointermove", 1, 100, 300); frame();   // a thumb on the stick wins
out.thumb = P.stick().x < -0.6; finger("pointerup", 1, 100, 300);
T.tilt(false); for (let i = 0; i < 5; i++) tilt(22, -60); frame(); out.offAgain = [T.wanted(), P.stick().x, stored["sofa:tilt:/box/games/test/"]];
DeviceOrientationEvent.requestPermission = () => Promise.resolve("denied");      // (an iPhone that says no)
T.tilt(true).then(v => { ok = v; }); await 0; await 0; await 0; out.denied = [ok, T.wanted()];
T.layout({ stick: "dpad", buttons: [["a", "GO"]], tilt: false }); out.noTilt = T.can();
console.log(JSON.stringify(out)); })();
""")
        self.assertEqual(out["off"], [False, False, 0])
        self.assertEqual(out["on"], [True, True, True, True, 0, True, "1"])   # tilt "x": forward and back stay the buttons'
        self.assertTrue(out["thumb"])
        self.assertEqual(out["offAgain"], [False, 0, "0"])
        self.assertEqual(out["denied"], [False, False])
        self.assertFalse(out["noTilt"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_engines_draw_it_and_take_taps(self):
        """Low3D adds the controls to its UI list only on the frames they show and leaves the game's list as it was;
        its menus and Low2D's are worked by tapping; Low2D's own taps reach a game's tap() in the picture's pixels."""
        out = self.node(r"""
const L2 = window.Low2D, wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
media.coarse = true; T.layout({ stick: "stick", buttons: [["a", "GO"], ["b", "BACK"]], tilt: "xy" });
const ui = new Low3D.UI(); ui.begin(640, 360); ui.text("LAP 1/3", 4, 4, 2, 0xffffff); const n0 = ui.n;
T.attach(canvas); T.frame(false); T.draw(Low3D.touchPaint(ui), ui.w, ui.h);
out.ui = [n0, ui.n > n0 + 6];
// Low2D: a menu row tapped is chosen; an option's left side goes back a value; outside the panel: back
const cv = { width: 0, height: 0, style: {}, getContext: () => null, getBoundingClientRect: () => ({ left: 75, top: 0, width: 693, height: 390 }) };
const got = [];
const G = L2.game({ id: "touch-test", canvas: cv, update() {}, draw() {}, tap: (x, y) => { got.push("game " + Math.round(x) + " " + Math.round(y)); return true; } });
G.start(); await wait(40); frames(4, 1000 / 60);
const menu = new L2.Menu(G, { top: "title", screens: { title: { items: [{ t: "PLAY", act: "play" }, { t: "OPTIONS", act: "opts" }] },
  opts: { back: "title", items: L2.optionItems() } }, choose: it => got.push("choose " + it.act) });
G.menu = menu; menu.show("title"); menu.box = { x: 122, y: 100, w: 236, h: 70 }; menu.itemsY = 110; menu.lh = 17;
const px = (x, y) => ({ kind: "tap", x: 75 + x * 693 / 480, y: y * 390 / 270, dx: 0, dy: 0, target: {} });
G.tapped(px(200, 108 + 17 + 5));                                     // the second row
menu.show("opts"); out.tiltRow = menu.list.some(it => it.k === "tilt");
menu.box = { x: 122, y: 30, w: 236, h: 200 }; menu.itemsY = 40; menu.lh = 17; G.opts.music = 5;
G.tapped(px(300, 40 + 2)); out.down = G.opts.music; G.tapped(px(352, 40 + 2)); out.music = G.opts.music;   // the value's left half, then right
G.tapped(px(20, 20)); out.at = menu.at;                              // outside the panel: back
menu.hide(); G.tapped(px(240, 135));                                 // no menu: the game's own tap, in its pixels
out.got = got;
console.log(JSON.stringify(out)); })();
""", "pad.js", "low3d.js", "low2d.js")
        self.assertEqual(out["ui"][0], 6)                                  # (the game's six letters)
        self.assertTrue(out["ui"][1])
        self.assertTrue(out["tiltRow"])
        self.assertEqual((out["down"], out["music"]), (4, 5))
        self.assertEqual(out["at"], "title")
        self.assertEqual(out["got"], ["choose opts", "game 240 135"])

    MENU2D = r"""
const L2 = window.Low2D, wait = ms => new Promise(r => setTimeout(r, ms)), got = [];
// a picture that takes drawing and says nothing, over the phone's page: 693 x 390 of its pixels for 480 x 270
const g2 = new Proxy({}, { get: (o, k) => k in o ? o[k] : () => ({ addColorStop() {} }), set: (o, k, v) => { o[k] = v; return true; } });
document.createElement = () => Object.assign(node(), { width: 0, height: 0, getContext: () => g2 });
const cv = { width: 0, height: 0, style: {}, getContext: () => g2, getBoundingClientRect: () => ({ left: 75, top: 0, width: 693, height: 390 }) };
const G = L2.game({ id: "menu-test", canvas: cv, update() {}, draw() {}, tap: (x, y) => { got.push("game " + Math.round(x) + " " + Math.round(y)); return true; } });
const many = Array.from({ length: 12 }, (_, i) => ({ t: "BOARD " + (i + 1), act: "b" + i }));
const menu = new L2.Menu(G, { top: "title", screens: { title: { y: 108, items: [{ t: "PLAY", act: "play" }, { t: "OPTIONS", act: "opts" }, { t: "SHUT", act: "shut", off: true }] },
  options: { title: "OPTIONS", back: "title", items: L2.optionItems() }, boards: { title: "BOARDS", back: "title", items: many } }, choose: it => got.push("choose " + it.act) });
const page = (x, y) => [75 + x * 693 / 480, y * 390 / 270], css = G => G.scale / devicePixelRatio;
const mouse = (type, x, y, more) => { const [X, Y] = page(x, y); (on[type] || []).forEach(f => f(Object.assign({ type, pointerType: "mouse", pointerId: 1, button: 0, clientX: X, clientY: Y, movementX: 1, movementY: 0, target: {} }, more))); };
const click = (x, y) => { mouse("pointerdown", x, y); mouse("pointerup", x, y); };
const see = name => { menu.show(name); menu.render(); return { lh: menu.lh, row: menu.lh * css(G), top: menu.box.y, foot: menu.box.y + menu.box.h, back: menu.backAt && menu.backAt.h * css(G) }; };
"""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_menu_on_a_phone_has_rows_for_a_finger(self):
        """Low2D's menus on a touch screen: rows 44 of the page's pixels high where the picture has room for them, never
        less than they were, Back as high; the panel stays on the picture, and without a touch screen nothing moves."""
        out = self.node(self.MENU2D + r"""
(async () => {
T.layout({ stick: "stick", buttons: [["a", "GO"]], tilt: false });
G.start(); G.menu = menu; await wait(40); frames(4, 1000 / 60);
out.tv = see("options").lh;
T.show(); out.title = see("title"); out.options = see("options"); out.boards = see("boards");
const b = menu.box; click(b.x + 20, menu.itemsY + menu.lh * 2 + 4); click(b.x + b.w - 20, menu.itemsY + menu.lh * 5 + 4); out.got = got;
console.log(JSON.stringify(out)); })();
""", "pad.js", "low3d.js", "low2d.js")
        self.assertEqual(out["tv"], 12)
        self.assertGreaterEqual(out["title"]["row"], 43)
        self.assertGreaterEqual(out["title"]["top"], 100)                  # (under the game's name still)
        self.assertGreaterEqual(out["options"]["row"], 43)
        self.assertGreaterEqual(out["options"]["back"], 43)
        self.assertGreaterEqual(out["boards"]["row"], 43)                   # (twelve: two columns of six)
        self.assertEqual(out["got"], ["choose b2", "choose b11"])
        for k in ("title", "options", "boards"):
            self.assertGreaterEqual(out[k]["top"], 4, k)
            self.assertLessEqual(out[k]["foot"], 266, k)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_mouse_works_the_menus_and_the_game(self):
        """A computer's mouse: moved over a menu's rows it chooses, a click is a tap (on a row, on Back, on the game),
        a click isn't one when it was dragged, and a finger isn't taken for a mouse."""
        out = self.node(self.MENU2D + r"""
(async () => {
T.layout({ stick: "stick", buttons: [["a", "GO"]], tilt: false });
G.start(); G.menu = menu; await wait(40); frames(4, 1000 / 60); see("title");
const row = k => menu.itemsY + menu.lh * k + 4;
mouse("pointermove", 240, row(1)); out.over = [menu.i, cv.style.cursor];
mouse("pointermove", 240, row(0), { movementX: 0 }); out.still = menu.i;       // (a list made again under a still mouse)
mouse("pointermove", 240, row(2)); out.off = cv.style.cursor;
mouse("pointermove", 20, 20); out.away = cv.style.cursor;
click(240, row(1)); mouse("pointerdown", 240, row(0)); mouse("pointerup", 300, row(0));   // (dragged off: nothing)
mouse("pointerdown", 240, row(0), { button: 2 }); mouse("pointerup", 240, row(0), { button: 2 });
see("options"); click(menu.backAt.x + 4, menu.backAt.y + 4); out.back = menu.at; out.touch = T.on;
menu.hide(); click(100, 50); mouse("pointermove", 100, 50); out.play = cv.style.cursor; out.got = got;
console.log(JSON.stringify(out)); })();
""", "pad.js", "low3d.js", "low2d.js")
        self.assertEqual(out["over"], [1, "pointer"])
        self.assertEqual(out["still"], 1)
        self.assertEqual((out["off"], out["away"], out["play"]), ("default", "default", ""))
        self.assertEqual(out["got"], ["choose opts", "game 100 50"])
        self.assertEqual((out["back"], out["touch"]), ("title", False))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_less_motion_starts_with_the_shake_off(self):
        """A device set to reduce motion: a new save has the screen's shake off, a choice already made is kept; and every
        game that shakes the picture asks the device."""
        ask = 'stored["had"] = JSON.stringify({ opts: { shake: 1 } }); const L2 = window.Low2D, S = id => new L2.Store(id, () => ({ opts: { shake: 2 } })).data.opts.shake;' \
              ' out.new = S("new"); out.had = S("had"); console.log(JSON.stringify(out));'
        self.assertEqual(self.node(ask, "pad.js", "low3d.js", "low2d.js"), {"new": 2, "had": 1})
        with mock.patch.dict(globals(), TOUCH_JS=TOUCH_JS.replace(": false }));", ": /reduced-motion/.test(q) }));")):
            self.assertEqual(self.node(ask, "pad.js", "low3d.js", "low2d.js"), {"new": 0, "had": 1})
        for g in CATALOG["games"]:
            html = self.read(g["id"], "index.html")
            if g["id"] != "wyrd" and re.search(r"\bshake\b", html) and "low2d.js" not in html:
                self.assertTrue("prefers-reduced-motion: reduce" in html, g["id"])

    def layouts(self):
        """Each page on the box's list: the layout it gives SofaPad.touch.layout(), read by running that block in node."""
        found = {}
        for g in CATALOG["games"]:
            html = self.read(g["id"], "index.html")
            m = re.search(r"<script>/\* touch:[^\n]*\*/\n(SofaPad\.touch\.layout\(\{.*?\}\);)\n</script>", html, re.S)
            self.assertIsNotNone(m, g["id"] + ": no touch layout")
            found[g["id"]] = (html, m)
        return found

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_every_game_declares_a_layout(self):
        found = self.layouts()
        js = "const out = {}; let at; const SofaPad = { touch: { layout: L => { out[at] = L; } } };\n" + "".join(
            "at = %s; %s\n" % (json.dumps(gid), m.group(1)) for gid, (html, m) in found.items()) + "console.log(JSON.stringify(out));"
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        L = json.loads(r.stdout)
        names = {"a", "b", "x", "y", "lb", "rb", "lt", "rt", "select", "start"}
        for gid, lay in L.items():
            html, m = found[gid]
            self.assertIn(lay.get("stick", "stick"), ("stick", "dpad", "lr", "none"), gid)
            self.assertIn(lay.get("tilt", "xy"), ("x", "xy", False), gid)
            if lay.get("none"):
                continue
            buttons = lay["buttons"] + lay.get("top", [])
            self.assertTrue(buttons, gid)
            self.assertLessEqual(len(lay["buttons"]), 8, gid)          # (the corner, a ring of four, three more)
            for b, word in buttons:
                self.assertIn(b, names, gid)
                self.assertTrue(word and word == word.upper() and len(word) <= 8, (gid, word))
                if b not in ("start", "select"):                         # the game reads each button it shows
                    self.assertTrue(re.search(r"""["']%s["']""" % b, html.replace(m.group(1), "")) or gid == "gloamwell", (gid, b))
            self.assertLess(html.index('src="../pad.js"'), m.start(), gid)   # after pad.js, before the game's own script
        self.assertEqual(L["pair-up"].get("none"), True)                  # cards are tapped
        self.assertEqual(L["rune-tactics"]["stick"], "none")                # its tiles are tapped: a D-pad would cover them
        self.assertIn("tap: (x, y) => tapAt(x, y)", found["rune-tactics"][0])          # a tile tapped
        self.assertIn("swipe: (dx, dy) => swipeBy(dx, dy)", found["cosmic-cascade"][0])  # a gem swiped
        self.assertEqual(L["cosmic-cascade"]["sets"]["versus"]["stick"], "none")   # two boards: a D-pad would cover your own
        self.assertTrue(L["void-drifter"]["look"] and L["ironmaw"]["look"])  # aiming with the right thumb
        if "wyrd" in L:                                                   # (once Kharrow is on the list)
            self.assertEqual([b for b, w in L["wyrd"]["buttons"]][:1], ["a"])

    def test_screens_safe_areas_and_the_home_screen(self):
        """Every game: the screen's safe areas reported to it (viewport-fit=cover), and an app for the home screen
        (its manifest and icons, made by tools/game-apps.py from games.json and up to date), all from its own folder."""
        for g in CATALOG["games"]:
            html = self.read(g["id"], "index.html")
            self.assertIn('content="width=device-width, initial-scale=1, viewport-fit=cover"', html, g["id"])
            man = json.loads(self.read(g["id"], "app.webmanifest"))
            self.assertEqual((man["name"], man["start_url"], man["display"]), (g["name"], "./", "fullscreen"), g["id"])
            for icon in man["icons"]:
                self.assertNotRegex(icon["src"], r"[:/]", g["id"])       # its own folder: offline, and the same in the arcade
                with open(os.path.join(self.GAMES, g["id"], icon["src"]), "rb") as f:
                    self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(BOX), "..", "tools", "game-apps.py"), "--check"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pad = self.read("pad.js")                                          # pad.js: offline, and asks only from a tap
        self.assertNotRegex(pad, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
        for online in ("fetch(", "XMLHttpRequest", "WebSocket", "importScripts", "@import", "<link", "sendBeacon"):
            self.assertNotIn(online, pad)
        self.assertNotRegex(pad, r"buttons\[16\]")                        # Home is still the box's
        self.assertIn('href: "app.webmanifest"', pad)
        with open(os.path.join(BOX, "sofa-box-agent.py"), encoding="utf-8") as f:   # the box serves it as one
            self.assertIn('".webmanifest": "application/manifest+json"', f.read())


class TheLoopAndWhatIsKept(unittest.TestCase):
    """Two things found reading 1.1.64's engine, after it was merged: a game ran slow or fast on a screen that isn't
    60 Hz, and a rung kept for a box under an older version's ladder was read back on the new one."""
    GAMES = os.path.join(BOX, "games")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_game_runs_at_real_time_on_any_screen(self):
        """The loop's steps were rounded to the frame when a frame was within a fifth of a step of a whole number, and
        what was left over was dropped: 83% of real time at 50 Hz, 120% at 72, 125% at 75. Such a frame's time is
        carried now, never dropped; a 60 Hz screen still gets one step every frame, however its clock wobbles. (A screen
        that's nearly 60 Hz runs on its own beat, within 1.5% of real time: the next test.)"""
        out = pads_in_node(self, r"""
const L = window.Low3D, DT = 1 / 60;
const run = (hz, frames, wobble) => { let acc = 0, n = 0, t = 0, odd = 0; for (let i = 0; i < frames; i++) { const dt = 1 / hz + (wobble ? (i & 1 ? wobble : -wobble) : 0); t += dt; const S = L.wholeSteps(acc, dt, DT, 6); acc = S[1]; n += S[0]; if (S[0] !== 1) odd++; } return [Math.round(n * DT / t * 1000) / 10, odd]; };
out.speed = {}; for (const hz of [50, 59.94, 60, 72, 75, 90, 100, 120, 144]) out.speed[hz] = run(hz, 600)[0];
out.steady = run(60, 600, 0.002)[1];                                  // 60 Hz, each frame 2 ms early or late: one step every frame
out.pause = Array.from(L.wholeSteps(0, 0.25, DT, 6));                 // a long pause isn't caught up on
out.carried = L.wholeSteps(0, 0.02, DT, 6)[1] > 0;                    // (50 Hz: a fifth of a step over, kept for the next frame)
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        for hz, pct in out["speed"].items():
            self.assertTrue(99.5 <= pct <= 100.5, "%s Hz: %s%% of real time" % (hz, pct))
        self.assertEqual(out["steady"], 0)
        self.assertEqual(out["pause"], [6, 0])
        self.assertTrue(out["carried"])
        with open(os.path.join(self.GAMES, "low3d.js"), encoding="utf-8") as f:
            l3 = f.read()
        with open(os.path.join(self.GAMES, "low2d.js"), encoding="utf-8") as f:
            l2 = f.read()
        self.assertIn("const S = wholeSteps(acc, dt, E.DT, 6); acc = S[1];", l3)   # the 3D engine's loop uses it,
        self.assertNotIn("acc = 0.0005", l3)                              # (and no longer drops what's left over)
        self.assertIn("const S = L3.wholeSteps(acc, dt, G.DT, 4); acc = S[1];", l2)   # and the 2D engine's
        # the 2D engine's own loop, frame by frame, on screens of 50, 60, 65, 72 and 75 Hz: ten seconds is 600 steps
        steps = pads_in_node(self, L2_JS + r"""(async () => {
location.hash = "#tier=light&pace=60";
for (const hz of [50, 60, 65, 72, 75]) {
  let ups = 0; const G = L2.game({ id: "hz" + hz, canvas: canvas(), update() { ups++; }, draw() {} });
  G.start(); await wait(40); frames(8, 1000 / hz); ups = 0; frames(hz * 10, 1000 / hz); out[hz] = ups;
}
console.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(1); });""", "pad.js", "low3d.js", "low2d.js")
        for hz, n in steps.items():
            self.assertTrue(598 <= n <= 602, "%s Hz: %s steps in ten seconds" % (hz, n))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_screen_thats_nearly_60_hz_gets_the_same_steps_every_frame(self):
        """1.1.68 carried all of a frame's time, which is right to the second and, on a screen a little off 60 Hz (59.94
        on a TV, 59.79 on a 1366 x 768 panel, 60.02, 60.32), takes two steps in one frame or none every few seconds: a
        skip, where the loop before it was even. A frame whose own length is a whole number of steps to within 1.5%
        takes exactly that many now, so such a screen runs on its own beat; the rest still run at real time. Ten
        minutes at each rate, the page's clock rounded down to a tenth of a millisecond as the browser hands it over.
        And a clock that wobbles: a frame on the beat lets go, a little at a time, of what the frames off it left
        carried (left alone it wandered until a frame took two steps or none: on a 60.000 Hz screen too, with the
        frame's time off by a tenth of a millisecond, where 1.1.68 was even)."""
        out = pads_in_node(self, r"""
const L = window.Low3D, DT = 1 / 60;
const run = (hz, every) => {                                          // every: one frame in so many drawn (a 30 a second rung: 2)
  let acc = 0, n = 0, last = 0; const seen = {}, total = Math.round(600 * hz / every);
  for (let i = 1; i <= total; i++) { const at = Math.floor(i * every * 10000 / hz) / 10000, S = L.wholeSteps(acc, at - last, DT, 6); last = at; acc = S[1]; n += S[0]; seen[S[0]] = (seen[S[0]] || 0) + 1; }
  return { pct: Math.round(n * DT / last * 10000) / 100, steps: Object.keys(seen).map(Number).sort() };
};
out.near = {}; for (const hz of [59.79, 59.89, 59.94, 59.95, 60, 60.02, 60.317]) out.near[hz] = [run(hz, 1), run(hz, 2)];
out.far = {}; for (const hz of [50, 65, 72, 75, 144]) out.far[hz] = run(hz, 1); for (const hz of [90, 100]) out.far[hz] = run(hz, 2);
out.dropped = Array.from(L.wholeSteps(0.004, 2 / 59.94, DT, 6));      // a frame missed on a 59.94 Hz screen: two steps, and a twentieth of a step of what was carried let go
out.let = [L.wholeSteps(0.0005, DT, DT, 6)[1], L.wholeSteps(-0.0005, DT, DT, 6)[1], L.wholeSteps(-0.004, DT, DT, 6)[1]];
// clocks that wobble (the same numbers every run): steps a frame over ten minutes, after the first two seconds
let seed = 1; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }, norm = () => Math.sqrt(-2 * Math.log(rnd() || 1e-9)) * Math.cos(6.283185307 * rnd());
const wobble = (hz, every, tick, err, s) => {
  seed = s; let acc = 0, n = 0, uneven = 0, last = 0; const usual = Math.round(every * 60 / hz), total = Math.round(600 * hz / every);
  for (let i = 1; i <= total; i++) { const at = Math.floor((i * every / hz + err()) / tick + 1e-9) * tick, S = L.wholeSteps(acc, Math.max(0, at - last), DT, 6); last = at; acc = S[1]; n += S[0]; if (i > 120 && S[0] !== usual) uneven++; }
  return [uneven, Math.round(n * DT / last * 10000) / 100];
};
const off = sd => () => norm() * sd / 1000, late = mean => () => -Math.log(rnd() || 1e-9) * mean / 1000;
out.wobble = {};
for (const sd of [0.05, 0.1, 0.2, 0.5]) out.wobble["60 Hz, off by " + sd + " ms"] = [1, 2, 3].map(s => wobble(60, 1, 0.0001, off(sd), s * 7919));
out.wobble["60 Hz, late by 0.5 ms"] = [1, 2, 3].map(s => wobble(60, 1, 0.0001, late(0.5), s * 7919));
out.wobble["60 Hz, a clock in whole milliseconds, every other frame"] = [wobble(60, 2, 0.001, () => 0, 1)];
out.wobble["59.94 Hz, off by 0.5 ms"] = [1, 2, 3].map(s => wobble(59.94, 1, 0.0001, off(0.5), s * 7919));
out.wobble["120 Hz, every other frame, off by 0.5 ms"] = [1, 2, 3].map(s => wobble(120, 2, 0.0001, off(0.5), s * 7919));
out.pause = Array.from(L.wholeSteps(0, 0.25, DT, 6)); out.exactPause = Array.from(L.wholeSteps(0.003, 0.1, DT, 6));   // (six steps' worth, the most: not on the beat, and not caught up on)
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        for hz, (each, other) in out["near"].items():
            self.assertEqual(each["steps"], [1], "%s Hz: every frame one step" % hz)
            self.assertEqual(other["steps"], [2], "%s Hz, every other frame drawn: two steps each" % hz)
            self.assertTrue(98.5 <= each["pct"] <= 101.5 and each["pct"] == other["pct"], "%s Hz: %s%% of real time" % (hz, each["pct"]))
        self.assertEqual(out["near"]["59.94"][0]["pct"], 99.9)            # (on its own beat: a tenth of a percent slow, as before 1.1.68)
        for hz, r in out["far"].items():
            self.assertTrue(99.8 <= r["pct"] <= 100.2, "%s Hz: %s%% of real time" % (hz, r["pct"]))
        self.assertEqual(out["far"]["50"]["steps"], [1, 2])               # (50 Hz: one, one, one, one, two: as it must be)
        self.assertEqual(out["dropped"][0], 2)
        self.assertAlmostEqual(out["dropped"][1], 0.004 - 1 / 60 / 20, places=9)
        self.assertEqual(out["let"][:2], [0, 0])                          # (under a twentieth of a step: gone)
        self.assertAlmostEqual(out["let"][2], -0.004 + 1 / 60 / 20, places=9)
        for name, runs in out["wobble"].items():
            for uneven, pct in runs:
                self.assertEqual(uneven, 0, "%s: %s uneven frames in ten minutes" % (name, uneven))
                self.assertTrue(99.85 <= pct <= 100.15, "%s: %s%% of real time" % (name, pct))
        self.assertEqual((out["pause"], out["exactPause"]), ([6, 0], [6, 0]))
        # the 2D engine's own loop on a 59.94 Hz screen with that clock: a step every frame for a minute
        even = pads_in_node(self, L2_JS + r"""(async () => {
location.hash = "#tier=light&pace=60";
let ups = 0; const G = L2.game({ id: "ntsc", canvas: canvas(), update() { ups++; }, draw() {} });
G.start(); await wait(40); frames(8, 1000 / 60);
let at = 0, odd = 0; for (let i = 1; i <= 3600; i++) { const t = Math.floor(i * 10000 / 59.94) / 10; ups = 0; frame(t - at); at = t; if (ups !== 1) odd++; }
out.odd = odd;
console.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(1); });""", "pad.js", "low3d.js", "low2d.js")
        self.assertEqual(even["odd"], 0)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_rung_kept_on_another_ladder_is_not_used(self):
        """What a game keeps for a box ("<id>:tune": the rung its governor settled on, and how high it may go) is a
        number on the ladder as it was. 1.1.64 and 1.1.66 changed both ladders, so a box that had played before came
        back on the wrong rung with the wrong top (a Pi 3 with rung 1, top 3 kept: 360 lines at 30, never over 270 at
        60). What's kept says which ladder now, and is used on no other; the box's test result is still used."""
        out = pads_in_node(self, r"""
const store = {}; def("localStorage", { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } });
def("ImageData", class { constructor(w, h) { this.data = new Uint8ClampedArray(w * h * 4); } });
def("devicePixelRatio", 2); def("innerWidth", 960); def("innerHeight", 540);
const gl = new Proxy({}, { get: (t, k) => typeof k === "string" && /^[A-Z][A-Z0-9_]+$/.test(k) ? 1 : () => 1 });   // (a GPU that says yes to everything)
const cv = () => ({ classList: { toggle() {}, add() {}, remove() {} }, addEventListener() {}, style: {}, width: 0, height: 0,
  getContext: kind => kind === "webgl" ? gl : { putImageData() {}, drawImage() {} } });
document.createElement = () => cv();
const view = { style: { setProperty() {} } }, L = window.Low3D;
const pi3 = { key: "pi3|VC4|156|4|1", family: "pi3", cores: 4, webgl1: true, software: false, renderer: "VC4 V3D 2.1" }, bench = { cpu: 95, draws: 32, fill: 2, hz: 60, ms: 2000 };
const open = (id, kind) => {                                         // a game opened on that box, as start() leaves it before the first frame
  const E = L.game({ id, kind, view, gl: cv(), flat: cv(), update() {}, draw() {}, resized() {} });
  E.probe = pi3; E.bench = bench; E.plan = kind === "ray" ? L.planRay(pi3, bench) : L.plan(pi3, bench); E.renderer(true);
  return E;
};
const at = E => [E.mode, E.gov.rung, E.gov.top];
out.fresh = [at(open("a", null)), at(open("b", "ray"))];              // nothing kept: where a Pi 3 starts
// kept by 1.1.63 and before (main's ladders then: a Pi 3 on 3D rung 1 of at most 3; drawn by the processor, rung 2 of at most 3)
store["tw:tune"] = JSON.stringify({ key: pi3.key, bench, mode: "gl", rung: 1, top: 3 });
store["im:tune"] = JSON.stringify({ key: pi3.key, bench, mode: "ray", rung: 2, top: 3 });
out.old = [at(open("tw", null)), at(open("im", "ray"))];
// kept by this version, on these ladders: used
const E = open("new", null); E.gov.set(3, "late 20%"); out.kept = JSON.parse(store["new:tune"]);
out.again = at(open("new", null));
out.sig = [L.ladderSig(L.LADDER.gl).split(" ").length, L.ladderSig(L.LADDER.ray).split(" ")[4]];
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        self.assertEqual(out["fresh"], [["gl", 4, 5], ["ray", 4, 6]])
        self.assertEqual(out["old"], out["fresh"])                        # an older version's rungs: not these ladders'
        self.assertEqual((out["kept"]["rung"], out["kept"]["mode"]), (3, "gl"))
        self.assertIn("360@60", out["kept"]["lad"])                       # what's kept says which ladder it's on
        self.assertEqual(out["again"], ["gl", 3, 5])                      # and on that ladder it's used
        self.assertEqual(out["sig"], [9, "135@60"])
        with open(os.path.join(self.GAMES, "low2d.js"), encoding="utf-8") as f:
            l2 = f.read()
        self.assertIn('tune.ladder === look + "/" + pace && tune.sig === sig() && tune.rung != null', l2)   # the 2D engine's too


class EvenFrames(unittest.TestCase):
    """Frames that stay on the screen the same time look smooth: one refresh each at 60 a second on a 60 Hz screen, two
    at 30, three at 40 on a 120 Hz one. The governor draws a frame when the whole number of refreshes nearest the
    rung's interval has passed, learning the refresh from every one; a rung at 40 is offered only where 40 is even."""
    GAMES = os.path.join(BOX, "games")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_frames_are_the_same_number_of_refreshes_apart(self):
        """A minute at each screen rate and each rung's rate, the refresh times off by up to 0.3 ms and rounded down
        to a tenth of a millisecond as a browser hands them over; the governor told the screen is 60 Hz whatever it
        is, so it has to learn. (1.1.70 drew when the interval less 4 ms had passed: 144 Hz at 40 and every rate at
        240 Hz went three refreshes, four, three.)"""
        out = pads_in_node(self, r"""
const L = window.Low3D;
let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
out.per = {};
for (const hz of [50, 59.94, 60, 75, 120, 144, 240]) for (const fps of [60, 40, 30]) {
  const g = new L.Governor([{ fps }], 0, 0); g.lock = true;
  const per = {}; let last = -1;
  for (let i = 0; i < hz * 60; i++) {
    const t = Math.floor((1000 + i * 1000 / hz + (rnd() - 0.5) * 0.6) * 10) / 10;
    if (g.tick(t)) { if (last >= 0 && i > hz * 2) per[i - last] = (per[i - last] || 0) + 1; last = i; }
  }
  out.per[hz + "@" + fps] = Object.keys(per).map(Number);
}
// a governor too busy for its rate, on a 120 Hz screen: 60, then 40, then 30 (a frame's work keeps the next refreshes waiting)
const lad = L.withForty(L.LADDER.gl, 120), g = new L.Governor(lad, 3, lad.length - 1), ref = 1000 / 120; g.ref = ref;
let t = 1000; const busy = r => lad[g.rung].fps === 60 ? 26 : 40;
for (let n = 0; n < 4000 && g.rung > 1; n++) { if (g.tick(t)) { const w = busy(); g.work(w); t += Math.max(1, Math.ceil(w / ref)) * ref; } else t += ref; }
out.path = g.log.map(l => l.match(/(\d)→(\d)/).slice(1).join(">")); out.fps = lad.map(r => r.fps);
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        want = {"50@60": 1, "50@40": 2, "50@30": 2, "59.94@60": 1, "59.94@30": 2, "60@60": 1, "60@30": 2, "75@60": 1, "75@40": 2, "75@30": 3,
                "120@60": 2, "120@40": 3, "120@30": 4, "144@60": 2, "144@40": 4, "144@30": 5, "240@60": 4, "240@40": 6, "240@30": 8}
        for k, n in want.items():
            self.assertEqual(out["per"][k], [n], "%s Hz: every frame %d refreshes apart" % (k, n))
        self.assertEqual(out["fps"][:4], [30, 30, 40, 60])
        self.assertEqual(out["path"], ["3>2", "2>1"])                     # too busy at 60: 40; too busy at 40: 30

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_rung_at_40_only_where_it_is_even(self):
        """On a 60 Hz screen 40 a second can't be even (one refresh, then two), so no ladder there has it, and what a box
        kept for its rungs stays good; on a screen that's a multiple of 40 each ladder gets one, between its 30s and
        60s, and a box starts on the same picture as before."""
        out = pads_in_node(self, r"""
const L = window.Low3D;
out.on = {}; for (const hz of [50, 60, 72, 75, 80, 90, 100, 119, 120, 144, 160, 165, 240]) out.on[hz] = L.fortyOn(hz);
const at = (lad, hz) => { const l = L.withForty(lad, hz); return l === lad ? null : [l.forty, l[l.forty].h, l[l.forty].fps, l[l.forty - 1].fps, l[l.forty + 1].fps]; };
out.gl = [at(L.LADDER.gl, 60), at(L.LADDER.gl, 120)]; out.ray = at(L.LADDER.ray, 240); out.flat = at(L.LADDER.flat, 120);
out.held = [at(L.heldRay(0, 30), 120), at(L.heldRay(0, 60), 120), at(L.heldRay(135, 0), 120)];
out.same = L.withForty(L.LADDER.gl, 60) === L.LADDER.gl;
const store = {}; def("localStorage", { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } });
def("ImageData", class { constructor(w, h) { this.data = new Uint8ClampedArray(w * h * 4); } });
def("devicePixelRatio", 2); def("innerWidth", 960); def("innerHeight", 540);
const gl = new Proxy({}, { get: (t, k) => typeof k === "string" && /^[A-Z][A-Z0-9_]+$/.test(k) ? 1 : () => 1 });
const cv = () => ({ classList: { toggle() {}, add() {}, remove() {} }, addEventListener() {}, style: {}, width: 0, height: 0, getContext: kind => kind === "webgl" ? gl : { putImageData() {}, drawImage() {} } });
document.createElement = () => cv();
const view = { style: { setProperty() {} } };
const pc = { key: "pc|GPU|157|8|8", family: "desktop", cores: 8, webgl1: true, software: false, renderer: "a desktop GPU" };
const open = (id, kind, hz) => { const bench = { cpu: 4, draws: 512, fill: 16, hz, ms: 2000 }, E = L.game({ id, kind, view, gl: cv(), flat: cv(), update() {}, draw() {}, resized() {} });
  E.probe = pc; E.bench = bench; E.plan = kind === "ray" ? L.planRay(pc, bench) : L.plan(pc, bench); E.renderer(true); return E; };
const a = open("a", null, 60), b = open("b", null, 120), c = open("c", "ray", 120);
out.start = [[a.rung.h, a.rung.fps, a.lad.length], [b.rung.h, b.rung.fps, b.lad.length], [c.rung.h, c.rung.fps, c.lad.some(r => r.fps === 40)]];
out.ref = [Math.round(a.gov.ref * 100) / 100, Math.round(b.gov.ref * 100) / 100];
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        on = [int(hz) for hz, yes in out["on"].items() if yes]
        self.assertEqual(sorted(on), [80, 119, 120, 160, 240])
        self.assertIsNone(out["gl"][0])
        self.assertTrue(out["same"])                                      # (the very ladder: its line, and what boxes kept, unchanged)
        self.assertEqual(out["gl"][1], [2, 360, 40, 30, 60])             # the best 30's picture, at 40, between the 30s and the 60s
        self.assertEqual(out["ray"], [2, 135, 40, 30, 60])
        self.assertEqual(out["flat"], [3, 160, 40, 30, 60])
        self.assertEqual(out["held"][:2], [None, None])                   # a rate held: no 40
        self.assertEqual(out["held"][2], [1, 135, 40, 30, 60])            # a size held: at 30, 40 and 60
        a, b, c = out["start"]
        self.assertEqual((a[2] + 1, b[2]), (b[2], b[2]))                  # one rung more at 120 Hz,
        self.assertEqual(a[:2], b[:2])                                    # the same picture to start
        self.assertTrue(c[2])
        self.assertEqual(out["ref"], [16.67, 8.33])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_2d_engine_too(self):
        out = pads_in_node(self, L2_JS + r"""(async () => {
const L3 = window.Low3D, names = l => l.map(name);
out.at60 = names(L3.withForty(L2.ladder("auto", "auto"), 60)); out.at120 = names(L3.withForty(L2.ladder("auto", "auto"), 120));
out.held = [names(L3.withForty(L2.ladder("auto", "60"), 120)), names(L3.withForty(L2.ladder("light", "auto"), 120))];
console.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(1); });""", "pad.js", "low3d.js", "low2d.js")
        self.assertEqual(out["at60"], ["light30", "full30", "light60", "full60", "rich60"])
        self.assertEqual(out["at120"], ["light30", "full30", "full40", "light60", "full60", "rich60"])
        self.assertEqual(out["held"], [["light60", "full60", "rich60"], ["light30", "light40", "light60"]])
        with open(os.path.join(self.GAMES, "low2d.js"), encoding="utf-8") as f:
            l2 = f.read()
        self.assertIn("G.ladder = L3.withForty(ladder(look, pace), G.bench && G.bench.hz);", l2)

    def test_gloamwell_goes_to_a_steady_30_not_60_with_gaps(self):
        """Gloamwell has its own loop: when its fewest extras still run late it draws every other refresh, and its
        stand-in (#slow) waits out its script only, as the engines' do."""
        with open(os.path.join(self.GAMES, "gloamwell", "index.html"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("if (half && last && (now - last) / 1000 < baseDT * 1.5) return;", src)
        self.assertIn("else if (!half) { half = true; paceFail++; paceGood = 0; }", src)
        self.assertIn("if (workAvg < baseDT * 1000 * 0.45 && paceFail < 2)", src)
        self.assertNotIn("getImageData(0, 0, 1, 1); const until", src)   # (the stand-in no longer waits out the browser's drawing)


class TheGamesCheck(unittest.TestCase):
    """The graphics check's games check (probe/): each game opened with #demo in a frame of its page and timed; a game
    says what it chose, and whether it's playing itself, in window.SofaStats (Low3D games get it from the engine)."""
    GAMES = os.path.join(BOX, "games")

    def read(self, *path):
        with open(os.path.join(self.GAMES, *path), encoding="utf-8") as f:
            return f.read()

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_engine_says_how_it_goes(self):
        out = pads_in_node(self, r"""
const cv = () => ({ classList: { toggle() {}, add() {}, remove() {} }, addEventListener() {}, getContext: () => null, style: {} });
const view = { style: { setProperty() {} } }, L = window.Low3D;
location.hash = "#demo";
const E = L.game({ id: "check", view, gl: cv(), flat: cv(), update() {}, draw() {} });
out.before = [E.demo, SofaStats.ready, SofaStats.tier, SofaStats.fps, SofaStats.demo];
E.mode = "gl"; E.gov = new L.Governor(L.LADDER.gl, 3, 5); E.ready = true;   // as it is once tuned to the box
for (let i = 0; i < 100; i++) E.gov.work(4);
SofaStats.demo = true;
out.after = [SofaStats.ready, SofaStats.tier, SofaStats.workMs, SofaStats.demo];
location.hash = "#fps"; out.plain = L.game({ id: "plain", view, gl: cv(), flat: cv(), update() {}, draw() {} }).demo;
console.log(JSON.stringify(out));
""", "pad.js", "low3d.js")
        self.assertEqual(out["before"], [True, False, None, 0, False])
        ready, tier, work, demo = out["after"]
        self.assertEqual((ready, tier, demo), (True, "3D rung 3 of 8", True))
        self.assertTrue(3.9 < work <= 4, work)
        self.assertFalse(out["plain"])

    def test_the_check_page(self):
        import re
        probe = self.read("probe", "index.html")
        self.assertIn('fetch("../games.json")', probe)                  # every game on the list, in turn,
        self.assertIn('"/#demo"', probe)                                # opened to play by itself,
        self.assertIn('setAttribute("inert", "")', probe)              # in a frame that can't take the keys,
        self.assertIn("getGamepads", probe)                             # nor the controller (B stops the check)
        for column in ("Frames a second", "Late (over 25 ms)", "Slowest", "Memory", "It chose"):
            self.assertIn(column, probe)
        self.assertIn("../low3d.js", probe)
        # the games that play by themselves say so, and keep nothing while they do
        for gid in ("tidewing", "cosmic-cascade", "micro-drifters", "shadow-heist", "gloamwell", "cinder-knight", "neon-brawler", "rune-tactics", "void-drifter"):
            html = self.read(gid, "index.html")
            self.assertRegex(html, r"SofaStats(\.demo = true|=\{demo:true\}| = \{ demo: true \})", gid)
        drifters = self.read("micro-drifters", "index.html")
        self.assertIn('new L2.Store("micro-drifters"', drifters)       # (its records, kept by Low2D's Store: nothing in #demo)
        self.assertIn("if (E.demo) return;", self.read("tidewing", "index.html"))
        self.assertIn("if (!P || DEMO) return;", self.read("gloamwell", "index.html"))   # (Gloamwell's demo: no saves)
        self.assertTrue(re.search(r"E\.demo = /demo/\.test\(H\)", self.read("low3d.js")))


class TheArcadeCopy(unittest.TestCase):
    """The site's copy of the games: every page names the shared scripts by what's in them, so a web cache can't
    pair a new page with an old engine, whichever way the page is reached."""

    def test_stamped_by_content_and_only_once(self):
        tool = os.path.join(os.path.dirname(BOX), os.pardir, "tools", "arcade-stamp.py")
        spec = importlib.util.spec_from_file_location("arcade_stamp", tool); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as play:
            for name, body in (("pad.js", "pad"), ("low3d.js", "low3d one")):
                with open(os.path.join(play, name), "w") as f: f.write(body)
            os.makedirs(os.path.join(play, "game")); os.makedirs(os.path.join(play, "notes"))
            page = os.path.join(play, "game", "index.html")
            with open(page, "w") as f:
                f.write('<script src="../pad.js"></script>\n<script defer src="../low3d.js?v=1.1.113"></script>\n'
                        '<script src="../other.js"></script>\n<script src="own.js"></script>\n<p>../low3d.js</p>\n')
            def read():
                with open(page) as f: return f.read()
            pages, changed = mod.stamp(play, check=True)
            self.assertEqual((pages, len(changed)), (1, 2))                          # (a check changes nothing)
            self.assertIn('src="../pad.js"', read())
            mod.stamp(play)
            text = read()
            import hashlib
            v = lambda b: hashlib.sha256(b.encode()).hexdigest()[:10]
            self.assertIn('<script src="../pad.js?v=' + v("pad") + '"></script>', text)
            self.assertIn('<script defer src="../low3d.js?v=' + v("low3d one") + '"></script>', text)
            for kept in ('<script src="../other.js"></script>', '<script src="own.js"></script>', "<p>../low3d.js</p>"):
                self.assertIn(kept, text)                                            # (not a shared script of the copy)
            self.assertEqual(mod.stamp(play), (1, []))                               # (twice: nothing more)
            with open(os.path.join(play, "low3d.js"), "w") as f: f.write("low3d two")
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(mod.main([play, "--check"]), 1)                     # (a new engine: the page is out of date)
                mod.stamp(play)
                self.assertIn("low3d.js?v=" + v("low3d two"), read())
                self.assertEqual(mod.main([play, "--check"]), 0)


class TheEngine(unittest.TestCase):
    """Low3D (games/low3d.js), the box's own game engine: offline, on the controller, and the drawing each box gets."""
    GAMES = os.path.join(BOX, "games")

    def read(self, *path):
        with open(os.path.join(self.GAMES, *path), encoding="utf-8") as f:
            return f.read()

    def test_offline_and_from_the_box(self):
        js = self.read("low3d.js")
        self.assertNotRegex(js, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
        for online in ("XMLHttpRequest", "WebSocket", "importScripts", "@import", "<link", "sendBeacon", "EventSource"):
            self.assertNotIn(online, js)
        # the engine asks for a file in one place only, Packs: the game's own folder, on the address the page came from,
        # and never sent on to another (test_packs_only_from_the_game_s_own_folder). A game's page still asks for none itself
        self.assertEqual(js.count("fetch"), js[js.index("function Packs(o)"):js.index("function Slots(o)")].count("fetch") + js[js.index("// ---------------------------------------------------------------- packs:"):js.index("function Packs(o)")].count("fetch"))
        self.assertEqual(re.findall(r"\bfetch\((.{0,90})", js), ['p.url, { mode: "same-origin", credentials: "same-origin", redirect: "error", signal: stop '])
        self.assertNotRegex(js, r"buttons\[16\]")                     # Home is the box's
        on_engine = []
        for g in CATALOG["games"]:
            html = self.read(g["id"], "index.html")
            if "../low3d.js" in html:                                    # pad.js first: the engine's input reads it
                on_engine.append(g["id"])
                self.assertLess(html.index('src="../pad.js"'), html.index('src="../low3d.js"'), g["id"])
                for online in ("fetch(", "XMLHttpRequest", "WebSocket", "<base"):
                    self.assertNotIn(online, html, g["id"])
        self.assertIn("tidewing", on_engine)
        self.assertIn("ironmaw", on_engine)
        js2 = self.read("low2d.js")                                      # the 2D engine: offline too, Home never read
        self.assertNotRegex(js2, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
        for online in ("fetch(", "XMLHttpRequest", "WebSocket", "importScripts", "@import", "<link"):
            self.assertNotIn(online, js2)
        self.assertNotRegex(js2, r"buttons\[16\]")
        on_2d = [g["id"] for g in CATALOG["games"] if "../low2d.js" in self.read(g["id"], "index.html")]
        self.assertIn("cinder-knight", on_2d)
        self.assertIn("neon-brawler", on_2d)
        self.assertIn("micro-drifters", on_2d)
        self.assertIn("shadow-heist", on_2d)
        self.assertIn("rune-tactics", on_2d)
        self.assertIn("void-drifter", on_2d)
        self.assertIn("cosmic-cascade", on_2d)
        for gid in on_2d:                                                 # pad.js, then Low3D, then Low2D on top of it
            html = self.read(gid, "index.html")
            self.assertLess(html.index('src="../pad.js"'), html.index('src="../low3d.js"'), gid)
            self.assertLess(html.index('src="../low3d.js"'), html.index('src="../low2d.js"'), gid)
        probe = self.read("probe", "index.html")                         # the graphics check: for the owner, not on Home
        self.assertNotIn("probe", [g["id"] for g in CATALOG["games"]])
        self.assertIn("../low3d.js", probe)
        self.assertNotRegex(probe, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
        self.assertEqual(sorted(__import__("re").findall(r"fetch\(\"([^\"]+)\"", probe)), ["../games.json", "/box/api/info"])   # the box only

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_pages_parse(self):
        """Every page game's own script, the engine, pad.js, the graphics check and the maker: no syntax slips."""
        import re
        tmp = tempfile.mkdtemp()
        try:
            pages = [os.path.join(g["id"], "index.html") for g in CATALOG["games"]] + [os.path.join("probe", "index.html"), os.path.join("maker", "index.html")]
            files = [os.path.join(self.GAMES, "low3d.js"), os.path.join(self.GAMES, "low2d.js"), os.path.join(self.GAMES, "pad.js")]
            for page in pages:
                for i, body in enumerate(re.findall(r"<script>(.*?)</script>", self.read(page), re.S)):
                    path = os.path.join(tmp, page.replace(os.sep, "_") + "_%d.js" % i)
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(body)
                    files.append(path)
            for path in files:
                r = subprocess.run(["node", "--check", path], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, path + "\n" + r.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_camera_goes_round_two_ways(self):
        """Follow's orbit and action modes. Turning has weight: nothing inside a stick's play, a start that runs up and
        a stop that runs down, and the same turn at 30 frames a second as at 60 (and at 20). A sideways push with a
        little up in it doesn't lift the eye. Orbit never moves by itself; action comes round behind the way walked
        after a rest, not while held for free look, and not when walked straight at. A drag turns by an amount; the
        wheel's zoom is eased and kept within its ends; rising ground or a wall between pulls the eye in (near with it)
        and lets it out slowly. Fixed is as it was, and a frame makes nothing."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {}, r = v => Math.round(v * 1000) / 1000 + 0;
const eyes = [[13.9, 9.3, 0.9, 1.2, 0.66, 0.5], [7, 11, 1.4, 7, 0.72, 8.5], [5.2, 9.5, 1.5, 6, 0.74, 7]];
const make = (mode, o) => new L.Follow(Object.assign({ eyes, mode, h: 0.5 }, o)), cam = L.camera();
// a push held for a second and let go for half of one, at a frame rate
const run = (mode, fps, x, y) => { const f = make(mode), dt = 1 / fps; let first = 0;
  for (let i = 0; i < fps; i++) { f.steer(dt, x, y); f.follow(cam, 0, 0, 0, dt); if (!i) first = f.turn; }
  const held = f.turn; for (let i = 0; i < fps / 2; i++) { f.steer(dt, 0, 0); f.follow(cam, 0, 0, 0, dt); }
  return { first, held, rest: f.turn, h: f.h, tv: f.tv }; };
for (const mode of ["orbit", "action"]) {
  const a = run(mode, 60, 1, 0), b = run(mode, 30, 1, 0), c = run(mode, 20, 1, 0);
  out[mode] = { held: r(a.held), same: Math.abs(a.held - b.held) < 1e-6 && Math.abs(a.rest - b.rest) < 1e-6 && Math.abs(a.rest - c.rest) < 1e-6,
    slowStart: Math.abs(a.first) < 2.4 / 60 / 4, coasts: r(a.rest - a.held), stopped: Math.abs(a.tv) < 0.01,
    play: run(mode, 60, 0.09, 0).held, half: r(run(mode, 60, 0.55, 0).held), lifted: r(run(mode, 60, 0.9, 0.25).h), up: r(run(mode, 60, 0, -1).h) };
}
// walking east (yaw 90°) for five seconds: orbit stays; action comes round behind (the eye to the west: a turn of -90°)
const walk = (mode, yaw, secs, o) => { const f = make(mode); if (o && o.hold) f.hold(true); if (o && o.steered) { f.steer(1 / 60, 1, 0); }
  for (let i = 0; i < secs * 60; i++) { f.heading(yaw, 1); f.follow(cam, 0, 0, 0, 1 / 60); } return r(f.turn); };
out.walk = { orbit: walk("orbit", Math.PI / 2, 5), action: walk("action", Math.PI / 2, 5), early: walk("action", Math.PI / 2, 0.5, { steered: true }) < 0.01,
  free: walk("action", Math.PI / 2, 5, { hold: true }), atEye: walk("action", 0, 5), fps30: (() => { const f = make("action"); for (let i = 0; i < 150; i++) { f.heading(Math.PI / 2, 1); f.follow(cam, 0, 0, 0, 1 / 30); } return Math.abs(f.turn - walk("action", Math.PI / 2, 5)) < 0.02; })() };
{ const f = make("action"); f.behind(Math.PI / 2); out.behind = r(L.U.wrap(f.turn)); }
// a drag, the wheel
{ const f = make("orbit"); f.look(0.5, 0.1); out.look = [r(f.turn), r(f.h)];
  for (let i = 0; i < 40; i++) f.zoom(1); f.follow(cam, 0, 0, 0, 1 / 60); const soon = f.k; for (let i = 0; i < 120; i++) f.follow(cam, 0, 0, 0, 1 / 60);
  out.zoom = [soon > 1 && soon < 1.2, r(f.k), r(Math.hypot(cam.x, cam.z)), r(cam.near)]; for (let i = 0; i < 40; i++) f.zoom(-1); for (let i = 0; i < 120; i++) f.follow(cam, 0, 0, 0, 1 / 60); out.zoomIn = [r(f.k), r(cam.near) < 6.9, r(cam.near) >= 0.5]; }
// a wall four metres behind, then gone; a bank of ground the same
{ const f = make("orbit", { blocked: (x, y, z) => wall && z > 4 }); let wall = true;
  for (let i = 0; i < 60; i++) f.follow(cam, 0, 0, 0, 1 / 60); out.wall = [cam.z < 4, cam.z > 3, r(cam.near) < 8.5 * 0.4, f.k < 0.4];
  wall = false; f.follow(cam, 0, 0, 0, 1 / 60); const one = cam.z; for (let i = 0; i < 300; i++) f.follow(cam, 0, 0, 0, 1 / 60); out.wallGone = [one < 4.5, r(cam.z)];
  const g = make("orbit"), bank = (x, z) => z > 5 ? 20 : 0; for (let i = 0; i < 60; i++) g.follow(cam, 0, 0, 0, 1 / 60, bank); out.bank = [cam.z < 5, cam.z > 3.5, cam.y > 0.6]; }
// fixed: as it was, whatever else is asked of it
{ const f = new L.Follow({ eyes }); f.steer(1, 1, 0); f.heading(1, 1); f.zoom(1); f.follow(cam, 0, 0, 0, 0.016, null); out.fixed = [r(f.turn), r(cam.y), f.k]; f.set("orbit"); out.set = f.mode; }
// nothing made: frames steered and walked once the script engine has settled, counted against the fixed way's
// (whose frame makes nothing: what's left is the counting's own)
{ const ground = () => 0, wall = () => false, way = [0, 0], per = mode => { const f = make(mode, { blocked: wall });
    const go = n => { for (let i = 0; i < n; i++) { f.steer(1 / 60, 0.5, 0.2); f.heading(1, 1); f.follow(cam, i * 0.1, 0, 0, 1 / 60, ground); f.move(1, 0, way); } };
    go(150000); gc(); const m0 = process.memoryUsage().heapUsed; go(20000); return (process.memoryUsage().heapUsed - m0) / 20000; };
  per("action"); const fixed = per("fixed"); out.made = [per("orbit") - fixed < 8, per("action") - fixed < 8]; }
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "--expose-gc", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        for mode in ("orbit", "action"):
            m = out[mode]
            self.assertTrue(m["same"], mode)                                           # (30, 60 and 20 frames a second: one turn)
            self.assertTrue(m["slowStart"] and m["stopped"], mode)
            self.assertLess(m["held"], -2.1); self.assertGreater(m["held"], -2.4)      # (a second pushed right: 2.4 less the run-up)
            self.assertLess(m["coasts"], 0); self.assertGreater(m["coasts"], -0.25)    # (and it runs on a little, then stops)
            self.assertEqual(m["play"], 0)                                             # (inside the stick's play: nothing)
            self.assertLess(m["half"], -0.5); self.assertGreater(m["half"], -1.2)      # (half a push: well under half the speed)
            self.assertEqual(m["lifted"], 0.5)                                         # (sideways with a little up: no lift)
            self.assertGreater(m["up"], 0.9)                                           # (straight up: lower, as ever)
        w = out["walk"]
        self.assertEqual(w["orbit"], 0)                                                # (orbit: never by itself)
        self.assertLess(w["action"], -1.2); self.assertGreater(w["action"], -1.58)    # (action: most of the way behind in 5 s)
        self.assertTrue(w["early"] and w["fps30"])                                     # (not inside the rest after a turn by hand)
        self.assertEqual((w["free"], w["atEye"]), (0, 0))                              # (free look held; walking at the eye)
        self.assertEqual(out["behind"], -1.571)
        self.assertEqual(out["look"], [-0.5, 0.4])
        self.assertEqual(out["zoom"][:2], [True, 1.5]); self.assertEqual(out["zoom"][2:], [15.99, 6.9])   # (farther: near stays)
        self.assertEqual(out["zoomIn"], [0.6, True, True])
        self.assertEqual(out["wall"], [True, True, True, True])
        self.assertTrue(out["wallGone"][0]); self.assertEqual(out["wallGone"][1], 11)  # (out again slowly, to where it was)
        self.assertEqual(out["bank"], [True, True, True])
        self.assertEqual(out["fixed"], [-2.4, 13.9, 1]); self.assertEqual(out["set"], "orbit")
        self.assertEqual(out["made"], [True, True])                                     # (bytes a frame over the fixed way's: none)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_camera_the_player_moves(self):
        """Low3D's Follow: at its first eye and no turn it stands where it's told; turned, the eye goes round and a push
        up on the screen goes away from it; a stick lowers and turns it; to() glides there; a rise behind lifts a lower
        eye; a jump is followed at once and a step a little behind."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {}, r = v => Math.round(v * 1000) / 1000 + 0;
const eyes = [[13.9, 9.3, 0.9, 1.2, 0.66, 0.5], [7, 11, 1.4, 7, 0.72, 8.5], [5.2, 9.5, 1.5, 6, 0.74, 7]];
const f = new L.Follow({ eyes }), cam = L.camera(), at = c => [c.x, c.y, c.z, c.tx, c.ty, c.tz, c.fov, c.near].map(r);
out.high = at(f.follow(cam, 0, 0, 0, 0.016));
f.turn = Math.PI / 2; out.turned = at(f.follow(cam, 0, 0, 0, 0.016)); out.away = f.move(0, -1).map(r);
f.turn = 0; f.steer(1, 0, -1); out.lowered = r(f.h);
f.steer(1, 1, 0); out.turn = r(f.turn);
f.turn = 0; f.h = 0; f.to(1); for (let i = 0; i < 12; i++) f.follow(cam, 0, 0, 0, 1 / 60); out.gliding = r(f.h);
for (let i = 0; i < 60; i++) f.follow(cam, 0, 0, 0, 1 / 60); out.glided = r(f.h);
out.low = at(f.follow(cam, 0, 0, 0, 0.016));
out.overRise = r(f.follow(cam, 0, 0, 0, 0.016, (x, z) => z > 5 ? 9 : 0).y);
f.follow(cam, 50, 0, 0, 0.016); out.jumped = r(cam.tx);
f.follow(cam, 51, 0, 0, 0.016); out.stepped = r(cam.tx);
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["high"], [0, 13.9, 9.3, 0, 0.9, -1.2, 0.66, 0.5])       # (Kharrow's eye as it always was)
        self.assertEqual(out["turned"], [9.3, 13.9, 0, -1.2, 0.9, 0, 0.66, 0.5])     # (round to the east, looking west)
        self.assertEqual(out["away"], [-1, 0])                                         # (up on the screen: west, away from it)
        self.assertEqual(out["lowered"], 0.9)
        self.assertEqual(out["turn"], -2.4)                                            # (right: the view turns right)
        self.assertEqual(out["gliding"], 0.5)
        self.assertEqual(out["glided"], 1)
        self.assertEqual(out["low"], [0, 5.2, 9.5, 0, 1.5, -6, 0.74, 7])
        self.assertEqual(out["overRise"], 10.4)
        self.assertEqual(out["jumped"], 50)
        self.assertEqual(out["stepped"], 50.12)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_playing_by_pointing(self):
        """Low3D's parts for a game played with a mouse: Pick.ground finds the spot under a point of the picture on flat
        ground and on a hill, and none past the horizon; Pick.thing the nearest thing drawn there (never one right at the
        eye, drawn huge off the picture); Route a way round a
        wall that never cuts its corner, straight where nothing's in the way, to the edge of a pool clicked in, as near
        as can be stood when the goal is shut in; Pointer a
        click from a drag and from a press held, a tap off the drawn controls as a click, and where a mouse rests a tenth
        of a second apart; PRESETS a rung for each word; and Mesh.light's painted look: nothing
        changed when it's off, the dark side reached round with wrap, mottle the same at the same place."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
let clock = 0; globalThis.performance = { now: () => clock };
const taps = []; globalThis.SofaPad = { touch: { onTap: fn => taps.push(fn) } };
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {}, r = v => Math.round(v * 10) / 10 + 0;
// an eye at (0, 10, 12) looking down toward -z, 45 degrees: a pinhole of 480 px focal length on a 960 x 540 picture
const ey = 10, ez = 12, cs = Math.SQRT1_2;
const project = (x, y, z, w, h, o) => { const dy = y - ey, dz = z - ez, f = -dy * cs - dz * cs, up = dy * cs - dz * cs;
  if (f < 0.1) return null; o[0] = w / 2 + x / f * 480; o[1] = h / 2 - up / f * 480; return o; };
const flat = () => 0, hill = (x, z) => Math.max(0, 2.5 - 0.4 * Math.hypot(x, z + 2));
const P = new Float64Array(3), at = (g, x, z) => { project(x, g(x, z), z, 960, 540, P); return [P[0], P[1]]; };
let s = at(flat, 3, -4); out.flat = L.Pick.ground(project, flat, s[0], s[1], 960, 540, 0, 0, [0, 0]).map(r);
s = at(hill, 0.5, -2); out.hill = L.Pick.ground(project, hill, s[0], s[1], 960, 540, 0, 4, [0, 0]).map(r);
out.sky = L.Pick.ground(project, flat, 480, -400, 960, 540, 0, 0, [0, 0]);
const things = [{ x: -4, y: 0, z: -3, n: "well" }, { x: 4, y: 0, z: -3, n: "tree" }, { x: 0, y: 0, z: -20, n: "far" }, { x: 0, y: 9, z: 11, n: "at the eye" }];
s = at(flat, 4, -3); out.thing = (L.Pick.thing(project, things, s[0], s[1] - 20, 960, 540) || {}).n;
out.none = L.Pick.thing(project, things, 20, 20, 960, 540);
out.skip = (L.Pick.thing(project, things, s[0], s[1], 960, 540, { ok: t => t.n !== "tree" }) || {}).n || null;
// a wall along x = 0 from z = -5 to z = 5
const walk = (x, z) => !(Math.abs(x) < 0.6 && z > -5 && z < 5), route = new L.Route({ cell: 0.5, reach: 20 });
const way = route.find(walk, -3, 0, 3, 0); out.wayEnd = way[way.length - 1]; out.wayAround = way.every(p => walk(p[0], p[1])) && way.some(p => Math.abs(p[1]) >= 5);
let ok = true, ax = -3, az = 0; for (const p of way) { if (!route.clear(walk, ax, az, p[0], p[1])) ok = false; ax = p[0]; az = p[1]; } out.wayClear = ok;
out.straight = route.find(() => true, 0, 0, 6, 3);
const pool = (x, z) => Math.hypot(x - 10, z) > 4; out.pool = route.find(pool, 0, 0, 10, 0).map(p => p.map(r));
const box = (x, z) => !(Math.abs(x - 6) <= 1.2 && Math.abs(z) <= 1.2 && !(Math.abs(x - 6) < 0.3 && Math.abs(z) < 0.3));
out.shut = route.find(box, 0, 0, 6, 0).length > 0 ? "near" : "none";
const near = route.find(box, 0, 0, 6, 0), last = near[near.length - 1]; out.shutNear = box(last[0], last[1]) && Math.hypot(last[0] - 6, last[1]) < 2;
// Pointer
const hs = {}, el = { addEventListener: (k, f) => { hs[k] = f; } }, got = []; let menu = false;
new L.Pointer({ el, on: (b, x, y) => got.push([b, x, y]), ok: () => !menu });
const ev = (k, o) => { const e = Object.assign({ pointerType: "mouse", button: 0, clientX: 0, clientY: 0, prevented: false, preventDefault() { this.prevented = true; } }, o); hs[k](e); return e; };
ev("pointerdown", { clientX: 100, clientY: 100 }); clock += 100; ev("pointerup", { clientX: 103, clientY: 101 });
ev("pointerdown", { clientX: 100, clientY: 100 }); clock += 100; ev("pointerup", { clientX: 140, clientY: 100 });
ev("pointerdown", { button: 2, clientX: 50, clientY: 60 }); clock += 100; ev("pointerup", { button: 2, clientX: 50, clientY: 60 });
ev("pointerdown", { clientX: 10, clientY: 10 }); clock += 900; ev("pointerup", { clientX: 10, clientY: 10 });
ev("pointerdown", { pointerType: "touch", clientX: 10, clientY: 10 }); ev("pointerup", { pointerType: "touch", clientX: 10, clientY: 10 });
menu = true; ev("pointerdown", { clientX: 10, clientY: 10 }); ev("pointerup", { clientX: 10, clientY: 10 }); out.menuKept = ev("contextmenu", {}).prevented;
menu = false; out.gameKept = ev("contextmenu", {}).prevented; out.clicks = got;
// touch: a tap off the drawn controls is a left click (when it counts); hover: where a mouse rests, a tenth of a second apart
const hs2 = {}, el2 = { addEventListener: (k, f) => { hs2[k] = f; } }, got2 = [], seen = [];
new L.Pointer({ el: el2, touch: true, on: (b, x, y, e) => got2.push([b, x, y, e && e.pointerType]), ok: () => !menu, hover: (x, y) => seen.push(x == null ? null : [x, y]) });
const tap = t => taps.map(fn => fn(t));
out.tapTaken = tap({ kind: "tap", x: 30, y: 40 }); tap({ kind: "swipe", x: 1, y: 1, dx: 50, dy: 0 }); menu = true; tap({ kind: "tap", x: 9, y: 9 }); menu = false;
tap({ kind: "hold", x: 3, y: 4 });
out.taps = got2;
const mv = (x, y, o) => hs2.pointermove(Object.assign({ pointerType: "mouse", buttons: 0, clientX: x, clientY: y }, o));
clock = 10000; mv(5, 5); clock += 30; mv(6, 6); clock += 120; mv(7, 7); mv(8, 8, { buttons: 1 }); mv(9, 9, { pointerType: "touch" }); hs2.pointerleave({});
out.hover = seen;
// facet: each flat face a tone of its own, a quad's two halves the same; none asked, none given
const faces = fa => { const m = new L.Mesh(64); m.box(3, 0, 7, 2, 2, 2, 0x808080, 0x808080); m.light({ sun: [-0.5, 0.8, 0.45], sunCol: 0xffe2b0, amb: 0x86a4d8, ground: 0x5a4632, facet: fa });
  const f = []; for (let i = 0; i < m.n; i += 3) f.push(m.u8[i * 20 + 16] * 65536 + m.u8[i * 20 + 17] * 256 + m.u8[i * 20 + 18]); return f; };
const f0 = faces(0), f3 = faces(0.3);
out.facetHalves = f3.every((c, i) => i % 2 === 0 || c === f3[i - 1]); out.facetChanged = f3.filter((c, i) => c !== f0[i]).length; out.facetSides = new Set(f3.filter((c, i) => i % 2 === 0)).size;
out.presets = L.PRESETS;
// the painted light
const lit = Lx => { const m = new L.Mesh(64); m.box(0, 0, 0, 2, 2, 2, 0x808080); m.light(Object.assign({ sun: [0.3, 1, 0.4], sunCol: 0xffe0c0, amb: 0x6070a0, ground: 0x403020 }, Lx)); return Array.from(m.u8.slice(0, m.n * 20)); };
const plain = lit({}), off = lit({ wrap: 0, mottle: 0, warmth: 0 }), wrapped = lit({ wrap: 0.5 }), mot = lit({ mottle: 0.2, warmth: 0.7 }), mot2 = lit({ mottle: 0.2, warmth: 0.7 });
out.offSame = plain.every((v, i) => v === off[i]);
let darker = 0, lighter = 0; for (let i = 0; i < plain.length; i += 20) { if (wrapped[i + 16] > plain[i + 16]) lighter++; if (wrapped[i + 16] < plain[i + 16]) darker++; }
out.wrap = [lighter > 0, darker];
out.mottle = [mot.some((v, i) => v !== plain[i]), mot.every((v, i) => v === mot2[i])];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["flat"], [3, -4]); self.assertEqual(out["hill"], [0.5, -2])        # (within half a pixel)
        self.assertIsNone(out["sky"])
        self.assertEqual(out["thing"], "tree"); self.assertIsNone(out["none"]); self.assertIsNone(out["skip"])
        self.assertEqual(out["wayEnd"], [3, 0]); self.assertTrue(out["wayAround"]); self.assertTrue(out["wayClear"])
        self.assertEqual(out["straight"], [[6, 3]])                                    # (nothing in the way: one step)
        self.assertEqual(out["pool"], [[5.5, 0]])                                      # (a click in a pool: to its edge, a cell short, not round it)
        self.assertEqual(out["shut"], "near"); self.assertTrue(out["shutNear"])        # (shut in: as near as can be stood)
        self.assertEqual(out["clicks"], [[0, 103, 101], [2, 50, 60]])                  # (the drag, the long press, touch and the menu's: none)
        self.assertFalse(out["menuKept"]); self.assertTrue(out["gameKept"])
        self.assertEqual(out["tapTaken"], [True]); self.assertEqual(out["taps"], [[0, 30, 40, "touch"], [2, 3, 4, "touch"]])   # (the swipe and the tap behind a menu: not taken; a hold: the right button)
        self.assertTrue(out["facetHalves"]); self.assertGreater(out["facetChanged"], 0); self.assertEqual(out["facetSides"], 6)
        self.assertEqual(out["hover"], [[5, 5], [7, 7], None])                         # (30 ms after the last: wait; a drag and a finger: not hovering)
        self.assertEqual(out["presets"], {"low": 4, "medium": 6, "high": 7, "ultra": 8})
        self.assertTrue(out["offSame"]); self.assertEqual(out["wrap"], [True, 0]); self.assertEqual(out["mottle"], [True, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_body_moved_between_poses(self):
        """Rig.bind builds a body once and its Skin moves it: posed, it stands where a body built in that pose stands,
        part by part (what's held and what's built with no joint too); Rig.mix finds the pose between two and keeps
        its own object."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {}, rig = new L.Rig(L.Rig.HUMAN);
const idle = { chest: [0.04, 0, 0], armR: [0.05, 0.14, 0], foreR: [0.25, 0, 0] };
const walk = { y: -0.03, chest: [0.12, 0, 0.12], legR: [0.55, 0, 0], shinR: [-0.15, 0, 0], legL: [-0.45, 0, 0], armR: [-0.5, 0.1, 0], foreR: [0.3, 0, 0], lean: 0.1 };
const body = (m, P) => { rig.pose(P, 1.1, 1.2);
  for (let j = 0; j < rig.n; j++) { rig.at(m, j); m.box(0, -0.1, 0, 0.1, 0.2, 0.1, 0x808080); }
  rig.attach(m, 5, 0, -0.09, -0.1, 0, Math.PI / 2, 0, 0.8); m.box(0, 0, 0, 0.05, 0.6, 0.05, 0xc0c0c0);   // (a blade in the right hand)
  m.at(0, 0, 0); m.box(0, 0, 0, 0.5, 0.02, 0.5, 0x202020); };                                        // (a shadow, with no joint)
const baked = new L.Mesh(2048); body(baked, walk);
const skin = rig.bind(m => body(m, idle));
rig.pose(walk, 1.1, 1.2); skin.pose();
let far = 0, turned = 0;
for (let v = 0; v < baked.n; v++) { for (let i = 0; i < 3; i++) far = Math.max(far, Math.abs(baked.f[v * 5 + i] - skin.mesh.f[v * 5 + i]));
  for (let i = 12; i < 15; i++) turned = Math.max(turned, Math.abs(baked.i8[v * 20 + i] - skin.mesh.i8[v * 20 + i])); }
out.n = [baked.n, skin.n]; out.far = far; out.turned = turned;
const mixed = L.Rig.mix(idle, walk, 0.5);
out.half = { chest: mixed.chest.map(v => Math.round(v * 1000) / 1000), legR: mixed.legR.map(v => Math.round(v * 1000) / 1000), y: Math.round(mixed.y * 1000) / 1000 };
const again = L.Rig.mix(walk, idle, 1, mixed);
out.same = again === mixed; out.cleared = mixed.legR.join(",") + " " + mixed.y + " " + mixed.lean;
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["n"][0], out["n"][1])
        self.assertLess(out["far"], 1e-4)                                  # (every vertex where the baked pose has it)
        self.assertLessEqual(out["turned"], 1)                             # (and facing the same way, to a step of 127)
        self.assertEqual(out["half"], {"chest": [0.08, 0, 0.06], "legR": [0.275, 0, 0], "y": -0.015})
        self.assertTrue(out["same"])
        self.assertEqual(out["cleared"], "0,0,0 0 0")                       # (idle names neither the leg nor y: back to none)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_each_box_gets_its_drawing(self):
        """The GPU's name and the test pick 3D or 2D and the rung to start on; the governor holds the frame rate;
        meshes face out; paths know where their points are."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
out.family = ["VC4 V3D 2.1", "V3D 4.2.14.0", "V3D 7.1.7.0", "ANGLE (Broadcom, V3D 4.2.14.0, OpenGL ES 3.1 Mesa 24.2.8)",
  "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)", "llvmpipe (LLVM 15.0.6, 128 bits)",
  "Mali-G52", "ANGLE (Intel, Mesa Intel(R) UHD Graphics 620 (KBL GT2), OpenGL 4.6)", ""].map(L.family);
const box = (family, extra) => Object.assign({ webgl1: family !== "none", software: family === "software", family, renderer: family }, extra || {});
const pick = (p, b) => { const r = L.plan(p, b); return r.mode + " " + r.rung + "/" + r.top; };
out.plans = {
  pi3: pick(box("pi3"), { draws: 32, fill: 2, cpu: 95 }), pi3slow: pick(box("pi3"), { draws: 4, fill: 0.25, cpu: 120 }),
  pi4: pick(box("pi4"), { draws: 128, fill: 4, cpu: 40 }), pi5: pick(box("pi5"), { draws: 256, fill: 8, cpu: 20 }),
  software: pick(box("software"), { cpu: 30 }), none: pick(box("none"), { cpu: 150 }), desktop: pick(box("desktop"), { draws: 1024, fill: 64, cpu: 5 }),
  pi3strong: pick(box("pi3"), { draws: 1024, fill: 64, cpu: 60 })
};
out.ladder = L.LADDER.gl;
out.sizes = [[1080, 360], [1080, 540], [1080, 270], [1080, 216], [720, 360], [720, 540], [2160, 360], [1080, 1080]].map(a => L.wholeSize(a[0], a[1]));
// the governor: frames at 60 fps hold; late ones step it down; a busy game drops to a 30 fps rung at once
const lad = L.LADDER.gl, g = new L.Governor(lad, 5, 8), steps = [];
let t = 10000;
for (let i = 0; i < 400; i++) { t += 1000 / 60; g.tick(t); g.work(2); }
steps.push(g.rung);
for (let i = 0; i < 300; i++) { t += i % 2 ? 1000 / 60 : 50; g.tick(t); g.work(4); }
steps.push(g.rung);
const b = new L.Governor(lad, 5, 8);
for (let i = 0; i < 400; i++) { t += i % 3 ? 1000 / 60 : 45; b.tick(t); b.work(20); }
steps.push(b.rung, lad[b.rung].fps);
out.gov = steps;
// a box's every face points out
const m = new L.Mesh(); m.at(3, 0, -2, 0.7); m.box(0, 0, 0, 2, 3, 4, 0xffffff);
let outward = 0; for (let i = 0; i < m.n; i += 3) {
  let cx = 0, cy = 0, cz = 0; for (let k = 0; k < 3; k++) { cx += m.f[(i + k) * 5] / 3; cy += m.f[(i + k) * 5 + 1] / 3; cz += m.f[(i + k) * 5 + 2] / 3; }
  const o = (i + 0) * 20; if (m.i8[o + 12] * (cx - 3) + m.i8[o + 13] * (cy - 1.5) + m.i8[o + 14] * (cz + 2) > 0) outward++;
}
out.mesh = [m.n / 3, outward];
const P = new L.Path([[0, 0], [100, 0], [100, 100], [0, 100]]), at = new Float32Array(5);
P.at(P.s[P.knots[2]], at); out.path = [P.knots.length, Math.round(at[0]), Math.round(at[1]), Math.round(P.len)];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["family"], ["pi3", "pi4", "pi5", "pi4", "software", "software", "mobile", "desktop", "none"])
        p = out["plans"]
        self.assertEqual(p["pi3"], "gl 4/5")                             # a Pi 3's GPU: the light look at 360 lines and 60 a second
        self.assertEqual(p["pi3slow"], "gl 2/5")                         # slow in the test: the smallest picture, still at 60
        self.assertEqual(p["pi3strong"], "gl 4/5")                       # a strong test never lifts a Pi off its own kind's rungs
        self.assertEqual(p["pi4"], "gl 6/7")                             # the full look from a Pi 4
        self.assertEqual(p["pi5"], "gl 7/8")
        self.assertTrue(p["software"].startswith("flat "))               # no real GPU: the 2D renderer
        self.assertTrue(p["none"].startswith("flat "))
        self.assertTrue(p["desktop"].startswith("gl 8"))
        lad = out["ladder"]                                              # pixels are given up before frames
        self.assertEqual([r["fps"] for r in lad[2:]], [60] * (len(lad) - 2))
        self.assertEqual([lad[0]["fps"], lad[1]["fps"]], [30, 30])
        self.assertEqual(lad[1]["h"], lad[4]["h"])                       # when frames go, they go at the good picture first
        self.assertEqual([r["h"] for r in lad[2:]], sorted(r["h"] for r in lad[2:]))
        self.assertEqual([lad[4]["look"], lad[4]["mirror"] > 0, lad[6]["look"]], [0, True, 1])
        self.assertEqual(out["sizes"], [[360, 3], [540, 2], [270, 4], [216, 5], [360, 2], [720, 1], [360, 6], [1080, 1]])
        steady, late, busy, busy_fps = out["gov"]
        self.assertEqual(steady, 6)                                      # room to spare: up a rung (no further: it stays a while)
        self.assertEqual(busy, 1)                                        # (the good picture at 30, not the smallest)
        self.assertLess(late, steady)                                    # late frames: down
        self.assertEqual(busy_fps, 30)                                   # the game's own work fills a frame: 30 a second
        self.assertEqual(out["mesh"], [12, 12])
        self.assertEqual(out["path"], [4, 100, 100, 420])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_play_check_is_there(self):
        """tools/games-play.mjs, the play check: it parses, says what it does, and brings every game on the list into play
        (a game it can't start is played from its title, which finds little)."""
        play = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "games-play.mjs")
        r = subprocess.run(["node", "--check", play], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        said = subprocess.run(["node", play, "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(said.returncode, 0, said.stderr)
        for words in ("Sofa phone controller N", "taken away", "same player again", "games/shelf.js", "never a Pi's", "--mins", "left running"):
            self.assertIn(words, said.stdout)
        with open(play, encoding="utf-8") as f:
            src = f.read()
        enter = src[src.index("const ENTER = {"):src.index("};", src.index("const ENTER = {"))]
        for g in CATALOG["games"]:
            self.assertTrue(('"%s":' % g["id"]) in enter or ("%s:" % g["id"]) in enter, g["id"])

    def test_the_bench_is_there(self):
        """tools/games-bench.mjs, the measure of the page games: it parses, says what it is, and what it can't be."""
        bench = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "games-bench.mjs")
        r = subprocess.run(["node", "--check", bench], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        said = subprocess.run(["node", bench, "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(said.returncode, 0, said.stderr)
        for words in ("--box", "pi3", "What it cannot do: be a Pi", "Every number it prints is from this computer"):
            self.assertIn(words, said.stdout)
        with open(bench, encoding="utf-8") as f:
            src = f.read()
        for scene in ("tidewing", "ironmaw"):                            # the two the owner named, their heavy scenes
            self.assertIn(scene + ": [", src)
        self.assertIn("benchMain", src)                                  # (GLSL keeps names with two underscores for
        self.assertNotIn("__main", src)                                  # itself: a counter named that way broke every shader)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_kit_sheet_is_there(self):
        """tools/kit-sheet.mjs pictures the kit from the maker's own list: it parses and says what it takes."""
        sheet = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "kit-sheet.mjs")
        r = subprocess.run(["node", "--check", sheet], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        said = subprocess.run(["node", sheet, "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(said.returncode, 0, said.stderr)
        for words in ("--root", "--things", "--details", "--light", "--row", "never how fast a box draws it"):
            self.assertIn(words, said.stdout)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_look_bench_is_there(self):
        """tools/look-bench.mjs pictures a game the same way each time: it parses, says what it can't be, and each of
        its place lists is for a game there is, every place with somewhere to stand."""
        tools = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools")
        bench = os.path.join(tools, "look-bench.mjs")
        r = subprocess.run(["node", "--check", bench], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        said = subprocess.run(["node", bench, "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(said.returncode, 0, said.stderr)
        for words in ("--root", "--rungs", "--gpu on,off", "swiftshader", "--sets", "--clip", "What it cannot do: be a Pi"):
            self.assertIn(words, said.stdout)
        with open(os.path.join(tools, "look-places.json"), encoding="utf-8") as f:
            places = json.load(f)
        games = [k for k in places if k != "about"]
        self.assertTrue(games)
        for game in games:
            spec = places[game]
            self.assertTrue(os.path.isfile(os.path.join(BOX, "games", game, "index.html")), game)
            self.assertTrue(spec["ready"] and spec["places"], game)
            ids = [p["id"] for p in spec["places"]]
            self.assertEqual(len(ids), len(set(ids)), game)
            for p in spec["places"]:
                self.assertTrue(p["name"] and p["run"] and p["set"], p["id"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_second_way_to_draw(self):
        """Made for a Pi 3's GPU: a still world's light is worked out once and kept in its colours (shadows too, and
        what glows left alone), a chunk's glowing things go in with the rest, high ground behind its cliffs is big
        triangles and nothing is built under the water, the sky's dome stops at the horizon, see-through things are
        written without a call's worth of garbage, and what's written on the screen is a list of quads."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
const light = { sun: [0, 1, 0], sunCol: 0x808080, amb: 0x404040, ground: 0x202020 };
const col = (m, i) => [m.u8[i * 20 + 16], m.u8[i * 20 + 17], m.u8[i * 20 + 18], m.i8[i * 20 + 15]];
const m = new L.Mesh(); m.at(0, 0, 0);
m.quad(-1, 0, 1, 1, 0, 1, 1, 0, -1, -1, 0, -1, 0xc86432, 0, -1, 0);      // facing up: the sky's light and the sun's
m.quad(9, 0, 1, 11, 0, 1, 11, 0, -1, 9, 0, -1, 0xc86432, 10, -1, 0);     // the same, where the shade says no sun reaches
m.glow = 127; m.quad(-1, 5, 1, 1, 5, 1, 1, 5, -1, -1, 5, -1, 0x39ff88, 0, 4, 0); m.glow = 0;   // its own light
m.alpha = 254; m.quad(-1, 7, 1, 1, 7, 1, 1, 7, -1, -1, 7, -1, 0xff2e88, 0, 6, 0); m.alpha = 255;  // (the old way to say so)
m.light(light, { shade: (x) => x > 5 ? 0 : 1 });
out.lit = [col(m, 0), col(m, 6), col(m, 12), col(m, 18)];
m.quad(-1, 9, 1, 1, 9, 1, 1, 9, -1, -1, 9, -1, 0x646464, 0, 8, 0); m.light(light);   // built after: lit by the next call, the rest not lit twice
out.again = [col(m, 0), col(m, 24)];
m.s[0] = 1.5; m.s[1] = 2.5; m.s[2] = -3.5; m.v(1, 2, 3, 200, 127);
out.v = [m.f[(m.n - 1) * 5], m.f[(m.n - 1) * 5 + 1], m.f[(m.n - 1) * 5 + 2], m.u8[(m.n - 1) * 20 + 19], m.i8[(m.n - 1) * 20 + 15]];
// a chunk: baked, its glowing things in with the rest
const ch = new L.Chunks(64, 32);
ch.mesh(0, 0).at(0, 0, 0).quad(-1, 0, 1, 1, 0, 1, 1, 0, -1, -1, 0, -1, 0xc86432, 0, -1, 0);
ch.mesh(0, 0, "glow").at(0, 0, 0).quad(-1, 3, 1, 1, 3, 1, 1, 3, -1, -1, 3, -1, 0x39ff88, 0, 2, 0);
const sent = []; ch.upload({ upload: mm => { sent.push(mm); return { n: mm.n, x: 0, y: 0, z: 0, r: 1 }; }, free() {} }, { light });
out.chunk = [ch.baked, sent.length, sent[0].n, col(sent[0], 0), col(sent[0], 6)];
// a tableland: 30 high behind a cliff, the sea round it
const land = new L.Land(256, 32, -6).fill((x, z) => Math.max(Math.abs(x), Math.abs(z)) < 80 ? 30 + Math.sin(x * 0.3) : -6);
const count = o => { const c = new L.Chunks(256, 128); land.mesh(c, () => 0x808080, 0, "base", o); let n = 0, low = 0; c.each(q => { n += q.base.n / 3; for (let i = 0; i < q.base.n; i += 3) if (Math.max(q.base.f[i * 5 + 1], q.base.f[i * 5 + 6], q.base.f[i * 5 + 11]) < -0.3) low++; }); return [n, low]; };
const inner = land.inner({ above: 8, drop: 8 });
out.land = [count(), count({ coarse: inner, under: 0.3 }), inner.reduce((a, b) => a + b, 0), inner[16 * 32 + 16], inner[16 * 32 + 7]];
const dome = L.Kit.dome(); let lowest = 1e9, us = new Set(); for (let i = 0; i < dome.n; i++) { lowest = Math.min(lowest, dome.f[i * 5 + 1]); us.add(dome.u8[i * 20 + 16]); }
out.dome = [dome.n, lowest >= -1e-6, us.has(0) && us.has(255), L.Kit.skyV(0), L.Kit.skyV(Math.PI / 2)];
// a wake: never past the mesh's room, fading to nothing
const tr = new L.Trail(22, 0.01); for (let i = 0; i < 30; i++) tr.step(0.02, i * 2, 0, 1);
const wk = new L.Mesh(60); tr.wake(wk, 0.06, 0xffffff, 0.9, 0.2, 255, 127);
const big = new L.Mesh(2000); tr.wake(big, 0.06, 0xffffff, 0.9, 0.2, 255, 127);
out.wake = [wk.n <= 60, wk.cap, big.n > 200, big.u8[19] > big.u8[(big.n - 18) * 20 + 19], big.i8[15]];
// what's written on the screen
const ui = new L.UI(); ui.begin(640, 360);
ui.rect(0, 0, 10, 10, 0xff2e88, 0.5); ui.hold();
const x1 = ui.text("LAP 1/3", 10, 20, 2, 0xefe6d2);
out.ui = [ui.n, x1 - 10 - 2, ui.width("LAP 1/3", 2), ui.q[16 + 12], ui.q[12]];
ui.rewind(); out.ui.push(ui.n); ui.text("go", 0, 0, 1, 0x39ff88, 1, 0, 0x0b0d10); out.ui.push(ui.n);
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        sun, shade, glow, old = out["lit"]
        self.assertEqual(sun, [150, 75, 37, 0])                          # 200 100 50 × (the sky's 0.25 + the sun's 0.5)
        self.assertEqual(shade, [50, 25, 12, 0])                         # in shadow: the sky's light alone
        self.assertEqual(glow, [0x39, 0xff, 0x88, 127])                  # what glows is left as it is
        self.assertEqual(old, [0xff, 0x2e, 0x88, 127])
        self.assertEqual(out["again"], [[150, 75, 37, 0], [75, 75, 75, 0]])
        self.assertEqual(out["v"], [1.5, 2.5, -3.5, 200, 127])
        baked, meshes, verts, base, lamp = out["chunk"]
        self.assertEqual((baked, meshes, verts), (True, 1, 12))          # one mesh a chunk: its lamp went in with its ground
        self.assertEqual((base, lamp), ([150, 75, 37, 0], [0x39, 0xff, 0x88, 127]))
        (fine, _), (coarse, under), marked, middle, rim = out["land"]
        self.assertLess(coarse, fine * 0.7)                              # the tableland's top: big triangles (its rim stays fine)
        self.assertEqual(under, 0)                                       # nothing built under the water
        self.assertGreater(marked, 100)
        self.assertEqual((middle, rim), (1, 0))                          # (its middle, not the ground by its cliff)
        self.assertEqual(out["dome"], [24 * 8 * 6, True, True, 1, 0])    # down to the horizon and no further
        fits, cap, drew, fades, add = out["wake"]
        self.assertEqual((fits, cap, drew, fades, add), (True, 60, True, True, 127))
        quads, width, measured, colour, held_colour, rewound, shaded = out["ui"]
        self.assertEqual((quads, rewound, shaded), (1 + 6, 1, 1 + 4))    # a quad a letter (none for the space); the held part stays; a shade doubles them
        self.assertEqual(width, measured)
        self.assertEqual((colour, held_colour), (0xefe6d2, 0xff2e88))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_land_with_height(self):
        """Land (E4): a height anywhere (smooth between the grid's corners, the edge's past it), which way it rises,
        triangles only where it's near or above the water, every one facing up, and banks where it leaves the water,
        each facing the water."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
const land = new L.Land(64, 8, -4).fill((x, z) => 10 - Math.hypot(x, z) * 0.5);   // a cone: 10 high, at the water 20 out
out.at = [land.at(0, 0), land.at(20, 0), land.at(4, 4), land.at(100, 100)].map(v => Math.round(v * 100) / 100);
const s = land.slope(10, 0, [0, 0]); out.slope = s.map(v => Math.round(v * 100) / 100);
let tris = 0, up = 0, top = -1e9; land.each(() => 0x808080, 0, 2, (ax, ay, az, bx, by, bz, cx, cy, cz, c, nx, ny) => { tris++; if (ny > 0) up++; top = Math.max(top, ay, by, cy); });
out.tris = [tris, up, top];
const ch = new L.Chunks(64, 32); land.mesh(ch, () => 0x808080, 0); let verts = 0; ch.each(c => verts += c.base.n); out.mesh = verts === tris * 3;
const banks = land.banks(() => 0x808080, 0);
out.banks = [banks.length > 0, banks.every(b => b.nx * b.x + b.nz * b.z > 0), banks.every(b => Math.abs(land.at((b.ax + b.bx) / 2, (b.az + b.bz) / 2)) < 0.6)];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["at"][:2], [10, 0])
        self.assertAlmostEqual(out["at"][2], 10 - (32 ** 0.5) * 0.5, delta=0.6)   # (between corners: near the cone)
        self.assertLess(out["at"][3], -10)                               # past the edge: the corner's own height
        self.assertEqual(out["slope"], [-0.5, 0])                        # it falls away from the middle
        tris, up, top = out["tris"]
        self.assertEqual(tris, up)
        self.assertTrue(0 < tris < 2 * 8 * 8)                            # the cells near the shore and above it, not the deep water's
        self.assertEqual(top, 10)
        self.assertTrue(out["mesh"])
        self.assertEqual(out["banks"], [True, True, True])               # on the waterline, facing out to the water

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_trees_grown_by_rules(self):
        """Kit.tree (1.1.96): the same seed grows the same tree and another seed another; every kind builds at every
        detail, with more triangles the higher; it stands on its foot, inside the crown it says it has; fruit goes
        into the glow mesh; nothing it builds is NaN; the mesh's own jitter is left as it was."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, K = L.Kit, out = { kinds: {} };
const grow = (o, glow) => { const m = new L.Mesh(64); m.jit = 0.03; const c = K.tree(m, glow || null, 0, 0, 0, 0, 1, o); return { m, c }; };
const bytes = m => Buffer.from(m.buf, 0, m.n * 20).toString("hex");
const a = grow(Object.assign({}, K.TREES.oak, { seed: 5, detail: 2 })), b = grow(Object.assign({}, K.TREES.oak, { seed: 5, detail: 2 })), c = grow(Object.assign({}, K.TREES.oak, { seed: 6, detail: 2 }));
out.same = bytes(a.m) === bytes(b.m); out.other = bytes(a.m) !== bytes(c.m); out.jit = a.m.jit;
for (const k of Object.keys(K.TREES)) {
  const row = [];
  for (const d of [0, 1, 2]) {
    const t = grow(Object.assign({}, K.TREES[k], { seed: 3, detail: d })), o = K.TREES[k], f = t.m.f;
    let bad = 0, low = 1e9, high = -1e9, far = 0;
    for (let i = 0; i < t.m.n; i++) { const x = f[i * 5], y = f[i * 5 + 1], z = f[i * 5 + 2]; if (!(isFinite(x) && isFinite(y) && isFinite(z))) bad++; if (y < low) low = y; if (y > high) high = y; far = Math.max(far, Math.hypot(x - (o.lean || 0) * 0, z)); }
    row.push({ tris: t.m.n / 3, bad, low, high, far, crown: t.c, lean: o.lean || 0 });
  }
  out.kinds[k] = row;
}
const g = new L.Mesh(16), fr = grow(Object.assign({}, K.TREES.oak, { seed: 2, detail: 1, fruit: { col: 0xff4a5a, n: 6 } }), g), gem = new L.Mesh(16);
grow(Object.assign({}, K.TREES.oak, { seed: 2, detail: 1, fruit: { col: [1, 2], n: 5, gem: true } }), gem);
out.fruit = [g.n / 3, gem.n / 3, fr.m.n === grow(Object.assign({}, K.TREES.oak, { seed: 2, detail: 1 })).m.n];
// placed, turned and sized: the same tree, moved
const far = new L.Mesh(64); K.tree(far, null, 10, 2, -4, 1.3, 2, Object.assign({}, K.TREES.fir, { seed: 3, detail: 1 }));
const near = grow(Object.assign({}, K.TREES.fir, { seed: 3, detail: 1 })).m; let hi = -1e9, hi0 = -1e9;
for (let i = 0; i < far.n; i++) { hi = Math.max(hi, far.f[i * 5 + 1]); hi0 = Math.max(hi0, near.f[i * 5 + 1]); }
out.placed = [far.n === near.n, Math.abs((hi - 2) - hi0 * 2) < 1e-3];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["same"]); self.assertTrue(out["other"])
        self.assertAlmostEqual(out["jit"], 0.03)
        self.assertEqual(sorted(out["kinds"]), ["birch", "crooked", "dead", "fir", "oak"])
        for kind, rows in out["kinds"].items():
            self.assertLess(rows[0]["tris"], rows[1]["tris"], kind); self.assertLess(rows[1]["tris"], rows[2]["tris"], kind)
            self.assertLess(rows[0]["tris"], 70, kind)                   # the plainest: what a Pi 3 can stand in numbers
            self.assertLess(rows[2]["tris"], 500, kind)
            for row in rows:
                radius, start, _narrow, _at, tip = row["crown"]
                self.assertEqual(row["bad"], 0, kind)
                self.assertLess(row["low"], 0.01, kind)                  # its foot is in the ground, not over it
                self.assertLess(row["high"], tip + 0.6, kind); self.assertGreater(row["high"], start, kind)
                self.assertLess(row["far"], radius + row["lean"] + 0.9, kind)
        self.assertEqual(out["fruit"], [6 * 12, 5 * 8, True])            # six boxes, five gems; the leaves the same with or without
        self.assertEqual(out["placed"], [True, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_ground_shaded_smooth(self):
        """Land.part(…, {soft}) (1.1.88): the very corners part() makes, no more of them, each with its own normal and
        colour, the same in two chunks that share it; a cliff keeps its flat faces; what's laid with the ground's
        normal (Kit.lay's norm) is lit as the ground under it is."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
// rolling ground, and a cliff along x = 10 (6 high within a cell)
const land = new L.Land(40, 16, 0).fill((x, z) => 1.5 * Math.sin(x * 0.3) * Math.cos(z * 0.25) + (x > 10 ? 6 : 0));
const col = (h, steep) => steep > 0.5 ? 0x6a6058 : 0x4a7a36;
const verts = m => { const o = []; for (let i = 0; i < m.n; i++) { const q = i * 20; o.push({ p: [m.f[i * 5], m.f[i * 5 + 1], m.f[i * 5 + 2]], n: [m.i8[q + 12], m.i8[q + 13], m.i8[q + 14]], c: [m.u8[q + 16], m.u8[q + 17], m.u8[q + 18]] }); } return o; };
const flat = verts(land.part(new L.Mesh(), 0, 0, 16, 16, col)), soft = verts(land.part(new L.Mesh(), 0, 0, 16, 16, col, { soft: true }));
const key = v => v.p.map(x => x.toFixed(3)).join(",");
out.same = [flat.length, soft.length, JSON.stringify(flat.map(key).sort()) === JSON.stringify(soft.map(key).sort())];
let up = 0, steepFlat = 0, steep = 0, smoothOnes = 0;
for (let t = 0; t < soft.length; t += 3) {
  const [a, b, c] = [soft[t], soft[t + 1], soft[t + 2]], u = [b.p[0] - a.p[0], b.p[1] - a.p[1], b.p[2] - a.p[2]], v = [c.p[0] - a.p[0], c.p[1] - a.p[1], c.p[2] - a.p[2]];
  const nx = u[1] * v[2] - u[2] * v[1], ny = u[2] * v[0] - u[0] * v[2], nz = u[0] * v[1] - u[1] * v[0], l = Math.hypot(nx, ny, nz);
  if (ny > 0) up++;
  const same = JSON.stringify(a.n) === JSON.stringify(b.n) && JSON.stringify(b.n) === JSON.stringify(c.n);
  if (1 - ny / l > 0.5) { steep++; if (same) steepFlat++; } else if (!same) smoothOnes++;
}
out.faces = [up * 3 === soft.length, steep > 0, steepFlat === steep, smoothOnes > 0];
// two chunks side by side: the corners on their shared edge alike in both
const left = verts(land.part(new L.Mesh(), 0, 0, 8, 8, col, { soft: true })), right = verts(land.part(new L.Mesh(), 8, 0, 16, 8, col, { soft: true }));
const at = (vs, x) => { const o = new Map(); for (const v of vs) if (Math.abs(v.p[0] - x) < 1e-6) o.set(v.p[2].toFixed(3), JSON.stringify([v.n, v.c])); return o; };
const A = at(left, -20 + 8 * 2.5), B = at(right, -20 + 8 * 2.5);
let agree = A.size > 0; for (const [k, v] of A) if (B.get(k) !== v) agree = false;
out.seam = agree;
// a corner's normal is Land.norm's there
const nv = [0, 0, 0], v0 = soft.find(v => Math.abs(v.p[0] - 0) < 1e-6 && Math.abs(v.p[2] - 0) < 1e-6);
land.norm(0, 0, nv); out.norm = [Math.round(nv[0] * 127) === v0.n[0], Math.round(nv[1] * 127) === v0.n[1], Math.round(nv[2] * 127) === v0.n[2]];
// laid with the ground's normal: as many triangles, each corner the ground's normal and its own colour
const P = [-3, -3, 3, -3, 3, 3, -3, 3], on = (x, z) => land.on(x, z), shade = (x, z) => x < 0 ? 0x303030 : 0x909090;
const plain = L.Kit.lay(new L.Mesh(), P, on, shade, 0.03), lit = verts(L.Kit.lay(new L.Mesh(), P, on, shade, 0.03, 0, (x, z, o) => land.norm(x, z, o)));
let ok = true, cols = new Set();
for (const v of lit) { land.norm(v.p[0], v.p[2], nv); if (Math.abs(Math.round(nv[1] * 127) - v.n[1]) > 1) ok = false; cols.add(v.c[0]); }
out.laid = [plain.n === lit.length, ok, cols.size === 2];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        flat_n, soft_n, same = out["same"]
        self.assertEqual((flat_n, soft_n, same), (16 * 16 * 6, 16 * 16 * 6, True))   # the same corners, as many
        self.assertEqual(out["faces"], [True, True, True, True])         # all facing up; the cliff's flat, the rest smooth
        self.assertTrue(out["seam"])                                     # two chunks give a shared corner the same light
        self.assertEqual(out["norm"], [True, True, True])
        self.assertEqual(out["laid"], [True, True, True])


class TheRaycaster(unittest.TestCase):
    """Low3D's Ray: worlds on a grid drawn a pixel at a time (Ironmaw's), the same on every box."""
    GAMES = os.path.join(BOX, "games")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_it_draws_and_things_move_in_it(self):
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
const ramps = []; for (let r = 0; r < 16; r++) ramps.push([40 + r * 12, 60 + r * 8, 80 + r * 5]);
const pal = new L.Palette(ramps, [14, 15]);
out.glowFull = pal.cmap[(0 << 8) | (14 * 16 + 10)] === pal.cmap[(31 << 8) | (14 * 16 + 10)];   // glowing colours ignore the dark
out.darkIsDark = pal.cmap[(0 << 8) | (3 * 16 + 10)] !== pal.cmap[(31 << 8) | (3 * 16 + 10)];
out.nearNotGlow = !pal.full[pal.near(255, 140, 40)];
// a room 8 x 6: walls round, a step in the middle, the sky over the far half, a door shut in the wall
const m = new L.RayMap(8, 6);
for (let y = 0; y < 6; y++) for (let x = 0; x < 8; x++) { const i = y * 8 + x; if (x === 0 || y === 0 || x === 7 || y === 5) { m.solid[i] = 1; m.wtex[i] = 1; } else { m.ftex[i] = 2; m.ctex[i] = x > 4 ? 255 : 3; m.ceil[i] = 1.2; m.light[i] = 24; } }
m.floor[3 * 8 + 3] = 0.3; m.stex[3 * 8 + 3] = 4;
const T = (k) => L.Tex.make(() => k * 16 + 8);
const ray = new L.Ray(pal); ray.tex = [T(0), T(1), T(2), T(3), T(4)]; ray.sky = { w: 4, h: 4, px: new Uint8Array(16).fill(15 * 16 + 8) };
const W = 64, H = 36, buf = new Uint32Array(W * H); ray.size(W, H, buf);
ray.render(m, { x: 1.5, y: 2.5, z: 0.5, a: 0, pitch: 0, fov: 1.6 });
const at = (x, y) => buf[y * W + x], idxOf = (c) => { for (let L2 = 0; L2 < 32; L2++) for (let i = 0; i < 256; i++) if (pal.cmap[(L2 << 8) | i] === c) return i >> 4; return -1; };
out.wall = idxOf(at(32, 18));                     // straight ahead, at eye height: the far wall
out.floor = idxOf(at(32, 35));                    // down at the bottom: the floor
out.ceiling = idxOf(at(8, 0));                    // top left, over the near half: the ceiling
const depthAhead = ray.depth[18 * W + 32];
ray.render(m, { x: 4.6, y: 2.5, z: 0.5, a: 0, pitch: 0, fov: 1.6 }); out.sky = idxOf(at(32, 1));   // looking over the open half: the sky above it
ray.render(m, { x: 1.5, y: 2.5, z: 0.5, a: 0, pitch: 0, fov: 1.6 });
out.depth = depthAhead > 4 && depthAhead < 7;
let painted = 0; for (let i = 0; i < W * H; i++) if (buf[i]) painted++; out.painted = painted === W * H;
// sight lines, walking, the way round
out.see = [m.see(1.5, 2.5, 0.5, 6.5, 2.5, 0.5), m.see(1.5, 2.5, 0.5, 9, 2.5, 0.5), m.see(1.5, 3.5, 0.1, 5.5, 3.5, 0.1)];   // clear; through a wall; low, across the step
const b = { x: 1.5, y: 1.5, z: 0 }; m.move(b, -1, 0, 0.2, 0.35, 0.6); out.blocked = b.x > 1.15;
const s = { x: 2.6, y: 3.5, z: 0 }; m.move(s, 0.6, 0, 0.2, 0.35, 0.6); out.stepUp = s.x > 3;
m.floor[3 * 8 + 3] = 0.6; const t = { x: 2.6, y: 3.5, z: 0 }; m.move(t, 0.6, 0, 0.2, 0.35, 0.6); out.tooHigh = t.x < 2.9;
const fl = m.flow(6.5, 4.5, 0.35, 0.6); out.flow = [fl[1 * 8 + 1], fl[3 * 8 + 3]];
m.ceil[2 * 8 + 4] = 0; const shut = m.flow(6.5, 2.5, 0.35, 0.6), through = new Uint8Array(48); through[2 * 8 + 4] = 1;
out.door = [shut[2 * 8 + 4], m.flow(6.5, 2.5, 0.35, 0.6, through)[2 * 8 + 4]];
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["glowFull"] and out["darkIsDark"] and out["nearNotGlow"])
        self.assertEqual((out["wall"], out["floor"], out["ceiling"], out["sky"]), (1, 2, 3, 15))
        self.assertTrue(out["depth"] and out["painted"])
        self.assertEqual(out["see"], [True, False, False])
        self.assertTrue(out["blocked"] and out["stepUp"] and out["tooHigh"])
        self.assertEqual(out["flow"][0], 8)                              # 5 across and 3 up, a step at a time
        self.assertEqual(out["flow"][1], -1)                             # the step's now too high to walk up
        self.assertEqual(out["door"][0], -1)                             # a shut door blocks the way
        self.assertGreater(out["door"][1], 0)                            # unless walkers may open it

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_coloured_light_marks_and_walls_you_see_through(self):
        """A cell's tint picks its own colormap (glowing colours stay as they are); marks are stamped into copies of a
        wall's face or a floor's texture, the oldest copy given back when the pool is full; a see-through wall is drawn
        over what's behind it, blocks walking and the way round, but not sight; a line says which face it hit."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
const ramps = []; for (let r = 0; r < 16; r++) ramps.push([40 + r * 12, 60 + r * 8, 80 + r * 5]);
const pal = new L.Palette(ramps, [14, 15]); pal.tints([[1.4, 0.6, 0.4]]); pal.maps(0, 0);
out.tinted = pal.cmap.length === 2 * 8192 && pal.cmap[8192 + (31 << 8) + 3 * 16 + 10] !== pal.cmap[(31 << 8) + 3 * 16 + 10];
out.glowSame = pal.cmap[8192 + (10 << 8) + 14 * 16 + 9] === pal.cmap[(10 << 8) + 14 * 16 + 9];
const m = new L.RayMap(8, 6);
for (let y = 0; y < 6; y++) for (let x = 0; x < 8; x++) { const i = y * 8 + x; if (x === 0 || y === 0 || x === 7 || y === 5) { m.solid[i] = 1; m.wtex[i] = 1; } else { m.ftex[i] = 2; m.ctex[i] = 3; m.ceil[i] = 1.2; m.light[i] = 31; } }
const T = (k) => L.Tex.make(() => k * 16 + 8);
const bars = L.Tex.mask((u, v) => (u & 15) < 4 ? 5 * 16 + 8 : 0);
const ray = new L.Ray(pal); ray.tex = [T(0), T(1), T(2), T(3), bars];
const W = 64, H = 36, buf = new Uint32Array(W * H); ray.size(W, H, buf);
const cam = { x: 1.5, y: 2.5, z: 0.5, a: 0, pitch: 0, fov: 1.6 };
ray.render(m, cam); const plain = buf.slice();
for (let i = 0; i < 48; i++) m.tint[i] = 1;
ray.render(m, cam); let changed = 0; for (let i = 0; i < W * H; i++) if (buf[i] !== plain[i]) changed++;
out.tintDraws = changed > W * H * 0.5;
m.tint.fill(0);
// marks: a hole in the far wall where a line straight ahead hits it, a scorch on the floor
const t = m.trace(1.5, 2.5, 0.5, 9, 2.5, 0.5); out.hit = [m.hitI === 2 * 8 + 7, m.hitFace];
const marks = new L.Marks(ray, m, 4);
marks.wall(m.hitI, m.hitFace, 1.5 + 7.5 * t, 2.5, 0.5, { r: 6, kind: "hole" });
out.wallMarked = m.wdec[(2 * 8 + 7) * 4 + 0] > 0;
marks.floor(3.5, 3.5, { r: 40, kind: "scorch" });
let floors = 0; for (let i = 0; i < 48; i++) if (m.fdec[i]) floors++;
out.floorCells = floors;                                   // (a scorch 40 texels across reaches its neighbours)
ray.render(m, cam); let marked = 0; for (let i = 0; i < W * H; i++) if (buf[i] !== plain[i]) marked++;
out.marksDrawn = marked > 0;
out.pool = marks.tex.length - 1;                           // never more copies than it was given
// a row of bars across the room at x = 4: drawn, blocking, seen through
for (let y = 1; y < 5; y++) m.mask[y * 8 + 4] = 4;
m.wdec.fill(0); m.fdec.fill(0);
ray.render(m, cam);
const barCols = new Set(); for (let L2 = 0; L2 < 32; L2++) barCols.add(pal.cmap[(L2 << 8) + 5 * 16 + 8]);
out.barsDrawn = (() => { let n = 0; for (let i = 0; i < W * H; i++) if (barCols.has(buf[i])) n++; return n > 20; })();
const b = { x: 3.5, y: 2.5, z: 0 }; m.move(b, 0.9, 0, 0.2, 0.35, 0.6); out.blocked = b.x < 4;
out.seeThrough = m.see(1.5, 2.5, 0.5, 6.5, 2.5, 0.5);
out.noWay = m.flow(6.5, 2.5, 0.35, 0.6)[2 * 8 + 1];
out.helpers = typeof L.helpersFor({ cores: 4 }) === "number" && L.helpersFor({ cores: 4 }) === 2 && L.helpersFor({ cores: 2 }) === 0;
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["tinted"] and out["glowSame"] and out["tintDraws"])
        self.assertEqual(out["hit"], [True, 0])                          # the far wall's west face
        self.assertTrue(out["wallMarked"] and out["marksDrawn"])
        self.assertGreater(out["floorCells"], 1)
        self.assertLessEqual(out["pool"], 4)
        self.assertTrue(out["barsDrawn"] and out["blocked"] and out["seeThrough"])
        self.assertEqual(out["noWay"], -1)                               # the bars close the room in two
        self.assertTrue(out["helpers"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_software_picture_gives_up_pixels_before_frames(self):
        """The software-drawn ladder: every rung but the lowest two holds 60 frames a second, and each asks more of the
        processor than the one under it; a Pi 3 starts at 240 x 135 and is shown on 640 x 360; a player can hold the
        picture's size, its rate, or both; far off, a texture goes over to smaller selves that don't crawl."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {}, lad = L.LADDER.ray;
out.rates = lad.map(r => r.fps); out.work = lad.map(r => r.h * r.h * r.fps);
out.glow = lad.map(r => r.glow);
const box = (family, cores, soft) => ({ family, cores, webgl1: true, software: !!soft });
const pl = (p, cpu) => { const r = L.planRay(p, { cpu }); return [lad[r.rung].h, lad[r.rung].fps, lad[r.top].h, r.show, r.fx, r.helpers]; };
out.pi3 = pl(box("pi3", 4), 95); out.pi3fast = pl(box("pi3", 4), 20); out.pi3slow = pl(box("pi3", 4), 400);
out.pi4 = pl(box("pi4", 4), 45); out.desk = pl(box("desktop", 8), 4); out.soft = pl(box("desktop", 8, true), 4);
out.heldSize = L.heldRay(135, 0); out.heldRate = L.heldRay(0, 30).map(r => [r.h, r.fps]); out.heldBoth = L.heldRay(180, 60); out.heldNone = L.heldRay(0, 0);
// smaller selves: a fine checker of two shades goes to one colour of the same ramp; a block a quarter light stays a light
const ramps = []; for (let r = 0; r < 16; r++) ramps.push([40 + r * 12, 60 + r * 8, 80 + r * 5]);
const pal = new L.Palette(ramps, [14, 15]); pal.maps(0, 0);
const ray = new L.Ray(pal), W = 96, H = 54, buf = new Uint32Array(W * H); ray.size(W, H, buf);
const checker = L.Tex.make((u, v) => 3 * 16 + ((u + v) & 1 ? 4 : 12));
const lamps = L.Tex.make((u, v) => (u & 3) === 0 && (v & 3) === 0 ? 14 * 16 + 12 : (u & 3) < 2 && (v & 3) < 2 ? 14 * 16 + 12 : 2 * 16 + 5);
const m = new L.RayMap(24, 5);
for (let y = 0; y < 5; y++) for (let x = 0; x < 24; x++) { const i = y * 24 + x; if (x === 0 || y === 0 || x === 23 || y === 4) { m.solid[i] = 1; m.wtex[i] = 1; } else { m.ftex[i] = 2; m.ctex[i] = 3; m.ceil[i] = 1; m.light[i] = 31; } }
ray.tex = [checker, checker, checker, lamps]; ray.dim = 0;
const cam = { x: 1.5, y: 2.5, z: 0.5, a: 0, pitch: 0, fov: 1.6 };
const colours = () => { const far = new Set(); for (let y = 29; y < 33; y++) for (let x = 30; x < 66; x++) far.add(buf[y * W + x]); return far.size; };
ray.far = 0; ray.render(m, cam); ray.flush(); out.crawl = colours();
ray.far = 1; ray.render(m, cam); ray.flush(); out.calm = colours();
const sm = ray.core.smaller(checker);
out.levels = sm.length; out.one = new Set(sm[1]).size; out.sameRamp = sm[1][0] >> 4; out.between = (sm[1][0] & 15) > 4 && (sm[1][0] & 15) < 12; out.sized = sm.every(a => a.length === 4096);
const sl = ray.core.smaller(lamps); out.lampStays = pal.full[sl[2][0]] === 1; out.kept = checker.m === sm;
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["rates"][:2], [30, 30])
        self.assertTrue(all(f == 60 for f in out["rates"][2:]), out["rates"])
        self.assertEqual(out["work"], sorted(out["work"]))                # each rung more work than the last
        self.assertEqual(len(set(out["work"])), len(out["work"]))
        self.assertEqual(out["pi3"], [135, 60, 180, 360, True, 2])        # a Pi 3: 240 x 135 at 60, never over 320 x 180, on a 640 x 360 canvas
        self.assertEqual(out["pi3fast"][:3], [135, 60, 180])              # (a quick test doesn't lift it)
        self.assertEqual(out["pi3slow"][:2], [108, 60])                   # a slow one: the smallest picture, still at 60
        self.assertEqual(out["pi4"][3], 540)
        self.assertEqual((out["desk"][0], out["desk"][3]), (360, 1080))
        self.assertEqual((out["soft"][3], out["soft"][4]), (360, False))  # no GPU: nothing more is asked of the processor than the picture
        self.assertEqual([(r["h"], r["fps"]) for r in out["heldSize"]], [(135, 30), (135, 60)])
        self.assertEqual(out["heldRate"][0], [108, 30]); self.assertEqual(out["heldRate"][-1], [360, 30])
        self.assertTrue(all(f == 30 for _, f in out["heldRate"]))
        self.assertEqual([(r["h"], r["fps"]) for r in out["heldBoth"]], [(180, 60)])
        self.assertIsNone(out["heldNone"])
        self.assertEqual((out["levels"], out["one"], out["sameRamp"]), (5, 1, 3))
        self.assertTrue(out["between"] and out["sized"] and out["lampStays"] and out["kept"], out)
        self.assertGreater(out["crawl"], out["calm"])                     # far off: fewer colours fighting for a pixel
        self.assertLessEqual(out["calm"], 3)                              # (the floor, the ceiling, the wall at the end)

    def test_ironmaw_writes_on_its_own_canvas(self):
        """Nothing of Ironmaw's page lies over its picture (on a Pi 3 the browser puts such a layer together again at
        the TV's size every frame): its numbers, messages, map and flashes are the engine's UI list. Its options hold
        the picture's size and rate and turn the effects on and off, and a slow box starts on the light set."""
        with open(os.path.join(self.GAMES, "ironmaw", "index.html"), encoding="utf-8") as f:
            src = f.read()
        page = src[:src.index("<script>")]
        for gone in ('id="hud"', 'id="tint"', 'id="frost"', 'id="map"', 'id="msg"', 'id="center"', 'id="fps"', 'id="feed"', 'id="board"', "radial-gradient", "#ffd890"):
            self.assertNotIn(gone, src, gone)
        self.assertIn(".screen > * { will-change: transform; }", page)   # a menu's blocks: each a small layer of its own
        self.assertNotIn("background", page[page.index(".screen {"):page.index(".screen > *")])
        self.assertIn('id="picture"', page); self.assertIn('data-do="check"', page)
        for k in ("quality", "lines", "rate", "glow", "lights", "debris", "marks", "weather", "vig", "crisp", "cores", "fps"):
            self.assertRegex(src, r'\{ k: "%s", name: "' % k)
        self.assertIn("tune: () => TUNE", src)
        self.assertIn("const SETS = { light: {", src)
        self.assertIn("ui.begin(W, H)", src); self.assertIn("ui.hold()", src); self.assertIn("ui.rewind()", src)
        self.assertIn('if (still && frozen === still) return false;', src)   # under a menu the picture stands still: nothing drawn, nothing sent
        self.assertIn("E.tell()", src)

    def test_ironmaws_levels_can_be_played_through(self):
        """Each level: one start, every key before its door, the exit (or a great one) reached, every enemy and item
        reached, and nowhere you can step down into and not get out of. Walls you see through (H bars, _ railings,
        G windows, Z fences) are walls to walk into."""
        import re
        with open(os.path.join(self.GAMES, "ironmaw", "index.html"), encoding="utf-8") as f:
            html = f.read()
        block = html[html.index("const LEVELS = {"):html.index("};", html.index("const LEVELS = {"))]
        levels = {m.group(1): re.findall(r'"([^"]*)"', m.group(2)) for m in re.finditer(r"(\w+): \[(.*?)\]", block, re.S)}
        self.assertEqual(list(levels), ["intake", "refinery", "towers", "heart", "cryo", "mine", "pumps", "reactor", "engine"])
        order = html[html.index("const ORDER = ["):html.index("];", html.index("const ORDER = ["))]
        self.assertEqual(re.findall(r'id: "(\w+)"', order), list(levels))           # each map has its place, in order
        solid, masks, doors = set("#%&T|FRWXICKMP"), set("HGZ_"), {"D": None, "Q": "q", "U": "u", "Y": "y", "?": None}
        height = {"O": 0.25, "-": 0.25, "=": 0.5, "^": 0.9, "~": -0.06, "!": -0.06, "J": 0.25, ";": 0.25, "n": -0.08}
        ground_chars, thing_chars, bosses = set(".,:*oO-=^~!L$ijJE;nVA") | set(doors), set("@hgsbwfBzN+mackerl34567quyxtpvSd"), set("wN")
        for name, rows in levels.items():
            w = max(len(r) for r in rows)
            g = [list(r.ljust(w).replace(" ", "#")) for r in rows]
            h = len(g)
            ground, things = {}, []
            for y in range(h):
                for x in range(w):
                    c = g[y][x]
                    if (x in (0, w - 1) or y in (0, h - 1)) and c not in solid:
                        self.fail("%s: open edge at %d,%d" % (name, x, y))
                    if c in solid or c in masks:
                        continue
                    self.assertIn(c, ground_chars | thing_chars, "%s: %r at %d,%d" % (name, c, x, y))
                    if c in thing_chars:
                        things.append((c, x, y))
                        c = next((g[y][xx] for d in range(1, 6) for xx in (x - d, x + d) if 0 <= xx < w and g[y][xx] in ground_chars
                                  and g[y][xx] not in doors and g[y][xx] != "L"), ".")
                    ground[(x, y)] = c
            starts = [(x, y) for c, x, y in things if c == "@"]
            self.assertEqual(len(starts), 1, name)
            keys = set()
            while True:
                seen, todo = {starts[0]}, [starts[0]]
                while todo:
                    x, y = todo.pop()
                    for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if n in seen or n not in ground:
                            continue
                        c, here = ground[n], ground[(x, y)]
                        if c in doors and doors[c] and doors[c] not in keys:
                            continue
                        if c != "L" and here != "L" and height.get(c, 0) > height.get(here, 0) + 0.35:
                            continue
                        seen.add(n); todo.append(n)
                found = {c for c, x, y in things if c in "quy" and (x, y) in seen}
                if found <= keys:
                    break
                keys |= found
            unreached = [(c, x, y) for c, x, y in things if (x, y) not in seen]
            self.assertEqual(unreached, [], name)
            exits = [(x, y) for y in range(h) for x in range(w) if g[y][x] == "X"]
            boss = any(c in bosses for c, x, y in things)
            self.assertTrue(boss or any((ex + dx, ey + dy) in seen for ex, ey in exits for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))), name)
            back = {(ex + dx, ey + dy) for ex, ey in exits for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} & seen | {starts[0]}
            todo = list(back)                                            # from the start and the way out, every step the other way round
            while todo:
                x, y = todo.pop()
                for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if n in seen and n not in back and ("L" in (ground[n], ground[(x, y)]) or height.get(ground[(x, y)], 0) <= height.get(ground[n], 0) + 0.35):
                        back.add(n); todo.append(n)
            self.assertEqual(sorted(seen - back), [], name + ": no way out of these")
            for d, k in doors.items():                                   # a door that needs a key has its key on the map
                if k and any(d in r for r in rows):
                    self.assertIn(k, {c for c, x, y in things}, name)

    def test_ironmaws_arenas_are_fair(self):
        """Each arena: closed, at least 8 starts (one per fighter), a ring to hold, and from every start every other
        start, the ring and every pickup can be walked to (nobody starts shut in, nothing is out of reach)."""
        import re
        with open(os.path.join(self.GAMES, "ironmaw", "index.html"), encoding="utf-8") as f:
            html = f.read()
        block = html[html.index("const ARENAS = {"):html.index("};", html.index("const ARENAS = {"))]
        arenas = {m.group(1): re.findall(r'"([^"]*)"', m.group(2)) for m in re.finditer(r"(\w+): \[(.*?)\]", block, re.S)}
        listed = html[html.index("const ARENA_LIST = ["):html.index("];", html.index("const ARENA_LIST = ["))]
        self.assertEqual(re.findall(r'id: "(\w+)"', listed), list(arenas))
        self.assertEqual(len(arenas), 6)
        solid, masks = set("#%&T|FRWXICKMP"), set("HGZ_")
        height = {"O": 0.25, "-": 0.25, "=": 0.5, "^": 0.9, "~": -0.06, "!": -0.06, "J": 0.25, ";": 0.25, "n": -0.08}
        ground_chars, thing_chars = set(".,:*oO-=^~!L$ijJE;nVA0812"), set("@+mackerl34567xtpvSd")
        for name, rows in arenas.items():
            w = max(len(r) for r in rows)
            g = [list(r.ljust(w).replace(" ", "#")) for r in rows]
            ground, things = {}, []
            for y in range(len(g)):
                for x in range(w):
                    c = g[y][x]
                    if (x in (0, w - 1) or y in (0, len(g) - 1)) and c not in solid:
                        self.fail("%s: open edge at %d,%d" % (name, x, y))
                    if c in solid or c in masks:
                        continue
                    self.assertIn(c, ground_chars | thing_chars, "%s: %r at %d,%d" % (name, c, x, y))
                    if c in thing_chars:
                        things.append((c, x, y))
                        c = next((g[y][xx] for d in range(1, 6) for xx in (x - d, x + d) if 0 <= xx < w and g[y][xx] in ground_chars and g[y][xx] != "L"), None)
                        self.assertIsNotNone(c, "%s: %r at %d,%d is in a wall" % (name, things[-1][0], x, y))
                    ground[(x, y)] = c
            starts = [(x, y) for c, x, y in things if c == "@"]
            ring = [p for p, c in ground.items() if c == "0"]
            self.assertGreaterEqual(len(starts), 8, name)
            self.assertTrue(ring, name + ": no ring")
            for s in starts:
                seen, todo = {s}, [s]
                while todo:
                    x, y = todo.pop()
                    for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if n in seen or n not in ground:
                            continue
                        c, here = ground[n], ground[(x, y)]
                        if c != "L" and here != "L" and height.get(c, 0) > height.get(here, 0) + 0.35:
                            continue
                        seen.add(n); todo.append(n)
                unreached = [(c, x, y) for c, x, y in things if (x, y) not in seen and c not in "xtpvSd"]
                self.assertEqual(unreached, [], "%s from %s" % (name, s))
                self.assertTrue(all(p in seen for p in ring), "%s: the ring from %s" % (name, s))


# Low2D in node: PADS_JS's window, then the screen and a fake localStorage
L2_JS = r"""
def("innerWidth", 1920); def("innerHeight", 1080); def("devicePixelRatio", 1); def("screen", { width: 1920, height: 1080 });
document.addEventListener = () => {};
const store = {}; def("localStorage", { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } });
const L2 = window.Low2D, name = t => t.name + t.fps, wait = ms => new Promise(r => setTimeout(r, ms));
const canvas = () => ({ width: 0, height: 0, style: {}, getContext: () => null });
const drawable = () => ({ width: 256, height: 256, style: {}, getContext: () => ({ save() {}, restore() {}, beginPath() {}, rect() {}, clip() {}, clearRect() {}, drawImage() {}, fillRect() {} }) });
"""


class TheEngine2D(unittest.TestCase):
    """Low2D (games/low2d.js), the box's 2D engine on top of Low3D: the looks and the pace each box gets, the governor that
    keeps them steady (stepping down before a stutter shows, never below 30 a second), the fixed-step loop and its
    hit-stop, tiles to move through, the particles' pool, saves that #demo never writes, presses kept for the fixed
    steps, and the picture fitted to the TV at a whole-number scale."""

    def read_game(self, gid):
        with open(os.path.join(BOX, "games", gid, "index.html"), encoding="utf-8") as f:
            return f.read()

    def node(self, script):
        return pads_in_node(self, L2_JS + "(async () => {" + script + "\nconsole.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(1); });",
                            "pad.js", "low3d.js", "low2d.js")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_looks_and_the_pace_each_box_gets(self):
        out = self.node(r"""
out.ladders = [L2.ladder("auto", "auto"), L2.ladder("auto", "30"), L2.ladder("full", "auto"), L2.ladder("light", "60")].map(l => l.map(name));
const P = (family, cpu, extra, lad) => { lad = lad || L2.TIERS; const r = L2.plan(Object.assign({ family, webgl1: family !== "none", software: family === "software", memory: 4, arch: "" }, extra || {}), { cpu }, 1, lad);
  return name(lad[r.rung]) + " up to " + name(lad[r.top]); };
out.plans = { pi3: P("pi3", 95), pi3steady: P("pi3", 95, null, L2.ladder("auto", "30")), pi4: P("pi4", 30), slow: P("desktop", 80), fast: P("desktop", 5),
  software: P("software", 5), small: P("none", 50, { memory: 1, arch: "arm64" }) };
const slowed = L2.plan({ family: "desktop", webgl1: true, memory: 8, arch: "" }, { cpu: 4 }, 20); out.slowed = name(L2.TIERS[slowed.rung]);   // (#slow=20: a fast box as a slow one)
""")
        self.assertEqual(out["ladders"], [["light30", "full30", "light60", "full60", "rich60"], ["light30", "full30", "rich30"], ["full30", "full60"], ["light60"]])
        p = out["plans"]
        self.assertEqual(p["pi3"], "light60 up to light60")                 # a Pi 3 starts light and stays there at 60,
        self.assertEqual(p["pi3steady"], "light30 up to full30")           # (at a steady 30 there's room for the full look)
        self.assertEqual(p["pi4"], "full60 up to rich60")
        self.assertEqual(p["slow"], "light60 up to full60")
        self.assertEqual(p["fast"], "rich60 up to rich60")                 # a fast processor with a real GPU: the rich look
        self.assertEqual(p["software"], "full60 up to rich60")             # (fast, but no GPU: full)
        self.assertEqual(p["small"], "light60 up to light60")              # a 1 GB ARM board, whatever its GPU says
        self.assertEqual(out["slowed"], "light60")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_game_says_how_it_ran_for_the_report(self):
        """On the box a page's console errors are what "Send a report" keeps of a page, so a game on Low2D says how it
        ran there: every five minutes of play and when it's left, never off the box, never the demo, never for a few
        seconds' play; and what's counted starts again each time."""
        out = self.node(r"""
const said = [], real = console.error; console.error = (...a) => { said.push(a.join(" ")); };
location.hash = "#tier=light&pace=60"; location.pathname = "/box/games/tell/";
const G = L2.game({ id: "tell", canvas: canvas(), update() {}, draw() {} });
G.start(); await wait(40); frames(4, 1000 / 60);
G.tell(); out.early = said.length;                                    // a few frames in: nothing worth saying yet
frames(60 * 30, 1000 / 60); out.line = G.ran(); G.tell(); out.said = said.slice(); out.left = G.gov.ran.frames;
frames(60 * 320, 1000 / 60); out.byItself = said.length;              // five minutes of play: said without being asked
(on.pagehide || []).forEach(f => f()); out.leaving = said.length;     // and when the game is left
location.pathname = "/games/tell/"; frames(60 * 30, 1000 / 60); G.tell(); out.offBox = said.length;
location.pathname = "/box/games/demo/"; location.hash = "#demo";
const D = L2.game({ id: "demo", canvas: canvas(), update() {}, draw() {} });
D.start(); await wait(40); frames(60 * 30, 1000 / 60); D.tell(); out.demo = said.length;
console.error = real;
""")
        self.assertEqual(out["early"], 0)
        self.assertRegex(out["line"], r"^tell ran: 2D light rung 0 of 0 480x270, 60 fps over (2[89]|30) s \(wanted 60, lowest second 60\), 0 of \d+ frames late, worst 17 ms, work ")
        self.assertEqual(out["said"], [out["line"]])
        self.assertEqual(out["left"], 0)                                    # counted afresh
        self.assertEqual(out["byItself"], 2)
        self.assertEqual(out["leaving"], 3)
        self.assertEqual((out["offBox"], out["demo"]), (3, 3))             # not off the box, and never the demo

    def test_gloamwell_says_how_it_ran_too(self):
        """Gloamwell has an engine of its own; it says the same line for the report: counted while a floor is played,
        said every five minutes and when it's left, on the box only, never the demo."""
        src = self.read_game("gloamwell")
        self.assertIn("govern(dt); ranNote(dt);", src)
        self.assertIn("if (mode !== M_PLAY || document.hidden || irisFn || !(dt > 0) || dt > 0.25) return;", src)
        self.assertIn("if (RAN.secs >= 300) ranTell();", src)
        self.assertIn('addEventListener("pagehide", ranTell);', src)
        self.assertIn("if (DEMO || RAN.secs < 20 || !/^\\/box\\//.test(location.pathname)) return;", src)
        self.assertIn('console.error(ranLine());', src)
        self.assertIn('"gloamwell ran: FX "', src)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_governor_steps_before_a_stutter_and_never_below_30(self):
        out = self.node(r"""
const lad = L2.ladder("auto", "auto"), g = new L2.Governor(lad, 3, 4);
let drawn = 0, late = 0, last = 0;
const run = (secs, work, stop) => { drawn = 0; for (let i = 0; i < secs * 60 && !(stop && stop()); i++) { now += 1000 / 60; if (g.tick(now)) { drawn++; if (last && now - last > 1000 / lad[g.rung].fps * 1.5) late++; last = now; g.work(work); } } };
const at = () => name(lad[g.rung]);
g.hold(0);
run(14, 2); out.up = at();                                           // calm: up to the top (rich)
run(4, 13, () => g.rung < 4); out.down = [at(), g.log[g.log.length - 1], late];   // 13 ms of 16.7 a frame, none late yet: down before it stutters
run(16, 26); out.floor = at();                                        // far too busy: all the way down, then
run(4, 26); out.stays = at();                                         // no lower than a steady 30
run(3, 20); out.drawn30 = drawn;                                      // (every other refresh drawn)
out.path = g.log.map(l => l.match(/(\d)→(\d)/).slice(1).join(">")).join(" ");
const h = new L2.Governor(lad, 4, 4); h.hold(0);
for (let k = 0; k < 2; k++) { for (let i = 0; i < 260; i++) { now += 1000 / 60; if (h.tick(now)) h.work(13); } for (let i = 0; i < 900; i++) { now += 1000 / 60; if (h.tick(now)) h.work(2); } }
out.twice = name(lad[h.rung]);                                        // rich failed twice: not tried a third time
""")
        self.assertEqual(out["up"], "rich60")
        self.assertEqual(out["down"][0], "full60")
        self.assertIn("busy", out["down"][1])                              # down on the work alone,
        self.assertEqual(out["down"][2], 0)                                # before a frame was late
        self.assertEqual(out["path"], "3>4 4>3 3>2 2>1 1>0")               # rich, full, light at 60; then full, light at a steady 30
        self.assertEqual((out["floor"], out["stays"]), ("light30", "light30"))
        self.assertTrue(85 <= out["drawn30"] <= 95, out["drawn30"])         # 3 s at 30 a second: about 90 frames
        self.assertEqual(out["twice"], "full60")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_loop_hit_stop_and_the_tv(self):
        out = self.node(r"""
let ups = 0;
location.hash = "#tier=full&pace=60";
const G = L2.game({ id: "t1", canvas: canvas(), update() { ups++; }, draw() {} });
G.start(); await wait(40); frames(4, 1000 / 60);
out.ready = G.ready; out.tier = SofaStats.tier; out.box = JSON.parse(localStorage.getItem("sofa:box") || "null") !== null;
ups = 0; frames(120, 1000 / 60); out.at60 = ups;                     // 2 s at 60 a second: 120 steps
G.stop(100); ups = 0; frames(5, 1000 / 60); out.stopped = ups;        // hit-stop: the world holds 100 ms
frames(10, 1000 / 60); out.after = ups;
ups = 0; frames(30, 1000 / 30); out.slowFrames = ups;                 // frames twice as far apart: two steps each
// the TV: 1080p is 4 times 480×270 exactly; 720p isn't a whole number, so it fits as big as it can
G.fit(); out.scale1080 = G.scale; def("innerWidth", 1280); def("innerHeight", 720); G.fit(); out.scale720 = Math.round(G.scale * 100) / 100;
// steady 30: half the frames drawn, the same game speed
location.hash = "#tier=light&pace=30"; let ups2 = 0;
const G2 = L2.game({ id: "t2", canvas: canvas(), update() { ups2++; }, draw() {} });
G2.start(); await wait(40); frames(4, 1000 / 60); ups2 = 0;
frames(120, 1000 / 60); out.at30 = ups2; out.drawn30 = G2.gov.frames;
// presses kept for the fixed steps: taken once, and not when they're stale
const c = G2.control(); G2.pressAt[0].a = performance.now(); out.take = [c.take("a"), c.take("a")];
G2.pressAt[0].b = performance.now() - 300; out.stale = c.take("b", 120);
""")
        self.assertTrue(out["ready"] and out["box"])                        # the box's test, kept for every game (sofa:box)
        self.assertEqual(out["tier"], "2D full, 60 fps (rung 0 of 0)")
        self.assertTrue(118 <= out["at60"] <= 122, out["at60"])
        self.assertLessEqual(out["stopped"], 1)                              # held still,
        self.assertGreaterEqual(out["after"], 7)                             # then on again
        self.assertTrue(58 <= out["slowFrames"] <= 62, out["slowFrames"])
        self.assertEqual((out["scale1080"], out["scale720"]), (4, 2.67))
        self.assertTrue(118 <= out["at30"] <= 122, out["at30"])
        self.assertEqual(out["take"], [True, False])
        self.assertFalse(out["stale"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_press_and_a_push_are_what_the_player_did(self):
        """A stick leans as far as it's pushed (the D-pad and the keys before a worn stick), a menu's press isn't the
        game's, a press keeps through a hit's pause."""
        out = self.node(r"""
location.hash = "#tier=full&pace=60";
const heard = [], G = L2.game({ id: "c1", canvas: canvas(), keys: { z: "a", x: "b", ArrowLeft: "left", ArrowRight: "right" }, on: (b, how) => { if (how === "press") heard.push(b); }, update() {}, draw() {} });
G.start(); await wait(40); frames(4, 1000 / 60);
const key = (k, up) => (on[up ? "keyup" : "keydown"] || []).forEach(f => f({ key: k, code: k, preventDefault() {}, target: {} })), any = G.control();
key("ArrowLeft"); out.arrow = any.x(); key("ArrowLeft", true);
pads[0] = mk(0, XBOX); pads[0].buttons[0].pressed = true; frames(3); pads[0].buttons[0].pressed = false; frames(20);
const c = G.control(1), push = v => { pads[0].axes[0] = v; frames(2); return Math.round(c.x() * 100) / 100; };
out.lean = [0.1, 0.35, 0.5, 0.65, 0.8, 1, -0.5].map(push); pads[0].axes[0] = 0; frames(2);
pads[0].buttons[15].pressed = true; frames(2); out.dpad = [c.x()]; out.dpad.push(any.x()); pads[0].axes[0] = -0.35; frames(2); out.dpad.push(c.x()); pads[0].axes[0] = 0; frames(2); pads[0].buttons[15].pressed = false; frames(2);
// player 1 with a controller in: the keys are heard too, held and pressed
frames(20); key("z"); out.keys = [c.held("a"), c.take("a", 200), c.take("a", 200)]; key("z", true);
// a press on a menu
const menu = new L2.Menu(G, { top: "t", screens: { t: { items: [{ t: "PLAY", act: "p" }] } }, choose() { menu.hide(); } }); G.menu = menu; menu.show("t"); frames(40); heard.length = 0;
key("z"); out.menu = [menu.at, c.take("a", 500), any.take("a", 500), heard.length]; key("z", true); frames(20);
key("z"); out.after = [heard.join(), c.take("a", 500)]; key("z", true); frames(20);
// a press as a hit holds the world
G.stop(120); frames(1, 1000 / 60); key("x"); key("x", true); frames(8, 1000 / 60); out.through = c.take("b", 60);
key("x"); key("x", true); frames(8, 1000 / 60); out.stale = c.take("b", 60);
// a small knock is a pixel, and it ends
G.opts.shake = 2; let most = 0; G.shake(0.12); for (let i = 0; i < 6; i++) { frames(1, 1000 / 60); most = Math.max(most, Math.abs(G.ox), Math.abs(G.oy)); } frames(30, 1000 / 60); out.knock = [most, G.ox, G.oy];
G.opts.shake = 0; G.shake(1); frames(1, 1000 / 60); out.off = [G.ox, G.oy];
""")
        self.assertEqual(out["arrow"], -1)
        self.assertEqual(out["lean"][0], 0)
        self.assertTrue(0 < out["lean"][1] < out["lean"][2] < out["lean"][3] < 1, out["lean"])
        self.assertEqual(out["lean"][4:6], [1, 1])                           # (all the way from three quarters: a worn stick runs as well)
        self.assertEqual(out["lean"][6], -out["lean"][2])
        self.assertEqual(out["dpad"], [1, 1, 1])
        self.assertEqual(out["keys"], [True, True, False])
        self.assertEqual(out["menu"], [None, False, False, 0])
        self.assertEqual(out["after"], ["a", True])
        self.assertEqual((out["through"], out["stale"]), (True, False))
        self.assertEqual(out["knock"], [1, 0, 0])
        self.assertEqual(out["off"], [0, 0])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_who_is_playing(self):
        """One player is heard on whatever's in their hand; two each on their own, the other out of play or not. Someone
        who opened the game with the remote and picks up the controller is still one player; a press that joins is felt
        once, by nobody else."""
        out = self.node(r"""
location.hash = "#tier=full&pace=60";
let first = "none", ms, joining = false;
const G = L2.game({ id: "c2", canvas: canvas(), keys: { z: "a" }, on: (b, how, who) => { if (joining && how === "press" && who) { first = G.joins(who, ms); return first != null; } }, update() {}, draw() {} });
G.start(); await wait(40); frames(4, 1000 / 60);
const key = (k, up) => (on[up ? "keyup" : "keydown"] || []).forEach(f => f({ key: k, code: k, preventDefault() {}, target: {} })), tap = k => { key(k); key(k, true); };
const press = (i, b = 0) => { pads[i].buttons[b].pressed = true; frames(3); pads[i].buttons[b].pressed = false; frames(3); };
const K = G.control(0), A = G.control(1), B = G.control(2), ear = c => [K, A, B].map(c => c.take("a", 500)).join();
// the remote chose to play; then the controller's picked up: the same player, and the game hears it
tap("z"); out.lead0 = G.lead; G.sit([G.lead]); ear(); joining = true;
pads[0] = mk(0, XBOX); press(0); out.same = [first, K.take("a", 500)]; pads[0].axes[0] = 1; frames(3); out.steers = K.x(); pads[0].axes[0] = 0; frames(3);
// and a second controller: a second player; the first is the one with controller 1
ear(); pads[1] = mk(1, XBOX); press(1); out.second = [first, G.seats.join(), A.take("a", 500), B.take("a", 500), K.take("a", 500)]; joining = false;
press(0); out.one = ear(); press(1); out.two = ear(); tap("w"); tap("z"); out.keysFirst = ear();
// a player at the keys, a friend with a controller: each their own, whether or not the other's controls are read
G.sit([0]); tap("z"); ear(); joining = true; first = "none"; press(0); out.friend = [first, G.seats.join(), K.take("a", 500), A.take("a", 500)]; joining = false; frames(400);
pads[0].axes[0] = 1; pads[0].axes[2] = 1; pads[0].buttons[1].pressed = true; frames(3); out.apart = [K.x(), K.held("b"), K.take("b", 500), K.stick2().x, A.x(), A.held("b"), A.take("b", 500), A.stick2().x > 0.9];
pads[0].axes[0] = pads[0].axes[2] = 0; pads[0].buttons[1].pressed = false; frames(3); key("a"); out.keysOwn = [K.x(), A.x()]; key("a", true);
// one player on the keys a while ago, then Start on a controller: them, pausing
G.sit([]); G.sit([0]); tap("z"); joining = true; ms = 40; frames(10); first = "none"; press(0, 9); out.pauses = first; ms = undefined; joining = false;
// a first controller wrongly taken for the same player: the keys are used, and it asks again
G.sit([]); G.sit([0]); joining = true; press(0); const a1 = first; tap("z"); press(0); out.again = [a1, first, G.seats.join()]; joining = false;
// one seat, another controller in hand; and the title clears it
G.sit([1]); press(1); out.other = [A.take("a", 500), G.lead];
const menu = new L2.Menu(G, { top: "t", screens: { t: { items: [{ t: "PLAY", act: "p" }] } }, choose() {} }); G.sit([1, 2]); menu.show("t"); out.title = G.seats.length; menu.hide();
// player 2 leaves (the first is still at the keys) and comes back
const ask = (i, b) => { first = "none"; joining = true; press(i, b); joining = false; return first; };
G.sit([]); G.sit([0]); tap("z"); ask(0); G.sit([0]); out.back = [ask(0), G.seats.join()];
// in play: a player who's been still a while, or only holds a key, is still there; one who went over to the controller isn't
ms = 20000; G.sit([0]); frames(600); out.still = ask(0, 9); G.sit([]); G.sit([0]); key("z"); frames(1500); out.holds = ask(0, 9); key("z", true);
G.sit([]); G.sit([0]); tap("z"); press(0); press(0); out.moved = ask(0, 9); ms = undefined;
// the first player's controller has gone, and they take up the other: nobody waits for the one that's gone
G.sit([]); G.sit([1]); press(0); const gone = pads[0]; pads[0] = null; frames(3); out.gone = [ask(1), G.seats.join(), K.take("a", 500)]; pads[0] = gone; frames(3);
// two to play from a menu: with the remote and two controllers, the controllers; with the remote and one, one each
tap("z"); out.pair2 = G.pair(); press(1); out.pairLead = G.pair(); const p1 = pads[1]; pads[1] = null; frames(3); tap("z"); out.pair1 = G.pair(); pads[1] = p1; frames(3);
// a person with two controllers puts one down, still on, and plays on with the other: Start pauses; a friend's joins
ms = 20000; G.sit([]); G.sit([1]); press(0); press(1); press(1); out.other2 = ask(1, 9); G.sit([]); G.sit([1]); press(0); frames(1500); out.friend2 = ask(1, 9); ms = undefined;
// a press by one who leaves isn't the next player's
G.sit([1, 2]); press(1, 1); out.left = [B.take("b", 500)]; G.sit([1]); out.left.push(A.take("b", 500));
// a player at the remote is heard while the other's controller is in use, and the box's echo of it isn't theirs
G.sit([0, 1]); pads[0].axes[0] = 1; frames(6); key("ArrowRight"); frames(8); out.echo = K.x(); key("ArrowRight", true); key("ArrowUp"); frames(8); out.beside = [K.y(), A.y()]; key("ArrowUp", true); frames(8); pads[0].axes[0] = 0; frames(3);
// a tap for one seat is that seat's alone
G.sit([0, 1]); ear(); K.press("a"); out.tapped = [A.take("a", 500), K.take("a", 500)];
// the box's echo of a controller is dropped, but an arrow really let go comes up
frames(400); key("ArrowRight"); frames(10); const down = K.x(); press(0); key("ArrowRight", true); frames(10); out.up = [down, K.x()];
""")
        self.assertEqual(out["back"], [0, "0,1"])
        self.assertEqual((out["still"], out["holds"], out["moved"]), (0, 0, None))
        self.assertEqual(out["gone"], [None, "2", True])
        self.assertEqual((out["pair2"], out["pairLead"], out["pair1"]), ([1, 2], [2, 1], [0, 1]))
        self.assertEqual(out["tapped"], [False, True])
        self.assertEqual((out["other2"], out["friend2"]), (None, 1))
        self.assertEqual(out["left"], [True, False])
        self.assertEqual((out["echo"], out["beside"]), (0, [-1, 0]))
        self.assertEqual(out["up"], [1, 0])
        self.assertEqual(out["lead0"], 0)
        self.assertEqual(out["same"], [None, True])
        self.assertEqual(out["steers"], 1)
        self.assertEqual(out["second"], [1, "1,2", False, False, False])
        self.assertEqual((out["one"], out["two"], out["keysFirst"]), ("false,true,false", "false,false,true", "true,true,false"))
        self.assertEqual(out["friend"], [0, "0,1", False, False])
        self.assertEqual(out["apart"], [0, False, False, 0, 1, True, True, True])
        self.assertEqual(out["keysOwn"], [-1, 0])
        self.assertIsNone(out["pauses"])
        self.assertEqual(out["again"], [None, 0, "0,1"])
        self.assertEqual(out["other"], [True, 2])
        self.assertEqual(out["title"], 0)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_tiles_particles_and_saves(self):
        out = self.node(r"""
const m = new L2.TileMap(12, 8, 16); m.flags[1] = L2.SOLID; m.flags[2] = L2.ONEWAY; m.outside = 1;
for (let x = 0; x < 12; x++) m.t[7 * 12 + x] = 1;                    // the floor's top: y 112
for (let y = 2; y < 7; y++) m.t[y * 12 + 7] = 1;                     // a wall at x 112
for (let x = 1; x < 5; x++) m.t[4 * 12 + x] = 2;                     // a ledge you jump up through: y 64
const b = { x: 40, y: 90, w: 10, h: 20 };
let hit = 0; for (let i = 0; i < 20; i++) hit |= m.move(b, 0, 4);
out.floor = [b.y, !!(hit & L2.DOWN), m.ground(b)];
hit = m.move(b, 200, 0); out.wall = [b.x, !!(hit & L2.RIGHT)];        // a dash at the wall stops at it (no passing through)
b.x = 40; b.y = 112; m.move(b, 0, -60); out.through = b.y;            // up through the ledge,
hit = 0; for (let i = 0; i < 10; i++) hit |= m.move(b, 0, 3); out.onLedge = [b.y, !!(hit & L2.DOWN)];   // and down onto it
m.move(b, 0, 6, true); out.dropped = b.y;                             // (down and jump: through it)
out.touch = m.touch({ x: 120, y: 60, w: 10, h: 20 }, L2.SOLID) >= 0;
// a changed tile: drawn again where it is, the chunk not made again
let painted = 0; m.paint = () => { painted++; }; m.chunks[0] = drawable(); m.dirty[0] = 0; m.set(3, 2, 1); out.repaint = [painted > 0, painted < 30, m.dirty[0]];
// particles: a fixed pool, the tier's share of each burst
const P = new L2.Particles(16, { c: null }); P.emit(0, 0, 40, { c: 0, life: 1 }); P.step(0.01); out.pool = P.alive;
P.clear(); P.k = 0.5; P.emit(0, 0, 10, { c: 0, life: 1 }); P.step(0.01); out.half = P.alive;
// saves: kept, but never in #demo
location.hash = ""; const A = new L2.Store("t-save", () => ({ n: 1, opts: { music: 5 } })); A.data.n = 7; out.saved = A.save();
const B = new L2.Store("t-save", () => ({ n: 1, opts: { music: 5, sound: 3 } })); out.loaded = [B.data.n, B.data.opts.music, B.data.opts.sound];
location.hash = "#demo"; const D = new L2.Store("t-demo", () => ({ n: 1 })); out.demo = [D.save(), localStorage.getItem("t-demo"), new L2.Store("t-save", () => ({ n: 1 })).data.n];
// the pixel font has the controller's buttons in it
out.font = [L2.font.width("A"), L2.font.code("✕", 0), L2.font.code("△", 0), L2.font.wrap("THE HEARTH THAT WARMED THE REACH", 80).length];
""")
        self.assertEqual(out["floor"], [112, True, True])
        self.assertEqual(out["wall"], [107, True])
        self.assertEqual(out["through"], 52)
        self.assertEqual(out["onLedge"], [64, True])
        self.assertGreater(out["dropped"], 64)
        self.assertTrue(out["touch"])
        self.assertEqual(out["repaint"], [True, True, 0])
        self.assertEqual((out["pool"], out["half"]), (16, 5))
        self.assertEqual((out["saved"], out["loaded"]), (True, [7, 5, 3]))   # what was kept over the defaults, new defaults kept
        self.assertEqual(out["demo"], [False, None, 1])                       # #demo: nothing written, nothing read
        self.assertEqual(out["font"], [5, 16, 19, 3])

    # canvases that write down what's drawn on them, by name: [canvas, call, ...]
    INK = r"""
const said = [], pen = name => { const o = { globalAlpha: 1, canvas: null }, st = []; let tx = 0;
  const g = new Proxy(o, { get: (t, k) => k in t ? t[k] : k === "drawImage" ? (c, ...a) => { said.push([name, "copy", c.name, t.globalAlpha, a.length > 4 ? [a[4], a[5], a[6], a[7]] : a]); }
    : k === "fillRect" ? (...a) => { said.push([name, "rect", t.fillStyle, t.globalAlpha, a]); } : k === "save" ? () => { said.push([name, "save"]); } : k === "restore" ? () => { said.push([name, "restore"]); }
    : k === "createLinearGradient" || k === "createRadialGradient" ? () => ({ addColorStop() {} }) : () => {}, set: (t, k, v) => { t[k] = v; return true; } }); return g; };
let made = 0; const board = name => { const c = { name, width: 0, height: 0, style: {}, getBoundingClientRect: () => ({ left: 0, top: 0, width: 1920, height: 1080 }) }; const g = pen(name); g.canvas = c; c.getContext = () => g; return c; };
document.createElement = () => Object.assign(board("c" + (++made)));
"""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_smooth_letters_are_as_wide_as_the_pixel_ones(self):
        """Every sign has strokes, inside the box its pixels fill; a line written smooth ends where it did in pixels."""
        out = self.node(self.INK + r"""
const F = new L2.Font(), I = new L2.Ink(); I.size(2);
out.signs = F.rows.length; out.outside = []; out.bare = []; out.lost = [];
const path = []; const g = new Proxy({}, { get: (t, k) => k in t ? t[k] : (...a) => { path.push([k, a]); }, set: (t, k, v) => { t[k] = v; return true; } });
I.room = () => ({ c: {}, g, x: 0, y: 0, w: 1, h: 1, m: 0 });
for (let i = 0; i < F.rows.length; i++) {
  path.length = 0; I.at.clear(); I.letter(i, 0, 1);
  const pts = [], pen = g.lineWidth / 2; let last = null, first = null; const full = path.some(q => q[0] === "fill") && !path.some(q => q[0] === "arc");
  const to = a => { for (let t = 0; t <= 1; t += 0.05) pts.push([last[0] + (a[0] - last[0]) * t, last[1] + (a[1] - last[1]) * t, pen]); last = a; };
  for (const [k, a] of path) {
    if (k === "moveTo") { pts.push([a[0], a[1], pen]); last = first = a; }
    if (k === "lineTo") to(a);
    if (k === "closePath") to(first);
    if (k === "bezierCurveTo") { for (let t = 0; t <= 1; t += 0.05) { const u = 1 - t, at = n => u * u * u * last[n] + 3 * u * u * t * a[n] + 3 * u * t * t * a[2 + n] + t * t * t * a[4 + n]; pts.push([at(0), at(1), pen]); } last = [a[4], a[5]]; }
    if (k === "arc") pts.push([a[0], a[1], a[2]]);
  }
  if (!pts.length) out.bare.push(F.codes[i]);
  // (a stroke left out: a pixel of the old letter with none near it; A, V and 7 are pointed where the pixels were square)
  if (!full && !"AV7".includes(String.fromCharCode(F.codes[i]))) for (let y = 0; y < 7; y++) for (let b = 0; b < 5; b++) if ((F.rows[i][y] >> (4 - b)) & 1 && !pts.some(([X, Y, r]) => Math.hypot(X - b, Y - y) < r + 0.55)) out.lost.push(String.fromCharCode(F.codes[i]) + " " + b + " " + y);
  const lo = F.GX[i] - 0.5, hi = lo + F.GW[i];
  if (pts.some(([x, y, r]) => x - r < lo - 0.3 || x + r > hi + 0.3 || y - r < -0.8 || y + r > 6.8)) out.outside.push(String.fromCharCode(F.codes[i]) + F.codes[i]);
}
const lines = ["THE HEARTH THAT WARMED THE REACH", "SCORE 10,480  1:02.45", "A·B × C – D ✓ → $5 ★♥◀▶", "lower case, too", "", "é?"];
const flat = L2.ctx(board("flat")), sharp = L2.ctx(board("sharp")), J = new L2.Ink(), low = L2.ctx(board("low")); J.size(8 / 3); sharp.ink = J; low.ink = J; J.low = low;
out.ends = []; for (const l of lines) for (const z of [1, 2, 5]) { const a = L2.font.text(flat, l, 7, 3, 0, z), b = L2.font.text(sharp, l, 7, 3, 0, z), c = L2.font.text(low, l, 7, 3, 0, z); if (a !== b || a !== c) out.ends.push([l, z, a, b, c]); }
out.widths = ["·", "×", "$", "–", "→", "✓", "?"].map(c => L2.font.width(c));
""")
        self.assertGreater(out["signs"], 75)
        self.assertEqual((out["bare"], out["outside"], out["lost"], out["ends"]), ([], [], [], []))
        self.assertEqual(out["widths"], [3, 3, 3, 5, 5, 5, 5])               # (as wide as the blank or the "?" they were)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_how_sharp_the_letters_are(self):
        out = self.node(self.INK + r"""
const k = (s, most) => Math.round(L2.inkFor(s, 480, 270, most) * 100) / 100, light = 1.2e6, full = 3.4e6;
out.k = { tvLight: k(4, light), tv: k(4, full), hd: k(8 / 3, light), uhdLight: k(8, light), uhd: k(8, full), wide: k(5, 3.4e6), wideLight: k(5, light), small: k(1.8, full), none: k(4, 0) };
const run = async (hash, id) => { location.hash = hash; def("innerWidth", 1920); def("innerHeight", 1080); const cv = board(id), G = L2.game({ id, canvas: cv, update() {}, draw() {} }); G.start(); await wait(40); frames(3, 1000 / 60); return [cv, G]; };
let [cv, G] = await run("", "a"); out.asIs = [cv.width, cv.height, G.ink.k];                    // (no graphics chip here: pixels)
[cv, G] = await run("#letters=smooth", "b"); out.asked = [cv.width, cv.height, G.scale, cv.style.width];    // (asked for on such a box: a quarter of the TV's pixels)
Object.assign(G.probe, { family: "desktop", software: false }); G.letters = null; G.governor(); frames(1, 1000 / 60); out.chip = [cv.width, cv.height, G.ladder[G.plan.rung].name];
def("innerWidth", 1280); def("innerHeight", 720); G.fit(); out.before = [cv.width, cv.style.width]; frames(1, 1000 / 60); out.hd = [cv.width, cv.height, cv.style.width];
def("innerWidth", 700); def("innerHeight", 400); G.fit(); frames(1, 1000 / 60); out.tiny = [cv.width, cv.height, G.ink.k];
def("innerWidth", 1920); def("innerHeight", 1080); G.fit(); frames(1, 1000 / 60); out.back = cv.width;
const gave = G.gov.ease(); frames(1, 1000 / 60); out.eased = [gave, cv.width]; G.gov.ease(); frames(1, 1000 / 60); out.eased.push(cv.width, G.gov.ease());   // (late frames: the letters give way before the look does)
out.ran = G.ran().split("; ").pop(); out.rows = G.rows().some(r => r[0] === "Letters");
// the pages of letters: never more than their share, whatever is written
const I = new L2.Ink(); I.size(4); const g = L2.ctx(board("many")); for (let i = 0; i < 400; i++) I.write(g, "MANY COLOURS", 0, 0, L2.font.colour("#" + (0x100000 + i * 37).toString(16)), 1 + i % 5); out.pages = [I.pages.length <= I.max, I.at.size > 0];
""")
        self.assertEqual(out["k"], {"tvLight": 2, "tv": 4, "hd": 2.67, "uhdLight": 2, "uhd": 4, "wide": 5, "wideLight": 0, "small": 0, "none": 0})
        self.assertEqual(out["asIs"], [480, 270, 0])
        self.assertEqual(out["asked"], [960, 540, 4, "1920px"])
        self.assertEqual(out["chip"][:2], [1920, 1080] if out["chip"][2] != "light" else [960, 540])
        self.assertEqual(out["before"][0], 1920)                              # (the canvas is only wiped as a frame starts)
        self.assertEqual(out["hd"], [1280, 720, "1280px"])
        self.assertEqual(out["tiny"], [480, 270, 0])
        self.assertEqual(out["back"], 1920)
        self.assertEqual(out["eased"], [True, 960, 480, False])                # (a quarter of the pixels, then pixel letters, then it's the look's turn)
        self.assertEqual(out["ran"], "letters pixels")
        self.assertTrue(out["rows"])
        self.assertEqual(out["pages"], [True, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_late_frames_cost_the_letters_before_the_look(self):
        """Late frames the game's own work doesn't explain: less sharp letters, then pixel ones, then the look; calm brings them back."""
        out = self.node(self.INK + r"""
const run = async (id, hash, keep) => { location.hash = hash || ""; if (keep) localStorage.setItem(id + ":tune2d", JSON.stringify(keep)); const cv = board(id); let ms = 0;
  const G = L2.game({ id, canvas: cv, update() {}, draw() { now += ms; } }); G.start(); await wait(40);
  Object.assign(G.probe, { family: "desktop", software: false, webgl1: true }); G.bench = { cpu: 30 }; G.governor(); frames(3, 1000 / 60);
  // (60 a second, every eighth frame gap ms after the last, each with work ms of the game's own, till the canvas or the rung changes, or secs are up)
  const till = (gap, work, secs) => { const w = cv.width, r = G.rung; ms = work; let t = 0, n = 0; while (t < secs * 1000 && cv.width === w && G.rung === r) { const g = ++n % 8 ? 1000 / 60 : gap; frame(g - work); t += g; } ms = 0; frames(1, 1000 / 60); return [cv.width, G.ladder[G.rung].name + G.ladder[G.rung].fps]; };
  return { G, till, cv }; };
let a = await run("late"); out.start = [a.cv.width, a.G.ladder[a.G.rung].name + a.G.ladder[a.G.rung].fps];
a.G.gov.top = a.G.rung;                                                 // (nothing richer to climb to)
out.late = [a.till(50, 1, 20), a.till(50, 1, 20), a.till(50, 1, 20)];
out.kept = JSON.parse(localStorage.getItem("late:tune2d")).eased;
a = await run("calm"); a.G.gov.top = a.G.rung; a.till(50, 1, 20); out.calm = a.till(1000 / 60, 1, 60);
a = await run("busy"); a.G.gov.top = a.G.rung; out.busy = a.till(1000 / 60, 14, 20);
a = await run("climb"); out.up = a.till(1000 / 60, 1, 60); out.down = a.till(50, 1, 20);      // (richer, and late at once: that's the look's doing)
a = await run("held"); a.G.options({ fx: "full", pace: "60" }); frames(3, 1000 / 60); out.held = [a.G.gov.lock, a.till(50, 1, 20)[0]];
a = await run("asked", "#tier=full&pace=60"); out.asked = a.till(50, 1, 20)[0];
a = await run("light"); const T = JSON.parse(localStorage.getItem("light:tune2d") || "null") || {}; a.G.gov.rung = 2; a.G.remember(); const L = JSON.parse(localStorage.getItem("light:tune2d")); a = await run("light", "", L); out.light = [a.G.ladder[a.G.rung].name, a.cv.width];
""")
        self.assertEqual(out["start"], [1920, "full60"])
        self.assertEqual(out["late"][:2], [[960, "full60"], [480, "full60"]])
        self.assertEqual(out["late"][2][0], 480)
        self.assertNotEqual(out["late"][2][1], "full60")                      # (nothing left of the letters: the look)
        self.assertEqual(out["kept"], 2)
        self.assertEqual(out["calm"], [1920, "full60"])
        self.assertEqual(out["busy"][0], 1920)                                # the game's own work: the look, not the letters
        self.assertNotEqual(out["busy"][1], "full60")
        self.assertEqual((out["up"], out["down"]), ([1920, "rich60"], [1920, "full60"]))
        self.assertEqual(out["held"], [True, 960])
        self.assertEqual(out["asked"], 1920)                                  # (a run asked for as it is stays as it is)
        self.assertEqual(out["light"], ["light", 960])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_words_in_the_world_and_over_it(self):
        """A word written in the world goes up with it, at the strength it was written; the HUD, a menu and the fade come after."""
        out = self.node(self.INK + r"""
location.hash = "#letters=smooth"; const cv = board("tv"), font = L2.font;
const G = L2.game({ id: "o", canvas: cv, update() {}, draw(g) { g.fillStyle = "world"; g.fillRect(0, 0, 480, 270); g.globalAlpha = 0.4; font.text(g, "W", 10, 10, 0, 1); g.globalAlpha = 1; },
  hud(g) { g.fillStyle = "panel"; g.fillRect(5, 5, 9, 9); font.text(g, "H", 20, 20, 0, 1); } });
G.start(); await wait(40); frames(3, 1000 / 60);
const one = () => { said.length = 0; frames(1, 1000 / 60); return said.filter(x => x[0] === "tv").map(x => x[1] === "copy" ? "copy " + x[3] : x[1] === "rect" ? x[2] : x[1]); };
out.plain = one(); out.world = said.filter(x => x[0] === G.off.name).map(x => x[2]);
G.tilt = 0.1; out.lean = one(); G.tilt = 0; G.tiltV = 0;
G.fadeK = 0.5; out.fade = one().slice(-1); G.fadeK = 0;
// at 720p a bar on the HUD lands on whole pixels
def("innerWidth", 1280); def("innerHeight", 720); G.fit(); frames(2, 1000 / 60); one(); const r = said.find(x => x[2] === "panel")[4].map(v => v * 8 / 3); out.whole = r.every(v => Math.abs(v - Math.round(v)) < 1e-6);
// more words in the world than there's room for: written in pixels, nothing lost
for (let i = 0; i < 200; i++) font.text(G.offG, "A", 0, 0, 0, 1); out.kept = G.ink.n; G.ink.n = 0;
// a canvas of a game's own keeps the pixels
const own = L2.ctx(board("own")); said.length = 0; font.text(own, "A", 0, 0, 0, 1); out.own = said[0][4];
""")
        self.assertEqual(out["plain"], ["copy 1", "copy 0.4", "panel", "copy 1"])
        self.assertEqual(out["world"], ["world"])
        self.assertEqual(out["lean"], ["save", "#000", "copy 1", "copy 0.4", "restore", "panel", "copy 1"])
        self.assertEqual(out["fade"], ["#000"])
        self.assertTrue(out["whole"])
        self.assertEqual(out["kept"], 128)
        self.assertEqual(out["own"], [0, 0, 5, 7])

    def test_the_forge_dims_the_roads_words(self):
        html = self.read_game("cinder-knight")
        draw = html[html.index("\nfunction draw(g) {"):]; draw = draw[:draw.index("\n}")]
        hud = html[html.index("function drawHudLayer(g) {"):]; hud = hud[:hud.index("\n}")]
        self.assertNotIn("rgba(5,3,8,0.6)", draw)
        self.assertIn('if (mode === "forge") { g.fillStyle = "rgba(5,3,8,0.6)"', hud)


# the knight in node: the game's own rules (its first script) played from every place it can stand
REACH_JS = r"""
const R = window.CinderRules, TS = R.TS, K = R.K;
function reach(rows, moves) {
  const st = R.parse(rows), map = st.map, W = st.w, H = st.h;
  for (let i = 0; i < map.t.length; i++) { if (map.t[i] === K.CRACK) map.t[i] = K.AIR; if (map.t[i] === K.VEIL && moves.shield) map.t[i] = K.AIR; }
  const solid = (x, y) => (map.flag(x, y) & L2.SOLID) !== 0, hurt = (x, y) => (map.flag(x, y) & L2.HURT) !== 0;
  const stand = (x, y) => x >= 0 && x < W && y >= 1 && y < H && (map.flag(x, y) & (L2.SOLID | L2.ONEWAY)) && !solid(x, y - 1) && !solid(x, y - 2) && !hurt(x, y - 1) && !hurt(x, y - 2);
  const thingAt = new Map(); for (const t of st.things) thingAt.set(t.y * W + t.x, t);
  const start = st.things.find(t => t.c === "@"); let sy = start.y + 1; while (sy < H && !stand(start.x, sy)) sy++;
  const seen = new Set(), clings = new Map(), todo = [], touched = new Set();
  const add = (x, y) => { const k = y * W + x; if (!seen.has(k) && stand(x, y)) { seen.add(k); todo.push(["s", x, y]); } };
  const addCling = k => { const id = k.cling + ":" + Math.floor(k.x / TS) + ":" + Math.floor(k.y / 8); if (!clings.has(id)) { clings.set(id, { x: k.x, y: k.y, s: k.cling }); todo.push(["c", id]); } };
  const touch = (k, out) => { const x0 = Math.floor((k.x - k.w / 2) / TS), x1 = Math.floor((k.x + k.w / 2 - 0.01) / TS), y0 = Math.floor((k.y - k.h) / TS), y1 = Math.floor((k.y - 0.01) / TS);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (thingAt.has(y * W + x)) out.push(y * W + x); };
  const HOLD = [9, 0.12];
  function run(k0, plan) {
    const k = Object.assign({}, k0), inp = { x: plan.x, y: plan.y || 0, jump: false, held: false, dash: false, slow: 1 }, got = [];
    let t = 0, left = false;
    for (let n = 0; n < 200; n++) {
      inp.jump = plan.jumpAt === 0 && n === 0; inp.held = plan.jumpAt === 0 ? t < plan.hold : plan.didDouble && t < plan.hold2; inp.dash = false;
      if (!k.ground) left = true;
      if (plan.double && !plan.didDouble && (plan.double === "apex" ? k.vy >= 0 && t > 0.02 : left && t > 0.06)) { inp.jump = true; plan.didDouble = true; plan.hold2 = t + 9; plan.dt2 = t + 0.3; }
      if (plan.dash && !plan.didDash && (plan.dash === "apex" ? k.vy >= 0 && t > 0.02 && (!plan.double || plan.didDouble && t > plan.dt2) : plan.dash === "early" ? t > 0.08 : left && t > 0.04)) { inp.dash = true; plan.didDash = true; }
      R.step(k, inp, 1 / 60, map, moves); t += 1 / 60;
      if (k.y > H * TS + 40 || map.touch(k, L2.HURT) >= 0) return null;
      touch(k, got);
      if (k.cling && plan.from !== "c") { for (const g of got) touched.add(g); addCling(k); return null; }
      if (k.ground && left && n > 1) { for (const g of got) touched.add(g); return k; }
      if (plan.from === "walk" && k.ground && !left && n > 120) return null;
    }
    return null;
  }
  const landed = k => { if (!k) return; const y = Math.round(k.y / TS), a = Math.floor((k.x - k.w / 2) / TS), b = Math.floor((k.x + k.w / 2 - 0.01) / TS), m = Math.floor(k.x / TS);
    if (stand(m, y)) add(m, y); else { if (stand(a, y)) add(a, y); if (stand(b, y)) add(b, y); } };
  const fresh = (x, y) => { const k = R.knight(x * TS + 8, y * TS); k.ground = true; k.coyote = R.PHYS.coyote; k.air2 = !!moves.double; return k; };
  const DBL = moves.double ? [null, "apex"] : [null], DSH = moves.dash ? [null, "apex", "early"] : [null];
  if (!stand(start.x, sy)) return null;
  add(start.x, sy);
  while (todo.length) {
    const n = todo.pop();
    if (n[0] === "s") {
      const x = n[1], y = n[2], k0 = fresh(x, y), got = []; touch(k0, got); for (const g of got) touched.add(g);
      add(x - 1, y); add(x + 1, y);
      for (const xi of [-1, -0.5, 0, 0.5, 1]) for (const hold of HOLD) for (const d2 of DBL) for (const da of DSH) landed(run(k0, { x: xi, jumpAt: 0, hold, double: d2, dash: da }));
      for (const d of [-1, 1]) if (!stand(x + d, y)) {
        const kr = fresh(x, y); kr.x += d * 7; kr.vx = d * R.PHYS.run; kr.face = d;
        for (const hold of HOLD) for (const d2 of DBL) for (const da of DSH) landed(run(kr, { x: d, jumpAt: 0, hold, double: d2, dash: da }));
        for (const xi of [d, d * 0.5]) for (const d2 of DBL) for (const da of (moves.dash ? [null, "fall"] : [null])) landed(run(k0, { x: xi, jumpAt: -1, hold: 0, double: d2 && "fall", dash: da, from: "walk" }));
      }
    } else {
      const c = clings.get(n[1]), k0 = R.knight(c.x, c.y); k0.cling = c.s; k0.air2 = !!moves.double;
      landed(run(k0, { x: c.s, y: -1, jumpAt: -1, hold: 0, from: "c" })); landed(run(k0, { x: c.s, y: 1, jumpAt: -1, hold: 0, from: "c" }));
      for (const xi of [-c.s, -c.s * 0.5, 0, c.s]) for (const hold of HOLD) for (const d2 of DBL) for (const da of (moves.dash ? [null, "apex"] : [null])) landed(run(k0, { x: xi, jumpAt: 0, hold, double: d2, dash: da }));
    }
  }
  return st.things.map(t => ({ c: t.c, x: t.x, y: t.y, got: touched.has(t.y * W + t.x) }));
}
const all = { double: true, dash: true, climb: true, shield: true }, NEWEST = [null, "dash", "climb", "shield"];
out.stages = R.STAGES.map((s, i) => {
  const moves = R.movesAt(i); let first = reach(s.rows, moves);
  if (s.shrine && first.some(t => t.c === "D" && t.got)) { moves[s.shrine] = true; first = reach(s.rows, moves); }
  const every = reach(s.rows, all), without = Object.assign({}, R.movesAt(i));
  const newest = i < 2 ? null : i < 4 ? "double" : NEWEST[s.region]; if (newest) without[newest] = false;
  const w = newest ? reach(s.rows, without) : null;
  const got = (list, c) => list.filter(t => t.c === c && t.got).length, n = (c) => first.filter(t => t.c === c).length;
  return { id: s.id, region: s.region, exit: got(first, "E") > 0, shards: n("*"), shardsNow: got(first, "*"), shardsAll: got(every, "*"),
    cps: [got(first, "C"), n("C")], boss: n("B"), bossReached: got(first, "B") > 0, shrine: [n("D"), got(first, "D")], foes: first.filter(t => R.FOES[t.c]).map(t => t.c).join(""),
    needs: newest, without: w ? got(w, "E") > 0 : null };
});
out.moves = R.STAGES.map((s, i) => Object.entries(R.movesAt(i)).filter(e => e[1]).map(e => e[0]).join("+"));
"""


class TheNeonDodge(unittest.TestCase):
    """The road of Neon Dodge, by its rules alone (the page's own `rules` block, run in node): there's always a way through."""
    CHECK = r"""
const R = globalThis.NeonRules;
const rand = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
// a search of its own, that knows only the list of blocks: from every free lane as each row goes by, are the next rows
// reached? (a move: one lane over, two cells, both lanes clear, never begun as a row goes by)
function check(road, bars) {
  const B = [], bad = []; let k = 0, late = 0;
  for (let b = 0; b < bars; b++) { road.lay(b * 4); for (; k < road.n1; k++) { const i = k % R.MAXB; B.push([road.b[i], road.lane[i], road.len[i]]); if (road.b[i] - b * 4 < 8 && b) late++; } }
  const shut = new Map(), rows = new Set(), S = c => shut.get(c) || 0;
  for (const [b, l, n] of B) { rows.add(b * 4); for (let c = b * 4; c < b * 4 + n; c++) shut.set(c, S(c) | 1 << l); }
  const list = [...rows].sort((a, b) => a - b); for (const r of list) if (S(r) === 7) bad.push("all shut at " + r / 4);
  for (let q = 0; q < list.length - 6; q++) for (let l = 0; l < 3; l++) {
    if (S(list[q]) >> l & 1) continue; let now = 1 << l, a1 = 0, a2 = 0;                  // the lanes you may be in; those arriving next, and after
    for (let c = list[q]; c < list[q + 6]; c++) {
      now &= ~S(c); let go = 0; if (!rows.has(c)) for (const [x, y] of [[0, 1], [1, 0], [1, 2], [2, 1]]) if (now >> x & 1 && !((S(c) | S(c + 1)) & (1 << x | 1 << y))) go |= 1 << y;
      if (!now && !a1) { bad.push("no way on from lane " + l + " at " + list[q] / 4); break; } now |= a1; a1 = go; } }
  return { bad, late, first: list[0] / 4, empty: road.empty };
}
"""

    def node(self, script):
        with open(os.path.join(BOX, "games", "neon-dodge", "index.html"), encoding="utf-8") as f:
            html = f.read()
        rules = html[html.index('<script id="rules">') + len('<script id="rules">'):]
        r = subprocess.run(["node", "-e", rules[:rules.index("</script>")] + self.CHECK + script], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_there_is_always_a_way_through(self):
        out = self.node("""let bad = [], late = 0, empty = 0, first = new Set(); for (let s = 1; s <= 200; s++) { const q = check(new R.Road(rand(s), 0), 400); bad.push(...q.bad); late += q.late; empty += q.empty; first.add(q.first); }
let loose = 0; for (let s = 1; s <= 20; s++) loose += check(new R.Road(rand(s), 0, true), 200).bad.length;
console.log(JSON.stringify({ bad: bad.slice(0, 5), late, empty: empty / 80000, first: [...first], loose: loose > 100 }));""")
        self.assertEqual((out["bad"], out["late"], out["first"]), ([], 0, [4]), out)     # (each block's laid eight beats ahead at least)
        self.assertLess(out["empty"], 0.01)
        self.assertTrue(out["loose"], "the search finds no fault in a road laid without its rule: it can't tell")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_every_phrase_can_be_flown(self):
        """A phrase that can't be would only be passed over by the game: it fails here, by name. And it's never faster than 200."""
        out = self.node("""const bad = []; for (const l of R.OF) for (const p of l) for (const m of [0, 1]) { const r = new R.Road(() => 0.5, 0), to = r.write(p, m, 4); r.back(16, to); if (!r.fair(16, to)) bad.push(p.name + "/" + m); }
let top = 0; for (let b = 0; b < 6000; b++) top = Math.max(top, R.tempoAt(b)); console.log(JSON.stringify([bad, top, R.OF.flat().length]));""")
        self.assertEqual(out[:2], [[], 200])
        self.assertGreater(out[2], 25)


class ThePairs(unittest.TestCase):
    """Pair Up's rules, in node: each face twice, the same numbers the same board, room at the sides of every board, twins in
    twos, and a cursor that gets to every card that's left with the four arrows."""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_boards(self):
        import re
        with open(os.path.join(BOX, "games", "pair-up", "index.html"), encoding="utf-8") as f:
            rules = re.findall(r"<script>(.*?)</script>", f.read(), re.S)[0]
        self.assertIn("window.PairRules", rules)
        r = subprocess.run(["node", "-e", "const window = {};" + rules + """
          const P = window.PairRules, rnd = s => () => (s = s * 16807 % 2147483647) / 2147483647, out = [];
          for (const b of P.BOARDS) {
            const n = b.c * b.r, a = P.deal(b, rnd(77)), again = P.deal(b, rnd(77)), L = P.layout(b), count = {}; for (const f of a.deck) count[f] = (count[f] || 0) + 1;
            let lost = 0; const r = rnd(5);                        // boards with some cards gone: from each one left, the arrows get to every other
            for (let t = 0; t < 60; t++) {
              const live = [...Array(n).keys()].filter(() => r() < 0.15 + t / 80); if (live.length < 2) continue; const on = i => live.includes(i);
              for (const from of live) { const seen = new Set([from]), q = [from]; while (q.length) { const i = q.pop(); for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = P.walk(b, i, x, y, on); if (k >= 0 && !on(k)) lost++; if (k >= 0 && !seen.has(k)) { seen.add(k); q.push(k); } } } if (seen.size !== live.length) lost++; }
            }
            out.push({ n, pairs: P.pairsOf(b), twice: Object.values(count).every(v => v === 2) && Object.keys(count).length === P.pairsOf(b), same: JSON.stringify(a) === JSON.stringify(again),
              faces: new Set(a.faces.map(String)).size, twins: !b.twins || a.faces.every((f, i) => i & 1 ? a.faces[i - 1][0] === f[0] && a.faces[i - 1][1] !== f[1] : true),
              side: L.x0, fits: L.y0 >= 6 && L.y0 + L.H <= 264 && L.w >= 30, stars: [P.par(b), P.two(b), P.two(b) + 1].map(t => P.starsFor(b, t)), lost });
          }
          console.log(JSON.stringify(out));"""], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual([b["pairs"] for b in out], [6, 8, 10, 12, 12, 15, 15, 15, 16, 16, 20, 20])
        for i, b in enumerate(out):
            self.assertTrue(b["twice"] and b["same"] and b["twins"] and b["fits"], (i, b))
            self.assertEqual((b["faces"], b["stars"], b["lost"]), (b["pairs"], [3, 2, 1], 0), (i, b))
            self.assertGreaterEqual(b["side"], 53, (i, b))


class TheCascade(unittest.TestCase):
    """Cosmic Cascade's rules, in node: sixty puzzles that start with nothing lined up and can be solved with the gems they
    give, a hint worked out a step at a time that always finds the way, and gems seen to fall where the rules say they do."""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_rules(self):
        import re
        with open(os.path.join(BOX, "games", "cosmic-cascade", "index.html"), encoding="utf-8") as f:
            rules = re.findall(r"<script>(.*?)</script>", f.read(), re.S)[0]
        self.assertIn("window.CascadeRules", rules)
        r = subprocess.run(["node", "-e", "const window = {};" + rules + """
          const R = window.CascadeRules, out = { puzzles: R.PUZZLES.length, lined: 0, stars: 0, unsolved: [], falls: 0, hopeless: null, gems: [] };
          for (let i = 0; i < R.PUZZLES.length; i++) {
            const P = R.decodePuzzle(i), g = P.g.slice(), S = R.search(P.g, P.seq); if (R.findMatches(P.g)) out.lined++; if (R.starsLeft(P.g)) out.stars++; out.gems.push(P.seq.length);
            while (!S.step(150)); if (S.way) S.way.forEach((c, k) => R.drop(g, c, P.seq[k])); if (!S.way || R.starsLeft(g)) out.unsolved.push(i + 1);
          }
          const none = new Uint8Array(R.COLS * R.ROWS); none[(R.ROWS - 1) * R.COLS] = 1 | R.STAR; const H = R.search(none, [2, 3]); while (!H.step(10)); out.hopeless = H.way;
          let s = 7; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647;      // boards with holes in them: each gem falls as far as it should
          for (let t = 0; t < 500; t++) {
            const a = new Uint8Array(R.COLS * R.ROWS), gone = []; for (let c = 0; c < R.COLS; c++) for (let k = Math.floor(rnd() * 13); k >= 0; k--) a[(R.ROWS - 1 - k) * R.COLS + c] = 1 + Math.floor(rnd() * 6);
            for (let i = 0; i < a.length; i++) if (a[i] && rnd() < 0.2) gone.push([i, a[i]]);
            const seen = a.slice(), real = a.slice(); for (const [i] of gone) seen[i] = real[i] = 0; const F = R.falls(a, gone); for (const [c, from] of F) seen[from * R.COLS + c] = 0; for (const [c, , to, v] of F) seen[to * R.COLS + c] = v;
            R.gravity(real); if (seen.join() !== real.join()) out.falls++;
          }
          console.log(JSON.stringify(out));"""], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual((out["puzzles"], out["lined"], out["stars"], out["unsolved"], out["falls"], out["hopeless"]), (60, 0, 60, [], 0, None))
        self.assertEqual(sorted(set(out["gems"])), [2, 3, 4, 5])


class TheCinderKnight(unittest.TestCase):
    """Cinder Knight, on the 2D engine: four regions of four stages, a boss ending each region; every stage can be
    finished with the moves you have by then (and not without the newest one), every brazier reached, three ember
    shards in each (two found on the way, all with every move), eight kinds of foe."""
    GAMES = os.path.join(BOX, "games")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_every_stage_can_be_finished(self):
        import re
        with open(os.path.join(self.GAMES, "cinder-knight", "index.html"), encoding="utf-8") as f:
            html = f.read()
        rules = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
        self.assertIn("window.CinderRules", rules)
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "rules.js")
            with open(path, "w", encoding="utf-8") as f:
                f.write(rules)
            r = subprocess.run(["node", "-e", PADS_JS + "const L2 = window.Low2D;" + REACH_JS + "console.log(JSON.stringify(out));"]
                               + [os.path.join(self.GAMES, f) for f in ("pad.js", "low3d.js", "low2d.js")] + [path],
                               capture_output=True, text=True, timeout=600)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        stages = out["stages"]
        self.assertEqual([s["id"] for s in stages], ["%d-%d" % (a, b) for a in range(1, 5) for b in range(1, 5)])
        self.assertEqual(out["moves"][0], "")                                 # nothing at the start;
        self.assertEqual(out["moves"][4], "double+dash")                      # the second leap (1-2's shrine) and the dash (Old Charhorn),
        self.assertEqual(out["moves"][8], "double+dash+climb")                # the climb (Brickmaw),
        self.assertEqual(out["moves"][12], "double+dash+climb+shield")        # the ember shield (the Shard Wyrm)
        kinds = set()
        for s in stages:
            sid = s["id"]
            self.assertTrue(s["exit"], sid)                                   # finished with the moves you have then
            self.assertEqual(s["shards"], 3, sid)
            self.assertEqual(s["shardsAll"], 3, sid)                          # every shard can be had,
            self.assertGreaterEqual(s["shardsNow"], 2, sid)                   # two of them on the first time through
            self.assertEqual(s["cps"][0], s["cps"][1], sid)                   # every brazier reached
            self.assertGreaterEqual(s["cps"][1], 2, sid)
            self.assertEqual(s["boss"], 1 if sid.endswith("-4") else 0, sid)  # a boss at the end of each region
            if s["boss"]:
                self.assertTrue(s["bossReached"], sid)
            if s["needs"]:
                self.assertFalse(s["without"], sid + " can be finished without " + s["needs"])
            kinds |= set(s["foes"])
        self.assertEqual(stages[1]["shrine"], [1, 1])                          # 1-2's shrine teaches the second leap
        self.assertEqual(len(kinds), 8, kinds)                                 # eight kinds of foe


class TheWyrd(unittest.TestCase):
    """Kharrow (games/wyrd): every model it names is packed in the page, every foe and power it sends down is one it has,
    and the tool that packs the models is there and compiles."""

    def test_its_trees_are_grown_on_the_fuller_look_only(self):
        """Kharrow's six trees: each has a grown form from the engine's Kit.tree, asked for only on the fuller look (the
        plain shapes, a Pi 3's and the 2D look's, are built when no detail is asked for), and a template is kept by
        its detail, so a change of rung never shows the other's."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        grown = re.search(r"const GROWN = \[(.*?)\n\];", page, re.S)
        self.assertTrue(grown)
        crowns = re.findall(r'crown: "([a-z]+)"', grown.group(1))
        self.assertEqual(len(crowns), 6)
        self.assertTrue(set(crowns) <= {"round", "tiers", "tall", "caps", "bare"})
        self.assertIn("if (det) { const g = GROWN[tier] || GROWN[0]; L3.Kit.tree(", page)
        self.assertIn("const det = rich() ? (E.rung.h >= 1080 ? 2 : 1) : 0", page)
        self.assertIn('+ v + "d" + det', page)
        self.assertIn('case "tree": treeMesh(m, glowM, nd.x, y, nd.z, nd.tree, nd.s || 1, nd.seed || 1, !nd.on); break;', page)   # (no detail: the plain shapes)

    def test_its_models_and_its_people(self):
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        block = re.search(r"<script>\s*/\* maker: models \*/\s*// models packed for Low3D[^\n]*\nconst MODELS = (\{.*?\});\s*/\* maker: end \*/\s*</script>", page, re.S)
        self.assertTrue(block, "the packed models")
        models = json.loads(block.group(1))
        for name, m in models.items():
            self.assertEqual(len(m["c"]) > 0 and len(m["box"]), 6, name)
        named = set(re.findall(r'\bmodel: "([a-z]+)"', page)) | set(re.findall(r'putModel\([^,]+, "([a-z]+)"', page))
        for props in re.findall(r"props: \[([^\]]*)\]", page):
            named |= set(re.findall(r'"([a-z]+)"', props))
        for name in named:
            self.assertIn(name, models, name)
        foes = set(re.findall(r"^  ([a-z]+): \{ name: ", page, re.M))
        for kinds in re.findall(r'foes: \[([^\]]*)\], elite: "([a-z]+)"', page):
            for k in re.findall(r'"([a-z]+)"', kinds[0]) + [kinds[1]]:
                self.assertIn(k, foes, k)
        for boss in re.findall(r'boss: "([a-z]+)"', page):
            self.assertIn(boss + ": { name:", page.replace("  ", " "), boss)
        tool = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "low3d-models.py")
        r = subprocess.run(["python3", "-m", "py_compile", tool], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def rules(self, script):
        """Kharrow's skilling rules are a script of their own in its page: run them in node, with `R` the rules."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        block = re.search(r"<script>\n(/\* Kharrow's skilling rules.*?)</script>", page, re.S)
        self.assertTrue(block, "the rules, in a script of their own")
        r = subprocess.run(["node", "-e", "const module = { exports: {} };\n" + block.group(1) + "\nconst R = module.exports, out = {};\n" + script + "\nconsole.log(JSON.stringify(out));"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout), page

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_gems_from_the_rock_and_thread_knots(self):
        """Mining's rare find: five gems, each one power, in three grades that each give more; found more often as the
        miner learns and the ore is richer, never more than 1 in 17; knots on the rarer pieces, none on rings and charms
        or a common piece, all a slot can hold on an epic or a legend. Old saves load with no gems, and a piece without
        knots is as it was."""
        out, page = self.rules(r"""
out.gems = R.GEMS.map(g => g.id); out.powers = R.GEMS.map(g => g.power); out.grades = R.GRADES;
out.rising = Object.values(R.GEM_POWER).every(v => v[0] < v[1] && v[1] < v[2]);
out.chance = [R.gemChance(1, 0), R.gemChance(40, 2), R.gemChance(75, 5), R.gemChance(99, 9)];
out.knots = { common: R.knotsFor("weapon", 0, 0.99), fineLow: R.knotsFor("weapon", 1, 0), fineHigh: R.knotsFor("weapon", 1, 0.99), epic: R.knotsFor("chest", 3, 0),
  legend: R.knotsFor("weapon", 4, 0), helmEpic: R.knotsFor("helm", 3, 0.5), ring: R.knotsFor("ring", 4, 0.99), charm: R.knotsFor("charm", 3, 0.99) };
out.cut = R.CUT;""")
        self.assertEqual(out["gems"], ["ember", "root", "ward", "gale", "star"])
        self.assertEqual(out["powers"], ["might", "vigor", "guard", "haste", "keen"])
        self.assertEqual(out["grades"], ["rough", "cut", "bright"]); self.assertTrue(out["rising"])
        c = out["chance"]; self.assertAlmostEqual(c[0], 0.0084, places=4); self.assertTrue(c[0] < c[1] < c[2] <= 0.06); self.assertEqual(c[3], 0.06)
        self.assertEqual(out["knots"], {"common": 0, "fineLow": 0, "fineHigh": 2, "epic": 2, "legend": 2, "helmEpic": 1, "ring": 0, "charm": 0})
        self.assertEqual(out["cut"], {"lvl": [8, 30], "xp": [40, 140]})
        for part in ("d.gems = d.gems || Array(WR.GEMS.length * 3).fill(0);",            # (an old save: no gems yet)
                     "if (it.kn) for (const g of it.kn) if (g >= 0)",                      # (a piece without knots: as it was)
                     "Math.random() < WR.gemChance(lv(\"mine\"), tier)",               # (its own dice: the play's chances don't move)
                     "keepGems(it); D.bag.splice(i, 1);", "D.coin += v.coin; keepGems(it); }",   # (salvage gives the gems back)
                     "Tie a thread-knot into ", "Cut three ", "Set a ",
                     'parts: o.coin >= 1e9 ? [] : parts, ok: parts.every(p => p.ok)'):                       # (a row that can't be paid says what's missing)
            self.assertIn(part, page)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_sets_of_three_salvage_and_the_drop_light(self):
        """Five sets of three: each piece in a slot of its own, every slot has a set, the powers and bonuses are the
        page's own, names don't repeat and a set's colour isn't a rarity's. A set piece is chosen on dice of its own after
        the piece is made, so the seeded game rolls as it did. Salvage gives thread from a Rare up and teaches Smithing at
        the anvil; the Loom won't reweave a set piece. A drop's column of light, a gem out of the rock and the slot's pips
        are wired."""
        out, page = self.rules(r"""
out.sets = R.SETS.map(s => ({ id: s.id, name: s.name, col: s.col, slots: s.pieces.map(p => p.k), names: s.pieces.map(p => typeof p.n === "string" ? [p.n] : Object.values(p.n)).flat(),
  powers: s.pieces.map(p => p.a.map(x => x[0])).flat().concat(s.two.map(x => x[0]), s.three.map(x => x[0])), two: s.two.length, three: s.three.length }));
out.powers = R.POWERS; out.drop = R.SET_DROP;
out.cover = ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"].map(k => R.setsFor(k).length);
out.weapon = ["blade", "axe", "bow", "staff", "x"].map(k => R.pieceName(R.SETS.find(s => s.id === "ember"), "weapon", k));
out.thread = [R.salvageThread(0, false, 0), R.salvageThread(1, false, 2), R.salvageThread(2, false, 0), R.salvageThread(3, false, 0), R.salvageThread(4, false, 0), R.salvageThread(3, true, 2)];
out.xp = [R.salvageXp(0, 0), R.salvageXp(5, 3)];""")
        affix = re.search(r"const AFFIX = \{(.*?)\n\};", page, re.S).group(1)
        self.assertEqual(out["powers"], re.findall(r"^  (\w+): \{", affix, re.M), "the rules' powers are the page's AFFIX")
        slots = {"weapon", "helm", "chest", "gloves", "boots", "ring", "charm"}
        self.assertEqual(len(out["sets"]), 5)
        names = [s["name"] for s in out["sets"]] + [n for s in out["sets"] for n in s["names"]]
        self.assertEqual(len(names), len(set(names)), "no name twice")
        rarity = {0xb8b0a0, 0x39ff88, 0x5ab8ff, 0xb06cff, 0xff2e88}
        for s in out["sets"]:
            self.assertEqual(len(s["slots"]), 3); self.assertEqual(len(set(s["slots"])), 3, s["id"]); self.assertTrue(set(s["slots"]) <= slots, s["id"])
            self.assertTrue(set(s["powers"]) <= set(out["powers"]), s["id"]); self.assertTrue(s["two"] and s["three"], s["id"])
            self.assertNotIn(s["col"], rarity, s["id"] + ": a colour of its own")
        self.assertTrue(all(out["cover"]), "every slot has a set")
        self.assertEqual(out["weapon"], ["Emberwright's Brand", "Emberwright's Splitter", "Emberwright's Flarebow", "Emberwright's Stoker", "Emberwright's Brand"])
        self.assertEqual(out["drop"], {"lvl": 10, "foe": 0.07, "elite": 0.15, "power": 0.25, "chest": 0.04})
        self.assertEqual(out["thread"], [0, 0, 1, 2, 3, 5]); self.assertEqual(out["xp"], [3, 32])
        # the set piece's own dice, and no dice of the play's in making it
        make = re.search(r"function makeSetPiece\(it\) \{.*?\n\}", page, re.S).group(0)
        self.assertNotRegex(make, r"\bR\(\)|\bri\(|\brr\(|\bpick\(")
        for part in ("if (setP && lvl >= WR.SET_DROP.lvl && (r === 2 || r === 3) && Math.random() < setP) makeSetPiece(it);",
                     "dropLoot(nd.x, nd.z, L + 1, k === 0 ? 1 : 0, true, WR.SET_DROP.chest)", "dropLoot(f.x, f.z, W.lvl + 2, k === 0 ? 2 : 1, true, WR.SET_DROP.power)",
                     "f.elite ? WR.SET_DROP.elite : WR.SET_DROP.foe",
                     "if (it.a.length && it.r < 4 && !it.set) { const o = { thread: th(2 + it.r)",          # (a set piece keeps its powers)
                     "thread: it.forged ? 0 : WR.salvageThread(it.r, !!it.set, it.tied | 0)", "it.tied = (it.tied | 0) + 1", "it.forged = 1", "D.thread += v.thread; keepGems(it); D.bag.splice(i, 1);",
                     "xp += WR.salvageXp(it.tier, it.r);", 'gainSkill("smith", xp, H.x, H.y + 2.4, H.z)',     # (the anvil teaches; the bag's own salvage doesn't)
                     "const COLUMN_H = [1.2, 1.6, 4, 6, 9];", "fxColumn(m, d.x, g0, d.z, hh,", "flat.sprite(shaftOf(col)", "flat.sprite(blobOf(col)",
                     "G.gemFx.push(", "gemFx: []", "GEM_EM", "pips: it.kn && it.kn.length ?", "itemLines(it, true)"):
            self.assertIn(part, page)
        bag = re.search(r"function salvageFocused\(\) \{.*?\n\}", page, re.S).group(0)
        self.assertNotIn("gainSkill", bag)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_six_skills_to_75_in_hours(self):
        """The curve: 75 is the top, each level costs more than the last, the six kinds of ore and tree open on the way,
        and a skill takes hours at a steady pace, not days: the gathering ones about three, the ones that use up what
        was gathered less."""
        out, page = self.rules(r"""
out.skills = R.SKILLS; out.max = R.MAX; out.total = R.TOTAL[R.MAX];
out.rising = R.TOTAL.every((v, i) => i < 2 || v > R.TOTAL[i - 1]) && Array.from({ length: 73 }, (_, i) => R.need(i + 2) > R.need(i + 1)).every(Boolean);
out.levels = [R.levelOf(0), R.levelOf(R.TOTAL[2] - 1), R.levelOf(R.TOTAL[2]), R.levelOf(R.TOTAL[75] - 1), R.levelOf(R.TOTAL[75]), R.levelOf(9e9)];
out.into = [R.into(0), R.into(R.TOTAL[40]), R.into(R.TOTAL[75])];
out.tiers = R.TIER_LVL; out.tierFor = [1, 11, 12, 37, 38, 64, 65, 75].map(R.tierFor);
out.hours = {}; for (const k of ["mine", "wood"]) out.hours[k] = R.hours(k) / 3600;
out.hours.smith = R.hours("smith", { walk: 0.1 }) / 3600; out.hours.fire = R.hours("fire", { walk: 0.1 }) / 3600;
out.hours.weave = R.hours("weave") / 3600;
out.slow = R.hours("mine", { tool: () => 0, walk: 0.5 }) / 3600;                // never a better pick, and half the time spent walking
// a delver who mines every level's best rock, a swing at a time, by the rules' own chances
let seed = 7; const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
let xp = 0, t = 0, ore = [0, 0, 0, 0, 0, 0];
while (R.levelOf(xp) < R.MAX) { const L = R.levelOf(xp), tier = R.tierFor(L); t += R.swing(tier); if (rnd() < R.chance(L, tier)) { xp += R.GATHER_XP[tier]; ore[tier]++; } }
out.played = t / 3600; out.ore = ore;
// all of it smelted and forged: does Smithing keep up (each kind of ore worked needs its level)?
let sx = 0, short = [];
for (let tier = 0; tier < 6; tier++) { if (R.levelOf(sx) < R.TIER_LVL[tier]) short.push(tier); sx += ore[tier] * (R.SMELT_XP[tier] + R.FORGE_XP[tier]); }
out.smithShort = short; out.smithAfter = R.levelOf(sx);
out.chance = [R.chance(1, 0), R.chance(12, 1), R.chance(75, 5), R.chance(75, 0), R.chance(1, 5)];
out.swing = [R.swing(0), R.swing(5)];
""")
        self.assertEqual(out["skills"], ["mine", "smith", "wood", "fire", "weave", "summon"])
        self.assertEqual(out["max"], 75)
        self.assertTrue(250000 < out["total"] < 350000, out["total"])
        self.assertTrue(out["rising"])
        self.assertEqual(out["levels"], [1, 1, 2, 74, 75, 75])
        self.assertEqual(out["into"], [0, 0, 1])
        self.assertEqual(out["tiers"], [1, 12, 24, 38, 52, 65])
        self.assertEqual(out["tierFor"], [0, 0, 1, 2, 3, 4, 5, 5])
        for k in ("mine", "wood"):
            self.assertTrue(2 < out["hours"][k] < 4, (k, out["hours"][k]))
        self.assertTrue(0.75 < out["hours"]["smith"] < 2.5, out["hours"])
        self.assertTrue(0.5 < out["hours"]["fire"] < 2, out["hours"])
        self.assertTrue(0.75 < out["hours"]["weave"] < 3.5, out["hours"])
        self.assertLess(out["slow"], 8)                                    # the slowest way is still an evening or two
        self.assertTrue(1.5 < out["played"] < 3.5, out["played"])         # (no walking in this one)
        self.assertEqual(out["smithShort"], [])                            # Smithing keeps up with what's mined
        self.assertEqual(out["smithAfter"], 75)
        self.assertEqual(out["chance"][0], 0.55)
        self.assertTrue(out["chance"][0] == out["chance"][1] < out["chance"][2] < out["chance"][3] == 0.95 and out["chance"][4] == 0)
        self.assertLess(out["swing"][1], out["swing"][0])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_weaving_from_the_stalk_to_the_loom(self):
        """Six cloths, a herb each, worth more as they go; what the Loom can do opens in order; the pack grows a size at
        a time and each asks a better cloth; finds unpicked give cloth and teach, a forged piece only a little practice
        and no cloth (or bars would turn into Weaving for nothing). Every one of these reaches the page's Loom."""
        out, page = self.rules(r"""
out.cloths = R.CLOTHS; out.n = [R.STRIP_XP, R.WEAVE_XP, R.LINING].map(a => a.length === 6 && a.every((v, i) => !i || v > a[i - 1]));
out.loom = R.LOOM.map(f => f.lvl); out.can = [R.loomCan(14, "Held thread"), R.loomCan(15, "Held thread"), R.loomCan(75, "No such")];
out.sew = [0, 1, 2, 3, 4, 5].map(R.sewCloth); out.thread = [R.loomThread(5, 29), R.loomThread(5, 30), R.loomThread(1, 75)];
out.cloth = [0, 1, 2, 3, 4].map(r => R.unpickCloth(r, false)); out.forged = [R.unpickCloth(4, true), R.unpickXp(3, 2, true) < R.unpickXp(3, 2, false)];
""")
        self.assertEqual(len(set(out["cloths"])), 6)
        self.assertEqual(out["n"], [True, True, True])
        self.assertEqual(out["loom"], sorted(out["loom"]))
        self.assertEqual(out["can"], [False, True, False])
        self.assertEqual(out["sew"], sorted(out["sew"]))
        self.assertEqual(out["thread"], [5, 4, 1])
        self.assertEqual(out["cloth"], [1, 1, 2, 2, 3])
        self.assertEqual(out["forged"], [0, True])
        self.assertEqual(len(re.search(r"CLOTHCOL = \[(.*?)\]", page).group(1).split(",")), 6)
        for part in ('label: "Weave " + D.fibre[t]', 'label: "Sew your pack larger', 'label: "Line " + it.n', '"Held thread"', '"Pattern"', '"Double weave"', 'label: "Unpick '):
            self.assertIn(part, page)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_creatures_and_mastery(self):
        """Summoning's creatures open in order and binding them all, with a pet's share of the other skills, reaches
        75; every one is a model the page has. Mastery gives a mantle and a weapon for each skill, and the weapon keeps
        two under the best that has dropped, growing when a better one does. The names are the game's own."""
        out, page = self.rules(r"""
out.kin = R.KIN.map(c => [c.id, c.kind, c.lvl, c.model]);
out.bonds = R.KIN.reduce((a, c) => a + c.bond, 0); out.kinship = R.KINSHIP * 5 * R.TOTAL[R.MAX]; out.total = R.TOTAL[R.MAX];
// bound in order as soon as each may be, with nothing else learned: how far does each bond carry?
let xp = 0, stuck = []; for (const c of R.KIN) { if (R.levelOf(xp + R.KINSHIP * 5 * R.TOTAL[c.lvl]) < c.lvl) stuck.push(c.id); xp += c.bond; }
out.stuck = stuck;
out.saddles = R.KIN.filter(c => c.kind === "mount").map(c => [c.saddle.tier, c.saddle.smith >= R.TIER_LVL[c.saddle.tier], c.speed > 1]);
out.pets = R.KIN.filter(c => c.kind === "pet").map(c => [c.found, c.help, c[c.help] || 0]);
out.mastery = R.SKILLS.map(k => [k, R.MASTERY[k].mantle, R.MASTERY[k].weapon, R.MASTERY[k].kind, !!R.MASTERY[k].perk]);
const a = R.masteryWeapon("mine", { p: 30, lvl: 14, tier: 3 }), b = R.masteryWeapon("mine", { p: 58, lvl: 25, tier: 5 });
out.under = [30 - a.p, 58 - b.p, a.lvl, b.lvl, a.kind, a.powers.length];
out.better = [R.betterDrop(null, { p: 1, lvl: 1 }), R.betterDrop({ p: 30, lvl: 14 }, { p: 31, lvl: 10 }), R.betterDrop({ p: 30, lvl: 14 }, { p: 30, lvl: 14 }), R.betterDrop({ p: 30, lvl: 14 }, { p: 12, lvl: 40 })];
out.fire = R.FIRE.map(f => f.lvl); out.can = [R.fireCan(14, "Torch"), R.fireCan(15, "Torch"), R.fireCan(75, "Long burning")];
""")
        self.assertEqual(len(out["kin"]), 8)
        self.assertEqual([c[2] for c in out["kin"]], sorted(c[2] for c in out["kin"]))
        self.assertEqual(out["kin"][0][2], 1)                              # the first may be bound at once
        self.assertEqual({c[1] for c in out["kin"]}, {"pet", "mount"})
        models = json.loads(re.search(r"\nconst MODELS = (\{.*?\});\s*/\* maker: end \*/", page, re.S).group(1))
        for c in out["kin"]:
            self.assertIn(c[3], models, c)
        self.assertGreaterEqual(out["bonds"] + out["kinship"], out["total"] * 0.95)    # binding them all, and a pet's share, is the road to 75
        self.assertLess(out["bonds"], out["total"])                        # …and binding alone is not: the other skills feed it
        self.assertEqual(out["stuck"], [])
        for tier, level_ok, faster in out["saddles"]:
            self.assertTrue(level_ok and faster)
        self.assertEqual(sorted({p[1] for p in out["pets"]}), ["carry", "gather", "learn", "light", "quick"])   # carry, gather, speed and more
        self.assertEqual([m[0] for m in out["mastery"]], ["mine", "smith", "wood", "fire", "weave", "summon"])
        self.assertEqual(len({m[1] for m in out["mastery"]} | {m[2] for m in out["mastery"]}), 12)             # twelve names, all different
        self.assertEqual({m[3] for m in out["mastery"]}, {"blade", "axe", "bow", "staff"})
        self.assertTrue(all(m[4] for m in out["mastery"]))
        self.assertEqual(out["under"], [2, 2, 14, 25, "axe", 3])
        self.assertEqual(out["better"], [True, True, False, False])
        self.assertEqual(out["fire"], sorted(out["fire"]))
        self.assertEqual(out["can"], [False, True, True])
        # an homage, never a copy: none of that game's own words, and never "skillcape"
        script = "".join(re.findall(r"<script>(.*?)</script>", page, re.S)[1:])
        script = re.sub(r'"[A-Za-z0-9+/=]{120,}"', '""', script)               # (a packed shape's bytes are no words: four letters in a row turn up by chance)
        self.assertIn("function startAttack", script)
        for word in ("runescape", "osrs", "jagex", "gielinor", "skillcape", "skill cape", "max cape", "lumbridge", "varrock", "falador", "mithril", "adamant", "runite",
                     "rune pickaxe", "tinderbox", "bank chest", "grand exchange", "total level", "magic logs", "yew logs", "willow"):
            self.assertNotIn(word, script.lower(), word)


MAKER_MARK = re.compile(r"/\* maker: ([a-z]+)((?: [a-z]+=[A-Za-z_$][\w$]*(?:,[A-Za-z_$][\w$]*)*)*) \*/(.*?)/\* maker: end \*/", re.S)
RIG_JS = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
eval(require("fs").readFileSync(process.argv[1], "utf8"));
const L3 = window.Low3D, B = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8")), out = {};
const r3 = a => a.map(v => Math.round(v * 1000) / 1000);
"""


class TheBigWorld(unittest.TestCase):
    """Low3D's parts for a world too big to hold at once, and for a moment worth marking: Stream (chunks made as the eye
    nears and given back as it leaves), Mesh.stamp (a thing made once, set down many times), Land.part (one part of the
    land into a mesh), Confetti and Banners (both in the game's own writing)."""

    def node(self, script, waits=False):
        r = subprocess.run(["node", "-e", RIG_JS.replace(", B = JSON.parse(require(\"fs\").readFileSync(process.argv[2], \"utf8\"))", "") + ("(async () => {" + script + "\nconsole.log(JSON.stringify(out)); process.exit(0); })().catch(e => { console.error(e); process.exit(1); });" if waits else script + "\nconsole.log(JSON.stringify(out));"),
                            os.path.join(BOX, "games", "low3d.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_world_held_a_neighbourhood_at_a_time(self):
        """Walking 400 m across a streamed world: what's held never grows past the neighbourhood, no frame carries more
        than one step of a chunk's making, every chunk opened is closed again, and nothing is made outside the world."""
        out = self.node(r"""
let held = 0, uploads = 0; const g3 = { upload(m) { held++; uploads++; const b = m.bounds(); return { n: m.n, x: b[0], y: b[1], z: b[2], r: b[3] }; }, free(h) { if (h) held--; }, sees: () => true, still() {} };
const land = new L3.Land(600, 240, 0).fill((x, z) => Math.sin(x * 0.05) * 2 + Math.cos(z * 0.07));
const tree = new L3.Mesh(64); L3.Kit.pine(tree, 0, 0, 0, 1, 0x4a3426, 0x2e5a3a);
let opened = 0, closed = 0, outside = 0, lit = 0;
const st = new L3.Stream({ cell: 30, near: 2, open(c) { opened++; if (Math.abs(c.ix) > 10) outside++; c.data = { trees: [[c.x0 + 5, c.z0 + 5], [c.x0 + 20, c.z0 + 12]] }; }, close(c) { closed++; },
  has: (ix, iz) => Math.abs(ix) <= 10 && Math.abs(iz) <= 10,
  build(c, base, glow, step) { if (step === 0) { land.part(base, land.cellOf(c.x0), land.cellOf(c.z0), land.cellOf(c.x1), land.cellOf(c.z1), () => 0x446644); return false; }
    for (const t of c.data.trees) base.stamp(tree, t[0], land.at(t[0], t[1]), t[1], 1.3, 1.2); glow.at(c.x0 + 3, 1, c.z0 + 3); glow.box(0, 0, 0, 1, 1, 1, 0xff00ff); return true; },
  light: { sun: [0.3, 0.8, 0.2], sunCol: 0xffffff, amb: 0x556677, ground: 0x222222 }, sky() { lit++; return 1; }, verts: 300 });
st.fill(g3, 0, 0);
out.filled = [st.list.length, held, opened]; out.tris = st.base.n / 3; out.ready = !st.pending(0, 0);
let maxHeld = 0, maxSteps = 0, x = 0, behind = 0;
for (let i = 0; i < 4000; i++) { x += 0.1; const s0 = st.steps; st.update(g3, x, 0); maxSteps = Math.max(maxSteps, st.steps - s0); maxHeld = Math.max(maxHeld, held); if (!st.at(x, 0) || st.at(x, 0).state !== 4) behind++; }
out.walk = { maxHeld, maxSteps, behind, outside, open: opened - closed, list: st.list.length };
const c = st.at(100, 0), was = c && c.h; st.fill(g3, 100, 0); const u0 = uploads; st.remake(100, 0); const old = st.at(100, 0).h; st.update(g3, 100, 0); out.kept = st.at(100, 0).h === old;   // (its old mesh is drawn while the new one is made)
for (let i = 0; i < 30; i++) st.update(g3, 100, 0); out.remade = [uploads - u0, st.at(100, 0).h !== old];
st.unload(); out.unloaded = [held, st.list.length > 0]; st.fill(g3, 100, 0); out.back = held;
st.free(); out.freed = [st.list.length, held, opened - closed];
""")
        self.assertEqual(out["filled"], [25, 25, 25])                      # five by five round the eye
        self.assertTrue(out["ready"])
        self.assertGreater(out["tris"], 250)
        w = out["walk"]
        self.assertLessEqual(w["maxHeld"], 36)                              # never more than the neighbourhood and its margin
        self.assertEqual(w["maxSteps"], 1)                                  # one step of one chunk's making a frame
        self.assertEqual(w["behind"], 0)                                    # the ground under the walker was always there
        self.assertEqual(w["outside"], 0)
        self.assertLessEqual(w["open"], 49)
        self.assertTrue(out["kept"])
        self.assertEqual(out["remade"], [1, True])
        self.assertEqual(out["unloaded"], [0, True])
        self.assertEqual(out["back"], 25)
        self.assertEqual(out["freed"], [0, 0, 0])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_thing_made_once_and_stamped(self):
        """A stamp is the thing as building it there would have made it (place, turn, size, the way its faces look),
        with what lights itself left alone by a shade; and a mesh emptied keeps its memory."""
        out = self.node(r"""
const a = new L3.Mesh(8); a.tri(1, 2, 0, 0, 2, 1, 0, 3, 0, 0xff8040); a.glow = 127; a.tri(0, 0, 0, 1, 0, 0, 0, 1, 0, 0x204060);
const b = new L3.Mesh(8); b.stamp(a, 10, 0, 10, Math.PI / 2, 2, 2, 0.5);
const m = new L3.Mesh(8); m.at(10, 0, 10, Math.PI / 2, 2); m.tri(1, 2, 0, 0, 2, 1, 0, 3, 0, 0xff8040);
out.same = [0, 1, 2, 5, 6, 7, 10, 11, 12].every(i => Math.abs(m.f[i] - b.f[i]) < 1e-4) && [12, 13, 14].every(i => Math.abs(m.i8[i] - b.i8[i]) <= 1);
out.shaded = [b.u8[16], b.u8[17], b.u8[18]]; out.lit = [b.u8[3 * 20 + 16], b.u8[3 * 20 + 17], b.u8[3 * 20 + 18], b.i8[3 * 20 + 15]];
out.n = b.n; const cap = b.cap; b.reset(); out.reset = [b.n, b.cap === cap, b.lit];
const c = new L3.Mesh(8); c.add(a, true); out.added = [c.n, c.i8[15], c.i8[3 * 20 + 15]];
const land = new L3.Land(40, 16, 0).fill((x, z) => x * 0.1); const p = new L3.Mesh(64); land.part(p, 4, 4, 8, 6, (h, steep) => steep > 0.5 ? 0xff0000 : 0x00ff00);
let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9, up = true; for (let i = 0; i < p.n; i++) { x0 = Math.min(x0, p.f[i * 5]); x1 = Math.max(x1, p.f[i * 5]); z0 = Math.min(z0, p.f[i * 5 + 2]); z1 = Math.max(z1, p.f[i * 5 + 2]); if (p.i8[i * 20 + 13] <= 0) up = false; }
out.part = [p.n / 3, x0, x1, z0, z1, up, land.cellOf(-10), land.cellOf(0)];
""")
        self.assertTrue(out["same"])
        self.assertEqual(out["shaded"], [127, 64, 32])                      # half as bright
        self.assertEqual(out["lit"], [0x20, 0x40, 0x60, 127])               # its own light: as it was
        self.assertEqual(out["n"], 6)
        self.assertEqual(out["reset"], [0, True, 0])
        self.assertEqual(out["added"], [6, 127, 127])
        self.assertEqual(out["part"], [16, -10, 0, -10, -5, True, 4, 8])    # 4 × 2 cells, two triangles each, facing up

    # a canvas that measures: a letter's width from its code, a capital 0.72 of the size high
    MEASURE = r"""
document.createElement = () => { const c = { width: 0, height: 0, style: {}, inked: [] }, t = { font: "", canvas: c };
  const g = new Proxy(t, { get: (o, k) => k in o ? o[k] : k === "measureText" ? s => { const m = +(/(\d+)px/.exec(o.font) || [0, 30])[1]; let w = 0; for (const ch of s) w += (0.35 + ((ch.charCodeAt(0) * 7) % 11) / 25) * m; return { width: w, actualBoundingBoxAscent: m * 0.72 }; }
    : k === "fillText" ? (ch, x, y) => { c.inked.push([ch, x, y]); } : () => ({ addColorStop() {} }), set: (o, k, v) => { o[k] = v; return true; } });
  c.getContext = () => g; return c; };
const FACE = { face: "Any", weight: 700 }, SPANISH = "\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00f1\u00bf\u00a1\u00e7\u00e0\u00e2\u00ea\u00c1\u00c9\u00cd\u00d3\u00da\u00dc\u00d1\u00c7\u00c0\u00c2\u00ca\u2026";
"""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_letters_with_their_accents(self):
        """Every language written in our letters, in pixels and smooth; and the plain letters where they always were, so
        a game in English draws what it did, from a sheet the size it was."""
        out = self.node(self.MEASURE + r"""
const ui = new L3.UI(), L = ui.L; ui.begin(480, 270); const plain = Object.keys(L3.GLYPHS);
out.plain = [L.plain === plain.length, plain.every((c, i) => L.GI[plain[i].charCodeAt(0)] >= 0), plain.every((c, i) => L.GU[i] === i % 42 * 6 && L.GV[i] === (i / 42 | 0) * 8 && L.GT[i] === 0 && L.GH[i] === 7)];
out.missing = [...SPANISH].filter(c => L.GI[L.code(c, 0)] < 0); out.raw = [...SPANISH].filter(c => c < "\u0100" && L.GI[c.charCodeAt(0)] < 0);   // (a page may look for the letter itself)
const places = new Set(), over = []; for (let i = 0; i < L.rows.length; i++) { for (let y = 0; y < L.GH[i]; y++) for (let x = 0; x < 5; x++) { const at = (L.GU[i] + x) + "," + (L.GV[i] + y); if (places.has(at)) over.push(i); places.add(at); } if (L.GV[i] + L.GH[i] > 40 || L.GU[i] + 5 > 256) over.push(i); }
out.over = over; out.same = ["\u00e9", "\u00c9"].map(c => ui.width(c, 1)).concat(ui.width("E", 1));
ui.text("E", 10, 20, 2, 1); ui.text("\u00e9", 10, 20, 2, 1); ui.text("\u00e7", 10, 20, 2, 1); { const seen = {}; out.twins = []; for (const c in L.GI) if (L.GI[c] >= 0 && !(c >= 224 && c < 255)) { const k = L.GT[L.GI[c]] + ":" + L.rows[L.GI[c]]; if (seen[k]) out.twins.push([seen[k], c]); seen[k] = c; } }
out.high = [0, 1, 2].map(i => [ui.q[i * 16 + 1], ui.q[i * 16 + 5]]);
const s = new L3.UI(FACE); s.begin(1920, 1080); s.text("Plain words, 1 2 3", 0, 0, 6, 1); out.small = [s.sw, s.sh, s.tall, s.sheet().inked.some(q => q[0] > "\u00a0" && q[0] !== "\u2026")]; s.text("Wait\u2026", 0, 0, 6, 1); out.dots = [s.tall, s.letters().at[0x85] >= 0];
const first = JSON.stringify(s.letters().list.filter(q => !q.up)); s.text("a\u00f1o", 0, 40, 6, 1); out.tall = [s.sw, s.sh, s.tall, s.sheet().inked.some(q => q[0] === "\u00f1"), JSON.stringify(s.letters().list.filter(q => !q.up)) === first];
const Z = s.letters(); out.caps = ["\u0178", "\u00ff", "\u0152", "\u0153"].filter(c => Z.list[Z.at[Z.code(c, 0)]].s !== c); out.lost = [...SPANISH].filter(c => !(Z.at[Z.code(c, 0)] >= 0)); out.off = Z.list.filter(q => q.u + q.w > 512 || q.v + q.up + Z.line > 512 || (q.up ? q.v < 257 : q.v + Z.line > 256)).length;
const early = new L3.UI(Object.assign({ marks: true }, FACE)); out.early = [early.tall, early.sh]; s.again(); out.again = [s.tall, s.sh, s.letters() !== Z];
""")
        self.assertEqual(out["plain"], [True, True, True])
        self.assertEqual((out["missing"], out["raw"], out["over"], out["lost"], out["off"]), ([], [], [], [], 0))
        self.assertEqual((out["twins"], out["caps"], out["dots"]), ([], [], [False, True]))   # (no two alike; … in English too)
        self.assertEqual(out["same"], [5, 5, 5])                            # (a mark takes no width)
        self.assertEqual(out["high"], [[20, 34], [16, 34], [20, 38]])       # E; its mark two rows above; the hook two below
        self.assertEqual(out["small"], [512, 256, False, False])            # English: the sheet it was,
        self.assertEqual(out["tall"], [512, 512, True, True, True])         # and twice that from the first mark, nothing moved
        self.assertEqual((out["early"], out["again"]), ([True, 512], [True, 512, True]))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_text_box(self):
        """Lines broken between words, a boxful at a time, letter by letter; a press shows the rest, then goes on."""
        out = self.node(self.MEASURE + r"""
const T = "\u00a1Juncal estaba ah\u00ed desde el principio!  \u00bfQu\u00e9 har\u00e1? Us\u00f3 algo y envi\u00f3\nunapalabralargu\u00edsimaquenocabe fin, y  otra. ", flat = s => s.replace(/\s/g, "");
out.wide = []; out.lost = [];
for (const look of [null, FACE]) for (const h of [216, 1080]) { const ui = new L3.UI(look); ui.begin(h * 16 / 9, h);
  for (let room = 20; room < 900; room += 37) for (const k of [1, 2, 2.5]) { const l = ui.wrap(T, k, room); if (l.some(x => x.length > 1 && ui.width(x, k) > room + 1e-6)) out.wide.push([h, room, k]); if (flat(l.join("")) !== flat(T)) out.lost.push([h, room, k]); } }
const ui = new L3.UI(); ui.begin(480, 270); out.lines = ui.wrap("one two  three\n\nfour", 1, 48);
const heard = [], S = new L3.Speech({ rows: 2, cps: 30, rest: 0.5, on: c => heard.push(c) }); out.shut = [S.open, S.press(), S.step(1)];
const draw = w => { ui.begin(480, 270); S.draw(ui, 0, 0, w, 1, 1); return ui.n; };
S.say("One. Two three four five six seven"); out.before = S.press(); draw(60); out.pages = [S.pages, S.page, S.full, ui.n];
let t = 0; while (S.seen < 4) { S.step(1 / 60); t += 1 / 60; } const dot = t; while (S.seen < 5) { S.step(1 / 60); t += 1 / 60; } out.rest = [Math.round(dot * 100), Math.round((t - dot) * 100)];
out.some = draw(60); out.presses = []; while (S.open) { out.presses.push(S.press()); draw(60); } out.heard = heard.join("");
S.say(T); draw(150); const kept = []; for (const w of [150, 90, 300, 60, 200]) { const was = S.seen; draw(w); kept.push(S.seen >= was && S.seen >= S.from && S.seen <= S.end()); for (let i = 0; i < 30; i++) S.step(1 / 60); if (S.full) S.press(); } out.kept = kept;
S.say("a\u0301"); draw(90); out.one = S.s.length; S.say(""); draw(90); out.none = [S.full, S.press(), S.open];
const Q = new L3.Speech({ cps: 0, rows: 1 }); Q.say("all of it at once"); Q.draw(ui, 0, 0, 60, 1, 1); out.once = [Q.full, Q.seen === Q.end(), Q.press(), Q.full];
const E2 = new L3.Speech({ rows: 2, cps: 0 }); E2.say("Has ganado.\nSubes al nivel 5.\n"); E2.draw(ui, 0, 0, 200, 1, 1); out.last = E2.pages;
// the arrow never on the words, and none where it isn't wanted
out.under = 0; out.boxes = 0; for (const [w, h, k, look] of [[384, 216, 1, null], [1920, 1080, 6, FACE]]) { const u = new L3.UI(look); for (let room = 60; room < 320; room += 7) { const B = new L3.Speech({ cps: 0 }); B.say(T + T + T); while (B.open) {
  u.begin(w, h); B.draw(u, 0, 0, room * k, k, 1); const A = u.n - 1, at = i => [0, 2, 4, 6].map(j => u.q[i * 16 + j]).concat([1, 3, 5, 7].map(j => u.q[i * 16 + j])), a = at(A), lo = Math.min(...a.slice(0, 4)), top = Math.min(...a.slice(4)); out.boxes++;
  for (let i = 0; i < A; i++) { const q = at(i); if (Math.max(...q.slice(0, 4)) > lo && Math.max(...q.slice(4)) > top) { out.under++; break; } } B.press(); } } }
const N = new L3.Speech({ cps: 0, arrow: false }); N.say("go"); ui.begin(480, 270); N.draw(ui, 0, 0, 90, 1, 1); out.bare = ui.n;
""")
        self.assertEqual((out["wide"], out["lost"]), ([], []))
        self.assertEqual(out["lines"], ["one two", "three", "", "four"])
        self.assertEqual(out["shut"], [False, "", False])
        self.assertEqual((out["before"], out["pages"]), ("", [2, 0, False, 0]))      # (nothing to press before it has been drawn)
        self.assertEqual(out["rest"], [13, 53])                                       # a letter a thirtieth, a full stop's wait after it
        self.assertEqual(out["some"], 4)                                              # (a space isn't drawn)
        self.assertEqual(out["presses"], ["all", "next", "all", "done"])
        self.assertEqual(out["heard"], "One.")
        self.assertEqual(out["kept"], [True] * 5)
        self.assertEqual((out["last"], out["under"], out["bare"]), (1, 0, 2))
        self.assertGreater(out["boxes"], 60)
        self.assertEqual((out["one"], out["none"], out["once"]), (1, [True, "done", False], [True, True, "next", True]))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_pictures_beside_the_letters(self):
        """Coloured pictures on a sheet of their own, drawn with the letters in one call; a list without any draws as it
        did; places given back are used again, so icons that come and go for a week take no more room."""
        out = self.node(self.MEASURE + r"""
const said = [], gl = new Proxy({}, { get: (t, k) => typeof k !== "string" ? undefined : /^[A-Z0-9_]+$/.test(k) ? k : k in t ? t[k] : (...a) => { said.push([k, ...a]); return k === "createTexture" ? { n: said.length } : {}; }, set: (t, k, v) => { t[k] = v; return true; } });
const g3 = { gl, canvas: { width: 640, height: 360 }, calls: 0, asked: [], vao: null, prog(n) { this.asked.push(n); return n; }, use: () => ({ uView: 1, uTex: 2, uPics: 3 }), picture: () => ({}) };
const art = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }, kinds = () => said.map(a => a[0]).filter(k => /tex.*Image|drawArrays|generate/.test(k)), done = () => { const k = kinds(); said.length = 0; const r = [g3.asked.splice(0), k]; return r; };
const ui = new L3.UI(); ui.begin(640, 360); out.none = ui.pic("fern", 0, 0); ui.text("AB", 4, 4, 2, 1); ui.end(); ui.show(g3); out.plain = done();
const P = ui.pictures(); out.same = P === ui.pictures({ size: 64 }); out.added = [P.add("fern", art(64, 64)), P.add("face", art(300, 400), 120, 160), P.add("huge", art(900, 900))]; out.size = [P.size("fern"), P.size("face"), P.size("huge"), P.has("face")];
ui.show(g3); out.still = done();                                    // (none in the list yet)
const list = () => { ui.begin(640, 360); ui.panel(0, 0, 100, 60, 4, 1); ui.pic("fern", 10, 10); ui.pic("face", 80, 10, 60, 80, 0.5, true); ui.text("FERN", 10, 90, 2, 1); ui.end(); };
list(); ui.show(g3); out.first = done(); out.calls = g3.calls; const v = ui.vf, fern = P.at.get("fern"), face = P.at.get("face"), i = ui.n - 6;
const q = [...Array(ui.n).keys()].filter(i => ui.q[i * 16 + 14] === 1); out.pics = q.length; out.uv = [v[q[0] * 30 + 2] * 512 === fern.x, v[q[0] * 30 + 3] * 512 === -fern.y, ui.q[q[1] * 16 + 8] === face.x + face.w, ui.q[q[1] * 16 + 10] === face.x, ui.vu[q[1] * 120 + 19]];
P.add("leaf", art(32, 32)); list(); ui.show(g3); out.later = done(); list(); ui.show(g3); out.again = done()[1];
ui.begin(640, 360); ui.text("AB", 4, 4, 2, 1); ui.end(); ui.show(g3); out.back = done();
// the 2D canvas: cut from the sheet itself, and turned round
const drawn = [], ctx = new Proxy({ canvas: { width: 640, height: 360 } }, { get: (t, k) => k in t ? t[k] : (...a) => { drawn.push([k, ...a]); }, set: (t, k, x) => { t[k] = x; return true; } });
const flat = new L3.UI(); flat.pics = P; flat.begin(640, 360); flat.pic("fern", 10, 20); flat.pic("face", 80, 10, 60, 80, 0.5, true); flat.end(); flat.show(null, ctx);
out.flat = drawn.filter(a => a[0] === "drawImage").map(a => [a[1] === P.c, ...a.slice(2)]); out.turned = drawn.filter(a => a[0] === "scale" || a[0] === "translate"); out.want = [fern.x, fern.y, face.x, face.y];
// a year of icons and portraits: never two in one place, never out of room, nothing kept of those that went
const B = new L3.Pictures(), rnd = L3.U.rand(5), on = []; let no = 0, over = 0, most = 0;
for (let i = 0; i < 20000; i++) { if (on.length >= 14) B.drop(on.splice(rnd() * on.length | 0, 1)[0]); const big = rnd() < 0.2 && on.filter(n => n[0] === "p").length < 3, n = (big ? "p" : "i") + i; if (B.add(n, art(8, 8), big ? 120 : 64, big ? 160 : 64)) on.push(n); else no++;
  if (i % 50 === 0) { const l = [...B.at.values()].map(p => p.r); for (let a = 0; a < l.length; a++) { if (l[a].X + l[a].W > 512 || l[a].Y + l[a].H > 512) over++; for (let b = 0; b < a; b++) if (l[a].X < l[b].X + l[b].W && l[b].X < l[a].X + l[a].W && l[a].Y < l[b].Y + l[b].H && l[b].Y < l[a].Y + l[a].H) over++; } } most = Math.max(most, B.free.length + B.news.length + B.shelves.length + B.at.size); }
out.year = [no, over, most < 120]; for (const n of on) B.drop(n); out.empty = [B.at.size, B.free.length, B.y];
// one kept for good and the rest in every size, region after region: what a new sheet would take, this one takes
const C = new L3.Pictures(), side = () => 20 + (rnd() * 111 | 0); C.add("coin", art(24, 24)); let worse = 0, met = 0;
for (let k = 0; k < 1500; k++) { const F = new L3.Pictures(); F.add("coin", art(24, 24)); const set = [0, 1, 2, 3, 4, 5].map(i => ["r" + i, side(), side()]); let a = 0, b = 0; for (const [n, w, h] of set) { if (C.add(n, art(8, 8), w, h)) a++; if (F.add(n, art(8, 8), w, h)) b++; } if (a < b - 1) worse++;
  const l = [...C.at.values()].map(p => p.r); for (let a = 0; a < l.length; a++) for (let b = 0; b < a; b++) if (l[a].X < l[b].X + l[b].W && l[b].X < l[a].X + l[a].W && l[a].Y < l[b].Y + l[b].H && l[b].Y < l[a].Y + l[a].H) met++; for (const [n] of set) C.drop(n); }
out.regions = [worse, met, C.shelves.length < 3, C.add("big", art(8, 8), 400, 400)];
// the same size again stays where it was; a broken or unloaded one is refused and costs nothing
const M = new L3.Pictures(); for (const n of ["a", "b", "c"]) M.add(n, art(64, 64)); const was = M.at.get("c").x; M.drop("a"); M.add("c", art(64, 64)); out.stays = M.at.get("c").x === was; const v0 = M.ver;
out.broken = [M.add("b", { naturalWidth: 0, naturalHeight: 0, width: 64, height: 64 }, 64, 64), M.add("x", art(0, 0), 64, 64), M.has("b"), M.has("x"), M.ver - v0];
""")
        self.assertEqual((out["none"], out["same"]), (False, True))
        self.assertEqual(out["plain"], [["ui"], ["drawArrays"]])
        self.assertEqual(out["still"], [["uiPics", "ui"], ["texImage2D", "generateMipmap", "drawArrays"]])   # (sent when added: behind the fade, not when first shown)
        self.assertEqual((out["added"], out["size"]), ([True, True, False], [[64, 64], [120, 160], None, True]))
        self.assertEqual(out["first"], [["uiPics"], ["drawArrays"]])          # one call, letters and all
        self.assertEqual((out["calls"], out["pics"], out["uv"]), (3, 2, [True, True, True, True, 127]))
        self.assertEqual(out["later"], [["uiPics"], ["texSubImage2D", "generateMipmap", "drawArrays"]])  # (only what's new is sent)
        self.assertEqual(out["again"], ["drawArrays"])
        self.assertEqual(out["back"], [["ui"], ["drawArrays"]])
        x, y, fx, fy = out["want"]
        self.assertEqual(out["flat"], [[True, x, y, 64, 64, 10, 20, 64, 64], [True, fx, fy, 120, 160, 80, 10, 60, 80]])
        self.assertEqual(out["turned"], [["translate", 220, 0], ["scale", -1, 1]])
        self.assertEqual((out["year"], out["empty"]), ([0, 0, True], [0, 0, 8]))
        self.assertEqual((out["regions"], out["stays"], out["broken"]), ([0, 0, True, True], True, [False, False, True, False, 0]))

    PACKS = r"""
const asked = [], live = new Set(), files = {}, sleep = ms => new Promise(r => setTimeout(r, ms)), soonish = () => new Promise(r => setImmediate(r));
const until = async f => { for (let i = 0; i < 2000; i++) { if (f()) return; await sleep(5); } throw new Error("never: " + f); };   // (waited for, not timed)
// a server: a file's bytes, or how it fails
globalThis.fetch = (url, o) => { asked.push([url, o.mode, o.redirect]); const n = url.replace(/^.*\//, "").replace(/\?.*/, ""), f = files[n]; return new Promise((yes, no) => {
  const dead = () => no(Object.assign(new Error("aborted"), { name: "AbortError" })); if (o.signal) o.signal.addEventListener("abort", dead);
  setImmediate(() => { if (f === "line" || (f && f.fails > 0 && f.fails--)) return no(new TypeError("no line")); if (f === "never") return; if (f == null) return yes({ ok: false, status: 404 });
    const b = f.data || new Uint8Array(f.size || 10), cut = [b.slice(0, b.length >> 1), b.slice(b.length >> 1)]; yes({ ok: true, status: 200, headers: new Map([["Content-Length", String(b.length)]]), body: { getReader: () => ({ read: async () => { await soonish(); return cut.length ? { done: false, value: cut.shift() } : { done: true }; } }) } }); }); }); };
const make = (o) => new L3.Packs(Object.assign({ open: (b, n) => { live.add(n); return { n, size: b.byteLength }; }, close: (v, n) => { live.delete(n); } }, o)), fails = p => p.then(() => "came", e => e.message);
"""

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_packs_only_from_the_game_s_own_folder(self):
        out = self.node(self.PACKS + r"""
const P = make(); out.bad = []; for (const n of ["../wyrd/x.bin", "/etc/x", "//far.example/x", "https://far.example/x", "a/../../x", "a\\b", "x?y", "x#y", "%2e%2e/x", ".", "..", "", "a//b", " x", "x:80", "data:,x", null, 7]) { const r = await fails(P.load(n)); if (!/no such file/.test(r)) out.bad.push([n, r]); try { P.soon(n); out.bad.push(n); } catch (e) { /* as it should */ } }
out.base = ["../", "/", "https://far.example/", "a//", "//x/", "packs/../.."].filter(b => { try { new L3.Packs({ base: b }); return true; } catch (e) { return false; } });
out.none = asked.length; files["fern.bin"] = {}; files["moss.json"] = { data: new TextEncoder().encode('{"name":"\u00f1u"}') };
await P.load("birds/fern.bin"); await new L3.Packs({ base: "" }).load("fern.bin"); const J = new L3.Packs({ base: "data", files: { "moss.json": { v: "a b", bytes: 15 } } }); out.json = (await J.load("moss.json"))[0].name; out.unlisted = [await fails(J.load("fern.bin")), await fails(J.load("constructor"))]; out.asked = asked;
""", waits=True)
        self.assertEqual((out["bad"], out["base"], out["none"], out["json"]), ([], [], 0, "\u00f1u"))
        self.assertEqual(out["asked"], [[u, "same-origin", "error"] for u in ("packs/birds/fern.bin", "fern.bin", "data/moss.json?v=a%20b")])
        self.assertTrue(all("no such file" in m for m in out["unlisted"]), out["unlisted"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_packs_come_and_go(self):
        """Two hundred opened, never more than a few kept; the ones on the screen stay; a failed line is tried again."""
        out = self.node(self.PACKS + r"""
const P = make({ keep: 4 }); let most = 0; for (let i = 0; i < 200; i++) { files["p" + i] = { size: 1000 + i }; const [v] = await P.load("p" + i); if (v.size !== 1000 + i || P.get("p" + i) !== v) out.wrong = i; most = Math.max(most, live.size); } out.most = most; out.left = [...live]; out.kept = P.at.size;
P.hold("p196"); P.get("p197"); await P.load("p5"); await P.load("p6"); out.used = [...live].sort(); await P.load("p7"); await P.load("p8"); out.held = live.has("p196"); P.release("p196"); await P.load("p9"); out.freed = live.has("p196");
const six = ["p10", "p11", "p12", "p13", "p14", "p15"]; const got = await P.load(...six); out.six = [got.map(v => v.n).join() === six.join(), six.every(n => P.get(n))]; await P.load("p16"); out.after = live.size;
asked.length = 0; const same = P.load("p20", "p21"), also = P.load("p20"); P.soon("p22", "p23"); P.load("p24"); out.part = P.progress("p20", "p21", "p16"); await Promise.all([same, also]); await until(() => P.progress("p24", "p23", "p22") === 1); out.order = asked.map(a => a[0].slice(6)); out.done = P.progress("p24", "p23");
files.shaky = { fails: 2 }; out.shaky = [(await P.load("shaky"))[0].n, asked.filter(a => /shaky/.test(a[0])).length]; files.dead = "line"; out.dead = [await fails(P.load("dead")), asked.filter(a => /dead/.test(a[0])).length, P.at.has("dead")];
out.gone = [await fails(P.load("nowhere")), asked.filter(a => /nowhere/.test(a[0])).length]; files.dead = {}; out.back = (await P.load("dead"))[0].n;
const Q = make({ stall: 300, most: 5000 }); files.big = { size: 6000 }; out.big = await fails(Q.load("big")); files.never = "never"; const t = Date.now(); out.never = await fails(Q.load("never")); out.tries = asked.filter(a => /never/.test(a[0])).length;
const early = fails(P.load("p30")); P.drop("p30"); out.let = await early; await sleep(20); out.ghost = live.has("p30"); const B = new L3.Packs({ open() { throw new Error("damaged"); } }); out.damaged = [await fails(B.load("p1")), B.at.size, B.busy];
// what a game does wrong, or at an odd moment, stops nothing: a close() that throws, an open() that answers later, a pack let go of in its own open()
process.on("uncaughtException", e => (out.said = (out.said || []).concat(e.message))); let shut = 0;
const T = new L3.Packs({ keep: 1, close() { shut++; throw new Error("twice given back"); } }); for (const n of ["p1", "p2", "p3", "p4"]) await T.load(n); T.clear(); await until(() => (out.said || []).length >= 4); out.throws = [shut, T.at.size];
let gate = null; const at = n => until(() => gate && gate.n === n), Z = new L3.Packs({ keep: 1, open: (b, n) => new Promise((yes, no) => { gate = { n, yes, no }; }), close: v => { out.late = (out.late || []).concat(v); } });
const z1 = Z.load("p1"); await at("p1"); out.early2 = Z.get("p1"); gate.yes("p1!"); await z1; out.then = Z.get("p1"); const z2 = fails(Z.load("p2")); await at("p2"); gate.no(new Error("no picture in it")); out.decode = await z2;
gate = null; const z4 = Z.load("p2"); await at("p2"); gate.yes("p2!"); out.decode2 = (await z4)[0]; const z3 = fails(Z.load("p3")); await at("p3"); Z.drop("p3"); out.mid = await z3; gate.yes("p3!"); await until(() => out.late.length > 1); out.closed = out.late;
const K = make({ keep: 2 }); const k1 = K.load("p1"); K.release("p1"); await k1; for (const n of ["p2", "p3", "p4"]) await K.load(n); out.early3 = K.at.has("p1"); K.hold("p4"); for (const n of ["p5", "p6", "p7"]) await K.load(n); out.still = !!K.get("p4"); K.clear();
const I = make({ open(b, n) { live.add("I" + n); I.clear(); return n; }, close: (v, n) => { live.delete("I" + n); } }); await fails(I.load("p1")); await sleep(5); out.inside = [...live].filter(n => n[0] === "I");
asked.length = 0; const N = make(); for (let i = 0; i < 30; i++) { N.soon("absent"); await sleep(4); } out.nags = asked.length; await fails(N.load("absent")); out.asks = asked.length;
const AC = globalThis.AbortController; delete globalThis.AbortController; const O = make({ stall: 300 }); files.never2 = "never"; out.old = await Promise.all([fails(O.load("never")), fails(O.load("never2")), fails(O.load("p1"))]); globalThis.AbortController = AC; O.clear();
P.clear(); out.empty = [live.size, P.at.size, P.queue.length]; await until(() => !P.busy && !Q.busy); out.idle = [P.busy, Q.busy];
""", waits=True)
        self.assertNotIn("wrong", out)
        self.assertEqual((out["most"], out["kept"], out["left"]), (4, 4, ["p196", "p197", "p198", "p199"]))
        self.assertEqual(out["used"], ["p196", "p197", "p5", "p6"])           # (198 and 199 were used longest ago)
        self.assertEqual((out["held"], out["freed"], out["six"], out["after"]), (True, False, [True, True], 4))
        self.assertEqual(out["order"], ["p20", "p21", "p24", "p22", "p23"])   # (asked for once; what's waited for goes first)
        self.assertTrue(0 < out["part"] < 1, out["part"]); self.assertEqual(out["done"], 1)
        self.assertEqual((out["shaky"], out["dead"], out["back"]), (["shaky", 3], ["no line", 3, False], "dead"))
        self.assertEqual(out["gone"], ["Packs: nowhere answered 404", 1])     # (not there: asked once)
        self.assertEqual((out["big"], out["never"], out["tries"]), ("Packs: big is too big", "Packs: never stopped coming", 3))
        self.assertEqual((out["let"], out["ghost"], out["damaged"]), ("Packs: p30 was let go", False, ["damaged", 0, 0]))
        self.assertEqual((out["throws"], out["said"]), ([4, 0], ["twice given back"] * 4))
        self.assertEqual((out["early2"], out["then"], out["decode"], out["decode2"]), (None, "p1!", "no picture in it", "p2!"))
        self.assertEqual((out["mid"], out["closed"]), ("Packs: p3 was let go", ["p1!", "p3!"]))
        self.assertEqual((out["early3"], out["still"], out["inside"]), (False, True, []))
        self.assertEqual((out["nags"], out["asks"]), (1, 2))                  # (asked for every frame, a file that isn't there is fetched once)
        self.assertEqual(out["old"], ["Packs: never stopped coming", "Packs: never2 stopped coming", "came"])
        self.assertEqual((out["empty"], out["idle"]), ([0, 0, 0], [0, 0]))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_paper_in_the_air_and_lines_that_stack(self):
        """Confetti: a fixed pool, thrown and let fall, all of it landed in a few seconds, written as turned blocks into
        the game's own writing. Banners: they come in one after another, each said once, stack down the picture and go."""
        out = self.node(r"""
const ui = new L3.UI(); ui.begin(640, 360);
const c = new L3.Confetti(120); c.burst(320, 360, 80, 700, [0xff0000, 0x00ff00], 7, 0.6); c.rain(640, 80, [0x0000ff], 7);
out.pool = [c.max, c.x.length]; let n = c.step(1 / 60, 540), peak = n, steps = 1; c.draw(ui); out.drawn = ui.n; out.block = [ui.q[8], ui.q[9], ui.q[10], ui.q[11]];
while (n && steps < 2000) { n = c.step(1 / 60, 540); peak = Math.max(peak, n); steps++; }
out.peak = peak; out.seconds = steps / 60; ui.begin(640, 360); c.draw(ui); out.after = ui.n;
const said = [], b = new L3.Banners({ on: (i, o) => said.push(i + ":" + o.title) });
b.push({ title: "Mining 75", text: "mastered", col: 0x4ae8ff, hold: 2 }).push({ title: "A mantle", text: "in your bag", hold: 2 }).push({ title: "A weapon", hold: 2 });
out.busy = b.busy; const seen = []; for (let i = 0; i < 60 * 4; i++) { b.step(1 / 60); if (i === 5 || i === 30 || i === 60) { ui.begin(640, 360); b.draw(ui, 640, 360, 1, 0.1); seen.push(ui.n > 0 ? b.list.filter(x => x.t >= 0).length : 0); } }
out.said = said.slice(); out.seen = seen; out.done = b.busy;
ui.begin(640, 360); b.push({ title: "wide enough to read", text: "x" }); b.step(0.5); b.draw(ui, 640, 360, 2, 0.1); let w = 0; for (let i = 0; i < ui.n; i++) w = Math.max(w, ui.q[i * 16 + 2] - ui.q[i * 16]); out.wide = w; out.upper = b.list[0].title;
""")
        self.assertEqual(out["pool"], [120, 120])
        self.assertEqual(out["peak"], 120)                                  # never more than the pool
        self.assertEqual(out["drawn"], 120)
        self.assertEqual(out["block"], [2, 42, 6, 46])                      # the sheet's block: a turned rectangle each
        self.assertTrue(2 < out["seconds"] < 8, out["seconds"])
        self.assertEqual(out["after"], 0)
        self.assertTrue(out["busy"])
        self.assertEqual(out["said"], ["0:Mining 75", "1:A mantle", "2:A weapon"])
        self.assertEqual(out["seen"], [1, 2, 3])                            # one, then two, then all three stacked
        self.assertFalse(out["done"])
        self.assertGreater(out["wide"], 200)
        self.assertEqual(out["upper"], "wide enough to read")                # (kept as it was given: the pixel letters are capitals as they're drawn, smooth ones aren't)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_what_is_laid_on_the_ground(self):
        """The ground as it's drawn (Land.on) is each cell's own two triangles, where `at` is smooth between the corners
        and lies off them; a shape laid on it (Kit.lay) faces up, sits its lift over the ground at every corner and
        covers the hull of its points; a shadow (Kit.cast) reaches as far as the thing's height throws it."""
        out = self.node(r"""
const land = new L3.Land(40, 16, 0).fill((x, z) => Math.sin(x * 0.7) * 1.5 + Math.cos(z * 0.9 + x * 0.3));
const g = new L3.Mesh(64); land.part(g, 0, 0, 16, 16, () => 0x446644);
let worst = 0, apart = 0;
for (let t = 0; t < g.n; t += 3) { const x = (g.f[t * 5] + g.f[t * 5 + 5] + g.f[t * 5 + 10]) / 3, y = (g.f[t * 5 + 1] + g.f[t * 5 + 6] + g.f[t * 5 + 11]) / 3, z = (g.f[t * 5 + 2] + g.f[t * 5 + 7] + g.f[t * 5 + 12]) / 3;
  worst = Math.max(worst, Math.abs(land.on(x, z) - y)); apart = Math.max(apart, Math.abs(land.at(x, z) - y)); }
out.on = [g.n / 3, worst < 1e-4, apart > 0.02];
const flat = () => 2, m = new L3.Mesh(64);
L3.Kit.lay(m, [0, 0, 4, 0, 4, 4, 0, 4, 2, 2, 1, 3], flat, () => 0x202020, 0.05);
let up = true, onIt = true, area = 0;
for (let t = 0; t < m.n; t += 3) { const p = k => [m.f[(t + k) * 5], m.f[(t + k) * 5 + 1], m.f[(t + k) * 5 + 2]], a = p(0), b = p(1), c = p(2);
  if (m.i8[t * 20 + 13] <= 100) up = false; for (const q of [a, b, c]) if (Math.abs(q[1] - 2.05) > 1e-5) onIt = false;
  area += Math.abs((b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])) / 2; }
out.lay = [m.n / 3, up, onIt, Math.round(area * 100) / 100];
const s = new L3.Mesh(64); L3.Kit.cast(s, [0, 0, 0, 0.1, 0, 0, 0.1, 0.1, 0, 0, 0.1, 0, 0, 0, 2, 0.1, 0, 2, 0.1, 0.1, 2, 0, 0.1, 2], 1.5, 0, flat, () => 0, 0.05);
let x0 = 9, x1 = -9, z1 = -9; for (let v = 0; v < s.n; v++) { x0 = Math.min(x0, s.f[v * 5]); x1 = Math.max(x1, s.f[v * 5]); z1 = Math.max(z1, s.f[v * 5 + 2]); }
out.cast = r3([x0, x1, z1]); out.none = L3.Kit.lay(new L3.Mesh(8), [0, 0, 1, 1], flat, () => 0).n;
const marks = q => [...new Set(Array.from({ length: q.n }, (_, v) => q.u8[v * 20 + 19]))];
s.light({ sun: [0.3, 0.8, 0.2], sunCol: 0xffffff, amb: 0x556677, ground: 0x222222 });
out.marks = [marks(m), marks(s), s.alpha, L3.Mesh.LAID];
""")
        self.assertEqual(out["on"], [512, True, True])                      # 16 by 16 cells, two triangles each; `at` is off them
        self.assertEqual(out["lay"], [12, True, True, 16])                  # the hull is the square: the two points inside it add nothing
        self.assertEqual(out["cast"], [0, 3.1, 0.1])                         # from its foot to where two metres are thrown
        self.assertEqual(out["none"], 0)                                     # two points are no shape
        self.assertEqual(out["marks"], [[255], [252], 255, 252])             # a cast shadow is marked laid, through the light's working; the mesh goes on as it was

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_house_with_a_frame(self):
        """Kit.house: more of it with each step of detail and never more than a Pi can spare, its windows lit into the
        glow mesh, what's worked on it facing south (its north wall plain), its size as it says, and its chimney's end
        where the house was put, turned and sized."""
        out = self.node(r"""
const make = d => { const m = new L3.Mesh(256), g = new L3.Mesh(64), top = L3.Kit.house(m, g, 10, 1, 20, 0, 1, { seed: 4, detail: d }); return [m.n / 3, g.n / 3, r3(top)]; };
out.h = [make(0), make(1), make(2)];
const m = new L3.Mesh(256), g = new L3.Mesh(64); L3.Kit.house(m, g, 0, 0, 0, 0, 1, { seed: 4, detail: 2 });
let north = 0, south = 0, hi = 0, wide = 0, deep = 0;
for (let t = 0; t < m.n; t += 3) { const y = (m.f[t * 5 + 1] + m.f[t * 5 + 6] + m.f[t * 5 + 11]) / 3, z = (m.f[t * 5 + 2] + m.f[t * 5 + 7] + m.f[t * 5 + 12]) / 3; if (y > 0.6 && y < 3.05) { if (z < -2.05 && z > -2.25) north++; if (z > 2.05 && z < 2.4) south++; } }   // (what's on each long wall)
for (let v = 0; v < m.n; v++) { hi = Math.max(hi, m.f[v * 5 + 1]); wide = Math.max(wide, Math.abs(m.f[v * 5])); deep = Math.max(deep, Math.abs(m.f[v * 5 + 2])); }
out.faces = [north, south]; out.size = r3([hi, wide, deep]);
out.turned = r3(L3.Kit.house(new L3.Mesh(256), null, 0, 0, 0, Math.PI / 2, 2, { seed: 4, detail: 0 }));
const k = n => { const q = new L3.Mesh(64); L3.Kit[n](q, 0, 0, 0, 0, 1); return q.n / 3; };
out.yard = [k("barrel"), k("crate"), k("woodpile"), k("bench")];
""")
        t0, t1, t2 = (h[0] for h in out["h"])
        self.assertTrue(100 < t0 < t1 < t2, out["h"])
        self.assertLessEqual(t1, 300)                                       # the house a Pi 3 is given
        self.assertLessEqual(t2, 420)
        self.assertEqual([h[1] for h in out["h"]], [4, 8, 20])              # two windows; two more in its sides; a lantern by the door
        self.assertEqual(out["h"][2][2], [11.35, 7.2, 19.25])               # the chimney's end: where smoke starts
        self.assertEqual(out["faces"][0], 2)                               # the north wall: the wall, and nothing on it
        self.assertGreater(out["faces"][1], 60)                            # the south wall: beams, the door, windows, shutters
        self.assertEqual(out["size"], [6.17, 2.86, 2.86])
        self.assertEqual(out["turned"], [-1.5, 12.4, -2.7])
        self.assertTrue(all(10 < n < 120 for n in out["yard"]), out["yard"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_houses_built_other_ways(self):
        """Kit.house's walls of logs, of stone and of planks, each within what a Pi can spare and more than the plainest
        house; a house on stilts stands as high again as they are, its posts in the ground and its chimney's end raised."""
        out = self.node(r"""
const make = (o, d) => { const m = new L3.Mesh(256), g = new L3.Mesh(64), top = L3.Kit.house(m, g, 0, 0, 0, 0, 1, Object.assign({ seed: 4, detail: d }, o)); let lo = 9, hi = -9; for (let v = 0; v < m.n; v++) { lo = Math.min(lo, m.f[v * 5 + 1]); hi = Math.max(hi, m.f[v * 5 + 1]); } return [m.n / 3, r3(top), r3([lo, hi])]; };
out.plain = make({}, 0)[0];
out.walls = ["logs", "stone", "planks"].map(k => [make({ walls: k }, 1)[0], make({ walls: k }, 2)[0]]);
out.flat = make({}, 2); out.up = make({ stilts: 1.5, walls: "planks" }, 2);
""")
        for d1, d2 in out["walls"]:
            self.assertTrue(out["plain"] < d1 <= d2 <= 440, out["walls"])
            self.assertLessEqual(d1, 320)                                   # the house a Pi 3 is given
        self.assertAlmostEqual(out["up"][1][1] - out["flat"][1][1], 1.5, places=2)   # the chimney's end, raised with it
        self.assertLess(out["up"][2][0], 0)                                # the posts go into the ground
        self.assertAlmostEqual(out["up"][2][1] - out["flat"][2][1], 1.5, places=2)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_shadows_of_what_moves(self):
        """GL.shadows: the sun's view is a box seen square on (M4.ortho takes its corners to the picture's); the movers are
        kept in a picture of their own, and the still world has a shader that reads it, with and without the wind, that
        never darkens a laid shadow (Mesh.LAID) or a light of its own, and that's only used while there are shadows."""
        out = self.node(r"""
const o = new Float32Array(16); L3.M4.ortho(o, -2, 2, -3, 3, 10, 50);
const at = (x, y, z) => [o[0] * x + o[4] * y + o[8] * z + o[12], o[1] * x + o[5] * y + o[9] * z + o[13], o[2] * x + o[6] * y + o[10] * z + o[14]];
out.corners = [r3(at(-2, -3, -10)), r3(at(2, 3, -50))];
const src = require("fs").readFileSync(process.argv[1], "utf8");
out.parts = ["const CAST_VS", "const CAST_FS", 'stillShade: () => mk(STILL_VS, STILL_FS, "#define SHADE\\n")', 'stillWindShade: () => mk(STILL_VS, STILL_FS, "#define WIND\\n#define SHADE\\n")',
  "step(0.986, aCol.a) * step(aCol.a, 0.99)", "step(0.5, aNor.w)", "  shadows(o) {", "  caster(h, m) {", "  shadowsDone() {", "  ortho(o, l, r, b, t, n, f) {"].map(x => src.includes(x));
out.only = /sh && \(this\.windy \? this\.prog\("stillWindShade"\) : this\.prog\("stillShade"\)\)/.test(src);
""")
        self.assertEqual(out["corners"], [[-1, -1, -1], [1, 1, 1]])
        self.assertTrue(all(out["parts"]), out["parts"])
        self.assertTrue(out["only"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_what_gives_way_to_the_wind(self):
        """Mesh.sway marks, by height, which vertices the wind moves (in their alpha: 255 stands still), never with the
        value that means "its own light"; a stamp carries the mark and the light's working leaves it; Mesh.facing lights
        a blade the same on both its sides; and the still world has a second shader that moves what's marked, the first
        left as cheap as it was."""
        out = self.node(r"""
const m = new L3.Mesh(16); m.both(0, 0, 0, 0.1, 0.5, 0, 0.05, 1, 0.02, 0x40a040); m.sway(0.1, 0.9, 1);
const al = []; for (let v = 0; v < m.n; v++) al.push([Math.round(m.f[v * 5 + 1] * 100) / 100, m.u8[v * 20 + 19]]);
out.alpha = al.slice(0, 3);
const q = new L3.Mesh(16); q.both(0, 0, 0, 0.1, 0.5, 0, 0.05, 1, 0.02, 0x40a040); q.sway(0, 255, 1); out.never = Array.from({ length: q.n }, (_, v) => q.u8[v * 20 + 19]).some(a => a >= 252 && a <= 254);
const w = new L3.Mesh(16); w.stamp(m, 5, 0, 5, 1, 2, 2, 0.8); out.stamped = [w.u8[19], w.u8[39], w.u8[59]];
w.light({ sun: [0.3, 0.8, 0.2], sunCol: 0xffffff, amb: 0x556677, ground: 0x222222 }); out.lit = [w.u8[19], w.u8[39], w.u8[59]];
const a = new L3.Mesh(16); a.both(0, 0, 0, 0.1, 0.5, 0, 0.05, 1, 0.02, 0x40a040); a.facing(0, 1, 0); a.light({ sun: [0.3, 0.8, 0.2], sunCol: 0xffffff, amb: 0x556677, ground: 0x222222 });
out.sides = [a.u8[16] === a.u8[3 * 20 + 16], a.u8[17] === a.u8[3 * 20 + 17], a.i8[13]];
const src = require("fs").readFileSync(process.argv[1], "utf8");
out.shader = ["#ifdef WIND", "uniform vec3 uWind", "step(aCol.a, 0.986)",'stillWind: () => mk(STILL_VS, STILL_FS, "#define WIND\\n")', "const GRADE_FS", "  grade(o) {", "  wind(t, reach, gusts) {"].map(x => src.includes(x));
out.plain = /still: \(\) => mk\(STILL_VS, STILL_FS, ""\)/.test(src);
""")
        self.assertEqual(out["alpha"], [[0, 255], [0.5, 127], [1, 0]])      # its foot stands, its tip gives most
        self.assertFalse(out["never"])
        self.assertEqual(out["stamped"], [255, 127, 0])
        self.assertEqual(out["lit"], [255, 127, 0])
        self.assertEqual(out["sides"], [True, True, 127])
        self.assertTrue(all(out["shader"]), out["shader"])
        self.assertTrue(out["plain"])

    def test_wyrd_builds_its_village_from_the_kit(self):
        """Kharrow's page: Brinkstead's houses are the engine's, shadows are thrown as each chunk is made and laid on the ground
        as it's drawn, and the square is paved."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        for part in ("L3.Kit.house(m, glowM,", "function castShadows(w, d, base, c)", "L3.Kit.cast(base, P, dx, dz, w.on,", "w.on = (x, z) => land.on(x, z)",
                     "function pave(w, c, base, gc)", 'put("woodpile"', "w.cast = [", "g3.wind(t, rich() && w.over && save.opts.wind ?", "g3.grade(w.over ? AIRNOW.grade : GRADE.under)", "function patches(w, c, base, gc)", "function lava(w, c, glow)", "function yard(w, d)",
                     "d.land ? LANDS[d.land].house : HOUSES[v]", "movers(g3, t, true, CAST); g3.shadowsDone();", "g3.shadows(null)", "const LANDS = [",
                     'd.deco.push({ kind: "grass"', "sm[1] + p * 3.4"):
            self.assertIn(part, page)
        self.assertNotIn("w.h, col", page)                                 # (what's laid goes on the ground as drawn, not the smooth one)

    def test_wyrd_is_played_three_ways_and_set_up_on_its_own_screen(self):
        """Kharrow's page: a Graphics screen of its own (a preset, then each switch), Controls with the three ways to play
        (pointing, a controller or keys, the two together) and the engine's pointing parts doing the work; an old save's
        Look carries over; the game's name is said in one place."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        for part in ('{ k: "play", name: "Controls", vals: ["auto", "click", "direct", "hybrid"]', 'vals: ["auto", "low", "medium", "high", "ultra", "flat"]',
                     "const GFX_OPTS = [", 'data-do="graphics"', '<div id="graphics" class="screen', "graphics: { options: GFX_OPTS,", "new L3.Route(",
                     "new L3.Pointer({ on: onPoint", "new L3.Popup(", "L3.Pick.ground(", "L3.Pick.thing(", "save.opts.picture = ({ light: \"low\", rich: \"high\" })[save.opts.picture] || save.opts.picture",
                     'const NAME = "Kharrow"', "document.title = NAME", "const stLight = st =>", "wrap: PAINT.wrap, mottle: PAINT.mottle, warmth: PAINT.warmth"):
            self.assertIn(part, page)
        fresh = re.search(r"function freshSave\(\) \{ return (.*?)\n", page).group(1)
        for opt in ('play: "auto"', "sight: 1", "grass: 2", "shade: 1", "grade: 1", "wind: 1"):
            self.assertIn(opt, fresh)
        self.assertEqual(page.count("light: sun"), 0)                      # (every light in the world through stLight: one look)

    def test_wyrd_is_summer_and_says_what_the_pointer_is_on(self):
        """Kharrow's look is Summer unless the address asks for another (#art=was: the look before it); the air and the
        square's stones are the look's own; a tap off the drawn controls walks and acts whatever the style; what a mouse
        rests on is named by the pointer, and the name goes when a menu comes."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        for part in ("ART = ARTHASH ? ARTS[ARTHASH[1]] || null : ARTS.summer", "const FOGD = { near: [28, 38], far: [60, 86] }, PAVE = [",
                     "fogd: { near: [40, 42], far: [64, 88] }", "FOGD.near[rich() ? 1 : 0]", "U.shade(PAVE[",
                     '(style === "direct" && !touch)', "new L3.Pointer({ on: onPoint, ok: pointOk, touch: true, hover: (x, y) => hoverAt(x, y), again: 250 })",
                     "if (TIPON && !pointOk()) hoverAt(null);"):
            self.assertIn(part, page)
        self.assertNotIn("(rich() ? 38 : 28)", page)                       # (the air's distances only from FOGD)
        # pass 3: each face its own tone and the bodies softly lit; orders one after another and fighting the way there
        for part in ("facet: 0.3 }", "facet: PAINT.facet", "wrap: PAINT.wrap }", "const FIGHTNEAR = 6;", "function order(o, after)",
                     "const after = !!(e && e.shiftKey), fight = !!(e && (e.altKey || e.ctrlKey)) && !p.thing",
                     '"Fight your way here"', "  stopGoing();                                       // (orders are for the place they were given in)", "if (mx || mz) stopGoing();"):
            self.assertIn(part, page)
        with open(os.path.join(BOX, "games", "maker", "index.html"), encoding="utf-8") as f:
            maker = f.read()
        self.assertIn('{ id: "mouse", name: "point and click" }', maker)
        with open(os.path.join(BOX, "games", "pad.js"), encoding="utf-8") as f:
            pad = f.read()
        self.assertIn("if (o && o.hold) T.holds.push(fn);", pad)                # (a hold only for those who asked: Sky Hop's taps unchanged)
        self.assertIn('if (role.kind === "tap" && role.held)', pad)


class TheStreets(unittest.TestCase):
    """Low3D's parts for a game on roads (Roads, Kit.strip, Path.pace, Car, Kit.tower, Kit.lamp, Kit.car), and Halogen
    (games/halogen), the street racing game built on them: its city and its rules are a script of their own in its
    page, so the city is built and every race driven here with the game's own numbers."""
    GAMES = os.path.join(BOX, "games")
    ENV = r"""
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
const fs = require("fs");
eval(fs.readFileSync(process.argv[1], "utf8"));
const L = window.Low3D, out = {};
"""

    def node(self, script, rules=False, timeout=120):
        tmp, args = tempfile.mkdtemp(), [os.path.join(self.GAMES, "low3d.js")]
        try:
            if rules:
                with open(os.path.join(self.GAMES, "halogen", "index.html"), encoding="utf-8") as f:
                    block = re.search(r"<script>\n(/\* HALOGEN's city and rules.*?)</script>", f.read(), re.S)
                self.assertTrue(block, "the city and the rules, in a script of their own")
                args.append(os.path.join(tmp, "rules.js"))
                with open(args[1], "w", encoding="utf-8") as f:
                    f.write(block.group(1))
            pre = self.ENV + ('eval(fs.readFileSync(process.argv[2], "utf8")); const HR = window.HalogenRules, W = HR.city();\n' if rules else "")
            r = subprocess.run(["node", "-e", pre + script + "\nconsole.log(JSON.stringify(out));"] + args, capture_output=True, text=True, timeout=timeout)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_roads_laid_on_the_land(self):
        """A net of streets over a hill: every junction on the land, the land level across each road, the surface laid a
        square at a time with every face up and nothing left out or laid twice, the nearest road found from anywhere,
        the short way between two junctions, and a line along it that knows how fast it can be taken."""
        out = self.node(r"""
const hill = (x, z) => 20 * Math.exp(-(x * x + z * z) / 30000);
const net = L.Roads.net({ ni: 5, nj: 4, pitch: 100, warp: 12, seed: 3, keep: (x, z, i, j) => !(i === 4 && j === 3), wide: (i, j, along) => along && i === 2 ? 8 : 6 });
out.net = [net.nodes.length, net.lines.length, net.id(4, 3), net.id(0, 0) >= 0];
const R = new L.Roads({ nodes: net.nodes, lines: net.lines, height: hill, ease: 0 });
out.heights = R.nodes.every(n => Math.abs(n.y - hill(n.x, n.z)) < 1.5);
const land = new L.Land(640, 80, 0); land.fill(hill); R.grade(land, { side: 4, blend: 12 });
// level across a road: the land a step either side of its middle is the road's own height there
let worst = 0; const o = new Float32Array(10), T = [0, 0, 0, 0, 0];
for (const ln of R.lines) for (let s = 30; s < ln.P.len - 30; s += 23) for (const off of [-4, 0, 4]) { ln.P.side(s, off, T); R.near(T[0], T[1], o); worst = Math.max(worst, Math.abs(land.at(T[0], T[1]) - o[4])); }
out.level = worst;
// the surface, a square of 80 m at a time
let tris = 0, down = 0, area = 0; const m = new L.Mesh(4096);
const lay = { ground: (x, z) => land.on(x, z), norm: (x, z, n) => land.norm(x, z, n), col: () => 0x404040, mark: 0xffffff };
for (let cz = -320; cz < 320; cz += 80) for (let cx = -320; cx < 320; cx += 80) { m.reset(); R.lay(m, cx, cz, cx + 80, cz + 80, lay);
  for (let i = 0; i < m.n; i += 3) { const ax = m.f[i * 5], az = m.f[i * 5 + 2], bx = m.f[i * 5 + 5], bz = m.f[i * 5 + 7], cx2 = m.f[i * 5 + 10], cz2 = m.f[i * 5 + 12], up = (bz - az) * (cx2 - ax) - (bx - ax) * (cz2 - az);
    tris++; if (up <= 0) down++; if (m.u8[i * 20 + 16] === 0x40) area += up / 2; } }
let want = 0; for (const ln of R.lines) want += ln.P.len * ln.half * 2;
out.laid = [tris > 400, down, area / want];
out.far = R.near(1000, 1000, o); out.on = [R.on(R.nodes[0].x, R.nodes[0].z), R.on(R.nodes[0].x + 40, R.nodes[0].z + 40)];
R.near(R.lines[0].P.x[10] + R.lines[0].P.tz[10] * 3, R.lines[0].P.z[10] - R.lines[0].P.tx[10] * 3, o); out.left = [Math.round(o[2] * 10) / 10, Math.round(o[3] * 10) / 10, o[7]];
const a = net.id(0, 0), b = net.id(4, 2), ids = R.find(a, b), P = R.route(ids);
out.way = [ids[0] === a, ids[ids.length - 1] === b, ids.length, ids.every((n, k) => !k || !!R.link(ids[k - 1], n))];
let off = 0; for (let i = 0; i < P.n; i++) { R.near(P.x[i], P.z[i], o); off = Math.max(off, o[2] - o[7]); }
out.route = [off < 3, P.len > 500 && P.len < 700, P.nodeAt.length === ids.length];
const pace = P.pace(60, 9, 9); let slowAt = 0; for (let i = 1; i < P.n; i++) if (pace[i] < pace[slowAt]) slowAt = i;
let ok = true; for (let i = 0; i + 1 < P.n; i++) if (pace[i] * pace[i] > pace[i + 1] * pace[i + 1] + 2 * 9 * (P.s[i + 1] - P.s[i]) + 0.01) ok = false;
out.pace = [Math.max(...pace) === 60, pace[slowAt] < 20, ok];
// a ribbon by itself: flat ground, every face up, as wide as asked
const s = new L.Mesh(64); L.Kit.strip(s, [0, 0, 0, 10, 3, 20], 2, -2, () => 1, () => 0x808080, 0.1);
let w = 0, ups = 0; for (let i = 0; i < s.n; i++) { w = Math.max(w, Math.abs(s.f[i * 5])); if (s.i8[i * 20 + 13] > 100 && Math.abs(s.f[i * 5 + 1] - 1.1) < 1e-5) ups++; }
out.strip = [s.n, ups, w > 4.9 && w < 5.2];
""")
        self.assertEqual(out["net"], [19, 9, -1, True])                  # one junction left out: its row and its column end before it
        self.assertTrue(out["heights"])
        self.assertLess(out["level"], 0.35)                              # level across (the land is 8 m squares: a hand's breadth)
        self.assertTrue(out["laid"][0])
        self.assertEqual(out["laid"][1], 0)                              # every face up
        self.assertGreater(out["laid"][2], 0.97)                         # all of every road (its pads over the crossings too),
        self.assertLess(out["laid"][2], 1.25)                            # none of it twice
        self.assertEqual([out["far"], out["on"]], [False, [True, False]])
        self.assertEqual(out["left"], [3, 3, 6])                         # three metres to its left
        self.assertEqual(out["way"], [True, True, 7, True])              # four along and two down, each junction joined to the last
        self.assertEqual(out["route"], [True, True, True])
        self.assertEqual(out["pace"], [True, True, True])                # flat out on the straights, slow in the corners, braked in time
        self.assertEqual(out["strip"], [12, 12, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_how_a_car_moves(self):
        """Low3D's Car: it reaches its top speed and no more, stops, holds a turn to its grip, slides with the
        handbrake and comes back, backs up, leaves the ground over a crest, makes nothing as it steps; and what
        stands in a city is built facing out."""
        out = self.node(r"""
const flat = { ground: () => 0, grip: () => 1 }, dt = 1 / 60, c = { steer: 0, gas: 1, brake: 0, hand: false, nitro: false };
const car = new L.Car({ power: 250, top: 65, mass: 1300 });
let t = 0, t100 = 0; while (t < 50) { car.step(dt, c, flat); t += dt; if (!t100 && car.speed >= 27.78) t100 = t; }
out.straight = [t100, car.speed, car.gear, Math.abs(car.x) < 0.01];
c.gas = 0; c.brake = 1; car.reset(0, 0, 0, 0); car.vz = 27.78; car.speed = 27.78; while (car.speed > 0.3) car.step(dt, c, flat); out.stop = car.z;
for (let i = 0; i < 90; i++) car.step(dt, c, flat); out.back = [car.gear, car.speed < -3];
c.brake = 0; c.gas = 1; for (let i = 0; i < 120; i++) car.step(dt, c, flat); out.fwd = [car.gear > 0, car.speed > 3];
// a turn held at 25 m/s: to the right when the stick is, no harder than its grip
car.reset(0, 0, 0, 0); car.vz = 25; let g = 0; for (let i = 0; i < 480; i++) { c.steer = 1; c.gas = car.speed < 25 ? 0.6 : 0.1; car.step(dt, c, flat); if (i > 300) g = Math.max(g, Math.abs(car.lat) / 9.81); }
out.turn = [car.yr < -0.2, car.x < -5, g];
// the handbrake: the tail comes round; let go and straighten, and it's pointing where it goes again
car.reset(0, 0, 0, 0); car.vz = 22; let slip = 0, skid = 0;
for (let i = 0; i < 300; i++) { const on = i < 42; c.steer = on ? 1 : 0; c.hand = on; c.gas = on ? 0 : 0.7; car.step(dt, c, flat); slip = Math.max(slip, Math.abs(car.slip)); skid = Math.max(skid, car.skid); }
out.hand = [slip, Math.abs(car.slip), skid, Math.abs(car.yaw) > 0.5]; c.hand = false;
// loose ground: slower away
const a = new L.Car(), b = new L.Car(), loose = { ground: () => 0, grip: () => 0.6 }; c.steer = 0; c.gas = 1;
for (let i = 0; i < 300; i++) { a.step(dt, c, flat); b.step(dt, c, loose); } out.loose = b.speed / a.speed;
// over a crest at speed: off the ground, and down again
const crest = { ground: (x, z) => z < 100 ? z * 0.12 : 12 - (z - 100) * 0.12, grip: () => 1 };
car.reset(0, 0, 0, 0); car.vz = 40; car.speed = 40; let air = 0, landed = false; for (let i = 0; i < 400; i++) { car.step(dt, c, crest); if (car.air > air) air = car.air; if (air > 0 && car.air === 0 && car.z > 110) landed = true; }
out.crest = [air, landed];
out.keys = Object.keys(car).length;
// a building's walls, a lamp, a car: built, and facing out
const m = new L.Mesh(), gl = new L.Mesh(); L.Kit.tower(m, gl, 10, 2, -5, 0.6, 20, 14, 30, { seed: 5, detail: 1, sign: 0xff2e88 });
const b0 = new L.Mesh(), g0 = new L.Mesh(); L.Kit.tower(b0, g0, 10, 2, -5, 0.6, 20, 14, 30, { seed: 5, detail: 0 });
let outw = 0, walls = 0; for (const w of [b0, g0]) for (let i = 0; i < w.n; i += 3) { const o = i * 20; if (Math.abs(w.i8[o + 13]) > 60) continue; walls++;
  let cx = 0, cz = 0; for (let k = 0; k < 3; k++) { cx += w.f[(i + k) * 5] / 3; cz += w.f[(i + k) * 5 + 2] / 3; } if (w.i8[o + 12] * (cx - 10) + w.i8[o + 14] * (cz + 5) > 0) outw++; }
const b2 = new L.Mesh(), g2 = new L.Mesh(); L.Kit.tower(b2, g2, 0, 0, 0, 0, 20, 14, 30, { seed: 5, detail: 2 });
out.tower = [walls > 20, outw === walls, gl.n > 0, (b0.n + g0.n) / 3, (m.n + gl.n) / 3 > (b0.n + g0.n) / 3, (b2.n + g2.n) > (m.n + gl.n)];
const lm = new L.Mesh(); const at = L.Kit.lamp(lm, 0, 0, 0, 0, { h: 7, reach: 2.5 }); let lit = 0; for (let i = 0; i < lm.n; i++) if (lm.i8[i * 20 + 15] === 127) lit++;
out.lamp = [lm.n > 0, lit > 0 && lit < lm.n, at.map(v => Math.round(v * 10) / 10)];
const cm = L.Kit.car(new L.Mesh(), { len: 4.3, wide: 1.8, high: 1.3, wing: 0.15 }), bb = cm.bounds(); let lights = 0, low = 1; for (let i = 0; i < cm.n; i++) { if (cm.i8[i * 20 + 15] === 127) lights++; low = Math.min(low, cm.f[i * 5 + 1]); }
out.car = [cm.n / 3, lights, Math.abs(low) < 0.02, bb[3] > 2.2 && bb[3] < 2.8];
""")
        t100, top, gear, straight = out["straight"]
        self.assertTrue(3 < t100 < 6, t100)
        self.assertTrue(63 < top < 66.5, top)                             # its top speed, and no more
        self.assertEqual([gear, straight], [5, True])
        self.assertTrue(25 < out["stop"] < 45, out["stop"])               # from 100 km/h
        self.assertEqual([out["back"], out["fwd"]], [[0, True], [True, True]])   # the brake held at a stand backs it up; the gas goes forward again
        self.assertEqual(out["turn"][:2], [True, True])
        self.assertTrue(0.7 < out["turn"][2] < 1.25, out["turn"])
        self.assertGreater(out["hand"][0], 0.25)                          # well sideways,
        self.assertLess(out["hand"][1], 0.05)                             # and straight again
        self.assertGreater(out["hand"][2], 0.5)
        self.assertTrue(out["hand"][3])
        self.assertLess(out["loose"], 0.95)
        self.assertGreater(out["crest"][0], 0.3)
        self.assertTrue(out["crest"][1])
        self.assertEqual(out["tower"][:3], [True, True, True])
        self.assertLess(out["tower"][3], 70)                              # the plain one: few enough for a Pi 3's street
        self.assertEqual(out["tower"][4:], [True, True])
        self.assertEqual(out["lamp"], [True, True, [0, 6.7, 2.5]])
        self.assertTrue(150 < out["car"][0] < 300, out["car"])
        self.assertEqual(out["car"][1:], [24, True, True])                # four lights, lit by themselves

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_halogens_city(self):
        """The city as the game builds it: streets that all join, buildings in every kind of place and none on a road,
        in the water or in another; six races, each a way along the roads with its gates across it and a grid on the
        asphalt; four cars, none like another."""
        out = self.node(r"""
const R = W.roads, B = W.lots, o = new Float32Array(10);
out.size = [R.nodes.length, R.lines.length, Math.round(R.lines.reduce((a, l) => a + l.P.len, 0) / 100) / 10, B.n];
out.joined = R.nodes.every(n => R.find(0, n.i).length > 0);
const zones = [0, 0, 0, 0]; let onRoad = 0, wet = 0, sunk = 0;
for (let i = 0; i < B.n; i++) { zones[B.zone[i]]++; const cs = Math.cos(B.yaw[i]), sn = Math.sin(B.yaw[i]);
  for (const [lx, lz] of [[0, 0], [1, 1], [1, -1], [-1, 1], [-1, -1]]) { const x = B.x[i] + lx * B.w[i] / 2 * cs + lz * B.d[i] / 2 * sn, z = B.z[i] - lx * B.w[i] / 2 * sn + lz * B.d[i] / 2 * cs;
    if (R.near(x, z, o) && o[2] < o[7] + 3.5) onRoad++; if (HR.shoreOf(x, z) > 0 || W.land.at(x, z) < 0.5) wet++; if (W.land.at(x, z) > B.y[i] + 0.01 || W.land.at(x, z) < B.y[i] - B.foot[i]) sunk++; } }
let clash = 0; for (let i = 0; i < B.n; i++) for (let j = i + 1; j < B.n; j++) { const dx = B.x[i] - B.x[j], dz = B.z[i] - B.z[j]; if (dx * dx + dz * dz < 2500 && HR.boxes(B.x[i], B.z[i], B.yaw[i], B.w[i] / 2, B.d[i] / 2, B.x[j], B.z[j], B.yaw[j], B.w[j] / 2, B.d[j] / 2)) clash++; }
out.lots = [zones.every(n => n > 20), onRoad, wet, sunk, clash];
out.events = W.events.map(e => { let off = 0; for (let i = 0; i < e.P.n; i++) { R.near(e.P.x[i], e.P.z[i], o); off = Math.max(off, o[2] - o[7]); }
  const T = [0, 0, 0], grid = [0, 1, 2, 3, 4, 5].every(k => { e.slot(k, T); return R.on(T[0], T[1]); });
  return { id: e.id, kind: e.kind, km: Math.round(e.len * (e.closed ? e.laps : 1) / 100) / 10, gates: e.gates.length, order: e.gates.every((g, k) => !k || g.s > e.gates[k - 1].s), off: off < 4, grid, field: e.field }; });
out.spawn = R.on(W.spawn.x, W.spawn.z);
out.ground = [W.ground(W.spawn.x, W.spawn.z) > 0, W.grip(W.spawn.x, W.spawn.z), W.grip(W.spawn.x + 30, W.spawn.z + 30) < 1 || R.on(W.spawn.x + 30, W.spawn.z + 30)];
out.cars = HR.CARS.map(c => [c.id, c.spec.drive, c.spec.top, c.spec.mass]);
out.names = [HR.CARS.map(c => c.name).join(" "), HR.RIVALS.length, HR.PAINTS.length];
// a wall stops a car, and it's left outside it
const car = new L.Car(HR.CARS[0].spec); let hit = 0;
{ const i = 0, cs = Math.cos(B.yaw[i]), sn = Math.sin(B.yaw[i]), fx = sn, fz = cs; car.reset(B.x[i] + fx * (B.d[i] / 2 + 12), 0, B.z[i] + fz * (B.d[i] / 2 + 12), B.yaw[i] + Math.PI); car.vx = -fx * 20; car.vz = -fz * 20;
  for (let n = 0; n < 90; n++) { car.x += car.vx / 60; car.z += car.vz / 60; hit = Math.max(hit, HR.collide(W, car)); }
  const dx = car.x - B.x[i], dz = car.z - B.z[i]; out.wall = [hit > 10, Math.abs(dx * sn + dz * cs) > B.d[i] / 2, Math.hypot(car.vx, car.vz) < 8]; }
""", rules=True)
        self.assertEqual(out["size"][:2], [81, 20])
        self.assertTrue(17 < out["size"][2] < 18.5 and 900 < out["size"][3] < 1300, out["size"])
        self.assertTrue(out["joined"])
        self.assertEqual(out["lots"], [True, 0, 0, 0, 0])                  # every kind of place built on; none on a road, wet, sunk or in another
        self.assertEqual([e["id"] for e in out["events"]], ["ring0", "glassmile", "hilldrop", "heaploop", "quayrun", "coreloop"])
        self.assertEqual(sorted(e["kind"] for e in out["events"]), ["circuit"] * 3 + ["sprint"] * 3)
        for e in out["events"]:
            self.assertTrue(e["order"] and e["off"] and e["grid"], e)       # gates in the order they're passed, the line on the roads, the grid on asphalt
            self.assertTrue(0.9 < e["km"] < 5 and e["gates"] >= 8 and 3 <= e["field"] <= 5, e)
        self.assertTrue(out["spawn"])
        self.assertEqual(out["ground"], [True, 1, True])
        self.assertEqual([c[0] for c in out["cars"]], ["kernel", "packet", "segfault", "mutex"])
        self.assertEqual(sorted(c[1] for c in out["cars"]), [-1, -1, 0, 1])   # two pushed, one pulled, one by all four
        self.assertEqual(len({c[2] for c in out["cars"]}), 4)
        self.assertEqual(out["names"], ["KERNEL PACKET SEGFAULT MUTEX", 5, 8])
        self.assertEqual(out["wall"], [True, True, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_every_car_can_drive_every_race(self):
        """The driver that plays the demo takes each of the four cars round each of the six races with the game's own
        physics: finished, on the road, without a hard knock, at a pace that's the car's own; and each car has its own
        feel (which is quickest away, which fastest, which lets go)."""
        out = self.node(r"""
const dt = 1 / 60; out.races = {}; out.feel = {};
for (const ev of W.events) { out.races[ev.id] = {};
  for (const C of HR.CARS) {
    const car = new L.Car(C.spec), P = ev.P, pace = ev.paceFor(C.id), st = { i: P.near(ev.start.x, ev.start.z), u: 0, off: 0 }, c = { steer: 0, gas: 0, brake: 0, hand: false, nitro: false };
    car.reset(ev.start.x, W.ground(ev.start.x, ev.start.z), ev.start.z, ev.start.yaw);
    const total = ev.closed ? ev.len * ev.laps : ev.len - 30; let t = 0, hard = 0, off = 0, loose = 0, top = 0;
    while (st.u < total && t < 300) { HR.drive(car, P, pace, st, c); car.step(dt, c, W.env); if (HR.collide(W, car) > 8) hard++; t += dt; off = Math.max(off, st.off); if (car.onGrip < 1) loose += dt; top = Math.max(top, car.speed); }
    out.races[ev.id][C.id] = [Math.round(t * 10) / 10, hard, Math.round(off * 10) / 10, Math.round(loose * 10) / 10, Math.round(st.u / t * 3.6), Math.round(top * 3.6)];
  } }
const flat = { ground: () => 0, grip: () => 1 };
for (const C of HR.CARS) {
  const car = new L.Car(C.spec), c = { steer: 0, gas: 1, brake: 0, hand: false, nitro: false }; let t = 0, t100 = 0; while (t < 45) { car.step(dt, c, flat); t += dt; if (!t100 && car.speed >= 27.78) t100 = t; }
  const top = car.speed; car.reset(0, 0, 0, 0); car.vz = 14; car.speed = 14; let slip = 0; for (let i = 0; i < 240; i++) { c.steer = 0.7; car.step(dt, c, flat); slip = Math.max(slip, Math.abs(car.slip)); }   // full gas out of a slow corner, the wheels turned
  out.feel[C.id] = [Math.round(t100 * 100) / 100, Math.round(top * 3.6), Math.round(slip * 573) / 10];
}
""", rules=True, timeout=300)
        for ev, cars in out["races"].items():
            times = [v[0] for v in cars.values()]
            for car, (t, hard, off, loose, avg, top) in cars.items():
                self.assertLess(t, 200, (ev, car))                            # finished,
                self.assertEqual(hard, 0, (ev, car))                          # nothing struck hard,
                self.assertLess(off, 12, (ev, car))                           # near its line,
                self.assertLess(loose, 1.5, (ev, car))                        # on the road,
                self.assertGreater(avg, 70, (ev, car))                        # and not at a crawl
            self.assertLess(max(times) / min(times), 1.15, ev)               # no car out of the running
        f = out["feel"]
        self.assertEqual(min(f, key=lambda k: f[k][0]), "mutex")              # all four wheels: quickest away
        self.assertEqual(max(f, key=lambda k: f[k][1]), "segfault")           # all engine: the fastest
        self.assertEqual(max(f, key=lambda k: f[k][2]), "segfault")           # and the one that lets go under power
        self.assertEqual(min(f, key=lambda k: f[k][1]), "packet")
        self.assertEqual(len({tuple(v) for v in f.values()}), 4)

    def test_halogen_is_the_boxs_own(self):
        """The page: the engine's parts by name (nothing drawn a way of its own), a controller's triggers, every
        colour and name its own (no car maker's, no other game's), a touch screen's controls only where pad.js has
        them, the demo, and its places and scenes in the two benches."""
        with open(os.path.join(self.GAMES, "halogen", "index.html"), encoding="utf-8") as f:
            page = f.read()
        for part in ("new L3.Stream(", "L3.Roads.net(", "new L3.Roads(", "R.lay(", "land.part(", "L3.Kit.lay(", "L3.Kit.tower(", "L3.Kit.lamp(", "L3.Kit.car(",
                     "new L3.Car(", ".stamp(LAMP", "new L3.Trail(", "ribbonY(", ".pace(", "L3.chase(", "E.ui", 'pad.trigger("rt")', "window.SofaStats.demo = true", "E.tell()"):
            self.assertIn(part, page, part)
        self.assertIn('SofaPad.touch.layout({ stick: "stick"', page)
        self.assertNotIn("<img", page)
        self.assertNotIn("new Image", page)                                # nothing brought in: every picture is made here
        low = page.lower()
        for theirs in ("need for speed", "rockport", "bayview", "palmont", "fairhaven", "ventura bay", "palm city", "lakeshore", "porsche", "ferrari", "lamborghini",
                       "nissan", "toyota", "honda", "mazda", "subaru", "mitsubishi", "bmw", "mercedes", "mustang", "camaro", "corvette", "skyline gt", "supra", "civic"):
            self.assertNotIn(theirs, low, theirs)
        tools = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools")
        with open(os.path.join(tools, "games-bench.mjs"), encoding="utf-8") as f:
            self.assertIn("SCENES.halogen = [", f.read())
        with open(os.path.join(tools, "look-places.json"), encoding="utf-8") as f:
            places = json.load(f)["halogen"]["places"]
        self.assertEqual(sorted({p["set"] for p in places}), ["race", "streets"])
        self.assertGreaterEqual(len(places), 10)
        with open(os.path.join(self.GAMES, "ENGINE.md"), encoding="utf-8") as f:
            doc = f.read()
        for name in ("Kit.strip", "`Roads`", "Roads.net", "Path.pace", "`Car`", "Kit.tower", "Kit.lamp", "Kit.car", "Trail.stepY"):
            self.assertIn(name, doc, name)


class TheRig(unittest.TestCase):
    """Low3D's Rig (bodies a pose at a time): where a pose puts each joint, the other side's pose, clips by name, things
    held where a joint is; and the blocks Kharrow marks for the maker, which make its bodies on their own."""

    def blocks(self, gid):
        with open(os.path.join(BOX, "games", gid, "index.html"), encoding="utf-8") as f:
            page = f.read()
        out = {}
        for kind, attrs, text in MAKER_MARK.findall(page):
            out[kind] = {"text": text, "attrs": dict(kv.split("=", 1) for kv in attrs.split())}
        return out

    def node(self, script, blocks=None):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "blocks.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(blocks or {}, f)
            r = subprocess.run(["node", "-e", RIG_JS + script + "\nconsole.log(JSON.stringify(out));", os.path.join(BOX, "games", "low3d.js"), path],
                               capture_output=True, text=True, timeout=60)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_where_a_pose_puts_the_joints(self):
        out = self.node(r"""
const rig = new L3.Rig(), at = [0, 0, 0], w = j => r3(rig.where(j, at).slice());
rig.pose({}); out.rest = { head: w("head"), handR: w("handR"), handL: w("handL"), footL: w("footL") };
rig.pose({}, 2); out.tall = w("head");
rig.pose({}, 1, 4); out.broad = { handR: w("handR"), footR: w("footR") };
rig.pose({ armR: [Math.PI / 2, 0, 0] }); out.armUp = w("handR");
rig.pose({ chest: [0.5, 0, 0] }); out.leanChest = w("head");
rig.pose({ y: -0.2 }); out.low = w("hips");
const m = new L3.Mesh(); rig.pose({}); rig.at(m, "head"); out.at = r3(Array.from(m.t.slice(9)));
rig.attach(m, "handR", 0, -0.1, 0.05, 0, 0, 0, 2); out.held = r3(Array.from(m.t.slice(9))); out.heldScale = r3([m.t[0], m.t[4], m.t[8]]);
out.joints = [rig.n, rig.joint("footL"), rig.joint(3)];
out.clips = L3.Rig.clips({ a10: {}, a2: {}, a0: {}, roar: {}, b1: {} });
""")
        self.assertEqual(out["joints"], [15, 14, 3])
        self.assertEqual(out["rest"]["head"], [0, 1.57, 0])                   # hips 0.95, chest 0.1 up, head 0.52 up
        self.assertEqual(out["rest"]["handR"], [-0.21, 0.92, 0])              # the right hand on the body's own right (-x)
        self.assertEqual(out["rest"]["handL"], [0.21, 0.92, 0])
        self.assertEqual(out["rest"]["footL"], [0.1, 0.05, 0])
        self.assertEqual(out["tall"], [0, 3.14, 0])                           # a body twice the size
        self.assertEqual(out["broad"]["handR"], [-0.84, 0.92, 0])             # broad: arms set out by bulk,
        self.assertEqual(out["broad"]["footR"], [-0.2, 0.05, 0])              # legs by its square root
        hx, hy, hz = out["armUp"]                                              # swung forward: the arm points ahead (+z)
        self.assertAlmostEqual(hy, 1.49, places=2)
        self.assertAlmostEqual(hz, 0.57, places=2)
        self.assertGreater(out["leanChest"][2], 0.2)                           # the spine swung forward leans the head ahead
        self.assertEqual(out["low"], [0, 0.75, 0])
        self.assertEqual(out["at"], [0, 1.57, 0])
        self.assertEqual(out["held"], [-0.21, 0.82, 0.05])                    # held in the hand's frame
        self.assertEqual(out["heldScale"], [2, 2, 2])
        self.assertEqual(out["clips"], {"a": ["a0", "a2", "a10"], "roar": ["roar"], "b": ["b1"]})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_body_in_motion_has_no_jump_in_it(self):
        """Moves: a timed movement stands in its poses at their times, and a change of what's done sets out from what showed."""
        out = self.node(r"""
const M = new L3.Moves(), P = { a: { armR: [0, 0, 0] }, b: { armR: [1, 0, 0] }, c: { armR: [3, 0, 0], y: 1 } }, x = q => +q.armR[0].toFixed(3), K = [[0, "a"], [0.4, "b", 1], [0.8, "c", 2], [1, "c"]];
out.clip = [0, 0.4, 0.8, 1].map(p => x(M.clip(K, P, p))); out.thrown = x(M.clip(K, P, 0.2)); out.gathered = x(M.clip(K, P, 0.6));
out.first = x(M.to(P.b, "stand", 1, 0.1)); out.change = [2, 2.05, 2.1, 2.5].map(t => x(M.to(P.c, "run", t, 0.1)));
let last = 3, most = 0; for (let t = 2.5; t < 3; t += 1 / 60) { const v = x(M.to(t < 2.6 ? P.a : P.c, t < 2.6 ? "hit" : "run", t, 0.12)); most = Math.max(most, Math.abs(v - last)); last = v; } out.most = most;
M.reset(); out.reset = x(M.to(P.a, "new", 9, 0.1));
""")
        self.assertEqual(out["clip"], [0, 1, 3, 3])
        self.assertEqual([out["thrown"], out["gathered"]], [0.875, 1.5])       # thrown: most of the way by half time; gathered: a quarter
        self.assertEqual(out["first"], 1)
        self.assertEqual(out["change"], [1, 2, 3, 3])
        self.assertLess(out["most"], 0.7)                                      # (3 from end to end; turned round half way too)
        self.assertEqual(out["reset"], 0)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_line_is_as_wide_as_it_is_measured(self):
        """UI.width() is what text() draws, at any size asked for: pixel letters go by whole sizes, so 0.8 is measured as 1
        and 2.6 as 3 (a plate made to a word's measure was once narrower than the word). The gap after the last letter
        isn't counted."""
        out = self.node(r"""
const u = new L3.UI(); u.begin(640, 360); out.off = []; for (const k of [undefined, 0.3, 0.8, 1, 1.4, 1.6, 2, 2.6, 4]) for (const s of ["Space", "Old bronze 40", "W"]) { const end = u.text(s, 0, 20, k, 1, 1) - Math.max(1, Math.round(k || 1)); if (end !== u.width(s, k)) out.off.push([s, k, end, u.width(s, k)]); }
const at = (s, k) => { const n = u.n; u.text(s, 200, 20, k, 1, 1, 1); return u.q[n * 16]; }; out.right = at("Space", 0.8) === 200 - u.width("Space", 0.8);
""")
        self.assertEqual(out, {"off": [], "right": True})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_lettering_in_many_colours_without_a_gpu(self):
        """UI's 2D way keeps the lettering in each colour it's asked for: a frame of thirty colours makes them once, not every
        frame, a colour that changes all the time doesn't pile up, and what's kept fits the sheet's size: 40, 38 and, twice
        as high with accents, 19. A busy picture may have twice that, and it's let go once the pictures are quiet again."""
        out = self.node(r"""
let made = 0, inked = 0; const ctx = () => new Proxy({ canvas: { width: 640, height: 360 } }, { get: (o, k) => k in o ? o[k] : () => ({ addColorStop() {} }), set: (o, k, v) => { o[k] = v; return true; } });
document.createElement = () => { made++; const g = ctx(); return { width: 0, height: 0, getContext: () => (inked++, g) }; }; const C = ctx(), frame = (u, cols) => { u.begin(640, 360); for (const c of cols) u.quad(0, 0, 8, 0, 8, 8, 0, 8, 0, 0, 6, 8, c, 1); u.show(null, C); };
const some = (n, from) => Array.from({ length: n }, (_, i) => (from || 0) + i * 0x010203 + 1);
for (const [name, sh] of [["plain", 0], ["face", 256], ["accents", 512]]) { const u = new L3.UI(); u.gl = false; if (sh) { u.sw = 512; u.sh = sh; } frame(u, [1]); const o = out[name] = [], at = inked;
  for (let f = 0; f < 50; f++) frame(u, some(30)); o.push(inked - at, u.tints.size);                         // (thirty colours: 29 more are coloured, once)
  const m2 = made, i2 = inked; let top = 0; for (let f = 0; f < 400; f++) { frame(u, some(12).concat(0x800000 + f)); if (f > 1) top = Math.max(top, u.tints.size); } o.push(made - m2 <= 45, inked - i2, top);   // (one new colour a picture is one more coloured)
  top = 0; for (let f = 0; f < 3; f++) { frame(u, some(100, 0x400000)); top = Math.max(top, u.tints.size); } o.push(top);                // (a hundred at once: never over twice the number)
  frame(u, some(35, 0x200000)); for (let f = 0; f < 3; f++) frame(u, some(5, 0x200000)); o.push(u.tints.size); }                           // (quiet again, and no new colour asked for)
""")
        self.assertEqual({k: v[:4] for k, v in out.items()}, {k: [29, 30, True, 400] for k in ("plain", "face", "accents")})
        self.assertEqual({k: v[4] for k, v in out.items()}, {"plain": 40, "face": 38, "accents": 19})
        for k, most in (("plain", 40), ("face", 38), ("accents", 19)):
            self.assertLessEqual(out[k][5], most * 2, k); self.assertLessEqual(out[k][6], most, k)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_lettering_put_on_while_a_game_runs(self):
        """UI.wear(): from the pixels to smooth letters and back. Each has a sheet of its own size, and the old one is let go;
        the same lettering again changes nothing, and under 480 lines the pixels write whatever it wears. With caps, small
        letters are written as capitals, as the pixels write them, with an accent or without."""
        out = self.node(r"""
const ctx = () => new Proxy({ canvas: { width: 640, height: 360 } }, { get: (o, k) => k in o ? o[k] : k === "measureText" ? s => ({ width: 10 + s.charCodeAt(0) % 7, actualBoundingBoxAscent: 21 }) : () => ({ addColorStop() {} }), set: (o, k, v) => { o[k] = v; return true; } });
document.createElement = () => { const g = ctx(); return { width: 0, height: 0, getContext: () => g }; };
let gone = 0, sent = []; const gl = new Proxy({}, { get: (o, k) => k === "deleteTexture" ? () => { gone++; } : typeof k === "string" && k === k.toUpperCase() ? 1 : () => ({}) });
const g3 = { gl, canvas: { width: 1920, height: 1080 }, calls: 0, lean: true, prog: () => ({}), use: () => ({}), picture: (c, o) => { sent.push([c.width, c.height, !!o.mip]); return {}; } };
const u = new L3.UI(), face = { face: "monospace", weight: 800, caps: true }, line = h => { u.begin(h * 16 / 9, h); u.text("Rivets \u00f1", 0, 0, 6, 1, 1, 0, 2); u.end(); u.show(g3); return u.fine; };
out.fine = [line(1080)]; u.wear(null); out.same = gone; u.wear(face); out.empty = u.n; out.fine.push(line(1080), line(360)); u.wear(face); line(1080); out.kept = !!u.atlas; u.wear(null); out.fine.push(line(1080)); out.sent = sent; out.gone = gone;
u.wear(face); u.begin(1920, 1080); out.caps = u.width("Rivets \u00f1", 6) === u.width("RIVETS \u00d1", 6); u.wear({ face: "monospace" }); u.begin(1920, 1080); out.small = u.width("Rivets", 6) === u.width("RIVETS", 6);
""")
        self.assertEqual(out["fine"], [False, True, False, False])
        self.assertEqual((out["same"], out["empty"], out["kept"], out["caps"], out["small"]), (0, 0, False, True, False))
        self.assertEqual(out["sent"][0], [256, 128, False])
        self.assertTrue(all(w == 1024 and h in (512, 1024) and mip for w, h, mip in out["sent"][1:-1]), out["sent"])   # (taller once an accent is written)
        self.assertEqual(out["sent"][-1], [256, 128, False])
        self.assertEqual(out["gone"], len(out["sent"]) - 1)                     # (each sheet but the last is let go)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_model_with_shapes(self):
        """Low3D's Model and the packer together: a lopsided box from the Blender side's data comes back where it was, facing
        out, shaded round where it's gentle and sharp where it isn't; finer, it still has no gap in it; and a body goes from
        shape to shape. Models packed the older way, flat, still read."""
        tool = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "low3d-models.py")
        spec = importlib.util.spec_from_file_location("low3d_models", tool); packer = importlib.util.module_from_spec(spec); spec.loader.exec_module(packer)
        n, ring = 12, []                                                       # a drum: gentle round its side, sharp at its two ends
        for y in (0.0, 1.0):
            ring += [[math.cos(k / n * 2 * math.pi), y, 0.6 * math.sin(k / n * 2 * math.pi)] for k in range(n)]
        tris = []
        for k in range(n):
            q = (k + 1) % n
            tris += [[k, k + n, q, 0], [q, k + n, q + n, 0]]
        for k in range(1, n - 1):
            tris += [[0, k, k + 1, 1], [n, n + k + 1, n + k, 1]]
        up = [[x, y * 1.5, z + 0.25] for x, y, z in ring]
        drum = packer.pack_shapes("drum", {"first": "idle0", "crease": 50, "colours": [[200, 100, 50, 0], [10, 20, 30, 127]], "points": ring, "shade": [1.0] * n + [0.5] * n, "tris": tris, "shapes": {"up": up}})
        flat = packer.pack("flat", [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2, 0]], [[9, 8, 7, 0]], "keep")
        out = self.node(r"""
const D = new L3.Model(B.drum), corners = m => { const o = []; for (let i = 0; i < m.n; i++) o.push([m.f[i * 5], m.f[i * 5 + 1], m.f[i * 5 + 2]]); return o; };
const key = v => v.map(x => Math.round(x * 2000)).join(), gaps = m => { const C = corners(m), e = new Map(); for (let t = 0; t < C.length; t += 3) for (let k = 0; k < 3; k++) { const a = key(C[t + k]), b = key(C[t + (k + 1) % 3]); e.set(a + ">" + b, (e.get(a + ">" + b) || 0) + 1); } let bad = 0; for (const k of e.keys()) { const [a, b] = k.split(">"); if (e.get(b + ">" + a) !== e.get(k)) bad++; } return bad; };
const facing = m => { const C = corners(m); let into = 0, off = 0; for (let t = 0; t < C.length; t += 3) { const [a, b, c] = [C[t], C[t + 1], C[t + 2]], u = b.map((x, i) => x - a[i]), v = c.map((x, i) => x - a[i]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], g = [0, 1, 2].map(i => (a[i] + b[i] + c[i]) / 3 - (i === 1 ? 0.5 : 0)); if (n[0] * g[0] + n[1] * g[1] + n[2] * g[2] <= 0) into++;
  for (let k = 0; k < 3; k++) { const o = (t + k) * 20 + 12; if ((m.i8[o] * n[0] + m.i8[o + 1] * n[1] + m.i8[o + 2] * n[2]) <= 0) off++; } } return [into, off]; };
const m = new L3.Mesh(4); m.at(0, 0, 0); D.into(m, {}); const f = new L3.Mesh(4); f.at(0, 0, 0); D.into(f, { fine: true });
out.n = [m.n / 3, f.n / 3]; out.gaps = [gaps(m), gaps(f)]; out.facing = [facing(m), facing(f)];
const wide = q => Math.max(...corners(q).map(v => Math.hypot(v[0], v[2] / 0.6))), inner = q => { let lo = 9; const C = corners(q); for (let t = 0; t < C.length; t += 3) for (let k = 0; k < 3; k++) { const a = C[t + k], b = C[t + (k + 1) % 3]; if (Math.abs(a[1] - b[1]) < 1e-3 && Math.hypot(a[0], a[2] / 0.6) > 0.97 && Math.hypot(b[0], b[2] / 0.6) > 0.97) lo = Math.min(lo, Math.hypot((a[0] + b[0]) / 2, (a[2] + b[2]) / 1.2)); } return +lo.toFixed(4); };
out.wide = +wide(f).toFixed(3); out.shared = D.top(false).nu; out.cols = [Array.from(m.u8.slice(16, 19)), Array.from(m.i8.slice((m.n - 1) * 20 + 15, (m.n - 1) * 20 + 16))]; let dark = 255; for (let i = 0; i < 72; i++) if (m.f[i * 5 + 1] > 0.9) dark = Math.min(dark, m.u8[i * 20 + 16]); out.dark = dark;
const V = D.moving({}), top = q => +Math.max(...corners(q).map(v => v[1])).toFixed(2); out.tall = [0, 0.5, 1].map(k => top(V.show("idle0", "up", k))); out.eased = [1, 0.5, 0].map(e => top(V.show("idle0", "idle0", 0, "up", "up", 0, e))); out.same = V.mesh.n === m.n; out.none = D.has("walk0");
const F = new L3.Model(B.flat), g = new L3.Mesh(4); g.at(2, 0, 0); F.into(g, { tint: c => c + 1 }); out.flat = [corners(g), Array.from(g.u8.slice(16, 19)), Array.from(g.i8.slice(12, 15)), F.w, F.h];
""", {"drum": drum, "flat": flat})
        tri = 2 * n + 2 * (n - 2)
        self.assertEqual(out["n"], [tri, tri * 4])
        self.assertEqual(out["gaps"], [0, 0])
        self.assertEqual(out["facing"], [[0, 0], [0, 0]])
        self.assertEqual(out["shared"], n * 4)                                 # a point at the rim is two: one for the side, one for the end
        self.assertLess(out["wide"], 1.02)                                     # (rounder, never fatter)
        self.assertEqual(out["cols"], [[200, 100, 50], [127]])
        self.assertEqual(out["dark"], 100)                                     # a shade of a half
        self.assertEqual(out["tall"], [1, 1.25, 1.5])
        self.assertEqual(out["eased"], [1.5, 1.25, 1])
        self.assertEqual([out["same"], out["none"]], [True, False])
        self.assertEqual(out["flat"][0], [[2, 0, 0], [3, 0, 0], [2, 1, 0]])
        self.assertEqual(out["flat"][1:], [[9, 8, 8], [0, 0, 127], 1, 1])

    # A stand-in for the GPU that keeps what it's given: its buffers' bytes, where each place of a corner is read from (with
    # vertex arrays or without) and each program's numbers; and every draw as it finds things then.
    GPU = r"""
function gpu(vaos, refuse, ask) {
  const R = { sent: 0, draws: [], at: { a: {}, buf: null }, prog: null, frees: 0, unit: 0, tex: {}, gone: [] }, base = R.at; let buf = null;
  const gl = new Proxy({
    getContext: 0, getExtension: n => n === "OES_vertex_array_object" && vaos ? { createVertexArrayOES: () => ({ a: {} }), bindVertexArrayOES: v => { R.at = v || base; }, deleteVertexArrayOES: v => { v.dead = true; if (R.at === v) R.at = base; } } : n === "OES_standard_derivatives" ? {} : null,
    createShader: t => ({ t }), shaderSource: (o, x) => { o.x = x; }, createProgram: () => ({ s: [], loc: {}, u: {} }), attachShader: (o, x) => o.s.push(x), bindAttribLocation: (o, i, n) => { o.loc[n] = i; },
    getProgramParameter: (o, k) => k === "LINK_STATUS" ? !(refuse && refuse(o.s[0].x)) : [...new Set((o.s[0].x + o.s[1].x).match(/uniform \w+ \w+/g))].length,
    getActiveUniform: (o, i) => ({ name: [...new Set((o.s[0].x + o.s[1].x).match(/uniform \w+ \w+/g))][i].split(" ")[2] }), getUniformLocation: (o, n) => ({ o, n }), getAttribLocation: () => -1, isContextLost: () => false, getShaderInfoLog: () => "refused",
    useProgram: o => { R.prog = o; }, uniform1f: (l, v) => { if (l) { if (l.o !== R.prog) throw new Error("not the program in use"); l.o.u[l.n] = v; } }, uniformMatrix4fv: (l, t, v) => { if (l) { if (l.o !== R.prog) throw new Error("not the program in use"); l.o.u[l.n] = Array.from(v); } },
    createBuffer: () => ({ d: null }), bindBuffer: (t, b) => { if (b && b.dead) throw new Error("a buffer let go of"); buf = b; }, deleteBuffer: b => { if (b) { b.dead = true; R.frees++; } },
    bufferData: (t, d) => { buf.d = typeof d === "number" ? new Uint8Array(d) : new Uint8Array(d.buffer, d.byteOffset, d.byteLength).slice(); R.sent += typeof d === "number" ? 0 : d.byteLength; },
    bufferSubData: (t, at, d) => { buf.d.set(new Uint8Array(d.buffer, d.byteOffset, d.byteLength), at); R.sent += d.byteLength; },
    enableVertexAttribArray: i => { (R.at.a[i] || (R.at.a[i] = {})).on = true; }, disableVertexAttribArray: i => { (R.at.a[i] || (R.at.a[i] = {})).on = false; },
    vertexAttribPointer: (i, n, t, norm, stride, at) => { Object.assign(R.at.a[i] || (R.at.a[i] = {}), { b: buf, n, t, norm, stride, at }); },
    drawArrays: (t, from, n) => { for (const i in R.at.a) if (R.at.a[i].on && (!R.at.a[i].b || R.at.a[i].b.dead)) throw new Error("place " + i + " is on with no buffer"); R.draws.push({ n, a: JSON.parse(JSON.stringify(R.at.a, (k, v) => k === "b" ? undefined : v)), b: Object.fromEntries(Object.entries(R.at.a).map(([k, v]) => [k, v.b])), p: R.prog, u: Object.assign({}, R.prog.u), tex: Object.assign({}, R.tex) }); },
    activeTexture: k => { R.unit = +k.slice(7); }, bindTexture: (t, x) => { if (x && x.dead) throw new Error("a picture let go of"); R.tex[R.unit] = x; }, deleteTexture: x => { x.dead = true; R.gone.push(x); }, uniform1i: (l, v) => { if (l) l.o.u[l.n] = v; },
    checkFramebufferStatus: () => "FRAMEBUFFER_COMPLETE", getParameter: k => ask && k in ask ? ask[k] : 8, createTexture: () => ({}), createFramebuffer: () => ({}), createRenderbuffer: () => ({})
  }, { get: (o, k) => k in o ? o[k] : /^[A-Z0-9_]+$/.test(k) ? k : () => {} });
  const g3 = new L3.GL({ width: 640, height: 360, getContext: () => gl }, {}); g3.begin(0, 1, -5, 0, 1, 0, 1, 0.1, 100); R.g3 = g3; R.sent = 0; return R;
}
// what a draw gives the shader for corner c: its place and facing, mixed as the shader mixes them, and its colour and own light
function corner(d, c) {
  const rd = i => { const p = d.a[i], v = new DataView(d.b[i].d.buffer), o = p.at + c * p.stride, q = []; for (let k = 0; k < p.n; k++) q.push(p.t === "FLOAT" ? v.getFloat32(o + k * 4, true) : p.t === "UNSIGNED_SHORT" ? v.getUint16(o + k * 2, true) : p.t === "BYTE" ? v.getInt8(o + k) : v.getUint8(o + k)); return q; };
  const L = d.p.loc, k = d.u.uMix, P = rd(L.aPos), Q = rd(L.aPos2), N = rd(L.aNor), M = rd(L.aNor2), C = rd(L.aCol), f = [0, 1, 2].map(i => (N[i] + (M[i] - N[i]) * k) / 127), l = Math.hypot(...f);
  return { p: P.map((v, i) => v + (Q[i] - v) * k), f: f.map((v, i) => l < 0.01 ? N[i] / 127 : v / l), l, c: C, own: N[3], uv: "aCoat" in L ? rd(L.aCoat) : null };
}
"""

    def bodies(self):
        """Models for the tests of GL.body, as the packer makes them: a round one with four shapes, and two lit flat."""
        tool = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "low3d-models.py")
        spec = importlib.util.spec_from_file_location("low3d_models", tool); packer = importlib.util.module_from_spec(spec); spec.loader.exec_module(packer)
        n = 10
        pts = [[0, 0, 0]] + [[math.cos(k / n * 2 * math.pi), 0.5, math.sin(k / n * 2 * math.pi)] for k in range(n)] + [[0, 1.2, 0]]
        tris = [[0, 1 + k, 1 + (k + 1) % n, 0] for k in range(n)] + [[n + 1, 1 + (k + 1) % n, 1 + k, 1 + (k == 0)] for k in range(n)]
        shapes = {"walk0": [[x * 1.2, y, z] for x, y, z in pts], "walk1": [[x, y * 1.4, z + 0.3] for x, y, z in pts], "far": [[x + 3, y, z] for x, y, z in pts]}
        top = packer.pack_shapes("top", {"first": "idle0", "crease": 60, "colours": [[200, 100, 50, 0], [60, 90, 30, 0], [10, 20, 30, 127]], "points": pts, "shade": [1.0] * 6 + [0.5] * 6, "tris": tris, "shapes": shapes})
        flat = packer.pack("flat", [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], [[0, 1, 1, 0], [0, 1, 2, 1], [0, 2, 3, 0]], [[9, 8, 7, 0], [70, 80, 90, 0]], "keep")
        edged = packer.pack_shapes("edged", {"first": "idle0", "crease": 0, "colours": [[200, 100, 50, 0]], "points": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], "shade": [0.5] * 4, "tris": [[0, 1, 2, 0], [0, 2, 3, 0]], "shapes": {}})
        return {"top": top, "flat": flat, "edged": edged}

    def seamed(self, **more):
        """A round body whose picture meets itself along a seam: the two points on it have two places each, and the points at its
        ends one for each triangle. And the data it was packed from."""
        tool = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "low3d-models.py")
        spec = importlib.util.spec_from_file_location("low3d_models", tool); packer = importlib.util.module_from_spec(spec); spec.loader.exec_module(packer)
        n = 7
        pts = [[0, 0, 0]] + [[math.cos(k / n * 2 * math.pi), y, math.sin(k / n * 2 * math.pi)] for y in (0.4, 0.9) for k in range(n)] + [[0, 1.3, 0]]
        tris, uvs = [], []
        for k in range(n):
            a, b, c, d, u, v = 1 + k, 1 + (k + 1) % n, 1 + n + k, 1 + n + (k + 1) % n, k / n, (k + 1) / n
            tris += [[0, a, b, 0], [a, c, b, 0], [b, c, d, k % 2], [2 * n + 1, d, c, 0]]
            uvs += [[u, 1, u, 0.7, v, 0.7], [u, 0.7, u, 0.3, v, 0.7], [v, 0.7, u, 0.3, v, 0.3], [u, 0, v, 0.3, u, 0.3]]
        g = {"first": "idle0", "crease": 60, "colours": [[200, 100, 50, 0], [10, 20, 30, 127]], "points": pts, "shade": [1.0, 0.5] * n + [1.27, 0.25], "tris": tris, "shapes": {"up": [[x, y * 1.5, z] for x, y, z in pts]}}
        g.update(more)
        return packer, g, uvs

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_body_blended_by_the_gpu(self):
        """GL.body: a model with shapes is sent once, a shape at a time; after that standing it anyhow and drawing it sends
        nothing, and what the shader is given, mixed as it mixes, is what Model.moving() works out: with vertex arrays and
        without, plain and finer, drawn, deep and thrown as a shadow."""
        out = self.node(self.GPU + r"""
const near = (a, b, e) => a.every((v, i) => Math.abs(v - b[i]) <= e), M4 = new Float32Array(16); M4[0] = M4[5] = M4[10] = M4[15] = 1; out.bad = []; out.sent = []; out.long = 0;
for (const vaos of [true, false]) for (const fine of [false, true]) {
  const R = gpu(vaos), g = R.g3, M = new L3.Model(B.top), V = new L3.Model(B.top).moving({ fine }), h = g.body(M, { fine }), n = V.mesh.n, tag = [vaos, fine].join();
  const once = R.sent; let calls = 0; while (g.sendShape(h)) calls++; out.sent.push([once === n * 20, calls, R.sent === n * (4 + 16 * 4), g.sendShape(h), Object.keys(M.sets).length]);
  const all = R.sent; let seen = 0; for (const [a, b] of [["idle0", "idle0"], ["walk0", "walk1"], ["walk1", "walk1"], ["walk1", "idle0"], ["far", "walk0"]]) for (const k of [0, 0.3, 1]) for (const how of ["moved", "deep", "caster"]) {
    if (how === "caster") g.shadows({}); else g.deep(how === "deep" ? { top: {}, side: {} } : null);
    g.stand(h, a, b, k); const was = R.draws.length; if (how !== "caster") g.moved(h, M4); else { g.caster(h, M4); g.shadowsDone(); } if (R.draws.length !== was + 1) { out.bad.push([tag, how, "not drawn"]); continue; }
    const d = R.draws[was], w = V.show(a, b, k); if (d.n !== n) out.bad.push([tag, "count"]); if ((d.p.loc.aPos2 !== 3) || d.p.loc.aNor2 !== 4 || !d.a[3].on || !d.a[4].on) out.bad.push([tag, "places"]);
    const vs = d.p.s[0].x; if (!vs.includes("uM * vec4(mix(aPos, aPos2, uMix), 1.0)") || how !== "caster" && !vs.includes("uM * vec4(facing(), 0.0)") || vs.startsWith("#define DEEP") !== (how === "deep")) out.bad.push([tag, how, "shader"]);
    for (let c = 0; c < n; c++) { const q = corner(d, c), f = w.f, i8 = w.i8, u8 = w.u8; seen++; if (!near(q.p, [f[c * 5], f[c * 5 + 1], f[c * 5 + 2]], 2e-6)) { out.bad.push([tag, a, b, k, c, "place"]); break; }
      if (q.l > 0.25 && !near(q.f.map(v => v * 127), [i8[c * 20 + 12], i8[c * 20 + 13], i8[c * 20 + 14]], 3) || !q.f.every(isFinite)) { out.bad.push([tag, a, b, k, c, "facing"]); break; }
      if (!near(q.c, Array.from(u8.slice(c * 20 + 16, c * 20 + 20)), 0) || q.own !== i8[c * 20 + 15]) { out.bad.push([tag, a, b, k, c, "colour"]); break; } } }
  g.deep(null); for (let i = 0; i < 600; i++) { g.stand(h, "walk" + (i & 1), "walk" + (i + 1 & 1), i / 600); g.moved(h, M4); } out.sent.push(R.sent === all); out.long += seen;
}
""", self.bodies())
        self.assertEqual(out["bad"], [])
        self.assertEqual(out["sent"], [[True, 2, True, False, 0], True] * 4)       # the first with the colours; then three, and "more" said twice
        self.assertGreater(out["long"], 5000)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_bodies_among_everything_else(self):
        """Bodies and plain meshes drawn in turn, one body standing two ways in a frame, one of a pair let go of twice, names it
        hasn't got: each draw reads what's its own, a shadow is thrown by all of them, and with no vertex arrays the second
        shape's places are off again for whatever is drawn next."""
        out = self.node(self.GPU + r"""
const I = new Float32Array(16); I[0] = I[5] = I[10] = I[15] = 1; out.v = {};
for (const vaos of [true, false]) {
  const R = gpu(vaos), g = R.g3, o = out.v[vaos] = {}, box = () => { const m = new L3.Mesh(64); m.box(0, 0, 0, 1, 1, 1, 0xff0000); return m; }, plain = g.upload(box()), dyn = box(), moves = g.upload(dyn, true), D = R.draws;
  const M = new L3.Model(B.top), h = g.body(M, {}), h2 = g.body(h), x = (d, c) => +corner(d, c).p[0].toFixed(3); g.sendShape(h);
  g.stand(h, "idle0", "idle0", 0); g.stand(h2, "far", "far", 0); D.length = 0; g.moved(h, I); g.moved(h2, I); g.moved(h, I); g.stand(h, "far", "idle0", 0); g.moved(h, I); g.moved(plain, I); g.stand(h, "idle0", "far", 1); g.moved(plain, I); g.update(moves, dyn); g.moved(h, I);
  o.x = [0, 1, 2, 3, 6].map(i => x(D[i], 0)); o.plain = [4, 5].map(i => [D[i].b[0] === plain.buf, D[i].a[0].stride, !!(D[i].a[3] && D[i].a[3].on), D[i].n === plain.n]);
  const pass = sun => { D.length = 0; g.shadows({ sun }); for (const q of [plain, h, plain, h2, null]) g.caster(q, I); const n = g.sh.n, S = Array.from(g.sh.lvp); g.shadowsDone(); g.caster(plain, I); return [n, D.length, D.every(d => d.u.uLVP.every((v, i) => v === S[i])), D.map(d => "aPos2" in d.p.loc)]; };
  o.cast = [pass([0.4, 0.8, 0.3]), pass([-0.6, 0.5, 0.1])];
  o.off = []; for (const next of [() => g.sky(), () => g.grade({}), () => g.bloom({}), () => g.moved(plain, I)]) { g.moved(h, I); const at = D.length; next(); o.off.push(D.slice(at).every(d => !(d.a[3] && d.a[3].on) && !(d.a[4] && d.a[4].on))); }
  D.length = 0; g.still(h); g.glow(h, I, 1, 1, 1, 1); g.fx(h); o.not = D.length; g.lit(g.stand(h, "far", "idle0", 0.5), I); o.lit = D[0].a[0].at === h.n * (4 + 16 * 3);
  const s = h.two; g.free(h2); g.free(h2); const f0 = R.frees; D.length = 0; g.moved(h2, I); g.stand(h2, "far", "far", 1); g.shadows({}); g.caster(h2, I); g.shadowsDone(); o.dead = [D.length, g.body(h2), g.sendShape(h2), f0]; g.stand(h, "walk0", "walk1", 0.5); g.moved(h, I); o.lives = [D.length, s.count]; g.free(h); o.freed = [R.frees, s.buf, s.model]; g.free(h); g.moved(plain, I); o.null = [g.body(null), g.stand(null, "a", "b", 1), g.sendShape(null), g.free(null)];
  const p = g.body(M, { only: ["walk1", "nothing", "far", "walk1"], tint: c => c === 0x3c5a1e ? 0x010203 : c, paint: m => { m.u8[16] = 77; m.i8[15] = 5; } }); D.length = 0; g.moved(p, I); g.stand(p, "walk0", "far", 0.5); g.moved(p, I); const c0 = corner(D[0], 0), c1 = corner(D[1], 0);
  o.only = [p.two.names, p.a, p.b, c0.c[0], c0.own, c1.own, corner(D[0], 33).c.slice(0, 3)]; o.none = g.body(M, { only: ["nothing"] }).two.names;
  D.length = 0; g.moved(plain, I); const q = g.body(M, {}); g.moved(plain, I); o.between = D.every(d => d.b[0] === plain.buf); o.held = [-1, 2, NaN].map(k => g.stand(q, "idle0", "far", k).k); while (g.sendShape(q)) {} o.gone = [q.two.model, q.two.room]; g.shadows({}); g.begin(0, 1, -5, 0, 1, 0, 1, 0.1, 100); D.length = 0; g.caster(q, I); o.shut = D.length;
  const E = new L3.Model(B.edged), e = new L3.Mesh(16); E.into(e, {}); D.length = 0; g.moved(g.body(E, {}), I); o.edged = [corner(D[0], 0).c.slice(0, 3), Array.from(e.u8.slice(16, 19))];
  const F = g.body(new L3.Model(B.flat), { fine: true }); D.length = 0; g.moved(F, I); o.flat = [F.n, [0, 3, 6].map(c => corner(D[0], c).c[0]), corner(D[0], 4).p, corner(D[0], 4).f.map(Math.round)];
}
// facings that turn right over: half way there it's the first one's, never nowhere
const T = new L3.Model(B.top), R = gpu(true), h = R.g3.body(T, {}), b = new Int8Array(h.two.buf.d.buffer), at = h.n * 4 + 12; const up = T.set("walk0"); R.g3.stand(h, "idle0", "walk0", 0.5); R.g3.moved(h, I); const w = h.n * 20 + 12; for (let k = 0; k < 3; k++) b[w + k] = -b[at + k]; R.g3.moved(h, I); const c = corner(R.draws[R.draws.length - 1], 0); out.over = [c.l < 0.01, c.f.every((v, k) => v === b[at + k] / 127)]; out.kept = Object.keys(T.sets);
out.shader = R.prog.s[0].x.includes("dot(n, n) < 0.0001 ? aNor.xyz : n");
// a GPU that won't have one of the three
out.refused = [/aNor2/, /aNor2[^]*DEEP|DEEP[^]*aNor2/, /^(?![^]*aNor)[^]*aPos2/].map((r, i) => { const R = gpu(true, x => i === 1 ? x.startsWith("#define DEEP") && r.test(x) : r.test(x)), g = R.g3, h = g.body(T, {}); if (!h) return null; const D = R.draws; D.length = 0; if (i === 1) g.deep({ top: {}, side: {} }); g.shadows({}); g.caster(h, I); g.shadowsDone(); const n = D.length; g.moved(h, I); return [n, D.length - n]; });
// the sphere holds every shape
out.round = [false, true].map(fine => { const g = gpu(true).g3, M = new L3.Model(B.top), h = g.body(M, { fine }); let far = 0; for (const s of M.names) { const p = M.set(s, fine).p; for (let i = 0; i < p.length; i += 3) far = Math.max(far, Math.hypot(p[i] - h.x, p[i + 1] - h.y, p[i + 2] - h.z)); } return far <= h.r + 1e-6 && h.r < far * 1.06; });
""", self.bodies())
        for way, o in out["v"].items():
            self.assertEqual(o["x"], [0, 3, 0, 3, 3], way)                          # (its first corner is the point at its foot)
            self.assertEqual(o["plain"], [[True, 20, False, True]] * 2, way)
            self.assertEqual(o["cast"], [[4, 4, True, [False, True, False, True]]] * 2, way)
            self.assertEqual(o["off"], [True] * 4, way)
            self.assertEqual([o["not"], o["lit"]], [0, True], way)
            self.assertEqual(o["dead"], [0, None, False, 0], way)
            self.assertEqual([o["lives"], o["freed"]], [[1, 1], [1, None, None]], way)
            self.assertEqual(o["null"][:3], [None, None, False], way)
            self.assertEqual(o["only"], [["walk1", "far"], 0, 1, 77, 5, 5, [0, 1, 1]], way)      # (a shape it wasn't given: its first)
            self.assertEqual(o["none"], ["idle0"], way)
            self.assertEqual([o["between"], o["held"], o["gone"], o["shut"]], [True, [0, 1, 0], [None, None], 0], way)
            self.assertEqual(o["edged"], [[200, 100, 50]] * 2, way)                 # (lit flat: its shades are not used)
            self.assertEqual(o["flat"], [9, [9, 70, 9], [1, 0, 0], [0, 0, 1]], way)    # (a triangle closed up is still a triangle: nothing moves along)
        self.assertEqual(out["over"], [True, True])
        self.assertTrue(out["shader"])
        self.assertEqual(out["kept"], ["walk0"])                                   # (what was worked out for something else stays)
        self.assertEqual(out["refused"], [None, [1, 1], [0, 1]])
        self.assertEqual(out["round"], [True, True])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_models_places_on_a_picture(self):
        """The packer and Model together: every corner comes back at the place it was given, on a seam and off it, for models
        with one byte a corner and two; the middles of the fuller look are halfway along their own triangle's edge, so the two
        sides of a seam stay apart; and a model packed without places, and all else in one packed with them, is as before."""
        packer, g, uvs = self.seamed()
        plain, worn = packer.pack_shapes("m", g), packer.pack_shapes("m", dict(g, uvs=uvs))
        whole, more = (base64.b64decode(m["d"]) for m in (plain, worn))
        self.assertNotIn("uv", plain); self.assertEqual({k: v for k, v in worn.items() if k not in ("uv", "d")}, {k: v for k, v in plain.items() if k != "d"})
        self.assertTrue(more.startswith(whole) and worn["uv"] == 1)                # (an engine from before this reads the same painted model)
        # (sixteen points' places, 84 bits, and the sixteen corners that differ from their point's: six at each end, four on the seam)
        self.assertEqual(len(more) - len(whole), 16 * 4 + 11 + 16 * 4)
        far = [[k * 0.01, (k % 7) * 0.1, (k % 5) * 0.1] for k in range(300)]; strip = [[k, k + 1, k + 2, 0] for k in range(298)]
        own = [[((t * 3 + k) * 37 % 1000) / 999 for k in range(6)] for t in range(298)]          # (no two triangles agree: every corner is on a seam)
        big = packer.pack_shapes("b", {"first": "a", "crease": 0, "colours": [[1, 2, 3, 0]], "points": far, "shade": [1] * 300, "tris": strip, "shapes": {}, "uvs": own})
        out = self.node(r"""
const P = new L3.Model(B.plain), W = new L3.Model(B.worn), G = new L3.Model(B.big), bytes = (M, o) => { const m = new L3.Mesh(8); m.at(0, 0, 0); M.into(m, o); return Array.from(m.u8.slice(0, m.n * 20)).join(); };
out.none = [P.uv, P.coords(true)]; out.uv = Array.from(W.coords()); out.big = Array.from(G.coords()); out.same = [false, true].every(fine => bytes(P, { fine }) === bytes(W, { fine }) && bytes(P, { fine, shape: "up" }) === bytes(W, { fine, shape: "up" }));
// finer: a middle seen from two triangles is in one place, but for those on the seam (its edges are upright: two places, a whole picture apart)
const f = W.coords(true), ix = W.top(true).ix, nb = W.top(true).pv.length, at = new Map(); out.n = [f.length, ix.length * 2]; for (let i = 0; i < ix.length; i++) if (ix[i] >= nb) { const k = ix[i], v = f[i * 2] + "," + f[i * 2 + 1]; (at.get(k) || at.set(k, new Set()).get(k)).add(v); }
out.two = [...at.values()].filter(v => v.size > 1).map(v => [...v].map(q => +q.split(",")[0]).sort((a, b) => a - b)); out.order = Array.from(f.slice(0, 8)); out.first = Array.from(W.uv.slice(0, 6)); out.later = new L3.Model(Object.assign({}, B.worn, { uv: 2 })).uv;
""", {"plain": plain, "worn": worn, "big": big})
        at = lambda uv: [round(x * 65535) for t in uv for x in t]
        self.assertEqual([out["none"], out["uv"], out["big"], out["same"], out["later"]], [[None, None], at(uvs), at(own), True, None])
        self.assertEqual(out["n"][0], out["n"][1])
        self.assertEqual(sum(b - a > 50000 for a, b in out["two"]), 3)             # the seam: three edges from foot to top
        self.assertEqual(len(out["two"]), 15)                                      # (and those to its two ends, where every triangle has a place of its own)
        a, b, c = (out["first"][i:i + 2] for i in (0, 2, 4)); mid = lambda p, q: [p[0] + q[0] >> 1, p[1] + q[1] >> 1]
        self.assertEqual(out["order"], a + mid(a, b) + mid(c, a) + mid(a, b))
        for bad, says in ((uvs[:-1], "six numbers"), ([u[:4] for u in uvs], "six numbers"), ([[0, 0, 0, 0, 0, 1.01]] + uvs[1:], "outside"), ([], "six numbers")):
            with self.assertRaisesRegex(ValueError, says):
                packer.pack_shapes("m", dict(g, uvs=bad))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_body_of_many_thousands(self):
        """A model with more shared points than 16 bits count (every triangle its own way up: three points each) stands where it
        was made, corner for corner, and each middle of the fuller look is between its own two ends."""
        packer, _, _ = self.seamed()
        n = 23000; seed = 7; pts = []
        for k in range(900):
            row = []
            for _ in range(3):
                seed = (seed * 1103515245 + 12345) % 2147483648; row.append(seed / 2147483648)
            pts.append(row)
        tris = [[k % 900, (k * 7 + 1 + k // 900) % 900, (k * 13 + 5 + k // 700) % 900, 0] for k in range(n)]; tris = [t for t in tris if len(set(t[:3])) == 3]
        m = packer.pack_shapes("m", {"first": "a", "crease": 0.001, "colours": [[9, 8, 7, 0]], "points": pts, "shade": [1] * 900, "tris": tris, "shapes": {}})
        out = self.node(r"""
const M = new L3.Model(B.m), T = M.T, P = M.P; for (const fine of [false, true]) { const top = M.top(fine), g = M.set("a", fine), ix = top.ix; let far = 0; const at = (u, k) => g.p[u * 3 + k];
  if (!fine) for (let i = 0; i < T.length; i++) for (let k = 0; k < 3; k++) far = Math.max(far, Math.abs(at(ix[i], k) - P[T[i] * 3 + k]));
  else for (let t = 0; t < T.length; t += 3) for (const [c, a, b] of [[0, 0, 0], [1, 0, 1], [5, 1, 2], [2, 2, 0], [8, 2, 2]]) for (let k = 0; k < 3; k++) far = Math.max(far, Math.abs(at(ix[t * 4 + c], k) - (P[T[t + a] * 3 + k] + P[T[t + b] * 3 + k]) / 2));
  out[fine ? "fine" : "plain"] = [top.nu > 65535, far < 0.001, ix.length]; }
""", {"m": m})
        self.assertEqual(out, {"plain": [True, True, len(tris) * 3], "fine": [True, True, len(tris) * 12]})

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_body_that_wears_a_picture(self):
        """GL.wear: a body drawn in a picture's colours, each corner at its place on it and with its shade; its paint again without;
        two of one body in two pictures; nothing sent a frame; what a GPU can't do is drawn in paint and said; and a body with
        no places is sent and drawn as it always was."""
        packer, g, uvs = self.seamed()
        out = self.node(self.GPU + r"""
const I = new Float32Array(16); I[0] = I[5] = I[10] = I[15] = 1; const ask = { MAX_TEXTURE_SIZE: 4096, MAX_VARYING_VECTORS: 8 }, deep = { top: {}, side: {} }, sq = (g, w, h) => g.picture({ width: w, height: h || w }, { mip: true }); out.v = {}; out.bad = [];
for (const vaos of [true, false]) for (const fine of [false, true]) {
  const R = gpu(vaos, null, ask), g = R.g3, D = R.draws, o = out.v[vaos + "," + fine] = {}, M = new L3.Model(B.worn), h = g.body(M, { fine }), a = g.body(h), b = g.body(h), t1 = sq(g, 256), t2 = sq(g, 1024), n = h.n, W = M.coords(fine), top = M.top(fine);
  while (g.sendShape(h)) {} o.sent = R.sent === n * (4 + 16 * 2 + 4); o.wear = [g.wear(a, { colour: t1 }), g.wear(b, { colour: t2 }), (c => { const same = c.coat.colour === t1; g.free(c); return same; })(g.body(a))];
  const all = R.sent; for (const dp of [null, deep]) { g.deep(dp); D.length = 0; for (const q of [a, h, b, a]) { g.stand(q, "idle0", "up", 0.5); g.moved(q, I); }
    o[dp ? "deep" : "plain"] = D.map(d => ["aCoat" in d.p.loc, d.p.s[1].x.includes("uCoat"), d.p.s[0].x.startsWith("#define DEEP")]).join(" "); o.unit = [D[0], D[2], D[3]].map(d => d.u.uCoat === 5 && [t1, t2].indexOf(d.tex[5]));
    for (const i of [0, 2]) { const d = D[i], p = d.a[5]; if (d.p.loc.aCoat !== 5 || !p.on || p.n !== 2 || p.t !== "UNSIGNED_SHORT" || !p.norm || p.stride !== 4 || p.at) out.bad.push("place");
      for (let c = 0; c < n; c++) { const q = corner(d, c), own = M.cols[top.col[c / 3 | 0]][1]; if (q.uv[0] !== W[c * 2] || q.uv[1] !== W[c * 2 + 1] || q.own !== own || q.c[3] !== (own ? 200 : Math.min(255, Math.round(M.shadeOf(top, top.ix[c]) * 200)))) { out.bad.push([vaos, fine, i, c]); break; } } } }
  g.deep(null); for (let i = 0; i < 600; i++) { g.stand(a, "idle0", "up", i / 600); g.moved(a, I); } o.still = R.sent === all;
  const box = new L3.Mesh(64); box.box(0, 0, 0, 1, 1, 1, 0xff0000); const plain = g.upload(box); o.off = []; for (const next of [() => g.sky(), () => g.grade({}), () => g.bloom({}), () => g.moved(plain, I)]) { g.moved(a, I); const at = D.length; next(); o.off.push(D.slice(at).every(d => !(d.a[5] && d.a[5].on))); }
  g.shadows({}); D.length = 0; g.caster(a, I); o.cast = D[0].p.s.some(x => x.x.includes("Coat")); g.shadowsDone(); D.length = 0; g.lit(a, I); o.lit = [D.length, "aCoat" in D[0].p.loc]; g.still(a); g.fx(a); o.not = D.length;
  g.unpicture(t1); g.unpicture(t1); D.length = 0; g.moved(a, I); g.moved(b, I); o.gone = [R.gone.length, "aCoat" in D[0].p.loc, "aCoat" in D[1].p.loc, g.wear(a, { colour: t1 })]; o.paint = [g.wear(b, null), b.coat];
  const f0 = R.frees; g.wear(b, { colour: t2 }); g.free(a); g.free(b); o.kept = R.frees - f0; g.free(h); const L = g.body(a); o.freed = [R.frees - f0, R.gone.length, b.coat, g.wear(b, { colour: t2 }), L];
}
// a machine that can't, a picture that's no use, a body with no places
const M = new L3.Model(B.worn), way = (refuse, q, w, h, m) => { const R = gpu(true, refuse, Object.assign({}, ask, q)), g = R.g3, b = g.body(m || M, {}), ok = [g.can("coat"), g.wear(b, { colour: sq(g, w || 64, h) })]; R.draws.length = 0; g.deep(deep); g.moved(b, I); g.deep(null); g.moved(b, I); return ok.concat(R.draws.map(d => "aCoat" in d.p.loc)); };
out.ways = { fine: way(), noCoat: way(x => /aCoat/.test(x)), noDeepCoat: way(x => /^#define DEEP[^]*aCoat/.test(x)), player: way(null, { MAX_VARYING_VECTORS: 0 }), odd: way(null, {}, 100, 64), big: way(null, {}, 8192), noPlaces: way(null, {}, 64, 64, new L3.Model(B.plain)) };
const R = gpu(true, null, ask), g = R.g3, b = g.body(M, {}); out.none = [g.wear(null, {}), g.wear(b), g.wear(b, {}), g.wear(g.upload(new L3.Mesh(3)), { colour: sq(g, 64) }), g.wear(b, { colour: {} })]; g.unpicture(null);
const img = (w, h, n) => ({ width: w, height: h, naturalWidth: n[0], naturalHeight: n[1] }); out.sizes = [[{ width: 0, height: 0 }, { mip: true }], [{ width: 0, height: 64 }, {}], [img(128, 64, [300, 200]), { mip: true }], [img(100, 100, [256, 256]), { mip: true }], [img(64, 64, [0, 0]), {}], [{ width: 64, height: 100 }, { mip: true }], [{ width: 100, height: 64 }, { repeat: true }], [{ width: 100, height: 64 }, {}]].map(([c, o]) => g.wear(b, { colour: g.picture(c, o) }));
out.sizes.push(g.wear(b, { colour: g.texture({ width: 100, height: 64 }, true) }), g.wear(b, { colour: g.texture({ width: 64, height: 64 }, true) })); g.moved(b, I); out.unit = [R.unit, "aCoat" in R.draws[R.draws.length - 1].p.loc];
{ const e = g.body(new L3.Model(B.edged), {}); g.moved(e, I); const d = R.draws[R.draws.length - 1]; out.edged = [...new Set(Array.from({ length: e.n }, (_, c) => corner(d, c).c[3]))]; }   // (lit flat: its shades aren't used, on paint or in a coat)
const p = g.body(new L3.Model(B.plain), {}); R.draws.length = 0; g.moved(p, I); const d = R.draws[0]; out.plain = [p.two.pic, p.two.buf.d.length === p.n * 36, corner(d, 0).c[3], 5 in d.a, d.p.s.some(x => /coat/i.test(x.x))];
// what a player that carries the engine's calls goes by: the places once, before the body's first piece, its corners counted; and a picture let go of says so
{ const R = gpu(true, null, ask), g = R.g3, log = []; for (const k of ["coords", "part"]) { const f = g[k]; g[k] = function (s, x, y) { log.push([k, s.n, (k === "coords" ? x : y) instanceof Uint8Array, k === "coords" ? x.length : 0]); return f.apply(this, arguments); }; }
  const b = g.body(M, {}), t = sq(g, 64), n = b.n; g.body(b); while (g.sendShape(b)) {} g.wear(b, { colour: t }); const was = b.coat.colour === t && !t.gone; g.unpicture(t); out.seam = [log.map(x => x[0]), log[0][1] === n && log[0][3] === n * 4, log.every(x => x[2]), was, b.coat.colour.gone]; }
// each change made to the movers' shader took
const vs = g.prog("coat").p.s[0].x, fs = g.prog("coat").p.s[1].x, dv = g.prog("coatDeep").p.s[0].x, df = g.prog("coatDeep").p.s[1].x;
out.text = [vs, dv].map(x => ["attribute vec2 aCoat;", "uTint.rgb * (aCol.a * 1.275); vCoat = aCoat;", "vOwn = vec4(c, max(uTint.a, aNor.w));", "vec4(facing(), 0.0)"].every(q => x.split(q).length === 2) && !x.includes("aCol.rgb") && !x.includes("vCol = mix("));
out.text.push(["varying vec3 vCol;", "vec3 own = vCol * texture2D(uCoat, vCoat).rgb;", "lampsOn(vP, n, e, own, 0.1)", "own * lightOn(n)", "vec3(uCap)), own, vN.w)"].every(q => df.split(q).length === 2), ["texture2D(uCoat, vCoat)", "min(t * vCol + vEdge.rgb, vec3(vEdge.a))", "t * vOwn.rgb, vOwn.a)", "vFog.rgb, vFog.a), 1.0)"].every(q => fs.split(q).length === 2), vs.includes("vEdge = vec4(uAmb * (rim * uRim), uCap); vCol = lit - vEdge.rgb;"));
""", {"worn": packer.pack_shapes("m", dict(g, uvs=uvs)), "plain": packer.pack_shapes("m", g), "edged": packer.pack_shapes("m", dict(g, crease=0, uvs=uvs))})
        self.assertEqual(out["bad"], [])
        for way, o in out["v"].items():
            self.assertEqual([o["sent"], o["wear"], o["still"]], [True, [True] * 3, True], way)
            self.assertEqual(o["plain"], "true,true,false false,false,false true,true,false true,true,false", way)
            self.assertEqual(o["deep"], "true,true,true false,false,true true,true,true true,true,true", way)
            self.assertEqual([o["unit"], o["off"][:3], o["cast"], o["lit"], o["not"]], [[0, 1, 0], [True] * 3, False, [1, False], 1], way)
            self.assertEqual(o["off"][3], True, way)
            self.assertEqual([o["gone"], o["paint"]], [[1, False, True, False], [False, None]], way)
            self.assertEqual([o["kept"], o["freed"]], [0, [2, 1, None, False, None]], way)
        no = [False, False]
        self.assertEqual(out["ways"], {"fine": [True] * 4, "noCoat": no * 2, "noDeepCoat": [True] * 4, "player": no * 2, "odd": [True, False] + no, "big": [True, False] + no, "noPlaces": [True, False] + no})
        self.assertEqual(out["none"], [False, False, False, False, True])
        self.assertEqual(out["plain"], [None, True, 255, False, False])
        self.assertEqual(out["seam"], [["coords", "part", "part", "part"], True, True, True, True])
        self.assertEqual(out["text"], [True] * 5)
        self.assertEqual(out["sizes"], [False, False, False, True, False, False, False, True, False, True])   # (nothing in it yet; its own size, not the one it's shown at; sides that aren't powers of two only where nothing asks for them)
        self.assertEqual([out["unit"], out["edged"]], [[0, True], [200]])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_deep_looks_reliefs_and_lamps(self):
        """What GL.deep draws with: a relief is the same every time, tiles without a seam, is as light as the next and leans
        no way on the whole; of a room's lamps the eight that matter most are kept, whatever order they come in."""
        out = self.node(r"""
out.r = {}; for (const k of ["flags", "rock", "earth", "turf"]) { const n = 128, A = L3.Kit.relief(k, n), A2 = L3.Kit.relief(k, n), mean = c => { let s = 0; for (let i = c; i < A.length; i += 4) s += A[i]; return s / (n * n); };
  const jump = d => { let s = 0; for (let j = 0; j < n; j++) s += Math.abs(A[(j * n + d) * 4 + 2] - A[(j * n + (d + 1) % n) * 4 + 2]); return s / n; }; let most = 0; for (let d = 0; d < n - 1; d++) most = Math.max(most, jump(d));
  out.r[k] = { size: A.length, same: A.every((v, i) => v === A2[i]), mean: [0, 1, 2].map(mean), seam: jump(n - 1) <= most * 1.05 }; }
const lamps = order => { const l = new L3.Lamps().from(0, 0, 0); for (const i of order) l.add(i, 0, 0, 5, 0xff8040, 1); return [l.n, Array.from(l.at).filter((v, i) => i % 4 === 0).sort((a, b) => a - b)]; };
const up = Array.from({ length: 20 }, (_, i) => i + 1); out.near = lamps(up); out.far = lamps(up.slice().reverse());
const z = new L3.Lamps().from(0, 0, 0); z.add(1, 2, 3, 2, 0xff0080, 0.5); z.add(0, 0, 0, 5, 0xffffff, 0); out.one = [z.n, Array.from(z.at.slice(0, 4)), Array.from(z.col.slice(0, 3)).map(v => +v.toFixed(3))];
""")
        for k, r in out["r"].items():
            self.assertEqual([r["size"], r["same"], r["seam"]], [128 * 128 * 4, True, True], k)
            self.assertLess(max(abs(v - 127.5) for v in r["mean"][:2]), 4, k)
            self.assertLess(abs(r["mean"][2] - 153), 14, k)
        self.assertEqual(out["near"], [8, [1, 2, 3, 4, 5, 6, 7, 8]])
        self.assertEqual(out["far"], out["near"])
        self.assertEqual(out["one"], [1, [1, 2, 3, 0.25], [0.5, 0, 0.251]])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_people_on_the_fuller_look(self):
        """The bodies shaped in Blender (st.fine): every one of them, worn and at work, is the same count in every pose (so
        it's built once and moved) and stands where it stands baked, within what the fuller look can carry; the plain
        look's bodies don't change by a triangle."""
        b = self.blocks("wyrd")
        out = self.node(r"""
const a = B.bodies.attrs, f = new Function("L3", B.models.text + B.poses.text + B.bodies.text +
  "\nreturn { POSES, build: " + a.build + ", rig: " + a.rig + ", folk: FOLK, dress: DRESS, styles: typeof STYLES === 'undefined' ? {} : STYLES };"), G = f(L3), rig = G.rig;
const all = Object.assign({}, G.folk, G.dress, G.styles); out.n = {}; out.off = []; let far = 0;
for (const who of Object.keys(all)) { const n = []; for (const fine of [0, 1, 2]) { const st = Object.assign({}, all[who], { fine }), skin = rig.bind(m => G.build(m, st, "idle0", 1), 16384); n.push(skin.n / 3);
    for (const p of ["idle0", "walk1", "swing1", "roll", "fall1"]) { const m = new L3.Mesh(16384); G.build(m, st, p, 1); if (m.n !== skin.n) { out.off.push([who, fine, p, m.n, skin.n]); continue; }
      if (st.weapon === "bow") continue; rig.pose(G.POSES[p], 1, st.bulk); skin.pose(); for (let v = 0; v < m.n * 5; v += 5) for (let i = 0; i < 3; i++) far = Math.max(far, Math.abs(m.f[v + i] - skin.mesh.f[v + i])); } }
  out.n[who] = n; }
out.far = far; out.wearers = Object.keys(G.dress);
""", b)
        self.assertEqual(out["off"], [])
        self.assertLess(out["far"], 1e-3)
        for who, (plain, near, finest) in out["n"].items():
            self.assertLessEqual(plain, 1100, who)                              # (a keeper of a lair is the heaviest)
            self.assertLessEqual(near, 3700 if who in ("warden", "sovereign", "tyrant", "thornking", "colossus") else 3100, who)
            if who in out["wearers"]:                                       # (only the delver is made finest)
                self.assertLessEqual(finest, 8000, who)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_creatures_from_blender(self):
        """The creatures made by tools/blender: every shape the game asks for, light enough for a Pi, standing where the game puts
        them, and each on the list that packs them."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        models = json.loads(re.search(r"\nconst MODELS = (\{.*?\});\s*/\* maker: end \*/", page, re.S).group(1))
        with open(os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "blender", "wyrd_creatures.json"), encoding="utf-8") as f:
            made = json.load(f)
        with open(os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "blender", "wyrd_people.json"), encoding="utf-8") as f:
            parts = json.load(f)
        for more in ("halls", "keepers", "heads", "country", "arms", "faces"):
            with open(os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "blender", "wyrd_%s.json" % more), encoding="utf-8") as f:
                parts.update(json.load(f))
        self.assertEqual({k for k, m in models.items() if m.get("v") == 2}, set(made) | set(parts))
        want = ["idle0", "idle1", "walk0", "walk1", "walk2", "walk3", "wind", "strike", "hurt", "dead"]
        out = self.node(r"""
for (const k in B) { const M = new L3.Model(B[k]), m = new L3.Mesh(8), f = new L3.Mesh(8); m.at(0, 0, 0); M.into(m, {}); f.at(0, 0, 0); M.into(f, { fine: true }); let far = 0, low = 9; for (const s of M.names) { const P = M.shapes[s]; for (let i = 0; i < P.length; i += 3) { far = Math.max(far, Math.hypot(P[i], P[i + 2])); if (s === "idle0") low = Math.min(low, P[i + 1]); } } let odd = 0; for (let i = 0; i < f.n * 5; i++) if (i % 5 < 3 && !isFinite(f.f[i])) odd++; out[k] = { names: M.names, tris: m.n / 3, fine: f.n / 3, far, low, odd }; }
""", {k: models[k] for k in made})
        for k, m in out.items():
            self.assertEqual(m["names"], want, k)
            self.assertLessEqual(m["tris"], 460, k)
            self.assertEqual([m["fine"], m["odd"]], [m["tris"] * 4, 0], k)
            self.assertLess(m["far"], 3.0, k)
            self.assertGreaterEqual(m["low"], -0.2 if k in ("worm", "eye", "orb") else -0.05, k)   # (one comes up out of the ground; two hang in the air, trailing)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_powers_and_country_from_blender(self):
        """The Wyrm and the Devourer have every shape their moves ask for, one high (the game sizes them) and never under the
        floor; the six trees stay within the crowns and heights they had, a house within its walls, so nobody's hidden and
        nothing's walked through; and the light in each is its own."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        models = json.loads(re.search(r"\nconst MODELS = (\{.*?\});\s*/\* maker: end \*/", page, re.S).group(1))
        names = [k for k in models if k in ("beetle", "wyrm") or re.match(r"w(fir|birch|rowan|black|iron|wyrd)\d$|h(cot\d|logs|stilts|stone\d|kiln)$", k)]
        self.assertEqual(len(names), 2 + 12 + 8)
        out = self.node(r"""
for (const k in B) { const M = new L3.Model(B[k]), m = new L3.Mesh(8); m.at(0, 0, 0); M.into(m, {}); let low = 9, wide = 0, x = 0;
  for (const s of M.names) { const P = M.shapes[s]; for (let i = 0; i < P.length; i += 3) low = Math.min(low, P[i + 1]); }
  const P = M.shapes.idle0; for (let i = 0; i < P.length; i += 3) wide = Math.max(wide, Math.hypot(P[i], P[i + 2])), x = Math.max(x, Math.abs(P[i]));
  let lit = 0; for (let i = 0; i < m.n; i++) if (m.i8[i * 20 + 15] > 0) lit++;
  out[k] = { names: M.names, tris: m.n / 3, low, wide, top: M.y0 + M.h, lit, x }; }
""", {k: models[k] for k in names})
        for k, more in (("beetle", ["open"]), ("wyrm", ["spit", "sweep0", "sweep1", "dive"])):
            m = out[k]
            for s in ["idle0", "idle1", "walk0", "walk1", "walk2", "walk3", "wind", "strike", "hurt", "dead"] + more:
                self.assertIn(s, m["names"], k)
            self.assertAlmostEqual(m["top"], 1.0, 1, k)
            self.assertLessEqual(m["tris"], 1500, k)
            self.assertGreaterEqual(m["low"], -0.16, k)
            self.assertGreater(m["lit"], 0, k)
        for k, wide, top in (("wfir", 2.1, 7.4), ("wbirch", 1.7, 5.8), ("wrowan", 2.0, 5.3), ("wblack", 2.4, 4.4), ("wiron", 2.6, 7.1), ("wwyrd", 2.1, 6.1)):
            for n in "12":
                m = out[k + n]
                self.assertLessEqual(m["wide"], wide, k)
                self.assertLessEqual(m["top"], top, k)
                self.assertLessEqual(m["tris"], 1300, k)
                self.assertEqual(m["lit"] > 0, k in ("wrowan", "wwyrd"), k)
        for k in [n for n in names if n[0] == "h"]:
            m = out[k]
            self.assertLessEqual(m["x"], 3.2, k)
            self.assertLessEqual(m["tris"], 3000, k)
            self.assertGreater(m["lit"], 0, k)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_rings_on_the_ground_face_the_eye(self):
        """A flat ring or arc (a warning, a target) is wound to face up: the other way it's culled, and Kharrow's were, unseen, to 1.1.125."""
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        fns = "".join(re.search(r"\nfunction %s\(.*?\n}" % n, page, re.S).group(0) for n in ("fxDisc", "fxRing", "fxGround"))
        out = self.node(r"""
const F0 = new Function("TAU", "W", B.fx.text + "; return { fxDisc, fxRing, fxGround };");
const up = draw => { const v = [], m = { s: [0, 0, 0], n: 0, cap: 999, v() { v.push(this.s.slice()); this.n++; } }; draw(m); let n = 0;
  for (let i = 0; i < v.length; i += 3) { const [a, b, c] = [v[i], v[i + 1], v[i + 2]]; if ((b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]) > 0) n++; } return [n, v.length / 3]; };
const F = F0(Math.PI * 2, { h: (x, z) => x * 0.3 });
out.laid = up(m => F.fxGround(m, 0, 0, 0, 3.2, 1, 1, 1, 1, 0, 8)); { const m = { s: [0, 0, 0], n: 0, cap: 999, off: 0, v() { this.off = Math.max(this.off, Math.abs(this.s[1] - this.s[0] * 0.3 - 0.09)); this.n++; } }; F.fxGround(m, 2, 1, 0.4, 4, 1, 1, 1, 1, 0, 6, 1, 2); out.off = m.off; }
out.disc = up(m => F.fxDisc(m, 0, 0, 0, 1, 1, 1, 1, 1, 0, 8)); out.ring = up(m => F.fxRing(m, 0, 0, 0, 1, 2, 1, 1, 1, 1, 0, 8)); out.arc = up(m => F.fxRing(m, 3, 0, 1, 0.5, 2, 1, 1, 1, 1, 0, 6, 2, 3.5));
""", {"fx": {"text": fns, "attrs": {}}})
        self.assertEqual([out["disc"], out["ring"], out["arc"]], [[8, 8], [16, 16], [12, 12]])
        self.assertEqual(out["laid"], [40, 40])                                # (three steps out, the first of one triangle each)
        self.assertLess(out["off"], 1e-9)                                      # laid along the slope, not cut by it

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_bodies_from_its_marked_blocks(self):
        """What Kharrow marks for the maker runs on its own (only Low3D and the blocks before it): its walk is one step and
        its mirror, every look bakes every pose, and the rig is Low3D's."""
        b = self.blocks("wyrd")
        self.assertEqual(sorted(b), ["bodies", "models", "poses"])
        self.assertEqual(b["bodies"]["attrs"], {"rig": "RIG", "build": "buildBody", "looks": "FOLK,STYLES,DRESS"})
        out = self.node(r"""
const a = B.bodies.attrs, f = new Function("L3", B.models.text + B.poses.text + B.bodies.text +
  "\nreturn { POSES, build: " + a.build + ", rig: " + a.rig + ", looks: [" + a.looks + "] };"), G = f(L3), P = G.POSES, rig = G.rig;
const eq = (x, y) => JSON.stringify(x) === JSON.stringify(y);
out.rig = rig instanceof L3.Rig && rig.n;
out.mirror = [eq(rig.mirror(P.walk0), P.walk2), eq(rig.mirror(P.walk1), P.walk3), eq(rig.mirror(P.walk2), P.walk0)];
out.twice = Object.keys(P).filter(k => !eq(rig.mirror(rig.mirror(P[k])), P[k]));
out.clips = L3.Rig.clips(P);
let looks = 0, built = 0, empty = [];
for (const group of G.looks) for (const k of Object.keys(group)) { looks++;
  for (const p of Object.keys(P)) { const m = new L3.Mesh(2048); G.build(m, group[k], p, 1); built++; if (m.n < 300) empty.push(k + "/" + p); } }
out.looks = looks; out.built = built; out.empty = empty; out.poses = Object.keys(P).length;
""", b)
        self.assertEqual(out["rig"], 15)
        self.assertEqual(out["mirror"], [True, True, True])                   # walk2 is walk0 the other way round
        self.assertEqual(out["twice"], [])                                     # mirrored twice: the pose it was
        self.assertEqual(out["clips"]["walk"], ["walk0", "walk1", "walk2", "walk3"])
        self.assertEqual(out["clips"]["swing"], ["swing0", "swing1", "swing2"])
        self.assertEqual(out["poses"], 37)                                    # (26, and eleven of work: hew, smith, kneel, reach, weave, bind)
        self.assertEqual(out["looks"], 23)                                     # six of Brinkstead's folk, ten of the deep's, the Thorn King, six delvers
        self.assertEqual(out["built"], 23 * 37)
        self.assertEqual(out["empty"], [])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_bodies_built_once_move_to_every_pose(self):
        """Every look Kharrow marks, built once (Rig.bind) and moved to each pose, stands where the body baked for that
        pose stands: the moves between poses start from the same bodies. So does each with every tool in hand (the
        weapon slung): what's held is the look's, never the pose's."""
        b = self.blocks("wyrd")
        out = self.node(r"""
const a = B.bodies.attrs, f = new Function("L3", B.models.text + B.poses.text + B.bodies.text +
  "\nreturn { POSES, TOOLS, build: " + a.build + ", rig: " + a.rig + ", looks: [" + a.looks + "] };"), G = f(L3), P = G.POSES, rig = G.rig;
let far = 0, turned = 0, checked = 0, counts = []; const bow = { foreL: [1.35, 0, 0], armL: [0.2, 0.1, 0] };
const all = []; for (const group of G.looks) for (const k of Object.keys(group)) { const look = group[k]; if (look.mantle || look.relic) continue;
  all.push([k, look]); for (const tool of G.TOOLS) all.push([k + "+" + tool, Object.assign({}, look, { tool, toolCol: 0xd08a50 })]); }
out.tools = G.TOOLS;
for (const [k, look] of all) {
  const skin = rig.bind(m => G.build(m, look, "idle0", 1), 2048);
  for (const p of Object.keys(P)) {
    const baked = new L3.Mesh(2048); G.build(baked, look, p, 1);
    const pose = look.weapon === "bow" && !look.tool && /^(idle|walk)/.test(p) ? Object.assign({}, P[p], bow) : P[p];
    rig.pose(pose, 1, look.bulk || 1); skin.pose(); checked++;
    if (baked.n !== skin.n) { counts.push(k + "/" + p); continue; }
    for (let v = 0; v < baked.n; v++) { for (let i = 0; i < 3; i++) far = Math.max(far, Math.abs(baked.f[v * 5 + i] - skin.mesh.f[v * 5 + i]));
      for (let i = 12; i < 15; i++) turned = Math.max(turned, Math.abs(baked.i8[v * 20 + i] - skin.mesh.i8[v * 20 + i])); } } }
out.far = far; out.turned = turned; out.checked = checked; out.counts = counts;
""", b)
        self.assertEqual(out["counts"], [])                                    # (the same parts in every pose)
        self.assertEqual(out["tools"], ["pick", "hatchet", "hammer", "flint", "sickle", "shuttle", "hands"])
        self.assertGreater(out["checked"], 300 * 7)
        self.assertLess(out["far"], 1e-3)
        self.assertLessEqual(out["turned"], 2)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_people_keep_to_their_triangles(self):
        """A Pi 3 moves the plain delver's every vertex each frame, so people keep to a budget: a delver with nothing worn
        at most 650 triangles whatever its hair; in any gear (each piece any tier, or none, a charm or none) with the
        heaviest blade, a bow or a staff at most 840; the same at work, the heaviest tool in hand and the weapon slung
        on the back, at most 900; with a mastery mantle and weapon (every kind, the heaviest armour) at most 900, and as
        much with a tool in hand and the mastery weapon slung; the mantle over an ordinary weapon at most 1050; each of Brinkstead's folk at most 750. The block's own
        delvers (DRESS) keep to the same. (The delver's style is made outside the marked blocks, so one like it is made
        here: a broad build, a pack, each piece's tier and trim.) Built once and moved, as the delver is drawn, each of
        those looks stands where it stands baked, at work too."""
        b = self.blocks("wyrd")
        out = self.node(r"""
const a = B.bodies.attrs, f = new Function("L3", B.models.text + B.poses.text + B.bodies.text +
  "\nreturn { POSES, TOOLS, build: " + a.build + ", rig: " + a.rig + ", folk: FOLK, dress: DRESS, models: MODELS };"), G = f(L3), rig = G.rig, poses = Object.keys(G.POSES);
const count = (st, p, fl) => { const m = new L3.Mesh(2048); G.build(m, st, p, 1, fl); return m.n / 3; };
const tris = (st, fl) => Math.max(...poses.map(p => count(st, p, fl)));
const IRON = [0x8a6a4a, 0x8a9098, 0xd0d8e0, 0x3a62d8, 0x7ad8e8, 0x3a2a2e];
// a delver: its hair, each piece's tier (null: none), what's held, a charm or none, and mastery gear
const delver = (cut, T, weapon, charm, more) => { const on = s => T[s] != null, worn = s => on(s) ? { tier: T[s], trim: 0x4a8aff, glow: T[s] === 5 } : null;
  return Object.assign({ skin: 0xe8b896, hair: 0x6a3a1c, cut, cloth: 0x4a5a8a, legs: 0x3a3430, boots: on("boots") ? IRON[T.boots] : 0x4a3426, gloves: on("gloves") ? IRON[T.gloves] : 0xe8b896,
    head: on("helm") ? "helmet" : "hair", helmCol: on("helm") ? IRON[T.helm] : null, bulk: 1.12, pads: on("chest") && T.chest >= 2 ? IRON[T.chest] : null, kit: "pack", weapon: weapon || null,
    dress: { helm: worn("helm"), chest: worn("chest"), gloves: worn("gloves"), boots: worn("boots"), charm: charm ? { tier: 3, trim: 0xb06cff } : null } }, more || {}); };
const all = t => ({ helm: t, chest: t, gloves: t, boots: t });
const cuts = [0, 1, 2, 3], models = ["sword", "edge", "vanguard", "valor", "mourning", "greatsword", "axe", "cleaver", "mace", "cleft", "halberd", "bow", "staff", "wand"];
out.models = models.filter(w => !G.models[w]);
const heaviest = models.reduce((x, w) => count(delver(1, {}, w), "idle0") > count(delver(1, {}, x), "idle0") ? w : x);
out.bare = Math.max(...cuts.map(c => tris(delver(c, {}))));
// every pose of a look builds the same count (checked below, built once and moved), so the grid is weighed in one
let geared = 0; const T = [null, 0, 1, 2, 3, 4, 5];
for (const c of cuts) for (const h of T) for (const ch of T) for (const gl of T) for (const bo of T) for (const w of [heaviest, "bow", "staff"]) for (const charm of [false, true])
  geared = Math.max(geared, count(delver(c, { helm: h, chest: ch, gloves: gl, boots: bo }, w, charm), "idle0"));
out.geared = geared; out.heaviest = heaviest;
// at work: the heaviest tool in hand (what's held weighs the same over any armour), the weapon slung
const tool = G.TOOLS.reduce((x, t) => count(delver(1, {}, null, false, { tool: t })) > count(delver(1, {}, null, false, { tool: x })) ? t : x);
let working = 0;
for (const c of cuts) for (const h of T) for (const ch of T) for (const gl of T) for (const bo of T) for (const w of [heaviest, "bow", "staff"])
  working = Math.max(working, count(delver(c, { helm: h, chest: ch, gloves: gl, boots: bo }, w, true, { tool }), "idle0"));
out.working = working; out.tool = tool;
// mastery: a mantle and a mastery weapon of each kind, over any armour (one pose for the grid; every pose and both
// moments of the mantle's sway for the heaviest)
const master = (c, A, kind, tool) => delver(c, A, null, true, { tool: tool || null, mantle: { look: "signal", col: 0xff8a2a, mark: "mine" }, relic: { look: "signal", kind, col: 0xff8a2a, size: 1, fang: kind === "blade" } });
out.mastery = []; for (const t of [null, tool]) { let most = [0];
  for (const c of cuts) for (const h of T) for (const ch of T) for (const gl of T) for (const bo of T) for (const kind of ["blade", "axe", "bow", "staff"]) {
    const A = { helm: h, chest: ch, gloves: gl, boots: bo }, n = count(master(c, A, kind, t), "idle0", 0); if (n > most[0]) most = [n, c, A, kind]; }
  out.mastery.push(Math.max(tris(master(most[1], most[2], most[3], t), 0), tris(master(most[1], most[2], most[3], t), 1))); }
// a mantle over an ordinary weapon (slung, or in the hand)
let mixed = 0; for (const c of cuts) for (const h of T) for (const ch of T) for (const gl of T) for (const bo of T) for (const w of [heaviest, "bow", "staff"]) for (const t of [null, tool])
  mixed = Math.max(mixed, count(delver(c, { helm: h, chest: ch, gloves: gl, boots: bo }, w, true, { tool: t, mantle: { look: "signal", col: 0xff8a2a, mark: "mine" } }), "idle0"));
out.mixed = mixed;
out.folk = {}; for (const k of Object.keys(G.folk)) out.folk[k] = tris(G.folk[k]);
out.dress = {}; for (const k of Object.keys(G.dress)) out.dress[k] = [tris(G.dress[k]), Object.values(G.dress[k].dress || {}).some(Boolean), !!G.dress[k].tool];
// the delver is drawn built once and moved (Rig.bind): each of its looks stands where the same look baked stands
let far = 0, counts = [];
const looks = Object.values(G.dress);
for (const c of cuts) for (const t of [null, 0, 1, 2, 3, 4, 5]) for (const w of [null, "sword", "bow", "staff"]) looks.push(delver(c, t == null ? {} : all(t), w, t != null && t > 1));
for (const tl of G.TOOLS) for (const t of [null, 2, 5]) for (const w of [null, "sword", "bow", "halberd"]) looks.push(delver(1, t == null ? {} : all(t), w, true, { tool: tl, toolCol: 0xa8b0bc }));
for (const look of looks) { const skin = rig.bind(m => G.build(m, look, "idle0", 1), 2048);
  for (const p of ["idle0", "walk1", "swing1", "draw1", "roll", "fall1", "cheer", "mine1", "hew0", "smith1", "kneel1", "reach", "weave0", "weave1", "bind0"]) {
    const baked = new L3.Mesh(2048); G.build(baked, look, p, 1);
    const pose = look.weapon === "bow" && !look.tool && /^(idle|walk)/.test(p) ? Object.assign({}, G.POSES[p], { foreL: [1.35, 0, 0], armL: [0.2, 0.1, 0] }) : G.POSES[p];
    rig.pose(pose, 1, look.bulk); skin.pose();
    if (baked.n !== skin.n) { counts.push([look.cut, JSON.stringify(look.dress), look.weapon, p].join("/")); continue; }
    for (let v = 0; v < baked.n * 5; v += 5) for (let i = 0; i < 3; i++) far = Math.max(far, Math.abs(baked.f[v + i] - skin.mesh.f[v + i])); } }
out.far = far; out.counts = counts; out.checked = looks.length;
""", b)
        self.assertEqual(out["counts"], [])
        self.assertLess(out["far"], 1e-3)
        self.assertGreater(out["checked"], 100)
        self.assertEqual(out["models"], [])                                    # (every weapon here is one of Kharrow's models)
        self.assertLessEqual(out["bare"], 650)
        self.assertLessEqual(out["geared"], 840, out["heaviest"])
        self.assertLessEqual(out["working"], 900, out["tool"])
        self.assertLessEqual(out["mastery"][0], 900)
        self.assertLessEqual(out["mastery"][1], 900)                         # (at work: the slung staff without its four small lights)
        self.assertLessEqual(out["mixed"], 1050, out["heaviest"])            # (a mantled body is baked, a mesh a pose: drawn, never moved point by point, so it may weigh more)
        self.assertEqual(sorted(out["folk"]), ["folk1", "folk2", "folk3", "herbalist", "smith", "weaver"])
        for who, n in out["folk"].items():
            self.assertLessEqual(n, 750, who)
        self.assertEqual(sorted(out["dress"]), ["bare", "kilnwarden", "miner", "tier1", "tier3", "tier5"])
        for who, (n, worn, at_work) in out["dress"].items():
            self.assertLessEqual(n, 900 if at_work else 840 if worn else 650, who)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_poses_baked_as_they_are_shown(self):
        """A body keeps its look and bakes a pose the first time it's shown. The plain delver in GL is one moved body and
        bakes no pose at all; with a mantle a pose and its flutter are baked as they're first shown; its last four looks
        are kept (going back to one binds nothing: a tool taken up and put down again binds once) and a fifth gives back
        the oldest when the next frame begins, never in the frame that drew it. A foe met in the open bakes one a frame and queues the rest once. In 2D every pose
        shown gets its own pictures (a roll, a hit, a cheer: not the idle one)."""
        b = self.blocks("wyrd")
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        i, j = page.index("// a body: its poses baked"), page.index("// which pose a body shows now")
        b["bake"] = {"text": page[i:j], "attrs": {}}
        b["flat"] = {"text": re.search(r"\nfunction flatPose\(p\) \{.*\n", page).group(0), "attrs": {}}
        out = self.node(r"""
const g3 = { made: 0, live: 0, upload() { this.made++; this.live++; return { live: true }; }, free(h) { if (!h.live) throw new Error("freed twice"); h.live = false; this.live--; }, update() {} };
const E = { mode: "gl", g3 }, D = { style: null }, G = { t: 1 };
const W = new Function("L3", "E", "D", "G", "let PLAYED = 0; const lushNow = () => false; const PI = Math.PI, clamp = (v, a, b) => v < a ? a : v > b ? b : v, delverStyle = (d, tool) => Object.assign({}, d.style, { tool: tool || null }), workTool = () => D.tool || null, W = { folk: null }, BODIES = new Map(), H = { walkT: 0.3 }, S = { kind: 'blade' }, SHOW = null, workOf = () => D.tool || null, rich = () => true, WALK = ['walk0', 'walk1', 'walk2', 'walk3'];\n" +
  B.models.text + B.poses.text + B.bodies.text + B.bake.text + B.flat.text + "\nfunction bake8(m) { return [m.n]; }\n" +
  "return { FOLK, BODIES, BAKES, MOVE, heroBody, heroMoves, bodyOf, poseOf, bakeStep, bodiesFrame, FOE_POSES, POSES, put: putBodiesBy, key: () => heroKey, keep: KEPT, played: n => { PLAYED = n; }, near: f => { W.folk = f; }, now: bodyNow, stale: () => { heroStale = true; } };")(L3, E, D, G);
const base = W.FOLK[Object.keys(W.FOLK)[0]], look = i => Object.assign({}, base, { bulk: 1 + i / 100 });
const wear = st => { D.style = st; W.stale(); return W.heroBody(false); }, frame = () => { G.t += 1 / 60; W.bodiesFrame(); };
// the plain delver in GL: nothing baked, one moved body
let hb = wear(look(0)); out.plain = [g3.made, Object.keys(hb.h).length];
W.heroMoves(hb, "walk1"); out.moved = [g3.made, !!hb.mh, W.MOVE.b === hb];
// four looks kept; a fifth and a sixth give back the oldest, but only when the next frame begins
for (let i = 1; i < 6; i++) { frame(); hb = wear(look(i)); W.heroMoves(hb, "idle0"); }
const heroes = () => [...W.BODIES.keys()].filter(k => k.startsWith("hero:")).length;
out.kept = [heroes(), g3.live]; frame(); out.after = g3.live;
// back to a look still kept: nothing bound again
const made = g3.made; frame(); hb = wear(look(3)); W.heroMoves(hb, "walk0"); out.back = g3.made - made;
// a mantle: a pose and its flutter baked as each is first shown, and only those
frame(); const m0 = g3.made; hb = wear(Object.assign({}, look(0), { mantle: { look: "signal", col: 0x39ff88, mark: null } }));
out.mantle = [W.heroMoves(hb, "idle0"), g3.made - m0];
const a = W.poseOf(hb, "swing1", false, true), s1 = W.poseOf(hb, "swing1", true, true); out.mantle.push(g3.made - m0, a !== s1, !!hb.an.swing1);
// a foe met in the open: its first pose now, the rest a pose a step; a pose it shows early is baked first, queued once
frame(); const f0 = g3.made, fb = W.bodyOf("rig:test", base, W.FOE_POSES, true); out.foe = [g3.made - f0, W.BAKES.length];
frame(); W.poseOf(fb, "hit"); W.poseOf(fb, "roar"); W.poseOf(fb, "spin"); out.foe.push(g3.made - f0);   // (one a frame)
const q = W.BAKES.length; W.poseOf(fb, "fall1"); W.poseOf(fb, "fall1"); out.foe.push(W.BAKES.length - q, W.BAKES.length && W.BAKES[W.BAKES.length - 1].p);
// the next frame, as the engine runs it: its steps first (one queued pose baked, no more), then the drawing, which bakes
// none past that one (what it lacks waits in the queue), then the steps of the frame after
W.bakeStep(); const q2 = W.BAKES.length; W.bakeStep(); out.foe.push(!!fb.h.fall1, q2 - W.BAKES.length);
const m2 = g3.made; frame(); W.poseOf(fb, "swing1"); out.foe.push(g3.made - m2, !!fb.h.swing1);
W.bakeStep(); out.foe.push(!!fb.h.swing1);
// at work: a tool taken up is a look of its own, bound the first time; put down and taken up again, nothing more
frame(); const w0 = g3.made; hb = wear(look(30)); W.heroMoves(hb, "idle0");
D.tool = "pick"; frame(); hb = W.heroBody(false); W.heroMoves(hb, "mine0"); out.work = [g3.made - w0, hb.style.tool];
const w1 = g3.made; for (let i = 0; i < 3; i++) { D.tool = null; frame(); W.heroMoves(W.heroBody(false), "walk1"); D.tool = "pick"; frame(); W.heroMoves(W.heroBody(false), "mine1"); }
out.work.push(g3.made - w1, W.heroBody(false).style.tool); D.tool = null; out.work.push(W.heroBody(false).style.tool || null);
// let go: a body nobody's been drawn with for a while is given back whole at the next frame, and made again when it's
// met again; not the look worn, nor the townsfolk while they're about
{ const foe = {}; W.bodyOf("folk:smith0", base, ["idle0"]); W.bodyOf("rig:old", base, ["idle0", "walk0"]); foe.bodyRef = W.bodyOf("rig:test2", Object.assign({}, base, { fine: 1 }), ["idle0"]);
  const has = () => ["folk:smith0", "rig:old", "rig:test2"].map(k => W.BODIES.has(k));
  W.near([1]); W.played(W.keep - 1); W.now(foe); W.put(); out.put = [has()]; const live = g3.live; W.played(W.keep + 1); W.put(); out.put.push(has(), g3.live === live); frame(); out.put.push(g3.live < live);
  const gone = W.bodyOf("rig:x", base, ["idle0"]); gone.gone = true; out.put.push(W.poseOf(gone, "idle0"), heroes() >= 1 && W.BODIES.has(W.key())); W.near(null); W.put(); out.put.push(has()); frame(); }
// 2D: the delver's pictures a pose a step, and any pose shown gets its own at once
E.mode = "flat"; frame(); hb = wear(look(7)); out.flat = [Object.keys(hb.spr)];
for (const p of ["roll", "hit", "cheer", "roar", "ride", "spin"]) W.poseOf(hb, p, false, true);
out.flat.push(["roll", "hit", "cheer", "roar", "ride", "spin"].every(p => hb.spr[p]));
""", b)
        self.assertEqual(out["plain"], [0, 0])                                 # nothing baked ahead
        self.assertEqual(out["moved"], [1, True, True])                        # one moved body, bound once
        self.assertEqual(out["kept"], [4, 5])                                  # four looks; the fifth's put by till the next frame
        self.assertEqual(out["after"], 4)
        self.assertEqual(out["back"], 0)                                       # going back binds nothing
        self.assertEqual(out["mantle"], [None, 0, 2, True, True])              # a pose and its flutter, as it's shown
        self.assertEqual(out["foe"], [1, 16, 2, 1, "fall1", True, 0, 0, False, True])
        self.assertEqual(out["work"], [2, "pick", 0, "pick", None])           # the work look bound once; to and fro binds nothing
        self.assertEqual(out["put"], [[True, True, True], [True, False, True], True, True, None, True, [False, False, True]])
        self.assertEqual(out["flat"], [[], True])                              # (2D too: nothing ahead, each pose as it's shown)
        self.assertNotIn("/0$|1$/.test(p) && FLATPOSE.has(p)", page)          # (2D once kept only a few poses' pictures)
        self.assertNotIn("bodyOf(key, st, HERO_POSES)", page)
        self.assertIn("bodies: () =>", page)                                   # #test: what's baked, for the bench
        for reader in ("b.h[pose]", "b.h[pose] || b.h.idle0", "hb.h[hp + sway]", "b.spr[pose] || b.spr.idle0"):
            self.assertNotIn(reader, page, reader)                             # every pose is read through poseOf

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_wyrds_work_shows_with_a_tool_in_hand(self):
        """Each job the delver works at (WORK, read from the page) has two poses and a tool: every pose one of POSES, with
        a mantle's sway and a 2D picture of its own, and every tool one buildTool makes. Every way into work (each job
        H.gather is given, each deed) is a job WORK knows, so what's in hand follows from what's being done: the pose
        and the tool both come from it, a deed (a creature bound, the anvil's hammer) before the work it interrupts,
        nothing in hand once fallen; a close look at a work pose (#test) shows its tool."""
        b = self.blocks("wyrd")
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        i, j = page.index("// which pose a body shows now"), page.index("function heroPose() {")
        b["work"] = {"text": page[i:j], "attrs": {}}
        b["flat"] = {"text": re.search(r"\nconst FLATPOSE = .*\n", page).group(0) + re.search(r"\nfunction flatPose\(p\) \{.*\n", page).group(0), "attrs": {}}
        out = self.node(r"""
const G = new Function("L3", "let H = {}, SHOW = null;\n" + B.models.text + B.poses.text + B.bodies.text + B.work.text + B.flat.text +
  "\nreturn { POSES, TOOLS, MSTREAM, FLATPOSE, DRESS, WORK, workTool, workPose, flatPose, build: buildBody, set: (h, s) => { H = h; SHOW = s; } };")(L3);
const jobs = Object.keys(G.WORK), bad = [];
for (const job of jobs) { const [p0, p1, tool] = G.WORK[job];
  for (const p of [p0, p1]) { if (!G.POSES[p]) bad.push(job + ": no pose " + p); if (G.MSTREAM[p] == null) bad.push(job + ": no sway for " + p);
    const fp = G.flatPose(p); if (!G.FLATPOSE.has(fp) || fp.replace(/\d$/, "") !== p.replace(/\d$/, "")) bad.push(job + ": 2D shows " + fp + " for " + p); }
  if (G.TOOLS.indexOf(tool) < 0) bad.push(job + ": no tool " + tool);
  G.set({ gather: { job, t: 0, dur: 1 } }, null); if (G.workTool() !== tool || G.workPose({ job, t: 0, dur: 1 }) !== p0 || G.workPose({ job, t: 0.9, dur: 1 }) !== p1) bad.push(job + ": not " + [p0, p1, tool]);
  const count = st => { const m = new L3.Mesh(2048); G.build(m, st, p0, 1); return m.n; };
  if (tool !== "hands" && !(count(Object.assign({}, G.DRESS.bare, { tool })) > count(Object.assign({}, G.DRESS.bare, { tool: "hands" })))) bad.push(job + ": " + tool + " not built"); }
G.set({ gather: { job: "ore", t: 0, dur: 1 }, deed: { job: "bind", t: 0, dur: 1 } }, null); out.deed = [G.workTool()];
G.set({ dead: true, gather: { job: "ore", t: 0, dur: 1 } }, null); out.deed.push(G.workTool());
G.set({}, null); out.deed.push(G.workTool());
out.show = [{ pose: "hew0" }, { pose: "smith1" }, { pose: "hew0", tool: null }, { pose: "idle0" }].map(o => { G.set({}, o); return G.workTool(); });
out.jobs = jobs; out.bad = bad;
""", b)
        self.assertEqual(out["bad"], [])
        self.assertEqual(sorted(out["jobs"]), ["bind", "feed", "forge", "herb", "home", "light", "loom", "ore", "send", "smelt", "tree", "weave"])
        self.assertEqual(out["deed"], ["hands", None, None])                   # a deed before the work; nothing in a fallen hand
        self.assertEqual(out["show"], ["hatchet", "hammer", None, None])
        # every way into work names a job WORK knows: the rock and the tree, a herb, a fire lit or fed, the furnace; a
        # creature bound or taking to you, the anvil's work
        gathers = set(re.findall(r'H\.gather = \{ job: (?:ore \? "ore" : "tree"|"(\w+)")', page))
        self.assertEqual(sorted(g for g in gathers if g), ["feed", "herb", "home", "light", "send", "smelt", "weave"])
        self.assertIn('H.gather = { job: ore ? "ore" : "tree"', page)
        deeds = re.findall(r'\bdeed\("(\w+)"', page)
        self.assertEqual(sorted(set(deeds)), ["bind", "forge", "loom"])
        self.assertEqual(len(deeds), 4)                                        # bound at a kinstone, taken to you, at the anvil, at the Loom
        for job in list(gathers) + deeds:
            self.assertIn(job or "ore", out["jobs"])
        self.assertIn("const g = workOf(); if (g) return workPose(g);", page)   # heroPose: the job's pose
        self.assertIn("const tool = workTool();", page)                       # heroBody: the job's tool, a look of its own
        self.assertIn("delverStyle(D, tool)", page)
        self.assertIn("tool: tool || null", page)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_every_skill_has_an_emblem_of_its_own_on_its_mantle(self):
        """Kharrow's six skills each have an emblem (Low3D's Emblem: one shape for a mesh, the HUD and a menu), no two
        alike, every piece inside the square and none bent inwards. A mantle built for a skill carries that emblem in
        every look; the HUD, a banner and a slot of the bag draw the same pieces."""
        b = self.blocks("wyrd")
        out = self.node(r"""
const a = B.bodies.attrs, f = new Function("L3", B.models.text + B.poses.text + B.bodies.text +
  "\nreturn { EMBLEMS, build: " + a.build + ", looks: [" + a.looks + "] };"), G = f(L3), E = G.EMBLEMS;
const all = e => Array.from(e.a).concat(Array.from(e.b));
out.keys = Object.keys(E); out.kind = out.keys.every(k => E[k] instanceof L3.Emblem);
out.unique = new Set(out.keys.map(k => all(E[k]).map(v => Math.round(v * 100)).join(","))).size;
out.inside = out.keys.every(k => all(E[k]).every(v => v >= -1.001 && v <= 1.001));
out.fills = out.keys.map(k => { let x0 = 9, x1 = -9, y0 = 9, y1 = -9; const q = all(E[k]); for (let i = 0; i < q.length; i += 2) { x0 = Math.min(x0, q[i]); x1 = Math.max(x1, q[i]); y0 = Math.min(y0, q[i + 1]); y1 = Math.max(y1, q[i + 1]); } return Math.min(x1 - x0, y1 - y0) > 1.3; });
const three = (q, o) => q[o + 6] === q[o + 4] && q[o + 7] === q[o + 5];
const oneWay = q => { for (let o = 0; o < q.length; o += 8) { const n = three(q, o) ? 3 : 4; let pos = 0, neg = 0;
  for (let i = 0; i < n; i++) { const A = o + i * 2, Bb = o + ((i + 1) % n) * 2, C = o + ((i + 2) % n) * 2, z = (q[Bb] - q[A]) * (q[C + 1] - q[Bb + 1]) - (q[Bb + 1] - q[A + 1]) * (q[C] - q[Bb]); if (z > 1e-6) pos++; else if (z < -1e-6) neg++; }
  if (pos && neg) return false; } return true; };
out.oneWay = out.keys.every(k => oneWay(E[k].a) && oneWay(E[k].b));
const pieces = e => (e.a.length + e.b.length) / 8, tris = e => { let n = 0; for (const q of [e.a, e.b]) for (let o = 0; o < q.length; o += 8) n += three(q, o) ? 1 : 2; return n; };
// on the mantle: so many more triangles with it than without, in each look (a shard's is read from both sides)
const base = G.looks[0][Object.keys(G.looks[0])[0]];
const count = (look, mark, pose) => { const m = new L3.Mesh(4096); G.build(m, Object.assign({}, base, { mantle: { look, col: 0x39ff88, mark } }), pose, 1); return m.n / 3; };
out.sewn = ["signal", "shard", "pyre"].map(look => out.keys.map(k => (count(look, k, "idle0") - count(look, null, "idle0")) / tris(E[k])));
out.running = out.keys.map(k => (count("signal", k, "walk1") - count("signal", null, "walk1")) / tris(E[k]));
// on the HUD: a piece a quad, round the point it's drawn at; in a banner; as a picture in a slot of the bag
const ui = new L3.UI(); ui.begin(320, 180);
out.hud = out.keys.map(k => { const n0 = ui.n; E[k].draw(ui, 100, 60, 10, 0xff0000, 1); let ok = true; for (let i = n0; i < ui.n; i++) for (let j = 0; j < 8; j += 2) { const x = ui.q[i * 16 + j], y = ui.q[i * 16 + j + 1]; if (x < 89.9 || x > 110.1 || y < 49.9 || y > 70.1) ok = false; } return ok && ui.n - n0 === pieces(E[k]); });
const lines = em => { const bn = new L3.Banners(); bn.push({ title: "Mining 75", text: "mastered", col: 0x4ae8ff, emblem: em }); bn.step(1); ui.begin(960, 540); bn.draw(ui, 960, 540, 2); return ui.n; };
out.banner = lines(E.mine) - lines(null) === pieces(E.mine);
const svg = E.fire.svg(0xff2e88); out.svg = [svg.startsWith('<svg class="emblem"'), (svg.match(/<path /g) || []).length, svg.includes("#ff2e88"), !/NaN|undefined/.test(svg)];
const slot = new L3.Slots({ show: () => ({ title: "A mantle", kind: "mantle", col: 0xb06cff, emblem: E.summon }) }).cell({}, 0, null);
out.slot = slot.includes('<svg class="emblem"') && slot.includes("#b06cff");
""", b)
        self.assertEqual(out["keys"], ["mine", "smith", "wood", "fire", "weave", "summon"])
        self.assertTrue(out["kind"] and out["inside"] and out["oneWay"])
        self.assertEqual(out["unique"], 6)                                     # no two alike
        self.assertEqual(out["fills"], [True] * 6)                             # each fills its square: it reads small
        self.assertEqual(out["sewn"], [[1] * 6, [2] * 6, [1] * 6])             # signal, shard (both sides), pyre
        self.assertEqual(out["running"], [1] * 6)
        self.assertEqual(out["hud"], [True] * 6)
        self.assertTrue(out["banner"] and out["slot"])
        self.assertEqual(out["svg"], [True, 2, True, True])
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("mark: g.mantle.m", page)                               # the mantle worn is built with its skill's emblem
        self.assertIn("emblem: EMBLEMS[k]", page)                             # …and the level-75 banner shows it
        self.assertIn('${EMBLEMS[k].svg(sk.col)}</span><span class="cap"><b>${L}</b>', page)                   # …and each line of the Skills screen

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_ball_is_round_and_faces_out(self):
        """Mesh.ball: so many triangles as the guide says for n sides, built through the part's frame as it stands (turned,
        leaning, sized unevenly, even mirrored): each corner's facing is the ellipsoid's own there, unit length and out
        from the middle, each face wound to face out; flat, each face as tri() lights it; jit, glow and alpha as tri()."""
        out = self.node(r"""
const count = n => { const m = new L3.Mesh(64); m.ball(0, 0, 0, 1, 1, 1, 0xffffff, n, true); return m.n / 3; };
out.counts = [4, 5, 6, 7, 8].map(count); out.plain = count();
const inv = K => { const [a, b, c, d, e, f, g, h, i] = K, A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, det = a * A + b * B + c * C;
  return [A / det, (c * h - b * i) / det, (b * f - c * e) / det, B / det, (a * i - c * g) / det, (c * d - a * f) / det, C / det, (b * g - a * h) / det, (a * e - b * d) / det]; };
const mv = (M, x, y, z) => [M[0] * x + M[1] * y + M[2] * z, M[3] * x + M[4] * y + M[5] * z, M[6] * x + M[7] * y + M[8] * z];
out.frames = [];
for (const [sx, smooth] of [[0.8, true], [-0.8, true], [0.8, false], [-0.8, false]]) {
  const m = new L3.Mesh(64); m.at(0.3, 1.1, -0.4, 0.7, sx, 1.3, 0.6, 0.4, -0.25);
  const c = [0.05, -0.1, 0.2], r = [0.12, 0.2, 0.09]; m.ball(c[0], c[1], c[2], r[0], r[1], r[2], 0x808080, 7, smooth);
  const t = m.t, o = [t[0] * c[0] + t[3] * c[1] + t[6] * c[2] + t[9], t[1] * c[0] + t[4] * c[1] + t[7] * c[2] + t[10], t[2] * c[0] + t[5] * c[1] + t[8] * c[2] + t[11]];
  // K: the unit ball to the world (rows), Ki its inverse; a corner's s = Ki (p - o), its facing Ki^T s
  const K = [t[0] * r[0], t[3] * r[1], t[6] * r[2], t[1] * r[0], t[4] * r[1], t[7] * r[2], t[2] * r[0], t[5] * r[1], t[8] * r[2]], Ki = inv(K), KiT = [Ki[0], Ki[3], Ki[6], Ki[1], Ki[4], Ki[7], Ki[2], Ki[5], Ki[8]];
  let unit = 0, off = 0, inward = 0, wound = 0, onBall = 0;
  for (let v = 0; v < m.n; v++) {
    const p = [m.f[v * 5] - o[0], m.f[v * 5 + 1] - o[1], m.f[v * 5 + 2] - o[2]], q = [m.i8[v * 20 + 12] / 127, m.i8[v * 20 + 13] / 127, m.i8[v * 20 + 14] / 127];
    const s = mv(Ki, p[0], p[1], p[2]); onBall = Math.max(onBall, Math.abs(Math.hypot(s[0], s[1], s[2]) - 1));
    unit = Math.max(unit, Math.abs(Math.hypot(q[0], q[1], q[2]) - 1));
    if (q[0] * p[0] + q[1] * p[1] + q[2] * p[2] <= 0) inward++;
    if (smooth) { const e = mv(KiT, s[0], s[1], s[2]), l = Math.hypot(e[0], e[1], e[2]); off = Math.max(off, Math.hypot(q[0] - e[0] / l, q[1] - e[1] / l, q[2] - e[2] / l)); }
  }
  for (let v = 0; v < m.n; v += 3) {
    const P = k => [m.f[(v + k) * 5], m.f[(v + k) * 5 + 1], m.f[(v + k) * 5 + 2]], A = P(0), B = P(1), C = P(2);
    const u = [B[0] - A[0], B[1] - A[1], B[2] - A[2]], w = [C[0] - A[0], C[1] - A[1], C[2] - A[2]], n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    if (n[0] * (A[0] + B[0] + C[0] - 3 * o[0]) + n[1] * (A[1] + B[1] + C[1] - 3 * o[1]) + n[2] * (A[2] + B[2] + C[2] - 3 * o[2]) <= 0) wound++;
    if (!smooth) { const l = Math.hypot(n[0], n[1], n[2]); for (let k = 0; k < 3; k++) off = Math.max(off, Math.hypot(m.i8[(v + k) * 20 + 12] / 127 - n[0] / l, m.i8[(v + k) * 20 + 13] / 127 - n[1] / l, m.i8[(v + k) * 20 + 14] / 127 - n[2] / l)); }
  }
  out.frames.push({ tris: m.n / 3, unit, off, inward, wound, onBall });
}
const g = new L3.Mesh(64); g.glow = 90; g.alpha = 200; g.ball(0, 0, 0, 1, 1, 1, 0x806040, 6, true);
const bytes = []; for (let v = 0; v < g.n; v++) bytes.push(g.u8[v * 20 + 15] + "/" + g.u8[v * 20 + 19] + "/" + g.u8[v * 20 + 16]);
out.glow = Array.from(new Set(bytes));
const j = new L3.Mesh(64); j.jit = 0.2; j.ball(0, 0, 0, 1, 1, 1, 0x806040, 6, false);
const reds = new Set(); for (let v = 0; v < j.n; v += 3) { reds.add(j.u8[v * 20 + 16]); if (j.u8[v * 20 + 16] !== j.u8[(v + 2) * 20 + 16]) reds.add(-1); }
out.jit = [reds.size > 4, !reds.has(-1)];
""")
        self.assertEqual(out["counts"], [16, 20, 24, 28, 48])                # 2n(bands - 1), bands n/2 and 3 at the least
        self.assertEqual(out["plain"], 24)                                    # no n: 6
        for f in out["frames"]:
            self.assertEqual(f["tris"], 28)
            self.assertLess(f["onBall"], 1e-4)                                # every corner on the ball as the frame has it
            self.assertLess(f["unit"], 0.02)                                  # unit length (to a byte)
            self.assertLess(f["off"], 0.03)                                   # the ellipsoid's own facing (flat: the face's)
            self.assertEqual(f["inward"], 0)
            self.assertEqual(f["wound"], 0)                                   # mirrored too: no face turned in
        self.assertEqual(out["glow"], ["90/200/128"])
        self.assertEqual(out["jit"], [True, True])                            # each face its own shade, one shade a face

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_hands_and_faces_on_a_body_built_once(self):
        """Kit.hand and Kit.face build where the rig's frame stands and never move it: a body with them, built once
        (Rig.bind) and moved to a pose, stands where the body baked in that pose stands, for every way they're asked
        for, turned hard and at another size and bulk. Their triangles are as the guide gives them."""
        out = self.node(r"""
const K = L3.Kit, tris = f => { const m = new L3.Mesh(64); f(m); return m.n / 3; };
out.hand = [{}, { grip: 1 }, { cuff: 0x555555 }, { grip: 1, cuff: 0x555555, side: -1 }, { wide: 1.4, flat: 1 }].map(o => tris(m => K.hand(m, 1, 0xc08868, o)));
out.face = [{}, { glow: 0xff3a3a }, { glow: 0xff3a3a, brow: 0x222222 }, { beard: 0x5a3a22 }, { beard: 0x5a3a22, tache: false }, { tache: 0x5a3a22 },
  { mouth: 0x802a2a }, { beard: 0x5a3a22, mouth: 0x802a2a }].map(o => tris(m => K.face(m, o)));
const g = new L3.Mesh(64); g.glow = 30; K.face(g, { glow: 0xff3a3a }); out.glowKept = g.glow;
const hands = [{}, { grip: 1 }, { cuff: 0x4a4a52 }, { grip: 1, cuff: 0x4a4a52, side: -1, wide: 1.3 }, { flat: 1 }];
const faces = [{}, { glow: 0xff6a3a }, { glow: 0xff6a3a, brow: 0x2a2020 }, { beard: 0x6a4a2a, mouth: 0x7a2a2a }, { beard: 0x6a4a2a, tache: false, eyes: 0x2a4a8a }, { tache: 0x3a2a20, skin: 0xb07850, r: 0.11, d: 1.1 }];
const rig = new L3.Rig(), size = 1.3, bulk = 1.4;
const POSES = [{}, { head: [0.5, 0.3, 0.8], chest: [0.3, 0.2, -0.4], lean: 0.3, y: -0.1 },
  { armR: [1.4, 0.5, -0.6], foreR: [1.2, 0, 0.4], handR: [0.4, 0.6, 1], armL: [-0.8, 0.3, 0.5], foreL: [0.9, 0.2, 0], handL: [1, -0.5, 0.3] },
  { head: [-0.4, -0.5, -1.1], armR: [-1, -0.4, 1.2], handR: [-0.9, 0.3, -0.7], armL: [2.4, -0.2, 0], handL: [-0.3, 1.1, -0.6] }];
let far = 0, turned = 0, checked = 0, counts = [], reach = 0;
for (let k = 0; k < Math.max(hands.length, faces.length); k++) {
  const h = hands[k % hands.length], fo = faces[k % faces.length];
  const build = m => {
    rig.at(m, "head"); m.ball(0, 0.13, 0, 0.12, 0.14, 0.12, 0xc89a78, 7, true);
    const f0 = m.n; rig.attach(m, "head", 0, 0.13, 0.01, 0.15, -0.1, 0.05, 1.05); K.face(m, Object.assign({ r: 0.12 }, fo)); m.parts = [[f0, m.n, "head", 0.4]];
    const n0 = m.n; rig.at(m, "handR"); K.hand(m, 1, 0xc89a78, h); m.parts.push([n0, m.n, "handR", 0.2]);
    rig.attach(m, "handL", 0.01, 0.02, 0, 0.3, -0.2, 0.1, 0.9); K.hand(m, 0.9, 0x8a6a4a, Object.assign({}, h, { side: -(h.side || 1) })); m.parts.push([m.parts[1][1], m.n, "handL", 0.2]);
    m.at(0, 0, 0);
  };
  const skin = rig.bind(m => { rig.pose(POSES[1], size, bulk); build(m); });
  for (let p = 0; p < POSES.length; p++) {
    rig.pose(POSES[p], size, bulk); const baked = new L3.Mesh(256); build(baked); skin.pose(); checked++;
    for (const [a, b, j, most] of baked.parts) { const w = rig.where(j, [0, 0, 0]); for (let v = a; v < b; v++) reach = Math.max(reach, Math.hypot(baked.f[v * 5] - w[0], baked.f[v * 5 + 1] - w[1], baked.f[v * 5 + 2] - w[2]) / size / most); }
    if (baked.n !== skin.n) { counts.push(k + "/" + p + ": " + baked.n + " " + skin.n); continue; }
    for (let v = 0; v < baked.n; v++) { for (let i = 0; i < 3; i++) far = Math.max(far, Math.abs(baked.f[v * 5 + i] - skin.mesh.f[v * 5 + i]));
      for (let i = 12; i < 15; i++) turned = Math.max(turned, Math.abs(baked.i8[v * 20 + i] - skin.mesh.i8[v * 20 + i])); }
  }
}
out.far = far; out.turned = turned; out.checked = checked; out.counts = counts; out.reach = reach;
""")
        self.assertEqual(out["hand"], [36, 36, 46, 46, 36])                  # a mitten 20 and a thumb 16, a cuff 10: open or gripping alike
        self.assertEqual(out["face"], [19, 7, 15, 27, 23, 23, 21, 29])       # eyes 8 (glowing 4), brows 8, nose 3; mouth 2, moustache 4, beard 4
        self.assertEqual(out["glowKept"], 30)                                 # the mesh's glow as it was after glowing eyes
        self.assertEqual(out["counts"], [])
        self.assertEqual(out["checked"], 24)
        self.assertLess(out["reach"], 1)                                      # each hand by its wrist and the face on its head, in every pose
        self.assertLess(out["far"], 1e-3)
        self.assertLessEqual(out["turned"], 2)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_slots_with_pips_and_without(self):
        """A slot of Slots with no pips is the markup it always was, byte for byte; with pips, small dots in its corner,
        placed and sized in their own style (no page CSS needed), a ring for a hollow one, and nothing from the data but
        a colour gets into the style."""
        out = self.node(r"""
const S = show => new L3.Slots({ show, act: "bag" });
out.plain = [S(() => ({ title: "Ash <blade>", kind: "sword", col: 0xb06cff, mark: "+2" })).cell({}, 3, null),
  S(() => ({ title: "A ring" })).cell({}, 0, ["ring", "Ring"]), S(() => ({ title: "x", pips: [] })).cell({}, 0, null),
  S(() => ({ title: "Ash" })).cell(null, 1, ["helm", "Helm"])];
out.pips = S(() => ({ title: "Ash", col: 0x4ae8ff, pips: [0xff2e88, { col: 0x39ff88, hollow: true }, "red", "red;background:url(x)", { col: '"><script>' }, null] })).cell({}, 1, null);
out.bare = S(() => ({ title: "Ash", pips: [0xff2e88] })).cell({}, 1, null);
""")
        self.assertEqual(out["plain"], [
            '<div class="slot item" data-do="bag" data-i="3" style="color:#b06cff"><span class="k">sword</span>Ash &lt;blade&gt;<span class="up">+2</span></div>',
            '<div class="slot worn-ring"><span class="k"></span>A ring</div>',
            '<div class="slot item" data-do="bag" data-i="0"><span class="k"></span>x</div>',
            '<div class="slot empty worn-helm"><span class="k">Helm</span></div>'])
        p = out["pips"]
        self.assertTrue(p.startswith('<div class="slot item" data-do="bag" data-i="1" style="color:#4ae8ff;position:relative"><span class="k"></span>Ash<span class="pips" style="position:absolute;'))
        dots = re.findall(r'<i style="([^"]*)"></i>', p)
        self.assertEqual(len(dots), 6)
        self.assertTrue(dots[0].endswith("background:#ff2e88"))
        self.assertTrue(dots[1].endswith("border:.14em solid #39ff88"))       # hollow: a ring, as an empty setting
        self.assertTrue(dots[2].endswith("background:red"))
        self.assertEqual([d.split(";")[-1] for d in dots[3:]], ["background:currentColor"] * 3)   # anything else: the slot's own
        for bad in ("url(", "script", "&quot;"):
            self.assertNotIn(bad, p)
        self.assertIn('style="position:relative"', out["bare"])
        self.assertTrue(p.endswith("</span></div>"))

    def test_only_lights_glow(self):
        """Where a game asks for a glow round its lights (GL.bloom), what's merely lit is held under where the glow
        begins (GL.hold): sunlit skin, pale stone and leaves stay out of it. Kharrow asks for both together."""
        with open(os.path.join(BOX, "games", "low3d.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("vCol = mix(min(lit, vec3(uCap)), c, max(uTint.a, aNor.w));", js)             # things that move
        self.assertIn("vCol = mix(min(aCol.rgb * uShine, vec3(uCap)), aCol.rgb, aNor.w);", js)      # the still world
        self.assertIn("if (u.uCap) gl.uniform1f(u.uCap, this.held || 8);", js)                      # not held unless asked: as it was
        self.assertRegex(js, r"\n  hold\(k\) \{")
        with open(os.path.join(BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            page = f.read()
        m = re.search(r"const BLOOM = \{ hold: ([\d.]+), from: ([\d.]+), to: ([\d.]+),", page)
        self.assertTrue(m)
        hold, start, full = (float(x) for x in m.groups())
        self.assertLessEqual(hold, start)
        self.assertLess(start, full)
        self.assertLess(page.index("g3.hold(glowOn ? BLOOM.hold : 0);"), page.index("if (glowOn) g3.bloom(BLOOM);"))

    def test_the_maker_is_offline_and_not_on_home(self):
        """The maker's page (games/maker/): for a computer with a mouse, not a game on Home; it reads the games' own
        pages beside it and nothing from anywhere else."""
        with open(os.path.join(BOX, "games", "maker", "index.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertNotIn("maker", [g["id"] for g in CATALOG["games"]])
        self.assertIn('src="../low3d.js"', page)
        self.assertNotRegex(page, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
        for online in ("XMLHttpRequest", "WebSocket", "@import", "<link"):
            self.assertNotIn(online, page)
        self.assertEqual(sorted(re.findall(r'fetch\("([^"]+)"', page)), ["../", "../games.json"])     # the list, and a game's page beside it
        self.assertIn('fetch("../" + encodeURIComponent(id) + "/index.html")', page)
        self.assertIn(MAKER_MARK.pattern.replace("(.*?)", "([\\s\\S]*?)").replace("/", "\\/"), page)   # the same marks the tests read


class Agent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.bin = os.path.join(cls.dir, "bin")
        os.makedirs(cls.bin)
        cls.played = os.path.join(cls.dir, "played")
        helper = os.path.join(cls.dir, "helper")                     # apt, standing in: "installs" a game's program
        script(helper, 'set -e\nprog=$(python3 -c "import json,sys; print(next(g for g in json.load(open(\'%s\'))[\'native\'] '
                       'if g[\'id\']==sys.argv[1])[\'run\'][0])" "$2")\n'
                       'if [ "$1" = install ]; then printf \'#!/bin/sh\\necho "$@" > %s\\ntrap "exit 0" TERM\\nwhile :; do sleep 0.1; done\\n\' '
                       '> "%s/$prog"; chmod +x "%s/$prog"; else rm -f "%s/$prog"; fi\n'
                       % (os.path.join(BOX, "games", "games.json"), cls.played, cls.bin, cls.bin, cls.bin))
        os.environ.update(SOFA_BOX_GAMES_BIN=cls.bin, SOFA_BOX_GAMES_HELPER=helper, SOFA_BOX_GAME_FILE=os.path.join(cls.dir, "game.json"),
                          SOFA_BOX_GAME_DATA=os.path.join(cls.dir, "data"), XDG_CONFIG_HOME=os.path.join(cls.dir, "config"))
        cls.agent = load("sofa-box-agent", "sofa_box_agent_games")
        cls.toasts = []
        cls.agent.toast = cls.toasts.append
        cls.agent.go = lambda where: None

    @classmethod
    def tearDownClass(cls):
        cls.agent.games.stop("tests")
        for k in ("SOFA_BOX_GAMES_BIN", "SOFA_BOX_GAMES_HELPER", "SOFA_BOX_GAME_FILE", "SOFA_BOX_GAME_DATA", "XDG_CONFIG_HOME"):
            os.environ.pop(k, None)
        shutil.rmtree(cls.dir, ignore_errors=True)

    def wait_job(self):
        for _ in range(100):
            job = self.agent.games.listing()["job"]
            if job and job["state"] != "working":
                return job
            time.sleep(0.05)
        self.fail("the install didn't finish")

    def wait(self, check):
        for _ in range(100):
            if check():
                return True
            time.sleep(0.05)
        return False

    def test_install_play_and_leave(self):
        games = self.agent.games
        listing = games.listing()
        self.assertEqual(len(listing["native"]), len(CATALOG["native"]))
        self.assertFalse(any(g["installed"] for g in listing["native"]))
        with self.assertRaises(ValueError):
            games.change("nethack; rm -rf /", "install")
        with self.assertRaises(ValueError):
            games.play("supertux")                                    # not on the box yet

        games.change("supertux", "install")
        self.assertEqual(self.wait_job()["state"], "done")
        self.assertIn("SuperTux is ready: it's in Games.", self.toasts)
        self.assertTrue(next(g for g in games.listing()["native"] if g["id"] == "supertux")["installed"])

        os.remove(self.played) if os.path.exists(self.played) else None   # (an earlier game's, if it got to say)
        games.play("supertux")                                        # the game reads the controller itself
        self.assertTrue(self.wait(lambda: os.path.exists(self.played)))
        with open(self.played) as f:
            self.assertEqual(f.read().strip(), "--fullscreen")
        with open(os.environ["SOFA_BOX_GAME_FILE"]) as f:
            self.assertEqual(json.load(f), {"id": "supertux", "controls": None})
        self.assertEqual(games.listing()["playing"], "supertux")
        self.agent.go_home()                                          # Home held: the game ends
        self.assertTrue(self.wait(lambda: games.playing is None))
        self.assertTrue(self.wait(lambda: not os.path.exists(os.environ["SOFA_BOX_GAME_FILE"])))

        games.change("supertux", "remove")
        self.assertEqual(self.wait_job()["state"], "done")
        self.assertFalse(next(g for g in games.listing()["native"] if g["id"] == "supertux")["installed"])

    def test_luanti_starts_in_its_world_with_the_box_working_the_controller(self):
        games = self.agent.games
        games.change("luanti", "install")
        self.assertEqual(self.wait_job()["state"], "done")
        os.remove(self.played) if os.path.exists(self.played) else None
        games.play("luanti")
        self.assertTrue(self.wait(lambda: os.path.exists(self.played)))
        with open(self.played) as f:
            args = f.read().split()
        self.assertIn("--go", args)
        world = os.path.join(os.environ["SOFA_BOX_GAME_DATA"], "luanti", "worlds", "Sofa")   # (split at the space)
        self.assertTrue(args[args.index("--world") + 1].startswith(world))
        with open(os.path.join(os.environ["SOFA_BOX_GAME_DATA"], "luanti", "worlds", "Sofa Box", "world.mt")) as f:
            self.assertIn("gameid = minetest", f.read())
        with open(os.environ["SOFA_BOX_GAME_FILE"]) as f:
            self.assertEqual(json.load(f)["controls"], CONTROLS["luanti"])
        games.stop("tests")
        self.assertTrue(self.wait(lambda: games.playing is None))

    def test_a_blank_world_is_mended(self):
        """A crash had left Sofa Craft's world without its game ("Game [] could not be found" at every start after)."""
        games = self.agent.games
        games.change("luanti", "install")
        self.assertEqual(self.wait_job()["state"], "done")
        mt = os.path.join(os.environ["SOFA_BOX_GAME_DATA"], "luanti", "worlds", "Sofa Box", "world.mt")
        os.makedirs(os.path.dirname(mt), exist_ok=True)
        with open(mt, "w") as f:
            f.write("gameid = \nbackend = leveldb\nworld_name = Mine\n")
        games.play("luanti")
        games.stop("tests")
        self.assertTrue(self.wait(lambda: games.playing is None))
        with open(mt) as f:
            text = f.read()
        self.assertIn("gameid = minetest", text)
        self.assertIn("backend = leveldb", text)                          # (its storage stays what it is)
        self.assertIn("world_name = Mine", text)
        self.assertIn("mod_storage_backend = sqlite3", text)
        with open(os.path.join(os.environ["SOFA_BOX_GAME_DATA"], "last-game.log")) as f:
            self.assertIn(", Sofa Craft", f.read())                       # each start marked in the games' log
        games.change("luanti", "remove")
        self.assertEqual(self.wait_job()["state"], "done")

    def test_the_shooters_full_screen_at_the_boards_size(self):
        """AssaultCube and Sauerbraten start through XWayland (its mouse turns them without end), full screen at a
        size the board holds (1024×576 and 1280×720 on a Pi 3, the TV scaling it up; 1080p on a Pi 5), the stick
        turning as fast at any size. Sauerbraten's look for the board is set once, its other settings the player's."""
        games, real, home = self.agent.games, self.agent.board, os.environ.get("HOME")
        os.environ["HOME"] = os.path.join(self.dir, "home")
        os.makedirs(os.environ["HOME"], exist_ok=True)
        data = os.path.join(self.dir, "lib", "games", "assaultcube", "packages")

        def play(gid, gen):
            self.agent.board = lambda: dict(real(), gen=gen, tv_height=1080)
            prog = os.path.join(self.bin, gid)                      # (says what it was started with)
            script(prog, 'echo "$SDL_VIDEODRIVER $@" > %s\ntrap "exit 0" TERM\nwhile :; do sleep 0.1; done\n' % self.played)
            os.remove(self.played) if os.path.exists(self.played) else None
            games.play(gid)
            self.assertTrue(self.wait(lambda: os.path.exists(self.played)))
            with open(self.played) as f:
                said = f.read().split()
            with open(os.environ["SOFA_BOX_GAME_FILE"]) as f:
                speed = json.load(f)["controls"]["mouse_speed"]
            games.stop("tests")
            self.assertTrue(self.wait(lambda: games.playing is None))
            return said, speed

        try:
            games.change("sauerbraten", "install")
            self.assertEqual(self.wait_job()["state"], "done")
            sauer = os.path.join(os.environ["HOME"], ".sauerbraten")
            os.makedirs(sauer)
            with open(os.path.join(sauer, "autoexec.cfg"), "w") as f:
                f.write("bind F9 screenshot\n")                       # (the player's own: kept)
            self.assertEqual(play("sauerbraten", 3), (["x11", "-t1", "-w1024", "-h576"], 3750))
            with open(os.path.join(sauer, "sofa-box.cfg")) as f:
                cfg = f.read()
            self.assertIn("if (=s (getalias sofabox_look) light) [] [", cfg)
            self.assertIn("texreduce 1;", cfg)
            self.assertIn("bind MOUSE2 [zoom 1; onrelease [zoom -1]]", cfg)
            self.assertEqual(cfg.count("["), cfg.count("]"))
            self.assertEqual(play("sauerbraten", 5), (["x11", "-t1", "-w1920", "-h1080"], 2000))
            with open(os.path.join(sauer, "sofa-box.cfg")) as f:
                self.assertIn("(getalias sofabox_look) full) [] [\n  texreduce 0;", f.read())
            with open(os.path.join(sauer, "autoexec.cfg")) as f:
                self.assertEqual(f.read(), "exec sofa-box.cfg\nbind F9 screenshot\n")

            games.change("assaultcube", "install")                   # its maps didn't come: not a game yet
            self.assertEqual(self.wait_job()["state"], "failed")
            self.assertFalse(next(g for g in games.listing()["native"] if g["id"] == "assaultcube")["installed"])
            os.makedirs(data)
            self.assertTrue(next(g for g in games.listing()["native"] if g["id"] == "assaultcube")["installed"])
            init = os.path.join(os.environ["HOME"], ".assaultcube", "config", "init.cfg")
            os.makedirs(os.path.dirname(init))
            with open(init, "w") as f:
                f.write("// automatically written on exit, DO NOT MODIFY\nfullscreen 1\nfullscreendesktop 1\nscr_w 1920\naudio 1\n")
            self.assertEqual(play("assaultcube", 3), (["x11", "-t1", "-w1280", "-h720"], 3000))
            with open(init) as f:
                self.assertEqual(f.read(), "// automatically written on exit, DO NOT MODIFY\nfullscreen 1\nfullscreendesktop 0\n"
                                           "scr_w 1920\naudio 1\n")
            self.assertEqual(play("assaultcube", 5), (["x11", "-t1"], 2000))   # the TV's own size
            with open(init) as f:
                self.assertIn("\nfullscreendesktop 1\n", f.read())
        finally:
            self.agent.board = real
            os.environ["HOME"] = home
            for gid in ("sauerbraten", "assaultcube"):
                games.change(gid, "remove")
                self.wait_job()
            shutil.rmtree(os.path.join(self.dir, "lib"), ignore_errors=True)

    def test_room_and_board(self):
        games = self.agent.games
        real = self.agent.board
        self.agent.board = lambda: dict(real(), gen=3)
        try:
            kart = next(g for g in games.listing()["native"] if g["id"] == "supertuxkart")
            self.assertFalse(kart["fits"])
            with self.assertRaises(ValueError) as e:
                games.change("supertuxkart", "install")
            self.assertIn("Raspberry Pi 4", str(e.exception))
        finally:
            self.agent.board = real

    def test_controllers_heard(self):
        games = self.agent.games
        self.assertEqual(games.heard_pads([{"name": "Xbox Wireless Controller", "kind": "xbox"}]), {"Xbox Wireless Controller"})
        self.assertEqual(games.heard_pads([{"name": "Xbox Wireless Controller", "kind": "xbox"}]), set())   # (said once)
        self.assertEqual(games.listing()["pads"], [{"name": "Xbox Wireless Controller", "kind": "xbox"}])
        games.heard_pads([{"name": "x", "kind": "<script>"}])
        self.assertEqual(games.listing()["pads"][0]["kind"], "generic")

    def test_sleep_and_wake(self):
        """The phone's power button: the box rests on its screensaver; Home (any remote's) wakes it."""
        went, real = [], self.agent.go
        self.agent.go = went.append
        try:
            self.agent.box_sleep()
            self.assertTrue(self.agent.asleep["on"])
            self.assertEqual(went[-1], "#/sleep")
            self.assertTrue(self.agent.go_home())                     # Home while asleep: awake, on Home
            self.assertFalse(self.agent.asleep["on"])
            self.assertEqual(went[-1], "#/")
            self.assertFalse(self.agent.box_wake())                   # (awake already: nothing)
        finally:
            self.agent.go = real

    def test_why_an_install_failed(self):
        self.assertIn("internet", self.agent._apt_why("Err:1 http://deb.debian.org trixie InRelease\n  Temporary failure resolving 'deb.debian.org'"))
        self.assertIn("room", self.agent._apt_why("E: You don't have enough free space in /var/cache/apt/archives/. No space left"))
        self.assertEqual(self.agent._apt_why("E: Unable to locate package flare-game"), "Unable to locate package flare-game")
        self.assertIn("internet", self.agent._apt_why("Downloading game data…\nwget: unable to resolve host address 'github.com'\n"
                                                      "E: Sub-process /usr/bin/dpkg returned an error code (1)"))
        self.assertIn("didn't check out", self.agent._apt_why("Hash mismatch AssaultCube_v1.3.0.2.tar.bz2: expected 9b31…\n"
                                                              "E: Sub-process /usr/bin/dpkg returned an error code (1)"))


class RootHelper(unittest.TestCase):
    """`sofa-box games install <id>`: only the packages the box's own list names, whatever it's asked."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(BOX, "sofa-box")) as f:
            body = f.read().replace("LIB=/usr/local/lib/sofa-box", "LIB=%s" % BOX, 1)
        self.helper = os.path.join(self.dir, "sofa-box")
        with open(self.helper, "w") as f:
            f.write(body)
        os.makedirs(os.path.join(self.dir, "bin"))
        self.log = os.path.join(self.dir, "apt.log")
        script(os.path.join(self.dir, "bin", "apt-get"), 'echo "$@" >> %s\n' % self.log)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_helper(self, *args):
        env = dict(os.environ, PATH=os.path.join(self.dir, "bin") + os.pathsep + os.environ["PATH"])
        return subprocess.run(["sh", self.helper, "games"] + list(args), env=env, capture_output=True, text=True, timeout=30)

    def apt(self):
        try:
            with open(self.log) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def test_its_packages_only(self):
        self.assertEqual(self.run_helper("install", "openttd").returncode, 0)
        self.assertIn("install -y --no-install-recommends openttd openttd-opengfx openttd-opensfx openttd-openmsx", self.apt())
        self.assertEqual(self.run_helper("install", "sauerbraten").returncode, 0)     # (its downloaded 1 GB not kept)
        self.assertIn("-o APT::Keep-Downloaded-Packages=false install -y --no-install-recommends sauerbraten\n", self.apt())
        self.assertEqual(self.run_helper("remove", "openttd").returncode, 0)
        self.assertIn("remove -y --autoremove openttd openttd-opengfx", self.apt())
        before = self.apt()
        for bad in (("install", "supertux; touch /tmp/x"), ("install", "../../etc"), ("install", ""), ("purge", "openttd")):
            self.assertNotEqual(self.run_helper(*bad).returncode, 0, bad)
        self.assertEqual(self.apt(), before)                         # apt never asked


class GameMode(unittest.TestCase):
    """A controller in a game, the same on every controller."""
    RANGES = {0: (-32768, 32767), 1: (-32768, 32767), 3: (-32768, 32767), 4: (-32768, 32767), 2: (0, 255), 5: (0, 255)}

    def test_buttons_by_their_places(self):
        xbox = pads.GameMap(CONTROLS["luanti"], "Xbox Wireless Controller", self.RANGES)
        ps = pads.GameMap(CONTROLS["luanti"], "DualSense Wireless Controller", self.RANGES)
        self.assertEqual(xbox.feed(1, 304, 1), [("key", "KEY_SPACE", 1)])          # A: jump
        self.assertEqual(xbox.feed(1, 304, 2), [])                                 # (held)
        self.assertEqual(xbox.feed(1, 304, 0), [("key", "KEY_SPACE", 0)])
        self.assertEqual(xbox.feed(1, 307, 1), [("key", "KEY_Q", 1)])              # Xbox's X, on the left
        self.assertEqual(ps.feed(1, 308, 1), [("key", "KEY_Q", 1)])                # PlayStation's □, on the left
        self.assertEqual(ps.feed(1, 307, 1), [("key", "KEY_I", 1)])                # △, on top
        self.assertEqual(xbox.feed(3, 5, 250), [("btn", "BTN_LEFT", 1)])           # RT: dig
        self.assertEqual(xbox.feed(3, 5, 100), [])                                 # (let go a little: still down)
        self.assertEqual(xbox.feed(3, 5, 10), [("btn", "BTN_LEFT", 0)])
        self.assertEqual(xbox.feed(1, 310, 1), [("rel", "REL_WHEEL", 1)])          # LB: the next item
        self.assertEqual(xbox.feed(1, 310, 0), [])
        self.assertEqual(xbox.feed(1, 316, 1), [])                                 # Home: the daemon's (held: leave)

    def test_two_keys_at_once(self):
        m = pads.GameMap(CONTROLS["wesnoth"], "Xbox Wireless Controller", self.RANGES)
        self.assertEqual(m.feed(1, 308, 1), [("key", "KEY_LEFTCTRL", 1), ("key", "KEY_E", 1)])   # Y: end the turn
        self.assertEqual(m.feed(1, 308, 0), [("key", "KEY_E", 0), ("key", "KEY_LEFTCTRL", 0)])

    def test_sticks_as_keys_and_as_a_mouse(self):
        m = pads.GameMap(CONTROLS["luanti"], "Xbox Wireless Controller", self.RANGES)
        self.assertEqual(m.feed(3, 1, -30000), [("key", "KEY_W", 1)])              # forward
        self.assertEqual(m.feed(3, 1, -13000), [])                                 # (0.4: still forward)
        self.assertEqual(m.feed(3, 0, 30000), [("key", "KEY_D", 1)])
        self.assertEqual(sorted(m.feed(3, 1, 0)), [("key", "KEY_W", 0)])
        m.feed(3, 3, 32767)                                                        # right stick, all the way right
        self.assertEqual(m.tick(10.0), [])                                         # (the first tick only starts the clock)
        moved = m.tick(10.05)
        self.assertEqual(moved[0][:2], ("rel", "REL_X"))
        self.assertAlmostEqual(moved[0][2], 45, delta=2)                           # 900 a second, for 0.05 s
        m.feed(3, 3, 1000)                                                         # (in the middle: still)
        self.assertEqual(m.tick(10.1), [])
        self.assertEqual(sorted(m.release()), [("key", "KEY_D", 0)])

    def test_a_shooter(self):
        sauer = pads.GameMap(dict(CONTROLS["sauerbraten"], mouse_speed=3750), "Xbox Wireless Controller", self.RANGES)
        self.assertEqual(sauer.feed(3, 2, 250), [("btn", "BTN_RIGHT", 1)])        # LT: zoom while it's held
        self.assertEqual(sauer.feed(3, 2, 0), [("btn", "BTN_RIGHT", 0)])
        self.assertEqual(sauer.feed(1, 307, 1), [("btn", "BTN_MIDDLE", 1)])       # X: the next weapon
        self.assertEqual(sauer.feed(1, 311, 1), [("rel", "REL_WHEEL", -1)])       # RB: so is the wheel
        sauer.feed(3, 3, 32767)
        sauer.tick(20.0)
        self.assertAlmostEqual(sauer.tick(20.05)[0][2], 187, delta=3)              # (as fast drawn at 576 lines)
        ac = pads.GameMap(CONTROLS["assaultcube"], "DualSense Wireless Controller", self.RANGES)
        self.assertEqual(ac.feed(1, 308, 1), [("key", "KEY_R", 1)])               # □: reload
        self.assertEqual(ac.feed(1, 310, 1), [("key", "KEY_G", 1)])               # L1: a grenade
        self.assertEqual(ac.feed(1, 317, 1), [("key", "KEY_LEFTSHIFT", 1)])       # L3: crouch
        self.assertEqual(ac.feed(3, 1, -30000), [("key", "KEY_W", 1)])            # forward

    def test_the_d_pad(self):
        m = pads.GameMap(CONTROLS["neverball"], "Wireless Controller", self.RANGES)
        self.assertEqual(m.feed(3, 16, -1), [("key", "KEY_LEFT", 1)])             # the hat
        self.assertEqual(m.feed(3, 16, 0), [("key", "KEY_LEFT", 0)])
        self.assertEqual(m.feed(1, 545, 1), [("key", "KEY_DOWN", 1)])             # or D-pad buttons
        self.assertEqual(m.feed(1, 545, 0), [("key", "KEY_DOWN", 0)])

    def test_which_controller(self):
        for name, kind in (("Xbox Wireless Controller", "xbox"), ("Microsoft X-Box 360 pad", "xbox"),
                           ("Wireless Controller", "playstation"), ("DualSense Wireless Controller", "playstation"),
                           ("8BitDo Pro 2", "8bitdo"), ("Pro Controller", "nintendo"), ("USB Gamepad", "generic")):
            self.assertEqual(pads.pad_kind(name), kind, name)
        self.assertTrue(pads.is_generic([288, 289, 290, 291, 297], {0: (0, 255), 1: (0, 255)}))
        self.assertFalse(pads.is_generic([304, 305, 288], {0: (0, 255)}))
        self.assertFalse(pads.is_generic([272, 273], {}))                          # a mouse
        self.assertEqual(pads.GENERIC[290], 304)                                   # its button 3, at the bottom: OK

    def test_the_game_file(self):
        real = pads.GAME_FILE
        pads.GAME_FILE = os.path.join(tempfile.mkdtemp(), "game.json")
        try:
            self.assertIsNone(pads.read_game())
            with open(pads.GAME_FILE, "w") as f:
                json.dump({"id": "neverball", "controls": CONTROLS["neverball"]}, f)
            self.assertEqual(pads.read_game()["id"], "neverball")
        finally:
            shutil.rmtree(os.path.dirname(pads.GAME_FILE), ignore_errors=True)
            pads.GAME_FILE = real



MAKER_TEXT_JS = """
globalThis.window = globalThis;
const fs = require("fs"), html = fs.readFileSync(process.argv[1], "utf8");
const at = html.indexOf("/* The maker's hold on a game's page"), from = html.lastIndexOf("<script>", at) + 8, to = html.indexOf("</" + "script>", at);
eval(html.slice(from, to));
const T = window.MakerText, A = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), out = {};
const read = f => fs.readFileSync(f, "utf8");
"""


class TheMaker(unittest.TestCase):
    """The maker's setup and saving (games/maker/): a game's page goes back exactly as it was but for the blocks the
    maker changed, new blocks go into the game's own script, the profile and camera blocks say what the setup was told,
    the two starting pages are pages for the engines beside them, and the box only shows and tests games."""
    GAMES = os.path.join(BOX, "games")

    def node(self, script, args=None):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "args.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(args or {}, f)
            r = subprocess.run(["node", "-e", MAKER_TEXT_JS + script + "\nconsole.log(JSON.stringify(out));",
                                os.path.join(self.GAMES, "maker", "index.html"), path], capture_output=True, text=True, timeout=60)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def parses(self, page, name):
        tmp = tempfile.mkdtemp()
        try:
            for i, body in enumerate(re.findall(r"<script>(.*?)</script>", page, re.S)):
                path = os.path.join(tmp, "%s_%d.js" % (name, i))
                with open(path, "w", encoding="utf-8") as f:
                    f.write(body)
                r = subprocess.run(["node", "--check", path], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, name + "\n" + r.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_page_goes_back_as_it_was(self):
        """Every game's page, put back with no change or with each block's own text, is the same to the byte; a change
        to Kharrow's poses changes nothing outside the poses block."""
        pages = {g["id"]: os.path.join(self.GAMES, g["id"], "index.html") for g in CATALOG["games"]}
        out = self.node(r"""
out.same = {}; out.marked = {};
for (const id of Object.keys(A.pages)) {
  const p = read(A.pages[id]), b = T.blocks(p);
  let ok = T.splice(p, {}) === p;
  for (const k of Object.keys(b)) ok = ok && T.splice(p, { [k]: b[k].text }) === p;
  out.same[id] = ok; out.marked[id] = Object.keys(b);
}
const p = read(A.pages.wyrd), b = T.blocks(p), was = b.poses.text, now = was.replace(/\bwalk0: \{ /, "walk0: { lean: 0.1, ");
const q = T.splice(p, { poses: now });
out.edit = [now !== was, q.slice(0, b.poses.start) === p.slice(0, b.poses.start), q.slice(q.length - (p.length - b.poses.end)) === p.slice(b.poses.end), q.length - p.length];
""", {"pages": pages})
        self.assertEqual([gid for gid, ok in out["same"].items() if not ok], [])
        self.assertEqual(sorted(out["marked"]["wyrd"]), ["bodies", "models", "poses"])
        self.assertEqual(out["edit"], [True, True, True, len("lean: 0.1, ")])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_new_blocks_go_into_the_games_own_script(self):
        """The profile and camera blocks a page doesn't have yet go after "use strict" in its own script, in every game on
        the box's list; the page still parses, the blocks give back what went in, and saving them again changes nothing.
        A page that already has a PROFILE or CAMERA of its own isn't given a second one."""
        pages = {g["id"]: os.path.join(self.GAMES, g["id"], "index.html") for g in CATALOG["games"]}
        out = self.node(r"""
const P = { type: "rpg3d", look: "flat", players: 2, fps: 30, floor: "pi3", ceiling: "computer", controls: ["pad", "touch"], targets: ["web"], languages: ["en", "ja"], bench: { secs: 15 } };
const C = { way: "follow" };
out.pages = {}; out.back = {};
for (const id of Object.keys(A.pages)) {
  const p = read(A.pages[id]), q = T.splice(p, { profile: T.profileText(P), camera: T.cameraText(C) }), b = T.blocks(q);
  const own = q.lastIndexOf("<script>"), strict = q.indexOf('"use strict";', own), at = q.indexOf("/* maker: profile */");
  out.back[id] = [JSON.stringify(T.value(b.profile.text, "PROFILE")) === JSON.stringify(P), JSON.stringify(T.value(b.camera.text, "CAMERA")) === JSON.stringify(C),
    at > own && (strict < 0 || at > strict), T.splice(q, { profile: T.profileText(P), camera: T.cameraText(C) }) === q, q.length > p.length];
  out.pages[id] = q;
}
const own = read(A.pages.tidewing).replace('"use strict";', '"use strict";\nconst CAMERA = { mine: true };');
try { T.splice(own, { camera: T.cameraText(C) }); out.second = "made"; } catch (e) { out.second = e.message; }
""", {"pages": pages})
        self.assertIn("already has a CAMERA of its own", out["second"])
        for gid, checks in out["back"].items():
            self.assertEqual(checks, [True] * 5, gid)
            self.parses(out["pages"][gid], gid)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_starting_pages(self):
        """A new game starts from one of two pages: Low3D's, or Low2D's on top of it, each loading the engines beside it
        in order, with nothing from the network, its name written safely, and the setup's blocks in its own script."""
        out = self.node(r"""
const P = { type: "platformer", look: "pixel", players: 1, fps: 60, floor: "pi3", ceiling: "pi5", controls: ["pad", "keys"], targets: ["web", "box"], languages: ["en"] };
out.p3 = T.page3d({ id: "my-game", name: "My <Game> \"*/", profile: Object.assign({}, P, { type: "rpg3d", look: "flat" }), camera: { way: "follow" } });
out.p2 = T.page2d({ id: "my-game", name: "My Game", profile: P, camera: { way: "flat" } });
out.v = [out.p3, out.p2].map(p => { const b = T.blocks(p); return [T.value(b.profile.text, "PROFILE").type, T.value(b.camera.text, "CAMERA").way]; });
""")
        for name, page, srcs in (("p3", out["p3"], ["../pad.js", "../low3d.js"]), ("p2", out["p2"], ["../pad.js", "../low3d.js", "../low2d.js"])):
            self.assertTrue(page.startswith("<!doctype html>"), name)
            self.assertEqual(re.findall(r'<script src="([^"]+)"></script>', page), srcs, name)
            self.assertEqual(page.count("<script"), page.count("</script>"), name)
            self.assertNotRegex(page, r"""(src|href|url)\s*[=(]\s*["']?(https?:)?//""")
            for online in ("fetch(", "XMLHttpRequest", "WebSocket", "<link"):
                self.assertNotIn(online, page)
            self.parses(page, name)
        self.assertIn("<title>My &lt;Game&gt; &quot;*/</title>", out["p3"])            # the name, written safely
        self.assertIn('"use strict";\n/* maker: profile */', out["p3"])
        self.assertEqual(out["v"], [["rpg3d", "follow"], ["platformer", "flat"]])
        self.assertIn("L3.game({", out["p3"])
        self.assertIn("L2.game({", out["p2"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_kit_screen_lists_the_engines_kit(self):
        """The kit screen's list is the engine's Kit: everything it builds into a mesh is on it (what isn't a thing to
        stand in a scene is named as left out), each makes triangles from the engine as it is, the ones with details
        make more the higher, and the line it gives a game calls the Kit by name."""
        script = """
const noop = () => {};
globalThis.window = globalThis; globalThis.addEventListener = noop; globalThis.location = { hash: "" };
globalThis.document = { hidden: false, createElement: () => ({ getContext: () => null }) };
globalThis.screen = { width: 1920, height: 1080 }; globalThis.innerWidth = 960; globalThis.innerHeight = 540;
const fs = require("fs"), html = fs.readFileSync(process.argv[1], "utf8");
eval(fs.readFileSync(process.argv[2], "utf8"));
const at = html.indexOf("/* The kit's list"), from = html.lastIndexOf("<script>", at) + 8, to = html.indexOf("</" + "script>", at);
eval(html.slice(from, to));
const L3 = window.Low3D, KIT = window.MakerKit, out = { things: [], tab: html.includes('data-screen="kit"') && html.includes('id="screen-kit"') };
const used = new Set(KIT.others);
for (const t of KIT) {
  const tris = [];
  for (const d of t.details || [1]) { const m = new L3.Mesh(64), g = new L3.Mesh(16); t.make(L3, m, g, { seed: 2, detail: d }); tris.push(m.n / 3); }
  const code = t.code({ seed: 2, detail: 1 }), fn = /L3\.Kit\.([A-Za-z]+)\(/.exec(code);
  if (fn) used.add(fn[1]);
  out.things.push({ id: t.id, group: t.group, about: !!t.about, tris, fn: fn ? fn[1] : null, known: !!(fn && typeof L3.Kit[fn[1]] === "function") });
}
out.missing = Object.keys(L3.Kit).filter(k => !used.has(k));
out.gone = KIT.others.filter(k => !(k in L3.Kit));
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(self.GAMES, "maker", "index.html"), os.path.join(self.GAMES, "low3d.js")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["tab"])
        self.assertEqual(out["missing"], [])                             # a new Kit part goes on the list, or is named as left out
        self.assertEqual(out["gone"], [])
        ids = [t["id"] for t in out["things"]]
        self.assertEqual(len(ids), len(set(ids)))
        for t in out["things"]:
            self.assertTrue(t["known"] and t["about"] and t["group"], t["id"])
            self.assertTrue(all(n > 0 for n in t["tris"]), t["id"])
            self.assertEqual(t["tris"], sorted(t["tris"]), t["id"])      # a higher detail never has fewer triangles

    def test_the_box_only_shows_and_tests(self):
        """A page the box serves (/box/…) never writes a file: no folder, no page from the computer, no saving. Only a
        Pi 3's budget is given, the one that's been measured."""
        out = self.node(r"""
out.writes = ["/box/games/maker/", "/maker/", "/games/maker/", "/play/maker/"].map(p => T.writes({ pathname: p }));
out.budgets = Object.keys(T.BUDGETS);
out.pi3 = T.BUDGETS.pi3;
""")
        self.assertEqual(out["writes"], [False, True, True, True])
        self.assertEqual(out["budgets"], ["pi3"])
        self.assertEqual(out["pi3"], {"draws": 30, "tris": 15000, "garbage": 300})
        with open(os.path.join(self.GAMES, "maker", "index.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("onBox: !T.writes(location)", page)
        self.assertIn('Maker.saves = () => !Maker.onBox && Maker.source !== "box";', page)   # what's read from the box is only read:
        self.assertIn('if (text == null || !Maker.saves()) delete Maker.changes[kind]', page)  # nothing there counts as unsaved,
        self.assertIn("if (!Maker.saves()) return say(", page)                                 # nothing there saves,
        self.assertIn('$("src-folder").hidden = Maker.onBox || !window.showDirectoryPicker', page)  # and no folder on the box
        self.assertIn('$("src-file").hidden = Maker.onBox', page)
        self.assertIn('$("src-folder").onclick = () => openFolder();', page)                 # (a dialog opens from a click)
        self.assertIn('if (Maker.onBox || Maker.source !== "folder") throw', page)           # a new game: only into a folder
        self.assertIn("if (now !== Maker.page) return say(", page)                             # never over a change made elsewhere


if __name__ == "__main__":
    unittest.main()
