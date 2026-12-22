# Sofa for Roku

A Roku channel for Sofa: Continue watching (with the next episode once you finish one), Shows,
Movies and Live TV, a show's episodes by season (it opens on the one to watch), and Roku's own player.
Files the Roku plays itself (MKV and MP4 with H.264, HEVC on 4K Rokus, AAC and Dolby sound) play as
they are; the rest is converted by Sofa as it plays, and so is a file the Roku turns out not to play
after all. A 4K file on a Roku that isn't a 4K one is converted down to 1080p. Copies Sofa made ahead
for TVs that can't play a show play as they are. Watch progress is shared with Sofa everywhere else.
Sofa at an `https://` address works too.

What's new in each version: [CHANGES.md](CHANGES.md).

## Installing it on a Roku

Roku only installs channels from its store, or "sideloaded" ones on a Roku in developer mode. Sofa
isn't in the store, so:

1. **Developer mode.** On the Roku's remote press **Home** three times, **Up** twice, then
   **Right, Left, Right, Left, Right**. Accept the agreement, choose a password (any), and the Roku
   restarts. It then shows an address, like `http://192.168.1.40`.
2. **Get the channel.** On a computer at home, open Sofa's address with `/roku.zip` on the end, for
   example `http://192.168.1.20:8090/roku.zip` (the Server page shows yours under **Apps**). It
   downloads `sofa-roku.zip`.
3. **Install it.** On the same computer, open the Roku's address (from step 1), sign in as `rokudev`
   with the password you chose, press **Upload**, pick `sofa-roku.zip`, then **Install with zip**.
   Sofa opens on the TV.
4. **First time:** pick your Sofa (it's found on the network by itself, or type its address), then
   point your phone's camera at the QR code on the TV, or approve the code it shows on your phone
   (Sofa → your picture → Pair a TV).

Updating: the same steps 2-3 with a newer zip. The sign-in is kept. A Roku keeps one sideloaded
channel at a time. If the Roku's sign-in runs out, or someone signs it out on Sofa's Server page, it
shows a new code to approve.

## On the remote

- **OK** opens a show, plays, or tunes in to a Live TV channel; **Back** goes back (and stops
  playing, keeping your place). Back while Sofa gets something ready stops waiting for it. Back to
  Home lands on what you picked, not at the top.
- **\*** (options) on Home: use a different Sofa, or sign out.
- In the player: Roku's own controls (◀◀ ▶▶, with pictures of where you are once Sofa has made them, the **\*** menu for subtitles and sound). On a Live TV
  channel, **up** and **down** go to the next channel in the row.

## Live TV

Home has a Live TV row when Sofa has channels for you (not on a Kids profile): your favourites
first, then the rest, up to 150, without the ones that aren't answering. At home a channel plays
through Sofa; away from home, straight from where it's streamed (Sofa's sign-in is never sent
there). Sofa's own channels of old films (Retro TV, Classic Cinema) play what's on by the channel's
clock, then the next film.

## Deep links

The channel opens a title from a Roku deep link, at launch or while it runs: `contentId` is Sofa's
id for it (`m:heat:1995`, `e:the-sopranos:1:1`, a show's `s:…`) and `mediaType` is `movie`,
`episode` or `series` (a show opens on its page), or `live` with a channel's id. To try one on a Roku
in developer mode:

    curl -d '' "http://<roku address>:8060/launch/dev?contentId=m%3Aheat%3A1995&mediaType=movie"
    curl -d '' "http://<roku address>:8060/input?contentId=m%3Aheat%3A1995&mediaType=movie"   # while it runs

## How it's made

SceneGraph and BrightScript, no build step: `manifest`, `source/main.brs`, and everything else in
`components/` (`MainScene` is the channel; `Logic.brs` works things out without the screen or the
network; `ApiTask` talks to Sofa off the screen's thread; `DiscoveryTask` finds Sofa with an SSDP
search). It uses Sofa's API (`docs/api.md`): pairing (with `/api/pair/qr.png` for the QR code), a token in the `Authorization` header (the
player sends it too), `/api/library` (and `?since=` once a minute on Home), `/api/progress`,
`/api/play`, `/api/details` (the file's kind, which the library leaves out), `/api/hls` and
`/api/hls/stop`, `/api/live` and `/api/live/archive/<id>/now`.

Messages go to the Roku's debug console: `telnet <roku address> 8085`.

### Checking it without a Roku

- `sh roku/tests/run.sh`: the BrighterScript compiler and bslint over the channel (`bsconfig.json`,
  `bslint.json`), then `tests/logic_test.brs`, the checks of `Logic.brs`, in brs-node. It needs Node;
  the tools are fetched once. GitHub runs it for every change to `roku/` (`.github/workflows/roku.yml`).
- `tests/test_roku_channel.py`, in Sofa's own tests: every call the channel makes, made against a
  running Sofa the way the channel makes it, and every field it reads; and what `/roku.zip` holds
  (every file it names, under Roku's 4 MB). A change to the server the channel would trip on fails
  there.
- The whole channel runs in brs-node too: `npx brs-cli sofa-roku.zip -e`, then press keys with
  `curl -X POST localhost:8060/keypress/Select` and send deep links with `curl -X POST
  "localhost:8060/input?contentId=…&mediaType=movie"`. Its `[sofa]` lines say what it's doing.

### What only a Roku can show

Video playback itself (direct MKV, converted HLS starting at its beginning, a copy made ahead),
the pictures above the seek bar, subtitles (both carry a key of their own in
their address, in case the player leaves the sign-in out), Live TV channels through Sofa, finding
Sofa with SSDP on a real network, the 4K check (a Roku that decodes H.264 at level 5.1), up and down
in the player on a Live TV channel, and Roku's time limits on a slow Roku with a big library.
