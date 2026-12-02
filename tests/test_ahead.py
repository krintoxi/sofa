"""Sofa 1.5.47: copies made ahead (sofa/ahead.py), for a TV that can't play a show as it is.

The case: "El Barco" on a household's Sofa, 1080p HEVC 10-bit, played on a Raspberry Pi 3 box (no HEVC). Every episode
was converted while it played, on an old iMac that managed 0.78x real time at 720p: the box waited for more every so
often, and the picture took 12 to 15 seconds to start. Here a show of real HEVC 10-bit episodes (made with x265), the
box's own capabilities, and real copies made with this computer's ffmpeg."""
import os
import shutil
import subprocess
import threading
import time
import unittest
import urllib.request
from unittest import mock

from tests import LIBRARY
from sofa import ahead, auth, config, media, store, web
from sofa.library import LIBRARY as LIB
from tests.test_server import Client

# what a Raspberry Pi 3 Sofa Box tells Sofa it plays (deploy/sofa-box/sofa-box-agent.py, caps())
PI3 = {"mkv": True, "hevc": False, "hevc10": False, "ac3": True, "vp9": False, "mpv": True, "sd": True, "maxh": 1080}
PI3_QS = "&".join("%s=%s" % (k, v if isinstance(v, int) and not isinstance(v, bool) else int(v)) for k, v in PI3.items())
SHOW = os.path.join(LIBRARY, "Shows", "Night Boat")
FFMPEG = shutil.which("ffmpeg")


def has_x265():
    return bool(FFMPEG) and "libx265" in subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout


