"""Independent CBOR oracle for oberon-cbor (RFC 8949).

Written from RFC 8949 and docs/CONTRACT.md only. It imports nothing from the
Oberon implementation and never reads its output to form expectations.

* `appendix_a()` / `appendix_f()` extract the RFC's own example tables.
* `trace(data, policy)` gives the event trace and final status that the
  frozen contract (docs/CONTRACT.md) requires for `data` under `policy`.
* `encode(value)` produces preferred (and optionally deterministic) bytes.

Trace tokens (space separated), one per reader event:
  u<dec>  unsigned        n<dec>  negative, raw argument n (value -1-n)
  b<len>:<hex>  byte string (definite, or one chunk)   b_  indefinite start
  t<len>:<hex>  text string                            t_  indefinite start
  a<n> / a_  array        m<pairs> / m_  map           g<tag>  tag
  s<v>  simple value (20 false, 21 true, 22 null, 23 undefined, others)
  f<w>:<hex>  float, w in 2/4/8, raw bits
  x  break
followed by "." (End) or "!<Status>@<stream offset>".
"""
import re
import struct
import os
from pathlib import Path

# RFC 8949 text (Appendix A and F vectors). CBOR_RFC8949 overrides the
# default location, the sibling C repository's copy of the public RFC.
DEFAULT_RFC = Path(os.environ.get("CBOR_RFC8949") or
                   Path(__file__).resolve().parents[3] / ".." / "cbor" / "docs" / "reference" / "rfc8949.txt")

STATUSES = ["End", "NeedMore", "Truncated", "Malformed", "Unsupported", "TooLarge",
            "TooDeep", "TooMany", "InvalidText", "NotMinimal", "OutOfOrder",
            "DuplicateKey", "Trailing"]

# ---------------------------------------------------------------- policies

DEFAULT_LIMITS = dict(depth=32, items=65536, payload=65536, root=1048576, keys=1024)


def policy(spec):
    """'bounded', 'strict', 'full', 'det', 'detlf', 'seq', optionally with
    ',depth=N,items=N,payload=N,root=N,keys=N'."""
    name, *opts = spec.split(",")
    p = dict(DEFAULT_LIMITS)
    base = {
        "bounded": dict(indef=False, floats=False, simples=False, strict=False, det=False, lf=False, seq=False),
        "strict": dict(indef=False, floats=False, simples=False, strict=True, det=False, lf=False, seq=False),
        "full": dict(indef=True, floats=True, simples=True, strict=False, det=False, lf=False, seq=False),
        "det": dict(indef=False, floats=True, simples=True, strict=True, det=True, lf=False, seq=False),
        "detlf": dict(indef=False, floats=True, simples=True, strict=True, det=True, lf=True, seq=False),
        "seq": dict(indef=True, floats=True, simples=True, strict=False, det=False, lf=False, seq=True),
    }[name]
    p.update(base)
    for o in opts:
        k, v = o.split("=")
        assert k in DEFAULT_LIMITS, k
        p[k] = int(v)
    return p


# ---------------------------------------------------------------- floats


def _parts(bits, ebits, fbits):
    sign = bits >> (ebits + fbits)
    exp = (bits >> fbits) & ((1 << ebits) - 1)
    frac = bits & ((1 << fbits) - 1)
    return sign, exp, frac


def fits(bits64, ebits, fbits):
    """Can the binary64 pattern be stored exactly (NaN payload included)
    in a binary format with ebits exponent bits and fbits fraction bits?"""
    sign, exp, frac = _parts(bits64, 11, 52)
    if exp == 2047:  # infinity or NaN: payload's dropped low bits must be zero
        return frac & ((1 << (52 - fbits)) - 1) == 0
    if exp == 0 and frac == 0:
        return True
    if exp == 0:
        m, e = frac, -1074
    else:
        m, e = frac | (1 << 52), exp - 1075
    while m % 2 == 0:
        m //= 2
        e += 1
    p = fbits + 1
    bias = (1 << (ebits - 1)) - 1
    emin, emax = 1 - bias, bias
    top = e + m.bit_length() - 1
    return m.bit_length() <= p and e >= emin - (p - 1) and top <= emax


