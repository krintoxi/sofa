"""HTTP: the web app, its JSON API, media streaming, artwork and DLNA."""
import email.utils
import gzip
import hashlib
import html
import io
import json
import math
import os
import platform
import re
import shutil
import socket
import ssl
import sys
import time
import zipfile
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

import threading

from . import (archive, __version__, acme, apps, artwork, auth, awake, backup, config, ddns, demo, dlna, dvr, fetch, guide, housekeeping, intros, live, media, metadata, music,
               outside,
               kids, machine, net, optimize, organizer, places, previews, report, screens, store, tls, trickplay, updater, upnp,
               discovery, pairing, qr, sharing, sidekeys, slow, together, travel, tuners, uploads)
from . import ahead, details, disc, freeadult, freefilms, history, loops, toplists
from .library import LIBRARY

CLIENT_DIR = os.path.join(config.APP_DIR, "client")
STARTED = time.time()
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css",
        ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".svg": "image/svg+xml", ".webp": "image/webp", ".vtt": "text/vtt; charset=utf-8", ".ico": "image/x-icon",
        ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".mkv": "video/x-matroska",
        ".webm": "video/webm", ".avi": "video/x-msvideo", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac",
        ".flac": "audio/flac", ".wav": "audio/wav", ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg",
        ".wma": "audio/x-ms-wma", ".aif": "audio/aiff", ".aiff": "audio/aiff", ".alac": "audio/mp4",
        ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".webmanifest": "application/manifest+json"}
HOME_NETS = ("local", "lan", "tailnet")
# Headers a proxy or tunnel adds (Cloudflare's tunnel adds CF-Connecting-IP, CF-Ray and X-Forwarded-For)
PROXY_HEADERS = ("X-Forwarded-For", "Forwarded", "X-Real-IP", "CF-Connecting-IP", "CF-Ray", "True-Client-IP", "CDN-Loop")
UNKNOWN_INTERNET = "0.0.0.0"      # someone on the internet whose address the proxy didn't say (or can't be trusted to)
GAMES_DIR = os.path.join(config.APP_DIR, "deploy", "sofa-box", "games")
GAMES_ART = os.path.join(config.APP_DIR, "deploy", "sofa-box", "home", "art", "games")
_proxy_noted = [0.0]


# The web app's own files as they're sent: {path: (changed, size, tag, packed)}. The tag names what's in the file, so a
# browser that has it is told so (304) instead of being sent it again; packed is the file gzipped, once. Only files
# Sofa ships are ever in here, and no more than KEPT_FILES of them or KEPT_BYTES packed: past that, it starts again.
KEPT_FILES, KEPT_BYTES = 400, 4 * 2**20
_kept, _kept_lock = {}, threading.Lock()


def own_file(full, pack=False):
    """One of Sofa's own files: (what's in it, its tag, it gzipped or None)."""
    changed = os.stat(full).st_mtime_ns
    with open(full, "rb") as f:
        data = f.read()
    with _kept_lock:
        had = _kept.get(full)
    if had and had[:2] == (changed, len(data)):
        return data, had[2], had[3]
    tag = 'W/"%s"' % hashlib.sha256(data).hexdigest()[:24]      # (what's in it, not its date: an update can keep the date)
    packed = gzip.compress(data, compresslevel=9) if pack and len(data) > 4096 else None
    with _kept_lock:
        if len(_kept) >= KEPT_FILES or sum(len(k[3] or b"") for k in _kept.values()) + len(packed or b"") > KEPT_BYTES:
            _kept.clear()
        _kept[full] = (changed, len(data), tag, packed)
    return data, tag, packed


def note_untrusted_proxy():
    """Once an hour at most: the Server page's log says a proxy is in front and how to tell Sofa."""
    if time.time() - _proxy_noted[0] > 3600:
        _proxy_noted[0] = time.time()
        store.log("internet", "Requests come through a tunnel or proxy (on this computer, in a container, or on "
                  "another machine at home or on Tailscale), so Sofa treats them as the internet. If that proxy is "
                  "yours, set \"trust_proxy\": true in data/config.json (see docs/remote-access.md).")


class Body:
    """What a request sends after its headers, read through here so that Sofa knows how much of it is still to come.
    `left`: that many bytes, or None when it can't be told (sent in chunks, or a length that isn't one)."""
    def __init__(self, stream, left=0):
        self.stream, self.left = stream, left

    def _count(self, data):
        if self.left is not None:
            self.left -= len(data or b"")
        return data

    def read(self, size):
        return self._count(self.stream.read(size))

    def read_some(self, size):
        """What has arrived, up to `size` bytes: one wait at most (b"" when the other end has stopped sending)."""
        return self._count(self.stream.read1(size))


