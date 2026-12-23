"""Copies made ahead: a show a TV can't play as it is, ready before it's watched.

A Raspberry Pi 3 box plays no HEVC, so a show in 1080p HEVC 10-bit (from a Blu-ray, say) is converted while it plays.
On a slow Sofa computer that can be slower than real time: on an old iMac that also serves a website, 0.78x at 720p.
The box then waits for more (a stutter every so often) and the picture takes 12 to 15 seconds to start. Converting
the same file ahead of time, at the computer's lowest priority, is slow too, but nobody waits for it.

* **What gets a copy:** when a device needs an episode converted because of its picture (its codec, its bit depth,
  its size), the next two unwatched episodes of that show are queued (with "Convert new files automatically" on,
  Server -> Converting, the switch for converting in the background). An admin can queue a whole show from its page
  (Copies for the TV); it's made a few episodes at a time, as room allows.
* **The copy:** H.264 8-bit at the size this computer converts to live (720p on a slow one), every sound track in
  the original order, in an MP4 in Sofa's own data folder (data/ahead), never on a USB drive and never in place of
  the original. Subtitles still come from the original.
* **Playing:** a device that would have had the episode converted live gets the copy as it is (`/media/<id>/ahead`),
  so it starts at once and doesn't wait. Only when the copy is checked (length, picture), the original hasn't
  changed, and the copy plays as it is on that device. Picture subtitles drawn on the video still convert live.
* **Room:** copies stop at 20 GB in all, and never leave less than 15 GB free on the disk (`ahead_keep_free_gb` in
  data/config.json): other work on the same computer needs room too, such as a website's nightly backup.
* **Going:** a copy goes once anyone has watched the episode to the end (another profile watching it later has it
  converted live, as before), after two weeks unplayed, or when the original changes or leaves the library.
* **Priority:** ffmpeg runs at the lowest priority the system has, so everything else on the computer comes first
  (a website on the same machine, too). While someone watches something converted live, the copy is paused, not
  restarted, and carries on afterwards. Unlike Sofa's other background work it doesn't wait for an idle computer:
  on a machine that is never idle it would never run.
"""
import atexit
import hashlib
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

from . import config, loops, machine, media, places, store

DIR = os.path.join(config.DATA_DIR, "ahead")
NEXT = 2                          # episodes queued after the one that needed converting
GB = 1024 ** 3
MAX_TOTAL = 20 * GB
KEEP_FREE = 15 * GB                # unless data/config.json says otherwise (ahead_keep_free_gb)
UNUSED_DAYS = 14
COPY_AUDIO = ("aac", "mp3", "ac3", "eac3")

_lock = threading.Lock()
_wake = threading.Event()
_current = {}                     # the copy being made: {"item", "proc", "progress", "paused"}
_started = []


def _table():
    store.ex("""CREATE TABLE IF NOT EXISTS ahead (
        item TEXT PRIMARY KEY, path TEXT NOT NULL, size INTEGER, mtime INTEGER, height INTEGER NOT NULL,
        state TEXT NOT NULL, why TEXT, who TEXT, added INTEGER NOT NULL, started INTEGER, finished INTEGER,
        used INTEGER, bytes INTEGER, error TEXT)""")


def file_of(item_id):
    return os.path.join(DIR, hashlib.sha1(item_id.encode()).hexdigest()[:20] + ".mp4")


def _stat(path):
    try:
        st = os.stat(path)
        return st.st_size, int(st.st_mtime)
    except OSError:
        return None, None


def _fresh(row, item):
    """The copy is still of this file: the same path, size and time it had when the copy was made."""
    return bool(item) and row["path"] == item["path"] and (row["size"], row["mtime"]) == _stat(item["path"])


def watched(item_id):
    """Watched to the end by anyone in the house."""
    return bool(store.q1("SELECT 1 FROM progress WHERE item = ? AND done = 1", item_id))


