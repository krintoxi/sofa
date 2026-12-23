"""Converting files for good, on the server itself.

Live conversion (media.py) adapts a file every time it's played. For MKV, AVI and
friends it's better to convert once: the result plays directly everywhere, seeks
instantly and costs nothing afterwards. This queue does that in the background,
one file at a time, giving way whenever someone is watching something that needs
live conversion.

* H.264 (8-bit) and HEVC video are copied as they are (fast, no quality loss).
  Anything else (XviD, MPEG-2, VC-1, 10-bit H.264) is re-encoded with the graphics
  chip's encoder where this computer has one that works (sofa/encoders.py), or x264.
  A file the chip's encoder gives up on is converted again by the processor.
* The first sound track becomes AAC stereo so every device can play it; Dolby
  Digital tracks are kept alongside for Apple TVs and receivers.
* Text subtitles stay inside the MP4. Picture subtitles (Blu-ray PGS) can't, and
  are dropped; the original keeps them.
* The new MP4 is checked (same length) before the original is moved to
  "Converted Originals" (or deleted, if the admin chose that).
* A file waits while its disk hasn't the room for the new MP4 beside it and the
  floor Sofa keeps free for everything else (the one copies made ahead keep).
* A conversion that didn't work is tried once more by each newer Sofa (at most
  three tries in all), when converting automatically is on.

Watch progress is tied to what an item is, not its file name, so nobody loses
their place.
"""
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time

from . import __version__ as VERSION
from . import ahead, config, encoders, fileops, loops, machine, media, naming, places, store

VIDEO_KINDS = ("episode", "movie", "extra", "musicvideo")
COPY_AUDIO = ("aac", "mp3", "ac3", "eac3")
TEXT_SUBS = ("subrip", "ass", "ssa", "webvtt", "mov_text", "text")
_wake = threading.Event()
_current = {}           # the conversion in progress: {"path", "progress", "proc"}
_lock = threading.Lock()


_columns = []


def _table():
    store.ex("""CREATE TABLE IF NOT EXISTS conversions (
        path TEXT PRIMARY KEY, item TEXT, title TEXT, state TEXT NOT NULL, added INTEGER NOT NULL,
        started INTEGER, finished INTEGER, error TEXT, before INTEGER, after INTEGER, how TEXT)""")
    if not _columns:
        # "redo": convert again from the original kept aside (0.7); "tries", "tried_with": how often it didn't work,
        # and the last Sofa that tried (1.5.52)
        for column in ("redo TEXT", "tries INTEGER", "tried_with TEXT"):
            try:
                store.ex("ALTER TABLE conversions ADD COLUMN " + column)
            except sqlite3.OperationalError:
                pass
        _columns.append("redo")


# ---------------------------------------------------------------- what to convert

def candidates(library):
    """Library videos that don't play as-is on an ordinary browser or TV (needs probes; unprobed files are skipped)."""
    out = []
    for item in list(library.items.values()):
        if item["kind"] not in VIDEO_KINDS or places.on_usb(item["path"]):    # (a USB drive is never changed)
            continue
        info = media.probe(item["path"], cached_only=True)
        if info is None and item["ext"] in ("mp4", "m4v"):
            continue
        if info is None or media.needs_conversion(item):
            out.append(item)
    return out


PRIVATE = "Private video"


def label(item):
    if item.get("adult"):
        return PRIVATE
    if item["kind"] == "episode":
        return "%s S%02dE%02d" % (item.get("show_name") or "", item["s"], item["e"])
    return item.get("title") or os.path.basename(item["path"])


_asked = set()       # files someone asked for (not the automatic pick): converted even outside the quiet hours


def enqueue(items, reason="requested"):
    _table()
    added = 0
    for item in items:
        if places.on_usb(item["path"]):
            continue
        if reason != "automatic":
            _asked.add(item["path"])
        row = store.q1("SELECT state FROM conversions WHERE path = ?", item["path"])
        if row and row["state"] in ("queued", "working", "done"):
            continue
        store.ex("INSERT OR REPLACE INTO conversions (path, item, title, state, added) VALUES (?,?,?,?,?)",
                 item["path"], item["id"], label(item), "queued", int(time.time()))
        added += 1
    if added:
        store.log("convert", "%d file(s) queued for converting to MP4 (%s)" % (added, reason))
        _wake.set()
    return added


def auto_enqueue(library):
    """After a scan: queue new files that need it, when the admin has switched automatic converting on."""
    if not config.get("auto_convert") or not media.tool("ffmpeg"):
        return 0
    _table()
    known = {r["path"] for r in store.q("SELECT path FROM conversions")}
    return enqueue([i for i in candidates(library) if i["path"] not in known], "automatic")


