"""Updating Sofa itself from GitHub, without touching anything that's yours.

What an update replaces: Sofa's own code (sofa/, client/, deploy/, tools/, docs/,
sofa.py, README). What it never touches: your shows, movies and music (they live
outside this folder), and data/ (accounts, watch history, settings, artwork
cache) and vendor/ (a home-built ffmpeg).

Before updating, Sofa makes its usual backup of data/ and a copy of the current
code (data/backups/code-<version>-<date>.tar.gz), so an update can always be
undone. If the new code doesn't even compile, the old code is put back.

A downloaded version is copied beside the old code first and switched in by renames (sofa/swap.py), and the old
code is let go only once the new one has passed a test start; a power cut part way leaves the old one, whole.

Installs made with `git clone` update with git (local edits are stashed, not lost);
others download the newest version as a .tar.gz from GitHub.
"""
import datetime
import io
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request

from . import __version__, backup, config, loops, net, store, swap

CODE = ("sofa", "client", "deploy", "tools", "docs", "integrations", "roku", "sofa.py", "README.md", "LICENSE",
        "NOTICE", "TRADEMARKS.md", ".gitignore")                                  # (PARTS in tools/update.sh: the same list)
NEVER = ("data", "vendor", ".git")
STAMP_FILE = os.path.join(config.DATA_DIR, "installed-commit")
CHECK_EVERY = 12 * 3600
WATCH_FILE = os.path.join(config.DATA_DIR, "update-check.json")        # see watch_update() in sofa.py
ROLLED_BACK = os.path.join(config.DATA_DIR, "update-rolled-back.json")
AGENT = {"User-Agent": "Sofa updater (https://github.com/krintoxi/sofa)"}

_state = {"checked": 0, "running": False, "step": None, "error": None, "done": None}
_lock = threading.Lock()

# Sofa from a container image (the Dockerfile sets SOFA_CONTAINER to the image's name): its code isn't swapped in
# place, a new image is pulled instead, and the page says so.
PULL = "docker compose pull && docker compose up -d"


def in_container():
    return bool(os.environ.get("SOFA_CONTAINER"))


def container_note():
    return ("This Sofa runs from a container image (%s), so it isn't updated in place: on the computer that runs "
            "Docker, pull the new image and start it again:  %s" % (os.environ.get("SOFA_CONTAINER") or "Docker", PULL))


def _repo():
    return config.get("update_repo"), config.get("update_branch")


def repo_name():
    return _repo()[0] or "krintoxi/sofa"


def _get(url, timeout=20):
    with net.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
        return r.read()


def _git(*args, timeout=120):
    return subprocess.run(["git", "-C", config.APP_DIR] + list(args), capture_output=True, text=True, timeout=timeout)


def is_git_install():
    return os.path.isdir(os.path.join(config.APP_DIR, ".git")) and shutil.which("git") is not None


def local_commit():
    from . import slow                  # asked by every Server page status: git once a minute is plenty
    return slow.cached("git-commit", 60, _local_commit)


def _commit_date(mine, s):
    """When the commit Sofa runs was made: from git, or GitHub's answer when it's the newest one."""
    if not mine:
        return None
    if is_git_install():
        from . import slow
        r = slow.cached("git-commit-date", 60, lambda: _git("show", "-s", "--format=%cI", "HEAD"))
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return s.get("latest_date") if s.get("latest_commit") == mine else None


def _installed_at():
    """When this copy was put in place by an update (a download; a git clone says when its commit was made)."""
    try:
        return int(os.path.getmtime(STAMP_FILE)) if not is_git_install() else None
    except OSError:
        return None


