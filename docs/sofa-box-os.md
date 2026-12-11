# Sofa Box OS: the plan

> This is the design and the plan as it was built (2026-10-31), kept for whoever works on the box. What the box
> can do today, and what has been tried on real hardware: [capabilities.md](capabilities.md).

The Sofa box grows from "a Pi that opens Sofa" into a small TV operating system that replaces a
Fire TV: its own boot screen, a home screen of apps, a browser with ad blocking, an app store of web
apps, games, a file manager and themes. It all runs on Raspberry Pi OS Lite (the box card) on a
Raspberry Pi 3 Model B+ (1 GB), and on any Debian-based small computer.

Status of each part: ☐ not started, ◐ in progress, ☑ done (and tested). Keep this file current; it is
what the next person works from.

## What it should feel like

- Turn it on: a **Sofa Box boot screen** (urban / hacker / pirate look, the theme's colours), then
  the **home screen**: big, modern, animated, all workable with a TV remote, a game controller, a
  2.4 GHz keyboard-and-mouse set, or the phone.
- **Home screen:** Continue watching (from Sofa), your apps (Sofa, Edge Music, The LJ Collection,
  Comet Courier, the browser, the store, files, games, settings, and every app you installed), games.
- **Sofa Browser:** a light browser for the TV with ad blocking built in; any site can be put on the
  home screen as an app ("Add to Home").
- **App Store:** pick an app (Pandora, YouTube TV, SomaFM…), press Install: it becomes an app on the
  home screen that opens full screen with no browser around it.
- **Games:** small games that run well on a Pi 3, worked with the remote or a controller.
- **Files:** a simple file manager for downloads and USB drives: look, play, delete, rename, move.
- **Themes:** Street (urban), Terminal (hacker), Pirate, and Sofa; they colour the boot screen and the
  home screen.

## How it's built

One Chromium, full screen (in `cage`, as the box already has), steered by the box's agent through
Chromium's own remote-control interface (the DevTools protocol, on `127.0.0.1:9222` only). Every
screen is a tab the agent opens, brings forward, lists and closes:

```
cage (one full-screen window)
 └─ Chromium --kiosk --remote-debugging-port=9222   (tabs are invisible; the agent switches them)
     ├─ Home        http://127.0.0.1:8091/box/home        always there, the first tab
     ├─ Sofa        http://127.0.0.1:8091/?tv=1           Sofa's TV pages (the box's player for video)
     ├─ apps        https://music.edgeventure.uk, YouTube (TV user agent), Pandora…  a tab each
     └─ browser     any site, with the Sofa bar (address, back, Add to Home)
 mpv               every video (Sofa's, Live TV, Files, discs), on top of everything, with the box's
                   player screen (sofa-player.lua) in place of mpv's own controls
sofa-box-agent.py (127.0.0.1:8091) + boxos.py: the home screen, apps.json, the store, icons, files,
  Sofa Shield, and the DevTools connection (a small WebSocket client, standard library only).
```

- **Why tabs, not windows:** one Chromium process is the lightest on a 1 GB Pi 3; switching is
  instant; music keeps playing in a background tab; and the agent can give each tab what it needs:
  a TV user agent for YouTube's TV site, the Sofa bar, pointer hiding, the Home key. (Tried first: a
  window manager (labwc) with one window per app; Chromium's app windows don't name themselves
  reliably, so switching would have been fragile.)
