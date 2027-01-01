# CBOR for Oberon

Read and write [CBOR](https://www.rfc-editor.org/rfc/rfc8949), the compact
binary data format of RFC 8949, in memory you own. The reader takes the input in
whatever pieces it arrives and hands back one event at a time: a head and, for
a string, its bytes. The writer adds one whole item or changes nothing, so a
full buffer is emptied and tried again without losing or repeating a byte. A
document keeps the events of one item in nodes you own, so you can look keys up
and write the item back exactly, and diagnostic notation shows any item as
text.

`CBOR`, `CBOR.Document` and `CBOR.Diag` allocate no memory. `CBOR.Retained`
keeps a document's bytes in an `Arena` block, which needs a heap. Floats are
kept as their exact IEEE 754 bits, so a value and its NaN payload survive
reading and writing unchanged.

## Getting started

The commands below use a Unix shell. Gritpack shows you the
[Oberon](https://oberonlang.org) compiler licence and asks you to accept it.

```sh
curl -fsSL https://get.gritpack.org/install/gritpack | sh
export PATH="$HOME/.frogfish/gritpack/bin:$PATH"
gritpack install oberon
oberon new demo
cd demo
gritpack add @oberon/cbor '=0.1.0'
gritpack add @oberon/stdlib '=1.0.0'
```

Put this in `src/main.ob`. CBOR itself uses the standard library; the example
also uses it for text and printing.

```oberon
(* SPDX-FileCopyrightText: Copyright (C) Alexander R. Croft *)
(* SPDX-License-Identifier: MIT *)
MODULE Main;
(* Write a small map as CBOR, show it, read it back into a document, look a
   value up, and check that the document writes back the same bytes. *)
IMPORT CBOR, D := CBOR.Document, Diag := CBOR.Diag, U := Bits.U64,
       IO, C := IO.Console, Text, Bytes;

VAR wire, copy: ARRAY 64 OF BYTE;   (* the encoded map, and what is written back *)
    size: INTEGER;                  (* how much of wire is used *)

PROCEDURE Put(word: STRING; VAR dst: ARRAY OF BYTE; VAR part: Bytes.Range);
VAR bytes: BYTES; i: INTEGER;
BEGIN
  bytes := Text.Encode(word);
  FOR i := 0 TO LEN(bytes) - 1 DO dst[i] := bytes[i] END;
  part.start := 0; part.count := LEN(bytes)
END Put;

PROCEDURE AddText(word: STRING);
VAR text: ARRAY 16 OF BYTE; part: Bytes.Range;
BEGIN
  Put(word, text, part);
  ASSERT(CBOR.WriteText(wire, size, text, part) = CBOR.Ok)
END AddText;

PROCEDURE Write;
BEGIN
  size := 0;
  ASSERT(CBOR.WriteMap(wire, size, 2) = CBOR.Ok);
  AddText("name"); AddText("Ada");
  AddText("born"); ASSERT(CBOR.WriteInt(wire, size, 1815) = CBOR.Ok)
END Write;

PROCEDURE Show;
VAR limits: CBOR.Limits; text: ARRAY 128 OF BYTE; none: ARRAY 1 OF BYTE;
    part, shown: Bytes.Range; used, at: INTEGER; value: STRING;
BEGIN
  CBOR.Defaults(limits); part.start := 0; part.count := size; used := 0;
  ASSERT(Diag.Render(wire, part, limits, none, text, used, at) = Diag.Ok);
  ASSERT(Bytes.Prefix(text, used, shown) & (Text.DecodeField(text, shown, value, at) = 0));
  ASSERT(C.PrintLine(Text.FromInt(size) + " bytes: " + value) = IO.Ok)
END Show;

PROCEDURE Read;
VAR r: CBOR.Reader; limits: CBOR.Limits; ev: CBOR.Event; live, part: Bytes.Range;
    doc: D.Doc; nodes: ARRAY 8 OF D.Node; root, born: D.Ref; node: D.Node;
    key: ARRAY 16 OF BYTE; status, year, used, i: INTEGER; same: BOOLEAN;
BEGIN
  CBOR.Defaults(limits);
  ASSERT(CBOR.Reset(r, limits) & D.Begin(doc, nodes, D.Borrowed));
  live.start := 0; live.count := size;
  status := CBOR.Next(r, wire, live, TRUE, ev);
  WHILE status = CBOR.Ready DO
    ASSERT(D.Add(doc, nodes, wire, ev) = D.Ok);
    status := CBOR.Next(r, wire, live, TRUE, ev)
  END;
  ASSERT((status = CBOR.End) & D.IsReady(doc) & (D.Root(doc, nodes, root) = D.Ok));

  Put("born", key, part);
  ASSERT(D.FindText(doc, nodes, wire, root, key, part, born) = D.Ok);
  ASSERT((D.Get(doc, nodes, born, node) = D.Ok) & (node.kind = CBOR.Unsigned));
  ASSERT(U.ToInteger(node.arg, year) & (year = 1815));
  ASSERT(C.PrintLine("born: " + Text.FromInt(year)) = IO.Ok);

  used := 0;
  ASSERT(D.Write(doc, nodes, wire, root, copy, used) = D.Ok);
  same := used = size;
  FOR i := 0 TO size - 1 DO same := same & (copy[i] = wire[i]) END;
  ASSERT(same);
  ASSERT(C.PrintLine("written back: the same " + Text.FromInt(used) + " bytes") = IO.Ok)
END Read;

PROCEDURE main(): INTEGER;
BEGIN
  Write; Show; Read
  RETURN 0
END main;
END Main.
```

`oberon run` prints the map in diagnostic notation, the value it found, and
that the document wrote back what was read:

```text
18 bytes: {"name": "Ada", "born": 1815}
born: 1815
written back: the same 18 bytes
```

## Reading

```oberon
PROCEDURE Reset*(VAR r: Reader; limits: Limits): BOOLEAN;
PROCEDURE Next*(VAR r: Reader; data: ARRAY OF BYTE; VAR remaining: Bytes.Range;
                final: BOOLEAN; VAR ev: Event): INTEGER;
PROCEDURE ErrorAt*(r: Reader): INTEGER;
PROCEDURE Offset*(r: Reader): INTEGER;
PROCEDURE Depth*(r: Reader): INTEGER;
```

**`Reset`** starts a new stream with the `Limits` you give it, whatever the
reader was doing. `ValidLimits` says whether it will take them; it returns FALSE
and leaves the reader idle if not.

**`Next`** reads one event from the bytes `data[remaining.start ..]`, of which
there are `remaining.count`, and on `Ready` moves `remaining` past it. Set
`final` when no more bytes follow them. It never returns part of an event:
when a head or a string's bytes are not all there it returns `NeedMore` and
changes nothing, so you move the unread bytes to the front, append more and
call again. It returns `End` when the root is complete and nothing follows,
and with `Sequence` when every item is. The reader keeps no reference to
`data`.

**`Event`** describes one head. `kind` is `Unsigned`, `Negative`, `ByteString`,
`TextString`, `Array`, `Map`, `Tag`, `Boolean`, `Null`, `Undefined`, `Simple`,
`Float` or `Break`. `arg` is its value, the n of -1-n, a length, a count, a tag
number, a simple value or raw float bits, and `width` how many bytes held it.
`indefinite` starts an indefinite string, array or map, and `chunk` is a piece
of one. `depth` counts the items around it, `offset` is the position of its
head in the stream and `size` its bytes with the payload. `head` and `payload`
are ranges in `data`, valid until you move those bytes. `closed` counts the
containers and tags it completed, and `complete` says it completed a root.

`AsUInt64`, `AsInt`, `AsBool` and `AsDoubleBits` give an event's value, or
FALSE for another kind; `AsInt` also refuses a value outside INTEGER. `Length`
gives a definite string's length, or -1. `ReadUInt64` reads one complete
unsigned integer in its shortest form straight from bytes, for a value up to
2^64-1.

`ErrorAt` gives the stream position of a failure, or -1. `Offset` gives the
bytes read so far and `Depth` the items open after the last event.

### Policies and limits

`Limits` holds `depth`, the most arrays, maps, tags and indefinite strings open
at once; `items`, the most events in one root; `payload`, the longest string or
chunk; `root`, the most bytes in one root; `keys`, the longest map key under
`Deterministic`; and `policy`, a set of these flags:

| Flag | What it does |
|---|---|
| `Strict` | Requires the shortest head, and the integer form of a small bignum |
| `Deterministic` | RFC 8949 section 4.2.1: `Strict`, the shortest exact float, definite lengths, and map keys in bytewise order without repeats |
| `LengthFirst` | With `Deterministic`, shorter keys first (RFC 8949 section 4.2.3) |
| `Indefinite` | Accepts indefinite lengths |
| `Floats` | Accepts half, single and double floats |
| `Simples` | Accepts undefined and the unassigned simple values |
| `Sequence` | Accepts a CBOR sequence (RFC 8742): one root after another |
| `RawText` | Does not check that text strings are UTF-8 |

**`Defaults`** sets depth `DefaultDepth` (32), `DefaultItems` (65,536) events,
`DefaultPayload` (65,536) bytes, a `DefaultRoot` (1 MiB) root and `DefaultKeys`
(1,024) key bytes, and accepts definite integers, strings, arrays, maps, tags,
false, true and null. **`Full`** adds indefinite lengths, floats and simple
values, and **`Canonical`** the deterministic encoding. Change any field
afterwards. Every limit is checked at the head that would go past it, before
the reader waits for the bytes that head declares. `depth` can be at most
`MaxDepth` (64), `items` and `root` at most `MaxItems` and `MaxRoot`, and
`keys` at most `MaxKeys` (each 2^30).

### Deterministic map keys

Checking key order needs the earlier keys after you may have dropped the input,
so a deterministic reader keeps them in an array of yours:

```oberon
PROCEDURE KeyScratch*(limits: Limits): INTEGER;
PROCEDURE ResetKeyed*(VAR r: Reader; VAR k: KeyCheck; scratch: ARRAY OF BYTE;
                      limits: Limits): BOOLEAN;
PROCEDURE NextKeyed*(VAR r: Reader; VAR k: KeyCheck; VAR scratch: ARRAY OF BYTE;
                     data: ARRAY OF BYTE; VAR remaining: Bytes.Range;
                     final: BOOLEAN; VAR ev: Event): INTEGER;
```

`Reset` refuses `Deterministic` limits. `ResetKeyed` binds a `KeyCheck` and a
`scratch` array of at least `KeyScratch(limits)` bytes, (depth + 1) * keys.
Pass the same two, unchanged, to every `NextKeyed` call of the stream; it reads
as `Next` does. `NextKeyed` with another `KeyCheck` or a scratch array of
another length, and `Next` on a keyed reader, give `InvalidState` and change
nothing. A different array of the same length cannot be detected.

## Writing

Every `Write` procedure appends one complete item, or its head, to
`dst[used ..]` and moves `used` past it, or changes nothing and returns why:
`NoSpace` when it does not fit, `InvalidRange` for a `used` or range outside
its array, `InvalidArgument` for a value CBOR cannot hold, and `InvalidText`
for text that is not UTF-8. Heads are always the shortest. When `NoSpace`
comes back, write out `dst[0 .. used)`, set `used := 0` and call again.

| Procedure | Writes |
|---|---|
| `WriteUInt64`, `WriteNegative`, `WriteInt` | An integer: 0 to 2^64-1, -1-n for n up to 2^64-1, or any INTEGER |
| `WriteBytes`, `WriteText` | A definite byte or text string from `src[part]` |
| `WriteArray`, `WriteMap`, `WriteTag` | The head of an array of count items, a map of pairs, or a tag; write what follows with more calls |
| `WriteIndefinite`, `WriteBreak` | The start of an indefinite string, array or map (major type 2 to 5), and the break that ends it |
| `WriteBool`, `WriteNull`, `WriteUndefined`, `WriteSimple` | false or true, null, undefined, or simple value 0 to 23 or 32 to 255 |
| `WriteDoubleBits`, `WriteFloatBits` | Binary64 bits in the shortest exact width, or bits at a width of 2, 4 or 8 bytes |
| `WriteBignum` | Tag 2 or 3 and a big-endian magnitude, or a plain integer when it fits in 8 bytes |
| `WriteHead`, `WriteRaw`, `WriteEvent` | Any head of major type 0 to 6, bytes already encoded, or an event read from `data` |

A source array must not share storage with `dst`; with shared storage the bytes
written are unspecified. To encode bytes that are already in the output array,
use `WriteBytesWithin`, `WriteTextWithin`, `WriteRawWithin` and
`WriteBignumWithin`, which take a range of that array and may overlap what they
write.

To write a deterministic map, write the keys in order and check each:
`BeginKeys` starts a map's `KeyOrder`, `BeginKey` marks where a key starts,
and `EndKey` returns `Ok`, or `OutOfOrder` or `DuplicateKey` and takes the key
back out of `dst`.

## Documents

`CBOR.Document` keeps one root item as nodes in an array of yours, for looking
keys up and writing the item back.

```oberon
PROCEDURE Begin*(VAR d: Doc; VAR nodes: ARRAY OF Node; mode: INTEGER): BOOLEAN;
PROCEDURE Add*(VAR d: Doc; VAR nodes: ARRAY OF Node; data: ARRAY OF BYTE; ev: CBOR.Event): INTEGER;
```

`Begin` starts a document in `nodes`, `Borrowed` or `Retained` (see below). In a
`Borrowed` document the bytes stay in your array, which must keep the whole
root in place: `Add` each event as `Next` gives it, from the same array. When
the root is complete the document `IsReady`, and each map has been checked for
a repeated integer or text key. `Count` gives the nodes used, and `Doc` shows
its `mode`, the `base` of the root in your array and its `length` so far.

`Root` gives a `Ref` to the root. `Get` copies a `Node`: its `kind`, `arg`,
`width`, `indefinite` and `chunk` as in the event, its `parent`, `first` child
and `next` sibling as node indexes (-1 for none), its `count` of children, its
`span` and `payload` relative to the root, and `indexed`, true for a map whose
keys are all integers or text. `Child`, `First` and `NextSibling` walk the
tree; in a map keys and values alternate. `FindInt` and `FindText` give the
value of a key in an indexed map. `Span` gives a node's exact original bytes in
your array, and `Write` appends its shortest form to `dst`, all or nothing,
keeping indefinite lengths.

A `Ref` belongs to one build. `Clear` forgets the document, and `Begin` in the
same nodes starts another; every older `Ref` is then refused with `Stale`, never
followed. `Stamp` tells builds apart and `Check` says whether a `Ref` still
names a node. `Complete` ends a build that another module checks itself, as
`CBOR.Retained` does.

A map of more than `MaxPairs` (256) pairs is kept but not checked for repeats:
`Add` still succeeds, and its lookups give `NotIndexed`.

### Retained documents

```oberon
PROCEDURE Begin*(VAR d: D.Doc; VAR nodes: ARRAY OF D.Node; VAR s: Store;
                 VAR h: Arena.Handle; reserve: INTEGER): INTEGER;
PROCEDURE Add*(VAR d: D.Doc; VAR nodes: ARRAY OF D.Node; s: Store; VAR h: Arena.Handle;
               data: ARRAY OF BYTE; ev: CBOR.Event): INTEGER;
```

`CBOR.Retained` copies each event's bytes into one `Arena` block of `reserve`
bytes, held in a `Store`, so you can reuse your input buffer while the
document is built. Reserve room for the whole root. `Get`, `FindText` and
`CopySpan`, which copies a node's original bytes out, take the store and the
arena too, and give `Stale` once the arena is rewound, reset or released. A
text key longer than `KeyBytes` (1,024) bytes leaves its map not indexed. Its
procedures share copy buffers, so call them from one task at a time.

## Diagnostic notation

```oberon
PROCEDURE Render*(data: ARRAY OF BYTE; part: Bytes.Range; limits: CBOR.Limits;
                  VAR scratch: ARRAY OF BYTE;
                  VAR dst: ARRAY OF BYTE; VAR used: INTEGER; VAR errorAt: INTEGER): INTEGER;
```

`CBOR.Diag.Render` writes the items of `data[part]` as RFC 8949 section 8
diagnostic notation to `dst` from `used`, and returns `Ok`, the reader's
failure with `errorAt`, or `NoSpace`. It shows the encoding: `[_ ...]` for an
indefinite array, `h'...'` for bytes, `1(...)` for a tag and floats as the
shortest decimal that reads back the same. Under `Deterministic` limits,
`scratch` must have `KeyScratch(limits)` bytes; otherwise any array will do.

## What can go wrong

The reader names what it found and where: `ErrorAt` gives the position of
the head. After any of these, every call returns `InvalidState` until `Reset`.

| Status | What was found there |
|---|---|
| `Truncated` | The input ends inside an item, and `final` was set |
| `Malformed` | Bytes that are not CBOR (RFC 8949 Appendix F) |
| `Unsupported` | CBOR that the policy does not accept |
| `TooLarge` | A string, root or key longer than you allow |
| `TooDeep` | More items open at once than you allow |
| `TooMany` | More events, or a longer array or map, than you allow |
| `InvalidText` | A text string that is not UTF-8 |
| `NotMinimal` | A longer head or float than needed, under `Strict` |
| `OutOfOrder`, `DuplicateKey` | Map keys out of order, or repeated, under `Deterministic` |
| `Trailing` | Bytes after the root, without `Sequence` |

`NeedMore` is not an error. `InvalidRange` means `remaining` does not lie in
`data`, and `InvalidState` that the reader was not started; neither changes
anything. `WrongType` comes from `ReadUInt64` for another kind of item. `Ok`
and `Ready` are the same success value.

Documents add their own statuses: `Missing` for no such key or child, `Stale`
for a `Ref` of another build, `NodesFull` when `nodes` is full, `StorageFull`
when the root outgrows its reserve, `NotIndexed` and `NotMap` for a lookup in a
map that cannot be searched or in something else, `Moved` when borrowed bytes
are no longer where they were, and `TooManyPairs`. `DuplicateKey`,
`InvalidState` and `InvalidRange` have the values of `CBOR`'s. A failed
document refuses everything until `Begin`.

## Limits

What you put in `Limits` bounds what a reader accepts, and your arrays bound
what is read and written. Every other number in the library comes from RFC 8949
or IEEE 754, or is one of those listed above; [LIMITS.md](LIMITS.md) gives the
reason for each.

## Running the tests

With Oberon installed as above:

```sh
git clone https://github.com/frogfishio/oberon-cbor
cd oberon-cbor
gritpack sync
oberon run --member tests/core
oberon run --member tests/contract
oberon run --member tests/customer
```

`tests/core` prints nothing and exits with 0 when every test passed; the others
end with `all checks passed`. A failure names the line that failed.

`tests/trace` is compared with an independent decoder written in Python, on
1,689 inputs that include the examples of RFC 8949. It needs Python 3 and the
RFC's text:

```sh
oberon build --member tests/trace -o trace
curl -fsSL -o rfc8949.txt https://www.rfc-editor.org/rfc/rfc8949.txt
python3 tests/run.py --runner "$PWD/trace" --rfc rfc8949.txt
```

## Learn more

- [oberonlang.org](https://oberonlang.org) teaches the language and has its reference.
- [gritpack.org](https://gritpack.org/install/) explains the package manager.
- [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949) defines CBOR.

## Licence

[MIT](LICENSE). Copyright (c) 2026 Alexander R. Croft. Published by Frogfish LLC.