def picture_is_why(plan, caps):
    """The device needs this converted because of its picture (not only its sound or its container): the case a copy
    made ahead is for."""
    video = (plan.get("info") or {}).get("video")
    if plan.get("mode") != "transcode" or not video:
        return False
    tall = bool(caps.get("maxh") and (video.get("height") or 0) > caps["maxh"] * 1.1)
    return tall or not media.video_playable(video, caps)


def height_for(item, caps=None):
    """The copy's size: what this computer converts to live (720p on a slow one), never above the device's."""
    info = media.probe(item["path"], cached_only=True) or {}
    src = (info.get("video") or {}).get("height") or 1080
    top = min(machine.max_live_height(), 1080, src)
    if (caps or {}).get("maxh"):
        top = min(top, caps["maxh"])
    return int(top)


def _usb_data():
    """Sofa's data folder is on a removable drive (copies would land there): no copies then."""
    p = os.path.realpath(config.DATA_DIR)
    return places.on_usb(p) or p.startswith(("/Volumes/", "/media/", "/run/media/", "/mnt/"))


# ---------------------------------------------------------------- asking for copies

def _episodes_after(item, library):
    eps = sorted((i for i in list(library.items.values()) if i["kind"] == "episode" and i.get("show_id") == item.get("show_id")),
                 key=lambda i: (i.get("s") or 0, i.get("e") or 0))
    ids = [i["id"] for i in eps]
    return eps[ids.index(item["id"]) + 1:] if item["id"] in ids else []


def enqueue(items, why, who, height):
    """Queue copies of these items (in this order). Returns how many were new."""
    if _usb_data():
        return 0
    _table()
    added = 0
    for item in items:
        if watched(item["id"]):
            continue
        row = store.q1("SELECT * FROM ahead WHERE item = ?", item["id"])
        if row and row["state"] in ("queued", "working") or (row and row["state"] == "ready" and _fresh(row, item)):
            continue
        size, mtime = _stat(item["path"])
        if size is None:
            continue
        store.ex("INSERT OR REPLACE INTO ahead (item, path, size, mtime, height, state, why, who, added) VALUES (?,?,?,?,?,?,?,?,?)",
                 item["id"], item["path"], size, mtime, height, "queued", why, who, int(time.time()))
        added += 1
    if added:
        _wake.set()
    return added


def want_next(item, caps, who, library):
    """An episode that had to be converted live for this device: the next two unwatched ones get copies. Only with
    "Convert new files automatically" on (Server -> Converting), the switch for converting in the background; a Sofa
    Box's own Sofa has it off."""
    if not config.get("auto_convert") or item.get("kind") != "episode" or not item.get("show_id"):
        return 0
    nxt = [e for e in _episodes_after(item, library) if not watched(e["id"])][:NEXT]
    return enqueue(nxt, "next", who, height_for(item, caps))


def want_show(show_id, who, library):
    """Every unwatched episode of a show, in order (made a few at a time, as room allows)."""
    eps = sorted((i for i in list(library.items.values()) if i["kind"] == "episode" and i.get("show_id") == show_id),
                 key=lambda i: (i.get("s") or 0, i.get("e") or 0))
    if not eps:
        return 0
    return enqueue(eps, "show", who, height_for(eps[0], {"maxh": 1080}))


def stop_show(show_id, library):
    """No more copies of this show: the queued ones go, and so do the copies made."""
    _table()
    ids = {i["id"] for i in list(library.items.values()) if i.get("show_id") == show_id}
    n = 0
    for row in store.q("SELECT item FROM ahead"):
        if row["item"] in ids:
            _drop(row["item"])
            n += 1
    return n


def show_state(show_id, library):
    """For the show's page: how many episodes are ready, coming, and whether the whole show was asked for."""
    _table()
    ids = {i["id"] for i in list(library.items.values()) if i.get("show_id") == show_id}
    rows = [r for r in store.q("SELECT item, state, why, bytes FROM ahead") if r["item"] in ids]
    return {"ready": sum(1 for r in rows if r["state"] == "ready"), "coming": sum(1 for r in rows if r["state"] in ("queued", "working")),
            "whole": any(r["why"] == "show" for r in rows), "bytes": sum(r["bytes"] or 0 for r in rows if r["state"] == "ready")}


