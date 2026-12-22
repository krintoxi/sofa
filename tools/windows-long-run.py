#!/usr/bin/env python3
"""How Sofa for Windows holds up over hours: memory, open handles, processor time and disk, looked at once a minute.

    python tools\\windows-long-run.py --minutes 300 new=C:\\Sofa old=C:\\Sofa-1.5.59

Runs each Sofa folder named (side by side, so both meet the same machine) the way the Start menu does: the app in the
notification area with its server, on a port and a data folder of its own, with an empty library and the settings a new
Sofa has. Each is in a Windows job object, which counts every process it ever started, short ones included.

    --use          ask each server for its page and what the web app asks for, every two seconds (otherwise nobody
                   does, as on a PC left on)
    --most-app     MB the app's own memory may grow between the second quarter of the run and the last (default 3)
    --most-server  the same for the server (default 40)
    --most-handles how many more things the app or the server may hold open by then (default 40)
    --only NAME    judge only this one (the other is there to compare with)
    --json FILE    every look, to keep

Ends with 1 when one grew past those, or left a process behind after Quit. The first quarter doesn't count: Python and
Sofa fill their caches then. The table it prints goes in GitHub's run summary too. Windows only, standard library only.
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

if os.name != "nt":
    sys.exit("This measures Sofa for Windows, on Windows.")

import ctypes  # noqa: E402
from ctypes import wintypes  # noqa: E402

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32")
for name, args, res in (
        ("CreateJobObjectW", [ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
        ("AssignProcessToJobObject", [wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
        ("QueryInformationJobObject", [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p],
         wintypes.BOOL),
        ("TerminateJobObject", [wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        ("OpenProcess", [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        ("CloseHandle", [wintypes.HANDLE], wintypes.BOOL),
        ("GetProcessHandleCount", [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
        ("GetProcessTimes", [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4, wintypes.BOOL),
        ("QueryFullProcessImageNameW", [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)],
         wintypes.BOOL),
        ("K32GetProcessMemoryInfo", [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL)):
    getattr(k32, name).argtypes, getattr(k32, name).restype = args, res
u32.GetGuiResources.argtypes, u32.GetGuiResources.restype = [wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD


class ACCOUNTING(ctypes.Structure):
    _fields_ = [("user", ctypes.c_int64), ("kernel", ctypes.c_int64), ("this_user", ctypes.c_int64),
                ("this_kernel", ctypes.c_int64), ("faults", wintypes.DWORD), ("total", wintypes.DWORD),
                ("active", wintypes.DWORD), ("terminated", wintypes.DWORD)]


class PIDS(ctypes.Structure):
    _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("pids", ctypes.c_size_t * 256)]


class MEMORY(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "peak_working", "working", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool", "nonpaged_pool", "pagefile",
        "peak_pagefile", "private")]


def process(pid):
    """{"name", "private", "working", "handles", "gui", "cpu"} of a process, or None when it has ended."""
    h = k32.OpenProcess(0x1000 | 0x0010, False, pid) or k32.OpenProcess(0x1000, False, pid)
    if not h:
        return None
    try:
        path, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        k32.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(n))
        mem, held = MEMORY(), wintypes.DWORD()
        mem.cb = ctypes.sizeof(MEMORY)
        if not k32.K32GetProcessMemoryInfo(h, ctypes.byref(mem), mem.cb):
            return None
        k32.GetProcessHandleCount(h, ctypes.byref(held))
        t = [wintypes.FILETIME() for _ in range(4)]
        k32.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
        cpu = sum((x.dwHighDateTime << 32 | x.dwLowDateTime) for x in t[2:]) / 1e7
        return {"name": os.path.basename(path.value).lower(), "private": mem.private, "working": mem.working,
                "handles": held.value, "gui": u32.GetGuiResources(h, 0) + u32.GetGuiResources(h, 1), "cpu": cpu}
    finally:
        k32.CloseHandle(h)


def size(folder):
    total = 0
    for d, _dirs, files in os.walk(folder):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return total


class Sofa:
    def __init__(self, name, folder, root):
        self.name, self.folder = name, os.path.abspath(folder)
        self.root = os.path.join(root, name)
        self.data, self.temp = os.path.join(self.root, "data"), os.path.join(self.root, "temp")
        os.makedirs(self.data)
        os.makedirs(self.temp)
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        library = os.path.join(self.root, "Library")
        conf = {k: os.path.join(library, v) for k, v in {
            "shows": "Shows", "movies": "Movies", "music": "Music", "musicvideos": "Music Videos", "inbox": "Inbox",
            "review": "Needs Review", "adult": "Adult", "originals": "Converted Originals"}.items()}
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as f:
            json.dump(dict(conf, port=self.port, name="Sofa %s" % name), f)
        self.env = dict(os.environ, SOFA_DATA=self.data, TEMP=self.temp, TMP=self.temp)
        own = os.path.join(self.folder, "vendor", "python", "pythonw.exe")
        beside = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        self.python = own if os.path.isfile(own) else beside if os.path.isfile(beside) else sys.executable
        self.looks, self.asked = [], 0

    def tray(self, *args):
        return [self.python, os.path.join(self.folder, "deploy", "windows", "sofa-tray.pyw")] + list(args)

    def start(self):
        self.job = k32.CreateJobObjectW(None, None)
        self.app = subprocess.Popen(self.tray("--background"), env=self.env, cwd=self.folder)
        if not k32.AssignProcessToJobObject(self.job, int(self.app._handle)):
            raise ctypes.WinError(ctypes.get_last_error())

    def answers(self, path="/healthz", timeout=5):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d%s" % (self.port, path), timeout=timeout) as r:
                r.read()
                self.asked += 1
                return r.status == 200
        except OSError:
            return False

    def job_info(self, kind, struct):
        info = struct()
        k32.QueryInformationJobObject(self.job, kind, ctypes.byref(info), ctypes.sizeof(info), None)
        return info

    def look(self, at):
        ran = self.job_info(1, ACCOUNTING)                      # JobObjectBasicAccountingInformation
        listed = self.job_info(3, PIDS)                         # JobObjectBasicProcessIdList
        now = {pid: process(pid) for pid in listed.pids[:listed.listed]}
        app = now.pop(self.app.pid, None)
        servers = [p for p in now.values() if p and p["name"] == "python.exe"]
        look = {"at": round(at), "app": app, "server": max(servers, key=lambda p: p["private"]) if servers else None,
                "started": ran.total, "active": ran.active, "cpu": (ran.user + ran.kernel) / 1e7,
                "data": size(self.data), "temp": size(self.temp),
                "log": size_of(os.path.join(self.data, "sofa.log"))}
        self.looks.append(look)
        return look

    def quit(self):
        subprocess.run(self.tray("--quit"), env=self.env, timeout=120)
        time.sleep(3)
        left = self.job_info(1, ACCOUNTING).active
        k32.TerminateJobObject(self.job, 1)
        return left


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def middle(values):
    values = sorted(values)
    return values[len(values) // 2] if values else 0


def growth(looks, part, what):
    """(typical in the run's second quarter, typical in its last)."""
    got = [x[part][what] for x in looks if x[part]]
    n = len(got)
    return middle(got[n // 4:n // 2]), middle(got[3 * n // 4:])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sofas", nargs="+", metavar="NAME=FOLDER")
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--every", type=float, default=60, help="seconds between looks")
    ap.add_argument("--use", action="store_true")
    ap.add_argument("--most-app", type=float, default=3)
    ap.add_argument("--most-server", type=float, default=40)
    ap.add_argument("--most-handles", type=int, default=40)
    ap.add_argument("--only")
    ap.add_argument("--json")
    args = ap.parse_args()
    root = tempfile.mkdtemp(prefix="sofa-long-run-")
    sofas = [Sofa(*x.split("=", 1), root) for x in args.sofas]
    problems, over = [], threading.Event()
    try:
        for s in sofas:
            s.start()
        for s in sofas:
            end = time.time() + 180
            while not s.answers():
                if time.time() > end:
                    raise SystemExit("%s didn't answer in three minutes" % s.name)
                time.sleep(1)
        began = time.time()

        def use():
            while not over.wait(2):
                for s in sofas:
                    for path in ("/", "/api/info", "/client/app.js", "/healthz"):
                        s.answers(path)

        if args.use:
            threading.Thread(target=use, daemon=True).start()
        while time.time() - began < args.minutes * 60:
            for s in sofas:
                x = s.look(time.time() - began)
                if len(s.looks) % 10 == 1:
                    print("%4d min  %-8s app %.1f MB, %s held open; server %.1f MB, %s; %d processes so far, %.0f s of CPU" % (
                        x["at"] // 60, s.name, x["app"]["private"] / 1e6 if x["app"] else 0,
                        x["app"]["handles"] if x["app"] else "-", x["server"]["private"] / 1e6 if x["server"] else 0,
                        x["server"]["handles"] if x["server"] else "-", x["started"], x["cpu"]), flush=True)
            time.sleep(max(1, args.every - (time.time() - began) % args.every))
        for s in sofas:
            s.look(time.time() - began)
        over.set()
        rows = [["%.1f hours%s" % ((time.time() - began) / 3600, ", in use" if args.use else ", left alone")]
                + [s.name for s in sofas]]
        table = {s.name: [] for s in sofas}
        for s in sofas:
            first, last = s.looks[0], s.looks[-1]
            hours = (last["at"] - first["at"]) / 3600 or 1
            out = table[s.name]
            judged = args.only in (None, s.name)
            for part, words, most in (("app", "the app", args.most_app), ("server", "the server", args.most_server)):
                a, b = growth(s.looks, part, "private")
                out.append(("%s: memory, 2nd quarter → last" % words, "%.1f → %.1f MB" % (a / 1e6, b / 1e6)))
                if judged and (b - a) / 1e6 > most:
                    problems.append("%s: %s's memory grew by %.1f MB (the most is %g)" % (s.name, words, (b - a) / 1e6, most))
                a, b = growth(s.looks, part, "handles")
                out.append(("%s: held open" % words, "%d → %d" % (a, b)))
                if judged and b - a > args.most_handles:
                    problems.append("%s: %s holds %d more things open" % (s.name, words, b - a))
                if not last[part]:
                    problems.append("%s: %s wasn't running at the end" % (s.name, words))
            a, b = growth(s.looks, "app", "gui")
            out.append(("the app: icons, menus and windows", "%d → %d" % (a, b)))
            if judged and b - a > 10:
                problems.append("%s: the app holds %d more icons, menus or windows" % (s.name, b - a))
            both = [last[p]["cpu"] - first[p]["cpu"] if last[p] and first[p] else 0 for p in ("app", "server")]
            out.append(("processor time per hour: app", "%.1f s" % (both[0] / hours)))
            out.append(("…server", "%.1f s" % (both[1] / hours)))
            out.append(("…everything else they started", "%.1f s" % (max(0, last["cpu"] - first["cpu"] - sum(both)) / hours)))
            out.append(("processes started per hour", "%.0f" % ((last["started"] - first["started"]) / hours)))
            out.append(("data folder", "%.1f → %.1f MB" % (first["data"] / 1e6, last["data"] / 1e6)))
            out.append(("sofa.log per hour", "%.1f kB" % ((last["log"] - first["log"]) / 1e3 / hours)))
            out.append(("temporary files", "%.1f → %.1f MB" % (first["temp"] / 1e6, last["temp"] / 1e6)))
            if args.use:
                out.append(("requests answered", "%d" % s.asked))
        for s in sofas:
            left = s.quit()
            table[s.name].append(("still running after Quit", str(left)))
            if left and args.only in (None, s.name):
                problems.append("%s: %d processes still ran after Quit" % (s.name, left))
        for n, (words, _v) in enumerate(table[sofas[0].name]):
            rows.append([words] + [table[s.name][n][1] for s in sofas])
        text = "\n".join("| %s |" % " | ".join(r) for r in rows[:1] + [["---"] * len(rows[0])] + rows[1:])
        text += "\n\n" + ("\n".join("- **%s**" % p for p in problems) or "Nothing grew past the limits.") + "\n"
        sys.stdout.buffer.write(("\n" + text).encode("utf-8"))
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(text)
        if args.json:
            with open(args.json, "w", encoding="utf-8") as f:
                json.dump({s.name: s.looks for s in sofas}, f)
        return 1 if problems else 0
    finally:
        over.set()
        for s in sofas:
            if getattr(s, "job", None):
                k32.TerminateJobObject(s.job, 1)
        time.sleep(1)
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
