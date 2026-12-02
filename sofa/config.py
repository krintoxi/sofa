"""Settings live in data/config.json. Missing keys fall back to DEFAULTS."""
import copy
import json
import os
import threading

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("SOFA_DATA", os.path.join(APP_DIR, "data"))
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

DEFAULTS = {
    # What TVs and the web page call this server.
    "name": "Sofa",
    "port": 8090,
    # The well-defined library layout. Shows/<Show>/Season N/..., Movies/<Title (Year)>/...
    "shows": "~/Entertainment/Shows",
    "movies": "~/Entertainment/Movies",
    "music": "~/Entertainment/Music",
    "musicvideos": "~/Entertainment/Music Videos",
    # Drop anything here; Sofa identifies it and files it into Shows or Movies.
    "inbox": "~/Entertainment/Inbox",
    # Where Sofa puts things it can't identify, for you to look at.
    "review": "~/Entertainment/Needs Review",
    # Adult movies and series: Adult/Movies/<Title>/..., Adult/Shows/<Show>/Season N/...
    # Only people an admin allows (Server page, People) ever see it; never guests, never TVs.
    "adult": "~/Entertainment/Adult",
    # After converting a file to MP4, move the original here (or delete it when keep_originals is false).
    "originals": "~/Entertainment/Converted Originals",
    # More library places on other drives (Server → Storage): [{"id", "name", "path"}], and the one the
    # Inbox files new things into ("" = the main folders above).
    "places": [],
    "file_new_to": "",
    # Where to look for drives plugged into this computer (empty: /Volumes on a Mac, /media and /mnt on Linux).
    "drive_folders": [],
    # Every drive that's plugged in joins the library by itself, sorted with links and left as it is (places.py;
    # Sofa on a Sofa Box has this on). The ones an admin stopped using stay out (drives_ignored).
    "auto_drives": False,
    "drives_ignored": [],
    # Videos an admin deletes from the app go here first (empty it from the Server page, or by hand).
    # Empty: a "Deleted" folder next to the Shows folder (on the same drive, so deleting is instant).
    "deleted": "",
    # Share the library with TVs on the home network (Roku Media Player, VLC, smart TVs).
    "dlna": True,
    # "home": only private networks (Wi-Fi, Tailscale) may connect.
    # "public": also accept internet connections (put Sofa behind HTTPS first, see docs/remote-access.md).
    "remote": "home",
    # Set when a reverse proxy (Caddy, nginx) on this machine forwards to Sofa.
    "trust_proxy": False,
    # Let visitors on the home Wi-Fi watch as "Guest" (their own history, no settings) via /guest.
    "guest_access": True,
    "signups": False,             # "Create an account" on the sign-in page; an admin approves each one
    # The public library (Server → Sharing): titles anyone with the share link may watch, even from the
    # internet while everything else stays home-only. See sofa/sharing.py.
    "share_on": False,
    "share_token": "",            # the link's secret part (made the first time sharing is switched on)
    "share_all": False,           # every show and movie (never Adult), not only the ones picked
    "share_live": False,          # Live TV too
    "share_games": False,         # the page games too (off a Sofa Box)
    "share_cinema": False,        # Live TV's Classic Cinema channels too (the decades' recordings: never)
    "share_contact": "",          # where copyright notices go (shown to visitors on the About page)
    "public_open": False,         # the server's plain address opens the public library (a server only for sharing)
    # Time this computer's video conversion once, after starting (off for Sofa on a Sofa Box: a Pi doesn't convert).
    "machine_test": True,
    "share_title": "",            # what visitors see it called (empty: the server's name)
    # Look up show summaries and missing artwork on TVmaze (free, no key).
    "tvmaze": True,
    # Optional: a TMDB API key adds the best movie posters, backdrops, summaries and collections.
    # Without one, Sofa uses the iTunes Store and Wikipedia (no key needed).
    "tmdb_api_key": "",
    # Save this disc (disc.py): look a music CD's names up at MusicBrainz when asked to (no key; what's sent is where
    # the disc's tracks start). Off: only the names the disc itself carries, or the ones typed.
    "disc_lookup": True,
    "disc_sources": [],           # folders and disc images to save from (Server → Overview, Save from a folder or disc image)
    # Look up movies without a TMDB key on the iTunes Store and Wikipedia.
    "free_movie_lookup": True,
    # Optional: a ThePornDB (theporndb.net) API token adds artwork and details to the Adult section.
    "theporndb_api_key": "",
    # Tidy the library folders: messy names become "Title (Year)", loose movies in a collection folder get
    # their own folders, and stray "XXX"/"Adult" folders move into the Adult section.
    "tidy_library": True,
    # ffmpeg folder or "auto" (vendor/ffmpeg, Homebrew, PATH).
    "ffmpeg": "auto",
    # Live TV channel lists (M3U). Each: {"name": ..., "url": ...}
    "live_playlists": [],
    "archive_channels": True,            # Live TV's Internet Archive channels (sofa/archive.py)
    "retro_eras": True,                  # Retro TV's decades: recordings of TV as it aired; an admin can turn them off; never for Visitors
    "defaults_rev": 1,                   # which changes of a default this config.json has taken (load()): 1 = the decades on again
    "live_headers": False,               # channels that ask for a made-up browser name or referrer: hidden unless allowed
    "free_channels": True,               # Sofa's own free channels (sofa/freechannels.json): Live TV from the start, box or not
    "free_channels_public": False,       # ...and for the public library's Visitors too (they play straight from the broadcaster)
    # The Adult section's top lists: the sites switched on (sofa/toplists.py knows which there are). None to begin with.
    "adult_sites": [],
    "live_check": True,                  # look at the channels now and then, and leave out the ones that don't answer
    # Tuners at home (sofa/tuners.py): [{"id", "name", "base", "lineup", "tuners", "on"}]. Found ones are listed off.
    "tuners": [],
    # The guide (sofa/guide.py): XMLTV sources, each {"url": ...} or {"path": ...}.
    "guide_sources": [],
    "tuner_guide": True,                 # an HDHomeRun's own guide, from SiliconDust (sofa/guide.py), with no source to add
    # Recording (sofa/dvr.py): minutes recorded before a programme's start and after its end.
    "dvr_pad_before": 1,
    "dvr_pad_after": 3,
    # Where updates come from (the Update button on the Server page, and tools/update.sh).
    "update_repo": "krintoxi/sofa",
    "update_branch": "main",
    # Daily backup of accounts, watch history and settings (not the media) into data/backups.
    "backup_time": "01:30",
    "backup_keep": 3,
    # Sending files to the Inbox from the app (admins only): the biggest one taken, in GB (0: as big as the disk
    # allows), and how many at once.
    "upload_max_gb": 0,
    "uploads_at_once": 3,
    # How many live conversions may run at once (each one uses a CPU core or the video encoder).
    "max_transcodes": 2,
    # Convert video with the graphics chip's encoder when this computer has one that passes Sofa's own test
    # (Apple VideoToolbox, NVIDIA NVENC, Intel Quick Sync, VA-API, AMD AMF: sofa/encoders.py). Off: the processor only.
    "hardware_encoding": True,
    # Convert MKV, AVI and other files that need live conversion into MP4, once, in the background.
    "auto_convert": True,
    "keep_originals": True,
    # Copies made ahead (sofa/ahead.py) never leave less than this many GB free on the disk they're on. Other work on
    # the same computer needs room too: a website's nightly backup, the system's own updates.
    "ahead_keep_free_gb": 15,
    # The look every device starts with (people can pick their own): street (the Sofa Box's), midnight, cinema,
    # ocean, forest, grape, oled. A Sofa box's TV starts in the box's own theme.
    "theme": "street",
    # yt-dlp for "Save from a link": "auto" (Sofa's own copy in data/bin, Homebrew, PATH) or a full path.
    "ytdlp": "auto",
    # Skip downloads bigger than this many GB (0: no limit).
    "download_max_gb": 0,
    # Listen for each season's shared intro and credits so the player can offer "Skip Intro".
    "detect_intros": True,
    # Make the small pictures shown above the seek bar while scrubbing.
    "trickplay": True,
    "previews": True,
    # Gentle mode for older computers: "auto" (on when Sofa finds the computer slow), true or false.
    # Video converted while you watch is then 720p at most, and heavy background work waits for the quiet hours.
    "gentle": "auto",
    "quiet_hours": "01:00-07:00",
    # HTTPS (tls.py): "off", "letsencrypt" (for `domain`), "files" (cert_file + key_file) or "self" (Sofa's own).
    "https": "off",
    "domain": "",
    "https_port": 8443,
    "acme_email": "",
    "acme_directory": "",          # empty: Let's Encrypt itself (tests use their own)
    "cert_file": "",
    "key_file": "",
    # A free yourname.duckdns.org address kept pointing at this home (ddns.py), and asking the router to open
    # its ports for Sofa (upnp.py).
    "duckdns_token": "",
    "acme_challenge": "auto",            # how Let's Encrypt checks: "auto" (over DNS for a DuckDNS name), or "http"
    "check_service": "https://boxcert.edgeventure.uk",   # Check from outside asks it (outside.py)
    "upnp": False,
    # Keep the computer from going to sleep by itself while Sofa runs (the screen can still turn off).
    "keep_awake": True,
    # Offline: never use the internet (no details or artwork lookups, update checks, downloads or channel lists).
    "offline": False,
    # Keep no logs: nothing about what happens on this server is written anywhere (activity, server log, histories).
    "no_logs": False,
    # Downloads from sites that want a sign-in or an age check: "safari", "chrome", "firefox", ... (that browser's
    # session on this computer), "file" (data/bin/cookies.txt), or "" for none.
    "ytdlp_cookies": "",          # hover previews: short silent clips, made as they're needed
    # The public demo (sofa/demo.py, docs/public-demo.md): a Sofa anyone may open, run as its own instance. On (here,
    # or SOFA_DEMO=1 in the environment), the settings in DEMO_LOCKED below read as they're set there, whatever
    # config.json or the Server page say, and nothing about the demo can be changed over the web.
    "demo": False,
    "demo_folder": "",            # its channel list, title records and pages (empty: data/demo, or SOFA_DEMO_DIR)
    "demo_reset": "04:30",        # when, each night, whatever visitors changed is put back
    "demo_serve_files": False,    # play the library's own copies from this server (off: from each title's publisher)
    "demo_terms": "",             # the terms and the privacy notice: https addresses, or files in the demo folder
    "demo_privacy": "",
}

