"""Sofa's own QR codes (sofa/qr.py) and the pairing picture a TV that can't draw one shows (/api/pair/qr.png: the
Roku channel's pairing screen).

The codes are checked against the web app's QR library (client/vendor/qrcode.js) with the same mask, module for
module: the two expected codes here were made by it. Phones' cameras and macOS's reader read them too; a test can't
point a camera, so that was done by hand."""
import hashlib
import json
import struct
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from unittest import mock

from sofa import pairing, qr, web

ADDRESS = "http://192.168.1.20:8090/#/pair/482917"
# qrcode.js, version 3, M, mask 2, for ADDRESS
EXPECTED = [
        "11111110010100100101001111111",
        "10000010010000011010001000001",
        "10111010110110110000001011101",
        "10111010101001001110101011101",
        "10111010101110100001001011101",
        "10000010111101110010001000001",
        "11111110101010101010101111111",
        "00000000111100100010000000000",
        "10111110000000011111101111100",
        "11111000000011000111001010001",
        "01011110011011110100000110000",
        "00001100111111010001011010010",
        "00010111001010101111110101100",
        "00000100000100000011001010101",
        "00001111100110010110011000100",
        "10010000110110111000010100010",
        "00110010100110011110110000100",
        "10110101100011100111011011101",
        "10010010001101111100001001100",
        "10110100110011001001011010010",
        "10011110010110100100111110111",
        "00000000101000000001100011111",
        "11111110001010010011101011100",
        "10000010110000100010100010011",
        "10111010111000011100111111100",
        "10111010111100101010110100011",
        "10111010110101011011101011010",
        "10000010000110010000110110010",
        "11111110100110100100000001100",
]
LONG = "http://sofa-living-room.local:8090/#/pair/482917?name=Living%20room&x=" + "a" * 60
LONG_SHA = "acc4799f4bc2d71d0521a0a5caa16e8f64af42c134b42f1f4a3c1c3e7cc7c780"   # qrcode.js, version 8, M, mask 5


def rows(modules):
    return ["".join("1" if m else "0" for m in row) for row in modules]


def read_png(data):
    """(width, height, pixels as rows of bytes) for the 8-bit grey PNGs qr.png writes."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at, idat, width = 8, b"", 0
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        assert zlib.crc32(kind + body) & 0xFFFFFFFF == struct.unpack(">I", data[at + 8 + length:at + 12 + length])[0]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
            assert (depth, colour) == (8, 0)
        elif kind == b"IDAT":
            idat += body
        at += 12 + length
    raw = zlib.decompress(idat)
    lines = [raw[i * (width + 1):(i + 1) * (width + 1)] for i in range(height)]
    assert all(line[0] == 0 for line in lines)
    return width, height, [line[1:] for line in lines]


class Codes(unittest.TestCase):
    def test_a_pairing_address_module_for_module(self):
        self.assertEqual(rows(qr.encode(ADDRESS, mask=2)), EXPECTED)

    def test_a_long_one_with_its_version_written_in(self):
        """Version 7 and up carry their version twice, by the corners: version 8 here."""
        got = rows(qr.encode(LONG, mask=5))
        self.assertEqual(len(got), 49)
        self.assertEqual(hashlib.sha256("\n".join(got).encode()).hexdigest(), LONG_SHA)

    def test_each_mask_says_which_it_is(self):
        """The format information beside the top-left finder names the mask used (and error correction M)."""
        for m in range(8):
            g = qr.encode(ADDRESS, mask=m)
            bits = [g[i][8] for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [g[8][7]] + [g[8][14 - i] for i in range(9, 15)]
            word = sum(1 << i for i, b in enumerate(bits) if b) ^ 0x5412
            self.assertEqual(word >> 10, m, m)          # error correction M is 00

    def test_the_chosen_mask_is_one_of_the_eight(self):
        best = rows(qr.encode(ADDRESS))
        self.assertIn(best, [rows(qr.encode(ADDRESS, mask=m)) for m in range(8)])

    def test_the_size_grows_with_the_text(self):
        self.assertEqual(len(qr.encode("HELLO")), 21)
        self.assertEqual(len(qr.encode(ADDRESS)), 29)
        self.assertEqual(len(qr.encode("x" * 213)), 57)
        with self.assertRaises(ValueError):
            qr.encode("x" * 214)

    def test_the_picture(self):
        """Black on white, 8 pixels a module, and a light border four modules wide round it."""
        width, height, px = read_png(qr.png(ADDRESS))
        self.assertEqual((width, height), ((29 + 8) * 8, (29 + 8) * 8))
        modules = qr.encode(ADDRESS)
        for y in range(29):
            for x in range(29):
                self.assertEqual(px[(y + 4) * 8 + 3][(x + 4) * 8 + 3] == 0, modules[y][x])
        self.assertTrue(all(v == 255 for v in px[0]) and all(v == 255 for v in px[-1]))


class PairingPicture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def get(self, path, body=None):
        headers = {"X-Sofa": "1"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=body, headers=headers)
        try:
            with self.opener.open(req, timeout=30) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def start(self):
        status, _h, raw = self.get("/api/pair/start", json.dumps({"name": "Roku Express"}).encode())
        self.assertEqual(status, 200)
        return json.loads(raw)

    def test_a_waiting_code_has_its_picture(self):
        """It holds the same address /api/pair/start gives (where the phone approves the code)."""
        start = self.start()
        self.assertEqual(start["qr"], "/api/pair/qr.png?code=" + start["code"])
        status, headers, body = self.get(start["qr"])
        self.assertEqual((status, headers["Content-Type"]), (200, "image/png"))
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(body, qr.png(start["url"]))
        self.assertTrue(start["url"].endswith("/#/pair/" + start["code"]))

    def test_no_picture_for_a_code_that_isnt_waiting(self):
        """Not a QR code maker for anyone: an unknown code, a used one, or none."""
        start = self.start()
        wrong = "".join("3" if c != "3" else "4" for c in start["code"])
        self.assertEqual(self.get("/api/pair/qr.png?code=" + wrong)[0], 404)
        self.assertEqual(self.get("/api/pair/qr.png")[0], 404)
        pairing.approve(start["code"], 1)
        self.assertEqual(self.get(start["qr"])[0], 404)

    def test_only_at_home(self):
        start = self.start()
        with mock.patch.object(web.Handler, "network", return_value="internet"):
            self.assertEqual(self.get(start["qr"])[0], 403)


if __name__ == "__main__":
    unittest.main()
