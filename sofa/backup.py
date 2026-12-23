"""Backups of Sofa's own data: accounts, watch progress, favorites and settings.

The media itself is not included (it's far too big, and it's yours to back up).
One file per backup, data/backups/sofa-backup-<date>.tar.gz, made daily at
`backup_time` and on request. Restore with `python3 sofa.py restore <file>`
while the server is stopped.
"""
import datetime
import hashlib
import io
import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
import time

from . import __version__, config, fileops, loops, store

FILES = ("config.json", "live.key")          # small files copied as they are


def folder():
    return os.path.join(config.DATA_DIR, "backups")


def make(reason="scheduled"):
    """Write a backup and prune old ones. Returns its path."""
    os.makedirs(folder(), exist_ok=True)
    os.chmod(folder(), 0o700)                  # backups hold password hashes
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    target = os.path.join(folder(), "sofa-backup-%s.tar.gz" % stamp)
    with tempfile.TemporaryDirectory() as tmp:
        snap = os.path.join(tmp, "sofa.db")
        src = sqlite3.connect(os.path.join(config.DATA_DIR, "sofa.db"), timeout=30)
        dst = sqlite3.connect(snap)
        with dst:
            src.backup(dst)                    # consistent copy while the server keeps running
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
        counts = {t: dst.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
                  for t in ("users", "progress", "live_favorites")}
        dst.execute("DELETE FROM probes")          # rebuildable cache; keeps the backup small
        if store.no_logs():                        # no logs: none in the backups either
            _strip_logs(dst)
        dst.commit()
        dst.execute("VACUUM")
        dst.close()
        src.close()
        if ok != "ok":
            raise RuntimeError("database check failed: %s" % ok)
        manifest = {"sofa_version": __version__, "made": int(time.time()), "reason": reason, "counts": counts,
                    "files": {}}
        tmp_target = target + ".part"
        try:
            with tarfile.open(tmp_target, "w:gz") as tar:
                for name, path in [("sofa.db", snap)] + [(f, os.path.join(config.DATA_DIR, f)) for f in FILES]:
                    if os.path.exists(path):
                        with open(path, "rb") as fh:
                            manifest["files"][name] = hashlib.sha256(fh.read()).hexdigest()
                        tar.add(path, arcname=name)
                data = json.dumps(manifest, indent=2).encode()
                info = tarfile.TarInfo("MANIFEST.json")
                info.size, info.mtime = len(data), int(time.time())
                tar.addfile(info, io.BytesIO(data))
            os.chmod(tmp_target, 0o600)
            os.replace(tmp_target, target)
        except BaseException:                     # (a full disk: the half of it doesn't stay, or the next try has less room still)
            if os.path.exists(tmp_target):
                os.remove(tmp_target)
            raise
    prune()
    store.log("backup", "Backed up accounts and watch history (%d people, %d progress entries)"
              % (counts["users"], counts["progress"]), {"file": os.path.basename(target), "reason": reason})
    return target


def _strip_logs(conn):
    """No activity, finished downloads and conversions, or sign-in addresses in a copy of the database."""
    conn.execute("PRAGMA secure_delete=ON")
    for sql in ("DELETE FROM activity", "UPDATE sessions SET ip = NULL, agent = NULL",
                "DELETE FROM downloads WHERE state NOT IN ('queued', 'working')",
                "DELETE FROM conversions WHERE state NOT IN ('queued', 'working')"):
        try:
            conn.execute(sql)
        except sqlite3.OperationalError:
            pass


