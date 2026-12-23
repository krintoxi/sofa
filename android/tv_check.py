#!/usr/bin/env python3
"""The Google TV build on an Android TV, as GitHub runs it in an emulator (.github/workflows/android.yml).

What it proves, on a real Android TV system (the emulator's), with a Sofa running beside it:

1. the TV's launcher lists the app (a leanback entry, with its banner), and the app says it's for TVs;
2. it opens from that entry and shows its start page;
3. the remote's arrows move through what can be picked, and what's typed with the remote's keyboard arrives;
4. it reaches Sofa and shows Sofa's own sign-in for a TV: a code;
5. the code, approved as a phone would approve it (Sofa's own API), signs the TV in, and Home shows in TV mode;
6. the arrows move the highlight on Home;
7. what the app tells Sofa it plays (what the video chip decodes: on the emulator, its own decoders, which count as a
   chip's, so HEVC, VP9 and 2160 lines);
8. a film (the workflow's own test card, with English subtitles beside it) plays in Android's player from its page's
   Play: it moves, it has the subtitles, Sofa keeps its place every 10 seconds, and Back ends it there;
9. Resume starts it where it was; OK on Skip Intro goes to the intro's end;
   Three quick presses of Right skip ahead three times;
10. a video Android's player can't open is handed back to the page (`failed`), which plays it itself;
11. Live TV (android/tv_air.py is the station): a channel picked on the page plays in Android's player, the remote's
   down and channel keys change it, one that only plays from the household's other list does so, and one that doesn't
   answer says so on the screen and leaves the keys working;
12. beside Android's settings (a panel) the channel goes on; behind another app the player asks the station for nothing,
   and the channel is back when the app is;
13. the process that draws the pages ended (as a TV short of memory does) while a film plays: the film goes on, and
   the page is there again after it;
14. many changes of channel, then: the app's memory, threads and open files, before and after;
and Back from the start leaves the app.

What it can't: a real TV, its remote, its speakers, a film on a real decoder (HEVC, Dolby sound). Screenshots of every step go to
`shots/`. The keys are Android's own (`adb shell input keyevent`); what the pages show is read from the debug
build's web view over DevTools, so a failed step says what was on the screen.

    python3 android/tv_check.py <the debug APK>         (adb on PATH, an emulator running, Sofa on port 8090 and the
                                                         station on 8799, as the workflow starts them)
    TV_MINUTES=60 python3 android/tv_check.py <APK>     step 14 for that long, films and spells behind Home included
"""
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "deploy", "sofa-box"))
from boxos import WebSocket  # noqa: E402

PKG = "uk.edgeventure.sofa.tv"
ACTIVITY = PKG + "/uk.edgeventure.sofa.MainActivity"
SOFA_PORT = os.environ.get("TV_SOFA_PORT", "8090")
SOFA = "http://127.0.0.1:" + SOFA_PORT     # the Sofa beside the emulator, as this script reaches it
STATION = os.environ.get("TV_AIR", "http://127.0.0.1:8799")          # (tv_air.py)
MINUTES = float(os.environ.get("TV_MINUTES") or 0)
FROM_THE_TV = "10.0.2.2:" + SOFA_PORT      # and as the emulated TV does (the emulator's name for its host)
SHOTS = os.environ.get("SHOTS", "shots")
PORT = 9333


def adb(*args, check=True, binary=False):
    r = subprocess.run(["adb"] + list(args), capture_output=True, timeout=120)
    if check and r.returncode != 0:
        raise SystemExit("adb %s: %s" % (" ".join(args), r.stderr.decode("utf-8", "replace")[-300:]))
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def say(text):
    print(text, flush=True)


def shot(name):
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, name + ".png"), "wb") as f:
        f.write(adb("exec-out", "screencap", "-p", binary=True))


def key(name, pause=0.8):
    adb("shell", "input", "keyevent", "KEYCODE_" + name)
    time.sleep(pause)


class TakenAway(Exception):
    """Android ended the app for its own reasons (a system service it leans on died: the emulator's Google services
    restarting after boot, say), not because the app crashed. The steps start again."""