# What the demo switch holds, and why (docs/public-demo.md has the full list):
DEMO_LOCKED = {
    # everyone is a visitor of the public library, which holds every title (each with a rights record, demo.py)
    "share_on": True, "share_all": True, "public_open": True, "share_live": True, "share_games": True,
    # no Classic Cinema and no decades: those films and recordings aren't checked title by title
    "share_cinema": False, "archive_channels": False, "retro_eras": False, "defaults_rev": 1,
    # Live TV only from the demo's own channel list: no lists, tuners or guides added by hand, no channel that asks
    # for a made-up browser name or referrer, and no checks from this server (they'd send a made-up browser name)
    "live_playlists": [], "tuners": [], "guide_sources": [], "tuner_guide": False, "live_headers": False, "live_check": False, "free_channels": False,
    # no Adult section's top lists from other sites
    "adult_sites": [],
    # no accounts, sign-ups or guests, nothing on the home network, nothing from outside
    "signups": False, "guest_access": False, "dlna": False, "upnp": False, "duckdns_token": "", "remote": "home",
    "trust_proxy": False, "https": "off", "check_service": "", "auto_drives": False,
    # the library is the seed tool's alone: no lookups (a free film mustn't get a copyrighted poster), no tidying,
    # no Inbox, no downloads, no conversion, nothing a visitor's click starts ffmpeg for (web.py turns the Inbox,
    # uploads, downloads and conversions down on top of these)
    "tvmaze": False, "free_movie_lookup": False, "tmdb_api_key": "", "theporndb_api_key": "", "tidy_library": False,
    "auto_convert": False, "previews": False, "trickplay": False, "detect_intros": False, "machine_test": False,
    "ytdlp_cookies": "",
    # a server: the computer sleeps its own way (and no visitor's address or browser is kept: auth.start_session)
    "keep_awake": False,
}

