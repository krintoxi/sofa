"""Hover previews: a short clip of a video that plays when you point at its card (and, bigger, in the banner
on Home and as a title's trailer when there's nothing better).

Each clip is three 3-second moments (about a fifth, half way and two thirds in, so no
opening logos or credits), 360 px tall, H.264, with the video's sound (stereo AAC, each moment
fading in and out), about 400 KB. The sound plays unless it's turned off (the speaker button on the
banner and trailers; one setting for all). Clips live in data/cache/previews; the media folders are
never touched.

A clip is made the first time someone points at a card (a second or two), and in the
background for every movie and the first episode of every show, when nobody is
watching something Sofa has to convert.
"""
import hashlib
import os
import subprocess
import threading
import time

from . import config, loops, machine, media, store

CACHE = os.path.join(config.DATA_DIR, "cache", "previews")
VERSION = "v3"                                # v2: made with x264; v3: with sound
RIGHT = "resized-right"                       # (a file in CACHE) the clips there were made by an ffmpeg that resizes right
HEIGHT, HD_HEIGHT, PART = 360, 720, 3.0       # HD: for the big banner on Home
_urgent = []
_lock = threading.Lock()
_making = set()
_failed = set()
_slots = threading.Semaphore(2)     # clips made while someone waits; more than that waits for the background
_wake = threading.Event()


