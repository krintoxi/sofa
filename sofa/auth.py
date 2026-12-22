"""Accounts, sessions, login throttling and network classification."""
import hashlib
import json
import re
import hmac
import ipaddress
import secrets
import threading
import time

from . import config, store

SESSION_COOKIE = "sofa_session"
SESSION_DAYS = 60
GUEST_HOURS = 24
GUEST_NAME = "Guest"
PBKDF2_ROUNDS = 240000

_PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fd00::/8", "fe80::/10")]
_TAILSCALE = [ipaddress.ip_network(n) for n in ("100.64.0.0/10", "fd7a:115c:a1e0::/48")]
_LOOPBACK = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "::1/128")]


def network_of(ip):
    """'local' (this machine), 'lan' (home network), 'tailnet' (Tailscale), or 'internet'."""
    try:
        addr = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return "internet"
    if getattr(addr, "ipv4_mapped", None):
        addr = addr.ipv4_mapped
    if any(addr in n for n in _LOOPBACK):
        return "local"
    if any(addr in n for n in _TAILSCALE):
        return "tailnet"
    if any(addr in n for n in _PRIVATE):
        return "lan"
    return "internet"


def allowed_network(net):
    return net != "internet" or config.get("remote") == "public"


# ---------------------------------------------------------------- passwords

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()
    return "pbkdf2_sha256$%d$%s$%s" % (PBKDF2_ROUNDS, salt, digest)


def check_password(password, stored):
    try:
        _, rounds, salt, digest = stored.split("$")
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(test, digest)
    except (ValueError, TypeError):
        return False


def validate_new(name, password):
    name = (name or "").strip()
    if not name or len(name) > 40:
        return "Enter a name up to 40 characters."
    shortest = 12 if config.get("remote") == "public" else 8      # on the internet, guessing is the attack
    if len(password or "") < shortest:
        return "Use a password of at least %d characters%s." % (shortest, " (Sofa is on the internet)" if shortest > 8 else "")
    return None


# ---------------------------------------------------------------- users

def user_count():
    return store.q1("SELECT COUNT(*) AS n FROM users")["n"]


def create_user(name, password, admin=False):
    store.ex("INSERT INTO users (name, pw, admin, created) VALUES (?,?,?,?)",
             name.strip(), hash_password(password), 1 if admin else 0, int(time.time()))
    return store.q1("SELECT id, name, admin FROM users WHERE name = ?", name.strip())


# ---------------------------------------------------------------- asking for an account

SIGNUPS_PER_HOUR = 3          # from one address
MAX_WAITING = 25              # waiting for an admin at once: no more than this, so nobody can fill the list
_asked = {}
_ask_lock = threading.Lock()


def request_account(name, password, note, ip):
    """Someone asks for an account from the sign-in page (when an admin allows it). It can't sign in until
    an admin approves it. Raises ValueError with the reason to show."""
    problem = validate_new(name, password)
    if problem:
        raise ValueError(problem)
    now = time.time()
    with _ask_lock:
        recent = [t for t in _asked.get(ip, []) if t > now - 3600]
        if len(recent) >= SIGNUPS_PER_HOUR:
            raise ValueError("Several accounts were asked for from here already. Try again in an hour.")
        for old in [a for a, times in _asked.items() if times[-1] <= now - 3600]:         # (their hour is over)
            del _asked[old]
        _asked[ip] = recent + [now]
    if store.q1("SELECT COUNT(*) AS n FROM users WHERE pending = 1")["n"] >= MAX_WAITING:
        raise ValueError("Lots of people are waiting for an account already. Ask whoever runs this Sofa.")
    if store.q1("SELECT 1 FROM users WHERE name = ?", name.strip()):
        raise ValueError("That name is taken. Try another.")
    note = re.sub(r"\s+", " ", str(note or "")).strip()[:200] or None
    store.ex("INSERT INTO users (name, pw, admin, pending, note, created) VALUES (?,?,0,1,?,?)",
             name.strip(), hash_password(password), note, int(now))
    return store.q1("SELECT id, name FROM users WHERE name = ?", name.strip())


