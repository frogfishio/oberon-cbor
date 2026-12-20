# Reader memory: design comparison

Handoff 2, item 3. Results describe RC2 (`@oberon/stdlib` 1.0.0-rc.2) and
the `pins/provided` compilers. `E` is `M/.stdlib-work/fix/CBOR`. Values
marked *calculated* come from the record layouts and have not been measured
yet; every other number is measured, and its log is cited.

## The problem

Version 0.1.0 (baseline v1, frozen in `E/baseline/v1`, per-file hashes in
`E/baseline/v1.sha256`) embeds deterministic key storage in every reader:

```oberon
Reader* = RECORD
  ...
  frames: ARRAY MaxDepth OF Frame;      (* 64 × 72 bytes, key fields included *)
  capTop, capDepth, capBase, capOffset: INTEGER;
  keys: ARRAY KeyCapacity OF BYTE       (* 65,536 bytes *)
END
```

Every reader pays for key checking, whether or not it checks key order.

Measured on v1 (`E/logs/probe-size.log`, release `-O`):

| Quantity | v1 | How measured |
|---|---|---|
| `Reader` size | **70,280 bytes**, of which 65,536 are key bytes and 4,608 are frames | `.bss` delta between 1 and 11 global readers; LLVM IR shows `rt_local_alloc(70280)` |
| `SYSTEM.SIZE(CBOR.Reader)` | refused: "expected a bit-complete type" | probe compile |
| `Reset` | 77 ns | 100,000 calls |
| Local Readers live at once (arena, 1024M arena, `--heap none`); resident memory for 10,000 | **withdrawn**, see below | `E/probes/nest`, `E/probes/nestnone` |

The size row comes from the compiled object and the IR and still holds. The
timings (`Reset`, local call) and every capacity and resident-memory figure
first given here were measured under the shared lock with the load gate
bypassed, some after the 00:25 cutoff. The capacity figures came from a
binary search that drove those runs. The search output is invalid and the
figures are withdrawn. The timings are kept only as functional evidence that
the probes run; they are not measurements. A gated rerun of all of them,
for v1, D4 and D3, is `E/tools/mem.sh DESIGN TAG`.

Two facts about the language and runtime frame every design below
(DX.md CBOR-M2):

1. **Locals are not on the C stack under the arena heap.** A local record is
   taken from the same fixed `--heap-size` budget as dynamic storage, 64 MiB
   by default. Under `--heap none` it is on the C stack. Either way the
   whole record is charged on entry, touched or not. Resident memory is
   lower only because untouched pages are never committed. The budget, the stack and the hard limits are what run out.
2. **A record cannot refer to caller-owned storage.** Oberon-07z sizes
   storage at compile time (globals, locals, record fields) or on the heap.
   Without a heap, the only way a library can use storage the caller sized
   is an open-array parameter, passed again on every call. A record cannot
   keep it between calls, there is no runtime-sized record, and SIZE is
   refused for records with hidden fields.

So any optional capability whose storage depends on run-time limits must
be either embedded at its maximum size in every instance, or passed by the
caller on every call. Shrinking `KeyCapacity` would only move the cliff. It
would not change who pays.

## What deterministic checking really needs

Under `Deterministic`, keys are compared after the caller may already have
discarded the input (incremental parsing). The reader therefore keeps:

- the previous key of every open map that is not itself inside a key;
- the key being read.

Keys nested inside a key are compared in place inside the outer key's
bytes. The worst case is therefore `(depth + 1) × keys` bytes:
`KeyScratch(limits)`. Under the bounded deterministic profile used by the
tests (depth 4, keys 1024) that is 5 KiB. Under the defaults (depth 32,
keys 1024) it is 33 KiB. Neither is the 64 KiB that v1 embeds, and v1
rejected `keys > 65536 DIV (depth + 1)` whatever the caller could afford.

Readers without `Deterministic` need none of it, nor the six key fields in
each of the 64 frames (3,072 bytes).

## The five designs

All five keep:

- the heap-free core;
- bounded execution;
- incremental parsing;
- nested key handling;
- failure atomicity.

The exception is D2, which needs the heap for deterministic readers.