def _box_os():
    """The Sofa Box OS version this Sofa hands to boxes (deploy/sofa-box)."""
    try:
        with open(os.path.join(config.APP_DIR, "deploy", "sofa-box", "VERSION"), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def _local_commit():
    if is_git_install():
        r = _git("rev-parse", "HEAD")
        if r.returncode == 0:
            return r.stdout.strip()
    try:
        with open(STAMP_FILE) as f:
            return f.read().strip() or None
    except OSError:
        pass
    sha = (os.environ.get("SOFA_COMMIT") or "").strip()            # an image: the commit it was built from
    return sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")[:3])


def check(force=False):
    """What's on GitHub compared with what's running. Cached for 12 hours unless forced."""
    with _lock:
        fresh = not force and time.time() - _state["checked"] < CHECK_EVERY and "latest" in _state
    if fresh:                   # (status() takes the lock itself: called with it held, this thread waited on itself
        return status()         # for ever, and with it every Server page, which shows the update's status)
    repo, branch = _repo()
    info = {"error": None}
    if net.offline_mode():
        with _lock:
            _state.update(error="Sofa is set to work offline, so it doesn't look for updates (Server, Settings, Privacy).",
                          checked=int(time.time()))
        return status()
    try:
        commit = json.loads(_get("https://api.github.com/repos/%s/commits/%s" % (repo, branch)))
        info["latest_commit"] = commit["sha"]
        info["latest_date"] = commit["commit"]["committer"]["date"]
        info["latest_message"] = commit["commit"]["message"].split("\n", 1)[0][:140]
    except Exception as exc:
        info["error"] = "Couldn't reach GitHub (%s)." % str(exc)[:120]
    try:
        text = _get("https://raw.githubusercontent.com/%s/%s/sofa/__init__.py" % (repo, branch)).decode()
        m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
        info["latest"] = m.group(1) if m else None
    except Exception as exc:
        info["latest"] = None
        info["error"] = info["error"] or "Couldn't reach GitHub (%s)." % str(exc)[:120]
    with _lock:
        _state.update(info, checked=int(time.time()))
    return status()


def status():
    with _lock:
        s = dict(_state)
    mine = local_commit()
    newer_version = bool(s.get("latest")) and _vtuple(s["latest"]) > _vtuple(__version__)
    other_commit = bool(s.get("latest_commit")) and bool(mine) and s["latest_commit"] != mine
    s.update(current=__version__, commit=mine, commit_date=_commit_date(mine, s), installed_at=_installed_at(),
             box_os=_box_os(), container=os.environ.get("SOFA_CONTAINER") or False,
             method="image" if in_container() else "git" if is_git_install() else "download",
             available=newer_version or other_commit or (not mine and bool(s.get("latest_commit"))
                                                         and _vtuple(s.get("latest")) >= _vtuple(__version__)),
             repo="%s@%s" % _repo())
    if s.get("latest") and _vtuple(s["latest"]) < _vtuple(__version__):
        s["available"] = False          # running something newer than GitHub (a development copy)
    try:
        with open(ROLLED_BACK, encoding="utf-8") as f:
            rb = json.load(f)
        if time.time() - rb.get("at", 0) < 7 * 86400:
            s["rolled_back"] = "Sofa %s kept stopping right after the update, so Sofa went back to %s by itself. " \
                "Nothing of yours was changed." % (rb.get("to") or "(new)", rb.get("back_to") or "the version before")
    except (OSError, ValueError):
        pass
    return s


def confirm_update():
    """The new version has run for a while: the update is good (sofa.py serve calls this)."""
    if os.path.exists(WATCH_FILE):
        try:
            os.remove(WATCH_FILE)
            store.log("update", "Sofa %s is up and running." % __version__)
        except OSError:
            pass
    if os.path.exists(ROLLED_BACK):
        try:
            with open(ROLLED_BACK, encoding="utf-8") as f:
                rb = json.load(f)
            if not rb.get("logged"):
                store.log("update", "Sofa %s kept stopping right after an update, so it went back to %s by itself."
                          % (rb.get("to") or "(new)", rb.get("back_to") or "the version before"))
                rb["logged"] = True
                with open(ROLLED_BACK, "w", encoding="utf-8") as f:
                    json.dump(rb, f)
        except (OSError, ValueError):
            pass
    try:
        if not os.path.exists(WATCH_FILE):
            backup.prune_updates()
    except OSError:
        pass


# ---------------------------------------------------------------- doing it

def _step(text):
    with _lock:
        _state["step"] = text
    store.log("update", text)


def _snapshot_code():
    """data/backups/code-<version>-<date>.tar.gz: today's code, so the update can be undone."""
    os.makedirs(backup.folder(), exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    path = os.path.join(backup.folder(), "code-%s-%s.tar.gz" % (__version__, stamp))
    with tarfile.open(path, "w:gz") as tar:
        for name in CODE:
            p = os.path.join(config.APP_DIR, name)
            if os.path.exists(p):
                tar.add(p, arcname=name, filter=lambda t: None if "__pycache__" in t.name else t)
    return path


def _restore_code(snapshot):
    """The code from a saved copy, switched in by renames like an update."""
    with tempfile.TemporaryDirectory(dir=config.APP_DIR, prefix=".sofa-restore-") as tmp:
        with tarfile.open(snapshot) as tar:
            _check_members(tar)
            tar.extractall(tmp)
        swap.replace_with(config.APP_DIR, tmp, [n for n in CODE if n not in NEVER and os.path.lexists(os.path.join(tmp, n))])


def _check_members(tar):
    for m in tar.getmembers():
        if m.name.startswith("/") or ".." in m.name.split("/") or m.issym() or m.islnk():
            raise RuntimeError("the download looks wrong (unsafe paths); nothing was changed")


def _new_version():
    try:
        with open(os.path.join(config.APP_DIR, "sofa", "__init__.py"), encoding="utf-8") as f:
            return re.search(r'__version__ = "([^"]+)"', f.read()).group(1)
    except (OSError, AttributeError):
        return None


def _selftest():
    """Start the new version's parts once, on the side, while this one keeps running."""
    try:
        r = subprocess.run([sys.executable, os.path.join(config.APP_DIR, "sofa.py"), "selftest"], capture_output=True,
                           text=True, timeout=300, cwd=config.APP_DIR)
    except subprocess.TimeoutExpired:
        raise RuntimeError("the new version didn't finish its test start within five minutes")
    if r.returncode != 0 or "SELFTEST OK" not in r.stdout:
        lines = (r.stderr or r.stdout).strip().splitlines()
        raise RuntimeError("the new version didn't start in a test run: %s" % (lines[-1] if lines else "no answer")[:240])


def _go_back(snapshot, before):
    if is_git_install():
        if before:
            _git("reset", "--hard", before)
        return
    try:
        swap.undo(config.APP_DIR)                     # (nothing to undo when it stopped before the switch)
        swap.commit(config.APP_DIR)                   # (and the staged copy cleared away)
    except Exception as exc:
        store.log("update", "Switching back by renames didn't work (%s); unpacking the saved copy." % exc)
        _restore_code(snapshot)


def _compiles(root=None):
    root = root or config.APP_DIR
    for d, _dirs, files in os.walk(os.path.join(root, "sofa")):
        for f in files:
            if f.endswith(".py"):
                py_compile.compile(os.path.join(d, f), doraise=True)
    py_compile.compile(os.path.join(root, "sofa.py"), doraise=True)


def _update_git():
    repo, branch = _repo()
    _step("Downloading the new version with git")
    r = _git("fetch", "https://github.com/%s.git" % repo, branch, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("git fetch failed: %s" % (r.stderr.strip() or r.stdout.strip())[-200:])
    if _git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        _git("stash", "push", "-m", "Local changes saved by the Sofa updater %s" % time.strftime("%Y-%m-%d %H:%M"))
        store.log("update", "Your own edits to Sofa's code were saved with 'git stash' (see 'git stash list').")
    before = _local_commit()
    r = _git("merge", "--ff-only", "FETCH_HEAD")
    if r.returncode != 0:
        r = _git("checkout", "-B", branch, "FETCH_HEAD")
        if r.returncode != 0:
            raise RuntimeError("git couldn't switch to the new version: %s" % r.stderr.strip()[-200:])
        store.log("update", "Moved to the GitHub version; the previous commit was %s." % (before or "?")[:10])


def _update_download():
    repo, branch = _repo()
    _step("Downloading the new version from GitHub")
    data = _get("https://codeload.github.com/%s/tar.gz/refs/heads/%s" % (repo, branch), timeout=600)
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            _check_members(tar)
            sha = tar_commit(tar) or _state.get("latest_commit")
            tar.extractall(tmp)
        top = [os.path.join(tmp, n) for n in os.listdir(tmp)]
        src = top[0] if len(top) == 1 and os.path.isdir(top[0]) else tmp
        if not os.path.isfile(os.path.join(src, "sofa.py")) or not os.path.isfile(os.path.join(src, "sofa", "__init__.py")):
            raise RuntimeError("the download doesn't look like Sofa; nothing was changed")
        _step("Copying the new version beside the old one")
        staged = swap.stage(config.APP_DIR, src, [n for n in CODE if n not in NEVER and os.path.lexists(os.path.join(src, n))])
    _step("Checking the new version")
    _compiles(staged)
    _step("Switching Sofa's code over (your media, accounts and settings stay as they are)")
    swap.swap(config.APP_DIR)
    return sha


def tar_commit(tar):
    """The commit a GitHub download is of: git archive writes it in the file's header (even when GitHub's API,
    asked which commit is newest, didn't answer)."""
    sha = (tar.pax_headers or {}).get("comment", "")
    return sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None


def _run():
    try:
        _step("Backing up accounts, watch history and settings")
        backup.make("before updating Sofa")
        snapshot, before, git = _snapshot_code(), _local_commit(), is_git_install()
        sha = None
        try:
            if git:
                _update_git()
                _step("Checking the new version")
                _compiles()
            else:
                sha = _update_download()
            _step("Starting the new version once on the side, to be sure it works")
            _selftest()
        except Exception:
            _go_back(snapshot, before)
            raise
        if not git:
            swap.commit(config.APP_DIR)                 # the new version works: the old one's copy is let go
            if sha:
                with open(STAMP_FILE, "w") as f:
                    f.write(sha)
        with open(WATCH_FILE, "w", encoding="utf-8") as f:     # after the switch: go back by itself if it keeps stopping
            json.dump({"from": __version__, "to": _new_version(), "commit": before if is_git_install() else None,
                       "snapshot": snapshot, "at": int(time.time()), "starts": 0}, f)
        try:
            os.remove(ROLLED_BACK)
        except OSError:
            pass
        with _lock:
            _state.update(done=int(time.time()), running=False, step="Restarting Sofa")
        store.log("update", "Sofa updated. Restarting.")
        threading.Timer(2.0, restart).start()
    except Exception as exc:
        with _lock:
            _state.update(running=False, error=str(exc)[:300], step=None)
        store.log("update", "The update didn't work, so the old version keeps running: %s" % str(exc)[:200])


def start_update():
    if in_container():
        raise RuntimeError(container_note())
    with _lock:
        if _state["running"]:
            return False
        _state.update(running=True, error=None, done=None, step="Starting")
    threading.Thread(target=_run, daemon=True, name="updater").start()
    return True


def restart():
    """Start this same process again with the new code (launchd/systemd see the same process carry on). Windows
    can't replace a process in place: there the Sofa app that started this one starts the next (sofa/windows.py)."""
    args = [os.path.join(config.APP_DIR, "sofa.py")] + sys.argv[1:]
    from . import dvr
    try:
        from . import awake, discovery, media
        discovery.stop()                      # the new process announces itself again
        awake.stop()
        # What's being recorded goes on in the next start (sofa/dvr.py: take_over). On a Mac or Linux the next start
        # ends whatever else this one left running (sofa/children.py); on Windows what's being watched stops here.
        for part in (dvr.hand_over, media.stop_all) if os.name == "nt" else (dvr.hand_over,):
            try:
                part()
            except Exception as exc:
                print("Before starting again, %s didn't work: %r" % (part.__name__, exc), flush=True)
        sys.stdout.flush()
        sys.stderr.flush()
    finally:
        if os.name == "nt":
            from . import windows
            windows.start_again(args)
        try:
            os.execv(sys.executable, [sys.executable] + args)
        except OSError:
            dvr.stay()                        # it didn't start again: this one carries on
            raise


def _loop():
    time.sleep(120)
    while True:
        try:
            s = check()
            if s.get("available"):
                store.log("update", "A new version of Sofa is available (%s). %s" % (
                    s.get("latest") or "newer", container_note() if in_container() else "Update it from the Server page."))
        except Exception:
            pass
        loops.moving(within=CHECK_EVERY + 3600)
        time.sleep(CHECK_EVERY)


def start():
    loops.start("update-check", _loop)
