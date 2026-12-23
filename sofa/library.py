"""The library index: what's in Shows/, Movies/ and Adult/, with artwork and descriptions.

Layout Sofa expects (the Inbox organizer produces it):

    Shows/<Show>/Season 1/<Show> S01E01 <Title>.mkv      episodes
    Shows/<Show>/Specials/...                            season 0
    Shows/<Show>/Extras/<anything>.mp4                   extras
    Shows/<Show>/folder.jpg  backdrop.jpg  logo.png      artwork (downloaded if missing)
    Movies/<Title (Year)>/<Title (Year)>.mp4             movies
    Movies/<Collection>/<Title (Year)>/...               collections
    Adult/Movies/<Title>/...  Adult/Shows/<Show>/...     the adult section (same shapes)

It also copes with what people actually have: show folders named like
"The.Sopranos.1999.S01-S06.1080p", episodes named "101 Pilot", and a
collection folder holding several loose movies.

Item IDs come from what an item is (show, season, episode), not its file name,
so renaming or converting a file keeps its watch progress.
"""
import hashlib
import json
import os
import threading
import time

from . import config, languages, media, metadata, music, naming, places, rights, sidecars, store

ART = {"poster": ("folder.jpg", "poster.jpg", "folder.png", "poster.png", "cover.jpg"),
       "backdrop": ("backdrop.jpg", "fanart.jpg", "backdrop.png", "background.jpg"),
       "logo": ("logo.png", "clearlogo.png")}
ART_DOWNLOADS_PER_SCAN = 250       # per scan; the watcher scans again until everything has its artwork
EPISODE_STILLS_PER_SCAN = 120      # episode pictures taken from the video: slower, so a separate allowance
STILLS = os.path.join(config.DATA_DIR, "cache", "stills.json")   # adult pictures already taken from the middle
FIRST_SEEN = os.path.join(config.DATA_DIR, "cache", "first-seen.json")   # item -> when Sofa first saw it
SAVED = os.path.join(config.DATA_DIR, "cache", "library.json")   # the lists the last full read made (load_saved())
SAVED_FORM = 1                      # (a saved file in another form is left alone)
HOME_VIDEOS = "Home Videos"         # phone and camera videos (Movies/Home Videos/Video 2023-05-12 14.30/...)
EXTRAS_DIRS = ("extras", "featurettes", "behind the scenes", "trailers", "bonus", "deleted scenes")
SERIES_DIRS = ("shows", "series", "tv", "tv shows", "tv series")
NOT_CATEGORIES = ("metadata", "performers")
PRIVATE = ("path", "thumb_path", "subs", "names", "read")


def private_key(text):
    """An ID part for the Adult section that doesn't spell out the title (URLs, logs, browser history)."""
    return "h" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def _jpeg_size(path):
    """(width, height) of a JPEG file, read from its header; None for anything else."""
    try:
        with open(path, "rb") as f:
            data = f.read(131072)
    except OSError:
        return None
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF or marker == 0x01 or 0xD0 <= marker <= 0xD8:
            i += 1 if marker == 0xFF else 2
            continue
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return None


def _tidy_title(title):
    """'pilot' -> 'Pilot' for titles that came from an all-lowercase file name."""
    if not title:
        return None
    return title[:1].upper() + title[1:] if title.islower() else title


