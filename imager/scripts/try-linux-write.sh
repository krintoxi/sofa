#!/bin/bash
# Tries `edgeflash --disks` and `--write` for real, in a virtual PC only: it stops unless this is a QEMU machine and the
# disks are QEMU's own. The machine needs a removable USB stick (8 GB, serial GOOD1) and a USB hard drive (removable=off,
# serial FIXED1), and is thrown away after. README, "On Windows and Linux", says how to start one.
#
#   sudo scripts/try-linux-write.sh path/to/edgeflash
set -u
E=$(realpath "${1:?which edgeflash}")
die() { echo "STOPPED: $*"; exit 3; }
[ "$(id -u)" = 0 ] || die "run it with sudo"
command -v eject >/dev/null || die "it needs the eject package, to put the stick back in"
grep -qi qemu /sys/class/dmi/id/sys_vendor 2>/dev/null || die "this isn't a QEMU virtual PC"
find_disk() {
  for d in /sys/block/sd*; do
    [ -e "$d" ] && grep -q "$1" <(udevadm info -q property -p "$d" | grep ID_SERIAL) &&
      grep -q QEMU "$d/device/vendor" && basename "$d" && return
  done
  return 1
}
STICK=$(find_disk GOOD1) || die "no QEMU stick with serial GOOD1"
FIXED=$(find_disk FIXED1) || die "no QEMU drive with serial FIXED1"
W=$(mktemp -d); trap 'umount /media/ef 2>/dev/null; swapoff -a; rm -rf "$W" /media/ef' EXIT
passed=0; failed=0
ok() { if [ "$2" = "$3" ]; then passed=$((passed+1)); echo "  ok    $1"; else failed=$((failed+1)); echo "  WRONG $1: $2, expected $3"; fi; }
says() { if grep -qF -- "$2" "$W/out"; then passed=$((passed+1)); echo "  ok    says: $2"; else failed=$((failed+1)); echo "  WRONG $1: it doesn't say \"$2\":"; cat "$W/out"; fi; }
run() { "$E" "$@" >"$W/out" 2>&1; }
putback() { eject -t /dev/$STICK; sleep 1; blockdev --getsize64 /dev/$STICK >/dev/null || die "the stick didn't go back in"; }
sum() { dd if="$1" bs=1M iflag=direct,count_bytes count="$2" status=none | sha256sum | cut -d' ' -f1; }
stickputback() { eject -t /dev/$STICK; sleep 1; blockdev --getsize64 /dev/$STICK >/dev/null || die "the stick didn't go back in"; }
sum() { sum /dev/$STICK 67108864; }

echo "== what it lists"
run --disks; ok "--disks" $? 0; cat "$W/out"
says "the stick" "OFFERED  /dev/$STICK"
says "the USB hard drive" "refused  /dev/$FIXED"

# An image: 300 MB of noise with an MBR's mark, not a whole number of megabytes.
head -c 314573312 /dev/urandom > "$W/a.img"; printf '\x55\xaa' | dd of="$W/a.img" bs=1 seek=510 conv=notrunc status=none
printf '\x00\x00\x00\x00\x0c\x00\x00\x00\x00\x08\x00\x00\x00\x00\x08\x00' | dd of="$W/a.img" bs=1 seek=446 conv=notrunc status=none
SIZE=$(stat -c %s "$W/a.img"); SHA=$(sha256sum "$W/a.img" | cut -d' ' -f1)

echo "== a whole write"
python3 -c 'import resource, subprocess, sys
r = subprocess.run(sys.argv[2:]).returncode
print("peak memory", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, "KB", file=open(sys.argv[1], "w")); sys.exit(r)' \
  "$W/time" "$E" --write "$W/a.img" --to /dev/$STICK --yes >"$W/out" 2>&1
ok "--write" $? 0; tail -3 "$W/out"; cat "$W/time"
says "the checksum" "$SHA"
says "that it's ejected" "Ejected"; ok "it's out" "$(cat /sys/block/$STICK/size)" 0; putback
ok "what's on the stick is the image" "$(sum /dev/$STICK $SIZE)" "$SHA"

