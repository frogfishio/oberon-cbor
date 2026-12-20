# @oberon/cbor

A pure Oberon-07z CBOR library for [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949).
It provides a bounded streaming event reader, atomic writer, document index,
diagnostic rendering and arena-retained documents. Version 0.1.0 is MIT
licensed and depends on `@oberon/stdlib` exactly `=1.0.0`. Direct consumers
of `Arena` or `Bytes` must also declare that dependency.

## Consumer example

For a package available from the public registry, create `gritpack.toml` in
an empty directory:

```toml
[package]
name = "@oberon/cbor-demo"
version = "0.1.0"
dialect = "oberon/07z"
encoding = "source/utf8"
files = ["src/**"]

[dependencies]
"@oberon/stdlib" = "=1.0.0"
```

The manifest pins the published stdlib directly because the client imports
`Arena` and `Bytes`. Run `gritpack add @oberon/cbor '=0.1.0'` and
`gritpack verify`. Save this as
`src/Main.ob`:

```oberon
MODULE Main;
IMPORT C := CBOR, D := CBOR.Document, R := CBOR.Retained, Arena, Bytes;

PROCEDURE main(): INTEGER;
VAR wire, out: ARRAY 8 OF BYTE; scratch: ARRAY 1 OF BYTE;
    r: C.Reader; limits: C.Limits; event: C.Event; live: Bytes.Range;
    doc: D.Doc; nodes: ARRAY 4 OF D.Node; store: R.Store; root: D.Ref;
    node: D.Node; arena: Arena.Handle; used, i, status: INTEGER;
BEGIN
  used := 0;
  ASSERT(C.WriteArray(wire, used, 2) = C.Ok);
  ASSERT(C.WriteInt(wire, used, 1) = C.Ok);
  ASSERT(C.WriteInt(wire, used, 2) = C.Ok);
  ASSERT((used = 3) & (wire[0] = 130) & (wire[1] = 1) & (wire[2] = 2));
  ASSERT(Arena.Open(arena, 16) = Arena.Ok);
  C.Defaults(limits); ASSERT(C.Reset(r, limits));
  ASSERT(R.Begin(doc, nodes, store, arena, 8) = D.Ok);
  FOR i := 0 TO 2 DO
    scratch[0] := wire[i]; live.start := 0; live.count := 1;
    status := C.Next(r, scratch, live, i = 2, event);
    ASSERT((status = C.Ready) & (live.count = 0));
    ASSERT(R.Add(doc, nodes, store, arena, scratch, event) = D.Ok)
  END;
  scratch[0] := 255; live.start := 0; live.count := 0;
  ASSERT(C.Next(r, scratch, live, TRUE, event) = C.End);
  ASSERT(D.Root(doc, nodes, root) = D.Ok);
  used := 0; ASSERT(R.CopySpan(doc, nodes, store, arena, root, out, used) = D.Ok);
  ASSERT((used = 3) & (out[0] = 130) & (out[1] = 1) & (out[2] = 2));
  ASSERT(Arena.Reset(arena) = Arena.Ok);
  ASSERT(R.Get(doc, nodes, store, arena, root, node) = D.Stale);
  ASSERT(Arena.Release(arena) = Arena.Ok)
RETURN 0 END main;
END Main.
```

This writes `[1, 2]`, feeds each encoded byte separately to the reader,
retains each event before reusing scratch, and verifies the retained span. It
then resets the arena and checks stale access through `CBOR.Retained`. Build
with `oberon build . -O --heap-stats -o demo` and run `./demo`. A successful
run exits zero; inspect heap statistics for cleanup. Keep the generated lock,
restore with `gritpack sync --frozen` and run `gritpack verify`.

For a separately prepared local hub, append `--hub "$hub" --ca "$ca"` to
both `gritpack add` and `gritpack sync --frozen`. The hub must serve both
CBOR and its pinned stdlib dependency. Local fixture evidence does not
establish public registry availability.

## Reader and writer

`CBOR.Next` reads a caller-owned live `Bytes.Range`. On `NeedMore`, keep the
undecoded suffix, append more input and retry. Set `final` only at actual EOF.
A `Ready` event borrows spans in the supplied buffer; copying event metadata
alone does not preserve its bytes. Copy the bytes or add the event to a
retained document before reusing that buffer. Parse failures are sticky:
later calls return `InvalidState` until reset, and `CBOR.ErrorAt` reports the
absolute byte offset. An invalid input range leaves progress unchanged; fix it
and retry. An `InvalidState` caused by a mismatched keyed reader or scratch
also leaves progress unchanged; use the matching state and retry. A deterministic reader uses `ResetKeyed` and
`NextKeyed` with one matched `KeyCheck` and caller-owned scratch sized by
`CBOR.KeyScratch(limits)`; keep the scratch and its contents across calls.