class Handler(BaseHTTPRequestHandler):
    server_version = "Sofa/%s" % __version__
    protocol_version = "HTTP/1.1"
    timeout = 300            # a connection that sends or takes nothing for 5 minutes is closed (its thread with it)
    SMALL_BODY = 65536       # the most a request's body may be, a file sent to the Inbox apart
    BODY_WAIT = 2            # seconds to wait, in all, for the small body of a request that's turned down
    LINGER, LINGER_IDLE, LINGER_BYTES = 5, 2, 256 * 2**20    # ...and for a big one, once answered: in all, quiet, bytes
    DEMO_LINGER, DEMO_LINGER_BYTES = 2, 2**20                # (the public demo takes no files: less, for anyone at all)

    def log_message(self, fmt, *args):
        if os.environ.get("SOFA_DEBUG"):
            sys.stderr.write("%s %s\n" % (self.client_ip(), fmt % args))

    # ------------------------------------------------------------ request context

    def client_ip(self):
        peer = self.client_address[0]
        where = auth.network_of(peer)
        if where != "internet" and self.proxied():
            # Passed on by a tunnel or proxy that isn't on the internet itself (cloudflared, nginx, Caddy): on this
            # computer (127.0.0.1); in a container on Docker's own network (172.17.0.1, 172.18.0.3), which looks like
            # the home network; on another machine at home; or on another machine on the tailnet (a rented server
            # passing the internet on over Tailscale). What it passes on came from somewhere else, most often the
            # internet, so it never counts as where the proxy is. A browser, a TV or a Sofa app sends none of these
            # headers, at home or on the tailnet.
            if config.get("trust_proxy"):
                # The proxy adds the address it saw to the END of X-Forwarded-For; anything before that came from the
                # client and can say anything ("192.168.1.5", to pass for the home network).
                fwd = [x.strip() for x in self.headers.get("X-Forwarded-For", "").split(",") if x.strip()]
                cf = (self.headers.get("CF-Connecting-IP") or "").strip()   # a Cloudflare tunnel's, set by Cloudflare
                seen = fwd[-1] if fwd else cf
                if seen:
                    # A proxy that isn't this computer can't speak for it: "127.0.0.1" from a container is the
                    # container's own loopback, so it counts as where the proxy is, never as this computer.
                    return peer if where != "local" and auth.network_of(seen) == "local" else seen
            else:
                note_untrusted_proxy()
            return UNKNOWN_INTERNET
        return peer

    def proxied(self):
        """Sent on by a proxy or tunnel (a request straight from a browser or an app has none of these)."""
        return any(self.headers.get(h) for h in PROXY_HEADERS)

    @staticmethod
    def burn_param(qs):
        """A picture-based subtitle track to draw onto the video (?burn=<stream index>)."""
        v = (qs.get("burn") or [""])[0]
        return int(v) if v.isdigit() else None

    def free_ok(self, u):
        """Free to keep in Movies and Shows: an admin's, like saving from a link (never a visitor, guest or Kids profile,
        whose accounts are never admins), at home or over Tailscale, and never on a public Sofa."""
        return bool(u) and bool(u.get("admin")) and not (u.get("visitor") or u.get("guest") or u.get("kids")) \
            and not config.demo_on() and self.network() != "internet"

    @staticmethod
    def free_poster(film):
        """A real poster for a free film's page, when Sofa's movie lookup knows the film (its own settings decide which
        service, and nothing is asked with lookups off); else None (the page shows the Archive's picture)."""
        try:
            got = metadata.movie(film["title"], film.get("year")) or {}
        except Exception:
            return None
        return {"poster": got.get("poster_url"), "backdrop": got.get("backdrop_url")} if got.get("poster_url") else None

    @staticmethod
    def adult_only(u):
        """The Adult section's pages that reach other sites (their top lists, kept links): a signed-in person with the
        Adult switch on. Never a visitor, a guest or a Kids profile, and never on a public Sofa."""
        return bool(u) and bool(u.get("adult")) and not (u.get("visitor") or u.get("guest") or u.get("kids")) \
            and not config.demo_on()

    def device_ip(self):
        """The address of the device asking (an IPv4 address even when it arrives as ::ffff:192.168.1.5)."""
        ip = self.client_ip()
        return ip[7:] if ip.startswith("::ffff:") else ip

    def is_https(self):
        return isinstance(self.connection, ssl.SSLSocket) or bool(
            config.get("trust_proxy") and self.headers.get("X-Forwarded-Proto") == "https")

    # The public demo's pages load nothing from anywhere else (no ads, trackers or fonts from outside): only a
    # channel's stream (hls.js fetches it) and a title's video at its publisher come from other https addresses.
    # The games may run code they make, and may reach nothing but this server: no chat, no one else's server.
    DEMO_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; font-src 'self'; media-src 'self' blob: https:; connect-src 'self' https:; "
                "worker-src 'self' blob:; frame-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
                "frame-ancestors 'self'")
    DEMO_GAMES_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; "
                      "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; "
                      "media-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; "
                      "base-uri 'self'; form-action 'none'; frame-ancestors 'self'")

    def end_headers(self):
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        if config.demo_on():
            games = urlsplit(self.path).path.startswith("/games/")
            self.send_header("Content-Security-Policy", self.DEMO_GAMES_CSP if games else self.DEMO_CSP)
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), interest-cohort=()")
        if self.is_https() and tls.trusted():
            self.send_header("Strict-Transport-Security", "max-age=15552000")
        if self.body.left != 0 and not self.close_connection:     # (its body is still coming: see "responses")
            self.send_header("Connection", "close")
        super().end_headers()

    def token(self):
        bearer = self.headers.get("Authorization", "")
        if bearer.startswith("Bearer "):                 # the Fire TV app, the Roku channel: a token, not a cookie
            return bearer[7:].strip() or None
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c[auth.SESSION_COOKIE].value if auth.SESSION_COOKIE in c else None

    def setup(self):
        super().setup()
        self.body = Body(self.rfile)
        self._user = False
        self.visitor_only = False

    def parse_request(self):
        self.body = Body(self.rfile)                  # (one handler serves every request on a kept-alive connection)
        if not super().parse_request():
            return False
        size = (self.headers.get("Content-Length") or "0").strip()
        known = re.match(r"^[0-9]{1,18}$", size) and not self.headers.get("Transfer-Encoding")
        self.body.left = int(size) if known else None
        return True

    def finish(self):
        super().finish()
        if self.body.left != 0:
            self.linger()

    def user(self):
        if self._user is False:
            u = auth.session_user(self.token())
            if u and u.get("visitor") and not sharing.on():
                u = None                                # sharing was switched off: the link's visitors are out
            if u and self.visitor_only and not u.get("visitor"):
                u = None                                # from the internet on a home-only server: visitors only
            self._user = u
        return self._user

    def host_header(self):
        return "%s:%d" % (self.connection.getsockname()[0], config.get("port"))

    # ------------------------------------------------------------ responses

    # A request can be turned down before its body was read. Left on the connection, the body would be taken for the next
    # request ("Unsupported method"); and closing on it makes the computer reset the connection, which can cost the
    # other end the answer (on Windows most of all): a browser then says "network error" instead of what Sofa said.
    # So a small body is read and dropped before any answer; with a bigger one the connection ends, gently (linger).

    def send_response(self, code, message=None):
        self.drop_body()
        super().send_response(code, message)

    def drop_body(self):
        """Read what's left of a small body, and forget it. One that doesn't come in time is left (and lingered on)."""
        if not self.body.left or self.body.left > self.SMALL_BODY:
            return
        end = time.monotonic() + self.BODY_WAIT
        try:
            while self.body.left:
                wait = end - time.monotonic()
                if wait <= 0:
                    break
                self.connection.settimeout(wait)
                if not self.body.read_some(self.body.left):
                    break
        except OSError:                               # (nothing came in time, or the other end is gone)
            pass
        finally:
            self.connection.settimeout(self.timeout)

    def linger(self):
        """The last of a connection whose request wasn't read to its end: say that nothing more will be sent, then take
        what still comes for a moment, so that the answer gets there before the connection closes."""
        most, room = (self.DEMO_LINGER, self.DEMO_LINGER_BYTES) if config.demo_on() else (self.LINGER, self.LINGER_BYTES)
        end = time.monotonic() + most
        try:
            self.connection.shutdown(socket.SHUT_WR)
            while room > 0:
                wait = min(end - time.monotonic(), self.LINGER_IDLE)
                if wait <= 0:
                    break
                self.connection.settimeout(wait)
                data = self.connection.recv(65536)
                if not data:
                    break
                room -= len(data)
        except OSError:
            pass

    def send_body(self, data, ctype="text/plain; charset=utf-8", status=200, headers=None):
        if isinstance(data, str):
            data = data.encode("utf-8")
        headers = dict(headers or {})
        if "Content-Encoding" not in headers and len(data) > 4096 and ctype.split(";")[0] in ("application/json", "text/plain", "text/html", "text/css", "text/javascript") \
                and "gzip" in (self.headers.get("Accept-Encoding") or "") and "Content-Disposition" not in headers:
            data = gzip.compress(data, compresslevel=5)      # the library is ~10x smaller: matters on TV sticks and Wi-Fi
            headers.update({"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_own(self, full, cache, pack=False):
        """One of Sofa's own files, or a 304 when the browser already has it as it is now. A page load asks for all of
        them each time ("no-cache": an update shows at once), and used to be sent all of them each time too."""
        data, tag, packed = own_file(full, pack)
        headers = {"Cache-Control": cache, "ETag": tag, "Vary": "Accept-Encoding"}
        if tag in [t.strip() for t in (self.headers.get("If-None-Match") or "").split(",")]:
            self.send_response(304)
            for k, v in headers.items():
                self.send_header(k, v)
            return self.end_headers()
        if packed and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            data = packed
            headers["Content-Encoding"] = "gzip"
        self.send_body(data, MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream"), headers=headers)

    def json(self, obj, status=200, headers=None):
        h = {"Cache-Control": "no-store"}
        h.update(headers or {})
        self.send_body(json.dumps(obj, separators=(",", ":")), "application/json", status, h)

    def error(self, status, message):
        self.json({"error": message}, status)

    def body_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= self.SMALL_BODY:
                return None
            return json.loads(self.body.read(length) or b"{}")
        except ValueError:
            return None

    def same_site(self, origin):
        """A browser's Origin header: none (an app, a TV), this server's own address, or a Sofa box's page for it
        (<id>.localhost on the box, which can only come from the box itself). Anything else is another site."""
        if not origin:
            return True
        parts = urlsplit(origin)
        host = (parts.hostname or "").lower()
        if host == "localhost" or host.endswith(".localhost") or host in ("127.0.0.1", "::1"):
            return True
        mine = (self.headers.get("Host") or "").lower()
        return bool(parts.netloc) and parts.netloc.lower() == mine

    def may_switch(self, u):
        return bool(u) and not u.get("guest") and self.network() in HOME_NETS

    def session_cookie(self, token, max_age):
        parts = ["%s=%s" % (auth.SESSION_COOKIE, token), "Path=/", "HttpOnly", "SameSite=Lax", "Max-Age=%d" % max_age]
        if self.is_https():
            parts.append("Secure")
        return "; ".join(parts)

    # ------------------------------------------------------------ gatekeeping

    def network(self):
        if config.demo_on():
            # The public demo: whatever address a request comes from (a tunnel's container on Docker's own network
            # looks like the home network), it's the internet's. Nobody is at home, so nobody is an admin.
            return "internet"
        return auth.network_of(self.client_ip())

    def visitor_key(self):
        """Who a visitor to the public demo is, for its rate limits only (never for trust): the address the tunnel
        or proxy in front says, else the one the connection comes from."""
        for h in ("CF-Connecting-IP", "True-Client-IP", "X-Real-IP"):
            v = (self.headers.get(h) or "").strip()
            if v:
                return v[:64]
        fwd = [x.strip() for x in self.headers.get("X-Forwarded-For", "").split(",") if x.strip()]
        return fwd[-1][:64] if fwd else self.client_address[0]

    def demo_refuses(self, path):
        """The demo's rate limits, and what it never does (after replying, True)."""
        health = path in ("/api/info", "/healthz") and auth.network_of(self.client_address[0]) == "local" \
            and not self.proxied()                  # (the container's own health check)
        if not health and not demo.allow("request", self.visitor_key()):
            self.send_body("Too many requests. Wait a minute and try again.", status=429,
                           headers={"Retry-After": "60", "Connection": "close"})
            return True
        closed = path.startswith(("/api/admin/", "/api/pair/", "/api/setup", "/api/login", "/api/signup", "/api/guest",
                                  "/api/profile", "/api/dvr", "/api/travel/", "/api/hls/", "/media/hls/", "/guest",
                                  "/dlna/", "/live/", "/sofa-box", "/roku", "/firetv"))
        if closed:
            self.send_body("Not on the demo.", status=404, headers={"Connection": "close"})
            return True
        return False

    def gate(self):
        """False (after replying) when this connection isn't allowed at all."""
        self._user = False   # connections are reused; look the user up again for every request
        path = urlsplit(self.path).path
        if path.startswith("/.well-known/acme-challenge/"):     # Let's Encrypt checking the domain: from anywhere
            answer = acme.challenges.get(path.rsplit("/", 1)[1])
            self.send_body(answer or "Not found", status=200 if answer else 404)
            return False
        if config.demo_on() and self.demo_refuses(unquote(path)):     # (decoded, as the routes below see it)
            return False
        net = self.network()
        self.visitor_only = False
        if not auth.allowed_network(net):
            if not sharing.on():
                self.send_body("Sofa is set to accept connections from your home network only.", status=403)
                return False
            self.visitor_only = True                    # the public library only (sofa/sharing.py)
        if net == "internet" and not self.is_https():           # never a password in the clear over the internet
            domain = (config.get("domain") or "").strip()
            if tls.trusted() and domain:
                self.send_response(301)
                self.send_header("Location", "https://%s%s" % (domain, self.path))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return False
            if not sharing.on():
                self.send_body("Sofa only answers the internet over HTTPS. Set it up under Server → Settings → Internet.", status=403)
                return False
            self.visitor_only = True                    # no passwords this way: only the public library
        if self.visitor_only and not self.visitor_may(path):
            self.send_body("This Sofa is private. Ask whoever runs it for a share link.", status=403)
            return False
        return True

    VISITOR_OPEN = ("/", "/index.html", "/api/info", "/api/session", "/api/logout")

    def visitor_may(self, path):
        """From a visitors-only connection: the app itself, the share link, and what a Visitor needs."""
        if path in self.VISITOR_OPEN or path.startswith(("/client/", "/s/")):
            return True
        u = self.user()
        return bool(u and u.get("visitor"))

    def visitor_entry(self, token=None):
        """The share link (or, with "Open to everyone", the plain address): signed in as the Visitor."""
        if not sharing.on() or (token is not None and not sharing.check_token(token)):
            return self.private_page("This link doesn't work any more. Ask whoever sent it for a new one.", 404)
        if config.demo_on() and not demo.allow("entry", self.visitor_key()):
            return self.private_page("Lots of people are opening this Sofa right now. Try again in a little while.", 429)
        user = sharing.visitor_user()
        token = auth.start_session(user["id"], self.client_ip(), self.headers.get("User-Agent"), label="Visitor")
        query = urlsplit(self.path).query                # ?tv=1 and the like carry on
        self.send_response(302)
        self.send_header("Location", "/" + ("?" + query if re.match(r"^[\w=&.-]*$", query) and query else ""))
        self.send_header("Set-Cookie", self.session_cookie(token, sharing.SESSION_DAYS * 86400))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def private_page(self, msg, status=403):
        return self.plain_page(config.get("name"), msg, status)

    def plain_page(self, title, msg, status, button=None):
        """A page of a few words, for someone the app isn't opened for. `button`: the words of a link to the app."""
        page = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<meta name="color-scheme" content="dark"><title>%s</title><link rel="icon" href="/client/icons/favicon-32.png">'
                '<style>body{background:#0D0D10;color:#F6F6F8;font:17px/1.5 system-ui,sans-serif;display:grid;place-items:center;'
                'min-height:100vh;min-height:100svh;margin:0;padding:24px;box-sizing:border-box;text-align:center}'
                'main{max-width:34rem;min-width:0;overflow-wrap:anywhere}h1{margin:0 0 8px;line-height:1.15}p{margin:0}'
                'a{display:inline-block;margin-top:24px;padding:12px 24px;border-radius:999px;background:#DE1A72;color:#fff;font-weight:700;text-decoration:none}'
                'a:hover{background:#C71463}a:focus-visible{outline:3px solid #F6F6F8;outline-offset:3px}</style>'
                '<main><h1>%s</h1><p>%s</p>%s</main></html>' % (
                    html.escape(title), html.escape(title), html.escape(msg), '<a href="/">%s</a>' % html.escape(button) if button else ""))
        return self.send_body(page, "text/html; charset=utf-8", status, headers={"Cache-Control": "no-store"})

    def need_user(self, admin=False):
        u = self.user()
        if not u:
            self.error(401, "Sign in to continue.")
            return None
        if admin and not u["admin"]:
            self.error(403, "Only admins can do that.")
            return None
        if admin and self.network() == "internet":
            self.error(403, "Admin settings are only available from home or over Tailscale.")
            return None
        return u

    def dlna_allowed(self):
        return config.get("dlna") and self.network() in HOME_NETS

    # ------------------------------------------------------------ methods

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.gate():
            return
        url = urlsplit(self.path)
        path, qs = unquote(url.path), parse_qs(url.query)
        if path in ("/firetv", "/firetv.apk"):        # the Fire TV app, for the Downloader app on the Fire TV
            if self.network() not in HOME_NETS:
                return self.send_body("Not found", status=404)
            local = os.path.join(config.DATA_DIR, "apps", "sofa-firetv.apk")
            if os.path.isfile(local):
                return self.send_file(local, download="sofa-firetv.apk")
            self.send_response(302)
            self.send_header("Location", "https://github.com/%s/releases/latest/download/sofa-firetv.apk" % updater.repo_name())
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        m = re.match(r"^/sofa-box/(install\.sh|sofa-box|sofa-box-[a-z]+\.py|finder\.html|preview\.html|mpv-input\.conf)$", path)
        if m:                                         # a Raspberry Pi becoming a Sofa box fetches its files from here
            if self.network() not in HOME_NETS:
                return self.send_body("Not found", status=404)
            with open(os.path.join(config.APP_DIR, "deploy", "sofa-box", m.group(1)), "rb") as f:
                return self.send_body(f.read(), "text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})
        if path == "/sofa-box.tar.gz":                # the whole Sofa box in one file, for its installer
            if self.network() not in HOME_NETS:
                return self.send_body("Not found", status=404)
            return self.send_body(sofa_box_archive(), "application/gzip",
                                  headers={"Content-Disposition": 'attachment; filename="sofa-box.tar.gz"', "Cache-Control": "no-store"})
        if path in ("/roku", "/roku.zip"):            # the Roku channel, to upload to a Roku in developer mode
            if self.network() not in HOME_NETS:
                return self.send_body("Not found", status=404)
            if not os.path.isfile(os.path.join(config.APP_DIR, "roku", "manifest")):
                return self.send_body("This Sofa doesn't have the Roku channel yet: update Sofa (Server → Updates), "
                                      "then try again.", status=404)
            return self.send_body(roku_package(), "application/zip",
                                  headers={"Content-Disposition": 'attachment; filename="sofa-roku.zip"'})
        if path == "/api/info":                       # for apps that found Sofa on the network (no sign-in)
            return self.json(dict(discovery.info(), share={"on": sharing.on(), "open": bool(config.get("public_open")) and sharing.on(),
                                                           "title": sharing.title() if sharing.on() else None},
                                  **({"demo": True} if config.demo_on() else {})))   # (the demo's health check asks)
        if path == "/healthz":
            if self.visitor_only or (self.user() or {}).get("visitor"):
                return self.json({"ok": True, "name": config.get("name"), "version": __version__})
            return self.json({"ok": True, "name": config.get("name"), "version": __version__,
                              "uptime": int(time.time() - STARTED), "library": LIBRARY.counts(),
                              **({"library_away": True} if places.last_status() else {}),    # (Sofa for Windows says it: winapp.py)
                              **({"came_back": back} if (back := loops.times()) else {}),    # loops that ended with an error
                              **({"stuck": stuck} if (stuck := loops.stuck()) else {})})     # ...and ones past their time
        m = re.match(r"^/s/([\w-]{6,64})/?$", path)
        if m:
            return self.visitor_entry(m.group(1))
        if path in ("/", "/index.html"):
            if not self.user() and sharing.on() and config.get("public_open") and \
                    (self.visitor_only or self.network() == "internet") and "signin" not in qs:
                return self.visitor_entry()
            if self.visitor_only and not self.user():
                return self.private_page("This Sofa is private. Ask whoever runs it for a share link.")
            return self.static("index.html")
        if path == "/guest":
            return self.guest_entry()
        if path.startswith("/demo/") and config.demo_on():
            return self.demo_file(path)
        if path.startswith("/client/"):
            return self.static(path[len("/client/"):])
        if path.startswith("/games/"):
            return self.game_file(path[len("/games/"):])
        m = re.match(r"^/pictures/([a-z0-9-]+\.jpg)$", path)
        if m:                                         # the guide's own pictures (docs/images), for the Sofa Box page
            full = os.path.join(config.APP_DIR, "docs", "images", m.group(1))
            if os.path.isfile(full):
                return self.send_file(full, cache="public, max-age=86400")
            return self.send_body("Not found", status=404)
        if path.startswith("/dlna/"):
            return self.dlna_get(path)
        if path.startswith("/art/"):
            return self.art(path[len("/art/"):], qs)
        if path.startswith("/media/"):
            return self.media_get(path, qs)
        if path.startswith("/live/"):
            return self.live_get(path)
        if path.startswith("/api/"):
            return self.api_get(path, qs)
        if "text/html" in (self.headers.get("Accept") or ""):          # someone's browser, not an app
            return self.plain_page("Nothing here", "This address isn't one of Sofa's pages.", 404, button="Open Sofa")
        self.send_body("Not found", status=404)

    def do_POST(self):
        if not self.gate():
            return
        path = unquote(urlsplit(self.path).path)      # IDs in the address ("e:the-sopranos:1:1") arrive %-encoded
        if path.startswith("/dlna/"):
            if not self.dlna_allowed():
                return self.send_body("Not found", status=404)
            body = self.body.read(min(self.body.left or 0, self.SMALL_BODY)).decode("utf-8", "replace")
            action = (self.headers.get("SOAPACTION") or "").strip('"').split("#")[-1]
            args = {k: html.unescape(v) for k, v in re.findall(r"<(?:\w+:)?(\w+)>([^<]*)</(?:\w+:)?\1>", body)}
            status, xml = dlna.control(path, action, args, self.host_header())
            return self.send_body(xml, 'text/xml; charset="utf-8"', status)
        if self.headers.get("X-Sofa") != "1":
            return self.error(400, "Missing X-Sofa header.")
        if not self.same_site(self.headers.get("Origin")):
            return self.error(403, "Sofa doesn't take requests from other sites.")
        if path == "/api/admin/upload" and not config.demo_on():    # a file from a phone or laptop: streamed, not JSON
            return self.upload()
        data = self.body_json()
        if data is None:
            return self.error(400, "Couldn't read the request.")
        try:
            self.api_post(path, data)
        finally:
            if path.startswith("/api/admin/"):
                status_changed()        # the Server page's next status shows what this changed, never one from before

    def upload(self):
        u = self.need_user(admin=True)
        if not u:
            return
        qs = parse_qs(urlsplit(self.path).query)
        try:
            size = int(self.headers.get("Content-Length") or -1)
        except ValueError:
            size = -1
        adult = (qs.get("adult") or [""])[0] == "1"
        if size < 0:
            return self.error(411, "The upload didn't say how big it is.")
        if adult and not u.get("adult"):
            return self.error(403, "Switch the Adult section on for yourself first (Server, People).")
        try:
            uploads.receive(self.body, (qs.get("name") or [""])[0], size, adult, u["name"])
        except ValueError as exc:
            return self.error(400, str(exc))
        except (OSError, ConnectionError) as exc:
            return self.json({"error": "The upload didn't finish: %s" % exc}, 500, {"Connection": "close"})
        return self.json({"ok": True})

    def do_SUBSCRIBE(self):
        self.send_response(200)
        self.send_header("SID", "uuid:sofa-%d" % int(time.time() * 1000))
        self.send_header("TIMEOUT", "Second-1800")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_UNSUBSCRIBE(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ------------------------------------------------------------ guests

    def guest_ok(self):
        return config.get("guest_access") and self.network() in ("local", "lan")

    def guest_entry(self):
        """The address on the guest QR code: sign straight in as Guest, then open the app."""
        if not self.guest_ok():
            msg = ("Guest access is switched off." if not config.get("guest_access")
                   else "Guest access works on the home Wi-Fi. Connect to it and scan the code again.")
            return self.plain_page("Sofa", msg, 403, button="Sign in instead")
        user = auth.guest_user()
        token = auth.start_session(user["id"], self.client_ip(), self.headers.get("User-Agent"))
        store.log("login", "A guest joined from %s" % self.client_ip())
        self.send_response(302)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", self.session_cookie(token, auth.GUEST_HOURS * 3600))
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ------------------------------------------------------------ static, art, files

    def static(self, rel):
        rel = os.path.normpath(rel)
        full = os.path.join(CLIENT_DIR, rel)
        if rel.startswith("..") or not os.path.isfile(full):
            return self.send_body("Not found", status=404)
        self.send_own(full, "private, max-age=604800" if rel.startswith(("vendor" + os.sep, "icons" + os.sep)) else "no-cache",   # bundled fonts and libraries: kept a week
                      pack=full.endswith((".html", ".js", ".css")))

    def demo_file(self, path):
        """The public demo's own files: channel logos, the terms and the privacy notice (demo.py)."""
        m = re.match(r"^/demo/logos/([\w.-]+\.(png|jpg|jpeg|webp|svg))$", path)
        if m:
            full = os.path.join(demo.folder(), "logos", m.group(1))
            return self.send_file(full, cache="public, max-age=86400") if os.path.isfile(full) else \
                self.send_body("Not found", status=404)
        m = re.match(r"^/demo/(terms|privacy)$", path)
        full = demo.page_file(m.group(1)) if m else None
        if not full:
            return self.send_body("Not found", status=404)
        with open(full, "rb") as f:
            return self.send_body(f.read(), "text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    def game_file(self, rel):
        """The box's page games (deploy/sofa-box/games), for playing in the Sofa app off a box, and what a game keeps
        in files of its own (packs/, .bin: ENGINE.md, Packs). A Visitor only when the public library shares them."""
        u = self.need_user()
        if not u:
            return
        if u.get("visitor") and not config.get("share_games"):
            return self.send_body("Not found", status=404)
        rel = os.path.normpath(rel or "index.html")
        base, parts = GAMES_DIR, rel.split(os.sep)
        if parts[0] == "art":                              # the games' pictures for the list (the box's Home has them)
            base, rel = GAMES_ART, os.sep.join(parts[1:]) or "."
        if rel.endswith(os.sep) or os.path.isdir(os.path.join(base, rel)):
            rel = os.path.join(rel, "index.html")
        full = os.path.join(base, rel)
        ext = os.path.splitext(full)[1].lower()
        if rel.startswith((".", os.sep)) or ext not in ((".jpg",) if base is GAMES_ART else (".html", ".js", ".json", ".bin", ".svg", ".png", ".webp", ".jpg")) \
                or rel.split(os.sep)[0] == "probe" or not os.path.isfile(full):
            return self.send_body("Not found", status=404)
        self.send_own(full, "no-cache")

    def art(self, rest, qs):
        if not self.user() and self.network() not in HOME_NETS:   # TVs fetch artwork without signing in
            return self.error(401, "Sign in to continue.")
        if rest.split("/")[0].partition("~")[0] == "adult" and not (self.user() or {}).get("adult"):
            return self.send_body("Not found", status=404)
        if (self.user() or {}).get("visitor") and "/art/" + rest not in visitor_art():
            return self.send_body("Not found", status=404)
        full = artwork.file_for("/art/" + rest)
        if not full:
            return self.send_body("Not found", status=404)
        width = (qs.get("w") or [""])[0]
        if width.isdigit():
            full = artwork.resized(full, int(width))
        self.send_file(full, cache="private, max-age=604800")

    def send_file(self, full, cache=None, dlna_headers=False, download=None):
        try:
            f = open(full, "rb")                     # before anything is answered: it may have gone since it was listed
        except OSError:
            return self.send_body("Not found", status=404)
        with f:
            self._send_open(f, full, cache, dlna_headers, download)

    def _send_open(self, f, full, cache, dlna_headers, download):
        st = os.fstat(f.fileno())
        size = st.st_size
        ctype = MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        start, end = 0, size - 1
        rng = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
        if rng and (rng.group(1) or rng.group(2)):
            if rng.group(1):
                start = int(rng.group(1))
                end = min(int(rng.group(2)), size - 1) if rng.group(2) else size - 1
            else:
                start = max(0, size - int(rng.group(2)))
            if start >= size or start > end:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Last-Modified", email.utils.formatdate(st.st_mtime, usegmt=True))
        if cache:
            self.send_header("Cache-Control", cache)
        if dlna_headers:
            self.send_header("transferMode.dlna.org", "Streaming")
            self.send_header("contentFeatures.dlna.org", dlna.DLNA_FLAGS)
        if download:                                  # saved as a file, under a tidy name
            plain = re.sub(r'[^\x20-\x7e]|["\\]', "_", download)
            self.send_header("Content-Disposition", "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (plain, quote(download)))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    self.close_connection = True     # (cut shorter meanwhile: the rest never comes)
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        except OSError:
            self.close_connection = True             # players drop connections while seeking; or its drive was pulled out

    def owner(self):
        """Who a live conversion belongs to: one per browser session, or per TV."""
        tok = self.token()
        return ("web:" + auth._token_key(tok)[:16]) if tok else "tv:" + self.client_ip()

    def stream(self, item, mode, start, who, dlna_headers=False, audio_index=None, max_height=None, caps=None, burn=None):
        info = media.probe(item["path"])
        fmt = "mpegts" if dlna_headers else "mp4"   # TVs handle MPEG-TS streams most reliably
        self.send_response(200)
        self.send_header("Content-Type", "video/mpeg" if fmt == "mpegts" else "video/mp4")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        if dlna_headers:
            self.send_header("transferMode.dlna.org", "Streaming")
            self.send_header("contentFeatures.dlna.org", dlna.STREAM_FLAGS)
        self.end_headers()
        self.close_connection = True
        if self.command == "HEAD":
            return
        try:
            media.run_stream(item, mode, start, info, self.wfile, who, fmt, owner=self.owner(), audio_index=audio_index,
                             max_height=max_height, caps=caps, burn=burn)
        except (RuntimeError, OSError):
            pass

    # ------------------------------------------------------------ DLNA

    def dlna_get(self, path):
        if not self.dlna_allowed():
            return self.send_body("Not found", status=404)
        xml = 'text/xml; charset="utf-8"'
        if path == "/dlna/device.xml":
            return self.send_body(dlna.device_xml(self.host_header()), xml)
        if path == "/dlna/cds.xml":
            return self.send_body(dlna.CDS_XML, xml)
        if path == "/dlna/cms.xml":
            return self.send_body(dlna.CMS_XML, xml)
        if path == "/dlna/icon.png":
            return self.send_body(dlna.icon_png(), "image/png")
        if path.startswith("/dlna/live/"):
            chan = live.channel(path[len("/dlna/live/"):])
            if not live.visible(chan) or chan.get("adult") or not media.tool("ffmpeg") or (not chan.get("home") and live.at_home(chan["url"])):
                return self.send_body("Not found", status=404)
            return self.stream({"id": "live:" + chan["id"], "path": chan["url"], "title": chan["name"],
                                "input_opts": live.ffmpeg_input(chan)}, "remux", 0, "TV at " + self.client_ip(),
                               dlna_headers=True)
        if path.startswith("/dlna/media/"):
            item = LIBRARY.item(path[len("/dlna/media/"):])
            if not item or item.get("adult"):
                return self.send_body("Not found", status=404)
            who = "TV at " + self.client_ip()
            if dlna.tv_plan(item) == "direct" or not media.tool("ffmpeg"):
                media.note_direct(item, who)
                return self.send_file(item["path"], dlna_headers=True)
            mode = media.plan(item, {})["mode"]
            return self.stream(item, "remux" if mode in ("remux", "direct") else "transcode", 0, who, dlna_headers=True)
        self.send_body("Not found", status=404)

    # ------------------------------------------------------------ live TV

    def live_get(self, path):
        u = self.need_user()
        if not u:
            return
        m = re.match(r"^/live/([0-9a-f]{12})/(index\.m3u8|still\.jpg|p/([\w.=-]+))$", path)
        chan = live.channel(m.group(1)) if m else None
        if not live.visible(chan) or (chan.get("adult") and not u.get("adult")) or u.get("kids") or \
                (u.get("visitor") and not config.get("share_live")):
            return self.send_body("Not found", status=404)
        if u.get("visitor") or self.network() == "internet":
            # Through this Sofa only at home. Away (and for anyone the public library lets in) a channel plays straight
            # from where it's streamed, or not at all: relayed, it would go out on the home's connection, past the
            # channel's own country limits, and make this Sofa a broadcaster (sofa/live.py, listing).
            return self.send_body("Away from home, a channel plays straight from where it's streamed; this one can't "
                                  "be played that way.", status=403)
        if m.group(2) == "still.jpg":                   # a picture of what's on it now (Live TV's guide and rows)
            pic = live.still(chan)
            if not pic:
                return self.send_body("No picture.", status=404)
            with open(pic, "rb") as f:
                return self.send_body(f.read(), "image/jpeg", headers={"Cache-Control": "private, max-age=300"})
        url = chan["url"] if m.group(2) == "index.m3u8" else live.unpack(m.group(3))
        if not url:
            return self.send_body("Not found", status=404)
        first = m.group(2) == "index.m3u8"
        ahead = live.warmed(url)                        # (fetched ahead, for a quick change of channel: live.warm)
        if ahead:
            if first:
                live.tuned(chan)
            return self.send_body(live.rewrite_playlist(ahead[1], ahead[0], chan["id"]),
                                  "application/vnd.apple.mpegurl", headers={"Cache-Control": "no-cache"})
        try:
            resp = live.open_upstream(url, chan, timeout=live.TUNE_TIMEOUT if first else 20)
        except Exception as exc:
            # Someone tuned in and it didn't answer: left out of Live TV from now (until it answers a later look).
            # A part that didn't come says less (one of several qualities, a moment's hiccup): Sofa looks itself, next.
            if first:
                live.mark(chan["id"], False, live.why_not(exc), at_once=True)
            else:
                live.look_again(chan["id"])
            return self.send_body("The channel didn't answer.", status=502)
        with resp:
            if not first:
                live.answered(chan["id"])
            if live.is_playlist(resp, resp.geturl()):
                if first:                               # (someone tuning in: the channels next to it are made ready)
                    live.tuned(chan)
                text = resp.read(4 * 2**20).decode("utf-8", "replace")
                return self.send_body(live.rewrite_playlist(text, resp.geturl(), chan["id"]),
                                      "application/vnd.apple.mpegurl", headers={"Cache-Control": "no-cache"})
            if m.group(2) == "index.m3u8":
                # Not HLS (a raw MPEG-TS or MP4 feed): have ffmpeg repackage it as HLS.
                resp.close()
                if not media.tool("ffmpeg"):
                    return self.send_body("This channel needs ffmpeg on the server.", status=503)
                # A tuner's channel in MPEG-2 (most over-the-air TV) is interlaced, and no browser plays it: converted
                # as it plays, the lines woven back into whole pictures. Anything else is repackaged as it is.
                convert = bool(chan.get("tuner")) and tuners.needs_converting(chan)
                try:
                    sid = media.hls_start({"id": "live:" + chan["id"], "path": chan["url"], "title": chan["name"],
                                           "adult": bool(chan.get("adult")),   # ("Watching now" says "something private")
                                           "input_opts": live.ffmpeg_input(chan), "interlaced": convert, "endless": True},
                                          "transcode" if convert else "remux", 0, u["name"], owner=self.owner())
                except (RuntimeError, OSError):
                    return self.send_body("The server is busy. Try again in a moment.", status=503)
                self.send_response(302)
                self.send_header("Location", "/media/hls/%s/index.m3u8" % sid)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", resp.headers.get("Content-Type") or "video/mp2t")
            if resp.headers.get("Content-Length"):
                self.send_header("Content-Length", resp.headers["Content-Length"])
            else:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

    # ------------------------------------------------------------ media for signed-in users

    def side_user(self, path, qs):
        """A player that can't send its sign-in with a video's subtitles and seek-bar pictures: the key in the address
        (sofa/sidekeys.py). At home only, and never a Visitor's."""
        m = re.match(r"^/media/([^/]+)/(?:subs/\d+\.vtt|trick\.bif)$", path)
        if not m or not qs.get("k") or self.network() not in HOME_NETS or self.visitor_only:
            return None
        u = auth.session_user(sidekeys.token_for(qs["k"][0], m.group(1)))
        return None if u and u.get("visitor") else u

    def media_get(self, path, qs):
        u = self.user() or self.side_user(path, qs) or self.need_user()
        if not u:
            return
        h = re.match(r"^/media/hls/([0-9a-f]{20})/([\w.]+)$", path)
        if h and config.demo_on():
            return self.send_body("Not found", status=404)
        if h:
            f = media.hls_file(h.group(1), h.group(2))
            if not f:
                return self.send_body("Not found", status=404)
            ctype = ("application/vnd.apple.mpegurl" if f.endswith(".m3u8") else "video/mp2t" if f.endswith(".ts")
                     else "video/mp4")
            with open(f, "rb") as fh:
                data = fh.read()
            if f.endswith(".m3u8"):   # start at the beginning, not the "live" end of a playlist still being written
                data = data.replace(b"#EXTM3U\n", b"#EXTM3U\n#EXT-X-START:TIME-OFFSET=0,PRECISE=YES\n", 1)
            return self.send_body(data, ctype, headers={"Cache-Control": "no-cache"})
        m = re.match(r"^/media/([^/]+)/(file|ahead|stream|travel\.mp4|preview\.mp4|subs/(\d+)\.vtt|trick\.json|trick\.bif|trick/(\d{1,3})\.jpg)$", path)
        item = self.visible_item(m.group(1), u) if m else None
        if not item:
            return self.send_body("Not found", status=404)
        kind = m.group(2)
        if u.get("visitor") and (kind == "travel.mp4" or (qs.get("download") or [""])[0] == "1"):
            return self.send_body("Not found", status=404)
        if config.demo_on() and kind == "trick.json":
            return self.json({"pending": False})                  # (the demo makes no scrubbing pictures)
        if config.demo_on() and not (kind == "file" and config.get("demo_serve_files") and demo.item_ok(item)):
            return self.send_body("Not found", status=404)          # the demo: the file as it is, or nothing
        if kind == "trick.json":
            info = trickplay.meta(item)
            if not info:
                trickplay.want(item)
            return self.json(info or {"pending": bool(config.get("trickplay"))})
        if kind == "trick.bif":                       # the same pictures as a Roku reads them
            f = trickplay.bif(item)
            if not f:
                return self.send_body("Not found", status=404)
            try:
                start = min(max(0.0, float((qs.get("offset") or ["0"])[0] or 0)), 1e6)
            except ValueError:
                start = 0.0
            if start:                                 # (converted video starts partway: so do its pictures)
                return self.send_body(trickplay.bif_from(f, start), "application/octet-stream",
                                      headers={"Cache-Control": "private, max-age=3600"})
            return self.send_file(f, cache="private, max-age=3600")
        if kind == "preview.mp4":
            f = previews.for_request(item, hd=bool((qs.get("hd") or [""])[0]))
            return self.send_file(f, cache="private, max-age=604800") if f else self.send_body("Not ready", status=503)
        if kind.startswith("trick/"):
            f = trickplay.sheet(item, int(m.group(4)))
            return self.send_file(f, cache="private, max-age=604800") if f else self.send_body("Not found", status=404)
        if kind == "travel.mp4":                     # a travel copy, to keep on this device
            f = travel.copy_path(item)
            return self.send_file(f, download=download_name(item, ".mp4")) if f else self.send_body("Not ready", status=404)
        if kind == "ahead":                          # a copy made ahead for a TV that can't play the original (sofa/ahead.py)
            f = None if config.demo_on() else ahead.served(item["id"])
            if not f:
                return self.send_body("Not found", status=404)
            media.note_direct(item, u["name"])
            return self.send_file(f)
        if kind == "file":
            if (qs.get("download") or [""])[0] == "1":
                return self.send_file(item["path"], download=download_name(item, os.path.splitext(item["path"])[1].lower()))
            if (qs.get("trailer") or [""])[0] != "1":         # a trailer on a title's page isn't "watching"
                media.note_direct(item, u["name"])
            return self.send_file(item["path"])
        if kind == "stream":
            mode = (qs.get("mode") or ["remux"])[0]
            mode = mode if mode in ("remux", "transcode", "audio") else "remux"
            start = float((qs.get("t") or ["0"])[0] or 0)
            if not media.tool("ffmpeg"):
                return self.error(503, "This server can't convert video yet (ffmpeg isn't installed).")
            audio = (qs.get("audio") or [""])[0]
            who = u["name"] + (" (trailer)" if (qs.get("trailer") or [""])[0] == "1" else "")
            return self.stream(item, mode, max(0.0, start), who, audio_index=int(audio) if audio.isdigit() else None,
                               max_height=int(qs["h"][0]) if (qs.get("h") or [""])[0] in ("360", "480", "540", "720", "1080") else None,
                               caps=media.caps_from(qs), burn=self.burn_param(qs))
        tracks = media.subtitle_tracks(item, media.probe(item["path"]))
        n = int(m.group(3))
        if n >= len(tracks):
            return self.send_body("Not found", status=404)
        offset = float((qs.get("offset") or ["0"])[0] or 0)
        self.send_body(media.subtitle_vtt(item, tracks[n], offset), "text/vtt; charset=utf-8",
                       headers={"Cache-Control": "private, max-age=3600"})

    # ------------------------------------------------------------ API

    def pair_url(self, code):
        """Where a phone approves a TV's code: the QR code's address."""
        return "http://%s/#/pair/%s" % (self.headers.get("Host") or self.host_header(), code)

    def api_get(self, path, qs):
        if path == "/api/pair/qr.png":                # a TV that can't draw a QR code (Roku): Sofa draws it
            if self.network() not in HOME_NETS:
                return self.error(403, "Signing in with a phone works at home or over Tailscale.")
            p = pairing.lookup((qs.get("code") or [""])[0])
            if not p:                                 # only a code waiting now: not a QR code of anything for anyone
                return self.error(404, "That code isn't waiting any more.")
            return self.send_body(qr.png(self.pair_url(p["code"])), "image/png", headers={"Cache-Control": "no-store"})
        if path == "/api/pair/poll":                  # a TV: "was my code approved?"
            state, user_id, name = pairing.poll((qs.get("poll") or [""])[0])
            if state != "approved":
                return self.json({"state": state})
            token = auth.start_session(user_id, self.client_ip(), self.headers.get("User-Agent"), label="Paired: " + name)
            store.log("login", "A TV (%s) was signed in with a phone" % name)
            return self.json({"state": "approved", "token": token, "user": auth.session_user(token)},
                             headers={"Set-Cookie": self.session_cookie(token, auth.SESSION_DAYS * 86400)})
        if path == "/api/session":
            u = self.user()
            return self.json({"name": config.get("name"), "version": __version__, "user": u, "theme": config.get("theme"),
                              "share": {"title": sharing.title(), "live": bool(config.get("share_live")),
                                        "games": bool(config.get("share_games")), "cinema": bool(config.get("share_cinema")),
                                        "contact": config.get("share_contact") or "",
                                        "home": not self.visitor_only} if u and u.get("visitor") else None,
                              "offline": net.offline_mode(),
                              "needs_setup": auth.user_count() == 0 and not config.demo_on(), "network": self.network(),
                              "demo": {"terms": demo.page_link("terms"), "privacy": demo.page_link("privacy"),
                                       "serve_files": bool(config.get("demo_serve_files")),
                                       "channels": demo.credits()} if config.demo_on() else None,
                              "remote": config.get("remote"), "guest_available": bool(self.guest_ok()),
                              "retro_tv": archive.on() and not (u and (u.get("kids") or u.get("visitor"))),
                              "retro_eras": archive.on() and archive.eras_on(),
                              "previews": bool(config.get("previews")),     # (off: a clip that isn't made won't be)
                              "adult_top": bool(self.adult_only(u) and toplists.on()),
                              "signup": bool(config.get("signups")),
                              "waiting": auth.waiting() if u and u.get("admin") else 0,
                              "profiles": self.may_switch(u) and len(auth.profiles()),
                              "kids_profiles": bool(u and u.get("admin") and store.q1("SELECT 1 FROM users WHERE kids = 1"))})
        u = self.need_user(admin=path.startswith("/api/admin/"))
        if not u:
            return
        if u.get("visitor") and not re.match(r"^/api/(library|progress|live|live/guide|live/archive/ia-[a-z0-9]+/now|music|screens|apps|"
                                             r"play/.+|hls/.+)$", path):
            return self.error(403, "Sign in to do that.")
        if u.get("visitor") and path.startswith("/api/live/") and not config.get("share_live"):
            return self.error(404, "Live TV isn't shared here.")
        if u.get("visitor") and path in ("/api/progress", "/api/music", "/api/screens", "/api/apps") or \
                (u.get("visitor") and path == "/api/live" and not config.get("share_live")):
            return self.json({"/api/progress": {}, "/api/screens": {"screens": []}, "/api/apps": {},
                              "/api/music": {"tracks": [], "albums": [], "artists": [], "videos": [], "likes": [], "recent": []},
                              "/api/live": {"channels": [], "groups": [], "playlists": [], "favorites": []}}[path])
        if path.startswith("/api/together"):         # watching together (sofa/together.py)
            return self.together_get(path, qs, u)
        if path == "/api/profiles":
            if not self.may_switch(u):
                return self.error(403, "Switching profiles works at home, from a signed-in profile.")
            ps = auth.profiles()
            if u.get("kids"):                          # from a Kids profile every other one asks for its code
                ps = [dict(p, locked=p["locked"] or not p["kids"]) for p in ps]
            return self.json({"profiles": ps, "me": u["id"]})
        if path == "/api/library":
            if (qs.get("since") or [""])[0] == str(LIBRARY.generated) and LIBRARY.generated:
                return self.json({"same": True})              # the once-a-minute check: nothing new, nothing to send
            out = slim_library(u)
            out["reading"] = not LIBRARY.generated          # just started: the first read isn't done yet
            gone = places.last_status()
            if not u.get("visitor") and gone:               # the main library's drive isn't connected
                out["away"] = "folder" if gone["why"] else True             # ("folder": it can't be made or opened)
            if u.get("admin"):
                out["shared"], out["share"] = sorted(sharing.shared_ids()), {"on": sharing.on(), "all": bool(config.get("share_all"))}
                out["places"] = [{"id": "", "name": "This computer", "connected": "shows" not in places._last["gone"]}] + \
                    [{"id": p["id"], "name": p["name"], "connected": places.connected(p)} for p in places.extra()]
            out["likes"] = [r["item"] for r in store.q("SELECT item FROM likes WHERE user_id = ? ORDER BY at DESC", u["id"])
                            if u.get("adult") or not r["item"].startswith(("am:", "as:", "ae:", "ax:", "perf:"))]
            return self.json(out)
        if path.startswith("/api/free/"):                 # Free to keep in Movies and Shows (sofa/freefilms.py)
            if not self.free_ok(u):
                return self.error(404, "Not found.")
            if path == "/api/free/status":
                return self.json(freefilms.status())
            if net.offline_mode():
                return self.json({"error": "Sofa is set to work offline (Server, Settings), so it can't ask the Internet Archive."})
            m = re.match(r"^/api/free/(movies|shows)$", path)
            m2 = re.match(r"^/api/free/(movie|show)/([\w.-]{1,120})$", path)
            try:
                if m:
                    return self.json({"kind": m.group(1), "items": freefilms.catalogue(m.group(1)), "status": freefilms.status()})
                if m2:
                    got = freefilms.item(m2.group(2)) if m2.group(1) == "movie" else freefilms.show(m2.group(2))
                    if not got:
                        return self.error(404, "That isn't free to keep at the Internet Archive (any more).")
                    if m2.group(1) == "movie":
                        got = dict(got, poster=self.free_poster(got))
                    return self.json(dict(got, status=freefilms.status()))
            except Exception as exc:                    # (a reply that isn't what its API says is the same as no reply)
                return self.json({"error": "The Internet Archive didn't answer (%s). Try again in a while." % str(exc)[:80]})
            return self.error(404, "Not found.")
        if path.startswith("/api/adult/"):                # a site's top lists and kept links (sofa/toplists.py)
            if not self.adult_only(u):
                return self.error(404, "Not found.")
            if path == "/api/adult/free":                # free to keep (sofa/freeadult.py): an admin's, like saving from a link
                if not u.get("admin"):
                    return self.error(403, "Only admins can save videos.")
                cat = (qs.get("cat") or ["vintage"])[0][:20]
                try:
                    n = int((qs.get("n") or ["25"])[0])
                except ValueError:
                    n = 25
                return self.json(dict(freeadult.listing(cat, n) if not net.offline_mode() else
                                      {"cat": cat, "n": n, "items": [], "error": "Sofa is set to work offline."},
                                      cats=freeadult.cats(), counts=list(freeadult.COUNTS), saving=fetch.adult_saving(),
                                      tool=bool(fetch.tool())))
            if path == "/api/adult/top":
                sites = toplists.summary()
                return self.json({"sites": sites if u.get("admin") else [x for x in sites if x["on"]],
                                  "periods": [list(p) for p in toplists.PERIODS]})
            if path == "/api/adult/kept":
                return self.json(toplists.kept(u["id"]))
            m = re.match(r"^/api/adult/top/([a-z0-9]{1,20})(?:/v/([A-Za-z0-9]{1,40}))?$", path)
            if m and m.group(2):
                it = toplists.one(u["id"], m.group(1), m.group(2))
                return self.json(it) if it else self.error(404, "That video isn't in a list any more.")
            out = toplists.listing(m.group(1), (qs.get("cat") or [""])[0][:60], (qs.get("period") or ["week"])[0]) if m else None
            return self.json(out) if out else self.error(404, "Not found.")
        if path.startswith("/api/live") and u.get("kids"):
            return self.error(403, "Live TV isn't on for this profile.")
        if path == "/api/live" and (qs.get("rev") or [""])[0] == "1":     # has Live TV's list changed? (a few letters)
            return self.json({"rev": live.rev()})
        if path == "/api/live" and u.get("admin") and (qs.get("for") or [""])[0] == "server":
            return self.json(live.summary(adult=bool(u.get("adult"))))       # the Server page: the lists, no channels
        if path == "/api/live":
            visitor = bool(u.get("visitor"))
            away = visitor or self.network() == "internet"  # straight from the channel, or not at all (live_get)
            anyway = bool(u.get("admin")) and (qs.get("down") or [""])[0] == "1"   # an admin's "show them anyway"
            # The Adult section's own channels (?adult=1): never among the others, never a Visitor's, never away from home
            xxx = bool(u.get("adult")) and not visitor and (qs.get("adult") or [""])[0] == "1"
            out = live.listing(u["id"], adult=u.get("adult"), public_only=visitor, direct_only=away, show_down=anyway, only_adult=xxx)
            if xxx:
                if u.get("admin"):
                    out["health"] = live.health(adult=True)
                else:
                    out.pop("down", None)
                out.update(eras=[], away=away, rev=live.rev(), adult=True)
                if not away:
                    live.wanted()                       # (its channels get looked at: the page shows only what plays)
                return self.json(out)
            if not visitor and (qs.get("for") or [""])[0] != "server":
                live.wanted()                           # (Live TV is in use in this home: its channels get looked at)
            if u.get("admin"):
                out["health"] = live.health(adult=bool(u.get("adult")))
            else:
                out.pop("down", None)                   # (how many are gone is the admin's to know)
            favs = {r["channel"] for r in store.q("SELECT channel FROM live_favorites WHERE user_id = ?", u["id"])}
            out["channels"] = [dict(c, fav=c["id"] in favs, playlist="archive.org") for c in archive.channels(visitor)] + out["channels"]
            # Live TV's tabs: Live now is one of the eras, with or without Sofa's own lineup
            out["eras"] = archive.eras(visitor) or [{"id": "now", "name": "Live now"}]
            out["away"] = away
            out["rev"] = live.rev()
            return self.json(out)
        if path == "/api/live/tuner-guide":            # the household's guide (XMLTV) for its own channels: never a Visitor's
            if u.get("visitor"):
                return self.error(404, "Not found.")
            ids = [x for x in (qs.get("channel") or [""])[0].split(",") if x][:60]
            start = int((qs.get("from") or [time.time()])[0])
            return self.json({"at": int(time.time()), "guide": {c: guide.on(c, start, start + 6 * 3600) for c in ids}})
        if path == "/api/dvr":                         # the household's recordings: never a Visitor's, nor a Kids profile's
            if u.get("visitor") or u.get("kids"):
                return self.error(404, "Not found.")
            return self.json(dvr.listing(LIBRARY.item_at))       # (a recording in the library: its item, to play it)
        if path == "/api/admin/tuners":
            return self.json({"tuners": tuners.status(), "guide": guide.status()})
        if path == "/api/live/guide":                  # the archive channels' guide: what's on and next, by the clock
            chans = archive.guide(visitor=bool(u.get("visitor")))
            era, grp = (qs.get("era") or [""])[0], (qs.get("group") or [""])[0]
            if era or grp:                             # the channels in view that aren't ready yet: fetched first
                archive.want([c["id"] for c in chans if not c["programs"] and (c["era"] == era or c["group"] == grp)])
            return self.json({"at": int(time.time()), "channels": chans})
        m = re.match(r"^/api/live/archive/(ia-[a-z0-9]+)/now$", path)
        if m:                                          # an Internet Archive channel: what's on, from where
            if not archive.available(m.group(1), visitor=bool(u.get("visitor"))):
                return self.error(404, "That channel isn't on.")
            try:
                return self.json(archive.now(m.group(1)))
            except OSError as exc:
                return self.error(503, str(exc))
        if path == "/api/music":
            out = LIBRARY.music_public()
            out["likes"] = [r["item"] for r in store.q("SELECT item FROM music_likes WHERE user_id = ? ORDER BY at DESC", u["id"])]
            out["recent"] = [r["item"] for r in store.q("SELECT item FROM music_plays WHERE user_id = ? ORDER BY at DESC LIMIT 60",
                                                         u["id"])]
            return self.json(out)
        m = re.match(r"^/api/details/(.+)$", path)
        if m:                                         # a title's file in full, for its page (sofa/details.py)
            item = self.visible_item(m.group(1), u)
            if not item or item["kind"] not in ("episode", "movie", "extra"):
                return self.error(404, "That video isn't in the library any more.")
            if config.demo_on():                      # (the demo's files are its publishers': nothing to read here)
                return self.json({"id": item["id"], "read": False})
            return self.json(details.for_item(item, media.caps_from(qs), LIBRARY.find(item.get("show_id") or item["id"]),
                                              admin=bool(u.get("admin"))))
        m = re.match(r"^/api/travel/(.+)$", path)
        if m:                                         # can this device keep this video as it is, or does it need a travel copy?
            item = self.visible_item(m.group(1), u)
            if not item or item["kind"] not in ("episode", "movie", "extra", "musicvideo"):
                return self.error(404, "That video isn't in the library any more.")
            caps = media.caps_from(qs)
            info = media.probe(item["path"]) or {}
            st = travel.status(item)
            copy_size = st.pop("size", None)
            return self.json(dict(st, copy_size=copy_size, direct=media.plan(item, caps)["mode"] == "direct",
                                  size=item.get("size"), duration=info.get("duration"), ext=item.get("ext")))
        m = re.match(r"^/api/pair/(\d{6})$", path)
        if m:                                         # the phone's approval page
            p = pairing.lookup(m.group(1))
            if not p:
                return self.error(404, "That code isn't valid any more. The TV shows a new one: try that.")
            ps = [x for x in auth.profiles() if u.get("admin") or x["id"] == u["id"] or x["kids"]]
            return self.json({"device": p["name"], "profiles": ps, "me": u["id"]})
        if path == "/api/screen/wait":             # this page, waiting to be told what to play (the phone remote)
            return self.json({"commands": screens.wait((qs.get("id") or [""])[0][:40], (qs.get("name") or [""])[0],
                                                       u["id"], (qs.get("tv") or [""])[0] == "1")})
        if path == "/api/apps":                    # Sofa's TV apps on this computer (the Fire TV app's version)
            return self.json(apps.status())
        if path == "/api/apps/firetv/install":     # how putting the app on this Fire TV is going
            return self.json(apps.install_status(self.device_ip()))
        if path == "/api/screens":                 # this person's other open screens (a guest at home: the house's TVs)
            me = (qs.get("me") or [""])[0]
            if u.get("guest"):
                return self.json({"screens": screens.tvs_for_guest(me) if self.guest_ok() else []})
            return self.json({"screens": screens.listing(u["id"], exclude=me)})
        if path == "/api/progress":
            rows = store.q("SELECT item, t, d, done, at FROM progress WHERE user_id = ?", u["id"])
            return self.json({r["item"]: {"t": r["t"], "d": r["d"], "done": bool(r["done"]), "at": r["at"]} for r in rows})
        m = re.match(r"^/api/play/(.+)$", path)
        if m:
            item = self.visible_item(m.group(1), u)
            if not item:
                return self.error(404, "That video isn't in the library any more.")
            if config.demo_on():                       # the public demo: as it is, from its publisher (or here)
                return self.json(demo.play_plan(item))
            caps = media.caps_from(qs)
            if item["kind"] == "track":
                direct = music.playable_directly(item) or not media.tool("ffmpeg")
                return self.json({"mode": "direct" if direct else "audio", "duration": item.get("duration"),
                                  "url": "/media/%s/%s" % (item["id"], "file" if direct else "stream?mode=audio"),
                                  "subtitles": []})
            p = media.plan(item, caps)
            trailer = (qs.get("trailer") or [""])[0] == "1"
            if item["kind"] == "episode" and not trailer:
                intros.want(item)
                trickplay.want(item)
            base = "/media/%s/" % item["id"]
            tracks = media.subtitle_tracks(item, p["info"])
            original, copy = p, None
            if p["mode"] == "transcode" and not trailer:
                # a copy made ahead (sofa/ahead.py) plays as it is here: no converting while it plays. Otherwise,
                # someone at home who had this converted for its picture gets the next episodes made ahead.
                copy = ahead.ready(item, caps, p)
                if copy:
                    p = media.plan(dict(item, path=copy, ext="mp4"), caps)
                elif not (u.get("visitor") or u.get("guest")) and ahead.picture_is_why(p, caps):
                    threading.Thread(target=ahead.want_next, args=(item, caps, u["name"], LIBRARY), daemon=True).start()
            out = {"mode": p["mode"], "duration": p["duration"] or original["duration"], "why": p.get("why") or [],
                   "max_height": p.get("max_height"), "ahead": bool(copy),
                   "audio": media.audio_tracks(p["info"], item), "error": media.last_error(item["id"]),
                   "markers": intros.for_player(item["id"]),
                   "intro_status": "looking" if item["kind"] == "episode" and not intros.for_player(item["id"]) else None,
                   "url": base + ("ahead" if copy else "file" if p["mode"] == "direct" else "stream?mode=" + p["mode"]),
                   "subtitles": [{"label": t["label"] or "Subtitles", "lang": t["lang"] or "und", "code": t.get("code"),
                                  "forced": t.get("forced"), "sdh": t.get("sdh"),
                                  "url": "%ssubs/%d.vtt" % (base, i)} for i, t in enumerate(tracks)],
                   "picture_subtitles": media.picture_subtitles(original["info"])}
            if p["mode"] == "unsupported":
                out["message"] = ("This file needs converting to play here, and ffmpeg isn't installed on the "
                                  "server yet. An admin can install it from the Server page.")
            # A trailer on a title's page: the file as it is, or repackaged on the fly (cheap); converting it
            # would load a slow server for a few minutes of background, so the short preview clip plays instead.
            out["trailer"] = ("direct" if p["mode"] == "direct" else "stream" if p["mode"] == "remux" or
                              (p["mode"] == "transcode" and not machine.gentle() and not media.should_wait()) else "clip")
            if (qs.get("keys") or [""])[0] == "1" and not trailer and not u.get("visitor"):
                # a player that fetches the files beside the video without the app's sign-in (Roku's: sofa/sidekeys.py)
                out["key"] = sidekeys.make(self.token(), item["id"])
                out["scrub"] = bool(trickplay.meta(item))
                if out["scrub"]:
                    trickplay.want_bif(item)
                else:
                    trickplay.want(item)
            return self.json(out)
        m = re.match(r"^/api/hls/(.+)$", path)
        if m and config.demo_on():                    # the public demo converts nothing for anyone
            return self.error(404, "Not on the demo.")
        if m:
            item = self.visible_item(m.group(1), u)
            if not item:
                return self.error(404, "That video isn't in the library any more.")
            if not media.tool("ffmpeg"):
                return self.error(503, "This server can't convert video yet (ffmpeg isn't installed).")
            mode = (qs.get("mode") or ["remux"])[0]
            # (another sound track picked while a copy made ahead plays: the copy is repackaged, not the original)
            item = ahead.swap(item, media.caps_from(qs), self.burn_param(qs))
            try:
                sid = media.hls_start(item, mode if mode in ("remux", "transcode") else "remux",
                                      max(0.0, float((qs.get("t") or ["0"])[0] or 0)), u["name"],
                                      replace=(qs.get("replace") or [None])[0], owner=self.owner(),
                                      audio_index=int(qs["audio"][0]) if (qs.get("audio") or [""])[0].isdigit() else None,
                                      max_height=int(qs["h"][0]) if (qs.get("h") or [""])[0] in ("360", "480", "540", "720", "1080") else None,
                                      caps=media.caps_from(qs), burn=self.burn_param(qs))
            except RuntimeError:
                return self.error(503, "The server is busy converting other videos for other people. Try again in a moment.")
            except OSError as exc:
                return self.error(500, "ffmpeg couldn't start: %s" % exc)
            # `start`: where its first picture really is (copied video starts on the keyframe before the place asked for)
            return self.json({"url": "/media/hls/%s/index.m3u8" % sid, "session": sid, "start": media.hls_from(sid)})
        if path == "/api/admin/status":
            d = admin_status()
            if not u.get("adult"):          # the Adult section's titles are left out of the count, as from the list
                d = dict(d, library=dict(d["library"], missing=d["library"]["missing"] - d["library"].get("missing_adult", 0)))
            return self.json(d)
        if path == "/api/admin/history":           # bringing history from Plex or Jellyfin: how it's going, the dry run
            return self.json(history.status(adult_ok=bool(u.get("adult"))))
        if path == "/api/admin/sharing":
            return self.json(sharing_status())
        m = re.match(r"^/api/admin/disc/play/([0-9a-f]{20})/([\w.]+)$", path)
        if m:                                      # a DVD being watched in Sofa's player: its list and its pieces
            f = disc.play_file(m.group(1), m.group(2))
            if not f:
                return self.send_body("Not found", status=404)
            with open(f, "rb") as fh:
                data = fh.read()
            if f.endswith(".m3u8"):                # (from the start, not the end of a list still being written)
                data = data.replace(b"#EXTM3U\n", b"#EXTM3U\n#EXT-X-START:TIME-OFFSET=0,PRECISE=YES\n", 1)
            return self.send_body(data, "application/vnd.apple.mpegurl" if f.endswith(".m3u8") else "video/mp2t",
                                  headers={"Cache-Control": "no-cache"})
        if path == "/api/admin/disc/poster":       # the picture found for the disc in a drive
            f = None if config.demo_on() else disc.poster((qs.get("drive") or [""])[0])
            return self.send_file(f, cache="private, max-age=300") if f else self.send_body("Not found", status=404)
        if path == "/api/admin/disc/browse":       # Save from a folder or disc image: a folder on this computer
            try:
                return self.json(disc.browse((qs.get("path") or [""])[0] or None))
            except ValueError as exc:
                return self.error(400, str(exc))
        if path == "/api/admin/disc/copies":       # ...and the DVD copies found on it by themselves
            return self.json({"copies": slow.cached("disc-copies", 60, disc.find_copies, wait=10, default=[])})
        if path == "/api/admin/capture/look":      # a look through the capture stick: picture and sound
            from . import capture
            try:
                got = capture.preview((qs.get("device") or [""])[0])
            except ValueError as exc:
                return self.error(400, str(exc))
            import base64
            pic = got.pop("picture")
            return self.json(dict(got, picture="data:image/jpeg;base64," + base64.b64encode(pic).decode("ascii") if pic else None))
        if path == "/api/admin/disc/playing":      # how watching a disc is going (it stopped: why)
            return self.json(disc.play_status((qs.get("session") or [""])[0]))
        if path == "/api/admin/disc":              # Save this disc: the drives, what's in them, how a save is going
            return self.json(dict(_disc_status(), here=self.network() == "local"))     # (here: at the Sofa computer itself)
        if path == "/api/admin/convert":
            return self.json(dict(optimize.status(LIBRARY), ahead=ahead.status()))
        m = re.match(r"^/api/admin/ahead/(.+)$", path)
        if m:                                          # a show's copies made ahead, for its page
            return self.json(ahead.show_state(m.group(1), LIBRARY))
        if path == "/api/admin/duplicates":
            return self.json({"groups": slow.cached("duplicates-%s" % LIBRARY.generated, 300, lambda: housekeeping.duplicates(LIBRARY), wait=25, default=[],
                                                        instead_of="duplicates-")})
        if path == "/api/admin/sessions":
            return self.json({"sessions": auth.sessions()})
        if path == "/api/admin/upload/check":          # before sending a file: will it be taken?
            try:
                size = int((qs.get("size") or ["0"])[0])
            except ValueError:
                size = 0
            adult = (qs.get("adult") or [""])[0] == "1"
            if adult and not u.get("adult"):
                return self.error(403, "Switch the Adult section on for yourself first (Server, People).")
            problem = uploads.check(uploads.safe_name((qs.get("name") or [""])[0]), size, adult)
            return self.json({"ok": not problem, "problem": problem})
        if path == "/api/admin/update":
            return self.json(updater.status())
        if path == "/api/admin/intros":
            return self.json(intros.status(LIBRARY))
        if path == "/api/admin/internet":
            return self.json(internet_status())
        if path == "/api/admin/storage":
            return self.json(places.status(LIBRARY, bool(u.get("adult"))))
        if path == "/api/admin/report":            # a text file to send when asking for help
            private = bool(u.get("adult")) and (qs.get("adult") or [""])[0] == "1"
            text = report.build(u["name"], include_private=private)
            store.log("settings", "%s downloaded a report%s" % (u["name"], " with Adult details" if private else ""))
            return self.send_body(text, headers={"Content-Disposition": 'attachment; filename="sofa-report-%s.txt"' % time.strftime("%Y-%m-%d-%H%M"),
                                                 "Cache-Control": "no-store"})
        if path == "/api/admin/missing":
            return self.json({"items": [m for m in LIBRARY.missing_details() if u.get("adult") or not m.get("adult")]})
        if path == "/api/admin/downloads":
            return self.json(fetch.status(viewer_adult=u.get("adult")))
        if path == "/api/admin/match":
            entry = LIBRARY.find((qs.get("id") or [""])[0])
            if not entry or (entry.get("adult") and not u.get("adult")):
                return self.error(404, "That isn't in the library any more.")
            query = ((qs.get("q") or [""])[0] or entry.get("name") or entry.get("title") or "").strip()
            year = (qs.get("year") or [""])[0]
            try:
                if "seasons" in entry and not entry.get("adult"):
                    found = metadata.search_shows(query)
                else:
                    found = metadata.search_movies(query, int(year) if year.isdigit() else None, adult=entry.get("adult"))
            except Exception as exc:
                return self.error(502, "Couldn't reach the lookup service. Is this computer online? (%s)" % str(exc)[:80])
            return self.json({"query": query, "results": found, "current": metadata.override(entry["id"]),
                              "source": entry.get("source"), "keys": {"tmdb": bool(config.get("tmdb_api_key")),
                                                                     "tpdb": bool(config.get("theporndb_api_key"))}})
        self.error(404, "Unknown request.")

    def api_post(self, path, data):
        ip = self.client_ip()
        if path == "/api/setup":
            if auth.user_count() > 0:
                return self.error(409, "This server is already set up. Sign in instead.")
            if self.network() not in HOME_NETS:
                return self.error(403, "Set up Sofa from a device at home.")
            problem = auth.validate_new(data.get("name"), data.get("password"))
            if problem:
                return self.error(400, problem)
            user = auth.create_user(data["name"], data["password"], admin=True)
            store.log("account", "Created admin account \"%s\"" % user["name"])
            token = auth.start_session(user["id"], ip, self.headers.get("User-Agent"))
            return self.json({"ok": True}, headers={"Set-Cookie": self.session_cookie(token, auth.SESSION_DAYS * 86400)})
        if path == "/api/pair/start":                  # a TV: "give me a code to show"
            if self.network() not in HOME_NETS:
                return self.error(403, "Signing in with a phone works at home or over Tailscale.")
            code, poll = pairing.start(str(data.get("name") or "TV"), ip)
            return self.json({"code": code, "poll": poll, "expires": pairing.LIFETIME, "url": self.pair_url(code),
                              "qr": "/api/pair/qr.png?code=" + code})
        if path == "/api/login":
            if auth.throttled(ip, auth.account_key(data.get("name"))):
                return self.error(429, "Too many attempts. Wait 15 minutes and try again.")
            row = auth.login(data.get("name"), data.get("password"), ip)
            if not row:
                return self.error(401, "That name and password don't match.")
            if row["pending"]:
                return self.error(403, "Your account is waiting for approval. Whoever runs this Sofa will let you in.")
            token = auth.start_session(row["id"], ip, self.headers.get("User-Agent"))
            store.log("login", "%s signed in from %s" % (row["name"], self.network_label()), {"ip": ip})
            return self.json({"ok": True}, headers={"Set-Cookie": self.session_cookie(token, auth.SESSION_DAYS * 86400)})
        if path == "/api/signup":                     # "Create an account": waits for an admin's yes
            if not config.get("signups"):
                return self.error(403, "This Sofa doesn't take new accounts. Ask whoever runs it to add you.")
            if auth.throttled(ip):
                return self.error(429, "Too many attempts. Wait 15 minutes and try again.")
            try:
                user = auth.request_account(str(data.get("name") or ""), str(data.get("password") or ""), data.get("note"), ip)
            except ValueError as exc:
                return self.error(400, str(exc))
            store.log("account", "\"%s\" asked for an account (from %s)" % (user["name"], self.network_label()), {"ip": ip})
            return self.json({"ok": True, "pending": True})
        if path == "/api/profiles/switch":           # "Who's watching?": from one signed-in profile to another, at home
            u = self.user()
            if not self.may_switch(u):
                return self.error(403, "Switching profiles works at home, from a signed-in profile.")
            target = next((p for p in auth.profiles() if p["id"] == data.get("id")), None)
            if not target:
                return self.error(404, "That profile isn't there any more.")
            leaving_kids = u.get("kids") and not target["kids"]        # out of a Kids profile: always that profile's code
            if (target["locked"] or leaving_kids) and target["id"] != u["id"]:
                if auth.throttled(ip, "profile:%d" % target["id"]):
                    return self.error(429, "Too many tries. Wait 15 minutes and try again.")
                if not auth.check_code(target["id"], data.get("code")):
                    auth.record_failure(ip, "profile:%d" % target["id"])
                    return self.error(403, "That PIN isn't right." if target["pin"] else "That password isn't right.")
            app = self.headers.get("Authorization", "").startswith("Bearer ")
            label = auth.session_label(self.token()) if app else None
            auth.end_session(self.token())
            token = auth.start_session(target["id"], ip, self.headers.get("User-Agent"), label=label)
            store.log("login", "%s is watching on %s" % (target["name"], self.network_label()), {"ip": ip})
            return self.json(dict({"ok": True}, **({"token": token} if app else {})),     # an app keeps its token itself
                             headers={"Set-Cookie": self.session_cookie(token, auth.SESSION_DAYS * 86400)})
        if path == "/api/profile":                    # your own avatar and PIN
            u = self.user()
            if not u or u.get("guest"):
                return self.error(403, "Sign in first.")
            try:
                if "pin" in data:
                    row = store.q1("SELECT pw FROM users WHERE id = ?", u["id"])
                    if not auth.check_password(str(data.get("password") or ""), row["pw"]):
                        return self.error(403, "Type your password to change the PIN.")
                auth.set_profile(u["id"], avatar=data.get("avatar"), pin=data.get("pin"))
            except (ValueError, TypeError) as exc:
                return self.error(400, str(exc))
            return self.json({"ok": True})
        if path == "/api/guest":
            if not self.guest_ok():
                return self.error(403, "Guest access works on the home Wi-Fi only.")
            user = auth.guest_user()
            token = auth.start_session(user["id"], ip, self.headers.get("User-Agent"))
            store.log("login", "A guest joined from %s" % ip)
            return self.json({"ok": True}, headers={"Set-Cookie": self.session_cookie(token, auth.GUEST_HOURS * 3600)})
        if path == "/api/logout":
            auth.end_session(self.token())
            return self.json({"ok": True}, headers={"Set-Cookie": self.session_cookie("", 0)})
        if self.visitor_only and not (self.user() or {}).get("visitor"):
            return self.error(403, "Signing in works at home only on this Sofa.")

        u = self.need_user(admin=path.startswith("/api/admin/"))
        if not u:
            return
        if u.get("visitor"):                          # a Visitor only watches: their place stays on their device
            if path.startswith(("/api/progress/", "/api/screen/state")):
                return self.json({"ok": True})
            return self.error(403, "Sign in to do that.")
        if path.startswith("/api/together"):         # watching together (sofa/together.py)
            return self.together_post(path, data, u)
        m = re.match(r"^/api/travel/(.+)$", path)
        if m:
            item = self.visible_item(m.group(1), u)
            if not item:
                return self.error(404, "That video isn't in the library any more.")
            travel.want(item)
            return self.json({"ok": True})
        if path == "/api/apps/firetv/install":      # "Install the Sofa app", pressed on a Fire TV: Sofa puts it on that one
            if not self.may_switch(u):
                return self.error(403, "Install the app from the Fire TV itself, at home, signed in as yourself.")
            apps.start_install(self.device_ip(), u["name"])
            return self.json(apps.install_status(self.device_ip()))
        if path == "/api/admin/apps/fetch":          # get the newest Fire TV app from GitHub now
            if net.offline_mode():
                return self.error(409, "Sofa is set to work offline. Put sofa-firetv.apk in Sofa's data/apps folder yourself, "
                                       "or switch offline mode off (Settings).")
            threading.Thread(target=lambda: apps.fetch(force=True), daemon=True).start()
            return self.json({"ok": True})
        if path == "/api/pair/approve":
            if not self.may_switch(u):
                return self.error(403, "Approve TVs from home (or over Tailscale), signed in as yourself.")
            target = next((x for x in auth.profiles() if x["id"] == data.get("profile")), None)
            if not target or not (u.get("admin") or target["id"] == u["id"] or target["kids"]):
                return self.error(403, "You can sign a TV in as yourself, or as a Kids profile.")
            if not pairing.approve(data.get("code"), target["id"]):
                return self.error(404, "That code isn't valid any more. The TV shows a new one: try that.")
            return self.json({"ok": True})
        if path == "/api/admin/sessions":            # sign a device out
            auth.end_session_by_id(str(data.get("id") or ""))
            return self.json({"ok": True})
        if path == "/api/screen/state":
            screens.report(str(data.get("id") or "")[:40], u["id"], data.get("state") or {})
            return self.json({"ok": True})
        m = re.match(r"^/api/screens/([\w-]{1,40})$", path)
        if m:
            cmd = data.get("command") or {}
            if cmd.get("item") and not self.visible_item(cmd["item"], u):
                return self.error(404, "That video isn't in the library any more.")
            if u.get("guest"):
                if not self.guest_ok() or not screens.send_as_guest(m.group(1), cmd, data.get("name") or "A guest"):
                    return self.error(404, "That TV isn't open any more, or it's playing someone else's video.")
            elif not screens.send(m.group(1), u["id"], cmd, data.get("name")):
                return self.error(404, "That screen isn't open any more.")
            return self.json({"ok": True})
        if path == "/api/me/prefs":                  # this profile's Home rows and look, on every screen
            if u.get("guest"):
                return self.error(403, "Guests can't keep choices.")
            return self.json({"prefs": auth.save_prefs(u["id"], data)})
        m = re.match(r"^/api/progress/(.+)$", path)
        if m:
            item_id = m.group(1)
            if data.get("clear"):
                store.ex("DELETE FROM progress WHERE user_id = ? AND item = ?", u["id"], item_id)
            else:
                t, d = number(data.get("t")), number(data.get("d"))
                if t is None or d is None:                  # ("NaN" would be kept, and /api/progress then not JSON)
                    return self.error(400, "A place is a number of seconds.")
                store.ex("INSERT OR REPLACE INTO progress (user_id, item, t, d, done, at) VALUES (?,?,?,?,?,?)",
                         u["id"], item_id, t, d, 1 if data.get("done") else 0, int(time.time() * 1000))
            return self.json({"ok": True})
        if path == "/api/admin/intros":
            intros.recheck()
            return self.json({"ok": True})
        if path == "/api/admin/relocate":            # an admin moves or deletes something that's out of place
            key, target = data.get("id") or "", data.get("target") or {}
            item, entry = LIBRARY.item(key), LIBRARY.find(key)
            thing = item or entry
            if not thing or (thing.get("adult") and not u.get("adult")):
                return self.error(404, "That isn't in the library any more.")
            if target.get("kind") == "adult" and not u.get("adult"):
                return self.error(403, "Switch the Adult section on for yourself first (Server, People).")
            try:
                if item:
                    message = organizer.relocate(item["path"], target, private=bool(item.get("adult")))
                elif entry.get("seasons") is not None and LIBRARY.dirs.get(key):
                    message = organizer.relocate_show(LIBRARY.dirs[key], target, private=bool(entry.get("adult")))
                else:
                    return self.error(400, "This can't be moved from here.")
            except ValueError as exc:
                return self.error(400, str(exc))
            except OSError as exc:
                return self.error(500, "Couldn't move it: %s" % (exc.strerror or exc))
            LIBRARY.drop(key)
            slow.forget("deleted")
            LIBRARY.scan("moved from the app", quick=True)
            return self.json({"ok": True, "message": message})
        if path == "/api/admin/cache":
            if data.get("free"):
                housekeeping.free_space()
                slow.forget("cache")
            if data.get("retry_details"):
                n = housekeeping.retry_lookups()
                threading.Thread(target=LIBRARY.scan, args=("looking up details again",), daemon=True).start()
                return self.json({"ok": True, "forgotten": n})
            return self.json(dict(housekeeping.usage(max_age=0), ok=True))
        if path == "/api/admin/machine":              # test this computer's video conversion again
            threading.Thread(target=machine.measure, kwargs={"force": True}, daemon=True).start()
            return self.json({"ok": True})
        if path == "/api/admin/storage":              # drives: use one, stop using it, file new things there, move a title
            try:
                if data.get("add"):
                    a = data["add"]
                    places.add(a.get("path") or "", a.get("name"), bool(a.get("new_here")))
                    threading.Thread(target=LIBRARY.scan, args=("a drive was added",), daemon=True).start()
                if data.get("remove"):
                    places.remove(data["remove"])
                    threading.Thread(target=LIBRARY.scan, args=("a drive was removed",), daemon=True).start()
                if data.get("start_here") in places.MADE + (("adult",) if u.get("adult") else ()):     # its drive isn't coming back
                    places.start_here(data["start_here"])
                    slow.forget("disk", "deleted", "inbox")
                    threading.Thread(target=LIBRARY.scan, args=("the library starts again",), daemon=True).start()
                if "new_to" in data:
                    places.set_target(data.get("new_to") or "")
                if data.get("move"):
                    m = data["move"]
                    entry = LIBRARY.find(m.get("id") or "")
                    folder = LIBRARY.dirs.get(m.get("id") or "")
                    if not entry or (entry.get("adult") and not u.get("adult")):
                        return self.error(404, "That isn't in the library any more.")
                    if not folder:
                        return self.error(400, "This movie isn't in a folder of its own, so it can't be moved yet.")
                    key = "adult" if entry.get("adult") else ("shows" if entry.get("seasons") is not None else "movies")
                    places.move(folder, key, m.get("to") or "", entry.get("name") or entry.get("title"), private=bool(entry.get("adult")))
            except ValueError as exc:
                return self.error(400, str(exc))
            return self.json(dict(places.status(LIBRARY, bool(u.get("adult"))), ok=True))
        if path == "/api/admin/sharing":             # the public library: on/off, what's in it, the link
            changes = {k: bool(data[k]) for k in ("share_on", "share_all", "share_live", "share_games", "share_cinema", "public_open")
                       if k in data}
            if "share_title" in data:
                changes["share_title"] = str(data["share_title"] or "").strip()[:60]
            if "share_contact" in data:                 # an email address or a web page: where copyright notices go
                contact = str(data["share_contact"] or "").strip()[:120]
                if contact and not (re.match(r"^[^@\s<>\"]+@[^@\s<>\"]+\.[^@\s<>\"]+$", contact) or re.match(r"^https://[^\s<>\"]+$", contact)):
                    return self.error(400, "Use an email address or an https:// page.")
                changes["share_contact"] = contact
            if changes:
                config.update(changes)
                sharing.settings_changed()
                if changes.get("share_on"):
                    sharing.token()
                if "share_on" in changes:
                    store.log("settings", "%s %s the public library" % (u["name"], "switched on" if changes["share_on"] else "switched off"))
            if data.get("new_link"):
                sharing.new_link()
                store.log("settings", "%s made a new share link (the old one stopped working)" % u["name"])
            item = data.get("item")
            if isinstance(item, dict) and item.get("id"):
                entry = LIBRARY.find(str(item["id"]))
                if not entry or entry.get("adult"):
                    return self.error(404, "That can't be shared.")
                sharing.set_shared(entry["id"], bool(item.get("on")))
            return self.json(dict(sharing_status(), ok=True))
        if path == "/api/admin/restart":             # Sofa starts again (a stuck page, a drive that went away…)
            store.log("settings", "%s restarted Sofa" % u["name"])
            threading.Timer(1.0, updater.restart).start()
            return self.json({"ok": True, "started": int(STARTED)})
        if path == "/api/admin/deleted":
            if data.get("empty"):
                organizer.empty_deleted()
            slow.forget("deleted")
            return self.json(dict(organizer.deleted_summary(), ok=True))
        if path == "/api/admin/pictures":           # take new pictures from the videos: one title, or everything
            entry_id = data.get("id")
            if entry_id:
                entry = LIBRARY.find(entry_id)
                if not entry or (entry.get("adult") and not u.get("adult")):
                    return self.error(404, "That isn't in the library any more.")
            LIBRARY.new_pictures(entry_id)
            threading.Thread(target=LIBRARY.scan, args=("new pictures",), daemon=True).start()
            if entry_id and entry.get("adult"):
                store.log_private("settings", "%s asked for new pictures of a private video" % u["name"])
            else:
                store.log("settings", "%s asked for new pictures of %s" % (
                    u["name"], ("\"%s\"" % (entry.get("name") or entry.get("title"))) if entry_id else "the whole library"))
            return self.json({"ok": True})
        m = re.match(r"^/api/admin/markers/(.+)$", path)
        if m:
            item = LIBRARY.item(m.group(1))
            kind = data.get("kind")
            if not item or kind not in ("intro", "recap", "credits"):
                return self.error(400, "Unknown video or marker.")
            if data.get("clear"):
                intros.clear_marker(item["id"], kind)
            elif data.get("season"):
                try:
                    start, end = float(data["start"]), float(data["end"])
                except (KeyError, TypeError, ValueError):
                    return self.error(400, "Give a start and an end.")
                n = intros.set_for_season(LIBRARY, item, kind, start, end)
                return self.json({"ok": True, "episodes": n, "markers": intros.for_player(item["id"])})
            else:
                try:
                    start, end = float(data["start"]), float(data["end"])
                except (KeyError, TypeError, ValueError):
                    return self.error(400, "Give a start and an end.")
                if not 0 <= start < end:
                    return self.error(400, "The end has to come after the start.")
                intros.set_marker(item["id"], kind, start, end, "manual")
            return self.json({"ok": True, "markers": intros.for_player(item["id"])})
        if path == "/api/adult/age":                      # "I am 18 or older", said by the person themselves, once
            if not u.get("adult_ask") or data.get("ok") is not True or config.demo_on():
                return self.error(400 if u.get("adult") or u.get("adult_ask") else 404, "Nothing to confirm.")
            if auth.confirm_age(u["id"]):
                store.log("account", "%s said they are 18 or older (asked before the Adult section opens)" % u["name"])
            return self.json({"ok": True})
        if path == "/api/free/save":                      # Free to keep: a film into Movies, a show's episodes into Shows
            if not self.free_ok(u):
                return self.error(404, "Not found.")
            try:
                if data.get("kind") == "show":
                    only = data.get("only")
                    out = freefilms.save_show(str(data.get("id") or ""), set(str(x) for x in only) if isinstance(only, list) else None, u["name"])
                else:
                    out = freefilms.save_movie(str(data.get("id") or ""), u["name"])
            except (OSError, ValueError) as exc:
                return self.error(400, str(exc))
            return self.json(dict(out, status=freefilms.status()))
        if path == "/api/adult/free":                     # save a list of free-to-keep films into Adult
            if not self.adult_only(u) or not u.get("admin"):
                return self.error(404, "Not found.")
            try:
                only = data.get("only")
                n = int(data.get("n") or 25)
                out = freeadult.save(str(data.get("cat") or "vintage"), n,
                                     set(str(x) for x in only) if isinstance(only, list) else None)
            except (ValueError, TypeError) as exc:
                return self.error(400, str(exc))
            store.log_private("download", "Queued %d free film%s for Adult" % (out["queued"], "" if out["queued"] == 1 else "s"))
            return self.json(dict(out, saving=fetch.adult_saving(), tool=bool(fetch.tool())))
        if path == "/api/adult/kept":                     # a listed video played (keep absent), kept or let go
            if not self.adult_only(u):
                return self.error(404, "Not found.")
            try:
                row = toplists.note(u["id"], str(data.get("site") or ""), str(data.get("id") or ""),
                                    data.get("keep") if isinstance(data.get("keep"), bool) else None)
            except ValueError as exc:
                return self.error(400, str(exc))
            return self.json({"ok": True, "link": row}) if row or data.get("keep") is False else \
                self.error(404, "That video isn't in a list any more.")
        m = re.match(r"^/api/like/(.{1,200})$", path)
        if m:
            key = m.group(1)
            item = LIBRARY.item(key) or LIBRARY.find(key)
            adultish = key.startswith("perf:") or bool(item and item.get("adult"))
            if (not item and not key.startswith(("perf:", "studio:"))) or (adultish and not u.get("adult")):
                return self.error(404, "That isn't in the library any more.")
            if data.get("on"):
                store.ex("INSERT OR REPLACE INTO likes (user_id, item, at) VALUES (?,?,?)", u["id"], key, int(time.time() * 1000))
            else:
                store.ex("DELETE FROM likes WHERE user_id = ? AND item = ?", u["id"], key)
            return self.json({"ok": True})
        if path == "/api/hls/stop":
            media.hls_stop_owner(self.owner())
            return self.json({"ok": True})
        if path.startswith("/api/live") and u.get("kids"):
            return self.error(403, "Live TV isn't on for this profile.")
        m = re.match(r"^/api/live/failed/([0-9a-f]{12})$", path)     # "this channel didn't play for me"
        if m:
            chan = live.channel(m.group(1))
            if not live.visible(chan) or (chan.get("adult") and not u.get("adult")) or \
                    (u.get("visitor") and not config.get("share_live")):
                return self.error(404, "That channel isn't on.")
            # Sofa looks itself (it isn't taken on trust), and not on a Visitor's say-so: the public library can't
            # make this home's connection go anywhere.
            return self.json({"ok": True, "looking": not u.get("visitor") and live.look_again(chan["id"])})
        m = re.match(r"^/api/live/favorite/([0-9a-f]{12}|ia-[a-z0-9]{1,40})$", path)   # a list's channel, or Retro TV's
        if m:
            if m.group(1).startswith("ia-") and m.group(1) not in archive.BY_ID:
                return self.error(404, "That channel isn't on.")
            if data.get("on"):
                store.ex("INSERT OR IGNORE INTO live_favorites (user_id, channel) VALUES (?,?)", u["id"], m.group(1))
            else:                                       # (the same channel from every list it's in)
                for cid in live.twins(m.group(1)):
                    store.ex("DELETE FROM live_favorites WHERE user_id = ? AND channel = ?", u["id"], cid)
            return self.json({"ok": True})
        if path == "/api/live/warm":                  # the channels next up and down: their playlists fetched ahead
            if not u.get("visitor") and self.network() != "internet":
                chans = [live.channel(str(x)) for x in (data.get("ids") or [])[:2] if re.match(r"^[0-9a-f]{12}$", str(x))]
                live.warm([c for c in chans if live.visible(c) and not c.get("tuner") and (u.get("adult") or not c.get("adult"))])
            return self.json({"ok": True})
        m = re.match(r"^/api/music/(like|played)/(.+)$", path)
        if m:
            item = LIBRARY.item(m.group(2))
            if not item or item["kind"] not in ("track", "musicvideo"):
                return self.error(404, "That song isn't in the library any more.")
            now = int(time.time() * 1000)
            if m.group(1) == "like":
                if data.get("on"):
                    store.ex("INSERT OR REPLACE INTO music_likes (user_id, item, at) VALUES (?,?,?)", u["id"], item["id"], now)
                else:
                    store.ex("DELETE FROM music_likes WHERE user_id = ? AND item = ?", u["id"], item["id"])
            else:
                store.ex("INSERT OR REPLACE INTO music_plays (user_id, item, at) VALUES (?,?,?)", u["id"], item["id"], now)
                store.ex("""DELETE FROM music_plays WHERE user_id = ? AND item NOT IN
                            (SELECT item FROM music_plays WHERE user_id = ? ORDER BY at DESC LIMIT 200)""", u["id"], u["id"])
            return self.json({"ok": True})
        if path == "/api/admin/guest/clear":
            auth.clear_guest()
            store.log("account", "%s cleared the guest history" % u["name"])
            return self.json({"ok": True})
        if path == "/api/dvr":                         # record: now, a programme, a slot, a series; cancel; stop a series
            if u.get("visitor") or u.get("kids") or u.get("guest") or self.network() == "internet":
                return self.error(403, "Recording is for the household, from home.")
            try:
                if data.get("now"):
                    return self.json({"ok": True, "recording": dvr.record_now(str(data["now"]), u)})
                if data.get("programme"):
                    p = data["programme"]
                    return self.json({"ok": True, "recording": dvr.record_programme(str(p.get("channel") or ""), int(p.get("start") or 0), u)})
                if data.get("slot"):
                    p = data["slot"]
                    return self.json({"ok": True, "recording": dvr.record(str(p.get("channel") or ""), int(p.get("start") or 0),
                                                                           int(p.get("stop") or 0), str(p.get("title") or "")[:200] or None, u)})
                if data.get("series"):
                    p = data["series"]
                    return self.json({"ok": True, "rule": dvr.add_rule(str(p.get("title") or ""), p.get("channel") or None,
                                                                       bool(p.get("new_only")), int(p.get("keep") or 0), u)})
                if data.get("cancel"):
                    return self.json({"ok": True, "recording": dvr.cancel(int(data["cancel"]))})
                if data.get("stop_series"):
                    dvr.remove_rule(int(data["stop_series"]))
                    return self.json({"ok": True})
            except (ValueError, TypeError) as exc:
                return self.error(400, str(exc))
            return self.error(400, "Say what to record.")
        if path == "/api/admin/tuners":                # tuners at home, and the guide's sources
            try:
                if data.get("find"):
                    tuners.find()
                if data.get("add"):
                    tuners.add(str(data["add"]))
                if isinstance(data.get("switch"), dict):
                    tuners.switch(str(data["switch"].get("id") or ""), bool(data["switch"].get("on")))
                if data.get("remove"):
                    tuners.remove(str(data["remove"]))
                if data.get("guide_add"):
                    where = str(data["guide_add"]).strip()
                    key = "url" if where.startswith(("http://", "https://")) else "path"
                    if key == "path" and not os.path.isfile(os.path.expanduser(where)):
                        raise ValueError("No file at that path on this computer.")
                    config.update({"guide_sources": [s for s in guide.sources() if (s.get("url") or s.get("path")) != where] + [{key: where}]})
                if "tuner_guide" in data:
                    config.update({"tuner_guide": bool(data["tuner_guide"])})
                if data.get("guide_remove"):
                    config.update({"guide_sources": [s for s in guide.sources() if (s.get("url") or s.get("path")) != data["guide_remove"]]})
            except (ValueError, OSError) as exc:
                return self.error(400, str(exc))
            live.refresh(force=True, download=False)    # the tuners asked now (they're at home); no list fetched here
            threading.Thread(target=guide.refresh, kwargs={"force": True}, daemon=True).start()
            return self.json({"ok": True, "tuners": tuners.status(), "guide": guide.status()})
        if path == "/api/admin/adult-sites":              # a site's top lists, on or off (off until someone says so)
            if not self.adult_only(u):
                return self.error(404, "Not found.")
            try:
                toplists.set_on(str(data.get("site") or ""), bool(data.get("on")))
            except ValueError as exc:
                return self.error(400, str(exc))
            return self.json({"ok": True, "sites": toplists.summary()})
        if path == "/api/admin/live":
            try:
                if data.get("add"):
                    live.add_playlist(data["add"].get("name") or "", data["add"].get("url") or "", bool(data["add"].get("adult")))
                    store.log("live", "%s added an adult channel list" % u["name"] if data["add"].get("adult") else   # (no names of those)
                              "%s added the channel list \"%s\"" % (u["name"], data["add"].get("name") or data["add"].get("url")))
                if data.get("remove"):
                    live.remove_playlist(data["remove"])
                    store.log("live", "%s removed a channel list" % u["name"])
                if isinstance(data.get("public"), dict):
                    live.set_public(str(data["public"].get("url") or ""), bool(data["public"].get("on")))
                    store.log("live", "%s %s a channel list for visitors" % (u["name"], "shared" if data["public"].get("on") else "stopped sharing"))
                    return self.json({"ok": True})
                if isinstance(data.get("adult"), dict):     # a list marked Adult (or not): its channels move at once
                    if not u.get("adult"):
                        return self.error(403, "Only an admin who can see Adult marks a list Adult.")
                    live.set_adult(str(data["adult"].get("url") or ""), bool(data["adult"].get("on")))
                    store.log("live", "%s marked a channel list %s" % (u["name"], "Adult" if data["adult"].get("on") else "not Adult"))
                if isinstance(data.get("switch"), dict):    # a list on or off, for everyone, without losing it
                    live.set_on(str(data["switch"].get("url") or ""), bool(data["switch"].get("on")))
                    store.log("live", "%s switched a channel list %s" % (u["name"], "on" if data["switch"].get("on") else "off"))
            except ValueError as exc:
                return self.error(400, str(exc))
            # This request never waits on a list's own server: the channels are put together from the lists as saved
            # (a list removed or switched is gone or back at once), and anything to fetch is fetched behind it.
            count = live.refresh(download=False)
            if data.get("add"):                         # (most lists are here in a second or two: that long, no longer)
                live.refresh_soon(only=str(data["add"].get("url") or ""))
                until = time.time() + live.ADD_WAIT
                while live.reading() and time.time() < until:
                    time.sleep(0.05)
                count = live.count()
            elif data.get("refresh"):
                live.refresh_soon(force=True)
            if data.get("check"):                       # "Look at the channels now"
                live.wanted()
                live._check_wake.set()
            return self.json({"ok": True, "channels": count, "health": live.health(), "reading": live.reading()})
        if path == "/api/admin/history":              # read a source (the dry run), map people, import, or forget it
            try:
                if data.get("read"):
                    r = data["read"]
                    history.start_read(str(r.get("source") or ""), path=r.get("path"), url=r.get("url"),
                                       secret=r.get("secret"), pairs=r.get("map") or "")
                elif data.get("import"):
                    history.run_import(data.get("people") or {}, data.get("map"))
                elif data.get("forget"):
                    history.forget()
                else:
                    history.replan(data.get("people") or {}, data.get("map"))
            except history.Problem as exc:
                return self.error(400, str(exc))
            return self.json(history.status(adult_ok=bool(u.get("adult"))))
        if path == "/api/admin/backup":
            try:
                made = backup.make("requested by %s" % u["name"])
            except Exception as exc:
                return self.error(500, "The backup failed: %s" % exc)
            return self.json({"ok": True, "file": os.path.basename(made)})
        if path == "/api/admin/scan":
            LIBRARY.scan("requested by %s" % u["name"])
            return self.json({"ok": True, "library": LIBRARY.counts()})
        if path == "/api/admin/disc":                  # save the disc in a drive, stop a save, look a CD's names up
            if config.demo_on():
                return self.error(403, "The demo has no disc drive.")
            try:
                if data.get("action") == "save":
                    return self.json({"ok": True, "job": disc.save(str(data.get("drive") or ""), data, u["name"])})
                if data.get("action") == "stop":
                    return self.json({"ok": disc.cancel(str(data.get("job") or ""))})
                if data.get("action") == "names":
                    return self.json(disc.names(str(data.get("drive") or "")))
                if data.get("action") == "play":          # watch it in Sofa's player
                    n = data.get("title")
                    return self.json(disc.play(str(data.get("drive") or ""), int(n) if str(n or "").isdigit() else None, u["name"]))
                if data.get("action") == "record":        # Record from a capture device (a DVD player's picture and sound)
                    from . import capture
                    return self.json(capture.start(str(data.get("device") or ""), data.get("name"), data.get("year"), data.get("minutes"), u["name"]))
                if data.get("action") == "record_stop":
                    from . import capture
                    return self.json({"ok": capture.stop()})
                if data.get("action") == "free":          # the free copy found for the disc, from the Internet Archive
                    from . import freecopy
                    return self.json(freecopy.download(str(data.get("name") or ""), data.get("year") or None, u["name"]))
                if data.get("action") == "add_source":    # Save from a folder or disc image
                    return self.json(disc.add_source(data.get("path")))
                if data.get("action") == "remove_source":
                    return self.json(disc.remove_source(str(data.get("drive") or "")))
                if data.get("action") == "play_external":  # Play in VLC: on the Sofa computer's own screen, so only from there
                    if self.network() != "local":
                        return self.error(403, "Play in VLC opens VLC on the Sofa computer's own screen: press it there.")
                    return self.json(disc.play_external(str(data.get("drive") or "")))
                if data.get("action") == "play_stop":
                    return self.json({"ok": disc.play_stop(str(data.get("session") or "")[:20] or "-")})
            except ValueError as exc:
                return self.error(400, str(exc))
            return self.error(400, "Save, stop, names or play.")
        if path == "/api/admin/inbox":
            filed = organizer.process_inbox()
            return self.json({"ok": True, "filed": filed})
        if path == "/api/admin/users":
            problem = auth.validate_new(data.get("name"), data.get("password"))
            if problem:
                return self.error(400, problem)
            try:
                user = auth.create_user(data["name"], data["password"], admin=bool(data.get("admin")))
            except Exception:
                return self.error(409, "Someone already has that name.")
            if data.get("adult"):
                auth.set_adult(user["id"], True)
            store.log("account", "%s added %s \"%s\"" % (u["name"], "admin" if data.get("admin") else "viewer", user["name"]))
            return self.json({"ok": True})
        if path == "/api/admin/ahead":                  # a whole show made ahead for TVs that can't play it, or no more
            show = str(data.get("show") or "")
            if not LIBRARY.find(show):
                return self.error(404, "That show isn't in the library.")
            if data.get("on") is False:
                return self.json({"ok": True, "removed": ahead.stop_show(show, LIBRARY)})
            return self.json({"ok": True, "queued": ahead.want_show(show, u["name"], LIBRARY)})
        if path == "/api/admin/convert":
            if data.get("all"):
                n = optimize.enqueue(optimize.candidates(LIBRARY), "requested by %s" % u["name"])
                return self.json({"ok": True, "queued": n})
            if data.get("items"):
                items = [i for i in (LIBRARY.item(x) for x in data["items"]) if i]
                return self.json({"ok": True, "queued": optimize.enqueue(items, "requested by %s" % u["name"])})
            if data.get("retry"):
                optimize.retry(optimize.path_of(data["retry"]))
            if data.get("cancel"):
                optimize.cancel(optimize.path_of(data["cancel"]))
            if data.get("clear"):
                optimize.clear_finished()
            if data.get("redo_damaged"):
                optimize.damaged_redo()
            return self.json({"ok": True})
        if path == "/api/admin/downloads":
            try:
                if data.get("install_ytdlp"):
                    fetch.start_install()
                    return self.json({"ok": True, "installing": True})
                if data.get("add"):
                    add = data["add"]
                    if add.get("adult") and not u.get("adult"):   # (Adult on for them, and said 18 or older: user.adult)
                        return self.error(403, "Switch the Adult section on for yourself first (Server, People), and say you're 18 or older.")
                    many = add.get("playlist")
                    many = int(many) if isinstance(many, int) and not isinstance(many, bool) else bool(many)
                    urls = [x.strip() for x in str(add.get("url") or "").splitlines() if x.strip()][:50] or [""]
                    queued, problems = 0, []
                    for one in urls:                    # (several links at once: one a line)
                        try:
                            fetch.add(one, bool(add.get("adult")), many)
                            queued += 1
                        except ValueError as exc:
                            problems.append(str(exc))
                    if not queued:
                        raise ValueError(problems[0])
                    if problems:
                        return self.json({"ok": True, "note": "Saving %d. %d skipped: %s" % (queued, len(problems), problems[0])})
                    if len(urls) > 1 and fetch.tool():
                        return self.json({"ok": True, "note": "Saving %d videos, one at a time." % queued})
                    if not fetch.tool():
                        return self.json({"ok": True, "note": "Queued. Install yt-dlp below so Sofa can start downloading."})
            except ValueError as exc:
                return self.error(400, str(exc))
            except Exception as exc:
                return self.error(502, "Couldn't install yt-dlp: %s" % str(exc)[:150])
            if data.get("retry"):
                fetch.retry(data["retry"])
            if data.get("cancel"):
                fetch.cancel(data["cancel"])
            if data.get("clear"):
                fetch.clear_finished()
            return self.json({"ok": True})
        if path == "/api/admin/update":
            if data.get("install"):
                if updater.in_container():
                    return self.error(409, updater.container_note())
                if not updater.start_update():
                    return self.error(409, "An update is already running.")
                store.log("update", "%s started an update" % u["name"])
                return self.json({"ok": True, "status": updater.status()})
            return self.json(updater.check(force=True))
        if path == "/api/admin/match":
            entry = LIBRARY.find(data.get("id") or "")
            if not entry or (entry.get("adult") and not u.get("adult")):
                return self.error(404, "That isn't in the library any more.")
            if data.get("clear"):
                choice = None
            elif data.get("none"):
                choice = {"none": True}
            elif data.get("pick"):
                src, sid = data["pick"].get("source"), data["pick"].get("id")
                if src not in ("tvmaze", "tmdb", "itunes", "tpdb") or not str(sid).replace("-", "").isalnum():
                    return self.error(400, "Pick one of the results.")
                choice = {src: sid}
            elif (data.get("title") or "").strip():
                choice = {"title": data["title"].strip()[:120]}
                if str(data.get("year") or "").isdigit():
                    choice["year"] = int(data["year"])
            else:
                return self.error(400, "Pick a result, or type a title.")
            metadata.set_override(entry["id"], choice)
            folder = LIBRARY.dirs.get(entry["id"])
            if folder and not data.get("keep_art"):
                for kind in ("poster", "backdrop"):
                    old = LIBRARY.find_art(folder, kind)
                    if old:
                        os.replace(old, os.path.splitext(old)[0] + ".before-fix" + os.path.splitext(old)[1])
            if entry.get("adult"):
                store.log_private("settings", "%s fixed the details of a private video" % u["name"])
            else:
                store.log("settings", "%s fixed the details for \"%s\"" % (u["name"], entry.get("name") or entry.get("title")))
            threading.Thread(target=LIBRARY.scan, args=("details fixed",), daemon=True).start()
            return self.json({"ok": True})
        m = re.match(r"^/api/admin/users/(\d+)/kids$", path)
        if m:
            target = store.q1("SELECT name, admin FROM users WHERE id = ?", int(m.group(1)))
            if target and target["admin"] and data.get("on"):
                return self.error(400, "An admin's profile can't be a Kids profile.")
            auth.set_kids(int(m.group(1)), bool(data.get("on")))
            store.log("account", "%s made \"%s\" %s" % (u["name"], target["name"] if target else "?",
                                                         "a Kids profile" if data.get("on") else "an ordinary profile"))
            return self.json({"ok": True})
        if path == "/api/admin/kids":                # allow or block one show or movie for Kids profiles
            entry = LIBRARY.find(str(data.get("id") or ""))
            if not entry or entry.get("adult"):
                return self.error(404, "That isn't in the library any more.")
            allow = data.get("allow")
            kids.choose(entry["id"], None if allow is None else bool(allow))
            return self.json({"ok": True})
        m = re.match(r"^/api/admin/users/(\d+)/(approve|decline)$", path)
        if m:                                        # someone who asked for an account: yes (maybe as Kids), or no
            uid = int(m.group(1))
            row = auth.approve(uid, kids=bool(data.get("kids"))) if m.group(2) == "approve" else auth.decline(uid)
            if not row:
                return self.error(404, "That request isn't waiting any more.")
            store.log("account", "%s %s \"%s\"%s" % (u["name"], "let in" if m.group(2) == "approve" else "turned down", row["name"],
                                                     " as a Kids profile" if m.group(2) == "approve" and data.get("kids") else ""))
            return self.json({"ok": True})
        m = re.match(r"^/api/admin/users/(\d+)/adult$", path)
        if m:
            auth.set_adult(int(m.group(1)), bool(data.get("on")))
            target = store.q1("SELECT name FROM users WHERE id = ?", int(m.group(1)))
            store.log("account", "%s %s the Adult section for \"%s\"" % (
                u["name"], "opened" if data.get("on") else "closed", target["name"] if target else "?"))
            return self.json({"ok": True})
        m = re.match(r"^/api/admin/users/(\d+)/(password|delete)$", path)
        if m:
            uid = int(m.group(1))
            target = store.q1("SELECT id, name, admin FROM users WHERE id = ?", uid)
            if not target:
                return self.error(404, "No such account.")
            if m.group(2) == "password":
                if len(data.get("password") or "") < 8:
                    return self.error(400, "Use a password of at least 8 characters.")
                auth.set_password(uid, data["password"])
                store.log("account", "%s changed the password for \"%s\"" % (u["name"], target["name"]))
                return self.json({"ok": True})
            if uid == u["id"]:
                return self.error(400, "You can't remove your own account.")
            if target["admin"] and store.q1("SELECT COUNT(*) AS n FROM users WHERE admin = 1")["n"] <= 1:
                return self.error(400, "Keep at least one admin.")
            auth.delete_user(uid)
            store.log("account", "%s removed \"%s\"" % (u["name"], target["name"]))
            return self.json({"ok": True})
        if path == "/api/admin/settings":
            allowed = {k: data[k] for k in ("name", "dlna", "tvmaze", "tmdb_api_key", "theporndb_api_key", "max_transcodes",
                                            "guest_access", "auto_convert", "keep_originals", "tidy_library",
                                            "free_movie_lookup", "theme", "detect_intros", "trickplay", "previews",
                                            "ytdlp_cookies", "gentle", "quiet_hours", "offline", "no_logs", "keep_awake",
                                            "signups", "archive_channels", "retro_eras", "live_headers",
                                            "live_check", "hardware_encoding", "dvr_pad_before", "dvr_pad_after", "disc_lookup") if k in data}
            if "gentle" in allowed and allowed["gentle"] not in (True, False, "auto"):
                allowed.pop("gentle")
            if "quiet_hours" in allowed and not re.match(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$", str(allowed["quiet_hours"])):
                return self.error(400, "Quiet hours look like 01:00-07:00.")
            if "ytdlp_cookies" in allowed and allowed["ytdlp_cookies"] not in fetch.BROWSERS + ("file", ""):
                allowed.pop("ytdlp_cookies")
            if "name" in allowed:
                allowed["name"] = str(allowed["name"]).strip()[:40] or "Sofa"
            for k in ("dlna", "tvmaze", "guest_access", "auto_convert", "keep_originals", "tidy_library", "free_movie_lookup",
                      "detect_intros", "trickplay", "previews", "offline", "no_logs", "keep_awake", "signups",
                      "archive_channels", "retro_eras", "live_headers", "live_check", "hardware_encoding", "disc_lookup"):
                if k in allowed:
                    allowed[k] = bool(allowed[k])
            for k in ("tmdb_api_key", "theporndb_api_key"):
                if k in allowed:
                    allowed[k] = re.sub(r"[^\w.\-|]", "", str(allowed[k]))[:400]
            if "max_transcodes" in allowed:
                allowed["max_transcodes"] = max(1, min(8, int(allowed["max_transcodes"] or 1)))
            for k, most in (("dvr_pad_before", 15), ("dvr_pad_after", 30)):   # (recording's extra minutes)
                if k in allowed:
                    allowed[k] = max(0, min(most, int(allowed[k] or 0)))
            if "theme" in allowed and allowed["theme"] not in THEMES:
                allowed.pop("theme")
            if any(k in allowed for k in ("tmdb_api_key", "theporndb_api_key", "free_movie_lookup")):
                metadata.forget("movie2-")
                metadata.forget("adult-")
                threading.Thread(target=LIBRARY.scan, args=("lookup settings changed",), daemon=True).start()
            if allowed.get("auto_convert"):
                threading.Thread(target=optimize.auto_enqueue, args=(LIBRARY,), daemon=True).start()
            if allowed.get("offline") is False and net.offline_mode():
                threading.Thread(target=LIBRARY.scan, args=("back online",), daemon=True).start()   # look up what was missed
            config.update(allowed)
            if "keep_awake" in allowed:
                awake.apply()
            store.log("settings", "%s changed settings: %s" % (u["name"], ", ".join(sorted(allowed))))
            return self.json({"ok": True, "settings": public_settings()})
        if path == "/api/admin/duplicates":          # keep the best copy, the others to Deleted
            slow.forget("duplicates-%s" % LIBRARY.generated, "deleted")     # (the copies are in Deleted now)
            keys = None if data.get("all") else [str(k) for k in data.get("keys") or []]
            n, freed = housekeeping.drop_duplicates(LIBRARY, keys)
            if n:
                threading.Thread(target=LIBRARY.scan, args=("duplicates removed",), daemon=True).start()
            return self.json({"ok": True, "copies": n, "freed": freed})
        if path == "/api/admin/internet":             # HTTPS, the domain, the router, DuckDNS
            changes = {}
            if data.get("https") in ("off", "letsencrypt", "files", "self"):
                changes["https"] = data["https"]
            if "domain" in data:
                domain = str(data["domain"] or "").strip().lower().rstrip(".")
                if domain and not re.match(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$", domain):
                    return self.error(400, "That doesn't look like a domain (like sofa.example.com or yourname.duckdns.org).")
                changes["domain"] = domain
            for k in ("acme_email", "cert_file", "key_file", "duckdns_token"):
                if k in data:
                    changes[k] = str(data[k] or "").strip()[:300]
            if "https_port" in data:
                changes["https_port"] = max(1, min(65535, int(data["https_port"] or 8443)))
            if data.get("remote") in ("home", "public"):
                https_on = changes.get("https", config.get("https")) != "off"
                if data["remote"] == "public" and not (https_on or config.get("trust_proxy")):
                    return self.error(400, "Switch HTTPS on first: Sofa never answers the internet without it.")
                changes["remote"] = data["remote"]
            if "upnp" in data:
                changes["upnp"] = bool(data["upnp"])
            if changes:
                config.update(changes)
                store.log("settings", "%s changed internet settings: %s" % (u["name"], ", ".join(sorted(changes))))
            if "duckdns_token" in changes or "domain" in changes:
                threading.Thread(target=ddns.update, daemon=True).start()
            if data.get("open_ports") or changes.get("upnp"):
                threading.Thread(target=upnp.open_ports, daemon=True).start()
            if data.get("get_certificate"):
                threading.Thread(target=tls.obtain, daemon=True).start()
            if data.get("check_outside"):               # asks the Sofa Box service (sofa/outside.py)
                threading.Thread(target=outside.check, daemon=True).start()
            return self.json(internet_status())
        if path == "/api/admin/privacy":
            if data.get("wipe"):                  # erase every log, here and in the backups
                store.wipe_logs()
                cleaned = backup.scrub_logs()
                if not store.no_logs():
                    store.log("settings", "%s wiped all logs" % u["name"])
                return self.json({"ok": True, "backups": cleaned})
            return self.error(400, "Nothing to do.")
        self.error(404, "Unknown request.")

    def visible_item(self, item_id, user):
        """A library item this person may play (adult items only for people allowed to see them)."""
        item = LIBRARY.item(item_id)
        if not item or (item.get("adult") and not (user or {}).get("adult")):
            return None
        if (user or {}).get("kids") and item.get("kind") in ("episode", "movie", "extra") \
                and not kids.allowed(LIBRARY.find(item.get("show_id") or item["id"])):   # music is fine
            return None
        if (user or {}).get("visitor") and not sharing.item_shared(item, LIBRARY):
            return None
        return item

    # ------------------------------------------------------------ watching together (sofa/together.py)

    TOGETHER_KINDS = ("episode", "movie", "extra", "musicvideo")

    def together_may_see(self, user, item_id):
        """A title a room may play for this profile: one it may watch, and never from the Adult section (a room shows its
        title to whoever has the code, and on the TV of whoever joins)."""
        item = self.visible_item(item_id, user)
        return bool(item) and item.get("kind") in self.TOGETHER_KINDS and not item.get("adult")

    def together_profile(self, u):
        """Rooms are for this Sofa's profiles: never a Visitor (the share link), nor a guest (the guest QR code)."""
        if u.get("guest") or u.get("visitor"):
            self.error(403, "Watching together is for this Sofa's profiles. Sign in to one first.")
            return False
        return True

    def together_away(self):
        """The address a room's link works at from away, when this Sofa answers the internet (over HTTPS only)."""
        domain = (config.get("domain") or "").strip()
        return "https://%s" % domain if domain and tls.trusted() and config.get("remote") == "public" else None

    def together_get(self, path, qs, u):
        if path == "/api/together/clock":           # this server's clock, for a screen to line itself up with
            return self.json({"now": together.clock()})
        if not self.together_profile(u):
            return
        m = re.match(r"^/api/together/([A-Za-z]{1,12})(/wait)?$", path)
        if not m:
            return self.error(404, "Not found")
        arg = lambda k: (qs.get(k) or [""])[0]      # noqa: E731
        try:
            if m.group(2):                          # a screen in the room, waiting for news
                since = int(arg("since")) if re.match(r"^-?\d{1,9}$", arg("since")) else -1
                return self.json(together.wait(u, arg("tab"), m.group(1), since))
            item_id, host = together.peek(u, m.group(1))
            if not self.together_may_see(u, item_id):  # (and not what it is)
                return self.error(403, "That room is playing something this profile can't watch.")
            return self.json({"code": together.normal_code(m.group(1)), "item": item_id, "host": host})
        except together.Refused as exc:
            return self.error(exc.status, exc.message)

    def together_post(self, path, data, u):
        if not self.together_profile(u):
            return
        tab, device = str(data.get("tab") or "")[:40], str(data.get("device") or "")[:40]
        if not re.match(r"^[\w-]{4,40}$", tab):
            return self.error(400, "Couldn't tell which screen this is.")
        try:
            if path == "/api/together":             # a room, from the player: this screen is its host
                item_id = str(data.get("item") or "")
                if not self.together_may_see(u, item_id):
                    return self.error(404, "That video isn't in the library any more.")
                room = together.start(u, tab, device, item_id, number(data.get("t")) or 0, bool(data.get("paused")),
                                      data.get("rate") or 1)
                store.log("playback", "%s started a room to watch together" % u["name"])
                return self.json(dict(room, away=self.together_away()))
            m = re.match(r"^/api/together/([A-Za-z]{1,12})/(join|steer|leave)$", path)
            if not m:
                return self.error(404, "Not found")
            code, what = m.group(1), m.group(2)
            if what == "join":
                item_id, _ = together.peek(u, code)
                if not self.together_may_see(u, item_id):
                    return self.error(403, "That room is playing something this profile can't watch.")
                return self.json(dict(together.join(u, tab, device, code), away=self.together_away()))
            if what == "leave":
                together.leave(u, tab, code, end=bool(data.get("end")))
                return self.json({"ok": True})
            t = data.get("t")
            if t is not None and number(t) is None:
                return self.error(400, "That isn't a place in the video.")
            return self.json(together.steer(u, tab, code, str(data.get("act") or ""), t=None if t is None else number(t),
                                            rate=data.get("rate"), item=data.get("item"), everyone=data.get("everyone"),
                                            may_see=self.together_may_see))
        except together.Refused as exc:
            return self.error(exc.status, exc.message)

    def network_label(self):
        return {"local": "this computer", "lan": "the home network", "tailnet": "Tailscale",
                "internet": "the internet"}[self.network()]


THEMES = ("street", "midnight", "cinema", "ocean", "forest", "grape", "oled")


def number(v):
    """A count of seconds from a client: a finite number of zero or more (empty: 0), or None."""
    try:
        f = float(v or 0)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f >= 0 else None


def download_name(item, ext):
    """A tidy file name for a video saved to a device: "Heat (1995).mp4", "The Sopranos S01E01 Pilot.mkv"."""
    if item["kind"] == "episode":
        show = LIBRARY.find(item.get("show_id")) or {}
        name = "%s S%02dE%02d%s" % (show.get("name") or item.get("show_name") or "", item["s"], item["e"],
                                    " " + item["title"] if item.get("title") else "")
    else:
        entry = LIBRARY.find(item["id"]) or {}
        title = entry.get("title") or item.get("title") or os.path.splitext(os.path.basename(item["path"]))[0]
        name = "%s (%s)" % (title, entry["year"]) if entry.get("year") else title
    return re.sub(r'[\x00-\x1f/\\:*?"<>|]+', " ", name).strip()[:150] + ext


def sofa_box_archive():
    """deploy/sofa-box and Sofa's fonts as sofa-box/… in a .tar.gz: what the box's installer copies."""
    import io
    import tarfile
    buf = io.BytesIO()
    box = os.path.join(config.APP_DIR, "deploy", "sofa-box")
    fonts = os.path.join(config.APP_DIR, "client", "vendor", "fonts")
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(box, arcname="sofa-box", filter=lambda t: None if "__pycache__" in t.name or t.name.endswith("README.md") else t)
        if os.path.isdir(fonts):
            tar.add(fonts, arcname="sofa-box/fonts")
        for part in ("sofa.py", "sofa", "client", "LICENSE"):      # Sofa itself, for the box's "This box"
            full = os.path.join(config.APP_DIR, part)
            if os.path.exists(full):
                tar.add(full, arcname="sofa-box/sofa-server/" + part, filter=lambda t: None if "__pycache__" in t.name else t)
    return buf.getvalue()


def roku_package():
    """The Roku channel (roku/ next to Sofa) as the zip a Roku's developer page takes."""
    folder = os.path.join(config.APP_DIR, "roku")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(folder, "manifest"), "manifest")
        for part in ("source", "components", "images"):
            for root, _dirs, files in os.walk(os.path.join(folder, part)):
                for name in sorted(files):
                    full = os.path.join(root, name)
                    z.write(full, os.path.relpath(full, folder).replace(os.sep, "/"))
    return out.getvalue()


def internet_status():
    """Everything the Internet panel shows."""
    up = upnp.status()
    public_ip = up.get("external_ip")
    return {"https": tls.status(), "upnp": dict(up, on=bool(config.get("upnp"))), "duckdns": ddns.status(),
            "remote": config.get("remote"), "port": config.get("port"), "lan": dlna.lan_addresses(),
            "acme_email": config.get("acme_email") or "", "cert_file": config.get("cert_file") or "",
            "key_file": config.get("key_file") or "", "duckdns_token": "set" if config.get("duckdns_token") else "",
            "public_ip": public_ip, "points_here": ddns.points_here(public_ip), "trust_proxy": bool(config.get("trust_proxy")),
            "outside": outside.status(), "dns_check": ddns.active() and config.get("acme_challenge") != "http"}


def public_settings():
    s = config.all_settings()
    for k in ("tmdb_api_key", "theporndb_api_key", "duckdns_token"):
        s[k] = "set" if s.get(k) else ""
    return s


_status_lock = threading.Lock()
_status = {"at": 0.0, "value": None, "changes": 0}
STATUS_WAIT = 5                 # seconds a Server page waits for another's status before it takes the last one


def admin_status():
    """What the Server page shows. Everyone asking at the same moment shares one answer, and the parts
    that read whole folders or run programs come from `slow` (worked out in the background)."""
    # One works it out and the rest wait for that answer, but not for ever: if a part of it is stuck, the page gets the
    # last answer (or works out its own) instead of one more waiting request for each time the page asks.
    if not _status_lock.acquire(timeout=STATUS_WAIT):     # ("stale": the page says it's showing the last status)
        return dict(_status["value"], stale=True) if _status["value"] is not None else _admin_status()
    try:
        if _status["value"] is not None and time.time() - _status["at"] < 1.5:
            return _status["value"]
        changes = _status["changes"]
        value = _admin_status()
        # (one worked out while a change was being made may be from before it: it's given out, but not kept)
        _status.update(at=time.time() if changes == _status["changes"] else 0.0, value=value)
        return value
    finally:
        _status_lock.release()


def status_changed():
    """Something on the Server page was changed: the status kept for the next few asks is out of date. Without this,
    a switch turned off showed on again for a moment, and pressing it again turned it on instead of off."""
    _status["changes"] += 1
    _status["at"] = 0.0


def _disc_status():
    """Save this disc's part of the Server page; a drive that misbehaves never takes the page with it."""
    if config.demo_on():
        return {"drives": [], "jobs": []}
    try:
        return disc.status()
    except Exception as exc:
        store.log("error", "Looking at the disc drive: %s" % exc)
        return {"drives": [], "jobs": []}


def _disk():
    if "shows" in places.away():
        return None                  # (the disk its empty mount point is on isn't the library's)
    du = shutil.disk_usage(config.path("shows"))
    return {"free": du.free, "total": du.total}


def _admin_status():
    lan = slow.cached("lan", 30, dlna.lan_addresses, default=[])
    missing = LIBRARY.missing_details()
    return {
        "server": {"name": config.get("name"), "version": __version__, "started": int(STARTED),
                   "host": platform.node(), "python": platform.python_version(),
                   "ffmpeg": slow.cached("ffmpeg", 600, media.ffmpeg_version),
                   "port": config.get("port"), "lan": lan, "tailscale": slow.cached("tailscale", 30, dlna.tailscale_addresses, default=[]),
                   "remote": config.get("remote"), "dlna": config.get("dlna")},
        "library": dict(LIBRARY.counts(), generated=LIBRARY.generated, scanning=LIBRARY.scanning,
                        scan_seconds=LIBRARY.last_scan_seconds, disk=slow.cached("disk", 30, _disk), away=places.last_status(),
                        missing=len(missing), missing_adult=sum(1 for m in missing if m.get("adult")),
                        folders={k: config.path(k).replace(os.path.expanduser("~"), "~", 1)
                                 for k in ("shows", "movies", "music", "musicvideos", "adult", "inbox", "review",
                                           "originals")},
                        deleted=slow.cached("deleted", 120, organizer.deleted_summary,
                                            default={"folder": organizer.deleted_root(), "files": 0, "bytes": 0}),
                        previews=slow.cached("previews", 60, lambda: previews.status(LIBRARY),
                                             default={"made": 0, "wanted": 0, "on": bool(config.get("previews"))}),
                        deleted_folder=organizer.deleted_root().replace(os.path.expanduser("~"), "~", 1),
                        cache=slow.cached("cache", 600, housekeeping.usage, default={"parts": {}, "bytes": 0})),
        "internet_problem": net.last_error.get("message") if time.time() - net.last_error.get("at", 0) < 86400 else None,
        "privacy": {"no_logs": store.no_logs(), "offline": net.offline_mode(), "online": net.online(),
                    "problems_unlogged": store.problems_unlogged[0]},
        "machine": machine.status(),
        "convert": optimize.status(),
        "ahead": ahead.status(),
        "update": updater.status(),
        "encoder": media.encoder_label(),
        "streams": media.active_streams(),
        "apps": apps.status(),
        "awake": awake.status(),
        "inbox": slow.cached("inbox", 10, organizer.pending, default=[]),
        "disc": _disc_status(),
        "review": store.recent_activity(20, kinds={"review"}),
        "activity": store.recent_activity(150),
        "users": auth.list_users(),
        "settings": public_settings(),
        "backups": [{k: b[k] for k in ("name", "size", "made")} for b in backup.listing()[:5]],
        "guest": {"enabled": config.get("guest_access"),
                  "links": ["http://%s:%d/guest" % (ip, config.get("port")) for ip in lan]},
        "backup_folder": backup.folder().replace(os.path.expanduser("~"), "~", 1),
    }


class Server(ThreadingHTTPServer):
    """One thread per connection, with limits: so many at once in all and from one address (more get "busy, try again"
    at once instead of a thread each), and a connection that sends nothing for a while is closed (Handler.timeout)."""
    daemon_threads = True
    allow_reuse_address = os.name != "nt"          # on Windows it would let a second Sofa answer on the same port
    max_connections = 256
    max_per_address = 48

    def __init__(self, *args, **kwargs):
        self._slots = threading.BoundedSemaphore(self.max_connections)
        self._per, self._per_lock = {}, threading.Lock()
        super().__init__(*args, **kwargs)

    def server_bind(self):
        if os.name == "nt":                         # the port is Sofa's alone, or Sofa says it's taken
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def process_request(self, request, client_address):
        ip = client_address[0] if isinstance(client_address, tuple) else ""
        # a proxy or tunnel Sofa was told about brings everyone's connections from one address (this computer, a
        # container, another machine at home or on the tailnet): only the overall cap there
        cap = self.max_connections if config.get("trust_proxy") and auth.network_of(ip) != "internet" else self.max_per_address
        with self._per_lock:
            busy = self._per.get(ip, 0) >= cap
            if not busy:
                self._per[ip] = self._per.get(ip, 0) + 1
        if busy or not self._slots.acquire(blocking=False):
            if not busy:
                with self._per_lock:
                    self._per[ip] -= 1
            self.refused(ip, cap if busy else self.max_connections, busy)
            try:
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nRetry-After: 5\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def refused(self, ip, cap, one_address):
        """A connection turned away ("busy", 503): said in the log, once a minute at most, with what the waiting
        requests are doing. It used to leave no trace, and a page that got 503s had nothing to show for it."""
        now = time.time()
        with self._per_lock:
            self._refusals = getattr(self, "_refusals", 0) + 1
            if now - getattr(self, "_refused_at", 0.0) < 60:
                return
            self._refused_at, n, self._refusals = now, self._refusals, 0
        print("Busy: turned away %d connection%s (%s). What every request is doing now follows." % (
            n, "" if n == 1 else "s", ("%d are open from %s already" % (cap, ip)) if one_address else ("%d are open in all" % cap)),
            file=sys.stderr, flush=True)
        try:
            print(stacks(), file=sys.stderr, flush=True)
        except Exception:
            pass

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            try:
                store.close()
            except Exception:                       # (a write cut off halfway: its place in the count is given back all the same)
                pass
            self._slots.release()
            ip = client_address[0] if isinstance(client_address, tuple) else ""
            with self._per_lock:
                self._per[ip] = self._per.get(ip, 1) - 1
                if self._per[ip] <= 0:
                    self._per.pop(ip, None)

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError)):
            return                      # the device went away mid-answer (a closed tab, a TV turned off): nothing wrong here
        super().handle_error(request, client_address)


def stacks(most=40):
    """Where each of Sofa's threads is, in its own code (file names and lines, nothing of anyone's): for the log when
    Sofa is too busy to answer, and for `kill -USR1`. The same place many times is said once, with how many."""
    import traceback
    names = {t.ident: t.name for t in threading.enumerate()}
    seen = {}
    for ident, frame in sys._current_frames().items():
        if ident == threading.get_ident():
            continue
        where = " < ".join("%s:%d %s" % (os.path.basename(f.filename), f.lineno, f.name)
                           for f in reversed(traceback.extract_stack(frame)[-6:]))
        seen.setdefault(where, []).append(names.get(ident, "?"))
    rows = sorted(seen.items(), key=lambda kv: -len(kv[1]))[:most]
    return "\n".join("  %d x %s  [%s]" % (len(who), where, who[0]) for where, who in rows)


_slim = {}
_slim_lock = threading.Lock()


def slim_library(u):
    """The library as the web app needs it: no empty fields, no file details for non-admins, episodes
    without their show's name and id (the app knows which show they're in). Made once per library read."""
    visitor = bool(u.get("visitor"))
    key = (LIBRARY.generated, bool(u.get("adult")), bool(u.get("admin")), bool(u.get("kids")), kids.version[0],
           (sharing.version(), config.demo_on(), bool(config.get("demo_serve_files"))) if visitor else None)
    with _slim_lock:
        if key in _slim:
            return dict(_slim[key])
    admin = bool(u.get("admin"))

    def clean(d, drop=()):
        return {k: v for k, v in d.items() if not (v is None or v is False or (isinstance(v, (str, list)) and not v))
                and k not in drop and (admin or k != "file")}

    def show(s):
        return dict(clean(s, ("seasons", "extras")),
                    seasons=[dict(clean(se, ("episodes",)), n=se["n"], episodes=[clean(e, ("show_id", "show_name", "ext", "size", "adult"))
                                                                                  for e in se["episodes"]]) for se in s["seasons"]],
                    extras=[clean(x, ("show_id", "show_name", "ext", "size", "adult")) for x in s["extras"]])
    lib = LIBRARY.public(adult=u.get("adult") and not visitor)
    picked = kids.choices()
    shows, movies = lib["shows"], lib["movies"]
    if visitor:                                    # the share link: only what the admin shares
        chosen = sharing.shared_ids()
        shows = [s for s in shows if sharing.entry_shared(s, chosen)]
        movies = [m for m in movies if sharing.entry_shared(m, chosen)]
        if config.demo_on():                       # the public demo: the episodes with rights that play as they are
            shows = [dict(s, extras=[], seasons=[se for se in (dict(se, episodes=[e for e in se["episodes"] if demo.item_ok(e)])
                                                               for se in s["seasons"]) if se["episodes"]]) for s in shows]
        recorded = dvr.recorded_paths()
        if recorded:                               # recordings off the household's own tuner: never a Visitor's
            def mine(i):
                item = LIBRARY.item(i["id"]) or {}
                return os.path.abspath(item.get("path") or "") in recorded
            movies = [m for m in movies if not mine(m)]
            shows = [s for s in (dict(s, seasons=[dict(se, episodes=[e for e in se["episodes"] if not mine(e)]) for se in s["seasons"]])
                                 for s in shows) if any(se["episodes"] for se in s["seasons"])]
            shows = [dict(s, seasons=[se for se in s["seasons"] if se["episodes"]]) for s in shows]
    if u.get("kids"):                              # a Kids profile: family titles only
        shows = [s for s in shows if kids.allowed(s, picked)]
        movies = [m for m in movies if kids.allowed(m, picked)]
    out = {"generated": lib["generated"], "shows": [show(s) for s in shows],
           "movies": [clean(m, ("ext", "size")) for m in movies]}
    if admin:                                      # what Kids profiles see, for the "For kids" button
        out["for_kids"] = [x["id"] for x in shows + movies if kids.allowed(x, picked)]
        out["kids_choices"] = picked
    if "adult" in lib:
        out["adult"] = dict(lib["adult"], shows=[show(s) for s in lib["adult"]["shows"]],
                            movies=[clean(m, ("ext",)) for m in lib["adult"]["movies"]])    # (their size: the Adult page sorts and lists by it)
    with _slim_lock:
        for k in [k for k in _slim if k[0] != LIBRARY.generated or (visitor and k[5] not in (None, key[5]))]:
            del _slim[k]
        _slim[key] = out
    return dict(out)


_visitor_art = {"key": None, "paths": frozenset()}


def visitor_art():
    """Every picture of the shared titles (a Visitor may fetch only these)."""
    key = (LIBRARY.generated, sharing.version())
    if _visitor_art["key"] != key:
        lib, found = slim_library({"visitor": True}), set()

        def walk(x):
            if isinstance(x, dict):
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
            elif isinstance(x, str) and x.startswith("/art/"):
                found.add(x.split("?")[0])
        walk(lib)
        _visitor_art.update(key=key, paths=frozenset(found))
    return _visitor_art["paths"]


def share_links():
    """The share link as people outside and inside the home can open it."""
    t, port, out = sharing.token(), config.get("port"), []
    domain = (config.get("domain") or "").strip()
    if domain:
        out.append({"where": "internet", "url": "%s://%s/s/%s" % ("https" if tls.trusted() else "http", domain, t)})
    out += [{"where": "home", "url": "http://%s:%d/s/%s" % (ip, port, t)} for ip in slow.cached("lan", 30, dlna.lan_addresses, default=[])]
    return out


def sharing_status():
    chosen = sharing.shared_ids()
    lib = LIBRARY.public()
    titles = [{"id": x["id"], "kind": "show" if "seasons" in x else "movie", "title": x.get("name") or x.get("title"),
               "year": x.get("year"), "poster": x.get("poster")}
              for x in lib["shows"] + lib["movies"] if x["id"] in chosen and not x.get("adult")]
    return {"on": sharing.on(), "all": bool(config.get("share_all")), "live": bool(config.get("share_live")),
            "games": bool(config.get("share_games")), "cinema": bool(config.get("share_cinema")),
            "contact": config.get("share_contact") or "", "open": bool(config.get("public_open")), "title": config.get("share_title") or "", "name": config.get("name"),
            "links": share_links() if sharing.on() else [], "path": "/s/" + sharing.token() if sharing.on() else None, "titles": titles,
            "count": len(lib["shows"]) + len(lib["movies"]) if config.get("share_all") else len(titles),
            "remote": config.get("remote"), "domain": (config.get("domain") or "").strip(), "https": tls.trusted()}


def serve():
    try:
        httpd = Server(("0.0.0.0", config.get("port")), Handler)
    except OSError as exc:
        print("Can't answer on port %d (%s). Is another copy of Sofa, or another program, using it?"
              % (config.get("port"), exc), flush=True)
        raise
    try:                                    # `kill -USR1 <sofa>`: what every thread is doing, into the log
        import signal
        signal.signal(signal.SIGUSR1, lambda *_a: print("Asked what Sofa is doing:\n" + stacks(), file=sys.stderr, flush=True))
    except (AttributeError, ValueError, OSError):       # (Windows has no such signal; not the main thread in a test)
        pass
    try:
        httpd.serve_forever()
    finally:
        dlna.notify("ssdp:byebye")
