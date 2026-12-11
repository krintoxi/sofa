#!/bin/sh
# Sofa for Roku, checked off a Roku (Node needed; the tools are fetched once, into a folder of their own):
#   1. the BrighterScript compiler and bslint over the channel (bsconfig.json, bslint.json);
#   2. components/Logic.brs's checks (tests/logic_test.brs) in brs-node, a BrightScript engine.
# From anywhere: sh roku/tests/run.sh. What it can't check needs a Roku: see roku/README.md.
set -e
roku=$(cd "$(dirname "$0")/.." && pwd)
tools=${SOFA_ROKU_TOOLS:-"${TMPDIR:-/tmp}/sofa-roku-tools"}
if [ ! -x "$tools/node_modules/.bin/brs-cli" ] || [ ! -x "$tools/node_modules/.bin/bsc" ]; then
    echo "Fetching the Roku tools into $tools"
    npm install --prefix "$tools" --no-audit --no-fund --ignore-scripts \
        brighterscript@0.73.9 @rokucommunity/bslint@0.8.48 brs-node@2.7.3 >/dev/null
fi
cd "$roku"
"$tools/node_modules/.bin/bsc" --project bsconfig.json --plugins "$tools/node_modules/@rokucommunity/bslint"
out=$("$tools/node_modules/.bin/brs-cli" -n tests/logic_test.brs components/Logic.brs 2>&1) || true   # (judged by its PASS line below)
echo "$out" | grep -E "^(PASS|FAIL)" || true
echo "$out" | grep -q "^PASS" || { echo "brs-node didn't finish the checks:"; echo "$out"; exit 1; }
