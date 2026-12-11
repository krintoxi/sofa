"""Sofa Box OS 1.1.109: a controller is taken the moment it arrives.

The controller daemon looked for new controllers every 3 seconds, so a phone's first presses on Home (the phone as a
controller, 1.1.108) could go unheard. Now the kernel tells it when an input device comes into /dev/input or gets its
permissions from udev (inotify), and it looks at once. The looks every 3 seconds go on, for anything that misses.
"""
import os
import shutil
import struct
import sys
import tempfile
import unittest

from tests.test_box_apps_close import load

pads = load("sofa-box-input")


def event(name, mask=0x100):
    raw = name.encode() + b"\0" * (16 - len(name) % 16)
    return struct.pack("iIII", 1, mask, 0, len(raw)) + raw


class TheKernelsWord(unittest.TestCase):
    def test_names_read_from_the_events(self):
        data = event("event7") + event("js0") + event("by-id", 0x40000100)
        self.assertEqual(pads.DevWatch.names(data), ["event7", "js0", "by-id"])
        self.assertEqual(pads.DevWatch.names(b""), [])
        self.assertEqual(pads.DevWatch.names(data[:10]), [])                 # (a short read: nothing made up)

    def test_without_inotify_the_looks_go_on_as_before(self):
        w = pads.DevWatch.__new__(pads.DevWatch)
        w.fd = None
        self.assertFalse(w.came())
        self.assertEqual(pads.SCAN, 3.0)

    @unittest.skipUnless(sys.platform.startswith("linux"), "inotify is Linux's")
    def test_a_device_that_comes_wakes_the_loop(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        w = pads.DevWatch(d)
        self.assertIsNotNone(w.fd)
        self.addCleanup(os.close, w.fd)
        self.assertFalse(w.came())                                           # nothing yet
        open(os.path.join(d, "js0"), "w").close()
        self.assertFalse(w.came())                                           # (a joystick node: the event node is the one)
        path = os.path.join(d, "event9")
        open(path, "w").close()
        self.assertTrue(w.came())                                            # the node came
        self.assertFalse(w.came())
        os.chmod(path, 0o660)                                                # udev giving it to the box's user
        self.assertTrue(w.came())

    def test_the_loop_listens_to_it(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deploy", "sofa-box",
                               "sofa-box-input.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("dw = DevWatch()", src)
        self.assertIn("[dw.fd] if dw.fd is not None", src)
        self.assertIn("dw.came():\n            last_scan = 0", src)


if __name__ == "__main__":
    unittest.main()
