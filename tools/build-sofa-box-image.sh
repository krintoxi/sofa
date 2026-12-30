#!/bin/sh
# Make a Sofa box card: Raspberry Pi OS Lite (64-bit) with the Sofa box already set up, ready to write
# to a microSD card with Raspberry Pi Imager ("Use custom"). For a Pi 3, 4 or 5.
#
#   sudo tools/build-sofa-box-image.sh [OUT_DIR] [--sofa http://192.168.1.20:8090] [--base FILE_OR_URL]
#
#   --sofa   the Sofa computer's address, built in (it still looks for Sofa itself if that changes)
#   --base   another Raspberry Pi OS Lite image (.img or .img.xz, a file or an address) instead of the pinned one
#
# It's built on the Raspberry Pi OS pinned in tools/sofa-box-base-image.txt (a dated image and its SHA-256: it stops
# if the download isn't that image). The card's report lists every package on it with its version (dpkg-query -W).
#
# On Linux, as root. On an Arm computer (GitHub's ubuntu-24.04-arm, a Pi) it runs the Pi's own programs
# directly; elsewhere it needs qemu-user-static. GitHub builds it (.github/workflows/sofa-box-image.yml)
# and puts it on the releases page.
#
# On the card: Raspberry Pi OS's own login user (uid 1000, "pi"; Raspberry Pi Imager's settings give it
# your name and a password, and can turn SSH and Wi-Fi on), and "sofabox", which runs Sofa on the TV.
set -eu
OUT=out SOFA="" BASE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --sofa) SOFA="${2%/}"; shift ;;
    --base) BASE="$2"; shift ;;
    -*) echo "Unknown option: $1"; exit 1 ;;
    *) OUT="$1" ;;
  esac
  shift
done
[ "$(id -u)" = 0 ] || { echo "Run it with sudo."; exit 1; }
for t in curl xz parted losetup resize2fs e2fsck sha256sum chroot; do
  command -v "$t" >/dev/null || { echo "Needs $t (apt install curl xz-utils parted e2fsprogs)."; exit 1; }
done
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VER="$(tr -d ' \n' < "$REPO/deploy/sofa-box/VERSION" 2>/dev/null || true)"   # Sofa Box OS's version, like 1.0.0
VER="${VER:-0.0.0}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
WORK="$(mktemp -d)"
ROOT="$WORK/root"
LOOP=""

cleanup() {
  set +e
  for m in run sys proc dev/pts dev boot/firmware; do mountpoint -q "$ROOT/$m" && umount -l "$ROOT/$m"; done
  mountpoint -q "$ROOT" && umount -l "$ROOT"
  [ -n "$LOOP" ] && losetup -d "$LOOP"
  rm -rf "$WORK"
}
trap cleanup EXIT INT TERM

echo "== Raspberry Pi OS Lite"
PIN="$REPO/tools/sofa-box-base-image.txt"       # the image the cards are built on, and its SHA-256
if [ -z "$BASE" ]; then
  BASE="$(sed -n 's/^url=//p' "$PIN" 2>/dev/null | head -n 1)"
  SUM="$(sed -n 's/^sha256=//p' "$PIN" 2>/dev/null | head -n 1)"
  case "$BASE" in https://*) ;; *) echo "No url= line in $PIN."; exit 1 ;; esac
  echo "$SUM" | grep -Eq '^[0-9a-f]{64}$' || { echo "No sha256= line (64 hex digits) in $PIN."; exit 1; }
  BUILT_ON="pinned in tools/sofa-box-base-image.txt"
else
  SUM="" BUILT_ON="not the pinned one: --base"
fi
case "$BASE" in
  http*)
    FINAL="$(curl -fsSIL -o /dev/null -w '%{url_effective}' "$BASE")"
    echo "   $FINAL"
    curl -fL --retry 3 -o "$WORK/base.img.xz" "$FINAL"
    if [ -z "$SUM" ] && curl -fsSL -o "$WORK/base.sha256" "$FINAL.sha256"; then SUM="$(cut -d' ' -f1 "$WORK/base.sha256")"; fi
    SRC="$WORK/base.img.xz" ;;
  *) SRC="$BASE" ;;
esac
if [ -n "$SUM" ]; then
  echo "$SUM  $SRC" | sha256sum -c - || { echo "Stopped: $(basename "${FINAL:-$SRC}") isn't the image with SHA-256 $SUM."; exit 1; }
else
  echo "   (no checksum to check it against)"
fi
case "$SRC" in
  *.xz) xz -dc "$SRC" > "$WORK/sofa-box.img" ;;
  *) cp "$SRC" "$WORK/sofa-box.img" ;;
esac

