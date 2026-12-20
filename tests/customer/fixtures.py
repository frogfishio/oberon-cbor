"""Customer fixtures for tests/customer, produced by the independent oracle.

Each record is {1: id, 2: name, 3: certificate, 4: balance, "tier": tier},
encoded deterministically. The certificate is 4096 bytes (or 4097 for the
one-byte excess) of pattern byte(i) = (7*i + seed) mod 256. Synthetic data:
no Residiuum vectors exist, so these are not Residiuum evidence.
The client composes prefix + pattern + suffix; this script prints the hex
of prefix and suffix and the expected exact spans the client checks.
Run: python3 -I tests/customer/fixtures.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "oracle"))
import cbor_oracle as o

def cert(seed, n=4096):
    return bytes((7 * i + seed) % 256 for i in range(n))

def record(ident, name, seed, balance, tier, n=4096, extra=None):
    m = {1: ident, 2: name, 3: cert(seed, n), 4: balance, "tier": tier}
    b = o.encode(m, det=True)
    if extra is not None:          # late failure: a repeated key after the certificate
        b = b[:0] + bytes([b[0] + 1]) + b[1:] + extra
    c = cert(seed, n)
    i = b.index(c)
    return b[:i].hex(), b[i + n:].hex(), len(b)

rows = {
    "A": record(42, "Ada Lovelace", 1, 2**64 - 1, "gold"),
    "B": record(43, "Grace Hopper", 2, 7, "silver"),
    # late failure: duplicate text key "tier" after everything else
    "Late": record(44, "Late Record", 3, 9, "gold", extra=o.encode("tier") + o.encode("lead")),
    # one-byte excess certificate under payload=4096
    "Big": record(45, "Big Record", 4, 9, "gold", n=4097),
}
for k, (pre, suf, n) in rows.items():
    print(k, pre, suf, n)
# expected spans the client checks against oracle bytes
print("SpanBalanceA", o.encode(2**64 - 1).hex())
print("SpanTierB", o.encode("silver").hex())
print("CertHeadA", o.encode(cert(1)) [:3].hex())