@unittest.skipUnless(has_x265(), "needs ffmpeg with x265 (to make HEVC 10-bit episodes)")
class CopiesAhead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(os.path.join(SHOW, "Season 1"), exist_ok=True)
        first = os.path.join(SHOW, "Season 1", "Night Boat - S01E01.mkv")
        # 14 s of HEVC 10-bit with two sound tracks: AAC in English, Dolby Digital in Spanish
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=854x480:rate=24", "-f", "lavfi", "-i",
                        "sine=frequency=440", "-f", "lavfi", "-i", "sine=frequency=660", "-t", "14", "-map", "0", "-map", "1", "-map", "2",
                        "-c:v", "libx265", "-preset", "ultrafast", "-pix_fmt", "yuv420p10le", "-x265-params", "log-level=error",
                        "-c:a:0", "aac", "-c:a:1", "ac3", "-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=spa", first],
                       check=True)
        for e in (2, 3, 4):
            shutil.copy(first, os.path.join(SHOW, "Season 1", "Night Boat - S01E%02d.mkv" % e))
        LIB.scan("tests")
        cls.eps = sorted((i for i in LIB.items.values() if i["kind"] == "episode" and i["path"].startswith(SHOW)), key=lambda i: i["e"])
        assert len(cls.eps) == 4, [i["path"] for i in LIB.items.values()]
        cls.show = cls.eps[0]["show_id"]
        for e in cls.eps:
            media.probe(e["path"])
        if not store.q1("SELECT 1 FROM users WHERE name = 'ahead-admin'"):
            auth.create_user("ahead-admin", "password123", admin=True)
        cls.uid = store.q1("SELECT id FROM users WHERE name = 'ahead-admin'")["id"]
        cls.before = config.get("auto_convert")
        config.update({"auto_convert": True})

    @classmethod
    def tearDownClass(cls):
        config.update({"auto_convert": cls.before})
        shutil.rmtree(SHOW, ignore_errors=True)
        shutil.rmtree(ahead.DIR, ignore_errors=True)
        LIB.scan("tests")

    def setUp(self):
        ahead._table()
        store.ex("DELETE FROM ahead")
        store.ex("DELETE FROM progress WHERE user_id = ?", self.uid)
        shutil.rmtree(ahead.DIR, ignore_errors=True)

    def watch(self, item):
        store.ex("INSERT OR REPLACE INTO progress (user_id, item, t, d, done, at) VALUES (?,?,?,?,?,?)", self.uid, item["id"], 14, 14, 1, int(time.time()))

    def queued(self):
        return [r["item"] for r in store.q("SELECT item FROM ahead WHERE state = 'queued' ORDER BY added, rowid")]

    def make(self, item, height=360):
        ahead.enqueue([item], "next", "test", height)
        self.assertEqual(ahead.run_once(LIB, busy=lambda: False), item["id"])
        row = store.q1("SELECT * FROM ahead WHERE item = ?", item["id"])
        self.assertEqual(row["state"], "ready", row["error"])
        return row

    # ---------------------------------------------------------------- what gets a copy

    def test_the_box_has_this_converted_for_its_picture(self):
        p = media.plan(self.eps[0], PI3)
        self.assertEqual(p["mode"], "transcode")
        self.assertTrue(ahead.picture_is_why(p, PI3))
        apple = dict(PI3, hevc=True, hevc10=True)                   # a device that plays it as it is: nothing to do
        self.assertFalse(ahead.picture_is_why(media.plan(self.eps[0], apple), apple))

    def test_the_next_two_unwatched_episodes_are_queued(self):
        self.assertEqual(ahead.want_next(self.eps[0], PI3, "test", LIB), 2)
        self.assertEqual(self.queued(), [self.eps[1]["id"], self.eps[2]["id"]])
        store.ex("DELETE FROM ahead")
        self.watch(self.eps[1])                                     # E02 seen already: E03 and E04
        ahead.want_next(self.eps[0], PI3, "test", LIB)
        self.assertEqual(self.queued(), [self.eps[2]["id"], self.eps[3]["id"]])
        self.assertEqual(ahead.want_next(self.eps[0], PI3, "test", LIB), 0)   # (asked again: nothing new)

    def test_only_with_converting_in_the_background_on(self):
        """A Sofa Box's own Sofa has "Convert new files automatically" off: no copies made by themselves there."""
        config.update({"auto_convert": False})
        try:
            self.assertEqual(ahead.want_next(self.eps[0], PI3, "test", LIB), 0)
            self.assertEqual(ahead.want_show(self.show, "admin", LIB), 4)   # (a whole show asked for: made all the same)
        finally:
            config.update({"auto_convert": True})

    def test_never_when_the_data_folder_is_on_a_drive(self):
        with mock.patch.object(ahead, "_usb_data", return_value=True):
            self.assertEqual(ahead.want_next(self.eps[0], PI3, "test", LIB), 0)

    # ---------------------------------------------------------------- the copy

    def test_a_copy_plays_as_it_is_on_the_box_with_every_sound_track(self):
        row = self.make(self.eps[1])
        path = ahead.ready(self.eps[1], PI3)
        self.assertEqual(path, ahead.file_of(self.eps[1]["id"]))
        self.assertTrue(path.startswith(os.path.join(config.DATA_DIR, "ahead")))
        info = media.probe(path)
        self.assertEqual((info["video"]["codec"], info["video"]["height"]), ("h264", 360))
        self.assertEqual([a.get("lang") for a in info["audio"]], ["eng", "spa"])
        self.assertEqual([a.get("codec") for a in info["audio"]], ["aac", "ac3"])
        self.assertAlmostEqual(info["duration"], 14, delta=0.5)
        self.assertEqual(media.plan(dict(self.eps[1], path=path, ext="mp4"), PI3)["mode"], "direct")
        self.assertGreater(row["bytes"], 0)
        # a device that plays the original as it is keeps the original
        apple = dict(PI3, hevc=True, hevc10=True)
        self.assertIsNone(ahead.ready(self.eps[1], apple))
        # the original changed (replaced by a better file, say): the copy isn't used, and goes
        os.utime(self.eps[1]["path"], (time.time(), time.time() + 5))
        try:
            self.assertIsNone(ahead.ready(self.eps[1], PI3))
            ahead.sweep(LIB)
            self.assertFalse(os.path.exists(path))
        finally:
            st = row["mtime"]
            os.utime(self.eps[1]["path"], (st, st))

    def test_paused_while_someone_watches_something_converted_and_finished_after(self):
        """Paused, not restarted: on an old Mac an episode's copy takes longer than the episode."""
        seen, t0 = [], []

        def busy():                                                  # someone watching for the copy's first second
            t0[:] = t0 or [time.time()]                              # (counted from the first look: a slow machine
            on = time.time() - t0[0] < 1.0                           #  takes a while to start ffmpeg)
            seen.append((on, dict(ahead._current)))
            return on
        pauses, real = [], ahead._pause

        def pause(proc, on):                                         # (seen as it happens: a fast machine can finish
            pauses.append(on)                                        #  the copy before the next look shows it)
            real(proc, on)
        ahead.enqueue([self.eps[2]], "next", "test", 360)
        with mock.patch.object(ahead, "_pause", pause):
            self.assertEqual(ahead.run_once(LIB, busy=busy), self.eps[2]["id"])
        self.assertEqual(store.q1("SELECT state FROM ahead WHERE item = ?", self.eps[2]["id"])["state"], "ready")
        self.assertTrue(any(on for on, _ in seen), "someone watched while the copy was made")
        self.assertEqual(pauses[0], True, "paused while someone watched")
        if os.name != "nt":                                         # the lowest priority, through nice (see _lowest)
            self.assertEqual(ahead._lowest(["ffmpeg"])[0][1:], ["-n", "19", "ffmpeg"])

    def test_watched_unplayed_and_left_over(self):
        self.make(self.eps[1])
        self.make(self.eps[2])
        stray = os.path.join(ahead.DIR, "0123456789abcdef0123.mp4.part")
        open(stray, "w").close()
        self.watch(self.eps[1])                                      # watched to the end: it goes
        ahead.sweep(LIB)
        self.assertFalse(os.path.exists(ahead.file_of(self.eps[1]["id"])))
        self.assertFalse(os.path.exists(stray))
        self.assertTrue(os.path.exists(ahead.file_of(self.eps[2]["id"])))
        ahead.sweep(LIB, now=time.time() + (ahead.UNUSED_DAYS + 1) * 86400)   # two weeks unplayed: it goes
        self.assertFalse(os.path.exists(ahead.file_of(self.eps[2]["id"])))

    def test_the_converter_waiting_for_an_idle_computer_holds_nothing_up(self):
        """On the household's iMac (never idle: it serves a website) the converter waits for an idle moment all day,
        with nothing to convert. 1.5.47 took that for "converting", and no copy ever started there."""
        from sofa import optimize
        with mock.patch.dict(optimize._current, {"waiting": True}, clear=True):
            self.assertTrue(ahead.may_run())
        with mock.patch.dict(optimize._current, {"path": "/x.mkv", "progress": 0.3}, clear=True):
            self.assertFalse(ahead.may_run())

    def test_nothing_is_dropped_before_the_library_is_read(self):
        """Seen on the household's iMac: 19 episodes queued, Sofa restarted, all 19 gone. Right after a start the
        library hasn't been read yet, and every episode looked gone."""
        ahead.enqueue(self.eps[1:3], "show", "test", 360)
        empty = mock.Mock(generated=0, items={}, item=lambda i: None)
        self.assertEqual(ahead.sweep(empty), 0)
        self.assertIsNone(ahead.run_once(empty, busy=lambda: False))
        self.assertEqual(self.queued(), [self.eps[1]["id"], self.eps[2]["id"]])

    def test_a_drive_that_is_away_keeps_its_queue(self):
        ahead.enqueue([self.eps[1]], "show", "test", 360)
        away = mock.Mock(generated=1, items={}, item=lambda i: None)      # the episode isn't in the library now
        store.ex("UPDATE ahead SET path = ? WHERE item = ?", "/Volumes/asleep/Night Boat - S01E02.mkv", self.eps[1]["id"])
        ahead.sweep(away)
        self.assertEqual(self.queued(), [self.eps[1]["id"]])               # its file can't be reached: kept
        ahead.sweep(away, now=time.time() + (ahead.UNUSED_DAYS + 1) * 86400)
        self.assertEqual(self.queued(), [])                                # two weeks away: it goes
        ahead.enqueue([self.eps[2]], "show", "test", 360)
        ahead.sweep(away)                                                  # its file is there, not in the library
        self.assertEqual(self.queued(), [])

    def test_room(self):
        gb = ahead.GB
        self.assertTrue(ahead.room_for(2 * gb, free=20 * gb, total=0))
        self.assertFalse(ahead.room_for(2 * gb, free=12 * gb, total=0))          # never under 15 GB free: the iMac's
        self.assertFalse(ahead.room_for(2 * gb, free=500 * gb, total=19 * gb))   # nightly backup needs 10 of them
        real = ahead.config.get
        def setting(v):
            return lambda k: v if k == "ahead_keep_free_gb" else real(k)
        with mock.patch.object(ahead.config, "get", setting(5)):                 # data/config.json can say less
            self.assertTrue(ahead.room_for(2 * gb, free=12 * gb, total=0))
        with mock.patch.object(ahead.config, "get", setting("lots")):            # or something that isn't a number
            self.assertFalse(ahead.room_for(2 * gb, free=12 * gb, total=0))
        with mock.patch.object(ahead.config, "get", setting(0)):                 # never under 1 GB, whatever it says
            self.assertFalse(ahead.room_for(int(11.5 * gb), free=12 * gb, total=0))
        ahead.enqueue([self.eps[3]], "next", "test", 360)
        with mock.patch.object(ahead, "room_for", return_value=False):
            self.assertIsNone(ahead.run_once(LIB, busy=lambda: False))
        self.assertEqual(dict(store.q1("SELECT state, error FROM ahead WHERE item = ?", self.eps[3]["id"])),
                         {"state": "queued", "error": "waiting for room"})

    def test_a_whole_show_and_no_more(self):
        self.assertEqual(ahead.want_show(self.show, "admin", LIB), 4)
        self.assertEqual(ahead.show_state(self.show, LIB), {"ready": 0, "coming": 4, "whole": True, "bytes": 0})
        self.make(self.eps[0])
        self.assertEqual(ahead.stop_show(self.show, LIB), 4)
        self.assertFalse(os.path.exists(ahead.file_of(self.eps[0]["id"])))
        self.assertEqual(ahead.show_state(self.show, LIB)["coming"], 0)

    def test_a_restart_in_the_middle_starts_it_again(self):
        ahead.enqueue([self.eps[3]], "next", "test", 360)
        store.ex("UPDATE ahead SET state = 'working' WHERE item = ?", self.eps[3]["id"])
        with mock.patch.object(ahead, "_started", []), mock.patch("threading.Thread.start"):
            ahead.start(LIB)
        self.assertEqual(self.queued(), [self.eps[3]["id"]])

    # ---------------------------------------------------------------- through Sofa's own pages

    def test_through_sofa(self):
        httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        try:
            c = Client(base)
            self.assertEqual(c.call("/api/login", {"name": "ahead-admin", "password": "password123"})[0], 200)
            # the first episode on the box: converted while it plays, and the next two queued
            status, p = c.call("/api/play/%s?%s" % (self.eps[0]["id"], PI3_QS))
            self.assertEqual((status, p["mode"], p["ahead"]), (200, "transcode", False))
            end = time.time() + 5
            while len(self.queued()) < 2 and time.time() < end:
                time.sleep(0.05)
            self.assertEqual(self.queued(), [self.eps[1]["id"], self.eps[2]["id"]])
            self.assertEqual(ahead.run_once(LIB, busy=lambda: False), self.eps[1]["id"])
            # the second: the copy, as it is
            status, p = c.call("/api/play/%s?%s" % (self.eps[1]["id"], PI3_QS))
            self.assertEqual((p["mode"], p["ahead"], p["url"]), ("direct", True, "/media/%s/ahead" % self.eps[1]["id"]))
            self.assertEqual([a.get("lang") for a in p["audio"]], ["eng", "spa"])
            req = urllib.request.Request(base + p["url"], headers={"Range": "bytes=100-199"})
            with c.opener.open(req, timeout=20) as r:
                self.assertEqual((r.status, len(r.read())), (206, 100))
            # another sound track picked on a page: the copy is repackaged, not the HEVC original
            status, h = c.call("/api/hls/%s?mode=remux&audio=1&%s" % (self.eps[1]["id"], PI3_QS))
            self.assertEqual(status, 200)
            self.assertEqual(media._hls[h["session"]]["job"]["item"]["path"], ahead.file_of(self.eps[1]["id"]))
            media.hls_stop(h["session"])
            # a device that plays HEVC keeps the original as it is
            status, p = c.call("/api/play/%s?%s" % (self.eps[1]["id"], PI3_QS.replace("hevc=0", "hevc=1").replace("hevc10=0", "hevc10=1")))
            self.assertEqual((p["mode"], p["url"]), ("direct", "/media/%s/file" % self.eps[1]["id"]))
            # the whole show from its page, and no more
            self.assertEqual(c.call("/api/admin/ahead", {"show": self.show})[1]["ok"], True)
            self.assertEqual(c.call("/api/admin/ahead/" + self.show)[1]["whole"], True)
            self.assertEqual(c.call("/api/admin/ahead", {"show": self.show, "on": False})[1]["ok"], True)
            self.assertEqual(c.call("/api/admin/ahead/" + self.show)[1], {"ready": 0, "coming": 0, "whole": False, "bytes": 0})
            self.assertIn("ahead", c.call("/api/admin/convert")[1])
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
