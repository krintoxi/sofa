"""Sofa 1.5.68: the main library's drive isn't there (places.away).

The main folders were made before the page answered, and a folder that couldn't be made stopped Sofa: with the library's
drive unplugged it stopped at every start, so nobody could open the Server page or play what's on another drive. Where
the mount point is a folder that stays (Linux), it was worse: a second, empty library was made there, on the system's
disk. Now Sofa starts without it, makes nothing where it was, forgets nothing, and takes it back when it's there.

The drive here is a folder that's moved away, with an empty one left in its place, as a mount point is."""
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

from tests import video
from sofa import (ahead, artwork, children, config, disc, dvr, fetch, library, media, optimize, organizer, places, slow, starting,
                  store, upkeep, uploads, watcher, web, windows)
from sofa.library import LIBRARY as LIB

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = {"shows": "Shows", "movies": "Movies", "music": "Music", "musicvideos": "Music Videos", "inbox": "Inbox",
        "review": "Needs Review", "adult": "Adult", "originals": "Converted Originals"}


def sofa_py():
    spec = importlib.util.spec_from_file_location("sofa_main_library_away", os.path.join(APP, "sofa.py"))
    main = importlib.util.module_from_spec(spec)
    with mock.patch.object(windows, "retry_file_moves", lambda: False):
        spec.loader.exec_module(main)
    return main


class Clock:
    """`time` for one module of Sofa's, whose sleep() is the test's own. (Not time.sleep itself: every thread an earlier
    test left running would take the test's steps too.)"""

    def __init__(self, sleep):
        self.sleep = sleep

    def __getattr__(self, name):
        return getattr(time, name)


class OnADrive(unittest.TestCase):
    """The library on a drive at <mnt>/MEDIA, and another place on <mnt>/OTHER that stays."""

    def setUp(self):
        self.mnt = os.path.realpath(tempfile.mkdtemp(prefix="sofa-mnt-"))
        self.drive, self.base = os.path.join(self.mnt, "MEDIA"), os.path.join(self.mnt, "MEDIA", "Entertainment")
        self.other = os.path.join(self.mnt, "OTHER", "Sofa Library")
        self.plugged = True
        os.makedirs(self.drive)
        video(os.path.join(self.other, "Movies", "Heat (1995)", "Heat (1995).mp4"))
        self.before = {k: config.get(k) for k in list(KEYS) + ["places", "drive_folders", "file_new_to"]}
        config.update(dict({k: os.path.join(self.base, v) for k, v in KEYS.items()}, drive_folders=[self.mnt], file_new_to="",
                           places=[{"id": "other1", "name": "OTHER", "path": self.other}]))
        self.forget()
        self.saved, library.SAVED = library.SAVED, os.path.join(self.mnt, "library.json")
        real = os.path.realpath
        mock.patch.object(places, "_is_drive", lambda p: p in (os.sep, os.path.join(self.mnt, "OTHER")) or
                          (self.plugged and p == self.drive)).start()
        mock.patch.object(places, "_own_disk", lambda p: not (self.plugged and places._within(real(p), self.drive))).start()
        # (a home folder of its own: on Windows the temporary folder, and so the drive, would be inside the real one)
        self.home = os.path.join(self.mnt, "home")
        mock.patch.dict(os.environ, {"HOME": self.home, "USERPROFILE": self.home}).start()
        self.said = io.StringIO()
        mock.patch("builtins.print", side_effect=lambda *a, **k: self.said.write(" ".join(map(str, a)) + "\n")).start()
        store.ex("DELETE FROM activity")
        slow.forget()

    def tearDown(self):
        mock.patch.stopall()
        library.SAVED = self.saved
        config.update(self.before)
        store.ex("DELETE FROM probes")
        self.forget()
        LIB._saved_digest, LIB.whole = None, True
        LIB.scan("tests")
        slow.forget()
        shutil.rmtree(self.mnt, ignore_errors=True)

    def forget(self):
        """As a Sofa that has just been installed: nothing noted about where the library is."""
        self.new_process()
        if os.path.exists(places.SEEN):
            os.remove(places.SEEN)

    def new_process(self):
        places._seen.update(folders=None, since=None)
        places._last.update(gone={}, status=None)
        places._cant["why"], places._looked[:] = {}, []
        organizer._for_adult.clear()

    def start_again(self):
        """What a new start of Sofa knows: what's on the disk, nothing in memory."""
        self.new_process()
        LIB.generated, LIB.from_saved, LIB.signature, LIB.whole = 0, False, None, True
        LIB.shows, LIB.movies, LIB.items = [], [], {}

    def fill(self):
        places.look()
        video(os.path.join(self.base, "Movies", "Ronin (1998)", "Ronin (1998).mp4"))
        for e in (1, 2):
            video(os.path.join(self.base, "Shows", "Severance", "Season 1", "Severance S01E0%d.mp4" % e))
        LIB.scan("tests")

    def unplug(self):
        shutil.move(self.drive, self.mnt + "-away")
        self.addCleanup(shutil.rmtree, self.mnt + "-away", True)
        os.makedirs(self.drive)                          # (the empty mount point)
        self.plugged = False

    def plug_in(self):
        self.assertEqual(self.left_there(), [])          # nothing was made at the mount point meanwhile
        os.rmdir(self.drive)
        shutil.move(self.mnt + "-away", self.drive)
        self.plugged = True

    def left_there(self):
        return [os.path.join(d, n) for d, dirs, files in os.walk(self.drive) for n in dirs + files]

    def titles(self):
        return {m["title"] for m in LIB.movies} | {s["name"] for s in LIB.shows}

    def activity(self, words):
        return [a["message"] for a in store.recent_activity(100) if words in a["message"]]


