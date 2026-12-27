#!/bin/sh
# judge.sh PROGRAM FOLDER: the cases are the known ones, the library agrees with the oracle on all of them, and a
# spoiled expectation is noticed.
"$1" cases >"$2/cases" || exit 1
[ "$(shasum -a 256 <"$2/cases")" = "5cc42d166d1a65e0019604a46e80d14bd5d6630e7a754b01e3913b1814512754  -" ] || { echo "other cases"; exit 1; }
"$1" >"$2/compare" 2>"$2/heap"; status=$?
cat "$2/compare" "$2/heap"
[ $status = 0 ] && [ "$(tail -n 1 "$2/compare")" = "1689 cases, 0 failures" ] || exit 1
if grep -E 'live_records=[1-9]' "$2/heap"; then exit 1; fi
"$1" wrong >"$2/wrong" 2>"$2/heap"; status=$?
[ $status = 1 ] && [ "$(tail -n 1 "$2/wrong")" = "1689 cases, 1 failures" ] && grep -F 'FAIL A00-full [full] trace' "$2/wrong" >/dev/null || { echo "the spoiled expectation was not noticed"; exit 1; }