# ---------------------------------------------------------------- playing

def ready(item, caps, plan=None):
    """The copy's path when this device should play it instead: it would otherwise convert the original live because
    of its picture, the copy is checked and still of this file, and the copy plays as it is here. Else None."""
    plan = plan or media.plan(item, caps)
    if not picture_is_why(plan, caps):
        return None
    _table()
    row = store.q1("SELECT * FROM ahead WHERE item = ? AND state = 'ready'", item["id"])
    path = file_of(item["id"])
    if not row or not _fresh(row, item) or not os.path.isfile(path):
        return None
    if media.plan(dict(item, path=path, ext="mp4"), caps)["mode"] != "direct":
        return None
    return path


def swap(item, caps, burn=None):
    """The item to convert or repackage for this device: the copy where there's one (a sound track picked other than
    the first repackages the copy, not the original), the original when picture subtitles are drawn on."""
    if burn is not None:
        return item
    path = ready(item, caps)
    return dict(item, path=path, ext="mp4") if path else item


def served(item_id):
    """The copy's file, for /media/<id>/ahead (whoever may see the item may play it)."""
    _table()
    row = store.q1("SELECT state FROM ahead WHERE item = ?", item_id)
    path = file_of(item_id)
    if not row or row["state"] != "ready" or not os.path.isfile(path):
        return None
    store.ex("UPDATE ahead SET used = ? WHERE item = ?", int(time.time()), item_id)
    return path


# ---------------------------------------------------------------- room

def _total():
    try:
        return sum(os.path.getsize(os.path.join(DIR, n)) for n in os.listdir(DIR))
    except OSError:
        return 0


def _estimate(info, height):
    from . import encoders
    m = re.match(r"(\d+)(\D*)", encoders.rate(height))
    bps = int(m.group(1)) * (1000000 if m.group(2).upper().startswith("M") else 1000)
    return int((bps + 192000 * max(1, len(info.get("audio") or []))) / 8 * float(info.get("duration") or 3600) * 1.1)


def keep_free():
    try:
        gb = float(config.get("ahead_keep_free_gb"))
    except (TypeError, ValueError):
        return KEEP_FREE
    return int(max(1.0, gb) * GB)


def room_for(nbytes, free=None, total=None):
    os.makedirs(DIR, exist_ok=True)
    free = shutil.disk_usage(DIR).free if free is None else free
    total = _total() if total is None else total
    return free - nbytes >= keep_free() and total + nbytes <= MAX_TOTAL


# ---------------------------------------------------------------- making a copy

def command(src, info, height, out):
    """The ffmpeg command: H.264 8-bit at `height` with the encoder this computer converts live with, every sound
    track in order (AAC where it isn't one every device takes), no subtitles (they come from the original)."""
    video = info.get("video")
    if not video:
        raise ValueError("there's no picture in this file")
    plan = media.encoder_plan(height, live=True, video=video)
    if plan["name"] == "mpeg4":                     # (the last resort: no H.264 encoder here, and a copy no better)
        raise ValueError("this computer has no H.264 encoder")
    cmd = [media.tool("ffmpeg")] + media.steady() + ["-hide_banner", "-loglevel", "error", "-nostdin", "-y"] + plan["before"]
    if os.path.splitext(src)[1].lower()[1:] in media.LOOSE_TIMESTAMPS:
        cmd += ["-fflags", "+genpts"]
    filters = (["yadif"] if video.get("interlaced") else []) + ["scale=-2:'min(ih,%d)'" % height] + plan["last"]
    cmd += plan["decode"] + ["-i", src, "-map", "0:%d" % video["index"]] + plan["codec"] + \
        ["-vf", ",".join(filters), "-profile:v", "high", "-g", "48"]
    first = media.default_audio(info)
    for n, a in enumerate(info.get("audio") or []):
        cmd += ["-map", "0:%d" % a["index"]]
        if a.get("codec") in COPY_AUDIO:
            cmd += ["-c:a:%d" % n, "copy"]
        else:
            ch = min(int(a.get("channels") or 2), 6)
            cmd += ["-c:a:%d" % n, "aac", "-b:a:%d" % n, "%dk" % (96 * ch if ch > 2 else 192), "-ac:a:%d" % n, str(ch)]
        if a.get("lang"):
            cmd += ["-metadata:s:a:%d" % n, "language=%s" % a["lang"]]
        cmd += ["-disposition:a:%d" % n, "default" if a is first else "0"]
    return cmd + ["-dn", "-sn", "-write_tmcd", "0", "-map_chapters", "0", "-max_muxing_queue_size", "4096",
                  "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", "-f", "mp4", out]