def approve(user_id, kids=False):
    row = store.q1("SELECT name FROM users WHERE id = ? AND pending = 1", user_id)
    if row:
        store.ex("UPDATE users SET pending = 0, note = NULL, kids = ? WHERE id = ?", 1 if kids else 0, user_id)
    return row


def decline(user_id):
    row = store.q1("SELECT name FROM users WHERE id = ? AND pending = 1", user_id)
    if row:
        store.ex("DELETE FROM users WHERE id = ? AND pending = 1", user_id)
    return row


def waiting():
    return store.q1("SELECT COUNT(*) AS n FROM users WHERE pending = 1")["n"]


def guest_user():
    """The shared Guest account (created on first use). It has no usable password."""
    row = store.q1("SELECT id, name FROM users WHERE guest = 1")
    if row:
        return row
    name = GUEST_NAME if not store.q1("SELECT id FROM users WHERE name = ?", GUEST_NAME) else "Guest visitor"
    store.ex("INSERT INTO users (name, pw, admin, guest, created) VALUES (?,?,0,1,?)",
             name, "guest$" + secrets.token_hex(16), int(time.time()))
    return store.q1("SELECT id, name FROM users WHERE guest = 1")


def clear_guest():
    row = store.q1("SELECT id FROM users WHERE guest = 1")
    if row:
        for table in ("progress", "live_favorites", "music_likes", "music_plays", "sessions"):
            store.ex("DELETE FROM %s WHERE user_id = ?" % table, row["id"])


def list_users():
    rows = store.q("""SELECT u.id, u.name, u.admin, u.guest, u.adult, u.adult_ok, u.kids, u.created, u.pending, u.note,
                      (SELECT MAX(seen) FROM sessions s WHERE s.user_id = u.id) AS seen
                      FROM users u WHERE u.guest != 2 ORDER BY u.guest, u.name""")
    return [dict(r) for r in rows]


def set_password(user_id, password):
    store.ex("UPDATE users SET pw = ? WHERE id = ?", hash_password(password), user_id)
    store.ex("DELETE FROM sessions WHERE user_id = ?", user_id)


def set_adult(user_id, on):
    """Whether this person may see the Adult section. Guests never can. The switch is an admin's; the person still
    says themselves that they're 18 or older before any of it shows (confirm_age)."""
    store.ex("UPDATE users SET adult = ? WHERE id = ? AND guest = 0 AND kids = 0", 1 if on else 0, user_id)


def confirm_age(user_id):
    """This person says they are 18 or older: once, kept with the day. Only someone whose Adult switch is on is asked.
    True when it was written down now."""
    cur = store.ex("UPDATE users SET adult_ok = ? WHERE id = ? AND adult = 1 AND guest = 0 AND kids = 0 AND adult_ok IS NULL",
                   int(time.time()), user_id)
    return cur.rowcount > 0


def set_kids(user_id, on):
    """A Kids profile sees only family titles, and never the Adult section (switched off with it)."""
    store.ex("UPDATE users SET kids = ? WHERE id = ? AND guest = 0 AND admin = 0", 1 if on else 0, user_id)
    if on:
        store.ex("UPDATE users SET adult = 0 WHERE id = ?", user_id)


def delete_user(user_id):
    store.ex("DELETE FROM users WHERE id = ?", user_id)


# ---------------------------------------------------------------- profiles ("Who's watching?")

AVATARS = 8


def _avatar(row):
    return row["avatar"] if row["avatar"] is not None and row["avatar"] >= 0 else row["id"] % AVATARS


def locked(row):
    """Profiles that can see the Adult section or run the server ask for their PIN (or password) to switch to."""
    return bool(row["admin"] or row["adult"])