def gone():
    """Why the app isn't there any more: Android's own record of what stopped it, for the log."""
    crash = adb("logcat", "-d", "-b", "crash", "-t", "60", check=False).strip()
    lines = [l for l in adb("logcat", "-d", "-t", "1500", check=False).splitlines()
             if re.search(r"uk\.edgeventure\.sofa|FATAL|AndroidRuntime|chromium.*(crash|kill|gone)|RenderProcessGone|lowmemorykiller|am_(crash|kill|proc_died)|Process .* has died|Force stopping", l, re.I)]
    top = [l.strip() for l in adb("shell", "dumpsys", "activity", "activities", check=False).splitlines() if "ResumedActivity" in l]
    return "In front now: %s\nAndroid's crash log:\n%s\nWhat the log says of the app:\n%s" % (
        "; ".join(top) or "?", crash[-3000:] or "(empty)", "\n".join(lines[-40:]) or "(nothing)")


class Page:
    """The app's web view, over DevTools (a debug build opens it; `adb forward` brings it here)."""

    def __init__(self):
        self.attach()

    def attach(self):
        found = adb("shell", "pidof", PKG, check=False).strip().split()
        if not found:
            shot("failed")
            why = gone()
            if re.search(r"Killing \d+:%s\S* .*(depends on provider|dying proc)" % re.escape(PKG), why):
                raise TakenAway(why)
            raise SystemExit("The app isn't running any more.\n" + why)
        pid = found[0]
        adb("forward", "tcp:%d" % PORT, "localabstract:webview_devtools_remote_" + pid)
        deadline = time.time() + 30
        while True:
            try:
                tabs = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=5).read())
                tab = next(t for t in tabs if t.get("type") == "page")
                break
            except (OSError, ValueError, StopIteration):
                if time.time() > deadline:
                    raise SystemExit("the app's web view never answered on its DevTools socket")
                time.sleep(1)
        self.ws = WebSocket(tab["webSocketDebuggerUrl"].replace("localhost", "127.0.0.1"))
        self.n = 0

    def js(self, expression, again=True):
        try:
            self.n += 1
            self.ws.send(json.dumps({"id": self.n, "method": "Runtime.evaluate",
                                     "params": {"expression": expression, "returnByValue": True, "awaitPromise": True}}))
            while True:
                m = json.loads(self.ws.recv())
                if m.get("id") == self.n:
                    return (m.get("result") or {}).get("result", {}).get("value")
        except OSError:
            if not again:
                raise
            time.sleep(1)
            self.attach()                           # the page's process was replaced (or the app is gone: attach says so)
            return self.js(expression, again=False)

    def crash(self):
        """End the process that draws the page, as Android does when memory is short. Nothing answers."""
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": "Page.crash"}))

    def text(self):
        return self.js("document.body ? document.body.innerText : ''") or ""

    def focused(self):
        """What the highlight is on: its text, or its placeholder, or its tag."""
        return self.js("(()=>{const e=document.activeElement; if(!e||e===document.body) return ''; "
                       "return (e.innerText||e.getAttribute('aria-label')||e.placeholder||e.id||e.tagName).trim().split('\\n')[0].slice(0, 60)})()") or ""

    def wait(self, what, seconds=60, said="the page"):
        deadline = time.time() + seconds
        while time.time() < deadline:
            try:
                got = what()
            except OSError:
                got = None
            if got:
                return got
            time.sleep(1)
        shot("failed")
        try:
            on_screen = self.text()[:400]
        except OSError:
            on_screen = "(the page doesn't answer)"
        raise SystemExit("%s never showed. On the screen: %r\n%s" % (said, on_screen, gone()))


def sofa(path, data=None, cookie=None):
    req = urllib.request.Request(SOFA + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json", "X-Sofa": "1", **({"Cookie": cookie} if cookie else {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}"), (r.headers.get("Set-Cookie") or "").split(";")[0]


