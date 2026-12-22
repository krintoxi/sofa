#!/usr/bin/env python3
"""A pretend TV station for the Android TV check (android/tv_check.py): live channels on this machine, no internet.

    python3 android/tv_air.py <folder> [port]        (ffmpeg on PATH)

Two lists of channels, as a household would add them (/main.m3u and /second.m3u):

- One, Two and Three: a picture each, live (a playlist that moves on every 2 seconds, for as long as this runs);
- Dead: in the list, and never answers (404);
- Spare: the main list's copy never answers, the second list's does.

GET /seen answers how many requests each channel has had: the check looks there for what the app does when nobody is
watching.
"""
import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PART, PARTS = 2, 15                      # seconds in a part, parts in a channel's loop
PICTURES = {"one": "testsrc2=size=640x360:rate=25", "two": "smptebars=size=640x360:rate=25", "three": "mandelbrot=size=640x360:rate=25",
            "spare2": "rgbtestsrc=size=640x360:rate=25"}
MAIN = [("one", "One"), ("two", "Two"), ("dead", "Dead"), ("three", "Three"), ("spare", "Spare")]
SECOND = [("spare2", "Spare")]
seen, lock = Counter(), threading.Lock()


def make(folder):
    for i, (name, picture) in enumerate(PICTURES.items()):
        where = os.path.join(folder, name)
        os.makedirs(where, exist_ok=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", picture, "-f", "lavfi", "-i",
                        "sine=frequency=%d:sample_rate=48000" % (330 + 110 * i), "-t", str(PART * PARTS), "-c:v", "libx264",
                        "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", str(25 * PART), "-keyint_min", str(25 * PART),
                        "-sc_threshold", "0", "-c:a", "aac", "-f", "hls", "-hls_time", str(PART), "-hls_list_size", "0",
                        "-hls_segment_filename", os.path.join(where, "%d.ts"), os.path.join(where, "made.m3u8")], check=True)


class Station(BaseHTTPRequestHandler):
    folder = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def answer(self, body, kind, code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        bits = self.path.split("?")[0].strip("/").split("/")
        if bits[0] == "seen":
            with lock:
                return self.answer(json.dumps(dict(seen, all=sum(seen.values()))).encode(), "application/json")
        if bits[0] in ("main.m3u", "second.m3u"):
            me = "http://" + self.headers.get("Host", "")
            rows = "".join('#EXTINF:-1 tvg-id="%s.check" group-title="Check",%s\n%s/%s/index.m3u8\n' % (name.lower(), name, me, path)
                           for path, name in (MAIN if bits[0] == "main.m3u" else SECOND))
            return self.answer(("#EXTM3U\n" + rows).encode(), "audio/x-mpegurl")
        with lock:
            seen[bits[0]] += 1
        if bits[0] not in PICTURES or len(bits) != 2:
            return self.answer(b"", "text/plain", 404)
        if bits[1] == "index.m3u8":
            last = int(time.time() / PART)                        # the part being sent now; five before it can be had
            first = last - 5
            rows = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:%d" % PART, "#EXT-X-MEDIA-SEQUENCE:%d" % first,
                    "#EXT-X-DISCONTINUITY-SEQUENCE:%d" % ((first - 1) // PARTS)]
            for n in range(first, last):
                if n % PARTS == 0:                                # (round again: its clock starts over)
                    rows.append("#EXT-X-DISCONTINUITY")
                rows += ["#EXTINF:%d.0," % PART, "%d.ts" % (n % PARTS)]
            return self.answer(("\n".join(rows) + "\n").encode(), "application/vnd.apple.mpegurl")
        try:
            with open(os.path.join(self.folder, bits[0], "%d.ts" % int(bits[1].split(".")[0])), "rb") as f:
                return self.answer(f.read(), "video/mp2t")
        except (OSError, ValueError):
            return self.answer(b"", "text/plain", 404)


if __name__ == "__main__":
    Station.folder = sys.argv[1]
    make(Station.folder)
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2]) if len(sys.argv) > 2 else 8799), Station).serve_forever()