class Starting(OnADrive):
    def serve(self, main):
        """sofa.py serve up to the page answering; what would have been started behind it."""
        out, err, hook = sys.stdout, sys.stderr, threading.excepthook
        self.addCleanup(lambda: (setattr(sys, "stdout", out), setattr(sys, "stderr", err), setattr(threading, "excepthook", hook)))
        served = []
        with mock.patch.object(children, "end_leftovers", lambda keep=(): 0), mock.patch.object(disc, "clean_plays"), \
                mock.patch.object(media, "start"), mock.patch.object(starting, "behind"), mock.patch.object(main.threading, "Timer"), \
                mock.patch.object(web, "serve", lambda: served.append(True)), \
                mock.patch.object(main.windows, "watch_stop_event", lambda _f: False):
            self.assertEqual(main.main(["serve"]), 0)
        self.assertEqual(served, [True])

    def test_it_serves_without_the_drive_and_says_so(self):
        self.fill()
        with open(library.SAVED, encoding="utf-8") as f:
            saved = f.read()
        self.unplug()
        self.start_again()
        self.serve(sofa_py())
        self.assertEqual(self.left_there(), [])
        self.assertIn("The library's drive isn't connected (%s)" % self.base, self.said.getvalue())
        self.assertEqual(len(self.activity("isn't connected")), 1)
        self.assertEqual(LIB.generated, 0)               # the saved lists aren't shown: what's in them can't be played
        LIB.scan("server start", quick=True)
        LIB.scan("server start")
        self.assertEqual(self.titles(), {"Heat"})        # what's on another drive is there
        with open(library.SAVED, encoding="utf-8") as f:
            self.assertEqual(f.read(), saved)            # and the lists read with the drive are kept
        self.assertEqual(self.activity("Couldn't read"), [])

        slow.forget()
        web.status_changed()
        lib = web.admin_status()["library"]
        self.assertEqual((lib["away"]["folder"], lib["away"]["why"]), (self.base, None))
        self.assertIsNone(lib["disk"])                   # not the system disk's space
        main = places.status(LIB)["places"][0]
        self.assertEqual((main["connected"], "free" in main), (False, False))

        self.assertTrue(self.healthz()["library_away"])  # (Sofa for Windows reads it there)

        for _ in range(3):
            self.assertFalse(watcher.look())             # said once, not every twenty seconds
        self.assertEqual(len(self.activity("isn't connected")), 1)

    def healthz(self):
        srv = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with urllib.request.urlopen("http://127.0.0.1:%d/healthz" % srv.server_address[1], timeout=30) as r:
            return json.load(r)

    def test_it_comes_back_by_itself(self):
        self.fill()
        self.unplug()
        self.start_again()
        places.look()
        LIB.scan("server start")
        self.assertFalse(LIB.changed())
        self.plug_in()
        self.assertTrue(LIB.changed())
        self.assertTrue(watcher.look())
        self.assertFalse(watcher.look())
        LIB.scan("the drive is back")
        self.assertEqual(self.titles(), {"Heat", "Ronin", "Severance"})
        self.assertFalse(LIB.changed())
        self.assertEqual(len(self.activity("drive is back")), 1)
        self.assertIsNone(places.away_status())
        self.assertNotIn("library_away", self.healthz())
        self.start_again()                               # and the next start shows the lists at once, as before
        places.look()
        self.assertTrue(LIB.load_saved())
        self.assertIn("Ronin", self.titles())

    def test_a_read_the_drive_came_back_during_is_done_again(self):
        self.fill()
        signature = LIB.current_signature
        with mock.patch.object(places, "away", side_effect=[{"shows": self.base}] + [{}] * 500), \
                mock.patch.object(library.Library, "_save_lists") as saved:
            LIB.scan("as it came back")
        saved.assert_not_called()                        # (what it read may be half of it)
        self.assertEqual(LIB.signature, signature())
        self.assertTrue(LIB.changed())                   # nothing on the drive changed since, and it's read again
        LIB.scan("again")
        self.assertFalse(LIB.changed())

    def test_the_watcher_reads_it_again_when_it_goes_and_comes_back(self):
        self.fill()

        class Enough(BaseException):
            pass
        rounds = [self.unplug, lambda: None, self.plug_in, lambda: None]
        seen = []

        def sleep(_s):
            seen.append(self.titles())
            if not rounds:
                raise Enough
            rounds.pop(0)()
        with mock.patch.object(watcher, "time", Clock(sleep)), mock.patch.object(watcher, "_first_read"), \
                mock.patch.object(watcher, "_after_scan"), mock.patch.object(watcher, "_warm"), self.assertRaises(Enough):
            watcher._watch()
        whole = {"Heat", "Ronin", "Severance"}
        self.assertEqual(seen, [whole, {"Heat"}, {"Heat"}, whole, whole])
        self.assertEqual(self.activity("Library watcher"), [])

    def test_the_other_commands(self):
        self.fill()
        self.unplug()
        self.start_again()
        main = sofa_py()
        self.assertEqual(main.main(["inbox"]), 1)
        self.assertIn("isn't connected", self.said.getvalue())
        self.assertEqual(self.left_there(), [])

    def test_a_first_start_with_the_drive_never_seen(self):
        self.unplug()                                    # nothing noted, nothing read: only that it's a drive's place
        self.assertEqual(set(places.make_main()), set(places.MADE))
        self.assertEqual(self.left_there(), [])
        self.plug_in()
        self.assertEqual(places.make_main(), {})         # a new library on it
        self.assertTrue(os.path.isdir(os.path.join(self.base, "Inbox")))

    def test_updated_while_it_was_away(self):
        """An older Sofa noted nothing, and the drive is somewhere drives aren't usually: files were read there."""
        self.fill()
        config.update({"drive_folders": [os.path.join(self.mnt, "elsewhere")]})
        store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,1,1,'{}')",
                 os.path.join(self.base, "Movies", "Ronin (1998)", "Ronin (1998).mp4"))
        self.unplug()
        self.forget()
        self.assertEqual(set(places.make_main()), set(places.MADE))
        self.assertEqual(self.left_there(), [])

    def test_updated_after_a_library_in_the_home_folder_was_deleted(self):
        """The same, but in the home folder: somebody deleted it, and it's made again."""
        own = os.path.join(self.home, "Entertainment")
        config.update(dict({k: os.path.join(own, v) for k, v in KEYS.items()}, drive_folders=[os.path.join(self.mnt, "none")]))
        store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,1,1,'{}')", os.path.join(own, "Movies", "Ronin.mp4"))
        self.assertEqual(places.make_main(), {})
        self.assertTrue(os.path.isdir(os.path.join(own, "Shows")))

    def test_a_library_on_the_computers_own_disk_is_made_as_before(self):
        own = os.path.join(self.mnt, "home", "Entertainment")
        config.update(dict({k: os.path.join(own, v) for k, v in KEYS.items()}, drive_folders=[os.path.join(self.mnt, "none")]))
        for _ in range(2):                               # the first start, and after someone deleted it all
            self.assertEqual(places.look(), (None, 0))
            self.assertEqual(sorted(os.listdir(own)), sorted(KEYS[k] for k in places.MADE))
            shutil.rmtree(own)

    def test_one_folder_deleted_on_the_drive_is_made_again(self):
        self.fill()
        shutil.rmtree(os.path.join(self.base, "Music Videos"))
        self.assertEqual(places.away(), {})
        places.look()
        self.assertTrue(os.path.isdir(os.path.join(self.base, "Music Videos")))

    def test_empty_folders_an_older_sofa_made_at_the_mount_point_arent_the_library(self):
        self.fill()
        self.unplug()
        for name in ("Shows", "Movies", "Inbox/Music"):
            os.makedirs(os.path.join(self.base, name))
        video(os.path.join(self.base, "Inbox", "Alien (1979).mkv"))      # (dropped there while it was away)
        self.assertEqual(set(places.away()), set(places.MADE))
        self.assertEqual(organizer.process_inbox(), 0)
        shutil.rmtree(self.base)

    def test_a_new_drive_in_its_place_starts_with_a_shows_folder(self):
        self.fill()
        self.unplug()
        self.plugged = True                              # another drive, empty
        self.assertTrue(places.away())
        self.assertEqual(self.left_there(), [])
        os.makedirs(os.path.join(self.base, "Shows"))    # what the Storage page says to do
        self.assertEqual(places.look()[0], None)
        self.assertTrue(os.path.isdir(os.path.join(self.base, "Movies")))
        shutil.rmtree(self.base)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs a folder that can't be written to")
    def test_a_folder_that_cant_be_made(self):
        locked = os.path.join(self.mnt, "locked")
        os.makedirs(locked, 0o500)
        config.update(dict({k: os.path.join(locked, "Entertainment", v) for k, v in KEYS.items()}, drive_folders=[os.path.join(self.mnt, "none")]))
        self.assertEqual(places.look()[0], "away")
        self.assertEqual(places.away_status()["why"], "Permission denied")
        self.assertIn("Permission denied", self.said.getvalue())
        os.chmod(locked, 0o700)
        self.assertEqual(places.look()[0], "back")