def widen(bits, width):
    """Raw half/single/double bits -> binary64 bits, exactly (NaN payloads kept)."""
    if width == 8:
        return bits
    ebits, fbits = (5, 10) if width == 2 else (8, 23)
    sign, exp, frac = _parts(bits, ebits, fbits)
    bias = (1 << (ebits - 1)) - 1
    if exp == (1 << ebits) - 1:
        e64, f64 = 2047, frac << (52 - fbits)
    elif exp == 0 and frac == 0:
        e64, f64 = 0, 0
    elif exp == 0:
        # subnormal: value = frac * 2^(1-bias-fbits); normalise
        shift = fbits - frac.bit_length() + 1
        f = (frac << shift) & ((1 << fbits) - 1)
        e64 = 1 - bias - shift + 1023
        f64 = f << (52 - fbits)
    else:
        e64, f64 = exp - bias + 1023, frac << (52 - fbits)
    return (sign << 63) | (e64 << 52) | f64


def preferred_float(bits64):
    """(width, bits) of the shortest exact representation of a binary64 pattern."""
    sign, exp, frac = _parts(bits64, 11, 52)
    for width, ebits, fbits in ((2, 5, 10), (4, 8, 23)):
        if fits(bits64, ebits, fbits):
            return width, narrow(bits64, ebits, fbits)
    return 8, bits64


def narrow(bits64, ebits, fbits):
    sign, exp, frac = _parts(bits64, 11, 52)
    bias = (1 << (ebits - 1)) - 1
    top = (1 << ebits) - 1
    if exp == 2047:
        return (sign << (ebits + fbits)) | (top << fbits) | (frac >> (52 - fbits))
    if exp == 0 and frac == 0:
        return sign << (ebits + fbits)
    m, e = (frac | (1 << 52), exp - 1075) if exp else (frac, -1074)
    # value = m * 2^e; target normal if exponent of leading bit >= 1-bias
    lead = e + m.bit_length() - 1
    if lead >= 1 - bias:
        f = (m << (fbits + 1 - m.bit_length())) if m.bit_length() <= fbits + 1 else m >> (m.bit_length() - fbits - 1)
        return (sign << (ebits + fbits)) | ((lead + bias) << fbits) | (f & ((1 << fbits) - 1))
    # subnormal: value = f * 2^(1-bias-fbits)
    shift = e - (1 - bias - fbits)
    f = m << shift if shift >= 0 else m >> -shift
    return (sign << (ebits + fbits)) | f


# ---------------------------------------------------------------- reader model


class Stop(Exception):
    def __init__(self, status, offset):
        self.status, self.offset = status, offset


def _utf8_ok(b):
    try:
        b.decode("utf-8", errors="strict")
        return True
    except UnicodeDecodeError:
        return False


def _key_cmp(a, b, lf):
    if lf and len(a) != len(b):
        return -1 if len(a) < len(b) else 1
    return (a > b) - (a < b)


