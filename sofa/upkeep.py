"""Keeping Sofa's own files from growing for ever: what's left of videos that are gone, and the server's log.

Sofa runs for months. Pictures above the seek bar, hover previews and what was read of each file are kept under the
file's path, size and date, so a video that was moved, converted or deleted left them behind for good. (On a
household's iMac half of what Sofa had saved about files was about files that weren't there any more.) Once a day:

- seek-bar pictures, hover previews and saved readings whose video has been gone for GONE_DAYS in a row are removed.
  A drive that's unplugged for a week keeps its own: the days start when Sofa first misses the video;
- pictures sized for screens and subtitles taken out of videos go when nothing has asked for them in UNUSED_DAYS.

Once an hour the server's log is looked at: past LOG_MOST its end is kept beside it (sofa.log.1) and it starts empty.

While the main library's drive is away nothing is judged at all, and what was last used before it went counts as used
that much later once it's back (came_back()).

All of it is made again when it's needed. Nothing outside data/ is ever touched.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time

from . import artwork, config, loops, media, places, previews, store, trickplay

GONE_DAYS = 14
UNUSED_DAYS = 60
HOUR, DAY = 3600, 86400
LOG_MOST, LOG_KEPT = 10 * 2**20, 2 * 2**20
MISSED = os.path.join(config.DATA_DIR, "cache", "missed.json")     # what's left behind -> when Sofa first missed its video


def _size(path):
    if os.path.isdir(path):
        return sum(_size(os.path.join(path, n)) for n in os.listdir(path))
    return os.path.getsize(path)


def _listed(folder):
    try:
        return os.listdir(folder)
    except OSError:
        return []


def _left_behind(library):
    """{name: how to remove it (returns the bytes freed)} of what belongs to no video that's there now."""
    paths = [i["path"] for i in list(library.items.values()) if i.get("path")]
    if not paths:
        return None                                      # (no library to compare with: nothing is judged)
    out = {}

    def files(folder, names, there):
        for n, key in names:
            if key in there:
                continue

            def gone(path=os.path.join(folder, n)):
                freed = _size(path)
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                return freed
            out[os.path.basename(folder) + "/" + n] = gone

    # (names Sofa gave them only: the marks beside them, and anything else, stay)
    files(trickplay.CACHE, [(n, n[:20]) for n in _listed(trickplay.CACHE) if re.match(r"[0-9a-f]{20}(\.part)?$", n)],
          {trickplay._key(p) for p in paths})
    files(previews.CACHE, [(n, n[:20]) for n in _listed(previews.CACHE) if re.match(r"[0-9a-f]{20}\b.*\.mp4$", n)],
          {previews._key(p) for p in paths})
    there = set(paths)
    for row in store.q("SELECT path FROM probes"):
        path = row["path"]
        if path not in there and not os.path.exists(path):          # (no names of files in MISSED)
            out["read/" + hashlib.sha1(path.encode("utf-8", "surrogatepass")).hexdigest()[:20]] = \
                lambda path=path: store.ex("DELETE FROM probes WHERE path = ?", path) and 0
    return out


def left_behind(library, now=None):
    """Remove what has belonged to no video for GONE_DAYS. {"count", "bytes"}."""
    now = now or time.time()
    done = {"count": 0, "bytes": 0}
    if not library.generated or library.from_saved is True or library.scanning:
        return done                                      # (the folders haven't been read yet)
    if not getattr(library, "whole", True) or places.away():
        return done                                      # (read without the main library's drive)
    found = _left_behind(library)
    if found is None:
        return done
    try:
        with open(MISSED, encoding="utf-8") as f:
            before = json.load(f)
        since = {k: min(float(before[k]), now) for k in found if k in before}
    except (OSError, ValueError, TypeError):
        since = {}
    kept = {}
    for name, remove in found.items():
        first = since.get(name, now)
        if now - first < GONE_DAYS * DAY:
            kept[name] = first
            continue
        try:
            done["bytes"] += remove() or 0
            done["count"] += 1
        except OSError:
            kept[name] = first                           # (in use, or can't be removed: tomorrow)
    part = MISSED + ".part"
    os.makedirs(os.path.dirname(MISSED), exist_ok=True)
    with open(part, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    os.replace(part, MISSED)
    return done


def unused(now=None):
    """Remove sized pictures and taken-out subtitles nobody asked for in UNUSED_DAYS (media.used marks each use)."""
    now = now or time.time()
    done = {"count": 0, "bytes": 0}
    if places.away():
        return done                                      # (nobody could ask for them)
    for folder in (artwork.CACHE, media.subs_dir()):
        for n in _listed(folder):
            path = os.path.join(folder, n)
            try:
                st = os.stat(path)
                if os.path.isfile(path) and now - st.st_mtime > (1 if ".part." in n else UNUSED_DAYS) * DAY:
                    os.remove(path)
                    done["count"] += 1
                    done["bytes"] += st.st_size
            except OSError:
                pass
    return done


def came_back(seconds):
    """The main library's drive was away this long: its pictures and subtitles couldn't be asked for meanwhile, so the
    time doesn't count (unused())."""
    if seconds < DAY:
        return
    now = time.time()
    for folder in (artwork.CACHE, media.subs_dir()):
        for n in _listed(folder):
            path = os.path.join(folder, n)
            try:
                st = os.stat(path)
                os.utime(path, (st.st_atime, min(now, st.st_mtime + seconds)))
            except OSError:
                pass


def _only_adds(path):
    """The server's own output goes to the file at `path`, always to its end: it can be emptied under it. (A program
    that writes at a place of its own would leave a hole as long as what was there.)"""
    if os.name == "nt":
        return True                                      # (the Sofa app opens it so: winapp.open_append)
    import fcntl
    try:
        fd = sys.__stdout__.fileno()
        return os.path.samestat(os.fstat(fd), os.stat(path)) and bool(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_APPEND)
    except (OSError, ValueError, AttributeError):
        return False


def trim_log(path=None):
    """A log past LOG_MOST: its last LOG_KEPT go to sofa.log.1 (in place of the one before) and it starts empty."""
    path = path or os.path.join(config.DATA_DIR, "sofa.log")
    try:
        size = os.path.getsize(path)
        if size <= LOG_MOST or not _only_adds(path):
            return False
        with open(path, "rb") as f:
            f.seek(size - LOG_KEPT)
            f.readline()                                 # (from a whole line on)
            end = f.read()
        part = path + ".1.part"
        with open(part, "wb") as f:
            f.write(end)
        os.replace(part, path + ".1")
        os.truncate(path, 0)
        return True
    except OSError as exc:
        print("Shortening the server's log: %r" % (exc,), flush=True)
        return False


def daily(library, now=None):
    a, b = left_behind(library, now), unused(now)
    count, size = a["count"] + b["count"], a["bytes"] + b["bytes"]
    if count:
        store.log("settings", "Tidied up %d of Sofa's own files and notes about videos that are gone or not used any more (%d MB)"
                  % (count, round(size / 1e6)))
    return count


def _loop(library):
    day = time.time() - DAY + HOUR                       # (the first look an hour or two after starting)
    while True:
        loops.moving(within=HOUR + loops.WORK)
        time.sleep(HOUR)
        trim_log()
        if time.time() - day >= DAY and library.generated and library.from_saved is not True and not library.scanning:
            day = time.time()
            daily(library)


def start(library):
    loops.start("upkeep", _loop, library)