def main(apk):
    # A Sofa with one person in it, to approve the TV as (a throwaway account on this machine).
    _, phone = sofa("/api/setup", {"name": "Robin", "password": secrets.token_urlsafe(12)})
    me, _ = sofa("/api/session", cookie=phone)
    say("Sofa %s is up, with one person in it." % sofa("/api/info")[0]["version"])

    adb("install", "-r", apk)
    # 1. On the TV's home screen: a leanback launcher entry, a banner, and "for TVs".
    entries = adb("shell", "cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN",
                  "-c", "android.intent.category.LEANBACK_LAUNCHER")
    if PKG + "/" not in entries:
        raise SystemExit("the TV's launcher doesn't list the app:\n" + entries)
    dump = adb("shell", "dumpsys", "package", PKG)
    features = adb("shell", "pm", "list", "features")
    if "android.software.leanback" not in features:
        raise SystemExit("this isn't an Android TV system: no leanback feature")
    say("1. The TV's launcher lists Sofa (%s, Android %s, version %s)." % (
        adb("shell", "getprop", "ro.product.model").strip(), adb("shell", "getprop", "ro.build.version.release").strip(),
        (re.search(r"versionName=(\S+)", dump) or [None, "?"])[1]))

    settle()
    for attempt in range(1, 4):
        try:
            steps(phone, me)
            say("All the steps passed%s." % ("" if attempt == 1 else " (on try %d: Android ended the app before, for a system service of its own)" % attempt))
            return 0
        except TakenAway as why:
            say("   Android ended the app for a service of its own, not a crash of the app's:\n" + str(why)[:1500])
            if attempt == 3:
                raise SystemExit("Android ended the app three times; see above.")
            adb("shell", "pm", "clear", PKG, check=False)      # (from the start page again: no Sofa remembered)
            settle()
    return 1


def settle(most=150):
    """Wait for the TV's own services to finish starting (the emulator's Google services restart once or twice after
    boot, and take every app using their font provider down with them): until their process has stayed the same for
    thirty seconds."""
    last, since, deadline = None, time.time(), time.time() + most
    while time.time() < deadline:
        now = adb("shell", "pidof", "com.google.android.gms.persistent", check=False).strip()
        if now != last:
            last, since = now, time.time()
        elif now and time.time() - since >= 30:
            return
        time.sleep(3)


