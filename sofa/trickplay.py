"""Scrubbing previews: the little pictures above the seek bar.

For each video Sofa makes a few contact sheets: one frame every 10 seconds,
240 px wide, 10 x 10 frames per JPEG (so one sheet covers about 16 minutes).
Only keyframes are decoded, which makes this quick: a few seconds per episode
on a Mac with Apple silicon. Sheets live in data/cache/trickplay; the media
folders are never touched.

Videos someone starts playing come first; the rest of the library is done
slowly in the background when nobody is watching.

A Roku's player wants the same pictures as one file of its own kind (BIF: an
index, then each picture as a JPEG). It's cut from the sheets when a Roku plays
the video, and only the last few are kept.
"""
import glob
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import threading
import time

from . import config, loops, machine, media, store

CACHE = os.path.join(config.DATA_DIR, "cache", "trickplay")
INTERVAL, COLS, ROWS, WIDTH = 10, 8, 8, 320
VERSION = "v2"           # sharper, bigger pictures than v1 (240 px): old sheets are made again
RIGHT = "resized-right"  # (a file in CACHE) the sheets there were made by an ffmpeg that resizes right
BIF_KEPT = 30            # Roku's files: a few MB each, and seconds to make again
_urgent = []
_lock = threading.Lock()
_bif_lock = threading.Lock()        # one made at a time
_bif_failed = set()                 # folders whose sheets this ffmpeg couldn't cut up (not tried at every play)
_wake = threading.Event()
_failed = set()


