#!/bin/sh
# Check the public-client success marker and allocating-heap cleanup.
set -eu
exe=$1 suite=$2 log=$3
"$exe" >"$log" 2>&1 || { cat "$log"; exit 1; }
cat "$log"
grep -Fx "$suite: all checks passed" "$log" >/dev/null
awk 'BEGIN { ok = 0; bad = 0 } { for (i = 1; i <= NF; i++) if ($i ~ /^live_records=/) { if ($i == "live_records=0") ok = 1; else bad = 1 } } END { exit !(ok && !bad) }' "$log"