def _lowest(cmd):
    """(command, Popen arguments) at the lowest priority the system has. Through `nice`, which becomes ffmpeg (so a
    pause reaches ffmpeg itself), and not preexec_fn: under Apple's own Python 3.9 (what an old Mac runs Sofa with) a
    child started with preexec_fn crashed before it began (SIGSEGV)."""
    if sys.platform == "win32":
        return cmd, {"creationflags": getattr(subprocess, "IDLE_PRIORITY_CLASS", 0x40)}
    nice = shutil.which("nice")
    return ([nice, "-n", "19"] + cmd if nice else cmd), {}


def _pause(proc, on):
    if sys.platform == "win32" or not proc:        # (Windows: idle priority already gives way to everything)
        return
    try:
        proc.send_signal(signal.SIGSTOP if on else signal.SIGCONT)
    except OSError:
        pass


def checked(path, info):
    """The copy plays and is all there: H.264 8-bit, as long as the original (to a second or 1%)."""
    got = media.probe(path) or {}
    v = got.get("video") or {}
    want, have = float(info.get("duration") or 0), float(got.get("duration") or 0)
    if v.get("codec") != "h264" or v.get("pix_fmt") not in media.BROWSER_PIX or "10" in (v.get("profile") or ""):
        return "the copy's picture isn't plain H.264"
    if not want or abs(want - have) > max(1.0, want * 0.01):
        return "the copy is %.0f s long, the original %.0f s" % (have, want)
    return None


def make(row, item, busy=None, tick=0.5):
    """Make one copy (raises on failure). `busy`: whether someone is watching something converted live right now;
    the copy is paused meanwhile."""
    busy = busy or media.busy
    info = media.probe(item["path"])
    if not info:
        raise ValueError("ffprobe couldn't read the file")
    os.makedirs(DIR, exist_ok=True)
    dest = file_of(item["id"])
    part = dest + ".part"
    cmd = command(item["path"], info, row["height"], part)
    total = float(info.get("duration") or 0)
    cmd, extra = _lowest(cmd)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **extra)
    with _lock:
        _current.update(item=item["id"], proc=proc, progress=0.0, paused=False)

    def progress():
        for line in proc.stdout:
            m = re.match(r"out_time_(?:us|ms)=(\d+)", line.strip())
            if m and total:
                with _lock:
                    _current["progress"] = min(0.99, int(m.group(1)) / 1e6 / total)
    reader = threading.Thread(target=progress, daemon=True)
    reader.start()
    err = []
    threading.Thread(target=lambda: err.append(proc.stderr.read()), daemon=True).start()
    try:
        last = None
        while proc.poll() is None:
            wait = bool(busy())
            if wait != _current.get("paused"):
                _pause(proc, wait)
                with _lock:
                    _current["paused"] = wait
            if wait or _current.get("progress") != last:   # paused for someone watching, or ffmpeg moving on
                last = _current.get("progress")
                loops.moving(within=loops.WORK)
            time.sleep(tick)
    finally:
        if proc.poll() is None:
            _pause(proc, False)
            proc.kill()
        reader.join(5)
        with _lock:
            _current.clear()
    if proc.returncode != 0 or not os.path.exists(part):
        if os.path.exists(part):
            os.remove(part)
        raise RuntimeError(((err[0] if err else "") or "ffmpeg stopped").strip().splitlines()[-1][:200])
    why = checked(part, info)
    if why:
        os.remove(part)
        raise RuntimeError(why)
    os.replace(part, dest)
    return os.path.getsize(dest)