| | D0: embedded (v1) | D1: caller scratch | D2: Arena-backed | D3: separate deterministic reader | D4: shared parser, external key state |
|---|---|---|---|---|---|
| Ordinary reader | 70,280 B | ~5.3 KB *calc.* (key fields stay in frames) | ~2.2 KB *calc.* + Arena handle | ~2.2 KB *calc.* | ~2.2 KB *calc.* |
| Deterministic reader, profile (4, 1024) | 70,280 B | ~5.3 KB + 5 KiB scratch | ~2.2 KB + 5 KiB Arena block + heap | ~2.2 KB + 3.1 KB + 64 KiB fixed | ~2.2 KB + 3.1 KB + **5 KiB** scratch |
| Deterministic reader, defaults (32, 1024) | 70,280 B | ~5.3 KB + 33 KiB | ~2.2 KB + 33 KiB block | ~2.2 KB + 3.1 KB + 64 KiB | ~2.2 KB + 3.1 KB + **33 KiB** |
| Largest `keys` | 65536 DIV (depth+1) | caller's choice | Arena budget | 65536 DIV (depth+1) | caller's choice (`MaxKeys` 2^30) |
| Heap-free | yes | yes | **no** (A1) | yes | yes |
| Parsing logic | one | one | one | one (D4's) | one |
| Deterministic calls | `Next` | `Next` + scratch on every call | `Next` + Arena on every call | `Next` (type test) | `NextKeyed` + KeyCheck + scratch on every call |
| Misuse the library detects | — | scratch of another length | stale handle | — | KeyCheck of another reader; scratch of another length; `Next` on a keyed reader |
| Misuse it cannot detect | — | another array of the same length | — | — | another array of the same length (CBOR-M2) |

### D0: embedded storage (baseline)

Measured above. The fixed cost is paid by every reader:
- 703 MB of budget for 10,000 readers;
- fewer than 1,000 readers in a default program;
- about 100 nested readers in a heap-free program on an 8 MiB stack.

### D1: caller-provided scratch

`Next` takes the key bytes as an open array on every call. The per-frame
key fields stay in the reader. Ordinary readers drop 64 KiB but still carry
3 KB of key bookkeeping. It is D4 without separating that state, so it is
measured as D4's keyed configuration plus the 3 KB that D4 moves out.

### D2: Arena-backed storage

Not built. Each of three RC2 Arena gaps defeats it on its own:

- **CBOR-A1:** Arena needs the heap. Deterministic readers would stop being
  heap-free, which is the reason to choose this library.
- **CBOR-A2:** Arena has no in-place compare. Comparing two keys means
  copying both out into reader-side buffers of `keys` bytes each. That
  storage has to be embedded, which brings back the cost D2 was meant to
  remove.
- **CBOR-A3:** An Arena block cannot grow or be trimmed. "Acquire on demand"
  means reserving `(depth + 1) × keys` at reset anyway, the same amount as
  D4's scratch, but on the heap, with an `Arena.Write` per captured event.

D2 becomes a real option only with an Arena over caller storage that has
in-place compare and growable blocks. That is the same capability that
QUALIFICATION.md item 2 asks for.

### D3: separate deterministic reader

`KeyedReader = RECORD (Reader) k: KeyCheck; keys: ARRAY 65536 OF BYTE END`,
with `Next` choosing the keyed path by type test. Measured through an
adapter over D4 with the same layout (`E/probes/mem/variants/d3`).

- Ordinary readers are as small as D4's, and there is one parser.
- The deterministic type's storage is still a compile-time constant: the
  language has no parameterized or runtime-sized records. Every
  deterministic user gets 64 KiB, too much for most profiles and too little
  for large keys at depth. The `keys ≤ 65536 DIV (depth + 1)` rule stays.

### D4: shared parser with external validation state (adopted)

- `Reader` holds only parse state: frames with kind, count, started,
  indefinite and bignum.
- `KeyCheck` holds the per-map key bookkeeping.
- The caller sizes the scratch array with `KeyScratch(limits)`.

```oberon
ok := CBOR.Reset(r, limits)                     (* ordinary: no key storage *)
status := CBOR.Next(r, data, live, final, ev)

ok := CBOR.ResetKeyed(r, k, scratch, limits)    (* Deterministic limits *)
status := CBOR.NextKeyed(r, k, scratch, data, live, final, ev)
```

There is one parsing procedure (`Step`). `Next` passes a shared,
never-written placeholder: without `Deterministic`, `Step` reads no key
state. `Reset` refuses deterministic limits, so an ordinary reader cannot
check keys by accident. Check order, statuses, offsets and failure
atomicity are unchanged: the differential suite and the C cross-check run
unchanged against D4.

Binding is checked as far as the language allows:
- `ResetKeyed` gives the reader and its `KeyCheck` the same serial;
- `NextKeyed` refuses another reader's `KeyCheck` and a scratch array of
  another length (`InvalidState`, nothing consumed);
- `Next` refuses a keyed reader.

A different array of the same length cannot be detected (CBOR-M1, CBOR-M2).

Caller cost:
- Ordinary callers change nothing.
- Deterministic callers declare a `KeyCheck` and a scratch array, pass both
  on every call, and work out the array size themselves.
  `KeyScratch(limits)` is a procedure, so it cannot size a declaration;
  the caller writes `(depth + 1) * keys` as a constant.
- Code that serves both kinds needs a two-way dispatch. In this repository
  that is about 16 lines each in the trace client, the customer client and
  `Diag.Render`, which now takes a scratch parameter.

## Measurements

Pending: the D4 build and the gated runs after 09:00
(`E/tools/mem.sh {v1,d4,d3} r1`, `E/logs/mem-r1/`). The throughput workloads are:

- `scan` and `scan-det` over the 4000-record corpus (`benchmarks/`);
- `deep`: 32 nested maps with two 1000-byte keys each, under
  `Deterministic`;
- `scan` of that same input as an ordinary reader.

## Projection: 1, 1,000 and 10,000 readers

Pending (the measured sizes above times N, against the 64 MiB default
budget and an 8 MiB stack).

## Recommendation

Adopt D4, now in the package. It is the only design that, on RC2:

- removes key storage from readers that do not check keys;
- sizes deterministic storage to the caller's limits rather than to a
  library constant;
- keeps one parser, heap-free operation and the full contract.

What remains is the same root cause one level down. `frames` and
`KeyCheck.levels` are still sized for `MaxDepth` (64) whatever
`limits.depth` is: about 2 KB and 3 KB. The same move (caller-supplied
frame arrays) would shrink an ordinary depth-4 reader to about 200 bytes,
but it puts a second array on every call of every caller. That is not worth
it until the language can hold caller storage. The ecosystem requests are
in DX.md CBOR-M2:

- a checked borrowed-array field;
- runtime-sized trailing arrays;
- SIZE for every record type;
- documented local-allocation limits.

Any of the first two would let one `Reader` own exactly the storage its
limits need, with no per-call threading and no unchecked binding.
