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
        places._seen.update(folders=None, since=None)
        places._cant["why"], places._looked[:] = {}, []
        if os.path.exists(places.SEEN):
            os.remove(places.SEEN)

    def start_again(self):
        """What a new start of Sofa knows: what's on the disk, nothing in memory."""
        places._seen.update(folders=None, since=None)
        places._cant["why"], places._looked[:] = {}, []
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


if __name__ == "__main__":
    unittest.main()