def profiles():
    rows = store.q("SELECT id, name, admin, adult, kids, avatar, pin FROM users WHERE guest = 0 AND pending = 0 ORDER BY id")
    return [{"id": r["id"], "name": r["name"], "avatar": _avatar(r), "locked": locked(r), "pin": bool(r["pin"]),
             "kids": bool(r["kids"])} for r in rows]


def check_code(user_id, code):
    """The profile's 4-digit PIN, or its password when it has no PIN."""
    row = store.q1("SELECT pw, pin FROM users WHERE id = ? AND guest = 0 AND pending = 0", user_id)
    if not row:
        return False
    return check_password(str(code or ""), row["pin"] or row["pw"])


def set_profile(user_id, avatar=None, pin=None):
    if avatar is not None:
        store.ex("UPDATE users SET avatar = ? WHERE id = ?", max(0, min(AVATARS - 1, int(avatar))), user_id)
    if pin is not None:
        pin = str(pin).strip()
        if pin and not re.match(r"^\d{4}$", pin):
            raise ValueError("A PIN is 4 digits.")
        store.ex("UPDATE users SET pin = ? WHERE id = ?", hash_password(pin) if pin else None, user_id)


# ---------------------------------------------------------------- sessions

def _token_key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(user_id, ip, agent, label=None):
    """A sign-in. `label`: a name for a paired TV or app ("Paired: Living room"), kept to manage it."""
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    if store.no_logs() or config.demo_on():     # not where anyone signed in from, nor on what (the demo: never)
        ip = agent = None
    agent = label or agent
    store.ex("INSERT INTO sessions (token, user_id, created, seen, ip, agent) VALUES (?,?,?,?,?,?)",
             _token_key(token), user_id, now, now, ip, (agent or "")[:200] or None)
    store.ex("DELETE FROM sessions WHERE seen < ?", now - SESSION_DAYS * 86400)
    return token


def sessions():
    """Everyone's sign-ins, newest use first, for the Server page (an id instead of the secret)."""
    rows = store.q("""SELECT s.token, s.created, s.seen, s.agent, u.name, u.id AS user_id FROM sessions s
                      JOIN users u ON u.id = s.user_id WHERE u.guest = 0 ORDER BY s.seen DESC""")
    return [{"id": r["token"][:16], "user": r["name"], "user_id": r["user_id"], "created": r["created"], "seen": r["seen"],
             "device": r["agent"] or ""} for r in rows]


def session_label(token):
    """The name a paired TV or app was given (kept when it switches profile)."""
    row = store.q1("SELECT agent FROM sessions WHERE token = ?", _token_key(token)) if token else None
    return row["agent"] if row and (row["agent"] or "").startswith("Paired: ") else None


def end_session_by_id(sid):
    if len(sid or "") == 16:
        store.ex("DELETE FROM sessions WHERE substr(token, 1, 16) = ?", sid)


def session_user(token):
    if not token:
        return None
    key = _token_key(token)
    row = store.q1("""SELECT u.id, u.name, u.admin, u.guest, u.adult, u.adult_ok, u.kids, u.avatar, u.pin, u.prefs, s.seen, s.created FROM sessions s
                      JOIN users u ON u.id = s.user_id WHERE s.token = ? AND u.pending = 0""", key)
    if not row or row["seen"] < time.time() - SESSION_DAYS * 86400:
        return None
    if row["guest"] == 1 and row["created"] < time.time() - GUEST_HOURS * 3600:
        return None
    if time.time() - row["seen"] > 300:
        store.ex("UPDATE sessions SET seen = ? WHERE token = ?", int(time.time()), key)
    switch = bool(row["adult"]) and not row["guest"] and not row["kids"]
    return {"id": row["id"], "name": row["name"], "admin": bool(row["admin"]) and not row["guest"], "guest": bool(row["guest"]),
            "visitor": row["guest"] == 2,
            # Adult: an admin's switch for this person, and this person's own word that they're 18 or older.
            # "adult_ask": the switch is on and they haven't been asked yet (nothing adult shows until they are).
            "adult": switch and bool(row["adult_ok"]), "adult_ask": switch and not row["adult_ok"], "kids": bool(row["kids"]),
            "avatar": _avatar(row), "pin": bool(row["pin"]), "prefs": _prefs(row["prefs"])}


