"""Starting Sofa: the page answers first, the rest starts behind it, and a step that takes long is named.

On a household's iMac, the first start after a reboot (a spinning disk, and everything else on the computer starting
at the same time) once took three minutes before the page answered: every part of Sofa was started before the page,
and the log didn't say which one took the time. Now only what a visitor could trip over is done before the page
answers: what the start before left running (a stream started now would be ended with it), pieces of unfinished
uploads, the streams' folder and the library as the last full read left it (one file). Everything else starts right
after, in the background, while the page already answers. A step that takes SLOW seconds or more is written to the
server's log with how long it took, so the next slow start says where its time went.
"""
import threading
import time

from . import store

SLOW = 5                 # seconds: a step this slow is named in the log
_clock = [time.time]     # (tests stand in for it)


def took(what, fn, *args, **kwargs):
    """fn(*args, **kwargs), with its time in the log when it took SLOW seconds or more."""
    began = _clock[0]()
    try:
        return fn(*args, **kwargs)
    finally:
        spent = _clock[0]() - began
        if spent >= SLOW:
            print("Starting: %s took %.0f s." % (what, spent), flush=True)


def first(steps):
    """Before the page answers: each (what, fn) in turn. One that fails is said, and the rest go on. Their results,
    by what they are."""
    out = {}
    for what, fn in steps:
        try:
            out[what] = took(what, fn)
        except Exception as exc:     # keep going: the Server page is how anyone finds out what's wrong
            print("Starting: %s didn't work: %r" % (what, exc), flush=True)
            store.log("error", "Starting Sofa, %s: %s" % (what, exc))
    return out


def _name(part):
    module = getattr(part, "__module__", "") or ""
    return "%s.%s" % (module[5:] if module.startswith("sofa.") else module, getattr(part, "__name__", "start"))


def behind(parts, before=None):
    """The rest of Sofa, started in a thread of its own while the page already answers: `before()` (what to say
    first), then each part in turn."""
    def run():
        began = _clock[0]()
        if before:
            try:
                before()
            except Exception as exc:
                print("Starting: %r" % (exc,), flush=True)
        for part in parts:
            try:
                took(_name(part), part)
            except Exception as exc:     # keep going: the Server page is how anyone finds out what's wrong
                print("Starting %s failed: %r" % (part.__module__, exc), flush=True)
                store.log("error", "Starting %s: %s" % (part.__module__, exc))
        spent = _clock[0]() - began
        if spent >= SLOW:
            print("Every part of Sofa has started (%.0f s)." % spent, flush=True)
    t = threading.Thread(target=run, daemon=True, name="starting")
    t.start()
    return t
