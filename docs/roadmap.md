# Roadmap, and what Sofa doesn't do yet

Written on 2026-11-10; brought up to **Sofa 1.5.10** and **Sofa Box OS 1.1.84** on 2026-11-13. Sofa is made by one person; this is the order
of work, not a promise, and there are no dates. What has shipped is in [CHANGES.md](../CHANGES.md) and
[the box's changelog](../deploy/sofa-box/CHANGES.md); what works today, with the evidence for each line, is in
[capabilities.md](capabilities.md).

## Known limitations today

Read this before you install, so nothing surprises you.

- **The server runs on a Mac, on Linux, on Windows, or in Docker.** No NAS packages (the Docker image is how a NAS
  runs it). Python and ffmpeg are all it needs; the Windows installer brings both. Sofa for Windows (1.5.9) has run on
  GitHub's Windows machines, installer included, and not yet on a real PC; it runs while you're signed in, not as a
  Windows service, and it isn't signed yet. The one-line install
  is used daily on Macs; on Linux the test suite runs on every push, and the install was run in a clean Debian 13
  system with systemd for the record (Sofa 1.5.5, the tested-on table in [capabilities.md](capabilities.md#tested-on));
  the Docker image has run on one Linux virtual machine (arm64) and nowhere else yet. Nobody has written down
  running Sofa as a daily server on Linux or in Docker.
- **Hardware transcoding on Linux and Windows is new, and unproven on hardware.** Since Sofa 1.5.12 the graphics
  chip converts video where it passes Sofa's own test: NVIDIA's NVENC, Intel's Quick Sync, VA-API and AMD's AMF,
  beside Apple's VideoToolbox. Only VideoToolbox has run on a real chip: we have no NVIDIA card and no Intel or AMD
  graphics under Linux or Windows. An encoder that fails its one-second test is never used, so the worst case is
  x264 on the processor, as before ([what ran where](capabilities.md#the-graphics-chips-encoders)). Files a device
  plays as they are aren't transcoded at all, and the background conversion to MP4 makes the second play free.
- **No app in any TV store.** On a TV you use its browser, sideload Sofa's own Fire TV app or Roku channel, or use a
  Sofa Box. An Android TV and Google TV build of the app is new: GitHub works it on an Android TV emulator, and no
  real TV has run it ([android/README.md](../android/README.md#android-tv-and-google-tv)). There is no Apple TV,
  Samsung or LG app. The Fire TV app and the Roku channel are
  built by GitHub and **no run on a real device is on record**. Sticks that run Vega OS instead of Fire OS can't
  sideload anything.
- **The Sofa Box has run on one Raspberry Pi 3 Model B+**, the owner's. A Pi 4 or 5 has never run it; the DRM apps
  (Netflix, Disney+…), USB drives, discs and HDMI-CEC are built and tested in software and have not been tried on a real
  box; the newest card tried on the Pi is 1.1.86 (2026-11-15), **the stable card since 2026-11-17**; 1.1.87 and later meet
  a Pi for the first time at the next test.
- **The Mac card writer** (`imager/`) has written a card to a disk image in its tests and never to a real SD card.
- **Sofa Box OS on a PC** (from a USB stick since 1.1.79; since 1.1.84 it can put itself on the PC's own drive) has
  started on GitHub's machines under UEFI, BIOS and Secure Boot, and never on a real PC.
- **Live TV** plays channel lists you add and Classic Cinema from a public film archive. Tuners at home (HDHomeRun),
  an XMLTV guide and recording are new in Sofa 1.5.13, with screens since 1.5.14 (Live TV → Antenna and Recordings,
  REC in the player; [tuners-and-recording.md](tuners-and-recording.md)): no real tuner has run them. Since Sofa Box
  OS 1.1.92 (with Sofa 1.5.20) the box's own player has the guide and REC, and recordings play in it; that too is
  tested against a stand-in tuner only. Retro TV's decades (recordings of TV as it aired, played straight from a public video library) are
  on unless an admin turns them off, and never reach the public library's visitors.
- **Watch together** (Sofa 1.5.19) is in the web app and has run only in two browsers on one computer. The Sofa
  Box's own player doesn't take part yet; the Fire TV app's way in (a room's video in its page player) is built and
  has never run in the app, and the app can't start a room.
- **Not built:** subtitle downloads, photos, a caption editor, playlists in Music, lyrics,
  plugins.
- **A Sofa Box doesn't install Raspberry Pi OS's own updates by itself.** Updating the box brings the newest Sofa Box OS
  and the newest packages for what it installs (the browser, the player and the rest); the kernel and the base
  system move on with a newer card ([SECURITY.md](../SECURITY.md#which-versions-get-fixes)).
- **History from Plex, Jellyfin or Emby** (1.5.18) has run against real Jellyfin 12.4 and 10.10 and Plex's own empty
  database, never a real Plex library with history or a real Emby server; through Plex's address only the token's
  own account brings its places ([switching.md](switching.md)).
- **The secure phone remote** for a box passes through EdgeVenture's relay (the code is in `deploy/box-certs/`); it
  can be switched off, and the plain http remote works at home without it.
- **The licence isn't an open-source licence.** PolyForm Noncommercial 1.0.0: free to use, read, change and share for
  noncommercial purposes; commercial use needs EdgeVenture's licence. Versions before 1.5.4 stay MIT.
- **One maintainer, one tester.** Issues get read; there is no support line.

## Done

The last few weeks, from the changelogs:

- **Sofa 1.5.x:** Retro TV's decades off unless turned on (1.5.0), then on by default again (1.5.6); away from
  home, Live TV plays straight from the channel and never through your Sofa; every video on a box plays in the
  box's own player with its start card; big skips in converted video; the Pi 3 quicker (rows as layers the graphics
  chip slides); the licence, `NOTICE`, `TRADEMARKS.md`, `CONTRIBUTING.md`.
- **Sofa Box OS 1.1.5x and 1.1.60:** a stable and a testing update channel with weekly updates off by default; the
  first start survives Raspberry Pi Imager's settings; Home says when the Pi is short of power or hot; credits and
  licences for every part on the card, and where each TV brand hides its own tracking switch; Sofa Box OS by name in
  Raspberry Pi Imager through the box's own list; the Mac card writer (beta); the x86-64 PC and VM image; the
  `rpi-image-gen` prototype; fourteen games of its own on two engines, with several controllers.
- **The record:** [capabilities.md](capabilities.md) with its tested-on table, [hardware.md](hardware.md), the issue
  templates, this page and [compare.md](compare.md).
- **Sofa 1.5.9 and 1.5.10:** Sofa for Windows, an installer with its own Python and ffmpeg, built and run on GitHub's
  Windows machines on every change; Sofa reads the computer it's on, spreads its background work over the cores and
  gives memory back.
- **Sofa Box OS 1.1.61 to 1.1.84:** the box on a PC from a USB stick, and installed on the PC's own drive; what the
  Pi 3 showed with 1.1.73, fixed in 1.1.80 and 1.1.81; the player reading ahead by memory; Kharrow, a 3D action game on the
  box's own engine.
- **Sofa 1.5.18: coming from Plex, Jellyfin or Emby.** Everyone's watched titles, places and likes, from a copy of
  Plex's or Jellyfin's database or from their addresses, with a dry run first ([switching.md](switching.md)).
- **Sofa 1.5.17: the public demo, built.** One switch locks a Sofa down for anyone to open: nobody at home, so
  no admin over the web; only titles with a rights record, played from their publishers; Live TV from a checked
  list, never relayed; no trackers; rate limits; a nightly reset. A seed tool builds the free library from Wikimedia
  Commons and checks the channels; `deploy/demo/compose.yml` runs it in Docker. Not hosted yet.
- **Sofa 1.5.5: Sofa in Docker.** A `Dockerfile` and a `compose.yml` on the computer's own network, the image
  published as `ghcr.io/krintoxi/sofa` by GitHub; in a container, Updates says to pull the new image.

## Next

In order. Each one ends with a line in the tested-on table.

1. **The stable card.** The owner tests the current card on the Pi 3 B+; the first card that passes is marked stable
   (`deploy/sofa-box/STABLE`), and boxes on the Stable channel start getting updates.
2. **A Pi 4 and a Pi 5 pass**, including what HEVC and 4K actually do there. If you have one, a
   [hardware report](https://github.com/krintoxi/sofa/issues/new/choose) is the most useful thing you can send.
3. **The DRM apps on a real box:** Netflix, Disney+, Prime Video, Max, Spotify opened on a Pi, with what played, at what
   size, written down.
4. **The Fire TV app and the Roku channel on real devices**, with the Fire OS or Vega OS check published where people
   install from, and a move from the public signing key in the repository to a private one (a one-time reinstall).
5. **The Mac card writer's first real SD card**, and **a real PC** for the x86-64 image.
6. **The Pi 3 under 100 ms a key press**, measured on the Pi from its own reports (1.1.57 did the work).
7. **Raspberry Pi Imager's own OS list.** Ready to send: the sublist Raspberry Pi's list would read (the stable card
   alone, published beside our own list), a preview laid out as their list would show it, and the request with every
   answer ([launch/raspberry-pi-imager-listing.md](launch/raspberry-pi-imager-listing.md)). Left: a card written from
   the preview in Imager, the owner's choice of contacts and boards, and sending it. Their form asks whether the OS
   updates itself; to answer yes, the box first has to install Raspberry Pi OS's own security updates.
8. **A public demo** you can open without installing anything: a Sofa with a free library, run as its own instance.
   The software and the recipe are built (Sofa 1.5.17, [public-demo.md](public-demo.md)). What's left:
   - the machine and a Cloudflare account of its own;
   - a DMCA agent;
   - terms and a privacy notice;
   - a lawyer's view;
   - the channel list.

## Later

- **Linux and Docker written up as a daily server** (the image exists since Sofa 1.5.5; a week of real use on a
  Linux box or a NAS, with what went wrong, is what's missing).
- **The graphics chip's encoders on real chips:** NVENC on an NVIDIA card (a rented one does), Quick Sync and VA-API
  on Intel's graphics, VA-API and AMF on AMD's, each with what it measured written into the tested-hardware table.
- The **Google TV** build on a real, low-cost Google TV device (GitHub already works it on an Android TV emulator),
  and its package registered before Google's developer verification reaches every country in 2027.
- **Google's arm64 Chrome** on the Pi 4 and Pi 5 for the DRM apps where Raspberry Pi OS's Chromium falls short.
- **Games:** a light and a full tier per game, freeing the home screen's graphics memory while a native game runs.
  (Your phone as a controller came in Sofa Box OS 1.1.108.)
- The phone remote's relay encrypted end to end, and moved to its own machine.
- **Subtitle downloads**, a **caption editor**, and the Roku channel brought level with the Fire TV app.
- **Watch together on the Sofa Box and in the Fire TV app's own player:** both players would report where they are to
  a fraction of a second and take a speed nudge (the box's agent and the app, so a Box OS version and an app build);
  a room started from the Fire TV app; two real screens side by side, measured.
- Roku store certification; a Vega OS app if Amazon's web-view route allows a server of your own.
- **Tuners and recording on a real HDHomeRun** (built against a stand-in in 1.5.13 and 1.5.14), and on a Sofa Box with
  one: REC in the box's own player (built in 1.1.92), a TV remote's REC button over HDMI-CEC, and an over-the-air
  recording played on a Pi.
- A native **Apple TV** app (tvOS has no web view, so it has to be native).

## Not planned

- Accounts with EdgeVenture, a cloud, ads, telemetry, or "premium" features. Playback stays free.
- Android apps on the Sofa Box, or a front panel for a small screen.

## How to help

- Run it and say what happened: [a bug report or a hardware report](https://github.com/krintoxi/sofa/issues/new/choose),
  with the box's **Send a report** code if it's a box. Testers for a Pi 4, a Pi 5, a Fire TV stick, a Roku, a Windows
  PC, an Android phone as the box's remote, and Linux or Docker as a daily server are the ones most needed.
- Questions and ideas go in [Discussions](https://github.com/krintoxi/sofa/discussions).
- Fixes and improvements are welcome under [CONTRIBUTING.md](../CONTRIBUTING.md), which says where to start; open an
  issue first for anything bigger than a fix.
