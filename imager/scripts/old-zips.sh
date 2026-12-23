#!/bin/bash
# Says which files to take off the sofa-box-imager release once a new zip is on it.
#
#   gh release view sofa-box-imager --json assets --jq '.assets[].name' | imager/scripts/old-zips.sh EdgeFlash-0.8.2-mac-unsigned.zip
#
# Reads the release's file names, one a line, and prints the ones to delete: all but the new zip and the version just
# before it. That one stays because edgeventure.uk asks GitHub for the list only every 15 minutes: until it asks again
# its button still gives the previous zip, which must not be gone. A version above the new one (a build taken back)
# goes at once, or the site, which offers the highest, would go on giving it. This only prints; the workflow deletes.
set -euo pipefail
NEW="${1:?name the new zip}"
PATTERN='^EdgeFlash-[0-9]+\.[0-9]+\.[0-9]+-mac-unsigned\.zip$'
if ! [[ "$NEW" =~ $PATTERN ]]; then echo "old-zips.sh: not an EdgeFlash zip: $NEW" >&2; exit 2; fi
NAMES="$(cat)"
# In order of version (0.10.0 after 0.9.0), the line before the new zip is the previous version, if there is one.
PREVIOUS="$({ grep -E "$PATTERN" <<<"$NAMES" || true; echo "$NEW"; } | sort -uV | awk -v new="$NEW" '$0 == new { print last } { last = $0 }')"
while IFS= read -r name; do
  if [ -n "$name" ] && [ "$name" != "$NEW" ] && [ "$name" != "$PREVIOUS" ]; then echo "$name"; fi
done <<<"$NAMES"
