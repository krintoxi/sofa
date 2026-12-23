// A browser a check starts must not outlive it, however the check ends: an error, a time limit, Ctrl-C, or being killed
// outright, when none of its own code gets to run. guard(child, profile) leaves a small shell waiting beside it that
// looks every two seconds whether the check is still there; once it isn't, it ends that browser (only if the process is
// still the one with this profile) and removes the profile. On Windows there's no shell to leave: the signals below do.
import { spawn } from "node:child_process";

export const SIGNALS = process.platform === "win32" ? ["SIGINT", "SIGTERM", "SIGHUP"] : ["SIGINT", "SIGTERM", "SIGHUP", "SIGALRM", "SIGQUIT"];

const WATCH = `while kill -0 "$1" 2>/dev/null; do sleep 2; done
case "$(ps -o command= -p "$2" 2>/dev/null)" in *"$3"*) kill -9 "$2" 2>/dev/null; sleep 1;; esac
case "$3" in */play-??????|*/soak-??????) rm -rf -- "$3";; esac`;

export function guard(child, profile) {
  if (process.platform === "win32" || !child.pid) return;
  spawn("/bin/sh", ["-c", WATCH, "browser-guard", String(process.pid), String(child.pid), profile], { detached: true, stdio: "ignore" }).unref();
}
