#!/usr/bin/env python3
"""Give every game page in an Arcade copy the address of the shared scripts it was copied with.

The games load the shared engine as ../low3d.js, ../low2d.js and ../pad.js. On the box those are always the files
beside them, but a web cache (Cloudflare keeps .js for a day) can hand a new page an old engine at the same address.
This adds ?v=<the first 10 hex of the file's sha256> to each such address, so a page and its engine change address
together whichever way the page is reached (the arcade's frame, the games check opening a game straight from its
folder, or a link).

    python3 tools/arcade-stamp.py <play folder>            stamp the pages, say what changed
    python3 tools/arcade-stamp.py <play folder> --check    change nothing; exit 1 if a page names an old version

Run it on the copy that goes to the site, after the games and the engine are copied in. The repository's own pages
stay as they are (the box and its offline copy load them unstamped). Stamping twice changes nothing.
"""
import hashlib
import os
import re
import sys

TAG = re.compile(r'(<script\b[^>]*?\bsrc=")\.\./([a-z0-9-]+)\.js(?:\?v=[^"]*)?(")')


def stamp(play, check=False):
    """Returns (pages looked at, [(page, script, old, new)] for each address that was or would be changed)."""
    sums, changed, pages = {}, [], 0

    def ver(name):
        if name not in sums:
            path = os.path.join(play, name + ".js")
            sums[name] = hashlib.sha256(open(path, "rb").read()).hexdigest()[:10] if os.path.isfile(path) else None
        return sums[name]

    for game in sorted(os.listdir(play)):
        page = os.path.join(play, game, "index.html")
        if not os.path.isfile(page):
            continue
        pages += 1
        with open(page, encoding="utf-8") as f:
            text = f.read()

        def put(m):
            v = ver(m.group(2))
            if v is None:                      # (not a shared script of this copy: left as it is)
                return m.group(0)
            new = m.group(1) + "../" + m.group(2) + ".js?v=" + v + m.group(3)
            if new != m.group(0):
                changed.append((game, m.group(2), m.group(0), new))
            return new

        out = TAG.sub(put, text)
        if out != text and not check:
            with open(page, "w", encoding="utf-8") as f:
                f.write(out)
    return pages, changed


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1 or not os.path.isdir(args[0]):
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    check = "--check" in argv
    pages, changed = stamp(args[0], check)
    for game, name, _, new in changed:
        print(("stale  " if check else "stamped ") + game + ": " + name + ".js -> " + new.split("?v=")[1].rstrip('"'))
    print(str(pages) + " pages, " + str(len(changed)) + (" addresses out of date" if check else " addresses stamped"))
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
