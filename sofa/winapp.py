"""Sofa for Windows: the app in the notification area that runs the server, shows that it's running, and opens it.

    pythonw.exe deploy\\windows\\sofa-tray.pyw               start Sofa (already running: open it in the browser)
        --background                                     the same without opening the browser (start with Windows)
        --first-run                                      right after installing: open Sofa once it answers
        --set-library FOLDER                             the installer: the library's folders there (first install only)
        --quit                                           stop Sofa and this app (the installer, before it changes files)
        --status                                         say whether Sofa runs (exit code 0) or not (1)

What it does, in place of what launchd does on a Mac and systemd on Linux:

- runs `python.exe sofa.py serve` from Sofa's folder with no window, its output added to data\\sofa.log, inside a
  Windows job object: when the server is stopped, or this app ends however it ends, Windows ends the server and every
  ffmpeg it started too;
- starts it again when it stops: at once when it asks to be (after an update, windows.RESTART_CODE), otherwise after
  15 seconds (launchd's ThrottleInterval); after five stops in two minutes it waits, and says so;
- stops it cleanly when asked (Quit, signing out, shutting down, the installer): an event the server watches
  (windows.watch_stop_event), so it says goodbye on the network first;
- the icon: grey while Sofa starts or is stopped, Sofa's own colours once it answers. Clicking it opens Sofa. Its menu:
  Open Sofa, the address for phones and TVs (a click copies it), Restart, Start with Windows, Open the log, Open the
  Inbox folder, Quit. Opening Sofa while it's stopped starts it first; what can't be opened is said, not ignored;
- the icon and the menu are drawn at the screen's own scale, and the menu is dark when Windows' apps are (look_right());
- Start with Windows is the "Sofa" value under HKCU\\...\\Run (the installer adds it when that box is ticked;
  Task Manager's Startup apps can switch it off too, and the menu shows that);
- the home network: when Windows has it as Public (what Windows 11 makes of a new network), Windows Firewall keeps
  phones and TVs out, so the menu, the icon's tip and one notification say so and open Windows' setting to make it
  Private, and another says when it is (home_network());
- a server that runs but stops answering is said to (grey icon, menu, one notification), never ended: a conversion or
  a recording may still be going (HUNG_AFTER);
- Settings -> Apps shows the version that runs: after Server -> Updates the code is newer than the installer was
  (note_version()).

Only the standard library. Off Windows main() says it's for Windows and stops.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request

from . import __version__, windows

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("SOFA_DATA", os.path.join(APP, "data"))
LOG = os.path.join(DATA, "sofa.log")
LAUNCHER = os.path.join(APP, "deploy", "windows", "sofa-tray.pyw")
ICONS = os.path.join(APP, "deploy", "windows")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
RUN_VALUE = "Sofa"
WINDOW_CLASS = "SofaWindowsApp"
CERTS = os.path.join(APP, "vendor", "certs", "cacert.pem")      # tools/windows-deps.py: Mozilla's authorities
APP_ID = "EdgeVenture.Sofa"                   # the Start menu shortcut's AppUserModelID too (deploy/windows/sofa.iss)
THROTTLE = 15                 # seconds before starting a server that stopped by itself again
GIVE_UP = (5, 120)            # this many stops within this many seconds: wait for the person instead
ASK_EVERY = (2, 15)           # seconds between looks at whether the server answers: until it does, and once it has
HUNG_AFTER = 8                # looks in a row without an answer (2 to 3 minutes) before the app says so


def _instance_key():
    """One app per Sofa folder and data folder (a test's own data folder doesn't meet the real one)."""
    import hashlib
    return hashlib.sha1(("%s|%s" % (os.path.normcase(APP), os.path.normcase(os.path.abspath(DATA)))).encode()).hexdigest()[:12]


def python_exe(gui=False):
    """The Python that runs Sofa: the one Sofa for Windows brought (vendor\\python), else the one running this."""
    name = "pythonw.exe" if gui else "python.exe"
    for folder in (os.path.join(APP, "vendor", "python"), os.path.dirname(sys.executable)):
        if os.path.isfile(os.path.join(folder, name)):
            return os.path.join(folder, name)
    return sys.executable


def settings():
    try:
        with open(os.path.join(DATA, "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def port():
    try:
        return int(settings().get("port") or 8090)
    except (TypeError, ValueError):
        return 8090


def local_url():
    return "http://localhost:%d/" % port()


def home_addresses():
    """The addresses phones and TVs at home use (the private ones), the default route's first."""
    import re
    return [ip for ip in windows.ipv4s() or [] if ip.startswith(("10.", "192.168."))
            or re.match(r"172\.(1[6-9]|2\d|3[01])\.", ip)]


_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # (never through a proxy Windows has set)


def health(timeout=2, on=None):
    """What Sofa says of itself on its port (`on`: the one it was started with; settings may name the next one
    already), or None when it doesn't answer."""
    try:
        with _direct.open("http://127.0.0.1:%d/healthz" % (on or port()), timeout=timeout) as r:
            said = json.loads(r.read().decode("utf-8")) if r.status == 200 else None
            return said if isinstance(said, dict) else None
    except Exception:
        return None


def answering(timeout=2, on=None):
    """Whether Sofa answers on its port."""
    return health(timeout, on) is not None


def log(message):
    """A line of the app's own in data\\sofa.log, stamped like the server's (none with Keep no logs on)."""
    if settings().get("no_logs"):
        return
    line = (time.strftime("[%Y-%m-%d %H:%M:%S] ") + "Sofa app: " + message + "\n").encode("utf-8")
    try:
        os.makedirs(DATA, exist_ok=True)
        fd = open_append(LOG)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except OSError:
        pass