The default bounded profile accepts definite integers, strings, arrays, maps,
tags, false, true and null. `Strict` requires shortest heads and preferred
bignums; `Deterministic` adds bytewise key ordering, uniqueness and preferred
floats, while `LengthFirst` selects length-first ordering. `Full` permits
indefinite lengths, floats and simple values; `Sequence` permits multiple
roots. `RawText` disables UTF-8 validation. Limits bound depth, items, payload,
root size and deterministic key bytes. Defaults are depth 32, 65,536 items,
65,536 payload bytes, a 1 MiB root and 1,024 key bytes; maximum depth is 64.

The reader and core writer can be used without a heap; this does not make all
package modules heap-free. Floating-point values are represented as exact bit
patterns. `AsUInt64`, `AsInt`, `AsDoubleBits` and `AsBool` inspect events;
`ReadUInt64` and `WriteUInt64` handle full-width values. `CBOR.Diag` renders
diagnostic notation using caller-owned storage.

Each `CBOR.Write*` call commits its complete operation or leaves output and
`used` unchanged on failure, including `NoSpace`. An array or tag operation
writes its head; its children are separate calls. Ordinary writes require disjoint
source and destination. The explicit `WriteBytesWithin`, `WriteTextWithin`,
`WriteRawWithin` and `WriteBignumWithin` operations support overlap.

## Documents and ownership

`CBOR.Document` builds a bounded index in caller-owned nodes. Borrowed documents
need the original bytes to remain in place. `CBOR.Retained` copies event bytes
into a caller-owned `Arena` block reserved at Begin, allowing scratch to be
reused; reserve enough for the entire root. Arena storage requires an
allocating heap and must be reset or released by its owner. Retained operations
use module-level key scratch and are not reentrant; serialize calls.

A reference belongs to one document build. Pass the matching document, nodes,
store and arena together. Retained access procedures detect retired arena
storage and return `D.Stale`; raw `Document.Root` and `Document.Get` do not
check arena lifetime. Retained maps with more than 256 pairs or text keys
longer than 1024 bytes remain stored but are not indexed for lookup. Retained
lookups copy candidate text keys from the arena; the fixed block reservation
is not trimmed. The caller chooses storage and handles exhaustion.

## Checking a source checkout

Use the published Oberon 1.0.0+build-371 compiler, Bosun and Captain
1.0.1+build-1029, Gritpack 1.2.91+build-1356 and the exact published stdlib
1.0.0. Historical RC2 qualification and defect records are in the source
checkout. The legacy differential suite also requires Python 3 and an external
RFC 8949 text file (`CBOR_RFC8949`); it is development tooling, not a consumer
dependency. Use one gated native unit at a time on Victus. Set `compiler`, `stdlib` and
`rfc` to absolute paths to the published compiler, verified installed stdlib
source tree and external RFC 8949 text. The RFC is not bundled. Use a fresh
absolute scratch directory for each command:

```sh
bosun list --json
bosun check
bosun test compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=contract profile=debug
bosun test compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=core profile=heap-free
```

The `test` suites are `contract`, `customer`, `trace`, `wrong` and `core`.
Use `debug` or `optimized`; `core` also supports `heap-free`. To plant a
single defect in a disposable copy, use `bosun mutate` with the same arguments
and `fault=FAULT`. The mappings are `reader-width` and `d5` to `trace`,
`writer-exact` and `node-limit` to `core`, and `retained-stale` and `d4` to
`customer`. Run clean and restored tests around each mutation; a build error
is not detection.
The trace and wrong-control tasks use Python and invoke the oracle with an
explicit `--rfc` path. The wrong control expects exactly one designated
mismatch; a missing tool or crash is not detection. The local stdlib source
is verified before use. The scripts invoked by these tasks are source-checkout
development tooling, not installed dependencies.

### Staged installation check

Run `bosun check` to produce `.bosun/cbor.capsule`. With a read-only loopback
hub serving CBOR and the pinned stdlib, an absolute CA path, an absolute
compiler path and an existing fresh absolute scratch directory, run each as a
separate Victus gate unit with the same arguments:

```sh
bosun install compiler="$compiler" scratch="$scratch" hub="$hub" ca="$ca" path="$PATH"
bosun restore compiler="$compiler" scratch="$scratch" hub="$hub" ca="$ca" path="$PATH"
```

Install creates a consumer; restore copies its lock into a separate fresh
consumer and uses empty caches. Both compare the capsule with the lock and
installed files, run the README example with heap statistics and check zero
live records. The local hub is prepared separately; neither task publishes.
