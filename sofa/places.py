"""Where the library lives: the main folders (~/Entertainment/...), plus library folders on other
drives plugged into this computer (flash drives, external SSDs and disks).

Each extra place is a folder on a drive with the same layout as the main one:

    /Volumes/My SSD/Sofa Library/
        Shows/  Movies/  Adult/  Music/  Music Videos/
        .sofa-library.json        (name and id, so the drive is recognised again later)

Sofa reads every connected place and shows one library: a show with Season 1 here and
Season 2 on a drive is one show. A drive that's unplugged just drops out until it's back
(watch progress isn't lost). The Inbox files new things into the place chosen under
Server → Storage; new episodes of a show that's already on a drive go to that drive.

A USB drive can also join as it is (a Sofa Box's, added by themselves with auto_drives): Sofa sorts what's on it
the way the Inbox sorts (organizer.link_drive), but with links in a folder of its own on this computer
(data/drives/<id>/Shows/..., the place's "path") to the files on the drive (its "drive"). Nothing on the drive is
moved, renamed or deleted, and nothing new goes on it; its pictures live in that folder too.

The main library can be on a drive too, and that drive can be away when Sofa starts, or go while it runs. Sofa goes on
without it (away(), look()): nothing is made where it was (an empty mount point is a folder on the system's disk),
nothing Sofa knows about its titles is forgotten, and it's there again when the drive is.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading
import time

from . import config, store

SECTIONS = {"shows": "Shows", "movies": "Movies", "adult": "Adult", "music": "Music", "musicvideos": "Music Videos"}
MARKER = ".sofa-library.json"
DEFAULT_FOLDER = "Sofa Library"
_lock = threading.Lock()


# ---------------------------------------------------------------- the places

def main_base():
    """The folder that holds the main Shows/, Movies/, ... (normally ~/Entertainment)."""
    return os.path.dirname(config.path("shows"))


def extra():
    return [p for p in (config.get("places") or []) if p.get("id") and p.get("path")]


def connected(place):
    if place.get("drive"):                       # a USB drive sorted with links: only while it's plugged in
        return os.path.isdir(place["drive"]) and _is_drive(place["drive"]) and os.path.isdir(place["path"])
    return os.path.isdir(place["path"])


def section(key, place=None):
    """The Shows/Movies/... folder of a place (None: the main one)."""
    if not place:
        return config.path(key)
    return os.path.join(place["path"], SECTIONS[key])


def usb():
    """The USB drives sorted with links, plugged in now."""
    return [p for p in extra() if p.get("drive") and connected(p)]


def on_usb(path):
    """Is this a link to a file on a USB drive (which Sofa never changes)?"""
    p = place_of(path)
    return bool(p and p.get("drive"))


def tree_for(pid):
    return os.path.join(config.DATA_DIR, "drives", pid)


def roots(key):
    """[(art key, folder)] for a section: the main folder first, then each connected drive's."""
    out = [(key, config.path(key))]
    for p in extra():
        if not connected(p):
            continue
        d = section(key, p)
        if os.path.isdir(d):
            out.append(("%s~%s" % (key, p["id"]), d))
    return out


def folder_for(art_key):
    """The folder behind an art key ("shows", "movies~a1b2c3")."""
    key, _, pid = art_key.partition("~")
    if key not in SECTIONS:
        return None
    if not pid:
        return config.path(key)
    p = by_id(pid)
    return section(key, p) if p else None


# ---------------------------------------------------------------- the main library's drive, when it's away

MADE = ("shows", "movies", "music", "musicvideos", "inbox")      # the main folders Sofa makes when they aren't there
SEEN = os.path.join(config.DATA_DIR, "library-folders.json")     # where each main folder was when it was last there
_seen = {"folders": None, "since": None}    # SEEN: {folder: {"mount", "drive"}}, and {folder: since when it's away}
_cant = {"why": {}}                         # a main folder that couldn't be made -> why
_last = {"gone": {}, "status": None}        # what look() found last: for pages, which never wait on a drive that hangs


class Away(OSError):
    """Something was to be written into the library while its drive isn't there."""


