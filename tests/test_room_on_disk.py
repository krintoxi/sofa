"""Sofa 1.5.60: a channel left on, a full disk, updates and failed backups don't fill the computer, and a program that
prints more errors than anyone reads doesn't stop Sofa's queue (the footprint audit of 2026-12-22)."""
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

import tests
from sofa import backup, dvr, fetch, fileops, media, store, travel

CHANNEL = {"id": "live:x", "path": "testsrc2=size=160x90:rate=24", "input_opts": ["-f", "lavfi"], "title": "A channel", "endless": True}


def playlist(first, count, kind="seg", extra=""):
    return "#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n%s#EXT-X-MAP:URI=\"%s\"\n%s" % (
        first, extra, "init1.mp4" if kind == "alt" else "init.mp4",
        "".join("#EXTINF:4.000000,\n%s%05d.m4s\n" % (kind, n) for n in range(first, first + count)))


class AChannelLeftOn(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sofa-channel-", dir=tests.ROOT)

    def put(self, name, text=""):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
            f.write(text)

    def session(self, **more):
        s = dict({"dir": self.dir, "job": {"item": CHANNEL}, "joined": None, "started": time.time() - 1000,
                  "proc": types.SimpleNamespace(poll=lambda: None)}, **more)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(media, "_hls", {"s": s}).start()
        return s

    @unittest.skipUnless(media.tool("ffmpeg"), "needs ffmpeg")
    def test_only_the_last_of_it_is_kept(self):
        with mock.patch.object(media, "LIVE_KEPT", 6):
            cmd = media.stream_command(CHANNEL, "transcode", 0, None, "hls", self.dir, software=True)
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)      # (as fast as it can: it never ends)
        try:
            end, most, first = time.time() + 60, 0, 0
            while time.time() < end and first < 40:
                time.sleep(0.1)
                most = max(most, len([n for n in os.listdir(self.dir) if n.startswith("seg")]))
                first = media._first_number(media._made(os.path.join(self.dir, "index.m3u8"))[1])
        finally:
            proc.kill()
            proc.wait()
        self.assertGreaterEqual(first, 40)                       # forty pieces and more have been let go
        self.assertLessEqual(most, 6 + 3 + 3)                    # what it lists, the few after, the one being written
        made, text = media._made(os.path.join(self.dir, "index.m3u8"))
        self.assertNotIn("EVENT", text)
        self.assertAlmostEqual(made, 4 * (first + text.count("#EXTINF")), delta=made * 0.1)

    def test_a_video_keeps_all_of_it(self):
        cmd = media.stream_command({"id": "e:x", "path": "/x.mkv"}, "transcode", 0, None, "hls", self.dir, software=True)
        self.assertEqual(cmd[cmd.index("-hls_list_size") + 1], "0")
        self.assertIn("event", cmd)
        self.assertNotIn("delete_segments", " ".join(cmd))

    def test_pieces_asked_for_late(self):
        self.session()
        self.put("index.m3u8", playlist(100, 5))
        for n in (99, 100):
            self.put("seg%05d.m4s" % n)
        began = time.time()
        self.assertIsNone(media.hls_file("s", "seg00042.m4s"))                 # long gone: said at once, not after 25 s
        self.assertTrue(media.hls_file("s", "seg00099.m4s"))                   # let go, still there for a moment
        self.assertTrue(media.hls_file("s", "seg00100.m4s"))
        self.assertLess(time.time() - began, 5)

    def test_after_four_and_a_half_days_the_pieces_have_six_digits(self):
        self.session()
        self.put("index.m3u8", playlist(100000, 2))
        self.put("seg100000.m4s")
        self.assertTrue(media.hls_file("s", "seg100000.m4s"))

    def test_a_channel_that_went_on_with_the_processor_keeps_its_numbers(self):
        s = self.session(joined=playlist(50, 3))                               # 50, 51, 52 before the chip gave up
        for n in ("init.mp4", "seg00050.m4s", "init1.mp4"):
            self.put(n)

        def numbers():
            media._join(s)
            with open(os.path.join(self.dir, "index.m3u8"), encoding="utf-8") as f:
                text = f.read()
            first = int(re.search(r"MEDIA-SEQUENCE:(\d+)", text).group(1))
            return text, {name: first + n for n, name in enumerate(re.findall(r"^(?:seg|alt)\d+", text, re.M))}
        self.put("index1.m3u8", playlist(0, 5, "alt"))
        text, before = numbers()
        self.assertEqual((before["seg00050"], before["alt00000"], before["alt00004"]), (50, 53, 57))
        self.put("index1.m3u8", playlist(2, 5, "alt"))                         # it lets go of its own now
        text, after = numbers()
        self.assertEqual(after["alt00004"], 57)                                # the same piece, the same number
        self.assertNotIn("seg", text)
        self.assertEqual(text.count("init1.mp4"), 1)
        self.assertIn("#EXT-X-DISCONTINUITY-SEQUENCE:1", text)
        self.assertEqual(sorted(n for n in os.listdir(self.dir) if n.startswith(("seg", "init"))), ["init1.mp4"])