def path_of(rid):
    """The file behind a queue row number (the page refers to rows by number, not by file path)."""
    _table()
    row = store.q1("SELECT path FROM conversions WHERE rowid = ?", int(rid))
    return row["path"] if row else None


def cancel(path):
    _table()
    store.ex("DELETE FROM conversions WHERE path = ? AND state IN ('queued', 'failed')", path)
    with _lock:
        if _current.get("path") == path and _current.get("proc"):
            _current["cancelled"] = True
            _current["proc"].kill()


# ---------------------------------------------------------------- converting again (damaged by VideoToolbox)

_redo = {}


def _made_with_videotoolbox(path):
    try:
        out = subprocess.run([media.tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream_tags=encoder", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError, TypeError):
        return False
    return "videotoolbox" in out.lower()


def damaged_redo():
    """On a Mac where VideoToolbox draws lines across the picture: find the MP4s Sofa made with it whose
    originals it kept (Converted Originals), and queue them to be converted again from those."""
    if _redo.get("running"):
        return False
    _redo.update(running=True, found=0)

    def run():
        try:
            _table()
            homes = [(config.path("originals"), places.main_base())] + \
                [(os.path.join(p["path"], "Converted Originals"), p["path"]) for p in places.extra() if places.connected(p)]
            for kept_root, home in homes:
                for folder, _dirs, files in os.walk(kept_root):
                    for name in files:
                        if name.startswith(".") or name.endswith(".older.mp4") or os.path.splitext(name)[1].lower() not in naming.VIDEO_EXT:
                            continue
                        kept = os.path.join(folder, name)
                        path = os.path.join(home, os.path.relpath(kept, kept_root))       # where it was in the library
                        mp4 = os.path.splitext(path)[0] + ".mp4"
                        if path == mp4 or not os.path.exists(mp4) or not _made_with_videotoolbox(mp4):
                            continue
                        row = store.q1("SELECT state FROM conversions WHERE path = ?", path)
                        if row and row["state"] in ("queued", "working"):
                            continue
                        private = any(path.startswith(r + os.sep) for _key, r in places.roots("adult"))
                        store.ex("INSERT OR REPLACE INTO conversions (path, item, title, state, added, redo) VALUES (?,?,?,?,?,?)",
                                 path, None, PRIVATE if private else os.path.splitext(name)[0], "queued", int(time.time()), kept)
                        _asked.add(path)
                        _redo["found"] += 1
            store.log("convert", "Converting %d video(s) again from their originals (the first conversion had lines across the picture)"
                      % _redo["found"])
            _wake.set()
        except Exception as exc:
            store.log("error", "Looking for damaged conversions: %s" % exc)
        finally:
            _redo["running"] = False
    threading.Thread(target=run, daemon=True, name="convert-again").start()
    return True


def retry(path):
    _table()
    store.ex("UPDATE conversions SET state = 'queued', error = NULL WHERE path = ? AND state = 'failed'", path)
    _wake.set()


# ---------------------------------------------------------------- trying again after an update

MOST_TRIES = 3
NOT_AGAIN = ("there's no video in this file",)       # the file's own: no Sofa will convert it


def again_after_update():
    """Queue once more the conversions that didn't work with an older Sofa: a newer one may convert them (1.5.46
    mended converting on older Intel Macs, but the files that had failed stayed "Didn't work" for good). At most
    MOST_TRIES in all, only while converting automatically is on (they're automatic: in gentle mode they wait for
    the quiet hours), and never a file that isn't there or has no picture. Returns how many were queued."""
    _table()
    if not config.get("auto_convert"):
        return 0
    again = []
    for r in store.q("SELECT path, redo, error, tries, tried_with FROM conversions WHERE state = 'failed'"):
        if (r["tried_with"] or "") == VERSION or (r["tries"] or 1) >= MOST_TRIES or (r["error"] or "") in NOT_AGAIN:
            continue
        if not os.path.exists(r["redo"] or r["path"]):
            continue
        again.append(r["path"])
    for path in again:
        store.ex("UPDATE conversions SET state = 'queued', error = NULL, tries = COALESCE(tries, 1) WHERE path = ? "
                 "AND state = 'failed'", path)
    if again:
        store.log("convert", "%d conversion%s that didn't work before %s tried again with Sofa %s"
                  % (len(again), "" if len(again) == 1 else "s", "is" if len(again) == 1 else "are", VERSION))
        _wake.set()
    return len(again)


# ---------------------------------------------------------------- room on the disk

GB = 1024 ** 3


def _keep_free():
    """The room Sofa leaves free for everything else on the computer: the same as copies made ahead
    (`ahead_keep_free_gb`, 15 GB unless data/config.json says otherwise)."""
    return ahead.keep_free()


def _free(path):
    folder = os.path.dirname(path)
    while folder and not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    try:
        return shutil.disk_usage(folder or ".").free
    except OSError:
        return None


def _need(row):
    """About what converting a row's file takes while it's under way: the new MP4 beside the original. A picture
    that's copied makes about the same size again; one that's converted is guessed from Sofa's bit rate for it."""
    src = row.get("redo") or row["path"]
    try:
        size = os.path.getsize(src)
    except OSError:
        return 0
    need = int(size * 1.2)
    info = media.probe(src, cached_only=True) or {}
    video = info.get("video")
    if video and not media.video_playable(video, {"hevc": True}):
        try:
            need = max(need, ahead._estimate(info, int(video.get("height") or 720)))
        except Exception:
            pass
    return need


def _next(rows):
    """The first of `rows` whose disk has room for it now, or None. Those without are told why on the Server page
    (their row says it), and wait."""
    keep = _keep_free()
    for r in rows:
        if places.blocked(r.get("redo") or r["path"]) or places.blocked(r["path"]):
            continue                                  # (its drive isn't there: when it is)
        free = _free(r["path"])
        if free is None or free - _need(r) >= keep:
            return r                                  # (its "not enough room" goes when it starts: _run_one)
        store.ex("UPDATE conversions SET error = ? WHERE path = ? AND state = 'queued'",
                 "%s yet (%.1f GB free; Sofa keeps %d GB free for everything else)" % (ROOM, free / GB, round(keep / GB)),
                 r["path"])
    return None


ROOM = "not enough room on its disk"


def clear_finished():
    _table()
    store.ex("DELETE FROM conversions WHERE state IN ('done', 'failed', 'gone')")


def status(library=None):
    _table()
    rows = [dict(r) for r in store.q("""SELECT rowid AS rid, * FROM conversions ORDER BY
             CASE state WHEN 'working' THEN 0 WHEN 'queued' THEN 1 WHEN 'failed' THEN 2 ELSE 3 END,
             COALESCE(finished, added) DESC LIMIT 80""")]
    with _lock:
        for r in rows:
            if r["path"] == _current.get("path"):
                r["progress"] = _current.get("progress", 0)
    for r in rows:                                    # the page needs no file paths, and private rows no details
        r.pop("path", None)
        if r["title"] == PRIVATE:
            r["error"] = "see the Adult section" if r.get("error") else None
            r["how"] = None
    counts = {s: store.q1("SELECT COUNT(*) AS n FROM conversions WHERE state = ?", s)["n"]
              for s in ("queued", "working", "done", "failed")}
    saved = store.q1("SELECT SUM(before - after) AS n FROM conversions WHERE state = 'done'")["n"] or 0
    out = {"rows": rows, "counts": counts, "saved": saved, "auto": bool(config.get("auto_convert")),
           "keep_originals": bool(config.get("keep_originals")), "originals": config.path("originals"),
           "hardware": media.hardware_encoder(), "waiting_for_viewers": _current.get("waiting") or False}
    if library is not None:
        known = {r["path"]: r["state"] for r in store.q("SELECT path, state FROM conversions")}
        out["candidates"] = sum(1 for i in candidates(library) if known.get(i["path"]) not in ("queued", "working", "done"))
    return out


# ---------------------------------------------------------------- converting one file

def build_command(src, dst, info, software=False):
    """The ffmpeg command, and a short description ("copy HEVC, AAC stereo + Dolby Digital"). `software`: with the
    processor's encoder, whatever this computer usually converts with."""
    video = info.get("video")
    if not video:
        raise ValueError("there's no video in this file")
    copy = media.video_playable(video, {"hevc": True})
    plan = None if copy else media.encoder_plan(video.get("height"), live=False, software=software, video=video)
    cmd = [media.tool("ffmpeg")] + media.steady() + ["-hide_banner", "-loglevel", "error", "-nostdin", "-y"] + (plan["before"] if plan else [])
    if os.path.splitext(src)[1].lower()[1:] in media.LOOSE_TIMESTAMPS:
        cmd += ["-fflags", "+genpts"]
    cmd += (plan["decode"] if plan else []) + ["-i", src, "-map", "0:%d" % video["index"]]
    how = []
    if copy:
        cmd += ["-c:v", "copy"] + (["-tag:v", "hvc1"] if video["codec"] == "hevc" else [])
        how.append("copy " + media.describe_video(video))
    else:
        filters = (["yadif"] if video.get("interlaced") else []) + plan["last"]
        cmd += plan["codec"] + ["-vf", ",".join(filters), "-profile:v", "high"]
        how.append("%s to H.264%s" % (media.describe_video(video),
                                     " (%s)" % encoders.SHORT.get(plan["name"], "hardware") if plan["hardware"] else ""))

    audio = info.get("audio") or []
    first = media.default_audio(info)
    order = ([first] if first else []) + [a for a in audio if a is not first]
    n = 0
    for a in order:
        codec = a.get("codec")
        if a is first and codec not in ("aac", "mp3"):     # everyone can play AAC stereo: make it track 1
            cmd += ["-map", "0:%d" % a["index"], "-c:a:%d" % n, "aac", "-b:a:%d" % n, "192k", "-ac:a:%d" % n, "2"]
            how.append("%s to AAC stereo" % (codec or "sound").upper())
            n += 1
            if codec not in COPY_AUDIO:
                continue
        if codec in COPY_AUDIO:
            cmd += ["-map", "0:%d" % a["index"], "-c:a:%d" % n, "copy"]
        else:
            ch = min(int(a.get("channels") or 2), 6)
            cmd += ["-map", "0:%d" % a["index"], "-c:a:%d" % n, "aac", "-b:a:%d" % n, "%dk" % (96 * ch if ch > 2 else 192),
                    "-ac:a:%d" % n, str(ch)]
        if a.get("lang"):
            cmd += ["-metadata:s:a:%d" % n, "language=%s" % a["lang"]]
        n += 1
    if n:
        cmd += ["-disposition:a:0", "default"] + sum((["-disposition:a:%d" % i, "0"] for i in range(1, n)), [])
    subs = [s for s in info.get("subs") or [] if s.get("codec") in TEXT_SUBS]
    for i, s in enumerate(subs):
        cmd += ["-map", "0:%d" % s["index"], "-c:s:%d" % i, "mov_text"]
        if s.get("lang"):
            cmd += ["-metadata:s:s:%d" % i, "language=%s" % s["lang"]]
    if subs:
        how.append("%d subtitle track%s" % (len(subs), "" if len(subs) == 1 else "s"))
    cmd += ["-map_metadata", "0", "-map_chapters", "0", "-max_muxing_queue_size", "4096",
            "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", "-f", "mp4", dst]
    return cmd, ", ".join(how)


def _originals_dest(src):
    """Where an original goes: the same place under Converted Originals (Shows/X/Season 1/... keeps its shape)."""
    place = places.place_of(src)                  # on a drive: that drive's own Converted Originals (no copying across)
    home = place["path"] if place else os.path.dirname(config.path("shows"))
    rel = os.path.relpath(src, home)
    if rel.startswith(".."):
        rel = os.path.basename(src)
    return os.path.join(os.path.join(place["path"], "Converted Originals") if place else config.path("originals"), rel)


def convert(path, item_id=None, source=None):
    """Convert one file. Raises on failure; returns (new path, description).
    With `source`: convert again from the original kept in Converted Originals, replacing the MP4 at `path`."""
    src = source or path
    info = media.probe(src)
    if not info:
        raise ValueError("ffprobe couldn't read the file (is it damaged, or still copying?)")
    stem = os.path.splitext(path)[0]
    dest = stem + ".mp4"
    part = stem + ".mp4.sofa-part"
    total = info.get("duration") or 0
    used = blamed = None
    for software in (False, True):
        cmd, how = build_command(src, part, info, software=software)
        used = next((e for e in encoders.HARDWARE if e in cmd), None)
        with _lock:
            _current.update(path=path, progress=0.0, how=how)
        run, extra = media.gently(cmd)
        proc = subprocess.Popen(run, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **extra)
        with _lock:
            _current["proc"] = proc
        said, reading = media.drain(proc.stderr)
        for line in proc.stdout:
            loops.moving(within=loops.WORK)              # (ffmpeg says how far it is twice a second)
            m = re.match(r"out_time_(?:us|ms)=(\d+)", line.strip())
            if m and total:
                with _lock:
                    _current["progress"] = min(0.999, int(m.group(1)) / 1e6 / total)
        code = proc.wait()
        reading.join(10)
        err = "\n".join(said)
        if code == 0 or not encoders.fallback(used) or _current.get("cancelled"):
            break
        # the graphics chip's encoder gave up on this file: once more, from the start, with the processor
        blamed = used
        encoders.failed(used, (err.strip().splitlines() or [""])[-1])
        if os.path.exists(part):
            os.remove(part)
    if used and code == 0:
        encoders.worked(used)
    elif blamed and not used and code != 0 and not _current.get("cancelled"):
        encoders.forgiven(blamed)                  # the processor couldn't either: the file, not the chip
    try:
        if _current.get("cancelled"):
            raise InterruptedError("cancelled")
        if code != 0:
            raise RuntimeError((err.strip().splitlines() or ["ffmpeg stopped (code %d)" % code])[-1][:300])
        out = media.probe(part)
        got = (out or {}).get("duration") or 0
        if not out or (total and abs(total - got) > max(2.0, total * 0.005)):
            raise RuntimeError("the new file is %.0fs long but the original is %.0fs, so it was kept" % (got, total))
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise
    if source:                                     # the original stays where it is; the damaged MP4 goes
        os.replace(part, dest)
        return dest, how
    if config.get("keep_originals"):
        keep = _originals_dest(path)
        places.make(os.path.dirname(keep))
        fileops.move(path, keep)
    else:
        os.remove(path)
    if os.path.exists(dest) and dest != path:      # an older MP4 with the same name: keep it aside too
        fileops.move(dest, _originals_dest(dest) + ".older.mp4")
    os.replace(part, dest)
    return dest, how


def _run_one(row):
    path, source = row["path"], row.get("redo")
    if not os.path.exists(source or path):
        if places.blocked(source or path):
            return
        store.ex("UPDATE conversions SET state = 'gone', finished = ? WHERE path = ?", int(time.time()), path)
        return
    before = os.path.getsize(source or path)
    store.ex("UPDATE conversions SET state = 'working', started = ?, error = NULL, before = ? WHERE path = ?",
             int(time.time()), before, path)
    try:
        dest, how = convert(path, row["item"], source=source)
    except InterruptedError:
        store.ex("DELETE FROM conversions WHERE path = ?", path)
        store.log("convert", "Stopped converting %s" % ("a private video" if row["title"] == PRIVATE else row["title"]))
    except Exception as exc:
        if places.blocked(source or path):            # its drive went while it was converted: again when it's back
            store.ex("UPDATE conversions SET state = 'queued', started = NULL WHERE path = ?", path)
            return
        store.ex("UPDATE conversions SET state = 'failed', finished = ?, error = ?, tries = COALESCE(tries, 0) + 1, "
                 "tried_with = ? WHERE path = ?", int(time.time()), str(exc)[:400], VERSION, path)
        if row["title"] == PRIVATE:
            store.log_private("convert", "Couldn't convert a private video")
        else:
            store.log("convert", "Couldn't convert %s: %s" % (row["title"], str(exc)[:200]), {"file": path})
    else:
        after = os.path.getsize(dest)
        if store.no_logs():                   # no list of what was converted
            store.ex("DELETE FROM conversions WHERE path = ?", path)
        else:
            store.ex("UPDATE conversions SET state = 'done', finished = ?, after = ?, how = ?, redo = NULL WHERE path = ?",
                     int(time.time()), after, how + (", converted again" if source else ""), path)
        if row["title"] == PRIVATE:
            store.log_private("convert", "Converted a private video to MP4")
        else:
            store.log("convert", "Converted %s to MP4 (%s)" % (row["title"], how), {"file": dest})
    finally:
        with _lock:
            _current.clear()


def _loop():
    _table()
    store.ex("UPDATE conversions SET state = 'queued' WHERE state = 'working'")    # interrupted by a restart
    try:
        again_after_update()
    except Exception as exc:
        store.log("error", "Trying conversions again: %s" % exc)
    while True:
        loops.moving(within=60 + loops.WORK)
        _wake.wait(60)
        _wake.clear()
        while media.tool("ffmpeg"):
            loops.moving(within=600 + loops.WORK)        # (the longest wait below, and a conversion's first steps)
            if media.should_wait():               # someone is watching something converted live: they come first
                with _lock:
                    _current["waiting"] = True
                time.sleep(20)
                continue
            with _lock:
                _current.pop("waiting", None)
            rows = store.q("SELECT * FROM conversions WHERE state = 'queued' ORDER BY added, path")
            if not rows:
                break
            rows = [dict(r) for r in rows]
            if not machine.heavy_ok():               # gentle mode: the automatic ones wait for the quiet hours
                rows = [r for r in rows if r["path"] in _asked]
                if not rows:
                    with _lock:
                        _current["waiting"] = "quiet hours"
                    time.sleep(120)
                    continue
            row = _next(rows)
            if not row:                              # no room for any of them: looked at again in ten minutes
                _wake.wait(600)
                _wake.clear()
                continue
            _run_one(row)


def start():
    loops.start("converter", _loop)
