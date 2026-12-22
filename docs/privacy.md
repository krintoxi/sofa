# Privacy: offline, and no logs

Sofa is built to be yours: it runs on your computer, for the devices in your home, and it
doesn't need anyone else to work.

## Everything is on the Sofa computer

The web app, its fonts, the video player, the QR code on the Server page, the artwork, the
previews and the library are all served by the Sofa computer itself. A phone, laptop or TV
browser at home asks Sofa for everything and nothing else. With the internet down, every device
at home can still open Sofa and watch everything in the library.

The one exception is **Live TV**: its channels are on the internet, by nature.

## What uses the internet, and only if you want it

| What | Talks to | Switch it off |
|---|---|---|
| Show details and artwork | TVmaze | Server → Settings → Shows from TVmaze |
| Movie details and artwork | iTunes Store and Wikipedia, or TMDB with your key | Server → Settings → Movies from the iTunes Store and Wikipedia; remove the TMDB key |
| A music CD's names, when you press Look the names up while saving a disc | MusicBrainz: where the disc's tracks start, nothing else | Server → Settings → Music CD names from MusicBrainz, or Work offline |
| A free copy of a disc's film (when you open a disc's page) | the Internet Archive: the film's name and year | Work offline |
| Adult covers and details | ThePornDB, only with your token | Remove the token |
| Update checks | GitHub, twice a day | Work offline |
| Save from a link | the site you paste, through yt-dlp | Don't use it, or Work offline |
| Live TV channel lists and channels | iptv-org and the lists you add | Don't use it, or Work offline |
| Looking at whether Live TV's channels still answer (a small request to each channel's own address, now and then, only while Live TV has been opened here in the last week) | the sites that stream the channels in your lists | Server → Live TV → Leave out channels that don't answer, or Work offline |
| Live TV's Classic Cinema channels and the decades' channels (each has a switch) | archive.org: which films each channel shows (once a week), and the films themselves, straight to the screen that plays them | Server → Live TV → Classic Cinema and The decades, or Work offline |
| Your own address (DuckDNS) | DuckDNS, every 10 minutes (your token and name); while a certificate is made, DuckDNS's DNS check record and Cloudflare's DNS resolver (to see it's there) | Server → Internet: no DuckDNS token |
| A certificate from Let's Encrypt | Let's Encrypt, when you ask and a month before it ends: your address | Server → Internet → Encryption |
| Check from outside | the Sofa Box service (boxcert.edgeventure.uk): your address, only when you press it; it looks at `https://your-address/api/info` and says what it found (nothing is kept) | Don't press it |

Only the name of a show or movie is sent when looking up details (never who's watching, never
your files). Suggestions ("More like this", "Because you watched") are worked out by Sofa at
home.

### On a Sofa Box

The box itself has no account, no ads and no usage statistics: nothing on it counts what you do or
reports it. What you watch goes only to the Sofa you play it from, which keeps your place (the apps you
open see what you watch in them, as on any TV). What the box fetches from the internet, besides the apps
and sites you open on it:

| What | Talks to | Switch it off |
|---|---|---|
| Is a newer Sofa Box OS out? | GitHub, once a day (reads two small files: the newest version and the stable one, and checks the stable version's release exists) | — |
| Featured public Sofas | GitHub, once a day | — |
| Sofa Shield's blocklist | GitHub (StevenBlack's list and the eleven lists in it it keeps to), once a week | Settings → Sofa Shield |
| Update the box | GitHub, when you press it, or once a week at night if **Update by itself every week** is on (off unless you switch it on) | Settings → Software |
| App Store icons | each app's own site, once, the first time the store is opened | — |
| Games from Get more games | Raspberry Pi OS's archives (Debian's and Raspberry Pi's), only when you install one; AssaultCube also gets its maps from its own releases on GitHub as it installs. Once on the box, the games play offline | Don't install them |
| Live TV | the Sofa it opens: the rows for Live TV above (Sofa on the box starts with Classic Cinema, and only the channel lists you add) | Don't open Live TV |
| The secure (https) phone remote | the Sofa Box service (boxcert.edgeventure.uk): the box keeps a connection open to it, with a random id; your phone's taps and typing pass through it to the box while you use the remote (they aren't kept: the service's log has the time and address of each request, not what was in it) | Settings → Remotes and Bluetooth → Switch off |

| The weather on Home | MET Norway (api.met.no), every half hour while it's on: where the place is, to about a kilometre (the city of the box's time zone, or the town you picked) | Settings → Weather on Home → Off |
| Finding a town for the weather | OpenStreetMap (nominatim.openstreetmap.org), only when you look one up in Settings: what you typed | — |
| Send a report | the Sofa Box certificate service, only when you press it (Settings → Help, or "Something wrong?" on the phone remote) | Don't press it |