echo "== refused, with nothing written"
B=$(sticksum)
yes no | run --write "$W/a.img" --to /dev/$STICK; ok "nobody to ask" $? 2
runuser -u nobody -- "$E" --write debian --to /dev/$STICK --yes >"$W/out" 2>&1; ok "not as root" $? 1
run --write "$W/a.img" --to /dev/$FIXED --yes; ok "the USB hard drive" $? 1
run --write "$W/a.img" --to "$(findmnt -no SOURCE /)" --yes; ok "the system's partition" $? 1
run --write "$W/a.img" --to "/dev/$(lsblk -no PKNAME "$(findmnt -no SOURCE /)" | head -1)" --yes; ok "the system's disk" $? 1
ok "the stick is as it was" "$(sticksum)" "$B"
wipefs -qa /dev/$STICK; echo 'start=2048,size=2097152,type=83
start=2099200,size=1048576,type=82' | sfdisk -q /dev/$STICK; udevadm settle
mkfs.ext4 -qF /dev/${STICK}1; mkswap -q /dev/${STICK}2 >/dev/null
mkdir -p /srv/ef /media/ef
mount /dev/${STICK}1 /srv/ef; run --write "$W/a.img" --to /dev/$STICK --yes; ok "mounted as the system's" $? 1; says "why" "/srv/ef"; umount /srv/ef; rmdir /srv/ef
swapon /dev/${STICK}2; run --write "$W/a.img" --to /dev/$STICK --yes; ok "swap" $? 1; swapoff /dev/${STICK}2
mount /dev/${STICK}1 /media/ef; echo keep > /media/ef/note; ( cd /media/ef; sleep 60 ) & sleep 0.5
run --write "$W/a.img" --to /dev/$STICK --yes; ok "a volume in use" $? 1; says "why" "/media/ef"
kill %1 2>/dev/null; pkill -f 'sleep 60'; wait 2>/dev/null
umount /media/ef; mount -o ro /dev/${STICK}1 /media/ef
ok "still holds its file" "$(cat /media/ef/note)" keep; umount /media/ef

echo "== mounted where a desktop puts it: unmounted, then written"
mount /dev/${STICK}1 /media/ef; run --write "$W/a.img" --to /dev/$STICK --yes; ok "--write" $? 0
ok "unmounted" "$(findmnt -no TARGET /media/ef)" ""
putback
ok "what's on the stick is the image" "$(sum /dev/$STICK $SIZE)" "$SHA"

CARD=$(basename "$(ls -d /sys/block/mmcblk? 2>/dev/null | head -1)")
if [ -n "$CARD" ] && [ "$(cat /sys/block/$CARD/device/type)" = SD ]; then
  echo "== an SD card in a slot ($CARD)"
  run --write "$W/a.img" --to /dev/$CARD --yes; ok "--write" $? 0; tail -2 "$W/out"
  ok "what's on the card is the image" "$(sum /dev/$CARD $SIZE)" "$SHA"
else
  echo "== no SD card slot in this machine: not tried"
fi

echo "== stopped half-way: left blank, not half-written"
truncate -s 3000000000 "$W/big.img"; dd if="$W/a.img" of="$W/big.img" conv=notrunc status=none
"$E" --write "$W/big.img" --to /dev/$STICK --yes >"$W/out" 2>&1 & P=$!
for i in $(seq 100); do grep -q "Writing  1" "$W/out" && break; sleep 0.1; done
mount /dev/${STICK} /media/ef 2>/dev/null; ok "nobody can mount it meanwhile" $? 32
kill -INT $P; wait $P; ok "Ctrl-C" $? 130
ok "the first megabyte is empty" "$(sum /dev/$STICK 1048576)" "$(head -c 1048576 /dev/zero | sha256sum | cut -d' ' -f1)"

echo "== nothing left behind"
ok "temporary files" "$(find /tmp /var/tmp /root -newer "$W/a.img" -type f -not -path "$W/*" -not -path '*systemd*' 2>/dev/null | wc -l)" 0
ok "processes" "$(pgrep -xc edgeflash)" 0
echo "$passed right, $failed wrong"
[ $failed = 0 ]
