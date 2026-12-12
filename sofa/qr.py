"""QR codes, drawn by Sofa itself: for a TV that can't draw one (the Roku channel's pairing screen shows the picture
/api/pair/qr.png makes). Byte mode, error correction M, versions 1 to 10 (up to 213 bytes: an address and a code).
No other module needed: the picture is a PNG written here.
"""
import struct
import zlib

# Error correction M for versions 1 to 10: (codewords of correction per block, [(blocks, data codewords each)])
_BLOCKS = {
    1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
    6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}
_M = 0                                  # error correction M's two bits in the format information

# GF(256), the field Reed-Solomon works in (x^8 + x^4 + x^3 + x^2 + 1)
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _correction(data, n):
    """The n Reed-Solomon codewords for one block."""
    gen = [1]
    for i in range(n):                  # (x - a^0)(x - a^1)...(x - a^(n-1))
        gen = [a ^ _mul(b, _EXP[i]) for a, b in zip(gen + [0], [0] + gen)]
    rem = [0] * n
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(n):
            rem[j] ^= _mul(gen[j + 1], factor)
    return rem


def _codewords(data, version):
    """The data with its count, padding and correction, interleaved as the code lays them out."""
    ec, groups = _BLOCKS[version]
    capacity = sum(b * d for b, d in groups)
    bits = []

    def put(value, length):
        bits.extend((value >> i) & 1 for i in range(length - 1, -1, -1))
    put(0b0100, 4)                      # byte mode
    put(len(data), 8 if version < 10 else 16)
    for byte in data:
        put(byte, 8)
    put(0, min(4, capacity * 8 - len(bits)))
    put(0, -len(bits) % 8)
    pad = 0xEC
    while len(bits) < capacity * 8:
        put(pad, 8)
        pad ^= 0xEC ^ 0x11
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    blocks, at = [], 0
    for count, size in groups:
        for _ in range(count):
            blocks.append(words[at:at + size])
            at += size
    out = [b[i] for i in range(max(len(b) for b in blocks)) for b in blocks if i < len(b)]
    fixes = [_correction(b, ec) for b in blocks]
    return out + [f[i] for i in range(ec) for f in fixes]


def _version_for(n):
    for v in range(1, 11):
        if n + 2 + (v >= 10) <= sum(b * d for b, d in _BLOCKS[v][1]):
            return v
    raise ValueError("too long for a QR code here (213 bytes at most)")


def _mask(m, x, y):
    return [(x + y) % 2 == 0, y % 2 == 0, x % 3 == 0, (x + y) % 3 == 0, (x // 3 + y // 2) % 2 == 0,
            x * y % 2 + x * y % 3 == 0, (x * y % 2 + x * y % 3) % 2 == 0, ((x + y) % 2 + x * y % 3) % 2 == 0][m]


def _penalty(grid):
    """How hard the code is to read with this mask (the standard's four rules): the lowest is used."""
    size, score = len(grid), 0
    for lines in (grid, [list(c) for c in zip(*grid)]):
        for line in lines:
            run = 1
            for i in range(1, size + 1):
                if i < size and line[i] == line[i - 1]:
                    run += 1
                    continue
                if run >= 5:
                    score += run - 2
                run = 1
            s = "".join("1" if v else "0" for v in line)
            for pattern in ("10111010000", "00001011101"):
                start = s.find(pattern)
                while start != -1:
                    score += 40
                    start = s.find(pattern, start + 1)
    for y in range(size - 1):
        for x in range(size - 1):
            if grid[y][x] == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, grid))
    return score + 10 * (abs(dark * 20 - size * size * 10) // (size * size))


def encode(text, mask=None):
    """The code's modules, rows of True (dark) and False, without the quiet border around it."""
    data = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    version = _version_for(len(data))
    size = version * 4 + 17
    grid = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(x, y, dark):
        grid[y][x] = dark
        fixed[y][x] = True
    for i in range(size):               # timing
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):          # the three finders and the light line round them
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    places = _ALIGN[version]
    for i, ay in enumerate(places):
        for j, ax in enumerate(places):
            if (i, j) in ((0, 0), (0, len(places) - 1), (len(places) - 1, 0)):
                continue                # (where a finder is)
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def format_bits(m):
        bits = _M << 3 | m
        rem = bits
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (bits << 10 | rem) ^ 0x5412
        bit = lambda i: (bits >> i) & 1 == 1
        for i in range(6):
            put(8, i, bit(i))
        put(8, 7, bit(6))
        put(8, 8, bit(7))
        put(7, 8, bit(8))
        for i in range(9, 15):
            put(14 - i, 8, bit(i))
        for i in range(8):
            put(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            put(8, size - 15 + i, bit(i))
        put(8, size - 8, True)          # the dark module
    format_bits(0)                      # (its places taken now; drawn again with the mask chosen)
    if version >= 7:
        rem = version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = version << 12 | rem
        for i in range(18):
            a, b = size - 11 + i % 3, i // 3
            put(a, b, (bits >> i) & 1 == 1)
            put(b, a, (bits >> i) & 1 == 1)

    words = _codewords(data, version)
    i, right = 0, size - 1
    while right >= 1:                   # two columns at a time, up then down, from the bottom right
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not fixed[y][x] and i < len(words) * 8:
                    grid[y][x] = (words[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2

    def masked(m):
        out = [[grid[y][x] != (not fixed[y][x] and _mask(m, x, y)) for x in range(size)] for y in range(size)]
        saved = [row[:] for row in grid]
        grid[:] = out
        format_bits(m)
        out = [row[:] for row in grid]
        grid[:] = saved
        return out
    if mask is None:
        return min((masked(m) for m in range(8)), key=_penalty)
    return masked(mask)


def png(text, scale=8, border=4):
    """The code as a black-on-white PNG, `scale` pixels a module, with the quiet border the standard asks for."""
    modules = encode(text)
    side = (len(modules) + 2 * border) * scale
    rows = []
    for y in range(side):
        my = y // scale - border
        line = bytearray(b"\x00")        # (no filter)
        for x in range(side):
            mx = x // scale - border
            dark = 0 <= my < len(modules) and 0 <= mx < len(modules) and modules[my][mx]
            line.append(0 if dark else 255)
        rows.append(bytes(line))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