def open_append(path):
    """A file descriptor that only ever adds at the end, whoever else writes: the server (its output) and this app
    share data\\sofa.log. (Python's "a" on Windows moves to the end and then writes, so two writers overwrite each
    other's lines; a handle with append access alone is what O_APPEND is on a Mac or Linux.)"""
    if not windows.ON:
        return os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    import msvcrt
    handle = _k32.CreateFileW(path, FILE_APPEND_DATA | SYNCHRONIZE, FILE_SHARE_ALL, None, OPEN_ALWAYS,
                              FILE_ATTRIBUTE_NORMAL, None)
    if not handle or handle == INVALID_HANDLE:
        raise ctypes.WinError(ctypes.get_last_error())
    return msvcrt.open_osfhandle(handle, os.O_WRONLY)


# ---------------------------------------------------------------- first run: where the library lives

def set_library(folder):
    """Right after the first install: the library's folders under `folder` (Shows, Movies, Music, ...), unless
    Sofa has settings already (an update, or a reinstall that kept data\\). True if they were set. Folders that can't be
    made (a drive that's gone or full, a place Windows keeps closed) aren't written down: a new Sofa
    would have no library, so it keeps to its usual one, Entertainment in the person's own folder."""
    if os.path.exists(os.path.join(DATA, "config.json")) or not folder:
        return False
    from . import config
    folder = os.path.abspath(os.path.expanduser(folder))
    names = {"shows": "Shows", "movies": "Movies", "music": "Music", "musicvideos": "Music Videos", "inbox": "Inbox",
             "review": "Needs Review", "adult": "Adult", "originals": "Converted Originals"}
    try:
        for k in ("shows", "movies", "music", "musicvideos", "inbox"):
            os.makedirs(os.path.join(folder, names[k]), exist_ok=True)
    except OSError as exc:
        log("couldn't make the library's folders in %s: %r" % (folder, exc))
        return False
    config.load()
    config.update({k: os.path.join(folder, v) for k, v in names.items()})
    return True


def library_folder():
    """The folder with the library's folders in it."""
    return os.path.dirname(os.path.abspath(os.path.expanduser(settings().get("shows") or "~/Entertainment/Shows")))


def inbox_folder():
    folder = settings().get("inbox") or "~/Entertainment/Inbox"
    return os.path.abspath(os.path.expanduser(folder))


# ---------------------------------------------------------------- start with Windows

def startup_command():
    return '"%s" "%s" --background' % (python_exe(gui=True), LAUNCHER)


def starts_with_windows():
    """The Run value is there and Task Manager hasn't switched it off (StartupApproved: an odd first byte is off)."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY) as k:
            data = winreg.QueryValueEx(k, RUN_VALUE)[0]
        return not (isinstance(data, bytes) and data and data[0] % 2 == 1)
    except OSError:
        return True


def set_starts_with_windows(on):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_VALUE)
            except OSError:
                pass
    try:                                    # Task Manager's "Disabled" would otherwise win over the menu
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, RUN_VALUE)
    except OSError:
        pass


# ---------------------------------------------------------------- Settings -> Apps: the version that runs

# The installer's entry (Inno Setup names it after AppId in deploy/windows/sofa.iss, with "_is1").
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{61DF8341-AA47-4BAA-8C9B-F30F17A92050}_is1"


def version_values(version):
    """What Settings -> Apps reads for a version: {"DisplayVersion": "1.5.52", "MajorVersion": 1, "MinorVersion": 5}."""
    parts = [int(p) for p in re.findall(r"\d+", version)[:2]] + [0, 0]
    return {"DisplayVersion": version, "MajorVersion": parts[0], "MinorVersion": parts[1]}


def note_version(version=__version__, key=UNINSTALL_KEY):
    """Server -> Updates replaces Sofa's code, not the installer's entry, so Settings -> Apps kept saying the version
    first installed. The app says the one that runs, in this Sofa's own entry only (a copy elsewhere, a test, or
    Sofa run by hand leave it alone). True when it changed something."""
    if not windows.ON:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
            where = winreg.QueryValueEx(k, "InstallLocation")[0]
            if os.path.normcase(os.path.abspath(str(where))) != os.path.normcase(os.path.abspath(APP)):
                return False
            try:
                if winreg.QueryValueEx(k, "DisplayVersion")[0] == version:
                    return False
            except OSError:
                pass
            for name, value in version_values(version).items():
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ if isinstance(value, str) else winreg.REG_DWORD, value)
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- the home network: Private or Public

NETWORK_EVERY = (15, 60)       # seconds between looks: while phones and TVs are kept out (or there's no network), and not
NETWORK_SETTINGS = "ms-settings:network-status"          # Settings -> Network & internet: the network's Properties


def pick_network(networks, address=None):
    """The one of windows.networks() that `address` is on (the one phones and TVs use: home_addresses()[0]), else the
    first Windows lists; None when there is none."""
    for n in networks or []:
        if address and address in n["addresses"]:
            return n
    return networks[0] if networks else None


def home_network(addresses=None):
    """The home network as Windows has it ({"name", "category", "addresses"}), or None (not Windows, no network, or
    Windows doesn't say)."""
    addresses = home_addresses() if addresses is None else addresses
    return pick_network(windows.networks(), addresses[0] if addresses else None)


def kept_out(network):
    """True when Windows has the network as Public, so Windows Firewall keeps phones and TVs out: Sofa's rule is for
    private networks only, never public ones (deploy/windows/sofa.iss). (A work network, "DomainAuthenticated", is
    its IT people's to decide, so nothing is said about it.)"""
    return bool(network) and network.get("category") == "Public"


def network_words(network):
    """The network's name for a person: "Home", or "this network" when Windows has only "Network" or nothing."""
    name = (network or {}).get("name") or ""
    return "\u201c%s\u201d" % name if name and not re.fullmatch(r"Network( \d+)?", name) else "this network"


# ---------------------------------------------------------------- the server, in a job object

if windows.ON:
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                                      "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", _IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.SetInformationJobObject.restype = wintypes.BOOL
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.AssignProcessToJobObject.restype = wintypes.BOOL
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.TerminateJobObject.restype = wintypes.BOOL
    _k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    _k32.CreateEventW.restype = wintypes.HANDLE
    _k32.SetEvent.argtypes = [wintypes.HANDLE]
    _k32.SetEvent.restype = wintypes.BOOL
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CloseHandle.restype = wintypes.BOOL
    _k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    _k32.CreateMutexW.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _k32.WaitForSingleObject.restype = wintypes.DWORD
    _k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                 wintypes.DWORD, wintypes.HANDLE]
    _k32.CreateFileW.restype = wintypes.HANDLE
    INVALID_HANDLE = ctypes.c_void_p(-1).value

