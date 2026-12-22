#!/bin/sh
# Runs inside a test copy of a Sofa Box OS card (tools/boot-sofa-box-card.sh puts it there): the checks, each one line
# "SOFA-BOX-PROOF <what>: ok|fail <detail>" on the console, then "SOFA-BOX-PROOF done", and off. Never on a real box.
ROUNDS="${ROUNDS:-60}" LIB=/usr/local/lib/sofa-box STATE=/var/lib/sofa-box API=http://127.0.0.1:8091/box/api/shield
say() { echo "SOFA-BOX-PROOF $*"; }
check() { W="$1" D="$2"; shift 2; if "$@" >/dev/null 2>&1; then say "$W: ok $D"; else say "$W: fail $D"; fi; }
until_ok() { S="$1"; shift; E=$(( $(date +%s) + S )); until "$@" >/dev/null 2>&1; do [ "$(date +%s)" -lt "$E" ] || return 1; sleep 1; done; }
ask() { curl -fs -m 100 -H 'X-Sofa-Box: 1' -H 'Content-Type: application/json' ${1:+-d "$1"} "$API"; }
sites() { grep -c '^0\.0\.0\.0 ' /etc/hosts; }
out() { ! grep -q 'Sofa Shield' /etc/hosts; }
kept_out() { [ "$(getent ahostsv4 "$1" | awk 'NR == 1 { print $1 }')" = 0.0.0.0 ]; }
fine() { A="$(getent ahostsv4 "$1" | awk 'NR == 1 { print $1 }')"; [ -n "$A" ] && [ "$A" != 0.0.0.0 ]; }
is_on() { ask | grep -q '"on": true'; }
rss() { awk '/^VmRSS/ { print $2 }' "/proc/$(systemctl show -p MainPID --value sofa-box-agent)/status"; }
say "start: Sofa Box OS $(cat $LIB/VERSION), $(. /etc/os-release; echo "$PRETTY_NAME"), kernel $(uname -r), $(awk '/MemTotal/ { printf "%d MB", $2/1024 }' /proc/meminfo)"
check agent "the agent answers" until_ok 200 ask

# the first start: Raspberry Pi OS's own questions stay off
check questions "userconfig.service: $(systemctl is-enabled userconfig 2>&1), $(systemctl is-active userconfig)" \
  sh -c '! systemctl is-enabled -q userconfig && ! pgrep -f "[u]serconf-service"'
check screen "the TV is on $(cat /sys/class/tty/tty0/active)" grep -qx tty1 /sys/class/tty/tty0/active

# Sofa Shield
N="$(sites)"
check shield "$N sites kept out" test "$N" -gt 15000
check blocked "ad.doubleclick.net goes nowhere" kept_out ad.doubleclick.net
for H in github.com raw.githubusercontent.com deb.debian.org archive.raspberrypi.com; do check "reaches $H" "" until_ok 60 fine "$H"; done
check timer "every week" systemctl is-enabled -q sofa-box-shield.timer
check update "the weekly update" systemctl start sofa-box-shield.service
check "update's list" "$(sites) sites, $(cat $STATE/shield.day)" test "$(sites)" -gt 15000
ask '{"allow":"doubleclick.net"}' >/dev/null
check "let through" "ad.doubleclick.net" fine ad.doubleclick.net
ask '{"unallow":"doubleclick.net"}' >/dev/null; check "kept out again" "ad.doubleclick.net" kept_out ad.doubleclick.net
# switched off in Settings while the weekly update is fetching
systemctl start --no-block sofa-box-shield.service
until_ok 20 sh -c 'pgrep -f "[c]url .*raw.githubusercontent.com"'
T=$(date +%s); ask '{"on":false}' >/dev/null
check "off" "took $(( $(date +%s) - T )) s, the update $(systemctl is-active sofa-box-shield.service)" until_ok 5 out
until_ok 300 sh -c '[ "$(systemctl is-active sofa-box-shield.service)" != activating ]'
check "off through an update on its way" "$(sites) sites" out
ask '{"on":true}' >/dev/null
check "on again" "" until_ok 300 is_on

# the long run: sites let through and kept out again, asked how it is between; the same size after as before
size() { du -sk "$STATE" | cut -f1; }
some() { for I in $(seq "$1"); do ask '{"allow":"doubleclick.net"}'; ask '{"unallow":"doubleclick.net"}'; for J in 1 2 3 4 5; do ask; done; done >/dev/null; }
# (the agent grows while it warms up, for two or three minutes after a start: measured from when it has settled)
settled() { [ "$(cut -d. -f1 /proc/uptime)" -gt 180 ] || return 1; A=$(rss); sleep 15; D=$(( $(rss) - A )); [ ${D#-} -lt 200 ]; }
some 5
check settled "" until_ok 420 settled
M0=$(rss) S0=$(size) H0=$(stat -c %s /etc/hosts) T0=$(du -sk /tmp | cut -f1)
some "$ROUNDS"; MA=$(rss); some "$ROUNDS"; MB=$(rss); some "$ROUNDS"
M1=$(rss) S1=$(size) H1=$(stat -c %s /etc/hosts) T1=$(du -sk /tmp | cut -f1)
check "long run memory" "the agent, after each $ROUNDS rounds: $M0, $MA, $MB, $M1 KB" test $(( M1 - M0 )) -lt 2048
check "long run disk" "$STATE $S0 to $S1 KB, /etc/hosts $H0 to $H1 bytes, /tmp $T0 to $T1 KB" test "$S0 $H0" = "$S1 $H1" -a $(( T1 - T0 )) -lt 200
check "nothing left behind" "$(ls $STATE | tr '\n' ' ')" test -z "$(ls -d $STATE/*.work.* /etc/*.sofa-new 2>/dev/null)"
# for the record (no pass or fail: another kernel than the Pi's)
say "swap: $(swapon --show=NAME,TYPE,SIZE --noheadings | tr -s ' ' | tr '\n' ';'), zram's file on the card: $(cat /sys/block/zram0/backing_dev 2>/dev/null || echo unknown)"
say "/tmp: $(findmnt -no FSTYPE /tmp || echo on the card), apt's kept packages: $(du -sk /var/cache/apt/archives | cut -f1) KB, log: $(journalctl --disk-usage 2>/dev/null | grep -o '[0-9.]*[KMG]' | head -n 1)"
say "done"
sleep 1
systemctl poweroff --no-block
