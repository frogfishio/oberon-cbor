#!/bin/sh
# Delegate the oracle and validate its report, including the planted mismatch.
set -u
oracle=$1 exe=$2 rfc=$3 report=$4 kind=$5
if [ "$kind" = wrong ]; then
  python3 -I -B "$oracle" --runner "$exe" --rfc "$rfc" --report "$report" --negative-control
  rc=$?
  [ "$rc" -eq 1 ] || exit 1
  want=1
else
  python3 -I -B "$oracle" --runner "$exe" --rfc "$rfc" --report "$report"
  rc=$?
  [ "$rc" -eq 0 ] || exit 1
  want=0
fi
grep -F '"cases": 1689' "$report" >/dev/null || exit 1
grep -F '"lines": 1689' "$report" >/dev/null || exit 1
grep -F "\"failures\": $want" "$report" >/dev/null || exit 1
grep -F '"exit": 0' "$report" >/dev/null || exit 1
grep -F '"cases_sha256": "5cc42d166d1a65e0019604a46e80d14bd5d6630e7a754b01e3913b1814512754"' "$report" >/dev/null || exit 1
grep -F 'live_records=0' "$report" >/dev/null || exit 1
if grep -E 'live_records=[1-9]' "$report" >/dev/null; then exit 1; fi
if [ "$kind" = wrong ]; then
  grep -F '"id": "A00-full"' "$report" >/dev/null || exit 1
  grep -F '"column": "trace"' "$report" >/dev/null || exit 1
  grep -E '"expected": ".* corrupted"' "$report" >/dev/null || exit 1
fi
