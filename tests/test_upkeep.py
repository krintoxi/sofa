"""Sofa 1.5.60: nothing of Sofa's own grows for ever (sofa/upkeep.py), and a file that vanished is "not found".

What was made for a video under its path, size and date stayed for good once the video was moved, converted or
deleted; sized pictures, taken-out subtitles and the server's log had no limit; some answers kept in memory added up
with every change of the library. The days are stood in for."""
import io
import json
import os
import shutil
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from unittest import mock

import tests
from sofa import artwork, auth, freefilms, media, previews, slow, store, trickplay, upkeep, web

DAY = 86400


def write(path, size=10, age=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x" * size)
    if age:
        os.utime(path, (time.time() - age, time.time() - age))
    return path


class Folders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sofa-upkeep-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(mock.patch.stopall)
        at = lambda n: os.path.join(self.tmp, n)   # noqa: E731
        mock.patch.object(trickplay, "CACHE", at("trickplay")).start()
        mock.patch.object(previews, "CACHE", at("previews")).start()
        mock.patch.object(artwork, "CACHE", at("thumbs")).start()
        mock.patch.object(media, "subs_dir", lambda: at("subs")).start()
        mock.patch.object(upkeep, "MISSED", at("missed.json")).start()


class LeftBehind(Folders):
    def setUp(self):
        super().setUp()
        self.here, self.gone = tests.video(os.path.join(self.tmp, "v", "Here.mkv")), tests.video(os.path.join(self.tmp, "v", "Gone.mkv"))
        self.made = {}
        store.ex("DELETE FROM probes")               # (the tests' own database: what other tests read is gone as well)
        for path in (self.here, self.gone):
            sheets = os.path.join(trickplay.CACHE, trickplay._key(path))
            write(os.path.join(sheets, "sheet000.jpg"), 1000)
            clips = [write(os.path.join(previews.CACHE, previews._name(path, hd)), 500) for hd in (False, True)]
            self.made[path] = [sheets] + clips
            store.ex("INSERT OR REPLACE INTO probes (path, size, mtime, info) VALUES (?,?,?,?)", path, 1, 1, "{}")
        self.addCleanup(store.ex, "DELETE FROM probes WHERE path LIKE ?", self.tmp + "%")
        self.marks = [write(os.path.join(trickplay.CACHE, trickplay.VERSION)), write(os.path.join(previews.CACHE, previews.RIGHT))]
        self.lib = types.SimpleNamespace(generated=1, from_saved=False, scanning=False,
                                         items={p: {"id": p, "path": p} for p in (self.here, self.gone)})

    def read(self):
        return {r["path"] for r in store.q("SELECT path FROM probes WHERE path LIKE ?", self.tmp + "%")}

    def go(self):
        os.remove(self.gone)
        del self.lib.items[self.gone]

    def test_gone_for_two_weeks_goes_and_what_is_there_stays(self):
        now = time.time()
        self.assertEqual(upkeep.left_behind(self.lib, now)["count"], 0)
        self.go()
        self.assertEqual(upkeep.left_behind(self.lib, now)["count"], 0)          # the days start now
        self.assertEqual(upkeep.left_behind(self.lib, now + 13 * DAY)["count"], 0)
        self.assertTrue(all(map(os.path.exists, self.made[self.gone])))
        with open(upkeep.MISSED, encoding="utf-8") as f:
            self.assertNotIn("Gone", f.read())                                  # no file names in it
        self.assertEqual(upkeep.left_behind(self.lib, now + 15 * DAY), {"count": 4, "bytes": 2000})
        self.assertFalse(any(map(os.path.exists, self.made[self.gone])))
        self.assertTrue(all(map(os.path.exists, self.made[self.here] + self.marks)))
        self.assertEqual(self.read(), {self.here})
        with open(upkeep.MISSED, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {})

    def test_a_drive_that_comes_back_starts_its_days_again(self):
        now, away = time.time(), self.gone + ".away"
        os.rename(self.gone, away)
        item = self.lib.items.pop(self.gone)
        upkeep.left_behind(self.lib, now)
        os.rename(away, self.gone)
        self.lib.items[self.gone] = item
        upkeep.left_behind(self.lib, now + 10 * DAY)
        self.go()
        self.assertEqual(upkeep.left_behind(self.lib, now + 20 * DAY)["count"], 0)
        self.assertTrue(all(map(os.path.exists, self.made[self.gone])))

    def test_nothing_is_judged_before_the_folders_are_read_or_with_no_library(self):
        now = time.time()
        self.go()
        upkeep.left_behind(self.lib, now)
        for change in ({"generated": 0}, {"from_saved": True}, {"scanning": True}, {"items": {}}):
            lib = types.SimpleNamespace(**dict(vars(self.lib), **change))
            self.assertEqual(upkeep.left_behind(lib, now + 30 * DAY)["count"], 0, change)
        self.assertTrue(all(map(os.path.exists, self.made[self.gone])))


class Unused(Folders):
    def test_what_is_asked_for_stays(self):
        old = write(os.path.join(artwork.CACHE, "a.jpg"), 100, 61 * DAY)
        asked = write(os.path.join(artwork.CACHE, "b.jpg"), 100, 61 * DAY)
        half = write(os.path.join(artwork.CACHE, "c.jpg.part.jpg"), 100, 2 * DAY)
        sub = write(os.path.join(media.subs_dir(), "d.vtt"), 100, 61 * DAY)
        new = write(os.path.join(artwork.CACHE, "e.jpg"), 100, 5 * DAY)
        self.assertTrue(media.used(asked))
        self.assertFalse(media.used(os.path.join(artwork.CACHE, "never.jpg")))
        self.assertEqual(upkeep.unused(), {"count": 3, "bytes": 300})
        self.assertEqual([os.path.exists(p) for p in (old, asked, half, sub, new)], [False, True, False, False, True])


class TheLog(Folders):
    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.tmp, "sofa.log")
        mock.patch.object(upkeep, "LOG_MOST", 1000).start()
        mock.patch.object(upkeep, "LOG_KEPT", 100).start()

    @unittest.skipIf(os.name == "nt", "the Sofa app opens the log there")
    def test_a_long_log_keeps_its_end_and_the_server_writes_on(self):
        out = open(self.log, "a", encoding="utf-8")
        self.addCleanup(out.close)
        with mock.patch.object(upkeep.sys, "__stdout__", out):
            out.write("line\n" * 10)
            out.flush()
            self.assertFalse(upkeep.trim_log(self.log))
            out.write("".join("line %d\n" % n for n in range(500)))
            out.flush()
            self.assertTrue(upkeep.trim_log(self.log))
            out.write("after\n")
            out.flush()
        with open(self.log, encoding="utf-8") as f:
            self.assertEqual(f.read(), "after\n")                 # no hole where the old lines were
        with open(self.log + ".1", encoding="utf-8") as f:
            kept = f.read().splitlines()
        self.assertEqual(kept[-1], "line 499")
        self.assertTrue(all(k.startswith("line ") for k in kept))

    @unittest.skipIf(os.name == "nt", "the Sofa app opens the log there")
    def test_a_file_that_isnt_only_added_to_is_left_alone(self):
        write(self.log, 5000)
        with open(self.log, "r+", encoding="utf-8") as out, mock.patch.object(upkeep.sys, "__stdout__", out):
            self.assertFalse(upkeep.trim_log(self.log))
        with mock.patch.object(upkeep.sys, "__stdout__", io.StringIO()):
            self.assertFalse(upkeep.trim_log(self.log))
        self.assertEqual(os.path.getsize(self.log), 5000)

    def test_keep_no_logs_takes_the_older_part_too(self):
        self.assertIn("sofa.log.1", store.LOG_FILES)


