# The Sofa API (for apps)

What the Fire TV app, the Roku channel and the Sofa box use, and what any other app can use. This
is **API version 1**: things are only added to it. Anything that would break an app gets a new
version number (in `/api/info` and the Bonjour record), and the old one keeps working.

Everything is plain HTTP and JSON on the Sofa computer's port (8090 unless changed), at home or
over Tailscale.

## Finding Sofa

- **Bonjour (mDNS):** service type `_sofa._tcp`, with `version`, `api` and `path` in its TXT record.
  Android: `NsdManager`; Apple: `NWBrowser`; Linux: `avahi-browse -rt _sofa._tcp`.
- **SSDP:** an `M-SEARCH` for `ST: urn:sofa-media:device:Sofa:1` to `239.255.255.250:1900` is
  answered with `LOCATION: http://<address>:<port>/api/info`, even when TV sharing is off. For
  devices without Bonjour (Roku).
- Or the person types the address the Server page shows.

`GET /api/info` (no sign-in) proves it's Sofa:

```json
{"sofa": true, "name": "Sofa", "version": "1.1.0", "api": 1, "port": 8090, "id": "cf648b1d-..."}
```

`id` stays the same for the computer, so an app can remember which Sofa it was paired with.

## Signing in: pairing

Nobody should type a password with a remote. An app shows a code; someone approves it on a phone.

1. `POST /api/pair/start` with `{"name": "Living room"}` → `{"code": "482917", "poll": "<secret>", "expires": 600, "url": "http://…/#/pair/482917", "qr": "/api/pair/qr.png?code=482917"}`.
   Show the code (as `482 917`) and a QR code of `url`. A device that can't draw one (Roku) shows the picture at
   `qr` (Sofa 1.5.55): a black-on-white PNG of `url`, about 300 pixels square, with its light border. It needs no
   sign-in, works at home and over Tailscale only (403 elsewhere), and only while the code is waiting (404 after).
2. Every 2 seconds: `GET /api/pair/poll?poll=<secret>` → `{"state": "waiting"}`, then
   `{"state": "approved", "token": "<token>", "user": {…}}` once someone approved it (Sofa on a
   phone: **Pair a TV**, or scan the QR), or `{"state": "expired"}` (start again).
3. From then on send `Authorization: Bearer <token>` with every request. The token lasts like a
   browser sign-in and shows under Server → People → Signed-in devices, where it can be signed out.

