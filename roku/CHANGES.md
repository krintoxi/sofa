# Sofa for Roku: what's new

The channel's version is in `manifest` (major, minor, build). Sofa serves the channel in its own folder as
`/roku.zip`, so a Sofa that has updated hands out the newest one; a Roku gets it when it's installed again
(roku/README.md, steps 2 and 3).

## 1.4.0 (2026-12-22)

Sofa's Street look, and every screen looked at as it's drawn (in brs-node) and measured.

- **The channel is in Street, Sofa's own look**, like the web app, the Sofa Box and the Fire TV app: hot pink on
  near-black instead of gold on navy, Sofa's word in slanted capitals with its yellow shadow, and white words on a deeper
  pink. The icon on Roku's home screen, the start-up picture and the spinner match.

- **The pairing code and Sofa's name are drawn.** Their font was named in a way Roku's documents don't have (a Font
  node takes only a font file of the channel's own), and in brs-node neither was there at all: the pairing screen had
  its QR code and no code to type. They use Roku's own bold font now, made bigger.
- **What Sofa says is at the top of the screen.** On Home it was at the bottom, behind the second row of posters, so
  picking something Sofa can't play looked like nothing happening. It's over the player too, while a video is
  converted. A problem is in white; the hint about \* stays grey.
- **Continue watching says which episode.** "S2 E3" has a line of its own: after a long name it was cut off. Long titles
  and episode names take two lines.
- **A row's name isn't under the frame of what's picked.**
- **Words that read on any picture.** A Live TV channel's name is dark or light by its colour (white was under 3:1 on
  18 of the 39 colours Sofa's own channels use). "Watched" and how far you got sit on a dark strip (over a pale
  picture they were 1.8:1).
- **The menu and the address keyboard are in the channel's colours**, with the choice you're on in pink.

## 1.3.0 (2026-12-22)

- **Pictures above the seek bar.** Rewind or fast-forward and Roku's player shows where you are, with the pictures
  Sofa already makes for the web app. They need Sofa 1.5.64 and are there once Sofa has made the video's (it does
  the one being played next, so a new video has them the second time).
- **Subtitles and those pictures have a key of their own.** Roku's player fetches them by itself, and other makers of
  channels found it leaves the sign-in out. Sofa gives the channel a key for that one video.
- **A Roku left on the pairing screen goes quiet.** It asked Sofa every two seconds for as long as it was left there, and
  with the Sofa computer off its requests piled up, up to fifteen at once. Now one is out at a time, and after three
  codes nobody used (half an hour) it waits for OK.
- **The channel's picture on Roku's home screen** is drawn at Roku's own sizes, with one for Full HD, so it's sharp and
  isn't stretched.

## 1.2.1 (2026-12-12)

- **The pairing screen has a QR code.** Point a phone's camera at it to approve the Roku, instead of finding Pair a
  TV or typing an address. Sofa draws it (Sofa 1.5.55 and newer); with an older Sofa the screen is as it was.

## 1.2.0 (2026-12-11)

- **MKV files play as they are again.** Sofa's library stopped saying what kind of file each video is (it was
  trimmed for speed in October), so the channel took every file for MP4. An MKV then failed on the Roku and Sofa
  converted it, though the Roku plays it as it is. The channel now asks Sofa for the file's kind before it plays.
  (Admins weren't affected: their library still names the file.)
- **Copies made ahead play.** Sofa makes MP4 copies ahead for TVs that can't play a show. The channel played them
  as the original's kind (an MKV's), which failed, and the episode was converted after all.
- **Converted video stops when you stop.** Leaving the player, a converted video went on being converted for a
  minute and a half, and held a place another TV could have used ("the server is busy converting"). Back, the next
  episode and switching to converting now stop or replace it.
- **Subtitles and your place line up on converted video.** Sofa's stream starts on the keyframe before the place
  asked for; the channel now takes that as its start, for subtitles and for the place it saves.
- **4K files on a Roku that isn't 4K** are converted down to 1080p, instead of failing first. Converted video is
  never taller than Sofa said it should be.
- **Live TV.** A Live TV row on Home: your favourites first, at most 150 channels, none that isn't answering. At
  home a channel plays through Sofa; away, straight from where it's streamed, without Sofa's sign-in. Sofa's own
  channels of old films play what's on by the channel's clock, then the next film. Up and down in the player change
  the channel. No row on a Kids profile, and Home doesn't wait for it.
- **Deep links.** A movie, an episode, a show's page or a Live TV channel opens from a Roku deep link, at launch or
  while the channel runs (`supports_input_launch`). See the README for trying one.
- **A spinner while Sofa gets things ready**, and Back cancels the wait (it used to leave the channel).
- **Home keeps your place.** Back from a show or the player lands on what you picked, not at the top. New titles
  show up within a minute, without leaving Home.
- **A Sofa that has just started** says it's still reading its library and asks again, rather than "nothing in the
  library yet".
- **Roku's launch beacon** (AppLaunchComplete) is sent when the first usable screen is up, as Roku's channel
  certification asks.
- **Checks without a Roku:** `roku/tests/run.sh` (the BrighterScript compiler, bslint, and the channel's logic in
  brs-node), and `tests/test_roku_channel.py` in Sofa's tests (every call the channel makes, against a running
  Sofa, and what `/roku.zip` holds).

## Before 1.2.0

- The channel's earlier changes are in Sofa's own [CHANGES.md](../CHANGES.md) (Sofa 1.4.3 and before).