class InMemory(unittest.TestCase):
    def test_answers_about_an_earlier_library_are_let_go(self):
        with mock.patch.object(slow, "_parts", {}):
            for n in range(20):
                self.assertEqual(slow.cached("duplicates-%d" % n, 300, lambda n=n: [n], wait=5, instead_of="duplicates-"), [n])
            slow.cached("lan", 30, lambda: 1, wait=5)
            slow.cached("duplicates-20", 300, lambda: [], wait=5, instead_of="duplicates-")
            self.assertEqual(set(slow._parts), {"lan", "duplicates-20"})

    def test_the_films_asked_about_long_ago_are_let_go(self):
        with mock.patch.object(freefilms, "_cache", {("item", "old"): {"at": time.time() - freefilms.FRESH - 1, "value": 1}}):
            freefilms._kept(("item", "new"), lambda: 2)
            self.assertEqual(list(freefilms._cache), [("item", "new")])

    def test_addresses_that_asked_for_an_account_are_forgotten_after_their_hour(self):
        with mock.patch.object(auth, "_asked", {"203.0.113.9": [time.time() - 3700]}), \
                mock.patch.object(auth, "validate_new", return_value=None), \
                mock.patch.object(store, "q1", return_value={"n": auth.MAX_WAITING}):
            with self.assertRaises(ValueError):
                auth.request_account("someone", "a long password", "", "203.0.113.10")
            self.assertEqual(list(auth._asked), ["203.0.113.10"])


class TooShort(unittest.TestCase):
    def test_a_video_under_a_minute_isnt_picked_again_and_again(self):
        items = [{"id": n, "kind": "movie", "path": "/nowhere/%s.mp4" % n} for n in ("short", "next")]
        lib = types.SimpleNamespace(items={i["id"]: i for i in items})
        with mock.patch.object(trickplay, "_failed", set()), mock.patch.object(media, "should_wait", return_value=False), \
                mock.patch.object(trickplay.machine, "heavy_ok", return_value=True), \
                mock.patch.object(media, "probe", return_value={"video": {"width": 640, "height": 360}, "duration": 20}):
            self.assertEqual(trickplay._next(lib)["id"], "short")
            self.assertFalse(trickplay.make(items[0]))
            self.assertEqual(trickplay._next(lib)["id"], "next")


class Vanished(unittest.TestCase):
    """A picture or video whose file goes between being listed and being sent."""

    def test_not_found_and_not_a_crash(self):
        srv = web.Server(("127.0.0.1", 0), web.Handler)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/art/movies/x/folder.jpg" % srv.server_address[1]
        pic = write(os.path.join(tests.ROOT, "vanish", "folder.jpg"), 300)
        crashed = mock.Mock()
        with mock.patch.object(artwork, "file_for", return_value=pic), mock.patch.object(web.Server, "handle_error", crashed):
            with urllib.request.urlopen(url, timeout=10) as r:
                self.assertEqual((r.status, len(r.read())), (200, 300))
            req = urllib.request.Request(url, headers={"Range": "bytes=100-149"})
            with urllib.request.urlopen(req, timeout=10) as r:
                self.assertEqual((r.status, len(r.read()), r.headers["Content-Range"]), (206, 50, "bytes 100-149/300"))
            os.remove(pic)
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url, timeout=10)
            self.assertEqual(e.exception.code, 404)
            e.exception.close()
        crashed.assert_not_called()


if __name__ == "__main__":
    unittest.main()