Every `POST` also needs the header `X-Sofa: 1` and a JSON body (`{}` when there's nothing to send).
A `401` means the token was signed out: pair again.

## Who's watching

- `GET /api/session` → `{"user": {"id", "name", "admin", "adult", "kids", "avatar", "pin"}, "name", "version", "profiles": <count or false>}`
- `GET /api/profiles` → `{"profiles": [{"id", "name", "avatar", "locked", "pin", "kids"}], "me": <id>}`
- `POST /api/profiles/switch` `{"id": 3, "code": "1234"}` (code only for locked profiles) → `{"ok": true, "token": "<new token>"}`:
  use the new token from then on.

## The library

- Every movie and episode in the library's list may carry `"langs": {"a": ["en", "es-419"], "s": ["es"], "n": 2,
  "by": "name", "dual": true}`: its sound's languages, its subtitles', how many sound tracks when more than the
  languages say, `"by": "name"` when a language is only from the file's name, `"dual"` when a name says two or more and
  the file hasn't said which. A show's `langs` gathers its episodes' (`"some": {"es": 12}`: in 12 of them), and its
  `"each"` is the `langs` of every episode that has none of its own (most of a show's episodes are alike, so it's said
  once; an episode Sofa knows nothing of has `"langs": null`). Left out
  when Sofa knows nothing. `"original"` is the language the title was made in, from TVmaze or TMDB.
- `GET /api/details/<item id>?<the same device answers as /api/play>` → that file in full (Sofa 1.5.23):
  `{"read", "video": {"quality", "width", "height", "codec", "hdr", "fps", "bit_rate"}, "audio": [{"code", "by", "name",
  "codec", "layout", "bit_rate", "title", "default", "commentary"}], "subs": [{"code", "by", "name", "kind": "text" |
  "picture" | "file", "format", "forced", "sdh"}], "languages", "original", "file": {"size", "ext", "duration",
  "bit_rate", "chapters", "added", "modified"}, "play": {"mode", "why"}, "has": {"intro", "scrub"}}`. Unlike
  `/api/play` it starts nothing (no Skip Intro search, no scrubbing pictures).
- `GET /api/library` → `{"generated", "reading", "shows": [...], "movies": [...], "likes": [...], "adult": {...} (only for adult profiles)}`.
  `reading` is true just after Sofa starts, before its first read of the folders is done: the lists may be empty
  then, so say so and ask again in a few seconds rather than show an empty library.
- The Adult section's top lists (only for a profile with Adult on; 404 for anyone else and on a public Sofa):
  `GET /api/adult/top` → `{"sites": [{"id", "name", "on", "home", "terms"}], "periods"}`;
  `GET /api/adult/top/<site>?cat=<slug>&period=week|month|all|rated` → `{"state": "ready"|"reading"|"down", "items", "cats"}`
  (never waits on the site: ask again while it says `reading`); `GET /api/adult/top/<site>/v/<id>` → one video
  (`embed` is the site's own player); `GET /api/adult/kept` → `{"kept", "played"}`;
  `POST /api/adult/kept` `{"site", "id", "keep": true|false}` (no `keep`: it was played);
  `POST /api/admin/adult-sites` `{"site", "on"}` (admins).
- `user.adult` in `/api/session` is true only when an admin switched Adult on for the person **and** the person has
  said they are 18 or older. `user.adult_ask` is true while the switch is on and they haven't: show them the
  question and send `POST /api/adult/age` `{"ok": true}` on their yes.
  `GET /api/library?since=<generated>` answers `{"same": true}` when nothing changed: ask that
  once a minute.
- A show: `id`, `name`, `poster`, `backdrop`, `logo`, `summary`, `genres`, `premiered`, `network`,
  `rating`, `added`, `seasons: [{"n", "poster", "episodes": [...]}]`, `extras`, and when known
  `missing`, `next_air`.
- A movie: `id`, `title`, `year`, `poster`, `backdrop`, `summary`, `genres`, `runtime`,
  `certificate`, `collection`, `added`, `duration`, `height`.
- An episode: `id`, `s`, `e` (`e2` for double episodes), `title`, `summary`, `aired`, `thumb`,
  `runtime`, `duration`, `height`, `subs`.
- The list doesn't say what kind of file each movie and episode is (it was left out to keep the list small;
  only an admin's list carries `file`). An app that picks its player by the container, MP4 or MKV, asks
  `GET /api/details/<item id>` first and reads `file.ext`.
- Empty fields are left out. Pictures (`poster`, `thumb`, …) are paths like `/art/shows/…?v=…`:
  add `&w=480` for a picture that wide. Pictures load without signing in at home (TV picture
  loaders can't send headers).

## Watch progress

- `GET /api/progress` → `{"<item id>": {"t": seconds, "d": duration, "done": bool, "at": ms}}`
- `POST /api/progress/<item id>` `{"t": 1234.5, "d": 3600, "done": false}` (every 10 seconds or
  so while playing, and when stopping), or `{"clear": true}`.

## Playing

1. `GET /api/play/<item id>?mkv=1&hevc=1&hevc10=0&ac3=1&vp9=0&maxh=1080` (say what the device plays
   itself; `hevc10` is 10-bit HEVC, and when it's left out `hevc` counts for both; `maxh`, if given, is
   the tallest picture it plays smoothly, and taller videos are converted down to it) →
   `{"mode": "direct" | "remux" | "transcode", "url", "duration", "audio": [...], "subtitles": [{"label", "lang", "url"}], "markers": [{"kind": "intro" | "credits" | "recap", "start", "end"}], "max_height"}`
   (`max_height`: `maxh` when the video is converted because of it; pass it on as `h` below).
   `"ahead": true` (Sofa 1.5.47) means Sofa made an MP4 copy of this video ahead of time for devices like this one:
   `url` is then `/media/<id>/ahead`, always MP4, and `mode` is how that copy plays (usually `direct`). Play it as
   MP4 whatever the original was.
   Each of `audio` is `{"index", "label", "lang", "default", "code", "by", "codec", "layout"}` and each of
   `subtitles` also has `"code"`, `"forced"` and `"sdh"` (Sofa 1.5.23): `lang` is the file's own tag (`"spa"`,
   `"und"`), `code` is Sofa's reading of it (`"es"`, `"es-419"`, or `null`: not labelled) and `by` how it knows
   (`"tag"`, `"title"`: the track's name, `"name"`: the file's name). `label` is in English, ready to show; build
   your own from `code` to name languages in the device's language. Pass `audio=<index>` to `/api/hls` or the
   stream for another sound track.
2. `direct`: play `url` (`/media/<id>/file`, supports `Range`). Otherwise ask for HLS:
   `GET /api/hls/<id>?mode=<mode>&t=<start seconds>&h=720` → `{"url": "/media/hls/…/index.m3u8", "session": "<id>", "start": 1234.5}`
   (or play `/media/<id>/stream?mode=<mode>&t=<start>` as one MP4 stream).
   - Position 0 in the stream is `start` seconds into the video. That's `t`, or a little before it: a copied
     (`remux`) stream begins on the keyframe before `t`. Use `start`, not `t`, for subtitles (add `?offset=<start>`
     to their `url`) and for the place you save. `duration` from step 1 is the whole video's.
   - `audio=<index>` picks another sound track, `burn=<stream index>` draws a picture subtitle track onto the video.
     Changing either (or the place) while a stream plays: ask again with `replace=<session>`, and the old one stops
     first, so it doesn't hold a place another TV could use.
   - `POST /api/hls/stop` `{}` stops every stream converting for you (your token): send it when the person leaves
     the player. Sofa stops a stream nobody has asked for in 90 seconds anyway, but until then it counts against
     the few Sofa converts at once ("The server is busy converting", a 503).
   - The playlist grows while Sofa converts (an HLS "EVENT" playlist): start at its beginning, and
     don't speed up or jump to catch a "live" edge. When the player runs out, wait for ~10 seconds
     of video before going on, rather than stopping every few seconds.
   - `h` (360, 480, 540, 720, 1080) caps the picture. Without it Sofa picks the tallest picture this
     computer converted that kind of video fast enough at before.
3. Subtitles: each `url` is WebVTT. Scrubbing pictures: `/media/<id>/trick.json`, then
   `/media/<id>/trick/<n>.jpg`. The same pictures as one BIF file, which is what a Roku's player reads (Sofa 1.5.64):
   `/media/<id>/trick.bif`, a picture every 10 seconds, 320 pixels wide. For a converted stream add
   `?offset=<start>`, like the subtitles.
4. A player that fetches the subtitles and the BIF file by itself, without your `Authorization` header (a Roku's may):
   add `keys=1` to `/api/play`. The answer then has `"key"`, to put in those addresses as `k=<key>`, and `"scrub"`:
   whether this video's pictures are made yet (if not, asking has Sofa make them next). A key opens only this video's
   subtitles and BIF file, at home or over Tailscale, for 12 hours or until the sign-in that asked for it ends.

Media addresses take the same `Authorization` header (ExoPlayer: `DefaultHttpDataSource` request
properties; Roku: `HttpHeaders` on the content node).

## Live TV

- `GET /api/live` → `{"channels": [...], "cats", "playlists", "eras", "away", "rev"}` (`cats`: the groups in order). Each channel: `id`, `name`,
  `group`, `fav`, and when known `logo` (a full address or a path on Sofa; may be an SVG or a `data:` address, which a
  TV may not draw), `number`, `about`, `color` (`#rrggbb`), `alt` (the same channel from other lists, to try when it
  doesn't play), `down` (it didn't play when Sofa last looked: only admins see these), `src` (see `away`), and
  `"archive": true` for Sofa's own channels of films from the Internet Archive.
