#!/bin/sh
# speed.sh PROGRAM FOLDER: each workload of benchmarks/oberon reaches its least speed.
# The minimum is a third or less of the lowest that was measured on a busy computer, see benchmarks/README.md. It is there to
# notice when something takes many times as long as before, not to notice a few percent. CPU time is measured, not the time by
# the clock, so that waiting for other programs does not count.
set -u
export LC_ALL=C

# Set `spent` to the CPU time of all programs that this shell started, in milliseconds. The second line of `times` is
# "0m1.234s 0m0.005s". Not in $( ), because that is another shell, which started nothing.
measure() {
  times >"$1/times"
  spent=$(sed -n 2p "$1/times" | tr 'ms' '  ' | awk '{ printf "%d\n", 1000 * (60 * $1 + $2 + 60 * $3 + $4) }')
}

while read -r workload rounds least; do
  measure "$2"; before=$spent
  said=$("$1" "$workload" "$rounds") || { echo "FAIL $workload did not finish: $said"; exit 1; }
  measure "$2"; took=$((spent - before))
  [ $took -gt 0 ] || { echo "FAIL $workload: no CPU time was measured"; exit 1; }
  speed=$((${said% bytes} * rounds / took / 1000))
  echo "$workload: $speed MB for each second of CPU time, $took ms in all; at least $least"
  [ $speed -ge "$least" ] || { echo "FAIL $workload is too slow"; exit 1; }
done <<X
scan 60 4
scan-det 50 4
encode 80 8
tree 20 1
lookup 20 1
serialize 15 1
X
echo 'speed: every workload is fast enough'