def _key(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return hashlib.sha1(("%s|%s|%d|%d" % (VERSION, path, st.st_size, int(st.st_mtime))).encode()).hexdigest()[:20]


def folder(item):
    k = _key(item["path"])
    return os.path.join(CACHE, k) if k else None


def meta(item):
    d = folder(item)
    try:
        with open(os.path.join(d, "meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return None


def sheet(item, n):
    d = folder(item)
    p = os.path.join(d, "sheet%03d.jpg" % n) if d else None
    return p if p and os.path.isfile(p) else None


def want(item):
    """Someone is watching this: make its sheets next."""
    if not config.get("trickplay") or meta(item) or item["path"] in _failed:
        return
    with _lock:
        if item["path"] not in [i["path"] for i in _urgent]:
            _urgent.append(item)
    _wake.set()


def make(item):
    info = media.probe(item["path"]) or {}
    video, duration = info.get("video") or {}, info.get("duration") or 0
    if not video.get("width") or duration < 60:
        _failed.add(item["path"])        # (too short, or no picture: not picked again every second, before all the others)
        return False
    height = max(2, int(round(WIDTH * video["height"] / video["width"] / 2)) * 2)
    out = folder(item)
    tmp = out + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    cmd = ["nice", "-n", "15", media.tool("ffmpeg")] + media.steady() + ["-hide_banner", "-loglevel", "error", "-nostdin", "-skip_frame", "nokey",
           "-i", item["path"], "-an", "-sn", "-dn", "-vf",
           "fps=1/%d,scale=%d:%d:flags=lanczos,tile=%dx%d" % (INTERVAL, WIDTH, height, COLS, ROWS), "-q:v", "3", "-start_number", "0",
           os.path.join(tmp, "sheet%03d.jpg")]
    try:
        subprocess.run(cmd, capture_output=True, timeout=1800, check=True)
    except (OSError, subprocess.SubprocessError):
        shutil.rmtree(tmp, ignore_errors=True)
        _failed.add(item["path"])
        return False
    sheets = sorted(n for n in os.listdir(tmp) if n.endswith(".jpg"))
    if not sheets:
        shutil.rmtree(tmp, ignore_errors=True)
        _failed.add(item["path"])
        return False
    with open(os.path.join(tmp, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"interval": INTERVAL, "cols": COLS, "rows": ROWS, "w": WIDTH, "h": height,
                   "count": int(math.ceil(duration / INTERVAL)), "sheets": len(sheets)}, f)
    shutil.rmtree(out, ignore_errors=True)
    os.rename(tmp, out)
    return True


def _bif_head(sizes, interval):
    """A BIF file up to its first picture: the magic, version 0, how many, milliseconds between two, and the index."""
    n = len(sizes)
    at = 64 + 8 * (n + 1)
    index = []
    for i, size in enumerate(sizes):
        index.append(struct.pack("<II", i, at))
        at += size
    return (b"\x89BIF\r\n\x1a\n" + struct.pack("<III", 0, n, interval * 1000) + bytes(44)
            + b"".join(index) + struct.pack("<II", 0xFFFFFFFF, at))


def _cut(folder_, info):
    """Every picture on the sheets, in order, as JPEGs; None when ffmpeg can't (`untile` came with ffmpeg 4.4)."""
    exe = media.tool("ffmpeg")
    if not exe:
        return None
    cmd = ["nice", "-n", "15", exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-i", os.path.join(folder_, "sheet%03d.jpg"),
           "-vf", "untile=%dx%d" % (info["cols"], info["rows"]), "-c:v", "mjpeg", "-q:v", "5", "-f", "image2pipe", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, timeout=300, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    parts = raw.split(b"\xff\xd9\xff\xd8")            # (one picture's end, the next one's start)
    if len(parts) != info["sheets"] * info["cols"] * info["rows"]:
        return None
    last = len(parts) - 1
    return [(b"\xff\xd8" if i else b"") + p + (b"\xff\xd9" if i < last else b"") for i, p in enumerate(parts)]


def bif(item):
    """The video's pictures as a Roku's BIF file (its path), cut from the sheets if it isn't there yet; else None."""
    with _bif_lock:
        info, d = meta(item), folder(item)
        if not info or d in _bif_failed:
            return None
        path = os.path.join(d, "roku.bif")
        if os.path.isfile(path):
            os.utime(path)                          # (used now: among the last to go)
            return path
        pictures = _cut(d, info)
        if not pictures:
            _bif_failed.add(d)
            return None
        pictures = pictures[:info["count"]]         # (the last sheet's empty places aren't pictures)
        with open(path + ".part", "wb") as f:
            f.write(_bif_head([len(p) for p in pictures], info["interval"]))
            f.writelines(pictures)
        os.replace(path + ".part", path)
        _drop_old_bifs()
        return path


def _drop_old_bifs():
    made = []
    for p in glob.glob(os.path.join(CACHE, "*", "roku.bif")):
        try:
            made.append((os.path.getmtime(p), p))
        except OSError:
            pass
    for _at, p in sorted(made, reverse=True)[BIF_KEPT:]:
        try:
            os.remove(p)
        except OSError:
            pass                                    # (being read, on Windows: next time)


def bif_from(path, seconds):
    """The same file for a stream that starts `seconds` into the video: its first picture is the nearest one there."""
    with open(path, "rb") as f:
        _version, n, unit = struct.unpack("<III", f.read(20)[8:])
        f.seek(64)
        places = [at for _i, at in struct.iter_unpack("<II", f.read(8 * (n + 1)))]
        first = max(0, min(n - 1, int(seconds * 1000 / unit + 0.5)))
        f.seek(places[first])
        pictures = f.read()
    sizes = [b - a for a, b in zip(places[first:], places[first + 1:])]
    return _bif_head(sizes, unit // 1000) + pictures


def want_bif(item):
    """A Roku is about to play this: have its file ready (made beside the answer, not before it)."""
    d = folder(item)
    if meta(item) and d not in _bif_failed and not os.path.isfile(os.path.join(d, "roku.bif")):
        threading.Thread(target=bif, args=(item,), daemon=True).start()


def _next(library):
    with _lock:
        if _urgent:
            return _urgent.pop(0)
    if media.should_wait() or not machine.heavy_ok():       # gentle mode: ahead of time only in the quiet hours
        return None
    for item in list(library.items.values()):
        if item["kind"] in ("episode", "movie") and item["path"] not in _failed and not meta(item):
            return item
    return None


def again_if_striped():
    """Once, on a computer whose ffmpeg drew lines across what it resized (media.steady): the sheets made before Sofa
    knew are thrown away, and made again in the background and for whatever is played. True when they were."""
    stamp = os.path.join(CACHE, RIGHT)
    if os.path.exists(stamp) or not media.tool("ffmpeg"):
        return False
    striped = media.striped()
    if striped is None:                             # (ffmpeg didn't answer: asked again at the next start)
        return False
    os.makedirs(CACHE, exist_ok=True)
    if striped:
        for n in os.listdir(CACHE):
            if os.path.isdir(os.path.join(CACHE, n)):
                shutil.rmtree(os.path.join(CACHE, n), ignore_errors=True)
        store.log("settings", "The pictures above the seek bar are being made again: this computer's ffmpeg drew lines across them.")
    open(stamp, "w").close()
    return striped


def _loop(library):
    try:
        again_if_striped()
    except Exception as exc:
        store.log("error", "Scrubbing previews: %s" % exc)
    time.sleep(60)
    while True:
        loops.moving(within=300 + loops.WORK)
        item = _next(library) if config.get("trickplay") and media.tool("ffmpeg") else None
        if not item:
            _wake.wait(300)
            _wake.clear()
            continue
        try:
            make(item)
        except Exception as exc:
            _failed.add(item["path"])
            store.log("error", "Scrubbing previews for %s: %s" % (item.get("title") or item["id"], str(exc)[:150]))
        time.sleep(1)


def start(library):
    stamp = os.path.join(CACHE, VERSION)
    if not os.path.exists(stamp):                      # sheets from an older version: make them again
        shutil.rmtree(CACHE, ignore_errors=True)
        os.makedirs(CACHE, exist_ok=True)
        open(stamp, "w").close()
    loops.start("trickplay", _loop, library)
