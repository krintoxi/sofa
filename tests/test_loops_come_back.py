"""Sofa 1.5.57: the loops that do Sofa's steady work start again when an error ends them (sofa/loops.py).

On a household's iMac the loop that answers TVs and boxes searching the network ended on an error one night, and
nothing found Sofa for four days, until it was restarted. Every loop that runs as long as Sofa does is now started
through sofa/loops.py: one that ends with an error starts again after a wait that grows (a minute, then two, up to an
hour), its error is written to the activity list once, and the health check counts how often each came back. A loop
that returns on purpose stays ended.

Here the waits are stood in for, so nothing sleeps."""
import os
import re
import threading
import unittest
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)
from sofa import dlna, loops, store
from tests.test_found_on_the_network import SEARCH, Asking, Done, Listening, only_in_dlna

SOFA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sofa")

# every loop that runs for as long as Sofa does, by the name its thread has
LOOPS = {"upkeep", "ahead", "adult-top-removals", "apps", "backup", "bonjour", "converter", "demo-reset", "downloads", "duckdns",
         "dvr", "give-back", "hls-reaper", "https", "https-renew", "intros", "live-check-loop", "live-refresh", "previews",
         "prober", "ssdp-announce", "ssdp-listen", "travel", "trickplay", "update-check", "upnp", "watcher"}


class Fails:
    """A loop that ends with these errors, one per run, then returns."""

    def __init__(self, *errors):
        self.errors, self.runs = list(errors), 0

    def __call__(self):
        self.runs += 1
        if self.errors:
            raise self.errors.pop(0)


class ComingBack(unittest.TestCase):
    def setUp(self):
        self.waits = []
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(loops, "_sleep", [self.waits.append]).start()
        mock.patch.object(loops, "_came_back", {}).start()
        mock.patch("builtins.print").start()
        self.logged = mock.patch.object(store, "log").start()

    def test_a_loop_that_ends_with_an_error_starts_again(self):
        loop = Fails(OSError(51, "Network is unreachable"), OSError(51, "Network is unreachable"))
        loops._keep("ssdp-listen", loop, (), {})
        self.assertEqual(loop.runs, 3)                            # twice ended, the third time it returned
        self.assertEqual(self.waits, [60, 120])                   # a minute, then longer
        self.assertEqual(loops.times(), {"ssdp-listen": 2})
        self.assertEqual(self.logged.call_count, 1)               # the same error is written once
        kind, line = self.logged.call_args[0]
        self.assertEqual(kind, "error")
        self.assertIn("ssdp-listen", line)
        self.assertIn("Network is unreachable", line)

    def test_a_new_error_is_written_again(self):
        loops._keep("converter", Fails(OSError("disk"), ValueError("a bad row"), ValueError("a bad row")), (), {})
        self.assertEqual([c[0][1].rsplit(": ", 1)[1] for c in self.logged.call_args_list], ["disk", "a bad row"])
        self.assertEqual(loops.came_back()["converter"]["error"], "ValueError: a bad row")

    def test_one_that_returns_on_purpose_stays_ended(self):
        loop = Fails()
        loops._keep("bonjour", loop, (), {})
        self.assertEqual(loop.runs, 1)
        self.assertEqual(self.waits, [])
        self.assertEqual(loops.times(), {})
        self.logged.assert_not_called()

    def test_the_wait_grows_to_an_hour_and_no_more(self):
        loops._keep("dvr", Fails(*[RuntimeError("again")] * 9), (), {})
        self.assertEqual(self.waits, [60, 120, 240, 480, 960, 1920, 3600, 3600, 3600])

    def test_a_loop_that_ran_a_while_before_ending_waits_a_minute_again(self):
        with mock.patch.object(loops, "SETTLED", 0):              # (every run counts as a long one)
            loops._keep("dvr", Fails(*[RuntimeError("again")] * 4), (), {})
        self.assertEqual(self.waits, [60, 60, 60, 60])

    def test_what_isnt_an_error_still_ends_it(self):               # (Ctrl-C, Sofa stopping)
        def stopping():
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            loops._keep("watcher", stopping, (), {})
        self.assertEqual(self.waits, [])

    def test_the_health_check_counts_without_the_error(self):     # (it answers anyone on the home network)
        loops._keep("prober", Fails(OSError("/Volumes/Films/A Private Title.mkv")), (), {})
        self.assertEqual(loops.times(), {"prober": 1})
        self.assertNotIn("Private", repr(loops.times()))

    def test_it_runs_in_its_own_thread_by_name(self):
        ran = threading.Event()
        t = loops.start("test-loop", lambda what: ran.set() if what == "x" else None, "x")
        t.join(5)
        self.assertTrue(ran.is_set())
        self.assertEqual(t.name, "test-loop")
        self.assertTrue(t.daemon)


class EveryLoop(unittest.TestCase):
    def test_every_loop_sofa_keeps_running_is_started_so(self):
        started, bare = set(), []
        for name in sorted(os.listdir(SOFA)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(SOFA, name), encoding="utf-8") as f:
                text = f.read()
            started |= set(re.findall(r'loops\.start\("([\w-]+)"', text))
            bare += ["%s: %s" % (name, n) for n in re.findall(r'threading\.Thread\([^\n]*name="([\w-]+)"', text) if n in LOOPS]
        self.assertEqual(started, LOOPS)
        self.assertEqual(bare, [])


class TheListenerComesBack(unittest.TestCase):
    """The loop that ended on the iMac: started again, it listens on a new socket and joins the network afresh."""

    def setUp(self):
        dlna._joined.clear()
        dlna._sock[0] = None
        self.addCleanup(dlna._sock.__setitem__, 0, None)
        Asking.unreachable = set()

    def test_after_an_error_it_hears_searches_again(self):
        class Broken(Listening):
            closed = False

            def recvfrom(self, size):
                raise RuntimeError("stand-in fault")

            def close(self):
                self.closed = True

        first, second = Broken(), Listening([(SEARCH, ("10.0.0.7", 50003))])
        made = [first, second]

        def make(family=dlna.socket.AF_INET, kind=dlna.socket.SOCK_STREAM, proto=0):
            return made.pop(0) if proto == dlna.socket.IPPROTO_UDP else Asking()
        waits = []
        with only_in_dlna(make), mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]), \
                mock.patch.object(loops, "_sleep", [waits.append]), mock.patch.object(loops, "_came_back", {}), \
                mock.patch.object(store, "log"), mock.patch("builtins.print"):
            with self.assertRaises(Done):                         # (the stand-in ends the second socket's listening)
                loops._keep("ssdp-listen", dlna._listener, (), {})
            self.assertEqual(loops.times(), {"ssdp-listen": 1})
        self.assertEqual(waits, [60])
        self.assertTrue(first.closed)
        self.assertEqual(first.joined, ["10.0.0.24"])
        self.assertEqual(second.joined, ["10.0.0.24"])            # joined again, on the new socket
        self.assertIs(dlna._sock[0], second)
        self.assertEqual([peer for _text, peer in second.sent], [("10.0.0.7", 50003)])

    def test_the_announcer_leaves_a_replaced_socket_alone(self):
        old, new = Listening(), Listening()
        dlna._sock[0] = new
        with mock.patch.object(dlna, "lan_addresses", return_value=["10.0.0.24"]):
            dlna._join(old)
        self.assertEqual(old.joined, [])
        self.assertEqual(dlna._joined, set())


if __name__ == "__main__":
    unittest.main()
