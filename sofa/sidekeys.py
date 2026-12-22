"""A player that fetches a video's subtitles and seek-bar pictures by itself, without the app's sign-in: the Roku's.
The app sends its sign-in (a header) with the video; Roku's player doesn't say it sends it with the files beside the
video, and other makers of channels found it doesn't. So /api/play gives an app that asks (?keys=1) a key to put in
those addresses (&k=…).

A key opens the subtitles and the seek-bar pictures of one video, nothing else, for half a day, at home. It stands for
the sign-in that asked for it: signed out, or no longer allowed that video, it opens nothing. Kept in memory only, and
only the last few hundred.
"""
import collections
import secrets
import threading
import time

LIFETIME = 12 * 3600
MOST = 500
_lock = threading.Lock()
_keys = collections.OrderedDict()       # key -> (sign-in token, item id, when made), the oldest first


def make(token, item_id):
    with _lock:
        cut = time.time() - LIFETIME
        while _keys and (len(_keys) >= MOST or next(iter(_keys.values()))[2] < cut):
            _keys.popitem(last=False)
        key = secrets.token_urlsafe(18)
        _keys[key] = (token, item_id, time.time())
        return key


def token_for(key, item_id):
    """The sign-in a key stands for, or None (unknown, too old, or another video's)."""
    with _lock:
        token, item, at = _keys.get(key or "") or (None, None, 0)
    return token if token and item == item_id and at >= time.time() - LIFETIME else None