def _known():
    if _seen["folders"] is None:
        try:
            with open(SEEN, encoding="utf-8") as f:
                data = json.load(f)
            _seen.update(folders={k: {"mount": str(v["mount"]), "drive": bool(v["drive"])} for k, v in data["folders"].items()},
                         since={k: float(v) for k, v in (data.get("since") or {}).items()})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _seen.update(folders={}, since={})
    return _seen["folders"]


def _remember(folders, since):
    if folders == _known() and since == _seen["since"]:
        return
    _seen.update(folders=folders, since=since)
    try:
        os.makedirs(os.path.dirname(SEEN), exist_ok=True)
        with open(SEEN + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"folders": folders, "since": since}, f)
        os.replace(SEEN + ".tmp", SEEN)
    except OSError as exc:
        print("Noting where the library's folders are: %r" % (exc,), flush=True)


def _nearest(path):
    """`path`, or the nearest folder above it that's there (links followed)."""
    path = os.path.realpath(path)
    while not os.path.isdir(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    return path


def _mount_of(path):
    """Where the drive holding `path` (or where it would be) is mounted."""
    path = _nearest(path)
    while not _is_drive(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    return path


def _own_disk(path):
    """Is `path` (or where it would be) on a disk Sofa can't be running without: the system's, or the one with its data?"""
    return _device(_nearest(path)) in {_device(p) for p in (config.DATA_DIR, os.path.expanduser("~"), os.sep)}


def _device(path):
    try:
        return os.stat(path).st_dev
    except OSError:
        return None


def _where(path):
    """Which drive a main folder is on now."""
    mount = _mount_of(path)
    return {"mount": mount, "drive": mount != os.sep and not _own_disk(path)}


def _has_files(folder):
    for _d, dirs, files in os.walk(folder):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        if any(not f.startswith(".") for f in files):
            return True
    return False


def _still_has(folder):
    """Is most of what Sofa has read in this folder there now (forty of the files asked)? None: it has read nothing there."""
    inside = os.path.join(folder, "")
    read = [r["path"] for r in store.q("SELECT path FROM probes WHERE path >= ? AND path < ?", inside, inside + "\U0010ffff")]
    read = read[::max(1, len(read) // 40)]
    return sum(os.path.exists(p) for p in read) * 2 > len(read) if read else None


def _drive_there(mount, folders):
    """Main folders ({key: folder}) were on the drive at `mount`: is it there, and theirs? When it can't be told, no:
    the library then waits (Server → Storage can end that), where a wrong yes would write an empty one over it."""
    now = {k: _where(p) for k, p in folders.items() if os.path.isdir(p)}
    on = [k for k, w in now.items() if w["drive"] and w["mount"] == mount]
    if on:                                         # (one folder of that name can be on any drive put in its place)
        return "shows" not in folders or "shows" in on or 2 * len(on) >= len(folders)
    if not now:                                    # the only one on it, and the drive's there: somebody deleted it
        return len(folders) == 1 and _is_drive(mount) and os.path.isdir(mount)
    if all(w["drive"] and not _within(mount, w["mount"]) for w in now.values()):
        return True                                # on another drive now (a link that was changed)
    # On the disk the drive's mount point is on: what an older Sofa, or a person, put there while it was away; or the
    # whole library, moved off the drive to the same place. Then what Sofa knows of it is there.
    if not any(_has_files(folders[k]) for k in now if k != "inbox"):
        return False
    has = [_still_has(p) for k, p in folders.items() if k != "inbox"]
    return True in has and False not in has


def _never_seen_away(path):
    """A main folder that isn't there, on a computer where Sofa never noted where it was: is it a drive's?"""
    real = os.path.realpath(path)
    mount = _mount_of(real)
    for top in _drive_folders():                   # /Volumes, /mnt, /media/<you>: a drive's place with no drive in it
        # (a Mac's own /Volumes may look like a mount point itself; a container's /mnt can be one)
        if _within(real, top) and (not _within(mount, top) or (mount == os.path.realpath(top) and platform.system() == "Darwin")):
            return True
    base = os.path.dirname(real)
    try:
        left = os.path.isdir(base) and not os.listdir(base)      # (an empty folder where it was, as a mount point is)
    except OSError:                                # (one Sofa may not look into: what it can't make there says why)
        left = False
    if (_within(real, os.path.expanduser("~")) and not left) or not _own_disk(real):
        return False                               # (in the home folder; or on a drive that's there: a new library)
    prefix = os.path.join(path, "")                # Sofa has read files there: they were on something that's gone
    return store.q1("SELECT 1 FROM probes WHERE substr(path, 1, ?) = ? LIMIT 1", len(prefix), prefix) is not None


def away(cant=None):
    """{key: folder} of the main library's folders that are on a drive that isn't there (or can't be made); empty when
    the library is whole. A folder that's just missing (a new Sofa, one somebody deleted) isn't away: Sofa makes it."""
    if config.demo_on():
        return {}                                  # (the public demo's library is read-only and never moves)
    cant = _cant["why"] if cant is None else cant
    paths, seen = {k: config.path(k) for k in MADE + ("adult",)}, _known()
    drives, out = {}, {}
    for k, p in paths.items():
        if p in seen and seen[p]["drive"]:
            drives.setdefault(seen[p]["mount"], {})[k] = p
    for mount, folders in drives.items():
        if not _drive_there(mount, folders):
            out.update(folders)
    there = {k for k, p in paths.items() if k not in out and os.path.isdir(p)}
    beside = {os.path.dirname(paths[k]) for k in there}
    for k, p in paths.items():
        if k in out or k in there or os.path.dirname(p) in beside:
            continue                               # (one that's missing, or can't be made, beside ones that are there)
        if p in cant or (p not in seen and k in MADE and _never_seen_away(p)):
            out[k] = p
    gone_with = {os.path.dirname(p) for p in out.values()} - beside
    out.update({k: paths[k] for k in MADE if k not in there and os.path.dirname(paths[k]) in gone_with})    # (what was beside them)
    return out


def main_away():
    """away() without the Adult folder: what the rest of Sofa waits for. (That one alone on a drive that's away: its
    titles drop out, what's for it waits, and nothing about it is forgotten.)"""
    return {k: p for k, p in away().items() if k != "adult"}


def away_status(gone=None):
    """For the Server page and the log: None, or {"folder", "why" (it couldn't be made; None: its drive isn't
    connected), "since"}. The Adult folder isn't named here: these are read by people who may not see it."""
    gone = away() if gone is None else gone
    first = next((k for k in MADE if k in gone), None)
    if not first:
        return None
    since = _known() is not None and _seen["since"].get(gone[first])
    folder = os.path.dirname(gone[first]) if first == "shows" else gone[first]
    return {"folder": folder, "why": _cant["why"].get(gone[first]), "since": int(since) if since else None}


def last_status():
    """away_status() as of the last look (a few seconds ago), without touching a drive: for what must answer at once."""
    return _last["status"]


def away_words(st=None):
    st = st or away_status()
    if not st:
        return ""
    if st["why"]:
        return "Sofa can't find or make the library's folder %s (%s). If it's on a drive, that drive isn't connected." % (st["folder"], st["why"])
    return "The library's drive isn't connected (%s)." % st["folder"]


def blocked(path):
    """Is `path` in a part of the library whose drive isn't there now? (What's there comes back; nothing is made.)"""
    p = place_of(path)
    if p:
        return not connected(p)
    gone = away()
    if not gone:
        return False
    if any(_within(path, f) for f in gone.values()):
        return True
    if any(_within(path, config.path(k)) for k in MADE + ("adult",) if k not in gone):
        return False
    # beside them: Needs Review, Deleted, Converted Originals (not beside one that's there)
    bases = {os.path.dirname(f) for f in gone.values()} - {os.path.dirname(config.path(k)) for k in MADE if k not in gone}
    return any(_within(path, base) and not _within(config.DATA_DIR, base) for base in bases)


def make(folder):
    """os.makedirs for anything in the library: never at the empty mount point of a drive that isn't there."""
    if os.path.isdir(folder):
        return
    if blocked(folder):
        raise Away(away_words() or "That drive isn't plugged in.")
    os.makedirs(folder, exist_ok=True)


def make_main():
    """The main library's folders, made if they aren't there, unless their drive is away. Returns away()."""
    gone, cant = away({}), {}
    for k in MADE:
        folder = config.path(k)
        if k in gone or os.path.isdir(folder):
            continue
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:                     # (the public demo's library is mounted read-only: that's fine)
            cant[folder] = exc.strerror or str(exc)
    for folder in set(cant) - set(_cant["why"]):
        print("Couldn't make the library's folder %s: %s" % (folder, cant[folder]), flush=True)
    _cant["why"] = cant
    return away() if cant else gone


def look():
    """Is the main library's drive there? Looked at as Sofa starts serving and every few seconds after. Makes what's
    missing when it is, notes where the folders are, and says it once when the drive goes and when it's back.
    Returns ("away" or "back" when that has just changed, else None; how many seconds it was away)."""
    make_main()
    if config.demo_on():
        return None, 0
    main = {k: config.path(k) for k in MADE + ("adult",)}
    known, before, now = {p: r for p, r in _known().items() if p in main.values()}, _seen["since"], time.time()
    where = {p: _where(p) for p in main.values() if os.path.isdir(p)}
    gone = away()                                  # (asked after: a drive pulled out just now isn't noted as the system's)
    for k, p in main.items():
        if k not in gone and p in where:
            known[p] = where[p]
        elif k not in gone:
            known.pop(p, None)                     # (deleted: no drive is waited for)
    _remember(known, {p: before.get(p, now) for p in gone.values()})
    _last.update(gone=gone, status=away_status(gone))
    went = {k: p for k, p in gone.items() if not _looked or p not in before}         # (a start says it again)
    back = {k: before[p] for k, p in main.items() if p in before and k not in gone}
    _looked[:] = [True]
    if away_status(went):
        words = away_words(away_status(went))
        print("%s Sofa runs without it; its titles come back by themselves when it does." % words, flush=True)
        store.log("error", "%s Its titles come back by themselves when it does; nothing about them is forgotten." % words)
    elif went:
        store.log_private("error", "The Adult section's drive went away. Its titles come back by themselves when it does.", {"folder": went["adult"]})
    first = next((k for k in MADE if k in back), None)
    if first:
        print("The library's drive is back.", flush=True)
        store.log("library", "The library's drive is back (%s)" % (main_base() if first == "shows" else main[first]))
    if back:
        return "back", max(0, now - min(back.values()))
    return ("away" if went else None), 0


def _with(key, gone):
    """The main folders that are away with this one: on the same drive, or never seen and beside it. The Adult folder is
    only ever by itself: who may not see it isn't asked about it."""
    seen, folder = _known(), gone[key]
    if key == "adult":
        return ["adult"]
    mount = seen.get(folder, {}).get("mount")
    return [k for k in MADE if k in gone and (k == key or (seen[gone[k]]["mount"] == mount if gone[k] in seen else
                                                           os.path.dirname(gone[k]) == os.path.dirname(folder)))]


def start_here(key="shows"):
    """Someone says the drive this main folder was on isn't coming back (or that what's in its place now is the library):
    Sofa uses the folders that were on it as they are, and makes the ones that aren't there. Other drives are waited for."""
    gone = away()
    if key not in gone:
        return
    known, since = dict(_known()), dict(_seen["since"])
    for k in _with(key, gone):
        p = gone[k]
        known.pop(p, None)
        since.pop(p, None)
        if k in MADE:
            try:
                os.makedirs(p, exist_ok=True)
            except OSError as exc:
                raise ValueError("Sofa can't make %s (%s). To have the library somewhere else, change its folders in "
                                 "data/config.json and start Sofa again." % (p, exc.strerror or exc))
            known[p] = _where(p)
    _cant["why"] = {}
    _remember(known, since)
    if key == "adult":
        store.log_private("settings", "The Adult section goes on without the drive it was on", {"folder": gone[key]})
    else:
        store.log("settings", "The library goes on at %s, without the drive it was on" % (main_base() if key == "shows" else gone[key]))
    look()


_looked = []                                       # (has this Sofa looked yet: a start says it again)


def by_id(pid):
    return next((p for p in extra() if p["id"] == pid), None)


def place_of(path):
    """The extra place a file or folder is in, or None for the main library."""
    a = os.path.abspath(path)
    for p in extra():
        if a == os.path.abspath(p["path"]) or a.startswith(os.path.abspath(p["path"]) + os.sep):
            return p
    return None


def base_of(path):
    """The folder holding the sections for the place `path` is in (for Deleted/ and Converted Originals/)."""
    p = place_of(path)
    return p["path"] if p else main_base()


def target():
    """Where new things from the Inbox go: the place chosen under Server → Storage, if it's connected."""
    pid = config.get("file_new_to") or ""
    p = by_id(pid) if pid else None
    return p if p and connected(p) else None


def all_section_roots(keys=("shows", "movies", "adult")):
    return [os.path.abspath(d) for k in keys for _ak, d in roots(k)]


# ---------------------------------------------------------------- drives plugged into this computer

def _mount_text():
    try:
        return subprocess.run(["mount"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _mount_types(text=None):
    """{mount point: filesystem type} from `mount` (macOS: "(exfat, local, ...)"; Linux: "type exfat")."""
    out = {}
    for line in (_mount_text() if text is None else text).splitlines():
        m = re.match(r"^.+? on (.+?) \(([^,)]+)", line) or re.match(r"^.+? on (.+?) type (\S+)", line)
        if m:
            out[m.group(1)] = m.group(2).lower()
    return out


def _hidden_mounts(text):
    """Mount points a Mac keeps out of sight ("nobrowse": its Recovery volume, a simulator's disk image). Finder
    doesn't show them, and they aren't drives to put a library on."""
    out = set()
    for line in text.splitlines():
        m = re.match(r"^.+? on (.+?) \(([^)]*)\)\s*$", line)
        if m and "nobrowse" in [o.strip() for o in m.group(2).split(",")]:
            out.add(m.group(1))
    return out


def _drive_folders():
    setting = config.get("drive_folders")
    if setting:
        return [os.path.expanduser(x) for x in setting]
    if platform.system() == "Darwin":
        return ["/Volumes"]
    if os.name == "nt":
        return []                                 # drive letters, not folders (_mounted)
    user = os.environ.get("USER") or ""
    return ["/media/" + user, "/run/media/" + user, "/media", "/mnt"]


def _within(path, folder):
    """Is `path` the folder itself or inside it? (A drive's root, E:\\ on Windows, ends in a separator already.)"""
    path, folder = os.path.abspath(path), os.path.abspath(folder)
    return path == folder or path.startswith(os.path.join(folder, ""))


def _writable(path):
    try:
        fd, name = tempfile.mkstemp(prefix=".sofa-check-", dir=path)
        os.close(fd)
        os.remove(name)
        return True
    except OSError:
        return False


def _mounted():
    """[(name, path, filesystem)] for every drive plugged in: the folders in /Volumes (a Mac) or /media and /mnt
    (Linux), or the drive letters with a disk in them but the one Windows runs from (sofa/windows.py)."""
    from . import windows
    if windows.ON and not config.get("drive_folders"):
        return [(d["name"], d["path"], d["fs"]) for d in windows.drives() or []]
    text = _mount_text()
    types, hidden, out = _mount_types(text), _hidden_mounts(text), []
    for folder in _drive_folders():
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        out += [(name, os.path.join(folder, name), types.get(os.path.join(folder, name), "")) for name in names
                if os.path.join(folder, name) not in hidden]
    return out


def drives():
    """Drives Sofa can see, with what it knows about each."""
    seen, out = set(), []
    for name, path, fs in _mounted():
        if name.startswith(".") or not os.path.isdir(path) or os.path.realpath(path) == "/" or path in seen \
                or path in _drive_folders():          # /media/<you> holds drives; it isn't one
            continue
        seen.add(path)
        d = {"name": name, "path": path, "fs": fs, "problem": None}
        try:
            du = shutil.disk_usage(path)
            d.update(total=du.total, free=du.free)
            os.listdir(path)
        except PermissionError:
            d["problem"] = "no-permission"
        except OSError as exc:
            d["problem"] = exc.strerror or str(exc)
        if not d["problem"]:
            d["writable"] = _writable(path)
            if not d["writable"]:
                d["problem"] = "read-only"
        d["fat32"] = d["fs"] in ("msdos", "vfat", "fat32", "fat")
        lib = os.path.join(path, DEFAULT_FOLDER)
        d["existing"] = lib if os.path.isfile(os.path.join(lib, MARKER)) else None
        d["in_use"] = any(_within(p.get("drive") or p["path"], path) for p in extra())
        out.append(d)
    return out


# ---------------------------------------------------------------- adding and removing places

def add(path, name=None, new_here=False):
    """Use a folder on a drive as a library place (made if needed, with the usual folders inside)."""
    path = os.path.abspath(os.path.expanduser(path))
    if not path or path == "/" or not os.path.isdir(os.path.dirname(path)):
        raise ValueError("That folder isn't on a drive Sofa can see.")
    if any(os.path.abspath(p["path"]) == path for p in extra()):
        raise ValueError("Sofa already uses that folder.")
    if path.startswith(main_base() + os.sep) or main_base().startswith(path + os.sep):
        raise ValueError("That's inside the main library already.")
    marker = os.path.join(path, MARKER)
    info = {}
    try:
        with open(marker, encoding="utf-8") as f:
            info = json.load(f)                  # a drive that was a Sofa library before: keep its id
    except (OSError, ValueError):
        pass
    try:
        for folder in SECTIONS.values():
            os.makedirs(os.path.join(path, folder), exist_ok=True)
        pid = info.get("id") or hashlib.sha1(("%s|%s" % (path, time.time())).encode()).hexdigest()[:8]
        name = (name or info.get("name") or os.path.basename(os.path.dirname(path)) or "Drive").strip()[:40]
        with open(marker, "w", encoding="utf-8") as f:
            json.dump({"id": pid, "name": name, "made": info.get("made") or int(time.time())}, f)
    except PermissionError:
        raise ValueError(permission_help())
    except OSError as exc:
        raise ValueError("Couldn't make the library folders there: %s" % (exc.strerror or exc))
    with _lock:
        places = [p for p in extra() if p["id"] != pid] + [{"id": pid, "name": name, "path": path}]
        changes = {"places": places}
        if new_here:
            changes["file_new_to"] = pid
        config.update(changes)
    store.log("settings", "Started using %s (%s) for the library" % (name, path))
    return pid


def add_drive(path, name=None):
    """A USB drive as it is: sorted with links on this computer, nothing made on it. Its id comes from where it's
    mounted, so a drive unplugged and plugged in again is the same place (and keeps what's been watched). None if
    it's used already."""
    path = os.path.abspath(path)
    if any(os.path.abspath(p.get("drive") or p["path"]) == path for p in extra()):
        return None
    pid = "usb" + hashlib.sha1(path.encode()).hexdigest()[:8]
    name = (name or os.path.basename(path) or "Drive").strip()[:40]
    os.makedirs(tree_for(pid), exist_ok=True)
    with _lock:
        config.update({"places": [p for p in extra() if p["id"] != pid] + [{"id": pid, "name": name, "path": tree_for(pid), "drive": path}]})
    store.log("settings", "Sorting the drive %s (%s) into the library, as it is" % (name, path))
    return pid


def _from_as_is():
    """Drives that 1.1.10 to 1.1.14 read as they were ("as_is"): sorted with links from now on."""
    old = [p for p in extra() if p.get("as_is")]
    if not old:
        return
    for p in old:
        os.makedirs(tree_for(p["id"]), exist_ok=True)
    with _lock:
        config.update({"places": [{"id": p["id"], "name": p["name"], "path": tree_for(p["id"]), "drive": p["path"]}
                                  if p.get("as_is") else p for p in extra()]})


def _is_drive(path):
    return os.path.ismount(path)


def auto_drives():
    """With auto_drives on (Sofa on a Sofa Box): every drive that's mounted now and isn't in the library yet joins
    it, sorted with links and left as it is (one that's a Sofa library already, as one). Only looks at what's
    mounted: nothing is written to the drives. Returns the ids added."""
    _from_as_is()
    if not config.get("auto_drives"):
        return []
    have = [os.path.abspath(p.get("drive") or p["path"]) for p in extra()]
    ignored = set(config.get("drives_ignored") or [])
    added = []
    for name, path, _fs in _mounted():
        path = os.path.abspath(path)
        if name.startswith(".") or path in ignored or path in _drive_folders() or not _is_drive(path):
            continue
        if any(_within(h, path) for h in have):
            continue
        lib = os.path.join(path, DEFAULT_FOLDER)
        try:
            pid = add(lib) if os.path.isfile(os.path.join(lib, MARKER)) else add_drive(path, name)
        except ValueError:
            pid = None
        if pid:
            added.append(pid)
            have.append(path)
    return added


def remove(pid):
    """Stop using a place. Nothing on the drive is touched. (One that joined by itself stays out from now on.)"""
    p = by_id(pid)
    if not p:
        return
    with _lock:
        changes = {"places": [x for x in extra() if x["id"] != pid]}
        if p.get("drive"):
            changes["drives_ignored"] = sorted(set(config.get("drives_ignored") or []) | {os.path.abspath(p["drive"])})
        if config.get("file_new_to") == pid:
            changes["file_new_to"] = ""
        config.update(changes)
    if p.get("drive") and os.path.abspath(p["path"]) == os.path.abspath(tree_for(pid)):
        shutil.rmtree(p["path"], ignore_errors=True)     # its links and pictures, on this computer
    store.log("settings", "Stopped using %s for the library (its files are still on the drive)" % p["name"])


def set_target(pid):
    if pid and not by_id(pid):
        raise ValueError("That drive isn't one Sofa uses.")
    if pid and by_id(pid).get("drive"):
        raise ValueError("Sofa uses that drive as it is: it doesn't put new things on it.")
    config.update({"file_new_to": pid or ""})


def permission_help():
    import sys
    if platform.system() == "Darwin":
        return ("macOS isn't letting Sofa open this drive. Open System Settings → Privacy & Security → "
                "Full Disk Access, press +, press Command-Shift-G and paste %s, add it and switch it on. "
                "Then restart Sofa (Server → Updates has the command) and try again." % sys.executable)
    if os.name == "nt":
        return ("Windows isn't letting Sofa open this drive. In File Explorer, right-click the drive → Properties → "
                "Security, and give your own account Modify; or pick a folder on the drive you made yourself.")
    return "Sofa isn't allowed to open this drive. Check its permissions (the user running Sofa needs to read and write it)."


def status(library, adult=False):
    """Every place with its space and what's on it, for Server → Storage. `adult`: who asks may see the Adult section."""
    counts = library.place_counts() if hasattr(library, "place_counts") else {}
    gone, st, apart = _last["gone"], last_status() or {}, []
    said = _with("shows", gone) if "shows" in gone else []
    for k in MADE + (("adult",) if adult else ()):               # main folders that are away by themselves, drive by drive
        if k in gone and k not in said:
            group = _with(k, gone)
            said += group
            apart.append({"key": k, "folders": [gone[x] for x in group]})
    try:
        if "shows" in gone:
            raise Away(away_words(st))             # (the disk with its empty mount point isn't the library's)
        du = shutil.disk_usage(main_base())
        main_space = {"total": du.total, "free": du.free}
    except OSError:
        main_space = {}
    out = [dict({"id": "", "name": "This computer", "path": main_base(), "connected": "shows" not in gone, "main": True,
                 "why": st.get("why"), "counts": counts.get("", {}),
                 "gone": apart}, **main_space)]
    for p in extra():
        d = {"id": p["id"], "name": p["name"], "path": p["path"], "connected": connected(p), "counts": counts.get(p["id"], {}),
             "usb": bool(p.get("drive"))}
        if d["connected"]:
            try:
                du = shutil.disk_usage(p["path"])
                d.update(total=du.total, free=du.free)
            except OSError:
                pass
        out.append(d)
    return {"places": out, "new_to": (target() or {}).get("id", ""), "drives": [d for d in drives() if not d["in_use"]],
            "transfers": transfers()}


# ---------------------------------------------------------------- moving a title to another place

_transfers = []          # [{"id", "title", "from", "to", "state", "done", "total", "error"}]


def transfers():
    with _lock:
        return [dict(t) for t in _transfers[-12:]]


def _size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    return sum(os.path.getsize(os.path.join(d, f)) for d, _s, fs in os.walk(path) for f in fs)


def move(folder, key, to_pid, title, private=False):
    """Move a show's or a movie's folder to another place, in the background: copy, check, then remove
    the original. `key`: the section ("shows", "movies", "adult")."""
    src_place = place_of(folder)
    dest_place = by_id(to_pid) if to_pid else None
    if to_pid and not dest_place:
        raise ValueError("That drive isn't one Sofa uses.")
    if (dest_place or {}).get("drive") or (src_place or {}).get("drive"):
        raise ValueError("Sofa uses that drive as it is: it doesn't move things on or off it.")
    if dest_place and not connected(dest_place):
        raise ValueError("%s isn't plugged in." % dest_place["name"])
    if not dest_place and blocked(section(key)):
        raise ValueError(away_words() or "That folder's drive isn't connected.")
    if (src_place or {}).get("id") == (dest_place or {}).get("id"):
        raise ValueError("It's already there.")
    src_root = section(key, src_place)
    rel = os.path.relpath(folder, src_root)
    if rel.startswith(".."):
        raise ValueError("Sofa can only move things that are in the library.")
    dest = os.path.join(section(key, dest_place), rel)
    if os.path.exists(dest):
        raise ValueError("There's already a folder with that name there.")
    total = _size(folder)
    free = shutil.disk_usage(os.path.dirname(section(key, dest_place)) if dest_place else main_base()).free
    if total > free - 512 * 1024 * 1024:
        raise ValueError("There isn't enough room there (%d GB needed, %d GB free)." % (total // 10**9 + 1, free // 10**9))
    job = {"id": hashlib.sha1(("%s|%s" % (folder, time.time())).encode()).hexdigest()[:8], "title": "A private title" if private else title,
           "from": (src_place or {}).get("name", "This computer"), "to": (dest_place or {}).get("name", "This computer"),
           "state": "copying", "done": 0, "total": total, "error": None, "at": int(time.time())}
    with _lock:
        _transfers.append(job)
    threading.Thread(target=_move, args=(job, folder, dest, private), daemon=True, name="move-title").start()
    return job["id"]


def _move(job, src, dest, private):
    # hidden while it's copied (the library skips hidden folders: no half copy shows as a second title, even after a
    # crash), each file flushed to the disk, then renamed into place in one step, and only then the original removed
    tmp = os.path.join(os.path.dirname(dest), "." + os.path.basename(dest) + ".sofa-moving")
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        for d, dirs, files in os.walk(src):
            out = os.path.join(tmp, os.path.relpath(d, src))
            os.makedirs(out, exist_ok=True)
            for f in files:
                s, t = os.path.join(d, f), os.path.join(out, f)
                with open(s, "rb") as a, open(t, "wb") as b:
                    while True:
                        chunk = a.read(8 * 1024 * 1024)
                        if not chunk:
                            break
                        b.write(chunk)
                        with _lock:
                            job["done"] += len(chunk)
                    b.flush()
                    os.fsync(b.fileno())
                shutil.copystat(s, t)
        with _lock:
            job["state"] = "checking"
        if _size(tmp) != _size(src):
            raise OSError("the copy isn't the same size as the original")
        os.rename(tmp, dest)
        shutil.rmtree(src)
        with _lock:
            job.update(state="done", done=job["total"])
        msg = "Moved %s from %s to %s" % (job["title"], job["from"], job["to"])
        (store.log_private("library", "Moved a private title from %s to %s" % (job["from"], job["to"]), {"from": src, "to": dest})
         if private else store.log("library", msg, {"from": src, "to": dest}))
    except Exception as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        with _lock:
            job.update(state="failed", error=str(getattr(exc, "strerror", None) or exc)[:200])
        store.log("error", "Moving %s to %s didn't work: %s (the original is where it was)" % (job["title"], job["to"], job["error"]))
    finally:
        from .library import LIBRARY
        threading.Thread(target=LIBRARY.scan, args=("moved between drives",), daemon=True).start()
