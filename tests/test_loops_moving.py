"""Sofa 1.5.58: a loop that stops moving without ending is noticed (sofa/loops.py, moving and check).

A loop can get stuck without an error: waiting on a drive or a website that never answers, or on an ffmpeg that
stopped making progress. Each loop says when it moves on, with the longest it may take before it says so again;
once a minute Sofa looks, and a loop past its time goes on the activity list once (where it waits goes in the
server's log), and again when it moves. Nothing is started in its place. The clock and the waits are stood in for."""
import ast
import os
import threading
import types
import unittest
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)
from sofa import dlna, loops, store

SOFA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sofa")
BLOCK_ON_PURPOSE = {"ssdp-listen", "https", "bonjour"}   # wait for searches / connections / dns-sd: never judged


class Moving(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000.0
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(loops, "_clock", [lambda: self.now]).start()
        mock.patch.object(loops, "_due", {}).start()
        mock.patch.object(loops, "_stuck", {}).start()
        mock.patch.object(loops, "_threads", {}).start()      # (no loop thread from another test)
        mock.patch("builtins.print").start()
        self.logged = mock.patch.object(store, "log").start()
        self.addCleanup(setattr, loops._here, "name", None)

    def say(self, name, within):
        loops._here.name = name                  # (as in that loop's own thread)
        loops.moving(within=within)

    def lines(self):
        return [c[0][1] for c in self.logged.call_args_list]

    def test_past_its_time_once_and_again_when_it_moves(self):
        self.say("dvr", 600)
        self.now += 600
        loops.check()
        self.assertEqual(self.lines(), [])                       # on time
        self.now += 1
        loops.check()
        self.now += 60
        loops.check()                                            # still stuck: not written again
        self.assertEqual(loops.stuck(), ["dvr"])
        self.assertEqual(len(self.lines()), 1)
        self.assertEqual(self.lines()[0], "Sofa's dvr work hasn't moved on for 10 minutes. Restarting Sofa starts it afresh")
        self.say("dvr", 600)
        loops.check()
        self.assertEqual(loops.stuck(), [])
        self.assertEqual(self.lines()[1:], ["Sofa's dvr work moves again"])

    def test_a_loop_that_never_says_is_never_judged(self):
        self.now += 10 ** 6
        loops.check()
        self.assertEqual((loops.stuck(), self.lines()), ([], []))

    def test_outside_a_loops_own_thread_it_does_nothing(self):  # (a test calling a loop's code itself)
        loops._here.name = None
        loops.moving(within=1)
        self.assertEqual(loops._due, {})

    def test_after_the_computer_slept_every_time_moves_on(self):
        self.say("converter", 600)
        waits = []

        def sleep(seconds):                                     # a minute, then the computer sleeps for an hour
            waits.append(seconds)
            self.now += 60 if len(waits) != 2 else 3600
            if len(waits) == 3:
                raise SystemExit
        with mock.patch.object(loops, "_sleep", [sleep]):
            with self.assertRaises(SystemExit):
                loops._watch()
        self.assertEqual(loops.stuck(), [])                       # 3720 s went by, 3540 of them asleep
        self.now += 600 - 180 + 1
        loops.check()
        self.assertEqual(loops.stuck(), ["converter"])

    def test_a_loop_waiting_to_start_again_isnt_judged(self):
        seen = []

        def loop():
            loops.moving(within=1)
            raise OSError("stand-in")

        def wait(seconds):
            seen.append(dict(loops._due))
            raise SystemExit
        with mock.patch.object(loops, "_sleep", [wait]), mock.patch.object(loops, "_came_back", {}):
            with self.assertRaises(SystemExit):
                loops._keep("backup", loop, (), {})
        self.assertEqual(seen, [{}])
        self.assertEqual(loops._due, {})
        self.assertNotIn("backup", loops._threads)               # (its thread is forgotten once it ends)

    def test_where_a_stuck_loop_waits_and_the_health_check_names_only(self):
        """A real loop (the SSDP announcer) caught in its wait: the activity line says where, in Sofa's code."""
        release, ready = threading.Event(), threading.Event()
        calls = []

        def sleep(seconds):
            calls.append(seconds)
            if len(calls) > 1:
                raise SystemExit                                 # (ends the thread quietly)
            ready.set()
            release.wait(10)
        with mock.patch.object(dlna, "time", types.SimpleNamespace(sleep=sleep, time=lambda: self.now)), \
                mock.patch.object(dlna, "notify"), mock.patch.object(dlna, "_sock", [None]):
            t = loops.start("ssdp-announce", dlna._announcer)
            self.assertTrue(ready.wait(10))
            self.assertEqual(loops._due["ssdp-announce"], (self.now + 600, 600))
            self.now += 601
            loops.check()
            release.set()
            t.join(10)
        line = self.lines()[0]
        self.assertIn("Sofa's ssdp-announce work hasn't moved on for 10 minutes (it waits in dlna.py line", line)
        self.assertIn("_announcer()", line)
        self.assertEqual(loops.stuck(), [])                       # its thread ended: no longer judged
        self.assertFalse(t.is_alive())


class EveryLoopSaysSo(unittest.TestCase):
    def test_every_loop_but_those_that_block_on_purpose_says_when_it_moves(self):
        said, silent = set(), set()
        for name in sorted(os.listdir(SOFA)):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(SOFA, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
            for call in ast.walk(tree):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "start"
                        and isinstance(call.func.value, ast.Name) and call.func.value.id == "loops"):
                    continue
                loop, target = call.args[0].value, call.args[1].id
                says = any(isinstance(n, ast.Attribute) and n.attr == "moving" for n in ast.walk(funcs[target]))
                (said if says else silent).add(loop)
        self.assertEqual(silent, BLOCK_ON_PURPOSE)
        self.assertEqual(len(said), 23)


if __name__ == "__main__":
    unittest.main()