FILE_APPEND_DATA, SYNCHRONIZE, FILE_SHARE_ALL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL = 0x0004, 0x00100000, 0x7, 4, 0x80
JobObjectExtendedLimitInformation = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
ERROR_ALREADY_EXISTS = 183


class Server:
    """`python.exe sofa.py serve` (or `command`), windowless, in a job object of its own."""

    def __init__(self, command=None, cwd=APP, log_path=LOG):
        self.command = command or [python_exe(), "-X", "utf8", os.path.join(APP, "sofa.py"), "serve"]
        self.cwd, self.log_path = cwd, log_path
        self.proc = self._job = self._event = None
        self._event_name = None

    def start(self):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        self._job = _k32.CreateJobObjectW(None, None)
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        _k32.SetInformationJobObject(self._job, JobObjectExtendedLimitInformation, ctypes.byref(info), ctypes.sizeof(info))
        self._event_name = "Local\\SofaStop-%d-%d" % (os.getpid(), int(time.time() * 1000))
        self._event = _k32.CreateEventW(None, True, False, self._event_name)
        env = server_env(os.environ)
        env[windows.SUPERVISED_ENV] = "1"
        env[windows.STOP_EVENT_ENV] = self._event_name
        out = open_append(self.log_path)
        try:
            # CREATE_NO_WINDOW: a console nobody sees, which every ffmpeg the server starts shares (no windows flash
            # up). The server is in the job before its first ffmpeg: Python takes a good part of a second to start.
            self.proc = subprocess.Popen(self.command, cwd=self.cwd, env=env, stdin=subprocess.DEVNULL, stdout=out,
                                         stderr=subprocess.STDOUT, creationflags=windows.CREATE_NO_WINDOW)
        finally:
            os.close(out)
        if not _k32.AssignProcessToJobObject(self._job, int(self.proc._handle)):
            log("couldn't put the server in a job object (error %d); its ffmpegs may outlive it" % ctypes.get_last_error())
        return self.proc.pid

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def exit_code(self):
        return None if self.proc is None else self.proc.poll()

    def stop(self, timeout=15):
        """Ask the server to stop (it says goodbye on the network), then end whatever is left in the job."""
        if self.proc is not None and self.proc.poll() is None and self._event:
            _k32.SetEvent(self._event)
            try:
                self.proc.wait(timeout)
            except subprocess.TimeoutExpired:
                pass
        self.close()

    def close(self):
        if self._job:
            _k32.TerminateJobObject(self._job, 1)
            _k32.CloseHandle(self._job)
            self._job = None
        if self._event:
            _k32.CloseHandle(self._event)
            self._event = None
        if self.proc is not None:
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                pass