def _key(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return hashlib.sha1(("%s|%s|%d|%d" % (VERSION, path, st.st_size, int(st.st_mtime))).encode()).hexdigest()[:20]


def _name(path, hd=False):
    k = _key(path)
    return (k + ("-hd" if hd else "") + ".mp4") if k else None


def clip(item, hd=False):
    """The finished clip for `item`, or None."""
    n = _name(item["path"], hd)
    p = os.path.join(CACHE, n) if n else None
    return p if p and os.path.isfile(p) else None


def _moments(duration):
    if duration >= 60:
        return [(duration * f, PART) for f in (0.2, 0.45, 0.7)]
    if duration >= 15:
        return [(duration * 0.3, min(8.0, duration * 0.5))]
    return [(0.0, 6.0)]


def make(item, background=False, hd=False):
    """Make the clip for `item` now. True when there is one."""
    if clip(item, hd):
        return True
    path = item["path"]
    exe = media.tool("ffmpeg")
    job = path + ("|hd" if hd else "")
    if not exe or job in _failed:
        return False
    with _lock:
        if job in _making:
            return False
        _making.add(job)
    try:
        info = media.probe(path) or {}
        if not info.get("video"):
            _failed.add(job)
            return False
        parts = _moments(info.get("duration") or 0)
        cmd = ["nice", "-n", "15" if background else "5", exe] + media.steady() + ["-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
        for at, length in parts:
            cmd += ["-ss", "%.2f" % at, "-t", "%.2f" % length, "-i", path]
        height = min(HD_HEIGHT if hd else HEIGHT, (info["video"].get("height") or HEIGHT) // 2 * 2)
        chains = ["[%d:v:0]scale=-2:%d:flags=bicubic,setsar=1,fps=24,format=yuv420p[v%d]" % (n, height, n)
                  for n in range(len(parts))]
        # its sound: each moment's, in stereo, fading in and out so the jumps between moments don't snap
        sound = chains + ["[%d:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                          "afade=t=in:st=0:d=0.2,afade=t=out:st=%.2f:d=0.35[a%d]" % (n, max(0.0, length - 0.35), n)
                          for n, (_at, length) in enumerate(parts)]
        with_sound = (";".join(sound) + ";" + "".join("[v%d][a%d]" % (n, n) for n in range(len(parts))) +
                      "concat=n=%d:v=1:a=1[out][aout]" % len(parts), ["-map", "[out]", "-map", "[aout]", "-c:a", "aac", "-b:a", "96k", "-sn", "-dn"])
        silent = (";".join(chains) + ";" + "".join("[v%d]" % n for n in range(len(parts))) +
                  "concat=n=%d:v=1:a=0[out]" % len(parts), ["-map", "[out]", "-an", "-sn", "-dn"])
        if "libx264" in media.encoders():
            enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "25" if hd else "28"]      # small clips: x264 is cheap and always right
        else:
            enc = ["-c:v", "h264_videotoolbox", "-allow_sw", "1", "-b:v", "2600k" if hd else "700k"]
        os.makedirs(CACHE, exist_ok=True)
        dest = os.path.join(CACHE, _name(path, hd))
        tmp = dest + ".part.mp4"
        try:
            for n, (graph, maps) in enumerate([with_sound, silent] if info.get("audio") else [silent]):
                try:                                  # (sound it can't read: the clip without it)
                    subprocess.run(cmd + ["-filter_complex", graph] + maps + enc + ["-movflags", "+faststart", tmp],
                                   capture_output=True, timeout=120, check=True)
                    break
                except subprocess.CalledProcessError:
                    if n or not info.get("audio"):
                        raise
            if os.path.getsize(tmp) < 1000:
                raise OSError("empty clip")
            os.replace(tmp, dest)
            return True
        except (OSError, subprocess.SubprocessError) as exc:
            _failed.add(job)
            err = getattr(exc, "stderr", None)
            why = (err.decode("utf-8", "replace").strip().splitlines() or [""])[-1] if err else str(exc)
            if item.get("adult"):
                store.log_private("error", "Couldn't make a hover preview for a private video")
            else:
                store.log("error", "Couldn't make a hover preview for %s: %s" % (os.path.basename(path), why[:150]))
            return False
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    finally:
        with _lock:
            _making.discard(job)


def for_request(item, hd=False):
    """A clip for someone pointing at a card (or the banner on Home) right now: made on the spot if
    a slot is free, otherwise queued for the background (the next time it's there). Path or None."""
    found = clip(item, hd)
    if found or not config.get("previews"):
        return found
    if not _slots.acquire(blocking=False):
        want(item, hd)
        return None
    try:
        return clip(item, hd) if make(item, hd=hd) else None
    finally:
        _slots.release()


def want(item, hd=False):
    with _lock:
        if (item["path"], hd) not in [(i["path"], h) for i, h in _urgent]:
            _urgent.append((item, hd))
    _wake.set()


def _wanted(library):
    """Every movie, and the first episode of every show (what a show's card previews)."""
    lib = library.public(adult=True)
    out = [library.item(m["id"]) for m in lib["movies"] + lib["adult"]["movies"]]
    for show in lib["shows"] + lib["adult"]["shows"]:
        seasons = [s for s in show["seasons"] if s["episodes"]]
        regular = [s for s in seasons if s["n"] > 0] or seasons
        if regular:
            out.append(library.item(regular[0]["episodes"][0]["id"]))
    return [i for i in out if i]


def _prune(library):
    """Clips of videos that are gone for good (a week, so an unplugged drive doesn't count)."""
    keep = {_key(i["path"]) for i in list(library.items.values())}
    if not keep:
        return
    try:
        names = os.listdir(CACHE)
    except OSError:
        return
    for n in names:
        p = os.path.join(CACHE, n)
        try:
            if n.endswith(".mp4") and n[:-4].split("-")[0] not in keep and time.time() - os.path.getmtime(p) > 7 * 86400:
                os.remove(p)
        except OSError:
            pass


def _next(library):
    with _lock:
        if _urgent:
            return _urgent.pop(0)
    if media.should_wait() or not machine.heavy_ok():       # gentle mode: ahead of time only in the quiet hours
        return None
    for item in _wanted(library):
        if item["path"] not in _failed and not clip(item):
            return item, False
    return None


def again_if_striped():
    """Once, on a computer whose ffmpeg drew lines across what it resized (media.steady): the clips made before Sofa
    knew are thrown away, and made again as they're asked for and in the background. True when they were."""
    stamp = os.path.join(CACHE, RIGHT)
    if os.path.exists(stamp) or not media.tool("ffmpeg"):
        return False
    striped = media.striped()
    if striped is None:                             # (ffmpeg didn't answer: asked again at the next start)
        return False
    os.makedirs(CACHE, exist_ok=True)
    if striped:
        for n in os.listdir(CACHE):
            if n.endswith(".mp4"):
                try:
                    os.remove(os.path.join(CACHE, n))
                except OSError:
                    pass
        store.log("settings", "Hover previews are being made again: this computer's ffmpeg drew lines across them.")
    open(stamp, "w").close()
    return striped


def _loop(library):
    try:
        again_if_striped()
    except Exception as exc:
        store.log("error", "Hover previews: %s" % exc)
    time.sleep(90)                  # let the library be read first
    pruned = 0
    while True:
        loops.moving(within=300 + loops.WORK)
        item = None
        try:
            if config.get("previews") and media.tool("ffmpeg") and library.generated \
                    and getattr(library, "from_saved", False) is not True:     # (read since starting)
                if time.time() - pruned > 86400 and not library.scanning:
                    _prune(library)
                    pruned = time.time()
                item = _next(library)
        except Exception as exc:
            store.log("error", "Hover previews: %s" % exc)
        if not item:
            _wake.wait(300)
            _wake.clear()
            continue
        make(item[0], background=True, hd=item[1])
        time.sleep(1)


def status(library):
    wanted = _wanted(library)
    return {"made": sum(1 for i in wanted if clip(i)), "wanted": len(wanted), "on": bool(config.get("previews"))}


def start(library):
    loops.start("previews", _loop, library)