With the older per-box certificate way (`"remote_link": "certificate"`), the box's name (random letters) is listed
in the public certificate logs, as every certificate is; the relay, the default since 1.1.14, makes no name per box.
Either way the box's key stays on the box.

**What a report has in it**, for the Sofa Box team to find what went wrong: the box's version, board and
settings; how its network, Wi-Fi, Bluetooth and phone remotes are doing (the names of your Wi-Fi and
Bluetooth devices among them); where the player was in a video (not what it was); the errors of the
pages open on it and what their video players said; the box's own logs since it last started, and the
end of the start before (with its warnings); and the Pi's record of its power.
Before it goes, the box cuts every web address down to its site and first folder, and every file on a
drive down to the drive, and blanks passwords and secrets; the player's titles aren't in it at all. (An
app's own error messages go as the app wrote them, with their addresses cut down.) The
box keeps a copy (`~/.config/sofa-box/last-report.txt`); the service keeps the newest few hundred
reports, under the number the TV shows you.

### Work offline

**Server → Settings → Privacy → Work offline.** Sofa then never uses the internet: no lookups,
no update checks, no downloads, no channel lists. Everything already in the library keeps
working on every device. New things in the Inbox are still filed, with pictures from the videos
themselves. Switch it off again and Sofa looks up what it missed.

### When the internet goes down by itself

Sofa notices on the first lookup that fails and stops trying for a few minutes, so nothing waits
on it. Nothing is marked "not found" because of it: the lookups happen when the internet is back.

## No logs

**Server → Settings → Privacy → Keep no logs.** Nothing about what happens on the server is
written down anywhere:

- no activity list (Server → Activity shows only how many problems there were, never what),
- no server log file (`data/sofa.log` and `sofa.log.1`, or the system journal on Linux),
- no Adult details log (`data/logs/private.jsonl`),
- no list of downloads or conversions once they're done (with their titles and links),
- not where anyone signed in from, nor with what device,
- nothing of the above in the nightly backups.

What Sofa keeps, because it's how it works rather than a log: accounts, each person's watch
progress and My List, settings, and the pictures and previews it makes of the library.

### Wipe all logs

**Server → Settings → Privacy → Wipe all logs** erases everything listed above that's already
there, including inside the backups in `data/backups` (they keep accounts, watch progress and
settings). The database is rewritten so the erased rows can't be recovered from its file either.

Good to know: Time Machine (or any other backup of the whole computer) has its own copies of
Sofa's folder from before; Sofa can't reach those.

## Who can see what

- Sofa answers only your home network and Tailscale, unless you change that
  ([remote-access.md](remote-access.md)).
- Every person has their own profile; profiles that can see Adult or run the server are locked
  with a PIN. A **Kids** profile sees only family titles, and leaving it takes the other
  profile's PIN or password.
- Using your phone as the remote goes through the Sofa computer only; only your own screens are
  listed, and nothing about it is kept.
- The Adult section is off for everyone until switched on per person, never shown to guests or
  TVs, and adult titles never appear in addresses, the browser's history or the Server page.