def server_env(base, certs=CERTS):
    """The server's environment: UTF-8, unbuffered output, and (when the installer brought it) Mozilla's certificate
    authorities beside Windows' own. A new Windows holds only a few dozen and fetches the rest when its own programs
    need them, which Python never makes it do: TMDB's and archive.org's certificates couldn't be checked. Python
    reads Windows' list and SSL_CERT_FILE both. One set already (by IT, say) is kept."""
    env = dict(base, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    if os.path.isfile(certs) and not env.get("SSL_CERT_FILE"):
        env["SSL_CERT_FILE"] = certs
    return env


class Keeper:
    """Keeps the server running: starts it, notices it stopped, starts it again (or doesn't, and says why)."""

    def __init__(self, server_factory=Server, throttle=THROTTLE, give_up=GIVE_UP):
        self.factory, self.throttle, self.give_up = server_factory, throttle, give_up
        self.server, self.stops, self.next_start, self.wanted = None, [], None, False
        self.state = "stopped"            # stopped, starting, running, silent, waiting (to start again), failing
        self.port = None                  # the port the server was started with

    def start(self):
        self.wanted, self.next_start, self.stops = True, None, []
        self._launch()

    def _launch(self):
        if self.server:
            self.server.close()
        self.server, self.port = self.factory(), port()
        pid = self.server.start()
        self.state = "starting"
        log("started the server (process %s)" % pid)

    def stop(self, timeout=15):
        self.wanted, self.next_start = False, None
        if self.server:
            self.server.stop(timeout)
            self.server = None
        self.state = "stopped"

    def restart(self):
        self.stop()
        self.start()

    def tick(self, now=None, answering=answering, hung=lambda: False):
        """Called every second or so; `answering` says whether the server answers, `hung` whether it hasn't for
        minutes (the app asks in the background, so a busy server never holds up the icon). A server that runs and
        doesn't answer is only said to be "silent": ending it would end a recording or a conversion that may still
        be going, so that's the person's to choose. Returns the state."""
        now = now or time.time()
        if not self.wanted:
            return self.state
        if self.server and self.server.running():
            if self.state in ("starting", "silent") and answering():
                if self.state == "silent":
                    log("the server answers again")
                self.state = "running"
            elif self.state == "running" and hung():
                log("the server still runs but hasn't answered for minutes; Restart Sofa in the menu starts it afresh")
                self.state = "silent"
            return self.state
        if self.next_start is not None:
            if now >= self.next_start:
                self.next_start = None
                self._launch()
            return self.state
        code = self.server.exit_code() if self.server else None
        if code == windows.RESTART_CODE:
            log("the server asked to be started again (an update)")
            self._launch()
            return self.state
        self.stops = [t for t in self.stops if now - t < self.give_up[1]] + [now]
        if len(self.stops) >= self.give_up[0]:
            log("the server stopped %d times in %d seconds (last code %s); waiting for Start Sofa from the menu"
                % (len(self.stops), self.give_up[1], code))
            self.wanted, self.state = False, "failing"
            if self.server:
                self.server.close()
            return self.state
        log("the server stopped (code %s); starting it again in %d seconds" % (code, self.throttle))
        self.next_start, self.state = now + self.throttle, "waiting"
        return self.state


# ---------------------------------------------------------------- the notification area

WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_TIMER, WM_NULL = 0x0002, 0x0010, 0x0111, 0x0113, 0x0000
WM_CONTEXTMENU, WM_ENDSESSION, WM_APP = 0x007B, 0x0016, 0x8000
WM_TRAY, WM_OPEN, WM_QUIT_APP = WM_APP + 1, WM_APP + 2, WM_APP + 3
NIN_SELECT, NIN_KEYSELECT = 0x0400, 0x0401
NIM_ADD, NIM_MODIFY, NIM_DELETE, NIM_SETVERSION = 0, 1, 2, 4
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO, NIF_SHOWTIP = 0x01, 0x02, 0x04, 0x10, 0x80
NIIF_INFO, NIIF_WARNING, NIIF_RESPECT_QUIET_TIME = 0x01, 0x02, 0x80
MF_STRING, MF_GRAYED, MF_CHECKED, MF_SEPARATOR = 0x0, 0x1, 0x8, 0x800
CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x0002, 0x0100, 0x0080
IMAGE_ICON, LR_LOADFROMFILE, SM_CXSMICON, SM_CYSMICON = 1, 0x10, 49, 50

ID_OPEN, ID_COPY, ID_STATE, ID_TOGGLE, ID_RESTART, ID_STARTUP, ID_LOG, ID_INBOX, ID_QUIT, ID_NETWORK = range(100, 110)

if windows.ON:
    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _s32 = ctypes.WinDLL("shell32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class _WNDCLASSEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON)]

    class _GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8)]

    class _NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                    ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                    ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                    ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64),
                    ("dwInfoFlags", wintypes.DWORD), ("guidItem", _GUID), ("hBalloonIcon", wintypes.HICON)]

    class _MSG(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                    ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT),
                    ("lPrivate", wintypes.DWORD)]

    _k32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _k32.GetModuleHandleW.restype = wintypes.HMODULE
    _u32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
    _u32.RegisterClassExW.restype = wintypes.ATOM
    _u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                     wintypes.HINSTANCE, ctypes.c_void_p]
    _u32.CreateWindowExW.restype = wintypes.HWND
    _u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.DefWindowProcW.restype = LRESULT
    _u32.DestroyWindow.argtypes = [wintypes.HWND]
    _u32.DestroyWindow.restype = wintypes.BOOL
    _u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.PostMessageW.restype = wintypes.BOOL
    _u32.PostQuitMessage.argtypes = [ctypes.c_int]
    _u32.PostQuitMessage.restype = None
    _u32.GetMessageW.argtypes = [ctypes.POINTER(_MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _u32.GetMessageW.restype = wintypes.BOOL
    _u32.TranslateMessage.argtypes = [ctypes.POINTER(_MSG)]
    _u32.TranslateMessage.restype = wintypes.BOOL
    _u32.DispatchMessageW.argtypes = [ctypes.POINTER(_MSG)]
    _u32.DispatchMessageW.restype = LRESULT
    _u32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
    _u32.SetTimer.restype = ctypes.c_size_t
    _u32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    _u32.RegisterWindowMessageW.restype = wintypes.UINT
    _u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _u32.FindWindowW.restype = wintypes.HWND
    _u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _u32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _u32.CreatePopupMenu.restype = wintypes.HMENU
    _u32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    _u32.AppendMenuW.restype = wintypes.BOOL
    _u32.SetMenuDefaultItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
    _u32.SetMenuDefaultItem.restype = wintypes.BOOL
    _u32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    wintypes.HWND, ctypes.c_void_p]
    _u32.TrackPopupMenu.restype = ctypes.c_int
    _u32.DestroyMenu.argtypes = [wintypes.HMENU]
    _u32.DestroyMenu.restype = wintypes.BOOL
    _u32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _u32.SetForegroundWindow.restype = wintypes.BOOL
    _u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _u32.GetCursorPos.restype = wintypes.BOOL
    _u32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    _u32.LoadImageW.restype = wintypes.HANDLE
    _u32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _u32.GetSystemMetrics.restype = ctypes.c_int
    _u32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    _u32.MessageBoxW.restype = ctypes.c_int
    _u32.OpenClipboard.argtypes = [wintypes.HWND]
    _u32.OpenClipboard.restype = wintypes.BOOL
    _u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    _u32.SetClipboardData.restype = wintypes.HANDLE
    _k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    _k32.GlobalAlloc.restype = wintypes.HANDLE
    _k32.GlobalLock.argtypes = [wintypes.HANDLE]
    _k32.GlobalLock.restype = ctypes.c_void_p
    _k32.GlobalUnlock.argtypes = [wintypes.HANDLE]
    _k32.GlobalFree.argtypes = [wintypes.HANDLE]
    _k32.GlobalFree.restype = wintypes.HANDLE
    _s32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]
    _s32.Shell_NotifyIconW.restype = wintypes.BOOL