echo "== Room for the Sofa box (Chromium, mpv…)"
truncate -s +2G "$WORK/sofa-box.img"
parted -s "$WORK/sofa-box.img" resizepart 2 100%
LOOP="$(losetup -fP --show "$WORK/sofa-box.img")"
e2fsck -fy "${LOOP}p2" >/dev/null || true
resize2fs "${LOOP}p2" >/dev/null
mkdir -p "$ROOT"
mount "${LOOP}p2" "$ROOT"
mount "${LOOP}p1" "$ROOT/boot/firmware"
for m in dev dev/pts proc sys run; do mount --bind "/$m" "$ROOT/$m"; done
if [ "$(uname -m)" != aarch64 ]; then
  Q="$(command -v qemu-aarch64-static || true)"
  [ -n "$Q" ] || { echo "Not an Arm computer: needs qemu-user-static (apt install qemu-user-static binfmt-support)."; exit 1; }
  cp "$Q" "$ROOT/usr/bin/"
fi
cp --remove-destination /etc/resolv.conf "$ROOT/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"           # nothing starts while it's being built
chmod 755 "$ROOT/usr/sbin/policy-rc.d"

echo "== The Sofa box"
# how Raspberry Pi OS leaves Wi-Fi (switched off until a country is set), for the report
WIFI_BEFORE="$(grep -h '^WirelessEnabled' "$ROOT/var/lib/NetworkManager/NetworkManager.state" 2>/dev/null || echo 'no NetworkManager state')$(for f in "$ROOT"/var/lib/systemd/rfkill/*:wlan; do if [ -f "$f" ]; then printf ', rfkill %s=%s' "$(basename "$f")" "$(cat "$f")"; fi; done)"
mkdir -p "$ROOT/tmp/sofa/deploy"
cp -r "$REPO/deploy/sofa-box" "$ROOT/tmp/sofa/deploy/"
cp -r "$REPO/client" "$REPO/sofa" "$REPO/sofa.py" "$REPO/LICENSE" "$ROOT/tmp/sofa/"     # Sofa itself too, for "This box"
chroot "$ROOT" /bin/sh -eu -c "
  id -u sofa >/dev/null 2>&1 || getent passwd 1000 >/dev/null || useradd -m -u 1000 -s /bin/bash -G sudo,video,audio,input,netdev sofa
  id -u sofabox >/dev/null 2>&1 || useradd -m -s /bin/bash sofabox
  passwd -l sofabox >/dev/null
  systemctl disable userconfig.service 2>/dev/null || true       # no 'new user name?' questions on the TV
  echo sofabox > /etc/hostname
  sed -i 's/\\braspberrypi\\b/sofabox/g' /etc/hosts
  SOFA_BOX_USER=sofabox sh /tmp/sofa/deploy/sofa-box/install.sh --image $SOFA
  update-initramfs -u -k all >/dev/null 2>&1 || true              # the boot screen from the very start
  apt-get clean
  rm -rf /tmp/sofa /var/lib/apt/lists/*
"
echo "== What's on the card"
REPORT="$WORK/report.txt"
chroot "$ROOT" /bin/sh -c '
  echo "Sofa Box OS: $(cat /usr/local/lib/sofa-box/VERSION 2>/dev/null || echo missing)"
  echo "Raspberry Pi OS: $(. /etc/os-release; echo "$PRETTY_NAME")"
  dpkg-query -W -f="\${Package} \${Version}\n" cage chromium mpv plymouth plymouth-label python3 python3-pil python3-evdev \
    pipewire-pulse network-manager dnsmasq-base rfkill iw systemd-zram-generator zram-tools udisks2 ffmpeg eject libdvdnav4 libbluray2 \
    cloud-init userconf-pi raspberrypi-sys-mods netplan.io rpi-preseed \
    2>/dev/null | sed "s/^/  /"
  echo "Wi-Fi at the first start: $(grep -h "^WirelessEnabled" /var/lib/NetworkManager/NetworkManager.state 2>/dev/null || echo "no NetworkManager state (on)")$(for f in /var/lib/systemd/rfkill/*:wlan; do if [ -f "$f" ]; then printf ", rfkill %s=%s" "$(basename "$f")" "$(cat "$f")"; fi; done)"
  echo "Sofa on the box (This box): $(cat /usr/local/lib/sofa-box/sofa-server/sofa/__init__.py 2>/dev/null | grep -o "__version__ = .*" || echo missing)"
  echo "Services: $(for s in sofa-box sofa-box-agent sofa-box-input sofa-box-cec sofa-box-tune; do printf "%s=%s " $s "$(systemctl is-enabled $s 2>/dev/null)"; done)"
  echo "Starts into: $(systemctl get-default), a login on the TV (getty@tty1): $(systemctl is-enabled getty@tty1 2>/dev/null)"
  echo "Boot screen: $(plymouth-set-default-theme 2>/dev/null)  initramfs: $(ls /boot/firmware/initramfs* 2>/dev/null | xargs -n1 basename 2>/dev/null | tr "\n" " ")"
  echo "Users: $(getent passwd 1000 | cut -d: -f1) (uid 1000), sofabox ($(id -nG sofabox | tr " " ","))"
  echo "sudo for the settings: $(visudo -cf /etc/sudoers.d/sofa-box >/dev/null 2>&1 && echo ok || echo MISSING)"
  echo "cmdline.txt: $(cat /boot/firmware/cmdline.txt)"
  echo "config.txt changes: $(diff /boot/firmware/config.txt.before-sofa-box /boot/firmware/config.txt | grep "^[<>]" | tr "\n" " ")"
  echo "Box files: $(ls /usr/local/lib/sofa-box /usr/local/lib/sofa-box/fonts | tr "\n" " ")"
  echo "Space: $(df -h / | tail -n 1 | awk "{print \$3\" used, \"\$4\" free\"}")"
' > "$REPORT" 2>&1 || true
echo "Wi-Fi as Raspberry Pi OS left it: $WIFI_BEFORE" >> "$REPORT"
echo "Built on: $(basename "${FINAL:-$SRC}"), SHA-256 ${SUM:-not checked} ($BUILT_ON)" >> "$REPORT"
# Every package on the card with its exact version: install.sh gets them from apt on the day of the build, so two
# cards of one commit can differ there, and this says how.
chroot "$ROOT" dpkg-query -W -f='${db:Status-Abbrev} ${binary:Package} ${Version}\n' 2>/dev/null \
  | awk '$1 == "ii" { print "  " $2 " " $3 }' > "$WORK/packages.txt" || true
# Games whose own data isn't free software ("free": false in deploy/sofa-box/home/credits.json) are only ever
# installed on a box, when someone asks for one in Games: a card with one of them on it isn't made.
NONFREE="$(chroot "$ROOT" python3 -c 'import json; print(" ".join(p for g in json.load(open("/usr/local/lib/sofa-box/home/credits.json"))["groups"] for x in g["parts"] if x.get("game") and x.get("free") is False for p in x["packages"]))')"
[ -n "$NONFREE" ] || { echo "home/credits.json names no games whose data isn't free: is it on the card?"; exit 1; }
for p in $NONFREE; do
  if chroot "$ROOT" dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q " installed$"; then
    echo "$p is on the card: its data isn't free software, so only a box installs it, when someone asks."; exit 1
  fi
done
echo "Not on the card (their data isn't free; a box installs them when asked): $NONFREE" >> "$REPORT"
cat "$REPORT"
echo "Packages: $(wc -l < "$WORK/packages.txt" | tr -d ' '), each with its version in the card's report"
rm -f "$ROOT/usr/sbin/policy-rc.d" "$ROOT/usr/bin/qemu-aarch64-static"
cat > "$ROOT/boot/firmware/sofa-box.txt" <<EOF
Sofa Box OS $VER card, made $(date -u +%Y-%m-%d) from $(basename "${FINAL:-$SRC}").
Sofa: ${SOFA:-found on the home network by itself}
Check it over SSH: sofa-box doctor
EOF
sync

echo "== Blanking the empty space"
# Files made and deleted while building (packages' downloads, each earlier start-up file) leave their bytes behind in
# the free space, and those were packed too: about half a gigabyte of a 1.4 GB download. fstrim gives the free space
# back to the image file, where it reads as blanks. Only free space: nothing on the card changes.
EMPTY="blank"
for m in boot/firmware .; do
  fstrim -v "$ROOT/$m" || EMPTY="NOT blanked (this computer's disk can't do it): the download is bigger than it needs to be"
done
echo "Empty space on the card: $EMPTY" >> "$REPORT"

NAME="sofa-box-os-$VER"
echo "== Packing $NAME.img.xz"
cleanup_mounts() {
  for m in run sys proc dev/pts dev boot/firmware; do umount "$ROOT/$m"; done
  umount "$ROOT"
  e2fsck -fy "${LOOP}p2" >/dev/null || true
  losetup -d "$LOOP"
  LOOP=""
}
cleanup_mounts
xz -T0 -6 -c "$WORK/sofa-box.img" > "$OUT/$NAME.img.xz"
(cd "$OUT" && sha256sum "$NAME.img.xz" > "$NAME.img.xz.sha256")
{ cat "$REPORT"; echo "Card: $NAME.img.xz, $(du -h "$OUT/$NAME.img.xz" | cut -f1) packed, $(du -h --apparent-size "$WORK/sofa-box.img" | cut -f1) written"
  echo; echo "== Packages on the card ($(wc -l < "$WORK/packages.txt" | tr -d ' ')), with their versions (dpkg-query -W)"; cat "$WORK/packages.txt"; } > "$OUT/$NAME-report.txt"
ls -lh "$OUT/$NAME.img.xz"
echo "Write it to a card with Raspberry Pi Imager: Choose OS -> Use custom -> $NAME.img.xz"
