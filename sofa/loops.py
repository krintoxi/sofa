"""Background loops that come back when they die, and a check that they're still moving.

Sofa does its steady work in loops that run as long as it does: answering TVs that search the network, converting,
copies made ahead, Live TV, backups, the HTTPS listener and more. A loop that meets an error it doesn't catch used to
end there, quietly, until Sofa was restarted (on a household's iMac the loop that answers TVs and boxes ended for four
days: nothing found Sofa). Each loop is started here instead: when one ends with an error it starts again, after a
minute the first time and longer each time it ends again soon after (up to an hour), so one that fails every time
never keeps the computer busy. An error is written to the activity list once, not again until it changes; the Server
page's health check counts how often each loop came back. A loop that returns on purpose stays ended.

A loop can also get stuck without ending: waiting on a drive or a website that never answers, or an ffmpeg that
stopped making progress. Each loop says when it moves on (moving(within=...)): the longest it may take before it
says so again, its rest and its work together. Once a minute Sofa looks: a loop past its time is written to the
activity list once (where it waits goes in the server's log), and again when it moves. Nothing is started in its
place: a stuck thread can't be stopped from outside, and a second converter beside one that wakes up again would
write the same file twice. A loop that never says so (one that waits for searches, or the HTTPS listener) isn't
judged. When the computer slept, or was too busy for Sofa to look, every loop's time moves on by as long.
"""
import os
import sys
import threading
import time
import traceback

FIRST_WAIT = 60          # seconds before the first new start
MOST_WAIT = 3600         # the longest wait between starts
SETTLED = 600            # a loop that ran this long before ending again starts again after FIRST_WAIT
CHECK_EVERY = 60         # how often the loops are looked at
WORK = 2 * 3600          # the longest one piece of heavy work (a conversion's step, a scan) goes without moving on

_lock = threading.Lock()
_came_back = {}          # name -> {"times", "error", "at"}
_due = {}                # name -> (by when it says it moves again, how long it gave itself)
_stuck = {}              # name -> when it was found past its time
_threads = {}            # name -> its thread's ident (for where it waits)
_here = threading.local()  # .name in a loop's own thread
_sleep = [time.sleep]    # (tests stand in for these)
_clock = [time.time]


def start(name, target, *args, **kwargs):
    """Run target(*args, **kwargs) in its own background thread, started again whenever it ends with an error."""
    t = threading.Thread(target=_keep, args=(name, target, args, kwargs), daemon=True, name=name)
    t.start()
    return t


def _keep(name, target, args, kwargs):
    _here.name = name
    _threads[name] = threading.get_ident()
    wait = FIRST_WAIT
    try:
        while True:
            began = time.time()
            try:
                target(*args, **kwargs)
                return                                   # ended on purpose
            except Exception as exc:
                error = "%s: %s" % (type(exc).__name__, exc)
                details = traceback.format_exc()
            _not_watched(name)                           # (a loop waiting to start again isn't stuck)
            if time.time() - began >= SETTLED:
                wait = FIRST_WAIT
            _tell(name, error, details, wait)
            _sleep[0](wait)
            wait = min(wait * 2, MOST_WAIT)
    finally:
        _not_watched(name)
        if _threads.get(name) == threading.get_ident():
            del _threads[name]
        _here.name = None


def moving(within):
    """Said by a loop each time it moves on: it says so again within `within` seconds, or it's stuck.
    Called from anything but a loop's own thread (a test calling the loop itself), it does nothing."""
    name = getattr(_here, "name", None)
    if name:
        _due[name] = (_clock[0]() + within, within)


def _not_watched(name):
    with _lock:
        _due.pop(name, None)
        _stuck.pop(name, None)


def check(now=None, late=0):
    """Once a minute: a loop past its time is written down once, and again when it moves. `late`: how much longer
    than a minute it's been since the last look (the computer slept): every loop's time moves on by as long."""
    now = now or _clock[0]()
    found, moved = [], []
    with _lock:
        if late > 0:
            for name, (by, within) in list(_due.items()):
                _due[name] = (by + late, within)
        for name, (by, within) in list(_due.items()):
            if now > by and name not in _stuck:
                _stuck[name] = now
                found.append((name, int(now - by + within)))
            elif now <= by and name in _stuck:
                del _stuck[name]
                moved.append(name)
    for name, quiet in found:
        where = _where(name)
        print("Sofa's %s loop hasn't moved for %d s; it waits in:\n%s" % (name, quiet, where["stack"]), end="", flush=True)
        _log("error", "Sofa's %s work hasn't moved on for %d minutes%s. Restarting Sofa starts it afresh"
             % (name, max(1, quiet // 60), " (it waits in %s)" % where["at"] if where["at"] else ""))
    for name in moved:
        print("Sofa's %s loop moves again" % name, flush=True)
        _log("error", "Sofa's %s work moves again" % name)


def _where(name):
    """Where a loop's thread waits: the last line of Sofa's own code it's on, and the whole stack for the log."""
    frame = sys._current_frames().get(_threads.get(name))
    if frame is None:
        return {"at": None, "stack": "(its thread is gone)\n"}
    stack = traceback.extract_stack(frame)
    here = os.path.dirname(os.path.abspath(__file__))
    mine = os.path.abspath(__file__)
    ours = [f for f in stack if os.path.dirname(os.path.abspath(f.filename)) == here and os.path.abspath(f.filename) != mine]
    f = (ours or [f for f in stack if os.path.abspath(f.filename) != mine] or stack)[-1]
    return {"at": "%s line %d, %s()" % (os.path.basename(f.filename), f.lineno, f.name),
            "stack": "".join(traceback.format_list(stack))}


def _watch():
    last = _clock[0]()
    while True:
        _sleep[0](CHECK_EVERY)
        now = _clock[0]()
        late = now - last - CHECK_EVERY
        check(now, late if late > 30 else 0)
        last = now


def watch():
    """At Sofa's start (sofa.py): look at the loops once a minute."""
    start("loops-check", _watch)


def _tell(name, error, details, wait):
    with _lock:
        seen = _came_back.setdefault(name, {"times": 0, "error": None, "at": 0})
        new = seen["error"] != error
        seen.update(times=seen["times"] + 1, error=error, at=int(time.time()))
    print("Sofa's %s loop stopped (%s); it starts again in %d s" % (name, error, wait), flush=True)
    if new:
        print(details, end="", flush=True)
        _log("error", "Sofa's %s work stopped with an error and starts again by itself: %s" % (name, error[:300]))


def _log(kind, message):
    try:
        from . import store
        store.log(kind, message)
    except Exception:
        pass


def came_back():
    """Each loop that has come back since Sofa started: how many times, its last error and when."""
    with _lock:
        return {name: dict(seen) for name, seen in _came_back.items()}


def times():
    """How many times each loop came back (no error text: the health check answers anyone on the home network)."""
    with _lock:
        return {name: seen["times"] for name, seen in _came_back.items()}


def stuck():
    """The loops past their time now, by name (for the health check)."""
    with _lock:
        return sorted(_stuck)