class Model:
    """Recursive-descent model of the contract (independent of the Oberon
    reader's iterative state machine)."""

    def __init__(self, data, pol, final=True):
        self.d, self.p, self.final = data, pol, final
        self.pos = 0
        self.tokens = []
        self.items = 0
        self.depth = 0
        self.root_start = 0
        self.keystarts = []  # open deterministic-map keys, outermost first
        # per delivered event: [offset, size, width, depth, closed, complete]
        self.meta = []

    def need(self, n, at):
        if self.pos + n > len(self.d):
            raise Stop("Truncated" if self.final else "NeedMore", at)

    def head(self):
        at = self.pos
        self.need(1, at)
        ib = self.d[self.pos]
        major, ai = ib >> 5, ib & 31
        if 28 <= ai <= 30:
            raise Stop("Malformed", at)
        width = {24: 1, 25: 2, 26: 4, 27: 8}.get(ai, 0)
        return at, major, ai, width

    def arg(self, at, ai, width):
        self.need(1 + width, at)
        if width == 0:
            return ai
        return int.from_bytes(self.d[at + 1:at + 1 + width], "big")

    def count_item(self, at):
        if self.items + 1 > self.p["items"]:
            raise Stop("TooMany", at)
        self.items += 1

    def open_frame(self, at):
        if self.depth + 1 > self.p["depth"]:
            raise Stop("TooDeep", at)

    def minimal(self, at, width, arg):
        if self.p["strict"] and width:
            if (width == 1 and arg < 24) or (width == 2 and arg < 256) or \
               (width == 4 and arg < 65536) or (width == 8 and arg < 2 ** 32):
                raise Stop("NotMinimal", at)

    def string(self, at, major, ai, width, chunk=False, bignum=False):
        n = self.arg(at, ai, width)
        self.minimal(at, width, n)
        # RFC 8949 3.4.3: the preferred serialization of an integer that fits
        # major type 0 or 1 is that type, not a bignum (so at most 8 bytes is
        # not preferred), and a preferred bignum has no leading zero byte.
        if bignum and self.p["strict"] and n <= 8:
            raise Stop("NotMinimal", at)
        self.count_item(at)
        if n > self.p["payload"]:
            raise Stop("TooLarge", at)
        hdr = 1 + width
        if at + hdr + n - self.root_start > self.p["root"]:
            raise Stop("TooLarge", at)
        self.need(hdr + n, at)
        body = self.d[at + hdr:at + hdr + n]
        if bignum and self.p["strict"] and body[0] == 0:
            raise Stop("NotMinimal", at)
        if major == 3 and not _utf8_ok(body):
            raise Stop("InvalidText", at)
        self.emit(at, at + hdr + n, ("b" if major == 2 else "t") + f"{n}:{body.hex()}")

    def item(self, ctx="value"):
        """Parse one data item. ctx: 'value', 'indef' (break allowed),
        'mapkey-indef' (break allowed in key position)."""
        at, major, ai, width = self.head()
        if ai == 31:
            if major in (0, 1, 6):
                raise Stop("Malformed", at)
            if major == 7:
                if ctx in ("indef", "mapkey-indef"):
                    self.emit(at, at + 1, "x")
                    return "break"
                raise Stop("Malformed", at)
            if not self.p["indef"]:
                raise Stop("Unsupported", at)
        if major == 7 and ai < 31:
            v = self.arg(at, ai, width)
            if ai == 24 and v < 32:
                raise Stop("Malformed", at)
            if ai in (25, 26, 27):
                if not self.p["floats"]:
                    raise Stop("Unsupported", at)
                if self.p["det"]:
                    b64 = widen(v, width)
                    if (width >= 4 and fits(b64, 5, 10)) or (width == 8 and fits(b64, 8, 23)):
                        raise Stop("NotMinimal", at)
            elif not self.p["simples"] and v not in (20, 21, 22):
                raise Stop("Unsupported", at)
            self.count_item(at)
            self.emit(at, at + 1 + width, f"f{width}:{v:0{2 * width}x}" if ai in (25, 26, 27) else f"s{v}")
            return None
        if major in (0, 1):
            v = self.arg(at, ai, width)
            self.minimal(at, width, v)
            self.count_item(at)
            self.emit(at, at + 1 + width, ("u" if major == 0 else "n") + str(v))
            return None
        if major in (2, 3):
            if ai == 31:
                self.open_frame(at)
                self.count_item(at)
                self.emit(at, at + 1, "b_" if major == 2 else "t_")
                self.depth += 1
                while True:
                    cat, cmaj, cai, cw = self.head()
                    if cai == 31 and cmaj == 7:
                        self.emit(cat, cat + 1, "x")
                        break
                    if cmaj != major or cai == 31:
                        raise Stop("Malformed", cat)
                    self.string(cat, cmaj, cai, cw, chunk=True)
                self.depth -= 1
                self.meta[-1][4] += 1  # the break closes the string
                return None
            self.string(at, major, ai, width, bignum=(ctx == "bignum" and major == 2))
            return None
        if major == 6:
            v = self.arg(at, ai, width)
            self.minimal(at, width, v)
            self.open_frame(at)
            self.count_item(at)
            self.emit(at, at + 1 + width, f"g{v}")
            self.depth += 1
            if self.item("bignum" if v in (2, 3) else "value") == "break":
                raise AssertionError("unreachable")
            self.depth -= 1
            self.meta[-1][4] += 1  # the content's last event closes the tag
            return None
        # arrays and maps
        indef = ai == 31
        n = 0 if indef else self.arg(at, ai, width)
        if not indef:
            self.minimal(at, width, n)
        self.open_frame(at)
        self.count_item(at)
        left = self.p["items"] - self.items
        if not indef and ((major == 4 and n > left) or (major == 5 and n > left // 2)):
            raise Stop("TooMany", at)
        self.emit(at, at + (1 if indef else 1 + width), ("a" if major == 4 else "m") + ("_" if indef else str(n)))
        self.depth += 1
        if major == 4:
            i = 0
            while indef or i < n:
                if self.item("indef" if indef else "value") == "break":
                    break
                i += 1
        else:
            prev = None
            i = 0
            while indef or i < n:
                kstart = self.pos
                if self.p["det"]:
                    self.keystarts.append(kstart)
                if self.item("mapkey-indef" if indef else "value") == "break":
                    break
                key = self.d[kstart:self.pos]
                if self.p["det"]:
                    self.keystarts.pop()
                    if prev is not None:
                        c = _key_cmp(prev, key, self.p["lf"])
                        if c >= 0:
                            self.tokens.pop()  # the key's last event is not delivered
                            self.meta.pop()
                            raise Stop("DuplicateKey" if c == 0 else "OutOfOrder", kstart)
                    prev = key
                self.item()  # value: a break here is Malformed
                i += 1
        self.depth -= 1
        # the head of an empty definite container, the break of an indefinite
        # one, or the last event of the last member closes it
        self.meta[-1][4] += 1
        return None

    def emit(self, at, newpos, token):
        """Deliver one event ending at newpos (contract steps 13-14)."""
        if newpos - self.root_start > self.p["root"]:
            raise Stop("TooLarge", at)
        if self.keystarts and newpos - self.keystarts[0] > self.p["keys"]:
            raise Stop("TooLarge", self.keystarts[0])
        self.pos = newpos
        self.tokens.append(token)
        width = 0 if token == "x" else {24: 1, 25: 2, 26: 4, 27: 8}.get(self.d[at] & 31, 0)
        self.meta.append([at, newpos - at, width, self.depth, 0, False])

    def run(self):
        try:
            while True:
                if self.pos == len(self.d):
                    if self.p["seq"]:
                        raise Stop("End" if self.final else "NeedMore", self.pos)
                    if self.tokens:  # one complete root already
                        raise Stop("End" if self.final else "NeedMore", self.pos)
                    raise Stop("Truncated" if self.final else "NeedMore", self.pos)
                if self.tokens and not self.p["seq"]:
                    raise Stop("Trailing", self.pos)
                self.root_start = self.pos
                self.items = 0
                self.item()
                self.meta[-1][5] = True
        except Stop as s:
            return self.tokens, s.status, s.offset


def layout(data, pol, final=True):
    """Column 7: per delivered event offset+size:wW:dD:cC[:r], then the
    reader position =OFFSET/DEPTH (docs/CONTRACT.md, reader position)."""
    if isinstance(pol, str):
        pol = policy(pol)
    m = Model(bytes(data), pol, final)
    m.run()
    toks, offset, depth = [], 0, 0
    for at, size, width, d, closed, complete in m.meta:
        toks.append(f"{at}+{size}:w{width}:d{d}:c{closed}" + (":r" if complete else ""))
        major, ai = data[at] >> 5, data[at] & 31
        opens = 1 if major in (4, 5, 6) or (major in (2, 3) and ai == 31) else 0
        offset, depth = at + size, d + opens - closed
    toks.append(f"={offset}/{depth}")
    return " ".join(toks)


def trace(data, pol, final=True):
    if isinstance(pol, str):
        pol = policy(pol)
    tokens, status, offset = Model(bytes(data), pol, final).run()
    tail = "." if status == "End" else f"!{status}@{offset}"
    return " ".join(tokens + [tail])


# ---------------------------------------------------------------- encoder


class Neg:
    """The integer -1 - n for 0 <= n < 2^64."""
    def __init__(self, n):
        self.n = n


class Tag:
    def __init__(self, tag, value):
        self.tag, self.value = tag, value


class Simple:
    def __init__(self, v):
        self.v = v


class Float:
    """A float given by its binary64 bits."""
    def __init__(self, bits64):
        self.bits = bits64


def head(major, arg):
    if arg < 24:
        return bytes([major << 5 | arg])
    for ai, w in ((24, 1), (25, 2), (26, 4), (27, 8)):
        if arg < 1 << (8 * w):
            return bytes([major << 5 | ai]) + arg.to_bytes(w, "big")
    raise ValueError(arg)


def encode(v, det=False, lf=False):
    if v is False:
        return b"\xf4"
    if v is True:
        return b"\xf5"
    if v is None:
        return b"\xf6"
    if isinstance(v, int):
        return head(0, v) if v >= 0 else head(1, -1 - v)
    if isinstance(v, Neg):
        return head(1, v.n)
    if isinstance(v, (bytes, bytearray)):
        return head(2, len(v)) + bytes(v)
    if isinstance(v, str):
        b = v.encode("utf-8")
        return head(3, len(b)) + b
    if isinstance(v, list):
        return head(4, len(v)) + b"".join(encode(x, det, lf) for x in v)
    if isinstance(v, dict):
        pairs = [(encode(k, det, lf), encode(x, det, lf)) for k, x in v.items()]
        if det:
            pairs.sort(key=(lambda kv: (len(kv[0]), kv[0])) if lf else (lambda kv: kv[0]))
        return head(5, len(pairs)) + b"".join(k + x for k, x in pairs)
    if isinstance(v, Tag):
        return head(6, v.tag) + encode(v.value, det, lf)
    if isinstance(v, Simple):
        return bytes([0xE0 | v.v]) if v.v < 24 else bytes([0xF8, v.v])
    if isinstance(v, Float):
        w, bits = preferred_float(v.bits)
        return bytes([0xF9 + {2: 0, 4: 1, 8: 2}[w]]) + bits.to_bytes(w, "big")
    raise TypeError(type(v))


def double_bits(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


# ---------------------------------------------------------------- RFC tables


def _rfc_text(path=None):
    return Path(path or DEFAULT_RFC).read_text(encoding="utf-8")


def appendix_a(path=None):
    """[(diagnostic, bytes)] from RFC 8949 Appendix A, in table order."""
    text = _rfc_text(path)
    start = re.search(r"^Appendix A\.  Examples of Encoded CBOR Data Items$", text, re.M).start()
    body = text[start:re.search(r"^Appendix B\.  Jump Table", text, re.M).start()]
    rows, diag, enc = [], [], []
    for line in body.splitlines():
        m = re.match(r"\s*\|(.*?)\|\s*(.*?)\s*\|\s*$", line)
        if m:
            diag.append(m.group(1).strip())
            enc.append(m.group(2).strip())
        elif re.match(r"\s*\+[-=]+\+", line) and enc:
            d = " ".join(x for x in diag if x)
            h = "".join(enc)
            if h.startswith("0x"):
                rows.append((d, bytes.fromhex(h[2:])))
            diag, enc = [], []
    return rows


def appendix_f(path=None):
    """{label: [bytes]} from RFC 8949 Appendix F.1."""
    text = _rfc_text(path)
    start = re.search(r"^F\.1\.  Examples of CBOR Data Items That Are Not Well-Formed$", text, re.M).start()
    body = text[start:re.search(r"^Appendix G\.", text, re.M).start()]
    flat = " ".join(line.strip() for line in body.splitlines()
                    if line.strip() and not line.startswith(("Bormann", "RFC 8949")))
    groups = {}
    for m in re.finditer(r"([A-Z][A-Za-z0-9 ,\"()-]*?):\s+((?:[0-9a-f]{2}(?:\s|,\s*)?)+)", flat):
        items = [bytes.fromhex(x.replace(" ", "")) for x in m.group(2).split(",") if x.strip()]
        groups[m.group(1).strip()] = items
    return groups


# ---------------------------------------------------------------- re-encoding


def reencode(trace_line):
    """Bytes of a successful trace re-encoded event by event with shortest
    heads, floats at their original width, payloads unchanged."""
    out = bytearray()
    for tok in trace_line.split()[:-1]:
        k, rest = tok[0], tok[1:]
        if k in "un":
            out += head(0 if k == "u" else 1, int(rest))
        elif k in "bt":
            major = 2 if k == "b" else 3
            if rest == "_":
                out.append(major << 5 | 31)
            else:
                n, hx = rest.split(":")
                out += head(major, int(n)) + bytes.fromhex(hx)
        elif k in "am":
            major = 4 if k == "a" else 5
            out += bytes([major << 5 | 31]) if rest == "_" else head(major, int(rest))
        elif k == "g":
            out += head(6, int(rest))
        elif k == "s":
            v = int(rest)
            out += bytes([0xE0 | v]) if v < 24 else bytes([0xF8, v])
        elif k == "f":
            w, hx = rest.split(":")
            out += bytes([{"2": 0xF9, "4": 0xFA, "8": 0xFB}[w]]) + bytes.fromhex(hx)
        elif k == "x":
            out.append(0xFF)
    return bytes(out)


# ---------------------------------------------------------------- diagnostic notation
# RFC 8949 section 8, spelled as docs/CONTRACT.md specifies (the C reference's
# spelling): written from the RFC, independently of src/CBOR/Diag.ob.

def _float_diag(bits64):
    e = (bits64 >> 52) & 0x7FF
    frac = bits64 & ((1 << 52) - 1)
    neg = bits64 >> 63
    if e == 0x7FF:
        return "NaN" if frac else ("-Infinity" if neg else "Infinity")
    x = struct.unpack(">d", bits64.to_bytes(8, "big"))[0]
    if x == 0:
        return "-0.0" if neg else "0.0"
    r = repr(abs(x))                       # shortest round-trip digits
    mant, _, ex = r.partition("e")
    ip, _, fp = mant.partition(".")
    digits = (ip + fp).lstrip("0")
    point = len(ip) + (int(ex) if ex else 0)
    lead = len(ip + fp) - len((ip + fp).lstrip("0"))
    point -= lead
    digits = digits.rstrip("0") or "0"
    x10 = point - 1
    sign = "-" if neg else ""
    if -7 < x10 < 21:
        if x10 >= 0:
            ip = (digits + "0" * 32)[:x10 + 1]
            fp = digits[x10 + 1:] or "0"
            return f"{sign}{ip}.{fp}"
        return f"{sign}0.{'0' * (-x10 - 1)}{digits}"
    return f"{sign}{digits[0]}.{digits[1:] or '0'}e{'+' if x10 >= 0 else '-'}{abs(x10)}"


def _text_diag(b):
    out = []
    for c in b:
        if c in (0x22, 0x5C):
            out.append("\\" + chr(c))
        elif c < 0x20:
            out.append(f"\\u{c:04x}")
        else:
            out.append(None)
    # bytes >= 0x20 are copied as they are (UTF-8 already validated)
    res = bytearray(b'"')
    for c, o_ in zip(b, out):
        res += o_.encode() if o_ else bytes([c])
    res += b'"'
    return bytes(res)


def diag(data, pol):
    """Expected diagnostic column: the notation as UTF-8 bytes decoded with
    surrogateescape, or the trace failure '!Status@offset'."""
    t = trace(data, pol)
    if not t.endswith("."):
        return t.split()[-1]
    d = bytes(data)
    pos = 0

    def head():
        nonlocal pos
        ib = d[pos]; major, ai = ib >> 5, ib & 31
        w = {24: 1, 25: 2, 26: 4, 27: 8}.get(ai, 0)
        arg = ai if w == 0 else int.from_bytes(d[pos + 1:pos + 1 + w], "big")
        pos += 1 + w
        return major, ai, w, arg

    def item():
        nonlocal pos
        major, ai, w, arg = head()
        if major == 0:
            return str(arg).encode()
        if major == 1:
            return b"-" + str(arg + 1).encode()
        if major in (2, 3):
            if ai == 31:
                chunks = []
                while d[pos] != 0xFF:
                    chunks.append(item())
                pos += 1
                if not chunks:
                    return b"''_" if major == 2 else b'""_'
                return b"(_ " + b", ".join(chunks) + b")"
            body = d[pos:pos + arg]; pos += arg
            return b"h'" + body.hex().encode() + b"'" if major == 2 else _text_diag(body)
        if major == 4:
            items = []
            if ai == 31:
                while d[pos] != 0xFF:
                    items.append(item())
                pos += 1
                return b"[_ " + b", ".join(items) + b"]"
            return b"[" + b", ".join(item() for _ in range(arg)) + b"]"
        if major == 5:
            pairs = []
            if ai == 31:
                while d[pos] != 0xFF:
                    k = item(); pairs.append(k + b": " + item())
                pos += 1
                return b"{_ " + b", ".join(pairs) + b"}"
            for _ in range(arg):
                k = item(); pairs.append(k + b": " + item())
            return b"{" + b", ".join(pairs) + b"}"
        if major == 6:
            return str(arg).encode() + b"(" + item() + b")"
        if w >= 2:
            return _float_diag(widen(arg, w)).encode()
        return {20: b"false", 21: b"true", 22: b"null", 23: b"undefined"}.get(arg, f"simple({arg})".encode())

    parts = []
    while pos < len(d):
        parts.append(item())
    return b", ".join(parts).decode("utf-8", "surrogateescape")