# ---------------------------------------------------------------- the worker

def _read(library):
    """The library has been read since Sofa started (until then every episode looks gone: Sofa 1.5.47 dropped the
    whole queue on each start). The lists the last full read saved, shown until then, don't count: files may have come
    and gone since."""
    return bool(getattr(library, "generated", 1)) and getattr(library, "from_saved", False) is not True


def _gone(row, item, now, whole=True):
    """This row's episode has left: it isn't in the library while its file is still there, or the original changed.
    A file that can't be reached at all (a USB drive asleep or unplugged) isn't taken for gone, for two weeks.
    `whole`: the library was last read with its main drive there (back a moment ago, its episodes aren't in it yet)."""
    if places.blocked(row["path"]):
        return False                                 # (the drive it's on isn't there: kept, however long)
    if item:
        return not _fresh(row, item)
    if os.path.exists(row["path"]):
        return whole
    return now - max(row["used"] or 0, row["finished"] or 0, row["added"] or 0) > UNUSED_DAYS * 86400


def _drop(item_id):
    store.ex("DELETE FROM ahead WHERE item = ?", item_id)
    for p in (file_of(item_id), file_of(item_id) + ".part"):
        try:
            os.remove(p)
        except OSError:
            pass


def sweep(library, now=None):
    """Copies no longer wanted go: watched to the end, unplayed for two weeks, an original that changed or left. Files
    with no row (and half-made ones) go too. Returns how many copies went."""
    _table()
    now = now or time.time()
    gone = 0
    if not _read(library):
        return 0
    with _lock:
        making = _current.get("item")
    for row in store.q("SELECT * FROM ahead"):
        if row["item"] == making:
            continue
        item = library.item(row["item"]) if hasattr(library, "item") else library.items.get(row["item"])
        read = getattr(library, "whole", True) or places.place_of(row["path"])       # (its drive is there, and came_back() was)
        stale = row["state"] == "ready" and read and not places.blocked(row["path"]) and now - max(row["used"] or 0, row["finished"] or 0) > UNUSED_DAYS * 86400
        if _gone(row, item, now, getattr(library, "whole", True)) or watched(row["item"]) or stale:
            _drop(row["item"])
            gone += row["state"] == "ready"
    known = {os.path.basename(file_of(r["item"])) for r in store.q("SELECT item FROM ahead WHERE state = 'ready'")}
    try:
        for n in os.listdir(DIR):
            if n not in known and not (making and n == os.path.basename(file_of(making)) + ".part"):
                os.remove(os.path.join(DIR, n))
    except OSError:
        pass
    return gone


def _label(item):
    if item.get("adult"):
        return None
    if item["kind"] == "episode":
        return "%s S%02dE%02d" % (item.get("show_name") or "", item.get("s") or 0, item.get("e") or 0)
    return item.get("title") or os.path.basename(item["path"])


def came_back(seconds):
    """The main library's drive was away this long: its copies couldn't be played meanwhile, so the time doesn't count."""
    _table()
    now = int(time.time())
    for row in store.q("SELECT item, path, used, finished FROM ahead WHERE state = 'ready'"):
        if places.place_of(row["path"]) is None:
            store.ex("UPDATE ahead SET used = ? WHERE item = ?",
                     min(now, int(max(row["used"] or 0, row["finished"] or 0) + seconds)), row["item"])


