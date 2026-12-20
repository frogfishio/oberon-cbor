"""Case inventory for the differential runner. Every case is (id, policy, bytes).
Expected results come from tests/oracle/cbor_oracle.py, never from the
implementation. Generated cases record their seed in the id."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "oracle"))
import cbor_oracle as o  # noqa: E402

SEED = 20261218


def h(x):
    return bytes.fromhex(x.replace(" ", ""))


def appendix(rfc=None):
    for i, (diag, b) in enumerate(o.appendix_a(rfc)):
        for pol in ("full", "bounded", "det"):
            yield f"A{i:02}-{pol}", pol, b
    for label, items in o.appendix_f(rfc).items():
        tag = "".join(w[0] for w in label.split() if w[0].isalpha())[:8]
        for i, b in enumerate(items):
            for pol in ("full", "bounded"):
                yield f"F-{tag}{i:02}-{pol}", pol, b


def acceptance():
    """TODO.md acceptance list."""
    rows = [("17", "bounded"), ("1818", "bounded"), ("190100", "bounded"), ("20", "bounded"),
            ("3863", "bounded"), ("8201820203", "bounded"), ("1bffffffffffffffff", "bounded"),
            ("3bffffffffffffffff", "bounded"), ("1817", "strict"), ("1817", "bounded"),
            ("61ff", "bounded"), ("ff", "bounded")]
    for i, (x, pol) in enumerate(rows):
        yield f"T{i:02}-{pol}", pol, h(x)


def widths():
    vals = [0, 1, 23, 24, 255, 256, 65535, 65536, 2**32 - 1, 2**32, 2**63 - 1, 2**63, 2**64 - 1]
    for major in (0, 1, 6):
        for v in vals:
            b = o.head(major, v) + (b"\x00" if major == 6 else b"")
            yield f"W{major}-{v}", "strict", b
            # every longer (non-minimal) width
            for ai, w in ((24, 1), (25, 2), (26, 4), (27, 8)):
                if v < 1 << (8 * w) and len(o.head(major, v)) != 1 + w:
                    nb = bytes([major << 5 | ai]) + v.to_bytes(w, "big") + (b"\x00" if major == 6 else b"")
                    for pol in ("strict", "bounded"):
                        yield f"W{major}-{v}-w{w}-{pol}", pol, nb
    for n in (0, 23, 24, 255, 256):
        yield f"WS{n}", "strict", o.encode(b"\x00" * n)
        yield f"WT{n}", "strict", o.encode("x" * n)
        yield f"WA{n}", "strict", o.encode([0] * n)


def limits():
    def nest(n, opener):
        return bytes([opener]) * n + b"\x00"
    for d in (3, 4, 5):
        yield f"L-arr{d}", "bounded,depth=4", nest(d, 0x81)
        yield f"L-tag{d}", "bounded,depth=4", nest(d, 0xC1)
        yield f"L-map{d}", "bounded,depth=4", b"\xa1\x00" * d + b"\x00"
    yield "L-indefstr-depth", "full,depth=1", h("815f4100ff")
    for n in (4, 5, 6):
        yield f"L-items{n}", "bounded,items=5", o.encode(list(range(n - 1)))
    yield "L-items-map", "bounded,items=5", h("a3000000000000")
    yield "L-items-map2", "bounded,items=5", h("a2000000 00")
    for n in (3, 4, 5):
        yield f"L-payload{n}", "bounded,payload=4", o.encode(b"\x01" * n)
        yield f"L-tpayload{n}", "bounded,payload=4", o.encode("y" * n)
    for n in (7, 8, 9):
        yield f"L-root{n}", "bounded,root=8", o.encode(list(range(n - 1)))
    yield "L-root-declared", "bounded,root=8", h("4a0102")
    yield "L-root-seq", "seq,root=2", h("820000820000")
    yield "L-huge-array", "full", h("9bffffffffffffffff")
    yield "L-huge-map", "full", h("bbffffffffffffffff")
    yield "L-map-half", "bounded,items=7", h("a3")
    yield "L-map-half2", "bounded,items=8", h("a4")
    yield "L-huge-bytes", "full", h("5bffffffffffffffff01")
    yield "L-huge-text", "full", h("7b7fffffffffffffff01")
    # Residiuum: 4096-byte certificate and a one-byte excess under the limit
    yield "R-cert4096", "strict,payload=4096,root=4099", o.encode(b"\xc5" * 4096)
    yield "R-cert4097", "strict,payload=4096,root=4100", o.encode(b"\xc5" * 4097)
    yield "R-root4099", "strict,payload=4096,root=4098", o.encode(b"\xc5" * 4096)


def text():
    bad = ["c080", "eda080", "f4908080", "c3", "e282", "ff", "80", "f8888080 80", "fe"]
    good = ["c3bc", "e6b0b4", "f0908591", "00", "efbbbf", "f48fbfbf"]
    for i, x in enumerate(bad):
        b = h(x)
        yield f"U-bad{i}", "bounded", o.head(3, len(b)) + b
    for i, x in enumerate(good):
        b = h(x)
        yield f"U-good{i}", "bounded", o.head(3, len(b)) + b
    yield "U-chunk-split", "full", h("7f61c361bcff")
    yield "U-chunks-ok", "full", h("7f62c3bc61 41ff")


def deterministic():
    det = {"a": 1, "b": 2, 10: 3, -1: 4, 24: 5, "aa": 6, b"\x00": 7}
    good = o.encode(det, det=True)
    lf = o.encode(det, det=True, lf=True)
    yield "D-sorted", "det", good
    yield "D-sorted-lf", "detlf", lf
    yield "D-lf-under-det", "det", lf
    yield "D-det-under-lf", "detlf", good
    yield "D-dup", "det", h("a2 6161 01 6161 02")
    yield "D-order", "det", h("a2 6162 01 6161 02")
    yield "D-nested-key-ok", "det", h("a2 a1 01 02 00 a1 01 03 00")
    yield "D-nested-key-dup", "det", h("a2 a1 01 02 00 a1 01 02 00")
    yield "D-inner-order", "det", h("a1 a2 02 00 01 00 00")
    yield "D-value-map", "det", h("a2 01 a2 01 00 02 00 02 a1 00 00")
    yield "D-value-map-bad", "det", h("a2 01 a2 02 00 01 00 02 00")
    yield "D-array-key", "det", h("a2 820102 00 820103 00")
    yield "D-key-budget", "det,keys=4", h("a1 6461626364 00")
    yield "D-key-budget-ok", "det,keys=5", h("a1 6461626364 00")
    yield "D-key-budget-nested", "det,keys=4", h("a1 a1 63616263 00 00")
    yield "D-indef", "det", h("9fff")
    yield "D-nonmin", "det", h("1817")
    for i, x in enumerate(["fa3f800000", "fb3ff0000000000000", "fa7fc00000", "fa7fc00001",
                           "fb7ff8000000000000", "fb7ff8000000000001", "f97e01", "fa00000001",
                           "fb3e70000000000000", "fb3fb999999999999a", "fa33800000", "fb3810000000000000",
                           "f90001", "fa38800000"]):
        yield f"D-float{i}", "det", h(x)


def misc():
    yield "M-trailing", "bounded", h("0000")
    yield "M-trailing-map", "bounded", h("a0ff")
    yield "M-seq", "seq", h("000102")
    yield "M-seq-trunc", "seq", h("0082")
    yield "M-empty", "bounded", b""
    yield "M-empty-seq", "seq", b""
    yield "M-tagdepth", "full,depth=3", h("c1c1c100")
    yield "M-tagdepth4", "full,depth=3", h("c1c1c1c100")
    yield "M-undef-bounded", "bounded", h("f7")
    yield "M-simple-bounded", "bounded", h("f0")
    yield "M-simple-f820", "full", h("f820")
    yield "M-break-tag", "full", h("c1ff")
    yield "M-break-chunks", "full", h("5f40ff")
    yield "M-indef-bounded", "bounded", h("9fff")
    yield "M-indefstr-bounded", "bounded", h("5fff")


def random_values(rng, depth=0):
    kind = rng.randrange(9 if depth < 4 else 6)
    if kind == 0:
        return rng.choice([0, 1, 23, 24, 255, 256, 65535, 65536, 2**32, 2**64 - 1, rng.randrange(2**64)])
    if kind == 1:
        return -1 - rng.choice([0, 23, 24, 255, 65536, rng.randrange(2**64)])
    if kind == 2:
        return bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 5, 24, 30])))
    if kind == 3:
        return "".join(rng.choice("aZ0ü水𐅑\x00") for _ in range(rng.choice([0, 1, 4, 13])))
    if kind == 4:
        return rng.choice([True, False, None])
    if kind == 5:
        return o.Float(o.double_bits(rng.choice([0.0, -0.0, 1.5, 1e300, 0.1, 65504.0, 5.960464477539063e-8,
                                                 float("inf"), 100000.0])))
    if kind == 6:
        return [random_values(rng, depth + 1) for _ in range(rng.randrange(5))]
    if kind == 7:
        return {rng.choice([rng.randrange(100), "k" + str(rng.randrange(100))]): random_values(rng, depth + 1)
                for _ in range(rng.randrange(5))}
    return o.Tag(rng.choice([0, 1, 2, 24, 55799, 2**40]), random_values(rng, depth + 1))


def generated(count=400):
    rng = random.Random(SEED)
    for i in range(count):
        v = random_values(rng)
        b = o.encode(v, det=True)
        pol = rng.choice(["full", "det", "bounded", "strict"])
        yield f"G{i:03}-s{SEED}-{pol}", pol, b
        if b and rng.random() < 0.7:
            m = bytearray(b)
            for _ in range(rng.randrange(1, 3)):
                m[rng.randrange(len(m))] = rng.randrange(256)
            yield f"G{i:03}m-s{SEED}-full", "full", bytes(m)


def bignums():
    # RFC 8949 3.4.3 preferred bignums under Strict; found by the C cross-check
    rows = ["c240", "c34101", "c24100", "c2480100000000000000", "c34800ffffffffffffff",
            "c2490100000000000000", "c249000100000000000000", "c349010000000000000000",
            "c25f4101ff", "81c24100", "a1c2410001", "c2c34101", "d8184100", "c26161",
            "c2490100000000", "c249"]
    for h in rows:
        for spec in ("strict", "det", "full", "bounded"):
            yield f"N-{h}-{spec}", spec, bytes.fromhex(h)


# Indefinite-length regressions (handoff 2, item 1). Each row states the
# RFC 8949 outcome by hand (status and offset); indefinite_self_check()
# compares the oracle with these before the suite runs, so the oracle is
# checked too. Layout, truncations and splits come from the oracle.
INDEFINITE = [
    # empty indefinite items
    ("9fff", "."), ("bfff", "."), ("5fff", "."), ("7fff", "."),
    # one member, nested, mixed
    ("9f01ff", "."), ("bf0102ff", "."), ("5f4101ff", "."), ("7f6161ff", "."),
    ("5f40ff", "."), ("7f60ff", "."), ("5f4040ff", "."),
    ("9f9fffff", "."), ("9f9f9fffffff", "."), ("9fbfffff", "."), ("bf019fffff", "."),
    ("bf9fff01ff", "."), ("bf5fff7fffff", "."), ("9f5fff7fffff", "."),
    ("9f80a09fffff", "."), ("8 29fff9fff".replace(" ", ""), "."), ("a19fff9fff", "."),
    ("c29fff", "."), ("d8189f01ff", "."), ("9fc0c1ff", "!Malformed@3"),
    ("bf61610161629f0203ffff", "."), ("9f018202039f04ffff", "."),
    # misplaced breaks
    ("ff", "!Malformed@0"), ("81ff", "!Malformed@1"), ("a1ff", "!Malformed@1"),
    ("a101ff", "!Malformed@2"), ("bf01ffff", "!Malformed@2"), ("9fffff", "!Trailing@2"),
    ("c0ff", "!Malformed@1"), ("5f41ffff", "."), ("5f41ff", "!Truncated@3"), ("5fff ff".replace(" ", ""), "!Trailing@2"),
    ("82ff01", "!Malformed@1"), ("9f81ffff", "!Malformed@2"),
    # incomplete pairs and wrong chunks
    ("bf01ff", "!Malformed@2"), ("bf010203ff", "!Malformed@4"), ("bf9fffff", "!Malformed@3"),
    ("5f01ff", "!Malformed@1"), ("7f4161ff", "!Malformed@1"), ("5f5fffff", "!Malformed@1"),
    ("7f7fffff", "!Malformed@1"), ("5f6161ff", "!Malformed@1"),
    # unterminated
    ("9f", "!Truncated@1"), ("bf", "!Truncated@1"), ("5f", "!Truncated@1"), ("7f", "!Truncated@1"),
    ("9f9fff", "!Truncated@3"), ("bf01", "!Truncated@2"), ("bf0102", "!Truncated@3"),
    ("5f4101", "!Truncated@3"),
]


def indefinite_self_check():
    import cbor_oracle as o
    bad = []
    for hx, want in INDEFINITE:
        got = o.trace(bytes.fromhex(hx), "full").split()[-1]
        if got != want:
            bad.append((hx, want, got))
    return bad


def indefinite():
    for hx, _ in INDEFINITE:
        for spec in ("full", "seq", "det", "bounded"):
            yield f"I-{hx}-{spec}", spec, bytes.fromhex(hx)


def all_cases(rfc=None):
    for gen in (appendix(rfc), acceptance(), widths(), limits(), text(), deterministic(), misc(), bignums(),
                indefinite(), generated()):
        yield from gen
