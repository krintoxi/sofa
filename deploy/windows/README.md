# Sofa for Windows

Sofa's server as a Windows app: an installer that brings its own Python and ffmpeg, an icon by the clock that shows
Sofa running and opens it, start with Windows, an uninstaller, and a firewall question that says what it's for. One
code base: the same `sofa/` runs on a Mac, on Linux, in Docker and on Windows; what only Windows needs is in
`sofa/windows.py` (Windows' own APIs, through ctypes) and `sofa/winapp.py` (the app).

How to install and use it: [docs/install.md, "On Windows"](../../docs/install.md#on-windows).

## What's here

| | |
|---|---|
| `sofa.iss` | the installer (Inno Setup 6.6 or newer: the dark pages) |
| `sofa-tray.pyw` | what the Start menu and "start with Windows" run: the app in the notification area (`sofa/winapp.py`) |
| `wizard-*.bmp` | the installer's pictures (Sofa's icon on its own dark background, at 100% and 200%), made from `client/icons/icon-maskable-512.png` with macOS's `sips` |
| `sofa.ico`, `sofa-stopped.ico` | the app's icons: Sofa's own colours while it runs, grey while it starts or is stopped. Made from `client/icons/icon-512.png` at 16 to 256 pixels (PNG inside the .ico); the grey one through macOS's Generic Gray colour profile |

Elsewhere: `tools/windows-deps.py` (the Python, ffmpeg and certificate authorities it carries, at fixed versions,
checked byte for byte),
`tools/windows-build.py` (puts it together in `build/windows/Sofa`), `.github/workflows/windows.yml` (builds,
tests and releases it), `tests/test_windows.py`, `tools/windows-long-run.py` (memory, what's held open, processor time
and files over hours, beside another version; `.github/workflows/windows-long-run.yml` runs it).

## How it's built

GitHub builds it on `windows-latest` from every change to Sofa (`.github/workflows/windows.yml`):

1. `python tools/windows-build.py`: Sofa's code (exactly what an update replaces: `CODE` in `sofa/updater.py`) into
   `build/windows/Sofa`, Python 3.14.10 (python.org's embeddable build) into `vendor\python` and ffmpeg 9.0.2 (Gyan
   Doshi's full build with shared libraries, the one ffmpeg.org points to for Windows: x264, chromaprint for Skip
   Intro, the GPU encoders) into `vendor\ffmpeg`, without `ffplay`, and Mozilla's certificate authorities as curl
   publishes them into `vendor\certs\cacert.pem` (below, "Websites' certificates"). The licence page's text goes
   in `build\windows\LICENSE.txt`, each paragraph on one line so the page wraps it itself.
2. Sofa's whole test suite with that Python.
3. `iscc /DAppVersion=<version> deploy\windows\sofa.iss` → `build\windows\sofa-<version>-windows-x64-setup.exe`
   (108 MB; about 300 MB once installed, most of it ffmpeg).
4. The installer is run there: installed with no questions, Sofa started as the Start menu starts it, its page
   asked for, its library where it was told, Quit, uninstalled, and what each step left looked at.
5. On `main`: a release `sofa-v<version>` with the installer and its SHA-256, and the release `sofa-for-windows`
   with the newest as `sofa-windows-x64-setup.exe`.

On a Windows PC of your own (Python 3.9 or newer, Inno Setup 6.6 or newer): `python tools\windows-build.py`, then
`"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=1.5.9 deploy\windows\sofa.iss`.

When GitHub can't build it: step 1 runs on a Mac or Linux too (`python3 tools/windows-build.py`). Only `iscc` needs
Windows: copy `deploy/windows`, `build/windows` (without `downloads`) and `LICENSE` there and run step 3 (half a minute
in the virtual machine below).

To move to a newer Python or ffmpeg: the version, address and SHA-256 in `tools/windows-deps.py`, together.

## What it puts where

| | |
|---|---|
| `%LOCALAPPDATA%\Programs\Sofa` | Sofa, for the person who installed it (no administrator needed: Sofa updates its own code in place, so the folder has to be theirs) |
| `...\Sofa\vendor\python`, `...\vendor\ffmpeg`, `...\vendor\certs` | the Python and ffmpeg it runs with and the certificate authorities it checks websites with, its own, nothing shared with the rest of the PC |
| `HKCU\...\Uninstall\{61DF8341-...}_is1` | Settings → Apps' entry; the app keeps its version the one that runs (after Server → Updates too) |
| `...\Sofa\data` | accounts, watch history, settings, artwork, backups, `sofa.log`: made on the PC, never shipped |
| the library | where the installer's "Your library" page said (`%USERPROFILE%\Entertainment` unless changed): Shows, Movies, Music, Music Videos, Inbox |
| Start menu | **Sofa** (and on the desktop when ticked) |
| `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, `Sofa` | start with Windows (ticked by default; the app's menu turns it on and off) |
| Windows Firewall | two inbound rules named **Sofa** for Sofa's own `python.exe`, when allowed (an administrator's yes, which Windows asks as "Network Command Shell"): allowed on private networks, blocked on public ones (so Windows doesn't ask about Python there). Any other rule for that `python.exe`, such as the ones Windows makes when its own question is answered, is taken away first, and on uninstall |
| `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem`, `LongPathsEnabled` | only when "longer than 260 characters" is ticked (an administrator's yes) |

## How Sofa runs on Windows

- The app (`pythonw.exe deploy\windows\sofa-tray.pyw`) runs `python.exe -X utf8 sofa.py serve` with no window and its
  output added to `data\sofa.log`, inside a Windows job object: when the app ends, however it ends, Windows ends the
  server and every ffmpeg it started. The server has a console nobody sees, which its ffmpegs share, so no window
  flashes up when one starts.
- It's started again when it stops (after 15 seconds, like launchd's ThrottleInterval on a Mac), at once when it
  asks to be (after an update: exit code 75, since a Windows process can't replace itself the way `os.execv` does),
  and after five stops in two minutes it's left stopped, with a notification and **Open the log** in the menu.
- A server that runs but hasn't answered eight looks in a row (two to three minutes) is said to: the icon goes grey,
  the menu says **Sofa isn't answering**, and one notification says it. It isn't ended by itself, because a recording
  or a conversion in it may still be going: **Restart Sofa** in the menu does that.
- **Quit**, signing out, shutting down and the installer ask the server to stop through a named event it watches
  (`SOFA_STOP_EVENT`): it takes back its Bonjour and SSDP announcements first, the way SIGTERM is used elsewhere.
- **Open Sofa** (the icon, its menu, the Start menu) while Sofa is stopped starts it, says so, and opens the browser once
  it answers. What Windows can't open (a browser, the log, an Inbox on a drive that isn't there) is said in a notification.
- The app is drawn at the screen's own scale (per monitor), and its menu is dark when Windows' apps are.
- One app per Sofa folder: opening Sofa from the Start menu again opens the browser instead.
- Windows' own versions of what Sofa uses elsewhere: Bonjour through Windows' DNS-SD service (no Apple Bonjour
  needed; Windows 10 1809 and newer), staying awake with `SetThreadExecutionState` (not `caffeinate`), drive letters
  for Server → Storage (not `/Volumes`), the CPU and memory from Windows itself, below-normal priority for background
  conversions (not `nice`), and Sofa's port taken exclusively (on Windows, `SO_REUSEADDR` would let a second Sofa
  share it).
- Python runs in UTF-8 mode, so names and text are UTF-8 as on a Mac or Linux, not the PC's old code page.

## The home network

Windows Firewall lets phones and TVs reach Sofa on a private network only. Windows 11 starts every new network as
**Public**, so on a new PC they often can't. The app asks Windows what the network is (its Network List Manager, in the
app's own process: every 15 seconds while phones are kept out, once a minute otherwise) and, when it's Public, its menu says so and offers **Make this network
Private** (Settings → Network & internet), the icon's tip says "on this PC only", and one notification says it once. When it's
been made Private, another gives the address to open on them.
The log has a line each time it changes ("Sofa app: Windows has ... as Public").

## Websites' certificates

Python checks a website's certificate against Windows' list of certificate authorities. A newly installed Windows
holds a few dozen and fetches the rest when its own programs first need them, which Python never makes it do. On a
new Windows 11, Sofa's Python couldn't check api.themoviedb.org (TMDB, where show and movie details come from),
archive.org or python.org. So the installer carries Mozilla's list as curl publishes it (`vendor\certs\cacert.pem`,
pinned in `tools/windows-deps.py`), and the app gives the server `SSL_CERT_FILE` pointing at it: Python then counts
both lists. One set by an IT person stays as it is.

## Updates

**Server → Updates → Update now** replaces Sofa's code in place, as on a Mac (`sofa/updater.py`, `sofa/swap.py`);
the app starts the new version. The Python, ffmpeg and certificate authorities in `vendor\` change only with a newer installer, which installs
over the old one and keeps `data\` and the library.

## Signing (a step for the owner)

There's no code-signing certificate yet, so Windows SmartScreen says it doesn't recognise the installer ("Windows
protected your PC": **More info**, then **Run anyway**). Python's own `python.exe` and `pythonw.exe` inside are signed
by the Python Software Foundation; the installer, its uninstaller and ffmpeg's files aren't.

To sign:

1. Get a code-signing certificate: an OV certificate from a certificate authority (the name on it is checked; about
   $200-400 a year, delivered on a hardware token or in a cloud HSM), or Microsoft's Azure Trusted Signing (a monthly
   fee; the identity check takes days). An OV certificate still builds SmartScreen reputation over the first
   downloads; there's no instant pass any more.
2. Sign with the Windows SDK's `signtool`. Inno Setup signs the installer and the uninstaller itself:

   ```
   iscc /DSign /DAppVersion=1.5.9 "/Ssofa=signtool.exe sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /f sofa.pfx /p PASSWORD $f" deploy\windows\sofa.iss
   ```

   (with a token or a cloud HSM, its own `signtool` arguments instead of `/f` and `/p`).
3. In `.github/workflows/windows.yml`: the certificate as repository secrets (or the signing service's
   credentials), and the `iscc` line above in the "Build the installer" step. ffmpeg's files can be signed the same
   way before step 3, in `build\windows\Sofa\vendor\ffmpeg\bin`.

## What has been tested, and how

On GitHub's Windows machines (Windows Server, `windows-latest`), on every change:

- Sofa's whole test suite with Python 3.9 and 3.12 (`.github/workflows/tests.yml`) and with the Python 3.14 the
  installer carries, real ffmpeg 9.0.2 included; the box's tests are skipped there, with the reason
  (`WINDOWS_SKIPS` in `tests/__init__.py`): Sofa Box OS is Linux.
- `tests/test_windows.py`: the server in its job object stopped cleanly and its child processes gone with it; the
  app started, asked for its status, started a second time (the first stays), quit; Windows' own Bonjour, staying
  awake, drive letters, the port Sofa's alone; start with Windows (and Task Manager switching it off).
- The installer, end to end (above, "How it's built", step 4): both firewall rules made, Settings → Apps' version
  kept the one that runs, the app saying what the network is, and every rule for Sofa's Python (one Windows would
  have made included) gone after uninstalling; the network made Private while Sofa runs, and the app seeing it.
- After a change to the app, `tools/windows-long-run.py` for 45 minutes, left alone and in use.

On Windows 11 Pro on Arm in a virtual machine (QEMU on an M4 Mac mini; Sofa's x64 build emulated), with a person's
desktop, by hand, on 2026-12-11 (1.5.49, 1.5.51 and this version's installer):

- the wizard's pages as a person sees them, the licence, Windows' permission question ("Network Command Shell"), the
  last page and the browser opening on Sofa's welcome page;
- on a Public network (what Windows 11 made of the VM's): no question about Python, one notification and the menu
  saying phones and TVs can't reach Sofa, **Make this network Private** opening Settings → Network & internet; from
  outside the VM Sofa answered on Private and not on Public, and the app saw the change within two minutes;
- the icon, its tip and menu (mouse and keyboard), clicking it to open Sofa, start with Windows after a real restart
  and sign-in, a clean stop at shutdown;
- **Update now** from 1.5.49 to 1.5.51 (back in 30 seconds, started again by the app);
- websites' certificates: without `vendor\certs`, Sofa's Python couldn't check api.themoviedb.org, archive.org or
  python.org on that Windows (24 authorities in its list); with it, all of them;
- uninstalling: the data question, Windows' permission question, nothing left running or in the firewall.

In the same virtual machine on 2026-12-22 (1.5.62, its installer built there):

- made Private in Windows, the network was seen as Private two seconds later, with a notification giving the address;
- a server frozen on purpose was said to be silent after 2 minutes 40, by a notification, and to answer again ten
  seconds after it was let go;
- three hours beside 1.5.59, one pair left alone and one in use (20,993 requests answered by each). Processes started
  per hour: 4, not 64. Processor time of everything else Sofa starts: 1 second an hour, not 58; the app's own: 3
  seconds, not 7. The app's memory went from 30 to 34 MB in the first two hours and stayed at 33 to 34 after that
  (1.5.59: 30 MB throughout); the server's stayed at 61 to 63 MB. What they hold open, the log and the temporary files
  didn't grow, and nothing was left running after Quit. Three hours, not weeks;
- uninstalled from the desktop with Sofa running: nothing left running, in the firewall or in Settings → Apps; the data
  folder kept, as a quiet uninstall does. (Uninstalled over SSH while Sofa ran on the desktop, the app and server kept
  running: the message that asks the app to quit doesn't cross from one Windows session to another. Quit Sofa first
  when uninstalling that way.)

**Not yet on a real Windows PC.** Nobody has run it on a PC at home: Windows 10, a real x64 processor, the graphics
chip's encoders, a TV or phone finding Sofa by SSDP or Bonjour (the VM's network passes no multicast), playback to a
real device, and antivirus programs other than Microsoft Defender. GitHub's machines are Windows Server with no one
signed in at a screen and no home network.

## Known limits

- 64-bit Windows 10 (1809) or 11 only; no ARM64 build.
- Task Manager lists Sofa as Python (it is Python: `pythonw.exe` for the app, `python.exe` for the server).
- Sofa runs while you're signed in (start with Windows), like Plex's Windows app; not as a Windows service.
- The graphics chip converts video when it passes Sofa's own test (NVIDIA's NVENC, Intel's Quick Sync, AMD's AMF:
  this ffmpeg has all three), and x264 on the processor otherwise. None of the three has run on a real chip yet:
  GitHub's Windows machines have none. Server → Overview → This computer shows what was found.
- A USB drive "as it is" (sorted with links, `auto_drives`, what a Sofa Box does) needs Windows' Developer Mode for
  symbolic links. The usual way, a library folder on the drive (Server → Storage), doesn't.
- Mapped network drives aren't listed under Storage; a folder on one can still be added by its path.
