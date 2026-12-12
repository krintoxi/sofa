"""Background loops that come back when they die.

Sofa does its steady work in loops that run as long as it does: answering TVs that search the network, converting,
copies made ahead, Live TV, backups, the HTTPS listener and more. A loop that meets an error it doesn't catch used to
end there, quietly, until Sofa was restarted (on a household's iMac the loop that answers TVs and boxes ended for four
days: nothing found Sofa). Each loop is started here instead: when one ends with an error it starts again, after a
minute the first time and longer each time it ends again soon after (up to an hour), so one that fails every time
never keeps the computer busy. An error is written to the activity list once, not again until it changes; the Server
page's health check counts how often each loop came back. A loop that returns on purpose stays ended.
"""
import threading
import time
import traceback

FIRST_WAIT = 60          # seconds before the first new start
MOST_WAIT = 3600         # the longest wait between starts
SETTLED = 600            # a loop that ran this long before ending again starts again after FIRST_WAIT

_lock = threading.Lock()
_came_back = {}          # name -> {"times", "error", "at"}
_sleep = [time.sleep]    # (tests stand in for it)


def start(name, target, *args, **kwargs):
    """Run target(*args, **kwargs) in its own background thread, started again whenever it ends with an error."""
    t = threading.Thread(target=_keep, args=(name, target, args, kwargs), daemon=True, name=name)
    t.start()
    return t


def _keep(name, target, args, kwargs):
    wait = FIRST_WAIT
    while True:
        began = time.time()
        try:
            target(*args, **kwargs)
            return                                       # ended on purpose
        except Exception as exc:
            error = "%s: %s" % (type(exc).__name__, exc)
            details = traceback.format_exc()
        if time.time() - began >= SETTLED:
            wait = FIRST_WAIT
        _tell(name, error, details, wait)
        _sleep[0](wait)
        wait = min(wait * 2, MOST_WAIT)


def _tell(name, error, details, wait):
    with _lock:
        seen = _came_back.setdefault(name, {"times": 0, "error": None, "at": 0})
        new = seen["error"] != error
        seen.update(times=seen["times"] + 1, error=error, at=int(time.time()))
    print("Sofa's %s loop stopped (%s); it starts again in %d s" % (name, error, wait), flush=True)
    if new:
        print(details, end="", flush=True)
        try:
            from . import store
            store.log("error", "Sofa's %s work stopped with an error and starts again by itself: %s" % (name, error[:300]))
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