class AFloodOfErrors(unittest.TestCase):
    FLOOD = "import sys\nfor n in range(20000): sys.stderr.buffer.write(b'\\xff error %d\\n' % n)\nsys.stderr.flush()\nprint('progress=end')\n"

    def test_a_program_that_prints_more_than_the_pipe_holds_ends(self):
        for text in (True, False):
            proc = subprocess.Popen([sys.executable, "-c", self.FLOOD], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=text)
            killer = threading.Timer(30, proc.kill)
            killer.start()
            said, reading = media.drain(proc.stderr)
            out = proc.stdout.read()
            self.assertEqual(proc.wait(), 0)
            killer.cancel()
            reading.join(10)
            self.assertIn("progress=end", out if text else out.decode())
            self.assertEqual((len(said), said[-1][-12:]), (20, " error 19999"))
            proc.stdout.close()
            proc.stderr.close()

    def test_a_travel_copy_of_a_damaged_file_fails_and_says_why(self):
        with mock.patch.object(travel, "_command", return_value=[sys.executable, "-c", self.FLOOD + "sys.exit(1)"]), \
                mock.patch.object(media, "probe", return_value={"video": {"index": 0}, "duration": 60}), \
                mock.patch.object(media, "tool", return_value="ffmpeg"), mock.patch.object(fileops, "has_room", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "error 19999"):
                travel._make({"path": "/x.mkv"}, "k")


class AFullDisk(unittest.TestCase):
    def full(self, free):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(fileops.shutil, "disk_usage", return_value=types.SimpleNamespace(free=free)).start()

    def test_two_gigabytes_stay_free(self):
        self.full(3 * 2**30)
        self.assertTrue(fileops.has_room("/not/made/yet"))
        self.assertTrue(fileops.has_room(tests.ROOT, 2**30))
        self.assertFalse(fileops.has_room(tests.ROOT, 2**30 + 1))

    def test_nothing_new_is_begun(self):
        self.full(2**30)
        with mock.patch.object(media, "probe", return_value={"video": {"index": 0}, "duration": 60}), \
                mock.patch.object(media, "tool", return_value="ffmpeg"), mock.patch.object(subprocess, "Popen") as popen:
            with self.assertRaisesRegex(RuntimeError, "almost full"):
                travel._make({"path": "/x.mkv"}, "k")
            with mock.patch.object(dvr, "_channel", return_value={"url": "x"}), mock.patch.object(dvr, "recordable", return_value=None), \
                    mock.patch.object(dvr, "_fail") as fail, mock.patch.object(dvr, "_procs", {}):
                dvr._begin({"id": 1, "channel": "x", "tuner": None, "state": "scheduled"}, 0)
            self.assertIn("almost full", fail.call_args[0][1])
            fetch._table()
            with mock.patch.object(store, "log") as log:
                fetch._run_one({"id": 990, "url": "https://example.org/x", "title": None, "adult": 0, "kind": None})
            self.assertIn("almost full", str(log.call_args_list))
            popen.assert_not_called()

    def test_a_recording_under_way_ends_and_is_kept(self):
        self.full(2**30)
        p = {"proc": mock.Mock(poll=mock.Mock(return_value=None)), "parts": ["1.ts"], "restarts": 0}
        with mock.patch.object(dvr, "_procs", {1: p}), mock.patch.object(dvr, "get", return_value={"title": "The news"}), \
                mock.patch.object(store, "log") as log:
            dvr._stop_when_full()
            dvr._stop_when_full()
        p["proc"].terminate.assert_called_once()
        self.assertTrue(p["stopping"])
        self.assertIn("The news", log.call_args[0][1])


class Backups(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sofa-backups-", dir=tests.ROOT)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(backup, "folder", return_value=self.dir).start()

    def put(self, name, age):
        path = os.path.join(self.dir, name)
        open(path, "w").close()
        os.utime(path, (time.time() - age, time.time() - age))

    def test_one_that_fails_leaves_no_half(self):
        with mock.patch.object(backup.tarfile, "TarInfo", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                backup.make("test")
        self.assertEqual(os.listdir(self.dir), [])

    def test_old_halves_go_and_one_being_made_stays(self):
        self.put("sofa-backup-a.tar.gz.part", 7200)
        self.put("sofa-backup-b.tar.gz.part", 10)
        backup.prune()
        self.assertEqual(os.listdir(self.dir), ["sofa-backup-b.tar.gz.part"])

    def test_the_two_newest_copies_from_updates_stay(self):
        for n in range(5):
            self.put("code-1.5.%d-x.tar.gz" % n, 1000 - n)
            self.put("data-before-update-%d.tar.gz" % n, 1000 - n)
        self.put("sofa-backup-1.tar.gz", 90000)
        self.put("something-of-yours.tar.gz", 90000)
        backup.prune_updates()
        self.assertEqual(sorted(os.listdir(self.dir)),
                         ["code-1.5.3-x.tar.gz", "code-1.5.4-x.tar.gz", "data-before-update-3.tar.gz",
                          "data-before-update-4.tar.gz", "sofa-backup-1.tar.gz", "something-of-yours.tar.gz"])


if __name__ == "__main__":
    unittest.main()
