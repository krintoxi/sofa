"""Sofa 1.5.59: the page answers before the rest of Sofa starts, a slow start step is named, and the library is there
at once (sofa/starting.py, LIBRARY.load_saved).

On a household's iMac the first start after a reboot (a spinning disk, everything else starting too) read the library
for 16 s to over a minute while TVs showed it empty, and once took three minutes before the page answered at all, without
saying which step took the time. The slow steps are stood in for; the clock is too."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import tests
from sofa import ahead, children, config, disc, library, media, starting, store, uploads, watcher, web, windows

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Took(unittest.TestCase):
    def setUp(self):
        self.now = [1000.0]
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(starting, "_clock", [lambda: self.now[0]]).start()
        self.said = []
        mock.patch("builtins.print", side_effect=lambda *a, **k: self.said.append(" ".join(map(str, a)))).start()
        self.logged = mock.patch.object(store, "log").start()

    def slow(self, seconds, result=None):
        def step(*_a):
            self.now[0] += seconds
            return result
        return step

    def test_a_slow_step_is_named_with_its_time_and_a_quick_one_is_not(self):
        self.assertEqual(starting.took("tidying the activity log", self.slow(183, "done")), "done")
        self.assertEqual(starting.took("clearing pieces of unfinished uploads", self.slow(1)), None)
        self.assertEqual(self.said, ["Starting: tidying the activity log took 183 s."])

    def test_a_step_that_fails_is_said_and_the_rest_go_on(self):
        def broken():
            raise OSError("disk")
        done = starting.first((("one", self.slow(0, 3)), ("two", broken), ("three", self.slow(7, True))))
        self.assertEqual(done, {"one": 3, "three": True})
        self.assertIn("Starting: two didn't work: OSError('disk')", self.said)
        self.assertIn("Starting: three took 7 s.", self.said)
        self.assertEqual(self.logged.call_args_list[0][0][0], "error")

    def test_the_rest_starts_behind_the_page_without_holding_it(self):
        release, ran = threading.Event(), []

        def stuck_part():                       # (a part waiting on a cold disk)
            release.wait(5)
            self.now[0] += 200
            ran.append("stuck")

        def broken_part():
            raise RuntimeError("no")

        t = starting.behind((stuck_part, broken_part, lambda: ran.append("after")), before=lambda: ran.append("open"))
        time.sleep(0.05)
        self.assertEqual(ran, ["open"])         # behind() came back while a part still waits: the page can answer
        release.set()
        t.join(5)
        self.assertEqual(ran, ["open", "stuck", "after"])
        self.assertTrue(any(s.startswith("Starting: ") and "stuck_part took 200 s." in s for s in self.said), self.said)
        self.assertTrue(any(s.startswith("Starting tests.test_start_answers_first failed: RuntimeError") for s in self.said))
        self.assertIn("Every part of Sofa has started (200 s).", self.said)


class ServeOrder(unittest.TestCase):
    """sofa.py serve: what a visitor could trip over first, then the page, the rest behind it."""

    def test_the_page_answers_before_the_parts_start(self):
        spec = importlib.util.spec_from_file_location("sofa_main_start_order", os.path.join(APP, "sofa.py"))
        main = importlib.util.module_from_spec(spec)
        with mock.patch.object(windows, "retry_file_moves", lambda: False):   # (Windows: once, by the real start)
            spec.loader.exec_module(main)
        order = []
        out, err, hook = sys.stdout, sys.stderr, threading.excepthook
        self.addCleanup(lambda: (setattr(sys, "stdout", out), setattr(sys, "stderr", err),
                                 setattr(threading, "excepthook", hook)))
        with mock.patch.object(children, "end_leftovers", lambda keep=(): order.append("leftovers") or 0), \
                mock.patch.object(uploads, "clean", lambda: order.append("uploads")), \
                mock.patch.object(disc, "clean_plays", lambda: order.append("disc plays")), \
                mock.patch.object(media, "start", lambda: order.append("streams")), \
                mock.patch.object(main.LIBRARY, "load_saved", lambda: order.append("saved lists") or False), \
                mock.patch.object(starting, "behind", lambda parts, before=None: order.append(("behind", parts))), \
                mock.patch.object(web, "serve", lambda: order.append("page")), \
                mock.patch.object(main.threading, "Timer"), \
                mock.patch.object(main.windows, "watch_stop_event", lambda _f: False), \
                mock.patch("builtins.print"):
            self.assertEqual(main.main(["serve"]), 0)
        firsts = order[:5]
        self.assertEqual(sorted(firsts), sorted(["leftovers", "uploads", "disc plays", "streams", "saved lists"]))
        self.assertEqual(order[5][0], "behind")
        self.assertIn(watcher.start, order[5][1])
        self.assertEqual(order[6:], ["page"])
        self.assertTrue(config.path("shows").startswith(tests.ROOT))     # (the tests' library still)


class OldStreams(unittest.TestCase):
    def test_moved_aside_at_once_and_deleted_behind(self):
        hls = media.hls_dir()
        os.makedirs(os.path.join(hls, "abc"), exist_ok=True)
        with open(os.path.join(hls, "abc", "seg1.ts"), "wb") as f:
            f.write(b"x")
        os.makedirs(hls + ".old-1-2", exist_ok=True)           # one an earlier start didn't get to
        with mock.patch.object(media.loops, "start"), mock.patch.object(media.threading, "Thread") as later:
            media.start()
        self.assertFalse(os.path.exists(hls))                  # a new stream gets a clean folder
        parent = os.path.dirname(hls)
        self.assertEqual(len([n for n in os.listdir(parent) if n.startswith("hls.old-")]), 2)
        later.call_args[1]["target"]()                         # (what the background thread does)
        self.assertEqual([n for n in os.listdir(parent) if n.startswith("hls.old-")], [])

    def test_nothing_there_is_fine(self):
        shutil.rmtree(media.hls_dir(), ignore_errors=True)
        with mock.patch.object(media.loops, "start"):
            media.start()


class SavedLists(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sofa-saved-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(library, "SAVED", os.path.join(self.tmp, "library.json")).start()
        mock.patch("builtins.print").start()
        root = config.path("shows")
        self.made = [tests.video(os.path.join(root, "Saved Show", "Season 1", "Saved Show S01E0%d.mkv" % n)) for n in (1, 2)]
        tests.video(os.path.join(config.path("movies"), "Saved Film (2001)", "Saved Film (2001).mp4"))
        self.addCleanup(shutil.rmtree, os.path.join(root, "Saved Show"), True)
        self.addCleanup(shutil.rmtree, os.path.join(config.path("movies"), "Saved Film (2001)"), True)

    def test_a_full_read_saves_its_lists_and_the_next_start_shows_them_at_once(self):
        first = library.Library()
        first.scan("test")
        self.assertTrue(os.path.exists(library.SAVED))
        if os.name != "nt":
            self.assertEqual(os.stat(library.SAVED).st_mode & 0o777, 0o600)   # (the Adult section's names too)
        later = library.Library()                     # the next start
        self.assertTrue(later.load_saved())
        self.assertTrue(later.from_saved)
        self.assertEqual(later.generated, first.generated)
        self.assertEqual(later.counts(), first.counts())
        self.assertEqual((later.shows, later.movies, later.items, later.music, later.adult),
                         (first.shows, first.movies, first.items, first.music, first.adult))   # (JSON keeps them whole)
        self.assertFalse(ahead._read(later))          # copies made ahead wait for the folders to be read
        self.assertTrue(ahead._read(mock.Mock(generated=1)))   # (a stand-in library without the flag: read)
        later.scan("server start", quick=True)
        self.assertFalse(later.from_saved)
        self.assertTrue(ahead._read(later))

    def test_a_quick_read_saves_nothing_and_unchanged_lists_are_not_written_again(self):
        lib = library.Library()
        lib.scan("server start", quick=True)
        self.assertFalse(os.path.exists(library.SAVED))
        lib.scan("test")
        lib.scan("test, its files tried since")      # (what reading the files found shows in the second read)
        stamp = os.stat(library.SAVED).st_mtime_ns
        os.utime(library.SAVED, ns=(stamp - 10**9, stamp - 10**9))
        lib.scan("test again")
        self.assertEqual(os.stat(library.SAVED).st_mtime_ns, stamp - 10**9)
        os.remove(self.made[1])
        lib.scan("a file went")
        self.assertNotEqual(os.stat(library.SAVED).st_mtime_ns, stamp - 10**9)

    def test_a_list_that_cant_be_saved_never_stops_the_read(self):
        lib = library.Library()
        with mock.patch.object(library.Library, "_folders", side_effect=TypeError("not JSON")):
            self.assertTrue(lib.scan("test"))
            self.assertTrue(lib.scan("test again"))
        self.assertTrue(lib.generated)
        self.assertFalse(os.path.exists(library.SAVED))

    def test_not_shown_when_a_drive_that_was_there_isnt_yet(self):
        lib = library.Library()
        lib.scan("test")
        drive = dict(lib.roots(), **{"movies~usb1": "/Volumes/USB/Movies"})
        with mock.patch.object(library.Library, "roots", staticmethod(lambda: drive)):
            self.assertFalse(library.Library().load_saved())
        self.assertTrue(library.Library().load_saved())

    def test_not_shown_when_the_folders_moved_or_the_file_is_odd_or_already_read(self):
        lib = library.Library()
        lib.scan("test")
        with open(library.SAVED, encoding="utf-8") as f:
            data = json.load(f)
        for broken in (dict(data, folders=dict(data["folders"], shows="/elsewhere")), dict(data, form=99),
                       dict(data, lists=None), dict(data, lists=dict(data["lists"], items=[1])),
                       dict(data, generated="soon"), "not a dict"):
            with open(library.SAVED, "w", encoding="utf-8") as f:
                json.dump(broken, f)
            self.assertFalse(library.Library().load_saved(), broken if isinstance(broken, str) else broken.get("form"))
        with open(library.SAVED, "w", encoding="utf-8") as f:
            f.write("{cut off")
        self.assertFalse(library.Library().load_saved())
        os.remove(library.SAVED)
        self.assertFalse(library.Library().load_saved())
        with open(library.SAVED, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.assertFalse(lib.load_saved())             # the folders were read already: theirs stay


if __name__ == "__main__":
    unittest.main()