class Library:
    def __init__(self):
        self.lock = threading.Lock()
        self.shows, self.movies, self.items = [], [], {}
        self.adult = {"shows": [], "movies": []}
        self.dirs = {}          # show/movie id -> its folder (for fixing artwork); never sent to browsers
        self.known_performers = set()
        self.art_pending = False
        self.art_waiting = False         # gentle mode: more pictures to take in the quiet hours
        self._art_failed = set()           # addresses and files that didn't work this session: don't retry every scan
        self.music = {"tracks": [], "albums": [], "artists": [], "videos": []}
        self.generated = 0      # 0 until the first read after starting has finished (or the saved lists are shown)
        self.from_saved = False  # the lists are the ones the last full read saved; the folders haven't been read yet
        self._saved_digest = None
        self.whole = True        # the last read had the main library in it (its drive was there: places.away)
        self.signature = None
        self.scanning = False
        self.quick = False
        self.last_scan_seconds = 0
        self._scan_lock = threading.Lock()
        self._problems = []
        self.last_problems = []
        self._stills = {}       # picture -> when Sofa took it from the video, or "keep" (it isn't one of Sofa's)
        self._first = None      # item -> when it arrived ("added"): moving it to a drive doesn't make it new
        self._first_changed = False
        self._eps_meta = {}      # show id -> its episode list from TVmaze, during a scan (for the episode guide)
        self._redo = {}         # "all" or a show/movie id -> when an admin asked for new pictures
        self._ls, self._ls_owner = None, None   # during a scan: folder -> its files, each folder read once
        self._count_lock = threading.Lock()     # (the allowances below are counted from several threads at once)

    # ------------------------------------------------------------ public views

    def public(self, adult=False):
        with self.lock:
            out = {"generated": self.generated, "shows": self.shows, "movies": self.movies}
            if adult:
                out["adult"] = self.adult
            return out

    def music_public(self):
        with self.lock:
            return dict(self.music, generated=self.generated)

    def item(self, item_id):
        with self.lock:
            return self.items.get(item_id)

    def item_at(self, path):
        """The id of the item whose file is at `path` (an absolute path), or None: made once per reading of the library."""
        with self.lock:
            index = getattr(self, "_at", None)
            if not index or index[0] is not self.items:
                index = self._at = (self.items, {os.path.abspath(i["path"]): k for k, i in self.items.items() if i.get("path")})
            return index[1].get(path)

    def find(self, entry_id):
        """A show or movie entry (as listed in public()) by id, from any section."""
        with self.lock:
            for group in (self.shows, self.movies, self.adult["shows"], self.adult["movies"]):
                for x in group:
                    if x["id"] == entry_id:
                        return x
        return None

    def drop(self, key):
        """Take something an admin just moved or deleted out of the lists right away; the next scan
        shows it where it went. New lists, so a page being sent right now isn't disturbed."""
        with self.lock:
            items = dict(self.items)
            items.pop(key, None)

            def keep(shows):
                out = []
                for s in shows:
                    if s["id"] == key:
                        for se in s["seasons"]:
                            for ep in se["episodes"]:
                                items.pop(ep["id"], None)
                        continue
                    if any(ep["id"] == key for se in s["seasons"] for ep in se["episodes"]):
                        seasons = [dict(se, episodes=[e for e in se["episodes"] if e["id"] != key]) for se in s["seasons"]]
                        s = dict(s, seasons=[se for se in seasons if se["episodes"]])
                        if not s["seasons"] and not s["extras"]:
                            continue
                    out.append(s)
                return out
            self.shows = keep(self.shows)
            self.movies = [m for m in self.movies if m["id"] != key]
            self.adult = dict(self.adult, shows=keep(self.adult["shows"]),
                              movies=[m for m in self.adult["movies"] if m["id"] != key])
            self.items = items
            self.generated = max(int(time.time()), self.generated + 1)

    def counts(self):
        with self.lock:
            return {"shows": len(self.shows), "movies": len(self.movies),
                    "episodes": sum(1 for i in self.items.values() if i["kind"] == "episode" and not i.get("adult")),
                    "extras": sum(1 for i in self.items.values() if i["kind"] == "extra"),
                    "adult": len(self.adult["shows"]) + len(self.adult["movies"]),
                    "tracks": len(self.music["tracks"]), "albums": len(self.music["albums"]),
                    "music_videos": len(self.music["videos"]),
                    "files": len(self.items)}

    def missing_details(self):
        """Shows and movies Sofa found nothing about (for the Server page's "Fix details" list)."""
        with self.lock:
            out = [{"id": s["id"], "kind": "show", "title": s["name"], "adult": s.get("adult", False)}
                   for s in self.shows + self.adult["shows"] if not s.get("source")]
            out += [{"id": m["id"], "kind": "movie", "title": m["title"], "year": m.get("year"), "adult": m.get("adult", False)}
                    for m in self.movies + self.adult["movies"] if not m.get("source")]
        return out

    # ------------------------------------------------------------ the lists, saved for the next start

    def _folders(self):
        """Where the lists came from: the main folders and each connected drive's (a drive that isn't there yet at
        a start means the saved lists aren't shown: its titles would be)."""
        return self.roots()

    def load_saved(self):
        """Right after starting: the lists as the last full read left them, so TVs and browsers see the library at once.
        Reading every folder again takes a couple of seconds on most computers, but after a reboot on a spinning disk
        (with everything else starting too) it took 16 s to over a minute, and TVs showed an empty library meanwhile. The
        folders are read straight after, as before, and their lists replace these. True when there were some."""
        if self.generated or places.away():
            return False             # (away: its titles would be shown, and can't be played; the lists are kept)
        try:
            with open(SAVED, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False
        if not isinstance(data, dict) or not isinstance(data.get("lists"), dict) or data.get("form") != SAVED_FORM or data.get("folders") != self._folders():
            return False             # another form, or the library's folders have moved since
        try:
            lists, generated = data["lists"], int(data["generated"])
            shows, movies, items, tunes, adult = (lists[k] for k in ("shows", "movies", "items", "music", "adult"))
            for item in items.values():
                if isinstance(item.get("names"), list):
                    item["names"] = tuple(item["names"])      # (as a read makes it)
        except (KeyError, TypeError, AttributeError, ValueError):
            return False                                       # (not whole)
        with self.lock:
            if self.generated:
                return False
            self.shows, self.movies, self.items, self.music, self.adult = shows, movies, items, tunes, adult
            self.dirs = lists.get("dirs") or {}
            self.generated, self.from_saved = generated, True
        return True

    def _save_lists(self, shows, movies, items, tunes, adult, dirs, generated):
        """After a full read: its lists, for load_saved() at the next start (written only when they changed; readable by
        Sofa alone, since they hold the Adult section's file names too)."""
        try:
            lists = json.dumps({"shows": shows, "movies": movies, "items": items, "music": tunes, "adult": adult,
                                "dirs": dirs}, ensure_ascii=False, separators=(",", ":"))
            folders = json.dumps(self._folders(), ensure_ascii=False)
            digest = hashlib.sha1((folders + lists).encode("utf-8")).hexdigest()     # (when they were read aside)
            if digest == self._saved_digest and os.path.exists(SAVED):
                return False
            text = '{"form":%d,"folders":%s,"generated":%d,"lists":%s}' % (SAVED_FORM, folders, generated, lists)
            part = SAVED + ".part"
            os.makedirs(os.path.dirname(SAVED), exist_ok=True)
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(part, SAVED)
        except Exception as exc:         # (never the read itself: the next start reads the folders, as before)
            if self._saved_digest != "failed":
                print("Saving the library's lists for the next start: %r" % (exc,), flush=True)
            self._saved_digest = "failed"
            return False
        self._saved_digest = digest
        return True

    # ------------------------------------------------------------ change detection

    @staticmethod
    def roots():
        out = {k: config.path(k) for k in ("music", "musicvideos")}
        for k in ("shows", "movies", "adult"):
            out.update(places.roots(k))                 # the main folders and every connected drive's
        return out

    def current_signature(self):
        h = hashlib.sha1()
        for key, root in sorted(self.roots().items()):
            for d, dirs, _files in os.walk(root):
                dirs[:] = sorted(x for x in dirs if not x.startswith("."))
                try:
                    h.update(("%s|%d\n" % (d, os.stat(d).st_mtime_ns)).encode())
                except OSError:
                    pass
        try:
            h.update(str(os.stat(metadata.OVERRIDES).st_mtime_ns).encode())
        except OSError:
            pass
        return h.hexdigest()

    def changed(self):
        return self.current_signature() != self.signature or (not self.whole and not places.away())

    # ------------------------------------------------------------ scanning

    def scan(self, reason="manual", quick=False):
        """Read the folders again. `quick`: only from details and pictures already saved (no internet,
        no new pictures), which takes seconds; right after starting, Sofa does that, then a full scan."""
        if not self._scan_lock.acquire(blocking=False):
            return False
        self.scanning, self.quick = True, quick
        metadata.saved_only(quick)
        started = time.time()
        self._ls, self._ls_owner = {}, threading.get_ident()
        try:
            whole = not places.away()
            signature = self.current_signature()
            self._downloads = self._stills_made = self._gentle_grabs = 0
            self._problems = []
            self._load_stills()
            self._load_first_seen()
            self._dirs = {}
            self._said = languages.remembered()      # what names said of languages before Sofa tidied them
            self._renames = {}
            self._known = set(self.known_performers)
            for _key, root in places.roots("adult"):
                try:
                    self._known.update(n for n in os.listdir(os.path.join(root, "Performers")) if not n.startswith("."))
                except OSError:
                    pass
            items = {}
            # Every place (the main folders, then each connected drive) adds to one library.
            shows, movies, a_shows, a_movies = [], [], [], []
            self._eps_meta = {}
            for key, root in places.roots("shows"):
                shows = self._merge_shows(shows, self._scan_shows(root, items, key))
            for s in shows:                          # a show on two drives: its guide counts both
                if s.get("places") and s["id"] in self._eps_meta:
                    for k in ("missing", "missing_count", "seasons_absent", "next_air"):
                        s.pop(k, None)
                    s.update(self._guide(self._eps_meta[s["id"]], {x["n"]: x["episodes"] for x in s["seasons"]}))
            for key, root in places.roots("movies"):
                movies += self._scan_movies(root, items, key)
            movies.sort(key=lambda m: ((m.get("collection") or m["title"]).lower(), m.get("year") or 0))
            for key, root in places.roots("adult"):
                s_, m_ = self._scan_adult(root, items, key)
                a_shows, a_movies = self._merge_shows(a_shows, s_), a_movies + m_
            adult = {"shows": a_shows, "movies": a_movies,
                     "categories": sorted({x["category"] for x in a_shows + a_movies},
                                          key=lambda c: (c != "Movies", c.lower() not in SERIES_DIRS, c.lower()))}
            try:
                tunes = music.scan(self.art_url, items, quick=quick)
            except Exception as exc:
                self._problem(config.path("music"), exc)
                tunes = self.music
            for s in shows + a_shows:                # (whole now: what its episodes share is said once)
                self._show_langs(s)
            with self.lock:
                self.shows, self.movies, self.items, self.music, self.adult = shows, movies, items, tunes, adult
                self.dirs = self._dirs
                self.known_performers = self._known
                self.generated = int(time.time())
                self.from_saved = False
                self.whole = whole and not places.away()
                self.signature = None if quick else signature     # a quick read is always followed by a full one
            from . import machine
            heavy = machine.heavy_ok()
            self.art_pending = not quick and (self._downloads > ART_DOWNLOADS_PER_SCAN
                                              or (heavy and self._stills_made > EPISODE_STILLS_PER_SCAN))
            self.art_waiting = not quick and not heavy and (self._stills_made > 15 or self._gentle_grabs > 25)
            self._save_stills()
            self._save_first_seen()
            if not quick and self.whole:         # (without the main library's drive, the lists saved with it stay)
                self._save_lists(shows, movies, items, tunes, adult, self._dirs, self.generated)
            self._migrate_ids()
            self.last_scan_seconds = round(time.time() - started, 1)
            if not quick:
                self.last_problems = list(self._problems)
            if self._problems:
                where, err = self._problems[0]
                store.log("error", "Couldn't read %d file(s) or folder(s) in the library, for example %s (%s)."
                          % (len(self._problems), where, err))
            if not quick:
                n_eps = sum(1 for i in items.values() if i["kind"] == "episode" and not i.get("adult"))
                store.log("scan", "Library updated: %d shows, %d episodes, %d movies, %d songs, %d music videos"
                          % (len(shows), n_eps, len(movies), len(tunes["tracks"]), len(tunes["videos"])),
                          {"reason": reason, "seconds": self.last_scan_seconds})
            return True
        finally:
            self._ls = None
            metadata.saved_only(False)
            self.scanning = self.quick = False
            self._scan_lock.release()

    @staticmethod
    def _merge_shows(have, new):
        """A show in two places (Season 1 here, Season 2 on a drive) is one show."""
        by_id = {s["id"]: s for s in have}
        out = list(have)
        for s in new:
            old = by_id.get(s["id"])
            if not old:
                out.append(s)
                by_id[s["id"]] = s
                continue
            seasons = {x["n"]: dict(x, episodes=list(x["episodes"])) for x in old["seasons"]}
            for x in s["seasons"]:
                if x["n"] in seasons:
                    seasons[x["n"]]["episodes"] = sorted(seasons[x["n"]]["episodes"] + x["episodes"],
                                                         key=lambda e: (e.get("e") or 0, e["id"]))
                    seasons[x["n"]]["poster"] = seasons[x["n"]]["poster"] or x.get("poster")
                else:
                    seasons[x["n"]] = x
            merged = dict(old, seasons=[seasons[n] for n in sorted(seasons)], extras=old["extras"] + s["extras"],
                          added=max(old["added"], s["added"]), places=sorted(set(old.get("places", [old.get("place", "")]) +
                                                                                [s.get("place", "")])))
            for k in ("poster", "backdrop", "logo", "summary", "genres", "source"):
                merged[k] = merged.get(k) or s.get(k)
            out[out.index(old)] = Library._show_langs(merged, trim=False)
            by_id[s["id"]] = merged
        return out

    def place_counts(self):
        """{place id: {"shows", "movies", "adult", "bytes"}} for Server → Storage ("" is this computer)."""
        out = {}
        with self.lock:
            for i in self.items.values():
                if i["kind"] not in ("episode", "movie", "extra"):
                    continue
                p = places.place_of(i["path"])
                c = out.setdefault(p["id"] if p else "", {"shows": set(), "movies": 0, "adult": 0, "bytes": 0})
                c["bytes"] += i.get("size") or 0
                if i.get("adult"):
                    c["adult"] += 1
                elif i["kind"] == "movie":
                    c["movies"] += 1
                elif i.get("show_id"):
                    c["shows"].add(i["show_id"])
        for c in out.values():
            c["shows"] = len(c["shows"])
        return out

    def _problem(self, path, exc, adult=False):
        """Something in the library that couldn't be read (a broken link, a folder Sofa may not open):
        skip it, carry on, and say so once at the end of the scan."""
        if self.quick:
            return                  # the full scan right after says it
        where = "a file in the Adult section" if adult else path
        why = (getattr(exc, "strerror", None) or str(exc))[:200]
        self._problems.append((where, why))
        print("Library: couldn't read %s (%s)" % (where, why), flush=True)

    def _load_stills(self):
        try:
            with open(STILLS, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        if "files" not in data:              # 0.3.1 kept just the pictures
            data = {"files": data, "redo": {}}
        self._stills, self._redo = data["files"], data.get("redo") or {}

    def _load_first_seen(self):
        if self._first is not None:
            return
        try:
            with open(FIRST_SEEN, encoding="utf-8") as f:
                self._first, self._first_boot = json.load(f), False
        except (OSError, ValueError):
            self._first, self._first_boot = {}, True       # the first time: each file's own date, as before

    def _save_first_seen(self):
        if not self._first_changed:
            return
        try:
            with open(FIRST_SEEN + ".part", "w", encoding="utf-8") as f:
                json.dump(self._first, f)
            os.replace(FIRST_SEEN + ".part", FIRST_SEEN)
            self._first_changed, self._first_boot = False, False
        except OSError:
            pass

    def _save_stills(self):
        try:
            os.makedirs(os.path.dirname(STILLS), exist_ok=True)
            with open(STILLS + ".part", "w", encoding="utf-8") as f:
                json.dump({"files": self._stills, "redo": self._redo}, f)
            os.replace(STILLS + ".part", STILLS)
        except OSError:
            pass

    def new_pictures(self, entry_id=None):
        """An admin asked for new pictures from the videos: for one show or movie, or (None) everything.
        Only pictures Sofa took from the videos are replaced; covers and pictures you added stay."""
        with self.lock:
            if not self.scanning:
                self._load_stills()
            self._redo[entry_id or "all"] = int(time.time())
            self._save_stills()
            self.art_pending = True

    @staticmethod
    def art_url(key, path):
        if not path:
            return None
        try:
            version = "?v=%d" % os.stat(path).st_mtime
        except OSError:
            version = ""
        return "/art/%s/%s%s" % (key, os.path.relpath(path, places.folder_for(key) or config.path(key)).replace(os.sep, "/"), version)

    def _files(self, directory):
        """The files in a folder, read once a scan (a season's folder was read again for every episode in it, and
        its pictures looked for one by one: on a drive that's a seek each). None outside a scan, and in any thread
        but the scan's own: those look at the folder itself."""
        ls = self._ls
        if ls is None or self._ls_owner != threading.get_ident():
            return None
        got = ls.get(directory)
        if got is None:
            try:
                with os.scandir(directory) as it:
                    got = frozenset(e.name for e in it if e.is_file())
            except OSError:
                got = frozenset()
            ls[directory] = got
        return got

    def _wrote(self, path):
        """A picture Sofa just saved: its folder is read again the next time it's asked about."""
        ls = self._ls
        if ls is not None:
            ls.pop(os.path.dirname(path), None)

    def find_art(self, directory, kind):
        names = self._files(directory)
        for name in ART[kind]:
            p = os.path.join(directory, name)
            if (name in names) if names is not None else os.path.isfile(p):
                return p
        return None

    def sidecars(self, directory, stem):
        thumb, subs = None, []
        for folder, name in (("metadata", stem + ".jpg"), ("", stem + ".jpg"), ("", stem + "-thumb.jpg")):
            where = os.path.join(directory, folder) if folder else directory
            names = self._files(where)
            if (name in names) if names is not None else os.path.isfile(os.path.join(where, name)):
                thumb = os.path.join(where, name)
                break
        names = self._files(directory)
        if names is None:
            try:
                names = os.listdir(directory)
            except OSError:
                names = []
        for n in sorted(names):
            base, ext = os.path.splitext(n)
            if ext.lower() in naming.SUB_EXT and (base == stem or base.startswith(stem + ".")):
                lang = base[len(stem) + 1:] or "und"
                subs.append({"lang": lang, "path": os.path.join(directory, n)})
        return thumb, subs

    @staticmethod
    def _from_file(item, info):
        """What a title's entry takes from the reading of its file (None: not read yet): how long, how tall, and
        its languages (sofa/languages.py). The scan and the reading ahead (refresh) both come here."""
        langs = languages.compact(languages.of(info, item.get("names") or (), item.get("subs") or ()))
        return {"duration": round(info["duration"]) if (info or {}).get("duration") else None,
                "height": ((info or {}).get("video") or {}).get("height"), "langs": langs,
                "read": (info.get("d") or 1) if info else 0}

    def refresh(self, ids):
        """Files read since the scan (the reading ahead, sofa/watcher.py): their entries take the length, picture
        size and languages now, without another scan. New lists, so a page being sent right now isn't disturbed.
        True when something a page shows changed."""
        with self.lock:
            fresh, seen = {}, False
            for item_id in ids:
                item = self.items.get(item_id)
                if not item or item.get("kind") not in ("episode", "movie", "extra"):
                    continue
                new = dict(item, **self._from_file(item, media.probe(item["path"], cached_only=True)))
                if new["langs"] is None:
                    del new["langs"]
                if new != item:
                    fresh[item_id] = new
                    seen = seen or any(new.get(k) != item.get(k) for k in ("duration", "height", "langs"))
            if not fresh:
                return False
            self.items = {k: fresh.get(k, v) for k, v in self.items.items()}
            if not seen:
                return False

            def entry(e):
                new = fresh.get(e["id"])
                if not new:
                    return e
                out = dict(e, duration=new["duration"], height=new["height"])
                out["langs"] = new.get("langs")           # (an episode: None is "nothing known", not its show's usual)
                if out["langs"] is None and new["kind"] != "episode":
                    del out["langs"]
                return out

            def show(s_):
                if not any(e["id"] in fresh for se in s_["seasons"] for e in se["episodes"]) \
                        and not any(e["id"] in fresh for e in s_["extras"]):
                    return s_
                out = dict(s_, seasons=[dict(se, episodes=[entry(e) for e in se["episodes"]]) for se in s_["seasons"]],
                           extras=[entry(e) for e in s_["extras"]])
                return self._show_langs(out)
            self.shows = [show(x) for x in self.shows]
            self.movies = [entry(x) for x in self.movies]
            self.adult = dict(self.adult, shows=[show(x) for x in self.adult["shows"]],
                              movies=[entry(x) for x in self.adult["movies"]])
            self.generated = max(int(time.time()), self.generated + 1)
            return True

    @staticmethod
    def _show_langs(show, trim=True):
        """A show's languages: its episodes', gathered (which it has, and in how many episodes). With `trim` (once
        the show is whole: a show on two drives is merged first, each part with its episodes' own), the set most of its
        episodes share is said once, on the show ("each"), and left off those episodes: a show's 200 episodes are
        nearly always alike, and the library's list is fetched whole by every app (a Pi 3 reads all of it). An episode
        with no "langs" has its show's "each"; one Sofa knows nothing of says null. New episode entries, never changed
        ones: a list being sent right now isn't disturbed."""
        each = (show.get("langs") or {}).get("each")
        full = {e["id"]: (e["langs"] if "langs" in e else each) for se in show["seasons"] for e in se["episodes"]}
        got = languages.gather(full.values())
        counts = {}
        for v in full.values():
            if v:
                key = json.dumps(v, sort_keys=True)
                counts[key] = counts.get(key, 0) + 1
        usual = max(counts, key=counts.get) if trim and counts and max(counts.values()) > 1 else None
        each = json.loads(usual) if usual else None

        def entry(e):
            mine = full[e["id"]]
            want = {} if each is not None and mine == each else {"langs": mine} if (mine or each is not None) else {}
            if ({"langs": e["langs"]} if "langs" in e else {}) == want:
                return e
            out = {k: v for k, v in e.items() if k != "langs"}
            out.update(want)
            return out
        show["seasons"] = [dict(se, episodes=[entry(e) for e in se["episodes"]]) for se in show["seasons"]]
        if got and each is not None:
            got["each"] = each
        if got:
            show["langs"] = got
        else:
            show.pop("langs", None)
        return show

    def _names_before(self, path):
        """The names this file and the folders above it had before Sofa tidied them, where they said something of
        its languages (sofa.languages.remember)."""
        said = getattr(self, "_said", None)
        if not said:
            return ()
        out, at = [], path
        for _ in range(4):                               # the file, its folder, the season's, the show's
            out += said.get(at) or []
            at = os.path.dirname(at)
        return tuple(out)

    def _media(self, path, kind, item_id, folder=None):
        st = os.stat(path)
        directory, name = os.path.split(path)
        stem, ext = os.path.splitext(name)
        thumb, subs = self.sidecars(directory, stem)
        info = media.probe(path, cached_only=True) or None
        # "added": when Sofa first saw it. Something new counts from when it arrived here (a copied file
        # keeps its old date; the change time doesn't), and moving it to another drive later doesn't change it.
        added = (self._first or {}).get(item_id)
        if added is None:
            added = int(st.st_mtime if self._first is None or self._first_boot else max(st.st_mtime, st.st_ctime))
            if self._first is not None:
                self._first[item_id], self._first_changed = added, True
        item = {"id": item_id, "kind": kind, "ext": ext.lower()[1:], "size": st.st_size,
                "added": added, "thumb_path": thumb, "subs": subs, "path": path,
                # (the names its languages may be read from: its own, its folder's, its show's)
                "names": tuple(n for n in (stem, os.path.basename(directory), folder) if n) + self._names_before(path)}
        got = self._from_file(item, info)
        if got["langs"] is None:
            del got["langs"]                         # (nothing to say: nothing sent, one entry per file adds up)
        item.update(got)
        return item

    def _migrate_ids(self):
        """Adult IDs used to contain the title; move everyone's progress (and the rest) to the new ones, once."""
        if not self._renames or store.migrated("adult-private-ids"):
            return
        for old, new in self._renames.items():
            for table in ("progress", "likes", "markers", "conversions"):
                try:
                    store.ex("UPDATE OR IGNORE %s SET item = ? WHERE item = ?" % table, new, old)
                except Exception:
                    pass        # a table that doesn't exist yet
            fix = metadata.override(old)
            if fix:
                metadata.set_override(new, fix)
                metadata.set_override(old, None)

    def _budget(self, episode=False):
        if self.quick:
            return False
        if episode:
            from . import machine
            with self._count_lock:
                self._stills_made += 1
                made = self._stills_made
            # (the same allowance however many cores take them: with more, the read is done sooner, and the reads after
            # it take the rest; 120 a core made a read with four of them take longer than one with one)
            return made <= (EPISODE_STILLS_PER_SCAN if machine.heavy_ok() else 15)
        with self._count_lock:
            self._downloads += 1
            return self._downloads <= ART_DOWNLOADS_PER_SCAN

    def _ready(self, dest):
        """Can artwork be saved at `dest`? (Not on a read-only drive, or in a folder Sofa may not write to.)"""
        folder = os.path.dirname(dest)
        if folder in self._art_failed:
            return False
        try:
            places.make(folder)
            if os.access(folder, os.W_OK):
                return True
        except OSError:
            pass
        self._art_failed.add(folder)
        return False

    def _fetch_art(self, url, dest, episode=False):
        if self.quick or not url or url in self._art_failed or not self._ready(dest) or not self._budget(episode):
            return False
        if metadata.download(url, dest):
            self._wrote(dest)
            return True
        self._art_failed.add(url)
        return False

    def _grab_still(self, video, dest, where=0.15, episode=False, replace=False):
        """A frame from the video as artwork, for things no service knows (home videos, adult videos,
        episodes without a picture). `where`: how far in (episodes: past the intro; adult: the middle)."""
        if os.path.exists(dest) and not replace:
            return True
        if self.quick or video in self._art_failed or not media.tool("ffmpeg") or not self._ready(dest) \
                or not self._budget(episode):
            return False
        from . import machine
        if not machine.heavy_ok():                 # gentle mode, daytime: a few now, the rest in the quiet hours
            with self._count_lock:
                self._gentle_grabs += 1
                if self._gentle_grabs > 25:
                    return False
        info = media.probe(video, cached_only=True) or media.probe(video) or {}
        at = max(12.0, (info.get("duration") or 0) * where)
        if media.extract_frame(video, dest, at):
            self._wrote(dest)
            return True
        self._art_failed.add(video)
        return False

    def _video_still(self, video, art, dest, where, owner, auto=False, episode=False):
        """A picture taken from the video itself, at `dest` (or replacing `art`, when that's an older one
        Sofa took itself: for adult videos (`auto`) always, for everything else when an admin asked for
        new pictures). Covers that came from TVmaze, TMDB, ThePornDB, a saved link or you are left alone."""
        if art and not self._replaceable(art, video, owner, auto):
            return art
        if art and isinstance(self._stills.get(art), int):     # asked again for one Sofa took this way: a bit further in
            where = 0.1 + (where + 0.13 * (1 + self._stills.get(art, 0) % 4) - 0.1) % 0.75
        target = art or dest
        if self._grab_still(video, target, where, episode=episode, replace=bool(art)):
            self._stills[target] = int(time.time())
            return target
        return art

    def _is_still(self, art):
        """A picture Sofa took from the video (not a cover from a service or from you)."""
        mark = self._stills.get(art) if art else None
        return mark is not None and mark != "keep"

    def _replaceable(self, art, video, owner, auto):
        if self.quick:
            return False
        mark = self._stills.get(art)
        if mark == "keep":
            return False
        asked = max(self._redo.get("all", 0), self._redo.get(owner, 0))
        if mark is not None:                   # one Sofa took: again only if asked since
            return asked > (mark if isinstance(mark, int) else 0)
        if not (auto or asked):
            return False
        info = media.probe(video, cached_only=True) or media.probe(video) or {}
        v = info.get("video") or {}
        if not (v.get("width") and v.get("height")):
            return False                       # can't tell yet (ffprobe missing, or unreadable)
        size, w = _jpeg_size(art), min(1280, v["width"])
        if size and size[0] == w and abs(size[1] - v["height"] * w / v["width"]) <= 2:
            return True                        # exactly the video's frame size: a frame Sofa grabbed
        self._stills[art] = "keep"
        return False

    @staticmethod
    def _videos(directory):
        try:
            return sorted(os.path.join(directory, f) for f in os.listdir(directory)
                          if os.path.splitext(f)[1].lower() in naming.VIDEO_EXT and not f.startswith("."))
        except OSError:
            return []

    # ------------------------------------------------------------ the Adult section

    @staticmethod
    def looks_like_show(d):
        """A folder of episodes: it has Season folders, or several videos named like episodes."""
        try:
            names = os.listdir(d)
        except OSError:
            return False
        if any(naming.season_of_dir(n) is not None and os.path.isdir(os.path.join(d, n)) for n in names):
            return True
        stems = [os.path.splitext(n)[0] for n in names if os.path.splitext(n)[1].lower() in naming.VIDEO_EXT]
        eps = [s for s in stems if naming.parse_episode(s) or naming.EPISODE_ONLY.search(s)]
        return len(eps) >= 2 and len(eps) >= len(stems) * 0.6

    def _scan_adult(self, root, items, art_key="adult"):
        """Every folder at the top of Adult/ is a category ("Movies", "Hentai", "Series", "Collections", ...).
        Inside one: movie folders, loose videos, collections (a folder of movie folders) and series
        (folders of episodes) are all recognised. Loose videos right in Adult/ go under "Movies"."""
        shows, movies = [], []
        if not os.path.isdir(root):
            return shows, movies

        def tag(entries, category):
            for e in entries:
                e["category"] = category
                for s in e.get("seasons", []):
                    for ep in s["episodes"]:
                        items[ep["id"]]["category"] = category
                if e["id"] in items:
                    items[e["id"]]["category"] = category
            return entries

        def show(d, folder, category):
            found = self._scan_show_safely(d, folder, items, art_key, prefix="a", adult=True)
            if found:
                shows.extend(tag([found], category))

        def category(name, p):
            subdirs = [s for s in os.listdir(p) if os.path.isdir(os.path.join(p, s)) and not s.startswith(".")]
            vids = self._videos(p)
            if name.lower() in SERIES_DIRS:              # "Shows", "Series", "TV": named as you named the folder
                for s in sorted(subdirs, key=str.lower):
                    show(os.path.join(p, s), s, name)
                return
            if vids and len(self.movie_groups(vids)) == 1 and not any(self._videos(os.path.join(p, s)) for s in subdirs) \
                    and not self.looks_like_show(p):
                singles.append(name)                      # a single movie folder sitting at the top
                return
            if self.looks_like_show(p):                   # a series sitting at the top
                show(p, name, series_name)
                return
            series = [s for s in subdirs if self.looks_like_show(os.path.join(p, s))]
            for s in sorted(series, key=str.lower):
                show(os.path.join(p, s), s, name)
            movies.extend(tag(self._scan_movies(p, items, art_key, prefix="a", adult=True,
                                                skip=tuple(s.lower() for s in series)), name))

        top_files, singles = [], []
        try:
            names = sorted(os.listdir(root), key=str.lower)
        except OSError as exc:
            self._problem(root, exc)
            names = []
        series_name = next((n for n in names if n.lower() in SERIES_DIRS and os.path.isdir(os.path.join(root, n))), "Shows")
        for name in names:
            p = os.path.join(root, name)
            if name.startswith(".") or name.lower() in NOT_CATEGORIES:
                continue
            if os.path.isfile(p):
                if os.path.splitext(name)[1].lower() in naming.VIDEO_EXT:
                    top_files.append(p)
                continue
            if os.path.isdir(p):
                try:
                    category(name, p)
                except Exception as exc:
                    self._problem(p, exc, adult=True)
        if top_files or singles:
            movies += tag(self._scan_movies(root, items, art_key, prefix="a", adult=True, only=set(singles),
                                            files=top_files), "Movies")
        return shows, movies

    # ------------------------------------------------------------ shows

    def _scan_shows(self, root, items, art_key, prefix="", adult=False):
        shows = []
        if not os.path.isdir(root):
            return shows
        try:
            names = sorted(os.listdir(root), key=str.lower)
        except OSError as exc:
            self._problem(root, exc, adult)
            return shows
        for name in names:
            d = os.path.join(root, name)
            if os.path.isdir(d) and not name.startswith("."):
                show = self._scan_show_safely(d, name, items, art_key, prefix, adult)
                if show:
                    shows.append(show)
        return shows

    def _scan_show_safely(self, show_dir, folder, items, art_key="shows", prefix="", adult=False):
        """One show that can't be read doesn't stop the rest of the library."""
        try:
            return self._scan_show(show_dir, folder, items, art_key, prefix, adult)
        except Exception as exc:
            self._problem(show_dir, exc, adult)
            return None

    def _scan_show(self, show_dir, folder, items, art_key="shows", prefix="", adult=False):
        name, year = naming.show_name(folder)
        slug = naming.slug(name)
        if adult:
            old_slug, slug = slug, private_key(slug)
            self._renames[prefix + "s:" + old_slug] = prefix + "s:" + slug
        show_id = prefix + "s:" + slug
        episodes, extras, season_art = [], [], {}
        try:
            flat = not any(naming.season_of_dir(n) is not None for n in os.listdir(show_dir)
                           if os.path.isdir(os.path.join(show_dir, n)))
        except OSError:
            flat = False
        for d, dirs, files in os.walk(show_dir):
            dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "metadata")
            rel_parts = [p for p in os.path.relpath(d, show_dir).split(os.sep) if p != "."]
            seasons_seen = [naming.season_of_dir(p) for p in rel_parts]
            dir_season = next((s for s in reversed(seasons_seen) if s is not None), None)
            if dir_season is None and flat and not rel_parts:
                dir_season = 1                            # "Show/Episode 01.mkv" with no Season folders
            in_extras = any(p.lower() in EXTRAS_DIRS for p in rel_parts)
            if rel_parts and seasons_seen[0] is not None and len(rel_parts) == 1:
                season_art.setdefault(seasons_seen[0], self.find_art(d, "poster"))
            for f in sorted(files):
                stem, ext = os.path.splitext(f)
                if ext.lower() not in naming.VIDEO_EXT or f.startswith("."):
                    continue
                path = os.path.join(d, f)
                ep = None if in_extras else naming.parse_episode(stem, dir_season, in_show=True)
                if not ep and not in_extras and not adult:    # "The News Hour 2026-11-18" in a daily show's folder
                    ep = naming.parse_dated(stem)
                if ep:
                    episodes.append((ep, path))
                else:
                    extras.append(path)
        if not episodes and not extras:
            return None

        fix = metadata.override(show_id)
        info, eps_meta = {}, {}
        show_meta = metadata.tv_show(name, year, fix) if episodes and not adult else None
        if show_meta:
            info = metadata.show_info(show_meta)
            eps_meta = metadata.episodes(show_meta)
            if info.get("canonical") and (fix or naming.norm(info["canonical"]) == naming.norm(name)):
                name = info["canonical"]
        if not adult:          # a Kodi tvshow.nfo fills in what the lookups didn't find (all there is, offline)
            local = sidecars.show(show_dir)
            for k, v in local.items():
                if not info.get(k):
                    info[k] = v
            if local and not info.get("source"):
                info["source"] = "Saved with the files"
        poster = self.find_art(show_dir, "poster")
        backdrop = self.find_art(show_dir, "backdrop")
        if not poster and self._fetch_art(info.get("poster_url"), os.path.join(show_dir, "folder.jpg")):
            poster = os.path.join(show_dir, "folder.jpg")
        if not backdrop and self._fetch_art(info.get("backdrop_url"), os.path.join(show_dir, "backdrop.jpg")):
            backdrop = os.path.join(show_dir, "backdrop.jpg")
        cover = None       # the show's cover decided from its first episode: with the episodes' pictures, after the loop
        if episodes and (adult or not show_meta):
            cover = (episodes[0][1], poster, os.path.join(show_dir, "folder.jpg"), 0.5 if adult else 0.15, show_id, True, False)

        seasons = {}
        seen = set()
        stills = []        # episodes whose picture is taken from the video: several at once, after this loop
        for ep, path in sorted(episodes, key=lambda x: (x[0]["s"], x[0]["e"], x[1])):
            item_id = "%se:%s:%d:%d" % (prefix, slug, ep["s"], ep["e"])
            n = 2
            while item_id in seen:
                item_id = "%se:%s:%d:%d:%d" % (prefix, slug, ep["s"], ep["e"], n)
                n += 1
            seen.add(item_id)
            if adult:
                self._renames["%se:%s:%d:%d" % (prefix, old_slug, ep["s"], ep["e"])] = item_id
            try:
                item = self._media(path, "episode", item_id, folder)
                if not adult:                       # its rights record, its own or its show's (sofa/rights.py)
                    item["rights"] = rights.public(rights.read(path) or rights.for_folder(show_dir))
            except OSError as exc:
                self._problem(path, exc, adult)
                continue
            meta = eps_meta.get((ep["s"], ep["e"])) or ({} if adult else sidecars.read(path))   # else the episode's .nfo
            dest = os.path.join(os.path.dirname(path), "metadata", os.path.splitext(os.path.basename(path))[0] + ".jpg")
            if not adult and not item["thumb_path"] and self._fetch_art(meta.get("thumb_url"), dest, episode=True):
                item["thumb_path"] = dest
            else:
                stills.append((item, (path, item["thumb_path"], dest, 0.5 if adult else 0.3, show_id,
                                      adult or not show_meta, not adult)))
            item.update(show_id=show_id, show_name=name, s=ep["s"], e=ep["e"], e2=ep.get("e2"), adult=adult,
                        title=meta.get("title") or _tidy_title(ep.get("title")), summary=meta.get("summary"),
                        aired=meta.get("aired") or meta.get("date") or ep.get("date"),    # (a daily show's: its day)
                        runtime=meta.get("runtime"))
            items[item_id] = item
            seasons.setdefault(ep["s"], []).append(item)
        if stills or cover:
            from . import hardware
            jobs = ([(None, cover)] if cover else []) + stills
            got = hardware.each(lambda s: self._video_still(*s[1][:5], auto=s[1][5], episode=s[1][6]), jobs)
            if cover:
                poster = got.pop(0)
            for (item, _args), thumb in zip(stills, got):
                item["thumb_path"] = thumb
        extra_items = []
        for path in extras:
            title = naming.clean(os.path.splitext(os.path.basename(path))[0]) or "Extra"
            item_id = "%sx:%s:%s" % (prefix, slug, private_key(title) if adult else naming.slug(title))
            try:
                item = self._media(path, "extra", item_id, folder)
            except OSError as exc:
                self._problem(path, exc, adult)
                continue
            item.update(show_id=show_id, show_name=name, title=title, adult=adult)
            items[item_id] = item
            extra_items.append(item)

        def pub(i):
            out = {k: v for k, v in i.items() if k not in PRIVATE}
            out["thumb"] = self.art_url(art_key, i["thumb_path"])
            out["file"] = os.path.basename(i["path"])
            out["subs"] = len(i["subs"])
            return out

        self._dirs[show_id] = show_dir
        # (the show's own items: every item read so far was looked at for each show, and that grew as the square of
        # the library: a third of a quick read of 22,000 files)
        added = max([i["added"] for eps in seasons.values() for i in eps] + [i["added"] for i in extra_items] or [0])
        show = {"id": show_id, "name": name, "added": added, "adult": adult, "folder": folder, "place": art_key.partition("~")[2],
                "poster_still": self._is_still(poster),
                "poster": self.art_url(art_key, poster), "backdrop": self.art_url(art_key, backdrop),
                "logo": self.art_url(art_key, self.find_art(show_dir, "logo")),
                "seasons": [{"n": n, "poster": self.art_url(art_key, season_art.get(n)),
                             "episodes": [pub(i) for i in eps]} for n, eps in sorted(seasons.items())],
                "extras": [pub(i) for i in sorted(extra_items, key=lambda i: i["title"].lower())]}
        show.update({k: info.get(k) for k in ("summary", "genres", "premiered", "ended", "network", "rating", "runtime",
                                               "source")})
        if info.get("original"):
            show["original"] = info["original"]
        if year and not show.get("premiered"):
            show["premiered"] = "%d-01-01" % year
        if not adult:
            show["rights"] = rights.public(rights.for_folder(show_dir))
        if eps_meta:
            self._eps_meta[show_id] = eps_meta
            show.update(self._guide(eps_meta, seasons))
        return self._show_langs(show, trim=False)

    @staticmethod
    def _guide(eps_meta, seasons):
        """From the episode list TVmaze gave (no extra lookups): episodes that have aired but aren't here, in
        the seasons you have (the gaps), seasons that aren't here at all, and the next episode to air."""
        have = set()
        for eps in seasons.values():
            for i in eps:
                for e in range(i["e"], (i.get("e2") or i["e"]) + 1):
                    have.add((i["s"], e))
        here = {n for n in seasons if n}
        today = time.strftime("%Y-%m-%d")
        gaps, absent, upcoming = [], {}, []
        for (s, e), m in eps_meta.items():
            aired = m.get("aired")
            if not s or e is None or (s, e) in have or not aired:
                continue
            if aired > today:
                upcoming.append((aired, s, e, m.get("title")))
            elif s in here:
                gaps.append({"s": s, "e": e, "title": m.get("title"), "aired": aired})
            else:
                absent[s] = absent.get(s, 0) + 1
        out = {}
        if gaps:
            gaps.sort(key=lambda g: (g["s"], g["e"]))
            out["missing"], out["missing_count"] = gaps[:300], len(gaps)
        if absent:
            out["seasons_absent"] = [{"n": n, "count": c} for n, c in sorted(absent.items())][:40]
        if upcoming:
            aired, s, e, title = min(upcoming)
            out["next_air"] = {"s": s, "e": e, "title": title, "aired": aired}
        return out

    # ------------------------------------------------------------ movies

    @staticmethod
    def movie_groups(videos):
        """Split a folder's videos into movies: {key: [paths]}. Two parts of one movie (CD1/CD2) stay together;
        small files next to a big one (samples, featurettes) don't count as movies of their own."""
        if not videos:
            return {}
        sizes = {v: _size(v) for v in videos}
        sizes = {v: n for v, n in sizes.items() if n >= 0}       # a broken link or a file that just went away
        if not sizes:
            return {}
        biggest = max(sizes.values())
        groups = {}
        for v in sizes:
            stem = os.path.splitext(os.path.basename(v))[0]
            if sizes[v] < biggest * 0.2 or "sample" in stem.lower().split():
                continue
            title, year = naming.parse_movie(stem)
            groups.setdefault((naming.norm(naming.strip_part(title)), year), []).append(v)
        return groups

    def _scan_movies(self, root, items, art_key, prefix="", adult=False, skip=(), only=None, files=None):
        """`only`/`files`: look at just these top-level folders and these loose files (the Adult root)."""
        movies = []
        later = []         # movies whose picture is decided from the video (it's read: ffprobe): several at once, at the end
        if not os.path.isdir(root):
            return movies

        def add(path, title, year, directory, collection):
            try:
                add_one(path, title, year, directory, collection)
            except Exception as exc:     # one unreadable file doesn't stop the rest
                self._problem(path, exc, adult)

        def add_one(path, title, year, directory, collection):
            item_id = "%sm:%s:%s" % (prefix, naming.slug(title), year or "")
            if item_id in items:
                item_id += ":" + naming.slug(os.path.basename(path))
            stem = os.path.splitext(os.path.basename(path))[0]
            side, scene = {}, {}
            if adult:
                old_id = item_id
                basis = os.path.basename(directory) if directory else stem
                item_id = "%sm:%s" % (prefix, private_key(basis))
                n = 2
                while item_id in items:
                    item_id = "%sm:%s" % (prefix, private_key("%s|%d" % (basis, n)))
                    n += 1
                self._renames[old_id] = item_id
                side = sidecars.read(path)
                scene = naming.parse_scene(stem, self._known)
                if not (scene.get("studio") or scene.get("date")) and directory:
                    scene = naming.parse_scene(os.path.basename(directory), self._known)
                title = side.get("title") or scene.get("title") or title
                year = year if year and not scene.get("date") else (side.get("year") or scene.get("year") or year)
            item = self._media(path, "movie", item_id)
            if not adult:
                item["rights"] = rights.public(rights.read(path))
            fix = metadata.override(item_id)
            home = not adult and collection == HOME_VIDEOS and not fix
            if home:                                  # your own videos: their date is the name, nothing to look up
                title, year = os.path.basename(directory) if directory else stem, None
            meta = {} if home else metadata.movie(title, year, fix, adult=adult) or {}
            if not adult:  # an .nfo next to a movie fills in what the lookups didn't find
                side = sidecars.read(path)
                for k, v in (("summary", side.get("summary")), ("genres", side.get("tags")), ("studio", side.get("studio"))):
                    if v and not meta.get(k):
                        meta[k] = v
                if side and not meta.get("source"):
                    meta["source"] = "Saved with the file"
            if adult:      # details: a fix or ThePornDB first, then the files next to it, then the name
                for k in ("summary", "studio", "date", "performers", "poster_url"):
                    if not meta.get(k) and side.get(k):
                        meta[k] = side[k]
                meta.setdefault("genres", side.get("tags") or [])
                meta["studio"] = meta.get("studio") or scene.get("studio")
                meta["date"] = meta.get("date") or scene.get("date")
                meta["performers"] = meta.get("performers") or scene.get("performers") or []
                own = naming.file_says((media.probe(path, cached_only=True) or {}).get("tags"), saved=side.get("source") == "download")
                meta["performers"] = meta["performers"] or own["performers"]    # (last: what the file's own tags say)
                meta["genres"] = meta["genres"] or own["tags"]
                self._known.update(meta["performers"])
                if not meta.get("source") and side:
                    meta["source"] = "Saved with the file" if side.get("source") == "nfo" else "Saved from a link"
            poster = self.find_art(directory, "poster") if directory else None
            backdrop = self.find_art(directory, "backdrop") if directory else None
            if directory and not poster and self._fetch_art(meta.get("poster_url"), os.path.join(directory, "folder.jpg")):
                poster = os.path.join(directory, "folder.jpg")
            if directory and not backdrop and self._fetch_art(meta.get("backdrop_url"), os.path.join(directory, "backdrop.jpg")):
                backdrop = os.path.join(directory, "backdrop.jpg")
            dest = (os.path.join(directory, "folder.jpg") if directory else
                    os.path.join(os.path.dirname(path), "metadata", os.path.splitext(os.path.basename(path))[0] + ".jpg"))
            current = poster or item["thumb_path"]

            def finish(art, slot=None):
                cover = poster
                if art and directory:
                    cover = art
                elif art:
                    item["thumb_path"] = art
                shown = meta.get("canonical") or title
                item.update(title=shown, year=year or meta.get("year") or (int(meta["date"][:4]) if meta.get("date") else None),
                            collection=collection or meta.get("collection"),
                            summary=meta.get("summary"), rating=meta.get("rating"), adult=adult,
                            **{k: meta.get(k) for k in ("genres", "runtime", "tagline", "certificate", "studio",
                                                        "performers", "date", "source")})
                if meta.get("original"):
                    item["original"] = meta["original"]
                items[item_id] = item
                self._dirs[item_id] = directory
                out = {k: v for k, v in item.items() if k not in PRIVATE}
                out.update(place=art_key.partition("~")[2], poster_still=self._is_still(cover or item["thumb_path"]),
                           poster=self.art_url(art_key, cover or item["thumb_path"]),
                           backdrop=self.art_url(art_key, backdrop),
                           logo=self.art_url(art_key, self.find_art(directory, "logo") if directory else None),
                           file=os.path.basename(path), subs=len(item["subs"]))
                if slot is None:
                    movies.append(out)
                else:
                    movies[slot] = out

            if not current and meta.get("poster_url") and self._fetch_art(meta["poster_url"], dest):
                finish(dest)
            elif current and (side or meta.get("poster_url")):
                finish(current)                     # it came with the video, or from a service: keep it
            else:
                # Decided from the video at the end of this folder, several at once (hardware.each): whether the
                # cover is a picture Sofa took (the video is read for its size), or a new one. Its id is taken now, so
                # another movie of the same name gets the same id as before.
                items[item_id] = item
                movies.append(None)
                later.append((finish, len(movies) - 1, path, (path, current, dest, 0.5 if adult else 0.15, item_id)))

        def loose(videos, collection):
            for key, files in self.movie_groups(videos).items():
                main = max(files, key=_size)
                title, year = naming.parse_movie(os.path.splitext(os.path.basename(main))[0])
                add(main, naming.strip_part(title), year, None, collection)

        def collection_label(name):
            return naming.collection_name(name) if naming.COLLECTION_WORDS.search(name) else naming.clean(name) or name

        def visit(d, collection, depth=0):
            try:
                names = sorted(os.listdir(d), key=str.lower)
            except OSError:
                return
            here = [os.path.join(d, n) for n in names if not n.startswith(".")
                    and os.path.splitext(n)[1].lower() in naming.VIDEO_EXT and os.path.isfile(os.path.join(d, n))]
            if depth == 0 and files is not None:
                here = files
            if here:
                loose(here, collection)
            for name in names:
                p = os.path.join(d, name)
                if name.startswith(".") or not os.path.isdir(p) or name == "metadata" or (depth == 0 and name.lower() in skip):
                    continue
                if depth == 0 and only is not None and name not in only:
                    continue
                vids = self._videos(p)
                groups = self.movie_groups(vids)
                if len(groups) >= 2:                       # a collection folder of loose movies
                    loose(vids, collection or collection_label(name))
                    visit_subdirs(p, collection or collection_label(name), depth + 1)
                elif vids:
                    title, year = naming.parse_movie(name)
                    main = max(vids, key=_size)
                    if not year:
                        t2, y2 = naming.parse_movie(os.path.splitext(os.path.basename(main))[0])
                        if y2:
                            title, year = t2, y2
                    add(main, naming.strip_part(title), year, p, collection)
                elif depth < 3:
                    visit(p, collection or collection_label(name), depth + 1)

        def visit_subdirs(d, collection, depth):
            try:
                names = sorted(os.listdir(d), key=str.lower)
            except OSError:
                return
            for name in names:
                p = os.path.join(d, name)
                if os.path.isdir(p) and not name.startswith(".") and name != "metadata":
                    vids = self._videos(p)
                    if vids:
                        title, year = naming.parse_movie(name)
                        add(max(vids, key=_size), naming.strip_part(title), year, p, collection)

        visit(root, None)
        if later:
            from . import hardware

            def still(job):
                try:
                    return self._video_still(*job[3], auto=True)
                except Exception as exc:              # one unreadable file doesn't stop the rest
                    self._problem(job[2], exc, adult)
                    return job[3][1]
            for (finish, slot, path, args), art in zip(later, hardware.each(still, later)):
                try:
                    finish(art, slot)
                except Exception as exc:
                    self._problem(path, exc, adult)
                    items.pop(args[4], None)
        movies = [m for m in movies if m is not None]
        movies.sort(key=lambda m: ((m.get("collection") or m["title"]).lower(), m.get("year") or 0))
        return movies


LIBRARY = Library()