def _prefs(text):
    try:
        v = json.loads(text or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


ROW_ID = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
LOOK = {"theme": re.compile(r"^[a-z]{1,20}$"), "accent": re.compile(r"^#[0-9a-fA-F]{6}$"),
        "motion": re.compile(r"^(lively|calm|off)$"), "splash": re.compile(r"^(full|quick|off)$")}


def save_prefs(user_id, changes):
    """A profile's choices that follow it to every screen: {"home": {"order": [...], "hidden": [...]},
    "look": {"theme", "accent", "motion", "splash"}}. Anything else, or not in the right shape, is left out.
    Returns the profile's choices as they are now."""
    row = store.q1("SELECT prefs FROM users WHERE id = ?", user_id)
    prefs = _prefs(row and row["prefs"])
    home = changes.get("home")
    if isinstance(home, dict):
        prefs["home"] = {k: [x for x in home.get(k) or [] if isinstance(x, str) and ROW_ID.match(x)][:40]
                         for k in ("order", "hidden")}
    elif home is None and "home" in changes:
        prefs.pop("home", None)                           # back to how Sofa arranges it
    look = changes.get("look")
    if isinstance(look, dict):
        cur = dict(prefs.get("look") or {})
        for k, v in look.items():
            if k in LOOK and v is None:
                cur.pop(k, None)
            elif k in LOOK and isinstance(v, str) and LOOK[k].match(v):
                cur[k] = v
        prefs["look"] = cur
    store.ex("UPDATE users SET prefs = ? WHERE id = ?", json.dumps(prefs, separators=(",", ":")), user_id)
    return prefs


def end_session(token):
    if token:
        store.ex("DELETE FROM sessions WHERE token = ?", _token_key(token))


# ---------------------------------------------------------------- login throttling
# Wrong passwords and PINs are counted in the database (a restart doesn't forget them), by where they come from and
# by the account or profile tried: 8 from one address in 15 minutes, and 20 at one account from anywhere (a 4-digit
# PIN can't be worked through from many addresses at once).

MAX_FAILURES, MAX_ACCOUNT_FAILURES, WINDOW = 8, 20, 15 * 60


def throttled(ip, account=None):
    since = int(time.time()) - WINDOW
    n = store.q1("SELECT COUNT(*) AS n FROM failures WHERE who = ? AND at > ?", "ip:%s" % ip, since)["n"]
    if n >= MAX_FAILURES:
        return True
    return bool(account) and store.q1("SELECT COUNT(*) AS n FROM failures WHERE who = ? AND at > ?",
                                      "account:%s" % account, since)["n"] >= MAX_ACCOUNT_FAILURES


def record_failure(ip, account=None):
    now = int(time.time())
    store.ex("INSERT INTO failures (who, at) VALUES (?, ?)", "ip:%s" % ip, now)
    if account:
        store.ex("INSERT INTO failures (who, at) VALUES (?, ?)", "account:%s" % account, now)
    store.ex("DELETE FROM failures WHERE at < ?", now - WINDOW)


def account_key(name):
    return (name or "").strip().lower()[:80]


def login(name, password, ip):
    """Returns the user row or None. Always spends the hashing time so names can't be probed. An account
    still waiting for approval comes back with "pending" (only to someone who knows its password)."""
    row = store.q1("SELECT id, name, admin, pw, pending FROM users WHERE name = ? AND guest = 0", (name or "").strip())
    ok = check_password(password or "", row["pw"] if row else hash_password("x"))
    if not row or not ok:
        record_failure(ip, account_key(name))
        store.log("login", "Failed sign-in for \"%s\"" % (name or "")[:40], {"ip": ip})
        return None
    return row