- Playing a channel:
  - `archive`: `GET /api/live/archive/<id>/now` → `{"film": {"url", "title", "length", …}, "offset", "left", "next"}`.
    Play `film.url` (an MP4 on archive.org, no `Authorization` header) from `offset` seconds; when it ends, ask again.
  - otherwise at home: `/live/<id>/index.m3u8` with the `Authorization` header (Sofa relays the channel).
  - `"away": true` (away from home, or the public library): Sofa doesn't relay. A channel with `src` plays straight
    from `src`; one without can't be played from there.
- `GET /api/live?rev=1` → `{"rev"}`: when it's the `rev` you have, the list hasn't changed.
- A Kids profile gets 403 from every `/api/live` call: leave Live TV out for it.

## Sofa's apps

- `GET /api/apps` → `{"firetv": {"version", "size", "at"} | null, "fetching", "error", "offline"}`: the
  Fire TV app the Sofa computer keeps (`/firetv` serves it).
- `POST /api/apps/firetv/install` (signed in, at home) installs or updates it on the device asking,
  over ADB (port 5555, "ADB debugging" on); `GET /api/apps/firetv/install` says how it's going:
  `{"state": "preparing" | "connecting" | "approve" | "copying" | "installing" | "opening" | "done" | "failed", "message", "progress"}`.
- Inside the app, `SofaNative.appVersion()` is its build; Sofa offers "Update" when `firetv.version` is newer.
  `SofaNative.live` is there when the app's player takes Live TV's channels (1.2 and later).

## Being a screen (the phone remote)

An app on a TV can be told what to play by the person's phone:

- `GET /api/screen/wait?id=<random id for this app>&name=Living%20room&tv=1` waits up to 25 seconds
  and returns `{"commands": [...]}`: `{"cmd": "play", "item": "<id>", "t": 0?}`, `toggle`, `pause`,
  `resume`, `seek` (`t`), `skip` (`by`), `next`, `stop`. Ask again straight away.
- `POST /api/screen/state` `{"id": "<same id>", "state": {"item", "t", "d", "paused"}}` every few
  seconds while playing (and `{}` when stopped), so the phone's remote shows it.