_lock = threading.Lock()
_config = None


def path(key):
    return os.path.expanduser(get(key))


def load():
    global _config
    with _lock:
        data = {}
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            pass
        except ValueError:                       # damaged (from before writes were made safe): kept aside, defaults
            try:
                os.replace(CONFIG_PATH, CONFIG_PATH + ".damaged")
            except OSError:
                pass
        merged = copy.deepcopy(DEFAULTS)
        merged.update(data)
        if data and _rev(data) < 1:
            # A config.json from before 1.5.6. The decades were off by default from 1.5.0 to 1.5.5, and this file keeps
            # every setting, so an "off" in it is that default, not something anyone chose: on again, this once.
            merged["retro_eras"] = True
            merged["defaults_rev"] = DEFAULTS["defaults_rev"]
            try:
                _write(merged)
            except OSError:                      # (a disk that can't be written now: the next start does it)
                pass
        _config = merged
        if not os.path.exists(CONFIG_PATH):
            _write(merged)
    return _config


def _rev(data):
    try:
        return int(data.get("defaults_rev") or 0)
    except (TypeError, ValueError):
        return 0


def demo_on():
    """The public demo's switch: SOFA_DEMO=1 in the environment (the demo's compose.yml sets it, so no file on the
    data volume can turn it off), or "demo": true in config.json."""
    if os.environ.get("SOFA_DEMO", "").strip().lower() in ("1", "true", "yes", "on"):
        return True
    if _config is None:
        load()
    return bool(_config.get("demo"))


def get(key):
    if _config is None:
        load()
    if key in DEMO_LOCKED and demo_on():
        v = DEMO_LOCKED[key]
        return list(v) if isinstance(v, list) else v
    return _config[key]


def all_settings():
    if _config is None:
        load()
    out = dict(_config)
    if demo_on():
        out.update(copy.deepcopy(DEMO_LOCKED))
    return out


def update(changes):
    if _config is None:
        load()
    locked = demo_on()
    with _lock:
        for k, v in changes.items():
            if k in DEFAULTS and not (locked and k in DEMO_LOCKED):    # (the demo's locks aren't the web's to change)
                _config[k] = v
        _write(_config)


def _write(data):
    """On the disk before it's in place, whole or not at all: a power cut (a Sofa box on a weak supply) mustn't leave
    an empty config.json, which would start Sofa over with every setting back to how it came."""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, CONFIG_PATH)
    try:
        d = os.open(DATA_DIR, os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    except OSError:
        pass
