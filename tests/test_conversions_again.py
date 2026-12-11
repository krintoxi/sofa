"""Sofa 1.5.52: a conversion that didn't work is tried again after Sofa is updated, and converting leaves room.

The case, on a household's iMac: before 1.5.46, converting there failed on every file ("Nothing was written into
output file"), a fault of Sofa's that 1.5.46 mended. The 91 files that had failed stayed marked "Didn't work" for
good: the automatic converting only picks files it hasn't seen, and the Server page tries one at a time. Now each
updated Sofa tries the ones that failed with an older Sofa once more (at most three tries a file, and never a file
with no picture in it), in the quiet hours like any automatic conversion.

That iMac's disk is nearly full and a website's nightly backup needs room on it, so converting also keeps the same
room free that copies made ahead keep (15 GB, or `ahead_keep_free_gb`): a file waits, saying so, until there's room."""
import os
import shutil
import unittest
from unittest import mock

from tests import video
from sofa import ahead, config, optimize, store

GB = 1024 ** 3


def row(path):
    r = store.q1("SELECT * FROM conversions WHERE path = ?", path)
    return dict(r) if r else None


class TriedAgain(unittest.TestCase):
    def setUp(self):
        optimize._table()
        store.ex("DELETE FROM conversions")
        self.folder = os.path.join(config.path("shows"), "Long Show", "Season 6")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.folder), True)
        self.auto = config.get("auto_convert")
        config.update({"auto_convert": True})
        self.addCleanup(config.update, {"auto_convert": self.auto})
        self.logged = []
        p = mock.patch.object(optimize.store, "log", lambda kind, message, detail=None: self.logged.append(message))
        p.start()
        self.addCleanup(p.stop)

    def failed(self, name, error="[out#0/mp4 @ 0x7f] Nothing was written into output file", tries=None, tried_with=None,
               there=True):
        path = os.path.join(self.folder, name)
        if there:
            video(path)
        store.ex("INSERT INTO conversions (path, item, title, state, added, finished, error, tries, tried_with) "
                 "VALUES (?,?,?,?,?,?,?,?,?)", path, None, name, "failed", 1795329088, 1795329090, error, tries, tried_with)
        return path

    def test_what_failed_with_an_older_sofa_is_tried_once_more(self):
        old = [self.failed("Episode %d.mp4" % e) for e in range(15, 22)]          # before Sofa kept count: no tries
        older = self.failed("Older.avi", tries=1, tried_with="1.5.45")
        empty = self.failed("Sound only.mp4", error="there's no video in this file")
        third = self.failed("Third time.mkv", tries=3, tried_with="1.5.50")
        now = self.failed("Just now.mkv", tries=1, tried_with=optimize.VERSION)
        gone = self.failed("Gone.mkv", there=False)
        self.assertEqual(optimize.again_after_update(), 8)
        for path in old + [older]:
            r = row(path)
            self.assertEqual((r["state"], r["error"]), ("queued", None), path)
        for path in (empty, third, now, gone):
            self.assertEqual(row(path)["state"], "failed", path)
        self.assertEqual(self.logged, ["8 conversions that didn't work before are tried again with Sofa %s" % optimize.VERSION])
        self.assertFalse(set(old) & optimize._asked)              # (automatic: they wait for the quiet hours in gentle mode)
        self.assertEqual(optimize.again_after_update(), 0)        # once: the rows are queued now

    def test_only_with_automatic_converting_on(self):
        self.failed("Episode 1.mp4")
        config.update({"auto_convert": False})
        self.assertEqual(optimize.again_after_update(), 0)

    def test_a_failure_counts_and_says_which_sofa_tried(self):
        path = self.failed("Not a film.mkv")                      # failed before Sofa kept count: one try
        self.assertEqual(optimize.again_after_update(), 1)
        nothing = RuntimeError("[out#0/mp4 @ 0x7f] Nothing was written into output file")
        with mock.patch.object(optimize, "convert", side_effect=nothing):
            optimize._run_one(row(path))                          # it fails again
            r = row(path)
            self.assertEqual((r["state"], r["tries"], r["tried_with"]), ("failed", 2, optimize.VERSION))
            self.assertEqual(optimize.again_after_update(), 0)    # not again with the same Sofa
            with mock.patch.object(optimize, "VERSION", "9.9.9"):
                self.assertEqual(optimize.again_after_update(), 1)    # the next one tries it
                optimize._run_one(row(path))
                self.assertEqual(row(path)["tries"], 3)
            with mock.patch.object(optimize, "VERSION", "9.9.10"):
                self.assertEqual(optimize.again_after_update(), 0)    # three tries: that's enough

    def test_a_file_with_no_picture_isnt_tried_again(self):
        path = self.failed("Not a film.mkv")
        self.assertEqual(optimize.again_after_update(), 1)
        with mock.patch.object(optimize, "convert", side_effect=ValueError("there's no video in this file")):
            optimize._run_one(row(path))                          # (what build_command says of a file with sound only)
        r = row(path)
        self.assertEqual((r["state"], r["error"]), ("failed", "there's no video in this file"))
        with mock.patch.object(optimize, "VERSION", "9.9.9"):
            self.assertEqual(optimize.again_after_update(), 0)

    def test_the_admins_try_again_isnt_counted_against_it(self):
        path = self.failed("Third time.mkv", tries=3, tried_with="1.5.50")
        optimize.retry(path)
        self.assertEqual(row(path)["state"], "queued")