- **The Sofa bar:** added to every page that isn't Sofa's own (in a separate script world, so sites
  can't see or break it): appears when the pointer touches the top edge or on the remote's Menu key;
  Home, Back, Reload, the address (in the browser), Add to Home, Close.
- **Home key:** in every tab (added script), on the remote (CEC Root Menu → Home), on controllers
  (Xbox/PS button), and over mpv (its key map). All go to `POST /box/api/home`.
- **The player screen:** mpv draws the box's own (`sofa-player.lua`): the start card, a panel with the time line,
  Skip intro, messages, Live TV's banner, the options menu, in Sofa's typefaces and 5% in from every edge (TVs crop
  them). mpv runs with no OSC and no pointer (`--osc=no --input-cursor=no`): its desktop bar used to come up whenever
  the pointer moved and stay, the pointer being parked on it. OK, the arrows and Back are answered inside mpv; Home,
  Menu and the channel keys go to the agent. The agent sends the rest with `script-message-to sofa_player sofa <json>`.
- **Memory:** at most 4 app tabs stay open; opening a fifth closes the one used longest ago that
  isn't playing sound.
- **Ad blocking ("Sofa Shield"):** a hosts blocklist for the whole box, refreshed weekly through a
  root helper (`sofa-box shield on|off|update|allow`); on/off in Settings, with how many sites it keeps out and the
  day of its list, and the sites let through. Its list: StevenBlack's, kept to the lists in it whose licences let a
  product carry them (`boxos.SHIELD_SOURCES`); names in `shield-allow.txt` are always let through.
- **Installed apps:** `~/.config/sofa-box/apps.json`; icons in `~/.config/sofa-box/icons/` (from the
  site's manifest, apple-touch-icon or favicon).
- **Store catalogue:** `deploy/sofa-box/store.json` (curated; DRM ones say so). DRM (Netflix, Disney+,
  Prime, Spotify) needs Widevine: the installer adds `libwidevinecdm0` where Raspberry Pi OS has it; on
  a Pi 3 those services may stutter or refuse.
- **Keyboard and mouse:** 2.4 GHz sets are plain USB keyboards/mice: they work as soon as they're
  plugged in. The pointer hides after a few seconds without movement; type-to-search on the home
  screen; Backspace/Esc = Back.
- **Without the DevTools connection** (the preview on a computer, tests): opening an app gives its
  address back and the page opens it itself.

## Our own apps (live addresses)

| App | Address | Notes |
|---|---|---|
| Sofa | `http://127.0.0.1:8091/` | through the agent (the box's player) |
| Edge Music | `/box/music/` (the box's own app, since 1.1.103) | `deploy/sofa-box/music/` and `boxmusic.py`: the agent asks Edge Music's app API (repo krintoxi/EdgeVentureMusic), the page plays the song; sign-in by a code typed on a phone |
| The LJ Collection: Showroom | `https://theljcollection.com/showroom.php` | repo krintoxi/TheLJCollection |
| The LJ Collection: Manager | `https://theljcollection.com/manager.php` | needs its sign-in |
| LJ Fragrances | `https://ljfragrances.uk` | |
| Comet Courier (Snail) | **to confirm** | repo krintoxi/Snail; static game, its own IRONGATE site |
| EdgeVenture | `https://edgeventure.uk` | repo krintoxi/EdgeVenture |
| Glossy Gold Toilet guide | `https://edgeventure.uk/tguide/` | on EdgeVenture |

Private repos stay private: the box opens these at their addresses; nothing from them is copied here.

## Parts and status

1. ☑ **Shell:** Chromium with the DevTools port in the kiosk session; the agent's DevTools client
   (open, bring forward, list, close tabs; per-tab user agent; added scripts; the Sofa bar; Home key).
2. ☑ **Home screen** (`deploy/sofa-box/home/`): rows, focus and animations, remote/keyboard/mouse,
   Continue watching from Sofa, running apps, first-start setup.
3. ☑ **Apps:** apps.json, install/remove/move, icon fetching, launching and focusing, TV user agent.
4. ☑ **App Store:** store.json catalogue, store page, Install, "Add any site".
5. ◐ **Sofa Browser:** a start page (search, address, bookmarks), sites in tabs with the Sofa bar
   (address, Back, Reload, Add to Home), downloads to ~/Downloads.
6. ☑ **Sofa Shield:** hosts blocklist, root helper, weekly refresh, settings switch, counter.
7. ☑ **Files:** agent API (list/open/delete/rename/move within Downloads, Music, Videos, USB drives),
   file manager page; open videos/music in mpv, pictures full screen.
8. ☑ **Games:** a few small original games bundled (offline), remote and controller friendly.
9. ☑ **Themes:** Street, Terminal, Pirate, Sofa: home screen and boot screen.
10. ☑ **Boot screen:** "Sofa Box" Plymouth theme in the chosen style (glitch logo, boot ticker).
11. ☑ **Installer and card:** the DevTools port in the kiosk, Widevine, Sofa Shield's helper, the new
   files; the card builds it all (built on GitHub 2026-10-31, report below). Not yet tried on the Pi.
12. ☑ **Preview:** `tools/sofa-box-preview.py` shows the home screen, store, files and games on a computer.
13. ◐ **Tests and docs:** agent API tests (apps, store, files), README for the box.
14. ☑ **Credits, licences and the TV's own tracking:** Settings → This box → About → Credits and licences
   (every part on the card and every game it can install: licence and source, from `home/credits.json`) and
   Settings → Help → Your TV's own tracking (each TV maker's own steps, from `home/tv-tracking.json`).
   `tests/test_box_credits.py` checks the credits against install.sh and the games, and that games whose data
   isn't free (AssaultCube, Sauerbraten) are never installed by the card's build, which also stops if one is
   on a card.

## Where it stands (2026-10-31)

- Done and tested (tests/test_sofa_box.py: BoxOS, SofaShield, BoxBrowser with a real headless Chromium):
  the home screen and its pages, apps.json, the store, Files, games, the DevTools tab control, the Sofa
  bar (Home, Back, Reload, address, Add to Home, Close), Sofa Shield, browser policies, Home keys from
  the TV remote (CEC Root Menu), controllers and mpv.
- Browser: sites open as tabs with the Sofa bar; the start page is the home screen's Browser page. Not
  yet: a list of open tabs to switch between inside the browser (the home screen's "Open now" row
  does it for now).
- Themes: all four on the home screen and the boot screen ("SOFA BOX", lines ticking by; checked in
  real Plymouth under Xvfb). The Sofa Box logo is a **skull and crossbones in every theme** (the
  owner's wish): paint drips on Street, a screen's corners on Terminal, plain on Pirate and Sofa. The
  Sofa app keeps its couch.
- Installer/card: the card builds with everything (run 41153296635, commit 62b5837): Raspberry Pi OS
  13 (trixie), Chromium 156, cage 0.3.1, mpv 0.40, Plymouth 24 with the label plugin; sofa-box,
  -agent, -input and -cec services enabled; boot screen "sofa" in both initramfs files; sudo for the
  settings works; all box files and fonts in /usr/local/lib/sofa-box; 2.5 GB used, 1.3 GB packed.
  Since then: the box has run on the owner's Pi 3 B+ from 1.0.0 on (the setup fixes in CHANGES.md 1.0.1 to 1.1.51
  came from it); 1.1.49 is the newest card tried there as of 2026-11-10.
- Docs: deploy/sofa-box/README.md describes the home screen, store, browser and Sofa bar, Files,
  games, Settings and themes, with screenshots (docs/images/box-*.jpg).

## Not doing (for now)

- A front panel on a small screen (the MHS35 isn't part of the box any more).
- Native (non-web) apps; Android apps.