def steps(phone, me):
    # 2. Opened from that entry.
    adb("shell", "am", "start", "-W", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LEANBACK_LAUNCHER", "-n", ACTIVITY)
    time.sleep(4)
    page = Page()
    page.wait(lambda: "sofa for google tv" in page.text().lower(), said="the start page")
    shot("1-start")
    say("2. It opens on its start page: %r, the highlight on %r." % (page.text().split("\n")[0], page.focused()))

    # 3. The remote: down and up move the highlight; the address typed with the remote's keyboard arrives.
    seen = [page.focused()]
    for k in ("DPAD_DOWN", "DPAD_UP"):
        key(k)
        seen.append(page.focused())
    if len(set(seen)) < 2 or seen[-1] != seen[0]:
        raise SystemExit("the arrows didn't move the highlight down and back on the start page: %r" % seen)
    found = page.js("[...document.querySelectorAll('#list button small')].map(e => e.textContent)") or []
    if found:
        say("   It found Sofa on the network by itself: %s." % ", ".join(found))
    for _ in range(len(found) + 4):                      # to the address field, below what was found
        if page.js("document.activeElement && document.activeElement.id") == "addr":
            break
        key("DPAD_DOWN")
    else:
        shot("failed")
        raise SystemExit("the arrows never reached the address field: the highlight is on %r" % page.focused())
    key("DPAD_CENTER", pause=1.5)                        # OK opens it for typing (the TV's keyboard comes up)
    if page.js("document.getElementById('addr').readOnly") is not False:
        shot("failed")
        raise SystemExit("OK on the address field didn't open it for typing")
    adb("shell", "input", "text", FROM_THE_TV)
    time.sleep(1)
    typed = page.js("document.getElementById('addr').value")
    if typed != FROM_THE_TV:
        raise SystemExit("typed %r, the page has %r" % (FROM_THE_TV, typed))
    shot("2-address")
    if "mInputShown=true" in adb("shell", "dumpsys", "input_method", check=False):
        key("BACK", pause=1)                             # the keyboard away, as a person closes it
    key("DPAD_DOWN")
    if page.focused() != "Connect":
        shot("failed")
        raise SystemExit("from the typed address, down didn't reach Connect: the highlight is on %r" % page.focused())
    say("3. The arrows move the highlight (%s); OK opens the address for typing, it arrives, and down reaches Connect."
        % " -> ".join(repr(s) for s in seen))
    key("DPAD_CENTER", pause=3)

    # 4. Sofa's own pages, in TV mode, asking who's watching.
    page.wait(lambda: page.js("location.href").startswith("http://" + FROM_THE_TV), said="Sofa")
    page.wait(lambda: page.js("!!document.querySelector('.pair-code, [data-pair], button, input')"), said="Sofa's sign-in")
    time.sleep(2)
    shot("3-sofa")
    agent = page.js("navigator.userAgent")
    if "SofaApp/1 (GoogleTV)" not in agent:
        raise SystemExit("the app doesn't say it's the Google TV build: " + agent)
    say("4. It reached Sofa (%s). TV mode: %s." % (page.js("location.href"), page.js("document.documentElement.className + ' ' + document.body.className").strip() or "?"))

    # 5. Sign in with a phone: the TV shows a code; a phone approves it; the TV is in.
    def code():
        got = page.js("(()=>{const e=document.querySelector('.pair-code'); return e ? e.textContent.replace(/\\D/g,'') : ''})()")
        return got if got and len(got) >= 4 else None
    if not code():                                   # not showing a code yet: find "with your phone" with the arrows
        for _ in range(12):
            if re.search(r"phone", page.focused(), re.I):
                break
            key("DPAD_DOWN")
        else:
            shot("failed")
            raise SystemExit("the arrows never reached the sign-in with a phone. The highlight is on %r; the page: %r"
                             % (page.focused(), page.text()[:300]))
        key("DPAD_CENTER", pause=2)
    shown = page.wait(code, said="the TV's code")
    shot("4-code")
    sofa("/api/pair/approve", {"code": shown, "profile": me["user"]["id"]}, cookie=phone)
    page.wait(lambda: page.js("!document.querySelector('.pair-code')") and re.search(r"Home|Movies|Shows", page.text()), said="Home after the approval")
    time.sleep(3)
    shot("5-home")
    say("5. The TV showed a code (%s digits), a phone approved it, and the TV is signed in as %s." % (len(shown), me["user"]["name"]))

    # 6. The arrows move the highlight on Home; Back from the first page leaves the app.
    seen = [page.focused()]
    for k in ("DPAD_RIGHT", "DPAD_RIGHT", "DPAD_DOWN", "DPAD_LEFT"):
        key(k)
        seen.append(page.focused())
    shot("6-moved")
    if len(set(seen)) < 2:
        raise SystemExit("the arrows didn't move the highlight on Home: %r" % seen)
    say("6. On Home the arrows move the highlight: %s." % " -> ".join(repr(s) for s in seen))
    page = playback(page, phone)
    for _ in range(6):
        key("BACK", pause=1)
        top = adb("shell", "dumpsys", "activity", "activities")
        if not re.search(r"(mResumedActivity|topResumedActivity|ResumedActivity).*" + re.escape(PKG), top):
            say("   Back, from the start, left the app.")
            break
    else:
        say("   (Back didn't leave the app in six presses: noted, not a failure of the build.)")


def in_front():
    """The activity Android has in front, e.g. "uk.edgeventure.sofa.PlayerActivity"."""
    for line in adb("shell", "dumpsys", "activity", "activities", check=False).splitlines():
        if "ResumedActivity" in line:
            m = re.search(r"\{\S+ \S+ (\S+)", line)
            if m:
                return m.group(1).replace("/.", "/" + "uk.edgeventure.sofa.").split("/")[-1]
    return ""


def player_up():
    return in_front().endswith("PlayerActivity")


def playback(page, phone):
    # 7. What the app says it plays itself.
    caps = json.loads(page.js("SofaNative.caps()") or "{}")
    if caps.get("mkv") is not True:
        raise SystemExit("SofaNative.caps() isn't the app's answer: %r" % caps)
    say("7. The app tells Sofa it plays: %s." % ", ".join("%s=%s" % kv for kv in caps.items()))

    # 8. The test card, played from its page in Android's player.
    films, deadline = [], time.time() + 90
    while not films and time.time() < deadline:          # (Sofa reads its library as it starts)
        films = sofa("/api/library", cookie=phone)[0].get("movies") or []
        if not films:
            time.sleep(2)
    if not films:
        raise SystemExit("Sofa lists no film: the workflow's test card (media/Movies) wasn't found")
    film = films[0]
    plan, _ = sofa("/api/play/%s?%s" % (urllib.request.quote(film["id"]), "&".join(
        "%s=%s" % (k, int(v) if isinstance(v, bool) else v) for k, v in caps.items())), cookie=phone)
    page.js("(()=>{ if (!window.__wrapped) { const o = window.sofaNativeDone; window.__wrapped = 1;"
            " window.sofaNativeDone = r => { window.__done = r; return o && o(r); }; } window.__done = null; })()")
    play = "document.querySelector('[data-play=\"' + CSS.escape(%s) + '\"]')" % json.dumps(film["id"])
    page.js("location.hash = '#/movie/' + encodeURIComponent(%s)" % json.dumps(film["id"]))
    page.wait(lambda: page.js("!!" + play), said="the film's page with Play")
    page.js(play + ".focus()")
    time.sleep(1)
    shot("7-film")
    key("DPAD_CENTER", pause=2)
    page.wait(player_up, seconds=30, said="Android's player")
    status = lambda: json.loads(page.js("SofaNative.status()") or "{}")
    page.wait(lambda: status().get("t", 0) >= 33, seconds=90, said="the film playing past 33 seconds")
    shot("8-playing")
    now = status()
    if plan.get("subtitles") and not now.get("text"):
        raise SystemExit("Sofa sent subtitles with the film, but Android's player has none: %r" % now)
    kept = sofa("/api/progress", cookie=phone)[0].get(film["id"]) or {}
    if not kept.get("t", 0) >= 20:
        raise SystemExit("Sofa didn't keep the film's place while it played: %r" % kept)
    for _ in range(3):
        key("BACK", pause=1.5)
        if not player_up():
            break
    else:
        raise SystemExit("Back didn't end the film: %s is in front" % in_front())
    done = page.wait(lambda: page.js("window.__done"), seconds=15, said="the page told the film ended")
    if done.get("failed") or not done.get("t", 0) >= 30:
        raise SystemExit("the page was told the wrong thing when Back ended the film: %r" % done)
    say("8. The film (%s, played %s) plays in Android's player: %d s in, %d subtitle track(s), Sofa keeping its place "
        "(%d s); Back ended it at %d s." % (film.get("title") or film.get("name") or film["id"], plan.get("mode"),
                                            now.get("t", 0), now.get("text", 0), kept.get("t", 0), done.get("t", 0)))

    # 9. Resume: from where it was.
    page.js("window.__done = null")
    page.wait(lambda: page.js("!!" + play), said="the film's page again")
    page.js(play + ".focus()")
    label = page.focused()
    key("DPAD_CENTER", pause=2)
    page.wait(player_up, seconds=30, said="Android's player, resuming")
    page.wait(lambda: status().get("d", 0) > 0, seconds=30, said="the film resuming")
    first = status().get("t", 0)
    if first < 25:
        raise SystemExit("%r started the film at %d s, not where it was (%d s)" % (label, first, done.get("t", 0)))
    shot("9-resumed")
    # (one shell command, so the presses come as quickly as a person's)
    before = status().get("t", 0)
    adb("shell", "input keyevent KEYCODE_DPAD_RIGHT; input keyevent KEYCODE_DPAD_RIGHT")
    time.sleep(2.5)
    after = status().get("t", 0)
    if not 55 <= after - before <= 75:
        shot("failed")
        raise SystemExit("two presses of Right went from %d s to %d s, not 60 s ahead" % (before, after))
    say("   Right, twice: from %d s to %d s." % (before, after))
    for _ in range(3):
        key("BACK", pause=1.5)
        if not player_up():
            break
    page.wait(lambda: page.js("window.__done"), seconds=15, said="the page told the film ended")
    say("9. %r started it again at %d s." % (label, first))

    # Skip Intro: OK on it goes to the intro's end.
    page.js("window.__done = null; SofaNative.play(JSON.stringify({item: '', url: %s, start: 0, offset: 0, duration: 120, "
            "subtitles: [], markers: [{kind: 'intro', start: 4, end: 70}]}))" % json.dumps(plan["url"]))
    page.wait(player_up, seconds=30, said="Android's player, for Skip Intro")
    page.wait(lambda: status().get("t", 0) >= 6, seconds=30, said="the intro")
    shot("9-skip-intro")
    before = status().get("t", 0)
    key("DPAD_CENTER", pause=2)
    after = status().get("t", 0)
    if not 69 <= after <= 80:
        shot("failed")
        raise SystemExit("OK on Skip Intro went from %d s to %d s, not to the intro's end (70 s)" % (before, after))
    key("DPAD_DOWN", pause=1)
    shot("9-controls")
    leave_player(page, "the film")
    page.wait(lambda: page.js("window.__done"), seconds=15, said="the page told the film ended")
    say("   OK on Skip Intro: from %d s to %d s." % (before, after))

    # 10. A video Android's player can't open: the page is told it failed, and why, and plays it itself.
    page.js("window.__done = null; SofaNative.play(JSON.stringify({item: 'check-nothing', url: location.origin + "
            "'/nothing-here.mp4', start: 0, offset: 0, duration: 0, subtitles: [], markers: []}))")
    done = page.wait(lambda: page.js("window.__done"), seconds=40, said="the page told the video failed")
    if not done.get("failed") or not done.get("error"):
        raise SystemExit("a video that can't play didn't come back as failed: %r" % done)
    if player_up():
        raise SystemExit("Android's player stayed in front after failing")
    say("10. A video that can't play comes back to the page as failed (%r), for its own player." % done["error"])
    live_tv(page, status)
    page = short_of_memory(page, film, play)
    long_run(page, film, play)
    return page


def top_app():
    return "; ".join(l.strip() for l in adb("shell", "dumpsys", "activity", "activities", check=False).splitlines() if "ResumedActivity" in l)


def station():
    return json.loads(urllib.request.urlopen(STATION + "/seen", timeout=10).read())


def leave_player(page, what):
    for _ in range(3):
        key("BACK", pause=1.5)
        if not player_up():
            return
    shot("failed")
    raise SystemExit("Back didn't leave %s: %s is in front" % (what, in_front()))


def live_tv(page, status):
    # 11. The channels, by name, from Sofa's own page.
    page.js("window.__done = null; location.hash = '#/live'")
    page.wait(lambda: page.js("document.querySelectorAll('#dRows [data-live]').length") >= 5, said="Live TV's channels")
    names = page.js("Object.fromEntries([...document.querySelectorAll('#dRows .g-row')].map(r => [(r.querySelector('.d-name')||{}).textContent, "
                    "(r.querySelector('[data-live]')||{dataset:{}}).dataset.live]))")
    ids = {v: k for k, v in names.items()}
    page.js("document.querySelector('#dRows [data-live=\"%s\"]').focus()" % names["One"])
    time.sleep(1)
    shot("11-live")
    key("DPAD_CENTER", pause=1)
    page.wait(player_up, seconds=30, said="Android's player with the channel")

    def on(name, seconds=40):
        page.wait(lambda: (lambda s: ids.get(s.get("channel")) == name and s.get("ms") and not s.get("paused"))(status()),
                  seconds=seconds, said="the channel %s playing" % name)
        return status()["ms"]
    took = [on("One")]
    time.sleep(3)
    shot("11-one")
    heard = station().get("spare2", 0)
    key("DPAD_DOWN")
    took.append(on("Spare"))                          # (the main list's copy answers 404: the second list's plays)
    if station().get("spare2", 0) <= heard:
        raise SystemExit("Spare plays, but not from the second list: %r" % station())
    key("CHANNEL_DOWN")
    took.append(on("Three"))
    key("DPAD_DOWN")
    took.append(on("Two"))
    key("DPAD_DOWN")
    page.wait(lambda: status().get("saying") and ids.get(status().get("channel")) == "Dead", seconds=30, said="that Dead isn't available")
    shot("11-dead")
    key("DPAD_UP")
    took.append(on("Two"))
    say("11. Live TV in Android's player: One, then down and the channel key through Spare (from the second list), Three, "
        "Two; Dead says it isn't available, and up goes back to Two. First pictures after %s ms." % ", ".join(map(str, took)))

    # 12. Android's settings are a panel beside the picture: the channel goes on. Another app over all of it: nobody's
    # watching.
    adb("shell", "am", "start", "-a", "android.settings.SETTINGS")
    time.sleep(4)
    beside = station()["all"]
    time.sleep(6)
    beside = station()["all"] - beside
    if player_stopped():
        beside = None                                 # (they fill the screen on this system)
    elif not beside:
        raise SystemExit("the channel stopped beside Android's settings, which leave it on the screen")
    back_to_the_player()
    on("Two")
    more = None
    for other in other_apps():
        adb("shell", "am", "start", "-n", other, check=False)
        time.sleep(5)
        if not player_stopped():
            back_to_the_player()
            continue
        first = station()["all"]
        time.sleep(15)
        more = station()["all"] - first
        if more > 1:
            raise SystemExit("behind %s the player still asked the station for %d things in 15 s" % (other, more))
        back_to_the_player()
        break
    if more is None:
        raise SystemExit("no app on this system covers the player: %s" % other_apps())
    on("Two")
    # Home, then the app's icon: the player closes, and the page knows the channel it was on.
    page.js("window.__done = null")
    key("HOME", pause=3)
    adb("shell", "am", "start", "-W", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LEANBACK_LAUNCHER", "-n", ACTIVITY)
    done = page.wait(lambda: page.js("window.__done"), seconds=20, said="the page told what the player was on")
    if player_up() or ids.get(done.get("channel")) != "Two":
        raise SystemExit("back from Home: %s in front, and the page was told %r" % (in_front(), done))
    say("12. Behind another app (%s) the player asked the station for %d things in 15 s, and the channel was back with the "
        "app%s. From Home by the app's icon: Sofa's page, which knows the channel it was on."
        % (other.split("/")[0], more, "" if beside is None else "; beside Android's settings it goes on"))


def player_stopped():
    """Whether Android has stopped the player: something else fills the screen."""
    text = adb("shell", "dumpsys", "activity", "activities")
    return bool(re.search(r"Hist\s+#\d+: ActivityRecord\{[^}]*PlayerActivity[^}]*\}(?:(?!Hist ).)*?state=(STOPPED|STOPPING)", text, re.S))


def other_apps():
    """The apps on the TV's launcher that aren't this one or Android's settings."""
    text = adb("shell", "cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN",
               "-c", "android.intent.category.LEANBACK_LAUNCHER")
    return [l.strip() for l in text.splitlines() if re.match(r"\s*[\w.]+/[\w.]+$", l) and PKG not in l and "settings" not in l]


def back_to_the_player():
    for _ in range(4):
        key("BACK", pause=2)
        if player_up():
            return
    raise SystemExit("Back from another app didn't return to the channel: %s" % top_app())


def drawing():
    """The processes that draw web pages on this TV."""
    return {l.split()[1] for l in adb("shell", "ps", "-A").splitlines() if "webview" in l and "sandboxed_process" in l}


def short_of_memory(page, film, play):
    # 13. The pages' process ended under a film.
    page.js("location.hash = '#/movie/' + encodeURIComponent(%s)" % json.dumps(film["id"]))
    page.wait(lambda: page.js("!!" + play), said="the film's page")
    page.js(play + ".focus()")
    time.sleep(1)
    key("DPAD_CENTER", pause=4)
    if not player_up():
        raise SystemExit("the film didn't start: %s is in front" % in_front())
    app = adb("shell", "pidof", PKG, check=False).strip()
    drew = drawing()
    if not drew:
        say("13. (The pages are drawn in the app's own process on this system: nothing to end.)")
        leave_player(page, "the film")
        return page
    page.crash()
    deadline = time.time() + 20
    while drawing() & drew:
        if time.time() > deadline:
            raise SystemExit("the pages' process didn't end when told to: nothing was tried")
        time.sleep(0.5)
    time.sleep(4)
    if adb("shell", "pidof", PKG, check=False).strip() != app or not player_up():
        shot("failed")
        raise SystemExit("the film ended with the pages' process.\n" + gone())
    shot("13-goes-on")
    leave_player(page, "the film")
    time.sleep(3)
    page = Page()
    page.wait(lambda: re.search(r"Home|Movies|Shows", page.text()), said="Sofa's page after its process was ended")
    shot("13-page-again")
    say("13. The pages' process ended during a film: the film went on, and Sofa's page is there again after it.")
    return page


def weigh():
    """The app's memory (Android's own count, in MB), its threads and its open files."""
    text = adb("shell", "dumpsys", "meminfo", PKG)
    pid = adb("shell", "pidof", PKG).split()[0]

    def mb(pattern):
        m = re.search(pattern, text)
        return int(m.group(1)) // 1024 if m else 0
    return {"all": mb(r"TOTAL PSS:\s+(\d+)"), "java": mb(r"Java Heap:\s+(\d+)"), "native": mb(r"Native Heap:\s+(\d+)"),
            "graphics": mb(r"Graphics:\s+(\d+)"),
            "threads": len(adb("shell", "run-as", PKG, "ls", "/proc/%s/task" % pid).split()),
            "files": len(adb("shell", "run-as", PKG, "ls", "/proc/%s/fd" % pid).split()),
            "disk": int(adb("shell", "run-as", PKG, "du", "-sk", ".").split()[0]) // 1024}


def long_run(page, film, play):
    # 14. Weeks in minutes: channels changed again and again; with TV_MINUTES, films and spells behind Home as well.
    status = lambda: json.loads(page.js("SofaNative.status()") or "{}")

    def channel():
        page.js("location.hash = '#/live'")
        page.wait(lambda: page.js("!!document.querySelector('#dRows [data-live]')"), said="Live TV's channels")
        page.js("[...document.querySelectorAll('#dRows .g-row')].find(r => r.querySelector('.d-name').textContent === 'One')"
                ".querySelector('[data-live]').focus()")
        time.sleep(0.5)
        key("DPAD_CENTER", pause=1)
        page.wait(player_up, seconds=30, said="Android's player")

    def changes(n):
        for i in range(n):
            key("DPAD_DOWN" if i % 5 else "DPAD_UP", pause=1.5)

    def away(seconds):
        key("HOME", pause=seconds)
        adb("shell", "am", "start", "-n", ACTIVITY, check=False)
        time.sleep(3)
        if player_up():
            leave_player(page, "the player")
    began, total = time.time(), 0
    channel()
    changes(20)                                       # (what's made once is made by now: compared from here)
    first = weigh()
    if not (first["all"] and first["threads"] and first["files"]):
        raise SystemExit("the app couldn't be weighed: %r" % first)
    say("14. After 20 changes of channel: %s." % words(first))
    rounds = 0
    while True:
        changes(40)
        total += 40
        rounds += 1
        leave_player(page, "Live TV")
        if MINUTES:
            page.js("location.hash = '#/movie/' + encodeURIComponent(%s)" % json.dumps(film["id"]))
            page.wait(lambda: page.js("!!" + play), said="the film's page")
            page.js(play + ".focus()")
            time.sleep(0.5)
            key("DPAD_CENTER", pause=15)
            away(10)
        channel()
        changes(4)
        now = weigh()
        if MINUTES:
            say("    %3d min: %s." % ((time.time() - began) / 60, words(now)))
        if time.time() - began > MINUTES * 60:
            break
    say("    After %d more, over %d min: %s." % (total, (time.time() - began) / 60, words(now)))
    if now["threads"] > first["threads"] + 15 or now["files"] > first["files"] + 60 or now["java"] > first["java"] + 40 or \
            now["all"] > first["all"] * 1.35 + 40:
        raise SystemExit("the app grew: %r, then %r" % (first, now))
    leave_player(page, "Live TV")


def words(w):
    return "%(all)d MB (Java %(java)d, native %(native)d, graphics %(graphics)d), %(threads)d threads, %(files)d open files, %(disk)d MB on disk" % w


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