class Room(unittest.TestCase):
    def setUp(self):
        optimize._table()
        store.ex("DELETE FROM conversions")
        self.folder = os.path.join(config.path("movies"), "Room")
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.keep = config.get("ahead_keep_free_gb")
        self.addCleanup(config.update, {"ahead_keep_free_gb": self.keep})
        config.update({"ahead_keep_free_gb": None})

    def queued(self, name, size):
        path = video(os.path.join(self.folder, name), size)
        store.ex("INSERT INTO conversions (path, item, title, state, added) VALUES (?,?,?,?,?)", path, None, name, "queued", 1)
        return path

    def test_a_file_waits_until_there_is_room_and_says_so(self):
        path = self.queued("Big Film.avi", 4096)
        with mock.patch.object(optimize, "_free", return_value=15 * GB + 1024):      # just over the 15 GB kept free
            self.assertIsNone(optimize._next([row(path)]))
        r = row(path)
        self.assertEqual(r["state"], "queued")
        self.assertIn("not enough room", r["error"])
        self.assertIn("15 GB", r["error"])
        with mock.patch.object(optimize, "_free", return_value=16 * GB):
            self.assertEqual(optimize._next([row(path)])["path"], path)

    def test_a_smaller_file_that_fits_goes_first(self):
        big = self.queued("Big.avi", 8192)
        small = self.queued("Small.avi", 1024)
        with mock.patch.object(optimize, "_need", side_effect=lambda r: 3 * GB if r["path"] == big else GB):
            with mock.patch.object(optimize, "_free", return_value=17 * GB):
                self.assertEqual(optimize._next([row(big), row(small)])["path"], small)
                self.assertIn("not enough room", row(big)["error"])

    def test_the_same_floor_as_copies_made_ahead(self):
        config.update({"ahead_keep_free_gb": 40})
        self.assertEqual(optimize._keep_free(), ahead.keep_free())
        self.assertEqual(optimize._keep_free(), 40 * GB)

    def test_what_a_conversion_needs(self):
        path = self.queued("Film.avi", 10 * 1024 * 1024)
        need = optimize._need(row(path))
        self.assertGreaterEqual(need, 10 * 1024 * 1024)            # at least the file again (the new one beside it)


if __name__ == "__main__":
    unittest.main()