STATE_TEXT = {"starting": "Sofa is starting", "running": "Sofa is running", "stopped": "Sofa is stopped",
              "stopping": "Sofa is stopping",
              "silent": "Sofa isn't answering (Restart Sofa may help)",
              "waiting": "Sofa stopped; starting it again shortly", "failing": "Sofa keeps stopping (see the log)"}


def tip_text(state, addresses, port_number, network=None):
    """What the icon says when the pointer rests on it."""
    tip = STATE_TEXT.get(state, "Sofa")
    if state == "running" and kept_out(network):
        tip += " (on this PC only: Windows has the network as Public)"
    elif state == "running" and addresses:
        tip += " at http://%s:%d" % (addresses[0], port_number)
    return tip


def menu_lines(state, addresses, port_number, network=None):
    """The menu's lines under Open Sofa: [(id, label)]. ID_STATE says how Sofa is and isn't clicked (when it keeps
    stopping, the line opens the log); the others are, so what a person has to act on isn't grey. (In a label, &
    underlines the key that chooses it: && is one &.)"""
    lines = [(ID_LOG if state == "failing" else ID_STATE,
              STATE_TEXT.get(state, "Sofa").replace("Sofa", "Sofa %s" % __version__, 1))]
    if kept_out(network):
        lines.append((ID_NETWORK, "Phones and TVs can't reach it: Windows has %s as Public"
                      % network_words(network).replace("&", "&&")))
        lines.append((ID_NETWORK, "Make this network &Private (Windows settings)..."))
    elif addresses:
        lines.append((ID_COPY, "&Copy the address for phones and TVs: http://%s:%d" % (addresses[0], port_number)))
    return lines


def log_line(no_logs, exists):
    """The menu's line for the log: (whether it can be clicked, label)."""
    if no_logs and not exists:
        return False, "No log is kept (Keep no logs is on)"
    return True, "Open the &log"


def copy_text(text, hwnd=None):
    """Put `text` on the clipboard; True when it's there (another program may be holding the clipboard)."""
    for _ in range(10):
        if _u32.OpenClipboard(hwnd):
            break
        time.sleep(0.03)
    else:
        return False
    try:
        data = (text + "\0").encode("utf-16-le")
        block = _k32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        where = _k32.GlobalLock(block) if block else None
        if not where:
            return False
        ctypes.memmove(where, data, len(data))
        _k32.GlobalUnlock(block)
        _u32.EmptyClipboard()
        if _u32.SetClipboardData(CF_UNICODETEXT, block):           # (Windows owns the block from here on)
            return True
        _k32.GlobalFree(block)
        return False
    finally:
        _u32.CloseClipboard()


def look_right():
    """Before the first window. The icon and the menu at the screen's own scale: without this Windows draws them for a
    100% screen and stretches them, blurred, on the 125% to 200% most laptops use. And a dark menu when Windows' apps
    are dark: uxtheme's own switch for that has no name, only a number (135, the same since Windows 10 1903), so a
    Windows without it keeps the light menu."""
    try:
        _u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))                 # per monitor, version 2
    except (OSError, AttributeError):
        pass
    try:
        if sys.getwindowsversion().build >= 18362:
            ctypes.WinDLL("uxtheme")[135](1)                                    # SetPreferredAppMode(AllowDark)
    except (OSError, AttributeError):
        pass


def fresh_menu_colours():
    """Light or dark as Windows is now (it may have been switched since the last menu)."""
    try:
        if sys.getwindowsversion().build >= 18362:
            ctypes.WinDLL("uxtheme")[136]()                                     # FlushMenuThemes
    except (OSError, AttributeError):
        pass


