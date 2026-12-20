"""Differential check: run the Oberon trace runner on every case in
tests/cases.py and compare each column with the independent oracle.

  python3 tests/run.py --runner PATH [--report FILE] [--rfc RFC8949.txt]

Exit status 0 only when every case agrees; the report lists the smallest
failing input of each kind in hex. Run without -O (assertions)."""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __debug__:
    raise SystemExit("run without -O")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here / "oracle"))
import cases  # noqa: E402
import cbor_oracle as o  # noqa: E402

SMALL = 256


def expected(pol, data):
    whole = o.trace(data, pol)
    if len(data) > SMALL:
        trunc = "-"
    else:
        tails = [o.trace(data[:k], pol).split()[-1] for k in range(len(data))]
        trunc = ",".join(f"{k}:{'End@-1' if t == '.' else t[1:]}" for k, t in enumerate(tails))
    splits = "-" if len(data) > SMALL else "ok"
    reenc = o.reencode(whole).hex() if whole.endswith(".") else "-"
    atomic = "-" if len(data) > SMALL else "ok"
    return [whole, trunc, splits, reenc, atomic, o.diag(data, pol), o.layout(data, pol)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runner", required=True, type=Path)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--rfc", type=Path)
    ap.add_argument("--negative-control", action="store_true",
                    help="corrupt one expectation on purpose; the run must then fail")
    a = ap.parse_args()
    bad = cases.indefinite_self_check()
    assert not bad, f"hand-written indefinite expectations disagree with the oracle: {bad}"
    allc = list(cases.all_cases(a.rfc))
    ids = [c[0] for c in allc]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    stdin = "".join(f"{pol} {data.hex()}\n" for _, pol, data in allc)
    t0 = time.monotonic()
    proc = subprocess.run([str(a.runner)], input=stdin.encode(), capture_output=True, timeout=1800)
    elapsed = time.monotonic() - t0
    # split on newline only: rendered text may hold U+2028, U+0085 and the like
    lines = proc.stdout.decode("utf-8", "surrogateescape").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    heap = proc.stderr.decode().strip()
    failures = []
    names = ["trace", "truncations", "splits", "reencode", "atomic", "diag", "layout"]
    for i, (cid, pol, data) in enumerate(allc):
        exp = expected(pol, data)
        if a.negative_control and i == 0:
            exp[0] = exp[0] + " corrupted"
        got = lines[i].split("\t") if i < len(lines) else ["<missing>"] * 7
        got += ["<missing>"] * (7 - len(got))
        for col, (e, g) in enumerate(zip(exp, got)):
            if e != g:
                failures.append(dict(id=cid, policy=pol, input=data.hex(), column=names[col],
                                     expected=e[:400], actual=g[:400]))
    counts = dict(cases=len(allc), lines=len(lines), failures=len(failures),
                  exit=proc.returncode, seconds=round(elapsed, 3))
    report = dict(counts=counts, heap=heap,
                  runner_sha256=hashlib.sha256(a.runner.read_bytes()).hexdigest(),
                  cases_sha256=hashlib.sha256(stdin.encode()).hexdigest(),
                  seed=cases.SEED,
                  failures=sorted(failures, key=lambda f: (len(f["input"]), f["id"]))[:200])
    if a.report:
        a.report.write_text(json.dumps(report, indent=1))
    print(json.dumps(counts), heap)
    for f in report["failures"][:15]:
        print(f"FAIL {f['id']} [{f['policy']}] {f['column']} input={f['input'][:80]}\n  expected {f['expected'][:160]}\n  actual   {f['actual'][:160]}")
    ok = not failures and proc.returncode == 0 and len(lines) == len(allc)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