def scrub_logs():
    """After "Wipe all logs": take the logs out of every backup too (and out of the copy a restore set aside),
    keeping everything else in them. Returns how many backups were cleaned."""
    done = 0
    for b in listing():
        with tempfile.TemporaryDirectory() as tmp:
            with tarfile.open(b["path"], "r:gz") as tar:
                names = tar.getnames()
                manifest = json.load(tar.extractfile("MANIFEST.json"))
                for name in names:
                    if name != "MANIFEST.json" and "/" not in name and not name.startswith("."):
                        with open(os.path.join(tmp, name), "wb") as fh:
                            fh.write(tar.extractfile(name).read())
            snap = os.path.join(tmp, "sofa.db")
            if not os.path.exists(snap):
                continue
            conn = sqlite3.connect(snap)
            _strip_logs(conn)
            conn.commit()
            conn.execute("VACUUM")
            conn.close()
            part = b["path"] + ".part"
            with tarfile.open(part, "w:gz") as tar:
                for name in manifest.get("files", {}):
                    path = os.path.join(tmp, name)
                    if os.path.exists(path):
                        with open(path, "rb") as fh:
                            manifest["files"][name] = hashlib.sha256(fh.read()).hexdigest()
                        tar.add(path, arcname=name)
                data = json.dumps(manifest, indent=2).encode()
                info = tarfile.TarInfo("MANIFEST.json")
                info.size, info.mtime = len(data), manifest.get("made") or int(time.time())
                tar.addfile(info, io.BytesIO(data))
            os.chmod(part, 0o600)
            os.replace(part, b["path"])
            os.utime(b["path"], (b["made"], b["made"]))
            done += 1
    for name in os.listdir(config.DATA_DIR):
        aside = os.path.join(config.DATA_DIR, name, "sofa.db")
        if name.startswith("pre-restore-") and os.path.isfile(aside):
            conn = sqlite3.connect(aside)
            _strip_logs(conn)
            conn.commit()
            conn.execute("VACUUM")
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
    return done


def prune():
    keep = int(config.get("backup_keep"))
    for old in listing()[keep:]:
        os.remove(old["path"])
    for name in os.listdir(folder()):                # halves an older Sofa left when a backup failed, or a power cut
        path = os.path.join(folder(), name)
        if name.startswith("sofa-backup-") and name.endswith(".part") and time.time() - os.path.getmtime(path) > 3600:
            os.remove(path)


def prune_updates(keep=2):
    """Once an update has proved itself: of the copies made before each one (Sofa's code, and data/ when it was updated
    with tools/update.sh), the newest `keep` stay. One came with every update and none ever went."""
    for kind in ("code-", "data-before-update-"):
        there = [os.path.join(folder(), n) for n in os.listdir(folder()) if n.startswith(kind) and n.endswith(".tar.gz")]
        for path in sorted(there, key=os.path.getmtime, reverse=True)[keep:]:
            os.remove(path)


def listing():
    try:
        names = sorted((n for n in os.listdir(folder()) if n.startswith("sofa-backup-") and n.endswith(".tar.gz")),
                       reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(folder(), n)
        out.append({"name": n, "path": p, "size": os.path.getsize(p), "made": int(os.path.getmtime(p))})
    return out


def restore(path):
    """Replace the current data with a backup. The current files are kept in data/pre-restore-<date>/."""
    with tarfile.open(path, "r:gz") as tar:
        manifest = json.load(tar.extractfile("MANIFEST.json"))
        aside = os.path.join(config.DATA_DIR, "pre-restore-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        os.makedirs(aside)
        for name in ("sofa.db", "sofa.db-wal", "sofa.db-shm") + FILES:
            p = os.path.join(config.DATA_DIR, name)
            if os.path.exists(p):
                fileops.move(p, os.path.join(aside, name))
        for name, digest in manifest["files"].items():
            data = tar.extractfile(name).read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError("%s in the backup is damaged" % name)
            with open(os.path.join(config.DATA_DIR, name), "wb") as fh:
                fh.write(data)
    return manifest, aside


def _due():
    hh, mm = (int(x) for x in str(config.get("backup_time")).split(":"))
    now = datetime.datetime.now()
    today = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    latest = listing()[:1]
    last = datetime.datetime.fromtimestamp(latest[0]["made"]) if latest else None
    return now >= today and (last is None or last < today)


def _loop():
    again = 0
    while True:
        try:
            if time.time() >= again and _due():
                make()
        except Exception as exc:
            again = time.time() + 3600               # (not every five minutes: a full disk isn't emptied that soon)
            store.log("error", "Backup failed, and is tried again in an hour: %s" % exc)
        loops.moving(within=300 + 3600)
        time.sleep(300)


def start():
    loops.start("backup", _loop)