class NothingForgotten(OnADrive):
    def setUp(self):
        super().setUp()
        self.fill()
        self.ronin = os.path.join(self.base, "Movies", "Ronin (1998)", "Ronin (1998).mp4")

    def test_upkeep_judges_nothing(self):
        kept = os.path.join(upkeep.trickplay.CACHE, upkeep.trickplay._key(self.ronin))
        os.makedirs(kept)
        self.addCleanup(shutil.rmtree, kept, True)
        os.makedirs(artwork.CACHE, exist_ok=True)
        picture = os.path.join(artwork.CACHE, "test-away.jpg")
        open(picture, "w").close()
        self.addCleanup(lambda: os.path.exists(picture) and os.remove(picture))
        store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,1,1,'{}')", self.ronin)
        now, day = time.time(), 86400
        os.utime(picture, (now - 50 * day,) * 2)
        LIB.scan("tests")
        self.unplug()
        places.look()
        LIB.scan("away")
        for days in (0, 15, 70):
            self.assertEqual(upkeep.daily(LIB, now + days * day), 0)
        self.assertTrue(os.path.isdir(kept))
        self.assertTrue(os.path.exists(picture))
        self.assertIsNotNone(store.q1("SELECT 1 FROM probes WHERE path = ?", self.ronin))

        self.plug_in()                                   # back, and not read yet: still nothing
        self.assertEqual(upkeep.left_behind(LIB, now + 90 * day)["count"], 0)
        with mock.patch.object(places, "look", lambda: ("back", 20 * day)):
            watcher.look()                               # (twenty days away don't count as unused)
        self.assertLess(now - os.path.getmtime(picture), 31 * day)

    def test_progress_conversions_and_copies_stay(self):
        item = next(i for i in LIB.items.values() if i["path"] == self.ronin)
        optimize._table()
        ahead._table()
        store.ex("INSERT OR REPLACE INTO conversions (path, item, title, state, added) VALUES (?,?,?,'queued',1)", self.ronin, item["id"], "Ronin")
        self.addCleanup(store.ex, "DELETE FROM conversions")
        self.unplug()
        places.look()
        LIB.scan("away")
        row = dict(store.q1("SELECT * FROM conversions WHERE path = ?", self.ronin))
        self.assertIsNone(optimize._next([row]))
        optimize._run_one(row)
        self.assertEqual(store.q1("SELECT state FROM conversions WHERE path = ?", self.ronin)["state"], "queued")
        long_ago = {"path": self.ronin, "used": 1, "finished": 1, "added": 1}
        self.assertFalse(ahead._gone(long_ago, None, time.time()))
        self.plug_in()
        places.look()
        with mock.patch.object(optimize, "_free", lambda _p: None):
            self.assertEqual(optimize._next([row]), row)

    def test_the_inbox_uploads_and_moves_wait(self):
        self.unplug()
        places.look()
        LIB.scan("away")
        self.assertEqual(organizer.process_inbox(), 0)
        self.assertEqual(organizer.tidy_library(), 0)
        self.assertIn("isn't connected", uploads.check("Alien (1979).mkv", 10, False))
        with self.assertRaises(ValueError):
            uploads.receive(io.BytesIO(b"x" * 10), "Alien (1979).mkv", 10, False, "leo")
        with self.assertRaises(ValueError):
            disc._room(os.path.join(self.base, "Movies", "Alien (1979)"), 1)
        heat = os.path.join(self.other, "Movies", "Heat (1995)")
        with self.assertRaises(ValueError):
            places.move(heat, "movies", "", "Heat")
        with self.assertRaises(places.Away):             # to Needs Review, beside the folders that are away
            organizer.relocate(os.path.join(heat, "Heat (1995).mp4"), {"kind": "review"})
        self.assertTrue(os.path.exists(os.path.join(heat, "Heat (1995).mp4")))
        organizer.relocate(os.path.join(heat, "Heat (1995).mp4"), {"kind": "movie", "title": "Heat", "year": 1996})
        self.assertTrue(os.path.exists(os.path.join(self.other, "Movies", "Heat (1996)", "Heat (1996).mp4")))   # (its own drive's there)
        self.assertEqual(self.left_there(), [])

    def test_a_recording_waits_for_the_drive(self):
        dvr._table()
        self.addCleanup(store.ex, "DELETE FROM recordings")
        rid = dvr._insert({"id": "c1", "name": "One"}, 1000, 2000, "The News")
        os.makedirs(dvr.folder(), exist_ok=True)
        part = os.path.join(dvr.folder(), "%d-1.ts" % rid)
        video(part)
        self.unplug()
        places.look()
        dvr._finish(dvr.get(rid), {"parts": [part], "restarts": 1})
        row = next(r for r in dvr.listing()["recordings"] if r["id"] == rid)
        self.assertEqual((row["state"], row["waiting"]), ("done", True))
        self.assertNotIn(rid, dvr._held)                 # (nothing went wrong: it waits)
        dvr.take_over()                                  # (Sofa starts again meanwhile)
        dvr._deliver_kept()
        self.assertEqual(self.left_there(), [])
        self.assertEqual(dvr.get(rid)["state"], "done")
        self.plug_in()
        places.look()
        dvr._deliver_kept()
        row = dvr.get(rid)
        self.assertTrue(os.path.getsize(os.path.join(self.base, "Inbox", row["inbox"])))
        self.assertIn("broke off", row["why"])
        self.assertFalse(os.path.exists(os.path.join(dvr.folder(), "%d.ts" % rid)))

    def recorded(self, title, start=1000):
        """A recording that has ended, with its part on this computer's disk."""
        rid = dvr._insert({"id": "c1", "name": "One"}, start, start + 1000, title)
        os.makedirs(dvr.folder(), exist_ok=True)
        part = os.path.join(dvr.folder(), "%d-1.ts" % rid)
        with open(part, "wb") as f:
            f.write(b"%d " % rid * 1000)
        self.addCleanup(lambda: [os.remove(os.path.join(dvr.folder(), n)) for n in os.listdir(dvr.folder()) if n.startswith("%d" % rid)])
        return rid, {"parts": [part], "restarts": 0}

    def recordings(self):
        dvr._table()
        dvr._held.clear()
        dvr._leave.clear()
        for table in ("recordings", "recording_rules"):
            store.ex("DELETE FROM " + table)
            self.addCleanup(store.ex, "DELETE FROM " + table)
        self.addCleanup(dvr._held.clear)
        self.addCleanup(dvr._leave.clear)

    def in_the_inbox(self):
        return sorted(n for n in os.listdir(os.path.join(self.base, "Inbox")) if n.endswith(".ts"))

    def test_a_recording_that_cant_be_moved_doesnt_stop_the_others(self):
        self.recordings()
        now = int(time.time())
        full, p = self.recorded("Too Big")
        due = dvr._insert({"id": "c1", "name": "One"}, now - 10, now + 1000, "Due Now")
        moves = []

        def move(src, _dest):
            moves.append(src)
            raise OSError(28, "No space left on device")
        with mock.patch.object(dvr.fileops, "move", move), mock.patch.object(dvr, "plan"), mock.patch.object(dvr, "expand"), \
                mock.patch.object(dvr, "_stop_when_full"), mock.patch.object(dvr, "_begin") as begin:
            dvr._finish(dvr.get(full), p)
            for i in range(3):
                dvr.tick(now + i)
            self.assertEqual([c.args[0]["id"] for c in begin.call_args_list], [due] * 3)
            self.assertEqual(len(moves), 1)              # gigabytes aren't copied again every fifteen seconds
            row = next(r for r in dvr.listing()["recordings"] if r["id"] == full)
            self.assertEqual((row["held"], row.get("waiting")), ("No space left on device", None))
            dvr.tick(now + 100)
            self.assertEqual((len(moves), dvr._held[full]["wait"]), (2, 120))
        self.assertEqual(len(self.activity("can't be moved")), 1)
        with mock.patch.object(dvr, "_begin"):
            dvr._deliver_kept(now + 9999)                # room again
        self.assertEqual((len(self.in_the_inbox()), dvr._held), (1, {}))

    def test_what_was_kept_goes_one_at_a_time_after_whats_due(self):
        self.recordings()
        now = int(time.time())
        self.unplug()
        places.look()
        for n in range(3):
            rid, p = self.recorded("Kept %d" % n, 1000 + n)
            dvr._finish(dvr.get(rid), p)
        dvr._insert({"id": "c1", "name": "One"}, now - 10, now + 1000, "Due Now")
        self.plug_in()
        places.look()
        with mock.patch.object(dvr, "plan"), mock.patch.object(dvr, "expand"), mock.patch.object(dvr, "_stop_when_full"), \
                mock.patch.object(dvr, "_begin", side_effect=lambda *_a: self.assertEqual(len(self.in_the_inbox()), n)):
            for n in range(3):
                dvr.tick(now)
        self.assertEqual(len(self.in_the_inbox()), 3)

    def test_a_copy_that_cant_be_removed_here_isnt_delivered_twice(self):
        self.recordings()
        rid, p = self.recorded("Held Open")
        other, p2 = self.recorded("Held Open", 2000)     # (another showing with the same name and length)
        with mock.patch.object(dvr.fileops.os, "rename", side_effect=OSError(18, "Cross-device link")), \
                mock.patch.object(dvr.fileops.os, "unlink", side_effect=PermissionError(13, "in use")), \
                mock.patch.object(dvr.os, "remove", side_effect=PermissionError(13, "in use")):
            dvr._finish(dvr.get(rid), p)
            dvr._deliver_kept()
            self.assertEqual(len(self.in_the_inbox()), 1)
        self.assertTrue(dvr._leave)
        dvr._leave.clear()                               # Sofa starts again
        dvr.take_over()
        for joined in list(dvr._leave):
            dvr._left(joined)
        self.assertFalse(os.path.exists(os.path.join(dvr.folder(), "%d.ts" % rid)))
        with mock.patch.object(dvr, "_again_that_day", lambda _r: False):
            dvr._finish(dvr.get(other), p2)
        self.assertEqual(len(self.in_the_inbox()), 2)

    def test_half_a_copy_left_in_the_inbox_doesnt_take_its_room(self):
        self.recordings()
        rid, p = self.recorded("Cut Short")
        half = dvr.fileops._partial(os.path.join(self.base, "Inbox", dvr.file_name(dvr.get(rid)) + ".ts"))
        with open(half, "wb") as f:
            f.write(b"x" * 100)
        real = os.stat

        def stat(path, *a, **k):                         # the recording on another disk than the Inbox
            st = real(path, *a, **k)
            return mock.Mock(wraps=st, st_dev=-1, st_size=st.st_size) if str(path).endswith("%d.ts" % rid) else st
        with mock.patch.object(dvr.os, "stat", stat), mock.patch.object(
                dvr.shutil, "disk_usage", lambda _p: mock.Mock(free=0 if os.path.exists(half) else 10**9)):
            dvr._finish(dvr.get(rid), p)
        self.assertEqual((len(self.in_the_inbox()), dvr._held), (1, {}))

    def test_a_copy_to_remove_is_removed_with_nothing_else_to_record(self):
        self.recordings()

        class Enough(BaseException):
            pass
        dvr._leave.add(os.path.join(dvr.folder(), "0.ts"))
        with mock.patch.object(dvr, "tick") as tick, mock.patch.object(dvr, "time", Clock(mock.Mock(side_effect=Enough))), \
                self.assertRaises(Enough):
            dvr._loop()
        tick.assert_called_once()

    def test_a_long_name_fits_on_the_disk(self):
        self.recordings()
        rid, p = self.recorded("東京" * 90)
        store.ex("UPDATE recordings SET season = 3, episode = 7, sub = ? WHERE id = ?", "物語" * 90, rid)
        dvr._finish(dvr.get(rid), p)
        name, = self.in_the_inbox()
        self.assertLess(len((dvr.fileops._partial(name)).encode()), 255)
        self.assertIn("S03E07", name)

    def test_copies_made_ahead_stay_as_the_drive_goes_and_as_it_comes_back(self):
        ahead._table()
        store.ex("DELETE FROM ahead")
        self.addCleanup(store.ex, "DELETE FROM ahead")
        episodes = [i for i in LIB.items.values() if "Severance" in i["path"]]
        self.assertEqual(len(episodes), 2)
        now = int(time.time())
        for i, state in zip(episodes, ("ready", "queued")):
            st = os.stat(i["path"])
            store.ex("INSERT INTO ahead (item, path, size, mtime, height, state, added, used, finished) VALUES (?,?,?,?,720,?,?,?,?)",
                     i["id"], i["path"], st.st_size, int(st.st_mtime), state, now, now, now)
        with mock.patch.object(ahead, "watched", lambda _i: False), mock.patch.object(ahead, "make") as make:
            def both():
                ahead.sweep(LIB)
                ahead.run_once(LIB)
                self.assertEqual(store.q1("SELECT COUNT(*) AS n FROM ahead WHERE state IN ('ready', 'queued')")["n"], 2)
            self.unplug()
            both()                                       # gone, and the library not read again yet
            places.look()
            LIB.scan("away")
            both()
            make.assert_not_called()
            self.plug_in()
            ahead.sweep(LIB)                             # back, and not read again yet
            self.assertEqual(store.q1("SELECT COUNT(*) AS n FROM ahead")["n"], 2)
        store.ex("UPDATE ahead SET used = ?, finished = ?", now - 20 * 86400, now - 20 * 86400)
        LIB.whole = False
        ahead.sweep(LIB)                                 # (before the watcher has given it the time it was away)
        with mock.patch.object(places, "look", lambda: ("back", 18 * 86400)):
            watcher.look()
        LIB.scan("back")
        ahead.sweep(LIB)
        self.assertEqual(store.q1("SELECT COUNT(*) AS n FROM ahead WHERE state = 'ready'")["n"], 1)

    def test_a_series_that_keeps_its_last_few_doesnt_let_go_of_what_it_cant_reach(self):
        dvr._table()
        self.addCleanup(store.ex, "DELETE FROM recordings")
        self.addCleanup(store.ex, "DELETE FROM recording_rules")
        rule = store.ex("INSERT INTO recording_rules (title, keep, created) VALUES ('Severance', 1, 1)").lastrowid
        for e in (1, 2):
            rid = dvr._insert({"id": "c1", "name": "One"}, 1000 * e, 1000 * e + 500, "Severance", rule=rule)
            store.ex("UPDATE recordings SET state = 'filed', path = ? WHERE id = ?",
                     os.path.join(self.base, "Shows", "Severance", "Season 1", "Severance S01E0%d.mp4" % e), rid)
        self.unplug()
        places.look()
        dvr.keep_last()
        self.assertEqual({r["state"] for r in store.q("SELECT state FROM recordings")}, {"filed"})

    def test_a_download_waits_for_the_drive(self):
        self.unplug()
        places.look()
        waits = []

        class Enough(BaseException):
            pass

        def sleep(_s):
            waits.append(fetch.status()["away"])
            raise Enough
        fetch._table()
        with mock.patch.object(fetch, "tool", lambda: "yt-dlp"), mock.patch.object(fetch, "version", lambda: "1"), \
                mock.patch.object(fetch, "_self_update"), mock.patch.object(fetch._wake, "wait"), mock.patch.object(media, "should_wait", lambda: False), \
                mock.patch.object(fetch, "_run_one", side_effect=AssertionError("began a download")), \
                mock.patch.object(fetch, "time", Clock(sleep)), self.assertRaises(Enough):
            fetch._loop()
        fetch._current.clear()
        self.assertEqual(waits, [True])

    def test_a_download_the_drive_goes_during_is_kept(self):
        fetch._table()
        store.ex("DELETE FROM downloads")
        self.addCleanup(store.ex, "DELETE FROM downloads")
        jid = store.ex("INSERT INTO downloads (url, title, state, adult, added) VALUES ('https://example.com/v', 'Two Parts', 'queued', 0, 1)").lastrowid
        real, moved = fetch.fileops.move, []

        def saves(cmd, **_k):
            for n in ("a.mp4", "b.mp4"):
                with open(os.path.join(fetch.STAGING, str(jid), n), "wb") as f:
                    f.write(b"video")
            return mock.Mock(stdout=[], wait=lambda: 0)

        def move(src, dest):
            moved.append(src)
            if len(moved) == 1:                          # one file is there, and the drive goes
                os.makedirs(dest)
                real(os.path.join(src, "a.mp4"), os.path.join(dest, "a.mp4"))
                self.unplug()
                raise OSError(5, "Input/output error")
            return real(src, dest)

        def sleep(_s):
            self.assertEqual(self.left_there(), [])
            self.plug_in()
        with mock.patch.object(fetch, "_command", lambda *_a: []), mock.patch.object(fetch.subprocess, "Popen", saves), \
                mock.patch.object(fetch, "_own_name"), mock.patch.object(fetch.fileops, "move", move), \
                mock.patch.object(fetch.fileops, "has_room", lambda *_a: True), mock.patch.object(fetch, "time", Clock(sleep)):
            fetch._run_one(dict(store.q1("SELECT * FROM downloads WHERE id = ?", jid)))
        self.assertEqual(store.q1("SELECT state FROM downloads WHERE id = ?", jid)["state"], "done")
        there = [sorted(files) for d, _s, files in os.walk(os.path.join(self.base, "Inbox")) if files]
        self.assertEqual(there, [["a.mp4", "b.mp4"]])
        self.assertFalse(os.path.exists(os.path.join(fetch.STAGING, str(jid))))


