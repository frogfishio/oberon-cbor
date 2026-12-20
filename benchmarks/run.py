"""Benchmark driver: run one or more bench binaries (same output format:
"workload rep ns checksum") on one corpus, verify every checksum against
expectations derived from the corpus formula (not from either
implementation), drop the first repetition as warm-up, and report median,
interquartile range, min and throughput per workload.
Usage: python3 -I benchmarks/run.py --corpus FILE --reps N --out RESULTS.json \
           NAME=BINARY [NAME=BINARY ...]"""
import argparse, json, os, statistics, subprocess, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--corpus", required=True); ap.add_argument("--reps", type=int, default=31)
ap.add_argument("--out", required=True); ap.add_argument("runners", nargs="+")
a = ap.parse_args()
size = os.path.getsize(a.corpus)
R = 4000
items = 1 + R * 16                      # root array + 16 items per record
lookup = sum(range(R)) + sum((4, 6, 6)[i % 3] for i in range(R))
expect = {"bytes": size, "scan": items, "scan-det": items, "validate": 1, "encode": 1,
          "tree": None, "tree-copy": 1, "lookup": lookup, "serialize": 1, "free": 1}
tree_expect = {"oberon": items}         # node count; C reports success (1)

def quart(xs):
    q = statistics.quantiles(xs, n=4)
    return q[0], q[2]

res = dict(corpus=a.corpus, bytes=size, reps=a.reps, warmup_dropped=1,
           loadavg_before=open("/proc/loadavg").read().split()[:3], date=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           runners={})
bad = 0
for spec in a.runners:
    name, binary = spec.split("=", 1)
    p = subprocess.run([binary, a.corpus, str(a.reps)], capture_output=True, text=True)
    rows = {}; heap = None
    for line in p.stdout.splitlines():
        if line.startswith("heap "):
            heap = line; continue
        w, rep, ns, ck = line.split()
        want = expect.get(w)
        if w == "tree": want = tree_expect.get(name, 1)
        if want is not None and int(ck) != want:
            bad += 1; print(f"CHECKSUM {name} {w} rep {rep}: {ck} != {want}", file=sys.stderr)
        if w != "bytes" and int(rep) > 0:
            rows.setdefault(w, []).append(int(ns))
    out = {}
    for w, xs in rows.items():
        med = statistics.median(xs); q1, q3 = quart(xs)
        out[w] = dict(median_ns=med, q1_ns=q1, q3_ns=q3, min_ns=min(xs), n=len(xs),
                      mb_per_s=round(size / (med / 1e9) / 1e6, 1))
    res["runners"][name] = dict(binary=binary, exit=p.returncode, heap=heap, workloads=out)
res["loadavg_after"] = open("/proc/loadavg").read().split()[:3]
res["checksum_failures"] = bad
json.dump(res, open(a.out, "w"), indent=1)
names = list(res["runners"])
ws = sorted({w for r in res["runners"].values() for w in r["workloads"]})
print("workload".ljust(10) + "".join(f"{n:>22}" for n in names))
for w in ws:
    cells = []
    for n in names:
        x = res["runners"][n]["workloads"].get(w)
        cells.append(f"{x['median_ns']/1e6:9.3f} ms ±{(x['q3_ns']-x['q1_ns'])/2e6:6.3f}" if x else " " * 22)
    print(w.ljust(10) + "".join(f"{c:>22}" for c in cells))
sys.exit(1 if bad else 0)
