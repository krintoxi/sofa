#!/usr/bin/env python3
"""Makes Tests/ImagerKitTests/Fixtures/edgeventure-os-shape-arm64.img.xz with the real `xz`.

A made-up disk with the shape of an EdgeVenture OS installed image and nothing in it: 4 MiB of zeros with a protective
MBR and a GPT whose two entries are named and typed as the real image's are (an EFI partition "esp", and "root" with
the Arm64 root type). The tests read its partition table through the unpacker; no system is on it.

    python3 imager/scripts/edgeventure-os-fixture.py        (needs xz on the PATH)
"""
import os
import struct
import subprocess
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "Tests", "ImagerKitTests", "Fixtures", "edgeventure-os-shape-arm64.img.xz")
SECTORS = 8192                                           # 4 MiB
ESP = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
ROOT_ARM64 = "B921B045-1DF0-41C3-AF44-4C6F280D3FAE"


def entry(kind, first, last, name):
    return (uuid.UUID(kind).bytes_le + bytes(16) + struct.pack("<QQQ", first, last, 0)
            + name.encode("utf-16le").ljust(72, b"\0"))


disk = bytearray(SECTORS * 512)
disk[446:462] = bytes([0, 0, 2, 0, 0xEE, 0xFF, 0xFF, 0xFF]) + struct.pack("<II", 1, SECTORS - 1)
disk[510:512] = b"\x55\xAA"
header = bytearray(92)
header[0:8] = b"EFI PART"
struct.pack_into("<IIIIQQQQ", header, 8, 0x00010000, 92, 0, 0, 1, SECTORS - 1, 2048, SECTORS - 34)
struct.pack_into("<QIII", header, 72, 2, 128, 128, 0)
disk[512:604] = header                                   # (no checksums: the reader doesn't use them)
disk[1024:1152] = entry(ESP, 2048, 4095, "esp")
disk[1152:1280] = entry(ROOT_ARM64, 4096, SECTORS - 34, "root")
packed = subprocess.run(["xz", "-6", "-c"], input=bytes(disk), stdout=subprocess.PIPE, check=True).stdout
with open(OUT, "wb") as f:
    f.write(packed)
print("%s: %d bytes packed, %d unpacked" % (os.path.basename(OUT), len(packed), len(disk)))