class WhichDrive(OnADrive):
    """Whether the library's drive is there, asked of disks as the computer has them: each folder here that's "mounted"
    is a disk of its own. What's judged there is noted, made and saved over; what isn't, waits."""

    def setUp(self):
        super().setUp()
        mock.patch.stopall()
        self.mounts = {self.drive: 7}                    # {mount point: which disk}
        self.home = os.path.join(self.mnt, "home")
        os.makedirs(self.home)
        for name, fake in (("_is_drive", lambda p: p == os.sep or p in self.mounts), ("_device", self.device)):
            mock.patch.object(places, name, fake).start()
        mock.patch.dict(os.environ, {"HOME": self.home, "USERPROFILE": self.home}).start()
        mock.patch("builtins.print").start()

    def device(self, path):
        real = os.path.realpath(path)
        on = [m for m in self.mounts if places._within(real, m)]
        return self.mounts[max(on, key=len)] if on else 1

    def read(self, *paths):
        for p in paths:
            video(p)
            store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,1,1,'{}')", p)

    def film(self, name, base=None):
        return os.path.join(base or self.base, "Movies", name, name + ".mp4")

    def library(self):
        self.assertEqual(places.look(), (None, 0))
        self.read(self.film("Ronin (1998)"), self.film("Alien (1979)"), self.film("Heat (1995)"),
                  os.path.join(self.base, "Shows", "Severance", "Season 1", "Severance S01E01.mp4"))
        self.assertEqual(places.look(), (None, 0))
        self.noted = dict(places._known())
        self.assertEqual({(r["mount"], r["drive"]) for r in self.noted.values()}, {(self.drive, True)})

    def looks(self, *away):
        """What's away, at this look, the next ones and after a start; and what's noted of it stays."""
        for again in range(3):
            places.look()
            self.assertEqual(set(places.away()), set(away))
            if again == 1:
                self.new_process()
        for k in away:
            self.assertEqual(places._known()[config.path(k)], self.noted[config.path(k)])

    def test_the_computers_own_disk_and_a_drive_are_told_apart(self):
        self.library()
        self.assertFalse(places._own_disk(self.base))
        self.assertTrue(places._own_disk(self.home))
        os.makedirs(os.path.join(self.home, "Music"))
        config.update({"music": os.path.join(self.home, "Music")})
        places.look()
        self.assertFalse(places._known()[config.path("music")]["drive"])
        self.drop()
        self.assertTrue(places._own_disk(self.base))     # (where it would be: the empty mount point)
        self.looks("shows", "movies", "musicvideos", "inbox")
        self.assertEqual(self.left_there(), [])

    def drop(self):
        super().unplug()
        self.mounts.pop(self.drive)

    def test_a_library_moved_to_the_computers_own_disk(self):
        self.library()
        self.mounts.clear()                              # everything's at the same place, without the drive
        self.looks()
        self.assertFalse(places._known()[config.path("inbox")]["drive"])
        self.assertFalse(places.blocked(config.path("inbox")))

    def test_a_library_half_moved_waits(self):
        self.library()
        self.mounts.clear()
        shutil.rmtree(os.path.join(self.base, "Movies"))
        os.makedirs(os.path.join(self.base, "Movies"))
        self.looks("shows", "movies", "music", "musicvideos", "inbox")
        self.read(self.film("Ronin (1998)"), self.film("Alien (1979)"))      # (most of them: the rest was let go)
        self.looks()

    def test_a_film_left_at_the_mount_point(self):
        self.library()
        self.drop()
        store.ex("DELETE FROM probes WHERE path LIKE '%Severance%'")
        self.read(self.film("Stray (2001)"), self.film("Ronin (1998)"))      # (and one the library has too)
        before = self.left_there()
        self.looks("shows", "movies", "music", "musicvideos", "inbox")
        self.assertEqual(self.left_there(), before)
        self.assertEqual(self.activity("drive is back"), [])

    def test_a_drive_inside_another_drive(self):
        inner = os.path.join(self.base, "Movies")
        self.mounts[inner] = 8
        self.assertEqual(places.look(), (None, 0))
        self.read(self.film("Ronin (1998)"))
        places.look()
        self.noted = dict(places._known())
        self.assertEqual(self.noted[inner], {"mount": inner, "drive": True})
        self.mounts.pop(inner)
        shutil.rmtree(inner)
        os.makedirs(inner)
        self.looks("movies")
        with self.assertRaises(places.Away):
            places.make(os.path.join(inner, "New (2026)"))
        self.assertFalse(places.blocked(os.path.join(self.base, "Needs Review")))     # (beside the ones that are there)
        st = places.status(LIB)["places"][0]
        self.assertEqual((st["connected"], st["gone"]), (True, [{"key": "movies", "folders": [inner]}]))

    def test_a_folder_on_a_drive_of_its_own(self):
        other = os.path.join(self.mnt, "SECOND")
        self.mounts[other] = 9
        for key, name, made in (("music", "Music", True), ("inbox", "Inbox", True), ("adult", "Adult", False)):
            with self.subTest(key):
                os.makedirs(os.path.join(other, name))
                self.mounts[other] = 9
                config.update({key: os.path.join(other, name)})
                places.look()
                self.noted = dict(places._known())
                shutil.rmtree(os.path.join(other, name))         # deleted, the drive's there
                self.looks()
                self.assertEqual(os.path.isdir(os.path.join(other, name)), made)
                os.makedirs(os.path.join(other, name), exist_ok=True)
                places.look()
                self.noted = dict(places._known())
                self.mounts.pop(other)                           # and its drive unplugged
                shutil.rmtree(os.path.join(other, name))
                self.looks(key)
                self.assertFalse(os.path.isdir(os.path.join(other, name)))
                config.update({key: os.path.join(self.base, KEYS[key])})

    def test_another_drive_in_its_place(self):
        self.library()
        self.drop()
        self.mounts[self.drive] = 11
        os.makedirs(os.path.join(self.base, "Music"))
        self.looks("shows", "movies", "music", "musicvideos", "inbox")
        self.assertEqual(sorted(os.listdir(self.base)), ["Music"])

    def test_going_on_without_the_drive(self):
        self.library()
        self.drop()
        self.looks("shows", "movies", "music", "musicvideos", "inbox")
        self.assertFalse(places.status(LIB)["places"][0]["connected"])
        places.start_here()
        self.assertEqual(sorted(os.listdir(self.base)), sorted(KEYS[k] for k in places.MADE))
        self.looks()
        self.assertIsNone(places.last_status())
        self.assertEqual(self.activity("drive is back"), [])

    def three_drives(self):
        """The library, the Music and the Adult folder on a drive each. {key: folder} of the last two."""
        self.library()
        out = {}
        for n, (key, name) in enumerate((("music", "Music"), ("adult", "Adult"))):
            mount = os.path.join(self.mnt, "DRIVE%d" % n)
            out[key] = os.path.join(mount, name)
            self.mounts[mount] = 20 + n
            os.makedirs(out[key])
        config.update(out)
        places.look()
        self.noted = dict(places._known())
        return out

    def off(self, folder):
        shutil.rmtree(folder)
        self.mounts.pop(os.path.dirname(folder))

    def test_going_on_without_one_drive_waits_for_the_others(self):
        folders = self.three_drives()
        for f in folders.values():
            self.off(f)
        self.drop()
        places.look()
        self.assertEqual(places.status(LIB)["places"][0]["gone"], [{"key": "music", "folders": [folders["music"]]}])
        self.assertEqual([g["key"] for g in places.status(LIB, adult=True)["places"][0]["gone"]], ["music", "adult"])
        places.start_here("shows")
        self.looks("music", "adult")
        self.assertFalse(os.path.exists(folders["music"]))
        places.start_here("adult")
        self.looks("music")
        self.assertFalse(os.path.exists(folders["adult"]))
        places.start_here("music")
        self.looks()
        self.assertTrue(os.path.isdir(folders["music"]))

    def test_going_on_where_nothing_can_be_made(self):
        self.library()
        self.drop()
        places.look()
        with mock.patch.object(places.os, "makedirs", side_effect=PermissionError(13, "Permission denied")), \
                self.assertRaisesRegex(ValueError, "config.json"):
            places.start_here()
        self.looks("shows", "movies", "music", "musicvideos", "inbox")

    def test_each_drives_time_away_is_its_own(self):
        folders = self.three_drives()
        day, start = 86400, time.time()

        def at(days):
            return mock.patch.object(places, "time", mock.Mock(time=lambda: start + days * day))
        with at(0):
            self.off(folders["music"])
            self.assertEqual(places.look()[0], "away")
        with at(1):
            self.drop()
            self.assertEqual(places.look()[0], "away")   # (said, though another was away already)
            self.assertEqual(places.look(), (None, 0))
        self.assertEqual(len(self.activity("isn't connected (%s)" % self.base)), 1)
        self.new_process()                               # Sofa starts with the library's own drive there, the other still away
        shutil.rmtree(self.drive)
        shutil.move(self.mnt + "-away", self.drive)
        self.mounts[self.drive] = 7
        with at(21):
            change, seconds = places.look()
        self.assertEqual((change, round(seconds / day)), ("back", 20))
        self.assertEqual(set(places.away()), {"music"})

    def test_the_adult_folders_drive_back_at_a_start(self):
        folders = self.three_drives()
        self.off(folders["adult"])
        places.look()
        self.new_process()
        os.makedirs(folders["adult"])
        self.mounts[os.path.dirname(folders["adult"])] = 21
        self.assertEqual(places.look()[0], "back")
        self.assertEqual(self.activity("The library's drive"), [])

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs a folder that can't be looked into")
    def test_a_folder_sofa_may_not_look_into(self):
        os.makedirs(self.base)
        os.chmod(self.base, 0)
        self.addCleanup(lambda: os.path.isdir(self.base) and os.chmod(self.base, 0o700))
        config.update({"drive_folders": [os.path.join(self.mnt, "none")]})
        self.mounts.clear()
        self.assertEqual(places.look()[0], "away")
        self.assertEqual(places.last_status()["why"], "Permission denied")
        LIB.scan("without it")
        self.assertEqual(organizer.process_inbox(), 0)
        os.chmod(self.base, 0o700)

    def test_what_goes_beside_the_adult_folder_waits_and_the_rest_is_filed(self):
        folders = self.three_drives()
        config.update({"review": os.path.join(os.path.dirname(folders["adult"]), "Needs Review")})
        self.off(folders["adult"])
        places.look()
        os.makedirs(os.path.join(self.base, "Inbox", "A folder"))
        with open(os.path.join(self.base, "Inbox", "A folder", "x.zip"), "w") as f:
            f.write("x")
        video(os.path.join(self.base, "Inbox", "Casino (1995).mp4"))
        with mock.patch.object(organizer, "_still_arriving", lambda _p: False), mock.patch.object(organizer, "SETTLE_SECONDS", -1):
            self.assertEqual([organizer.process_inbox() for _ in range(5)], [0, 1, 0, 0, 0])
        self.assertEqual(len(self.activity("Nothing to play")), 1)
        self.assertTrue(os.path.exists(os.path.join(self.base, "Inbox", "A folder", "x.zip")))

    def test_a_first_start_with_its_mount_point_in_the_home_folder(self):
        base = os.path.join(self.home, "media")
        os.makedirs(base)
        config.update({k: os.path.join(base, v) for k, v in KEYS.items()})
        config.update({"drive_folders": [os.path.join(self.mnt, "none")]})
        store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,1,1,'{}')", self.film("Ronin (1998)", base))
        places.look()
        self.assertEqual((set(places.away()), os.listdir(base)), (set(places.MADE), []))

    def test_only_the_adult_folders_drive(self):
        """The rest goes on: filing, and nobody else is told. What's for it waits, and nothing about it is let go."""
        self.library()
        other = os.path.join(self.mnt, "SECOND")
        self.mounts[other] = 9
        os.makedirs(os.path.join(other, "Adult"))
        config.update({"adult": os.path.join(other, "Adult")})
        places.look()
        self.noted = dict(places._known())
        shutil.rmtree(os.path.join(other, "Adult"))
        self.mounts.pop(other)
        self.looks("adult")
        self.assertEqual((places.last_status(), self.activity("isn't connected"), places.main_away()), (None, [], {}))
        self.assertTrue(self.activity("Adult section's drive"))
        self.assertEqual(self.activity(other), [])       # (no folder of it where every admin reads)
        film, private = os.path.join(self.base, "Inbox", "Casino (1995).mp4"), os.path.join(self.base, "Inbox", "XXX", "Something.mp4")
        video(film)
        video(private)
        with mock.patch.object(organizer, "_still_arriving", lambda _p: False), mock.patch.object(organizer, "SETTLE_SECONDS", -1), \
                mock.patch.object(organizer, "_handle", wraps=organizer._handle) as handle:
            self.assertEqual([organizer.process_inbox() for _ in range(3)], [0, 1, 0])
        self.assertEqual([c.args[0] for c in handle.call_args_list], [film])
        self.assertTrue(os.path.exists(private))
        LIB.scan("without it")
        self.assertFalse(LIB.whole)
        self.drop()                                      # now the library's own drive goes too, and comes back
        self.assertEqual(places.look()[0], "away")
        self.assertEqual(len(self.activity("isn't connected")), 1)
        shutil.rmtree(self.drive)
        shutil.move(self.mnt + "-away", self.drive)
        self.mounts[self.drive] = 7
        self.assertEqual(places.look()[0], "back")

    def test_pages_dont_wait_on_a_drive_that_hangs(self):
        self.library()
        self.drop()
        places.look()

        def hangs(*_a):
            raise AssertionError("a page looked at the drive")
        with mock.patch.object(places, "away", hangs):
            self.assertEqual(places.last_status()["folder"], self.base)
            self.assertTrue(Starting.healthz(self)["library_away"])
            self.assertFalse(places.status(LIB)["places"][0]["connected"])


if __name__ == "__main__":
    unittest.main()