class TrayApp:
    def __init__(self, keeper, open_when_ready=False, welcome=False):
        self.keeper, self.open_when_ready, self.welcome = keeper, open_when_ready, welcome
        self.hwnd, self.icon_added, self.shown_state = None, False, None
        self.seen = None                                       # the state at the last tick
        self.answered, self.unanswered = None, 0               # the server that answered last; looks in a row without one
        self.looked_after, self.look_now = None, threading.Event()       # a server just started is looked at straight away
        self.library_away = self.library_told = False          # its drive isn't there (the server says so); said already
        self.network, self.network_told = None, set()          # home_network(), and the networks already told about
        self.addresses = home_addresses()                      # (looked at again with the network)
        self.started = time.time()
        self._proc = WNDPROC(self._wndproc)          # (kept: Windows calls it for as long as the window lives)
        small = (_u32.GetSystemMetrics(SM_CXSMICON) or 16, _u32.GetSystemMetrics(SM_CYSMICON) or 16)
        self.icons = {name: _u32.LoadImageW(None, os.path.join(ICONS, name), IMAGE_ICON, small[0], small[1], LR_LOADFROMFILE)
                      for name in ("sofa.ico", "sofa-stopped.ico")}

    # -- the window that receives the icon's clicks

    def create(self):
        hinst = _k32.GetModuleHandleW(None)
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = WINDOW_CLASS + _instance_key()
        wc.hIcon = wc.hIconSm = self.icons["sofa.ico"]
        _u32.RegisterClassExW(ctypes.byref(wc))
        # A plain hidden window (not a message-only one): only top-level windows hear that Explorer started again.
        self.hwnd = _u32.CreateWindowExW(0, wc.lpszClassName, "Sofa", 0, 0, 0, 0, 0, None, None, hinst, None)
        self.taskbar_created = _u32.RegisterWindowMessageW("TaskbarCreated")
        _u32.SetTimer(self.hwnd, 1, 1000, None)
        self.add_icon()

    def _nid(self, flags):
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd, nid.uID, nid.uFlags = self.hwnd, 1, flags
        nid.uCallbackMessage = WM_TRAY
        return nid

    def add_icon(self):
        nid = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP)
        nid.hIcon = self.icons["sofa-stopped.ico"]
        nid.szTip = STATE_TEXT.get(self.keeper.state, "Sofa")
        self.icon_added = bool(_s32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        if self.icon_added:
            nid.uVersion = 4                                # NOTIFYICON_VERSION_4: keyboard and clicks as events
            _s32.Shell_NotifyIconW(NIM_SETVERSION, ctypes.byref(nid))
        self.shown_state = None

    def update_icon(self, state):
        if not self.icon_added:
            self.add_icon()                                 # (Explorer wasn't there yet when the app started)
        shown = (state, kept_out(self.network), self.addresses[:1])
        if not self.icon_added or shown == self.shown_state:
            return
        nid = self._nid(NIF_ICON | NIF_TIP | NIF_SHOWTIP)
        nid.hIcon = self.icons["sofa.ico" if state == "running" else "sofa-stopped.ico"]
        nid.szTip = tip_text(state, self.addresses, self.port(), self.network)[:127]
        _s32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        self.shown_state = shown

    def balloon(self, title, text, warning=False):
        if not self.icon_added:
            return
        nid = self._nid(NIF_INFO)
        nid.szInfoTitle, nid.szInfo = title[:63], text[:255]
        nid.dwInfoFlags = (NIIF_WARNING if warning else NIIF_INFO) | NIIF_RESPECT_QUIET_TIME
        _s32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def remove_icon(self):
        if self.icon_added:
            _s32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid(0)))
            self.icon_added = False

    # -- what happens

    def port(self):
        return self.keeper.port or port()

    def open_thing(self, what, title, text):
        """Open an address, a folder or a file; one that can't be opened is said."""
        try:
            os.startfile(what)
        except OSError as exc:
            log("couldn't open %s: %r" % (what, exc))
            self.balloon(title, text, warning=True)

    def open_sofa(self):
        url = "http://localhost:%d/" % self.port()
        self.open_thing(url, "Windows couldn't open a browser", "Sofa is at %s on this PC." % url)

    def open_or_start(self):
        """Open Sofa, asked by the icon, its menu or the Start menu. A page that can't load is no answer: until Sofa
        runs, it's started if need be, a notification says so, and the page opens when it's there."""
        state = self.keeper.state
        if state == "running":
            self.open_sofa()
        elif state == "silent":
            self.balloon("Sofa isn't answering", "Its page can't open until it does. If it stays that way, right-click "
                         "the Sofa icon: Restart Sofa.", warning=True)
        else:
            self.open_when_ready = True
            if not self.keeper.wanted:
                self.start_server()
            if self.keeper.wanted:
                self.balloon("Sofa is starting", "It opens in your browser as soon as it's ready.")

    def start_server(self):
        try:
            self.keeper.start()
        except OSError as exc:
            log("couldn't start the server: %r" % (exc,))
            self.keeper.wanted, self.keeper.state = False, "failing"
            self.seen = None                                   # (said again when it was tried again)

    def stop_server(self, timeout=15):
        """(Stopping takes a few seconds, the icon says so meanwhile.)"""
        self.update_icon("stopping")
        self.keeper.stop(timeout)

    def look_at_health(self):
        """One look at whether the server answers; returns the seconds until the next. Looks are counted, not time: a
        PC that slept for the night, or an update that restarted the server, isn't a server that hangs."""
        server, state = self.keeper.server, self.keeper.state
        if not self.keeper.wanted or server is None:
            self.answered, self.unanswered = None, 0
            return ASK_EVERY[0]
        settled = state in ("running", "silent")
        said = health(timeout=10 if settled else 2, on=self.keeper.port)
        ok = said is not None
        if ok:
            self.library_away = bool(said.get("library_away"))
        self.unanswered = 0 if ok or not settled else self.unanswered + 1
        self.answered = server if ok else None                # (that server: not one started again since)
        return ASK_EVERY[1] if settled else ASK_EVERY[0]

    def _health(self):
        while True:
            self.look_now.wait(self.look_at_health())
            self.look_now.clear()

    def look_at_network(self):
        """One look at this PC's addresses and at whether Windows has the network as Private or Public; returns the
        seconds until the next: soon while phones and TVs are kept out, so making it Private shows at once."""
        self.addresses = home_addresses()
        network = home_network(self.addresses)
        if network is not None:
            was = self.network or {}
            if (network["category"], network["name"]) != (was.get("category"), was.get("name")):
                log("Windows has %s as %s%s" % (network_words(network), network["category"],
                    ": phones and TVs at home can't reach Sofa until it's Private" if kept_out(network) else ""))
            self.network = network
        return NETWORK_EVERY[0 if network is None or kept_out(network) else 1]

    def _watch_network(self, first=5):
        """(On a thread of its own: Windows may take a moment to say, and the icon never waits.)"""
        wait = first
        while True:
            time.sleep(wait)
            try:
                wait = self.look_at_network()
            except Exception as exc:                          # (a thread that ended would leave the menu wrong for weeks)
                log("couldn't look at the network: %r" % (exc,))
                wait = 3600

    def tick(self):
        state = self.keeper.tick(answering=lambda: self.answered is not None and self.answered is self.keeper.server,
                                 hung=lambda: self.unanswered >= HUNG_AFTER)
        before, self.seen = self.seen, state                   # (since the last tick: the menu changes it in between)
        if self.keeper.server is not self.looked_after:
            self.looked_after = self.keeper.server
            self.look_now.set()
        if state == "running" and before != "running":
            if self.open_when_ready:
                self.open_when_ready = False
                self.open_sofa()
        # One notification: the welcome waits (a minute at most) for Windows to say what the network is, so it never
        # gives phones an address a Public network keeps them from.
        if state == "running" and self.welcome and (self.network is not None or time.time() - self.started > 60):
            self.welcome = False
            if not kept_out(self.network):
                addresses = self.addresses
                self.balloon("Sofa is running", "Click the Sofa icon to open it. Phones and TVs at home: %s" % (
                    "http://%s:%d" % (addresses[0], self.port()) if addresses
                    else "this computer's address, port %d" % self.port()))
        if state == "running" and not self.welcome and kept_out(self.network) \
                and self.network.get("name") not in self.network_told:
            self.network_told.add(self.network.get("name"))
            self.balloon("Phones and TVs can't reach Sofa yet",
                         "Sofa runs on this PC, but Windows has %s as Public, so it keeps them out. Right-click the "
                         "Sofa icon: Make this network Private." % network_words(self.network), warning=True)
        if state == "running" and self.network_told and self.addresses and self.network \
                and not kept_out(self.network):                # it was Public and has been made Private: say it worked
            self.network_told.clear()
            self.balloon("Phones and TVs can reach Sofa now", "On this network, open http://%s:%d on them."
                         % (self.addresses[0], self.port()))
        if state == "running" and not self.welcome and self.library_away != self.library_told:
            self.library_told = self.library_away              # (once each time it goes, not at every restart)
            if self.library_away:
                self.balloon("Sofa can't find your library", "Its drive isn't connected. Sofa runs without it, and what's on "
                             "it comes back by itself once you connect it. The library: %s" % library_folder(), warning=True)
        if state == "silent" and before != "silent":
            self.balloon("Sofa isn't answering", "It's still running, but hasn't answered for a few minutes. If it stays "
                         "that way, right-click the Sofa icon: Restart Sofa.", warning=True)
        if state == "failing" and before != "failing":
            self.open_when_ready = False
            if len(self.keeper.stops) >= self.keeper.give_up[0]:
                self.balloon("Sofa keeps stopping", "It stopped five times in two minutes, so it's left stopped. "
                             "Right-click the Sofa icon: Open the log, or Start Sofa.", warning=True)
            else:
                self.balloon("Sofa couldn't start", "Windows didn't start it. Right-click the Sofa icon: Start Sofa "
                             "tries again, Open the log says more.", warning=True)
        self.update_icon(state)

    def menu(self):
        state = self.keeper.state
        m = _u32.CreatePopupMenu()
        _u32.AppendMenuW(m, MF_STRING, ID_OPEN, "&Open Sofa")
        _u32.SetMenuDefaultItem(m, ID_OPEN, False)
        for item, label in menu_lines(state, self.addresses, self.port(), self.network):
            _u32.AppendMenuW(m, MF_STRING | (MF_GRAYED if item == ID_STATE else 0), item, label)
        _u32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        if self.keeper.wanted:
            _u32.AppendMenuW(m, MF_STRING, ID_RESTART, "&Restart Sofa")
            _u32.AppendMenuW(m, MF_STRING, ID_TOGGLE, "S&top Sofa")
        else:
            _u32.AppendMenuW(m, MF_STRING, ID_TOGGLE, "S&tart Sofa")
        _u32.AppendMenuW(m, MF_STRING | (MF_CHECKED if starts_with_windows() else 0), ID_STARTUP, "Start with &Windows")
        _u32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        can, label = log_line(settings().get("no_logs"), os.path.exists(LOG))
        _u32.AppendMenuW(m, MF_STRING | (0 if can else MF_GRAYED), ID_LOG, label)
        _u32.AppendMenuW(m, MF_STRING, ID_INBOX, "Open the &Inbox folder")
        _u32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        _u32.AppendMenuW(m, MF_STRING, ID_QUIT, "&Quit Sofa")
        return m

    def show_menu(self, x=None, y=None):
        if x is None:
            pt = wintypes.POINT()
            _u32.GetCursorPos(ctypes.byref(pt))
            x, y = pt.x, pt.y
        fresh_menu_colours()
        m = self.menu()
        _u32.SetForegroundWindow(self.hwnd)                 # (or the menu doesn't close when you click elsewhere)
        choice = _u32.TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY, x, y, 0, self.hwnd, None)
        _u32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        _u32.DestroyMenu(m)
        if choice:
            self.command(choice)

    def command(self, choice):
        if choice == ID_OPEN:
            self.open_or_start()
        elif choice == ID_RESTART:
            self.stop_server()
            self.start_server()
        elif choice == ID_TOGGLE:
            if self.keeper.wanted:
                self.open_when_ready = False
                self.stop_server()
            else:
                self.start_server()
        elif choice == ID_STARTUP:
            set_starts_with_windows(not starts_with_windows())
        elif choice == ID_LOG:
            if not os.path.exists(LOG):
                log("the log was opened from the menu")
            self.open_thing(LOG, "Windows couldn't open the log", "It's here: %s" % LOG)
        elif choice == ID_INBOX:
            folder = inbox_folder()
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError:
                pass                                           # (a drive that isn't there: opening it says so)
            self.open_thing(folder, "Can't open the Inbox folder",
                            "If it's on another drive, connect it and try again. It should be here: %s" % folder)
        elif choice == ID_NETWORK:
            self.open_thing(NETWORK_SETTINGS, "Windows couldn't open its settings",
                            "Open Settings, Network & internet, your network's Properties, and choose Private network.")
        elif choice == ID_COPY and self.addresses:
            url = "http://%s:%d" % (self.addresses[0], self.port())
            if copy_text(url, self.hwnd):
                self.balloon("Address copied", "Open %s on phones and TVs at home." % url)
            else:
                self.balloon("Windows couldn't copy it", "The address for phones and TVs: %s" % url, warning=True)
        elif choice == ID_QUIT:
            self.quit()
            return
        self.tick()

    def quit(self, timeout=15):
        log("quitting (the server is asked to stop)")
        self.stop_server(timeout)
        self.remove_icon()
        if self.hwnd:
            _u32.DestroyWindow(self.hwnd)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY:
                event = lparam & 0xFFFF
                if event in (NIN_SELECT, NIN_KEYSELECT):
                    self.open_or_start()
                elif event == WM_CONTEXTMENU:
                    self.show_menu(ctypes.c_short(wparam & 0xFFFF).value, ctypes.c_short((wparam >> 16) & 0xFFFF).value)
                return 0
            if msg == WM_TIMER:
                self.tick()
                return 0
            if msg == WM_OPEN:
                self.open_or_start()
                return 0
            if msg in (WM_QUIT_APP, WM_CLOSE):
                self.quit()
                return 0
            if msg == WM_ENDSESSION and wparam:                # signing out or shutting down: Windows waits briefly
                self.quit(timeout=3)
                return 0
            if msg == WM_DESTROY:
                _u32.PostQuitMessage(0)
                return 0
            if msg == getattr(self, "taskbar_created", None):
                self.add_icon()
                return 0
        except Exception as exc:                               # never let one click end the app
            log("the app hit a problem: %r" % (exc,))
        return _u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self):
        self.create()
        threading.Thread(target=self._health, daemon=True, name="health").start()
        threading.Thread(target=self._watch_network, daemon=True, name="network").start()
        try:
            if note_version():
                log("Settings -> Apps now says Sofa %s" % __version__)
        except Exception as exc:                               # (a setting for show: never in the way of Sofa)
            log("couldn't say the version in Settings -> Apps: %r" % (exc,))
        self.start_server()
        msg = _MSG()
        while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _u32.TranslateMessage(ctypes.byref(msg))
            _u32.DispatchMessageW(ctypes.byref(msg))
        self.keeper.stop()
        self.remove_icon()