def run_once(library, busy=None):
    """The next copy that has room, made now. Returns the item id made (or that failed), or None."""
    _table()
    if not _read(library):
        return None
    for row in store.q("SELECT * FROM ahead WHERE state = 'queued' ORDER BY added, rowid"):
        item = library.item(row["item"]) if hasattr(library, "item") else library.items.get(row["item"])
        if _gone(row, item, time.time(), getattr(library, "whole", True)) or watched(row["item"]):
            _drop(row["item"])
            continue
        if not item or places.blocked(row["path"]):  # (its drive is away: later)
            continue
        info = media.probe(item["path"]) or {}
        if not room_for(_estimate(info, row["height"])):
            store.ex("UPDATE ahead SET error = ? WHERE item = ?", "waiting for room", row["item"])
            continue
        store.ex("UPDATE ahead SET state = 'working', started = ?, error = NULL WHERE item = ?", int(time.time()), row["item"])
        try:
            size = make(row, item, busy)
            store.ex("UPDATE ahead SET state = 'ready', finished = ?, bytes = ? WHERE item = ?", int(time.time()), size, row["item"])
            label = _label(item)
            if label:
                store.log("convert", "A copy of %s is ready for TVs that can't play it as it is" % label)
        except Exception as exc:
            if places.blocked(row["path"]):          # its drive went meanwhile: again when it's back
                store.ex("UPDATE ahead SET state = 'queued', started = NULL WHERE item = ?", row["item"])
                return None
            store.ex("UPDATE ahead SET state = 'failed', finished = ?, error = ? WHERE item = ?", int(time.time()), str(exc)[:200], row["item"])
            if _label(item):
                store.log("error", "Couldn't make a copy of %s for the TV: %s" % (_label(item), exc))
            else:
                store.log_private("error", "Couldn't make a copy of a private video for the TV: %s" % exc)
        return row["item"]
    return None


def may_run():
    """Not while Sofa's converter has a file in hand (one heavy job at a time). Only that: the converter also keeps a
    note while it waits for an idle computer, and on a computer that's never idle (an iMac serving a website) that
    note is there all day: taken for "converting", it kept every copy from starting."""
    try:
        from . import optimize
        if optimize._current.get("path"):
            return False
    except Exception:
        pass
    return bool(media.tool("ffmpeg")) and not _usb_data()


def _loop(library):
    swept = 0.0
    while True:
        loops.moving(within=300 + loops.WORK)
        if time.time() - swept > 300:
            try:
                sweep(library)
            except Exception as exc:
                store.log("error", "Tidying the copies made ahead: %s" % exc)
            swept = time.time()
        made = None
        if may_run():
            try:
                made = run_once(library)
            except Exception as exc:
                store.log("error", "Copies made ahead: %s" % exc)
        if made is None:
            _wake.wait(120)
            _wake.clear()


def status():
    """For the Server page (Converting): ready copies and their size, what's coming, the one being made."""
    _table()
    rows = store.q("SELECT state, error, bytes FROM ahead")
    with _lock:
        cur = {k: _current.get(k) for k in ("item", "progress", "paused")}
    return {"ready": sum(1 for r in rows if r["state"] == "ready"),
            "bytes": sum(r["bytes"] or 0 for r in rows if r["state"] == "ready"),
            "queued": sum(1 for r in rows if r["state"] == "queued"),
            "waiting_room": sum(1 for r in rows if r["state"] == "queued" and r["error"] == "waiting for room"),
            "failed": sum(1 for r in rows if r["state"] == "failed"),
            "making": bool(cur["item"]), "progress": cur["progress"], "paused": bool(cur["paused"]),
            "on_usb": _usb_data(), "keep_free_gb": round(keep_free() / GB, 1)}


def _stop_at_exit():
    with _lock:
        proc = _current.get("proc")
    if proc and proc.poll() is None:
        _pause(proc, False)
        proc.kill()


def start(library):
    if _started:
        return
    _started.append(1)
    _table()
    store.ex("UPDATE ahead SET state = 'queued' WHERE state = 'working'")   # (Sofa stopped while one was being made)
    atexit.register(_stop_at_exit)
    loops.start("ahead", _loop, library)
