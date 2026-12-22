#!/bin/sh
# Boot a Sofa Box OS Raspberry Pi card in QEMU on an Arm computer (a Mac, or Linux) and check it: its first start,
# Sofa Shield, and that nothing grows. The PC image's own test is tools/boot-sofa-box-vm.sh.
#
#   tools/boot-sofa-box-card.sh CARD.img[.xz] OUT_DIR [--box] [--cpu cortex-a53] [--timeout SECONDS] [--rounds N]
#
# --box: this checkout's helper and agent (deploy/sofa-box) go on the copy, to try a change before there's a card of it.
# --cpu cortex-a53: a Pi 3's processor, emulated (slow); otherwise this computer's own.
# --rounds N: the long run is three stretches of N rounds of a site let through and kept out again (60).
#
# QEMU's own Raspberry Pi 3 can't start this card, so it's QEMU's plain Arm board with Debian's cloud kernel in place of
# the Pi's, and 1 GB. The rest is the card's own: systemd, its settings, the agent. The TV's screen isn't checked
# (Chromium's sandbox doesn't start under that kernel), nor anything of the Pi's (its boot files, HDMI, Wi-Fi).
#
# Needs qemu-system-aarch64, e2fsprogs (debugfs), python3, curl and xz; no root. It works on a copy in OUT_DIR, which it
# removes with everything it fetched, and it stops its VM, however it ends. Kept: OUT_DIR/console-card.log.
set -eu
CARD="" OUT="" BOX="" CPU="" TIMEOUT=900 ROUNDS=60
while [ $# -gt 0 ]; do
  case "$1" in
    --box) BOX=1 ;;
    --cpu) CPU="$2"; shift ;;
    --timeout) TIMEOUT="$2"; shift ;;
    --rounds) ROUNDS="$2"; shift ;;
    -*) echo "Unknown option: $1"; exit 1 ;;
    *) if [ -z "$CARD" ]; then CARD="$1"; else OUT="$1"; fi ;;
  esac
  shift
done
[ -f "$CARD" ] && [ -n "$OUT" ] || { echo "tools/boot-sofa-box-card.sh CARD.img[.xz] OUT_DIR [--box] [--cpu cortex-a53]"; exit 1; }
PATH="$PATH:/opt/homebrew/opt/e2fsprogs/sbin:/usr/sbin:/sbin"
for t in qemu-system-aarch64 debugfs e2fsck python3 curl xz; do command -v "$t" >/dev/null || { echo "Needs $t."; exit 1; }; done
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"; LOG="$OUT/console-card.log"
WORK="$(mktemp -d "$OUT/work.XXXXXX")"; QEMU=""
cleanup() { [ -z "$QEMU" ] || kill "$QEMU" 2>/dev/null || true; rm -rf "$WORK"; }
trap cleanup EXIT
trap 'exit 1' INT TERM
sha512() { if command -v sha512sum >/dev/null; then sha512sum "$1"; else shasum -a 512 "$1"; fi | cut -d' ' -f1; }

echo "== Debian's kernel for a virtual Arm computer"
DEB=https://cloud.debian.org/images/cloud/trixie/latest T=debian-13-genericcloud-arm64.tar.xz
curl -fsSL -o "$WORK/deb.tar.xz" "$DEB/$T"
WANT="$(curl -fsSL "$DEB/SHA512SUMS" | awk -v t="$T" '$2 == t { print $1 }')"
[ -n "$WANT" ] && [ "$(sha512 "$WORK/deb.tar.xz")" = "$WANT" ] || { echo "Stopped: $T isn't what Debian's SHA512SUMS says."; exit 1; }
tar xJf "$WORK/deb.tar.xz" -C "$WORK" disk.raw; rm "$WORK/deb.tar.xz"
part() {                     # part IMAGE: its biggest partition's offset in bytes (GPT, or the card's MBR), and the MBR's id
  python3 - "$1" <<'PY'
import struct, sys
with open(sys.argv[1], "rb") as f:
    d = f.read(34 * 512)
sig = struct.unpack_from("<I", d, 440)[0]
if d[512:520] == b"EFI PART":
    parts = [struct.unpack_from("<QQ", d, 1024 + i * 128 + 32) for i in range(128)]
    parts = [(b - a, a) for a, b in parts if a]
else:
    parts = [struct.unpack_from("<II", d, 446 + i * 16 + 8)[::-1] for i in range(4)]
print(max(parts)[1] * 512, "%08x" % sig)
PY
}
set -- $(part "$WORK/disk.raw"); D="$WORK/disk.raw?offset=$1"
KV="$(debugfs -R "ls -p /usr/lib/modules" "$D" 2>/dev/null | awk -F/ '$6 ~ /arm64$/ { print $6 }' | tail -n 1)"
[ -n "$KV" ] || { echo "Stopped: no kernel in Debian's image."; exit 1; }
mkdir "$WORK/mods"
debugfs -R "dump /boot/vmlinuz-$KV $WORK/vmlinuz" "$D" 2>/dev/null
debugfs -R "dump /boot/initrd.img-$KV $WORK/initrd" "$D" 2>/dev/null
debugfs -R "rdump /usr/lib/modules/$KV $WORK/mods" "$D" 2>/dev/null
[ -s "$WORK/vmlinuz" ] && [ -s "$WORK/initrd" ] && [ -s "$WORK/mods/$KV/modules.dep" ] || { echo "Stopped: couldn't take the kernel out of Debian's image."; exit 1; }
rm "$WORK/disk.raw"

