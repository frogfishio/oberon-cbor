"""Benchmark corpus: an array of N customer records, deterministically
encoded by the independent oracle (tests/oracle), written to PATH.
Record i: {1: i, 2: "customer-%05d", 3: h'32 bytes (7*j + i) mod 256',
           4: 2^64 - 1 - i, "tags": [i mod 24, 24 + i mod 200, 1000 + i],
           "tier": ["gold", "silver", "bronze"][i mod 3]}
Both encoders (Oberon, C) rebuild these bytes from the same formula; the
encode workload's checksum is equality with this file.
Usage: python3 -I benchmarks/corpus.py PATH [N]"""
import os, sys, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "oracle"))
import cbor_oracle as o

def record(i):
    return {1: i, 2: "customer-%05d" % i, 3: bytes((7 * j + i) % 256 for j in range(32)),
            4: 2 ** 64 - 1 - i, "tags": [i % 24, 24 + i % 200, 1000 + i],
            "tier": ["gold", "silver", "bronze"][i % 3]}

path = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 4000
b = o.encode([record(i) for i in range(n)], det=True)
open(path, "wb").write(b)
print(path, n, len(b), hashlib.sha256(b).hexdigest())