# ---------------------------------------------------------------- one app per Sofa folder

def _other_window():
    return _u32.FindWindowW(WINDOW_CLASS + _instance_key(), None)


def _wait_for_exit(hwnd, timeout):
    pid = wintypes.DWORD()
    _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = _k32.OpenProcess(0x00100000, False, pid.value)          # SYNCHRONIZE
    if not handle:
        return True
    try:
        return _k32.WaitForSingleObject(handle, int(timeout * 1000)) == 0
    finally:
        _k32.CloseHandle(handle)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="sofa-tray", description="Sofa for Windows, in the notification area.")
    ap.add_argument("--background", action="store_true", help="don't open the browser (start with Windows)")
    ap.add_argument("--first-run", action="store_true", help="right after installing: open Sofa when it's ready")
    ap.add_argument("--set-library", metavar="FOLDER", help="the folder for Shows, Movies, Music and the Inbox "
                                                              "(only when Sofa has no settings yet), then stop")
    ap.add_argument("--quit", action="store_true", help="stop Sofa and this app, and wait until they have")
    ap.add_argument("--status", action="store_true", help="exit code 0 when Sofa runs, 1 when it doesn't")
    args = ap.parse_args(argv)
    if args.set_library is not None:
        if set_library(args.set_library):
            log("the library is in %s" % os.path.abspath(os.path.expanduser(args.set_library)))
        return 0
    if not windows.ON:
        print("This is Sofa's app for Windows. On a Mac or Linux, see docs/install.md.")
        return 2
    mutex = _k32.CreateMutexW(None, False, "Local\\SofaApp-" + _instance_key())
    already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
    other = _other_window() if already else None
    if args.status:
        up = answering()
        print("Sofa is %s (%s)." % ("running" if up else "not answering", local_url()))
        return 0 if up else 1
    if args.quit:
        if not other:
            return 0
        _u32.PostMessageW(other, WM_QUIT_APP, 0, 0)
        return 0 if _wait_for_exit(other, 60) else 1
    if already:
        if other and not args.background:
            _u32.PostMessageW(other, WM_OPEN, 0, 0)            # the one running opens Sofa (or will, once it answers)
        return 0
    try:                  # the Start menu's Sofa and this app are one app to Windows: its name on notifications
        ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (OSError, AttributeError):
        pass
    look_right()
    app = TrayApp(Keeper(), open_when_ready=not args.background, welcome=not args.background)
    app.run()
    _k32.CloseHandle(mutex)
    return 0


if __name__ == "__main__":
    sys.exit(main())