echo "== A copy of $(basename "$CARD"), with the test's service in it"
case "$CARD" in *.xz) xz -dc "$CARD" > "$WORK/card.img" ;; *) cp "$CARD" "$WORK/card.img" ;; esac
set -- $(part "$WORK/card.img"); R="$WORK/card.img?offset=$1" ID="$2"
cat > "$WORK/proof.service" <<UNIT
[Unit]
Description=Sofa box: the card's test (only on a test copy)
After=sofa-box-agent.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
Environment=ROUNDS=$ROUNDS
ExecStart=/bin/sh /usr/local/lib/sofa-box/card-proof.sh
StandardOutput=journal+console
StandardError=journal+console
TimeoutStartSec=$TIMEOUT
UNIT
python3 - "$WORK" "$HERE" "$BOX" > "$WORK/put" <<'PY'
import os, sys
work, tools, box = sys.argv[1:]
lib, units = "/usr/local/lib/sofa-box", "/etc/systemd/system"
def put(src, to, mode):
    print("rm %s\nwrite %s %s\nset_inode_field %s mode %s\nset_inode_field %s uid 0\nset_inode_field %s gid 0" % (to, src, to, to, mode, to, to))
base = "/usr/lib/modules"
for d, ds, fs in os.walk(os.path.join(work, "mods")):
    rel = os.path.relpath(d, os.path.join(work, "mods"))
    to = base if rel == "." else base + "/" + rel
    for x in ds:
        print("mkdir %s/%s" % (to, x))
    for f in fs:
        print("write %s %s/%s" % (os.path.join(d, f), to, f))
put(os.path.join(tools, "sofa-box-card-proof.sh"), lib + "/card-proof.sh", "0100755")
put(os.path.join(work, "proof.service"), units + "/sofa-box-card-proof.service", "0100644")
print("symlink %s/multi-user.target.wants/sofa-box-card-proof.service %s/sofa-box-card-proof.service" % (units, units))
if box:
    for f in ("sofa-box", "sofa-box-agent.py", "boxos.py", "VERSION"):
        put(os.path.join(os.path.dirname(tools), "deploy", "sofa-box", f), lib + "/" + f, "0100644" if f == "VERSION" else "0100755")
PY
debugfs -w -f "$WORK/put" "$R" > "$WORK/put.log" 2>&1
e2fsck -fn "$R" > "$WORK/fsck.log" 2>&1 || { echo "Stopped: the copy's file system isn't right:"; tail -n 5 "$WORK/fsck.log"; exit 1; }
debugfs -R "cat /usr/local/lib/sofa-box/card-proof.sh" "$R" 2>/dev/null | cmp -s - "$HERE/sofa-box-card-proof.sh" || { echo "Stopped: the test isn't on the copy."; exit 1; }
rm -rf "$WORK/mods"

ACCEL="tcg,thread=multi"
if [ -z "$CPU" ]; then
  CPU=max
  case "$(uname -s) $(uname -m)" in
    "Darwin arm64") ACCEL=hvf CPU=host ;;
    "Linux aarch64") [ ! -w /dev/kvm ] || ACCEL=kvm CPU=host ;;
  esac
fi
echo "== QEMU ($CPU, $ACCEL, 4 cores, 1 GB)"
: > "$LOG"
qemu-system-aarch64 -M virt -accel "$ACCEL" -cpu "$CPU" -smp 4 -m 1024 -kernel "$WORK/vmlinuz" -initrd "$WORK/initrd" \
  -append "root=PARTUUID=$ID-02 rootfstype=ext4 rw console=ttyAMA0 plymouth.enable=0" \
  -drive "file=$WORK/card.img,if=virtio,format=raw" -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
  -device virtio-gpu-pci -device qemu-xhci -device usb-kbd -display none -serial "file:$LOG" -monitor none -no-reboot &
QEMU=$!
END=$(( $(date +%s) + TIMEOUT ))
while kill -0 "$QEMU" 2>/dev/null && [ "$(date +%s)" -lt "$END" ]; do sleep 2; done
echo "== What the box said"
grep -a -o 'SOFA-BOX-PROOF .*' "$LOG" | tr -d '\r' || echo "(nothing: it never got that far; see $LOG)"
FAILS="$(grep -a -c 'SOFA-BOX-PROOF .*: fail' "$LOG" || true)"
if grep -aq 'SOFA-BOX-PROOF done' "$LOG" && [ "$FAILS" = 0 ]; then echo "Every check passed."
else echo "Not proven: $FAILS failed, finished: $(grep -aq 'SOFA-BOX-PROOF done' "$LOG" && echo yes || echo no). See $LOG."; exit 1; fi
