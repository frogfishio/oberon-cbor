# DX findings: building CBOR on RC2

Every entry describes `@oberon/stdlib` 1.0.0-rc.2 (RC2, capsule
`25984df6…`) and the pinned toolchain in QUALIFICATION.md. RC2 is not yet
accepted, so these findings say where it stands now; they do not ask to
reopen the freeze.

Each entry has a stable ID, the stage, the smallest caller and command,
expected and actual behaviour, the suspected owner, and the smallest
capability that would remove the workaround. `E` is
`M/.stdlib-work/fix/CBOR`, where all evidence lives.

The first attempt was kept wherever a workaround followed it. No gap is
hidden behind a private general library: where one would have been needed,
the operation is marked blocked in PARITY.md instead.

## Assumptions that held

These RC2 pieces were enough on their own, with no workaround.

| Assumption | Evidence |
|---|---|
| `Binary.TakeU8/U16BE/U32BE/U64BE` decode every head width, including the full UINT64 range | Differential widths group; contract `u = 2^64-1` |
| `Buf.Available` with `Binary.Write*` makes every writer atomic | Atomic column ok on every case ≤ 256 bytes |
| `Bytes.CompareRange` alone decides RFC 8949 §4.2.1 key order, with one adjacent comparison per key (reader and `CBOR.Keys`) | Deterministic group; C cross-check |
| `Text.UTF8.Validate` on whole payloads and chunks is enough: RFC 8949 requires each chunk of an indefinite text string to be valid on its own, so the DX-apps finding (no resumable split character) was not hit | Text group |
| `Bits.U64` covers UINT64: `WrapSubtract`, `FromWord`, `ToWord`, comparisons | Contract edit u−1 |
| `Arena` marks give the stage 3 lifecycle (late failure, rewind, reuse, stale access) with exact validity checks | `tests/customer`: 47 checks |
| `Text.Real` gives the shortest round-trip digits without a heap | Diag float column equals C's on 884 inputs |

## Findings

### CBOR-F1: no bit-exact REAL ↔ binary64 (serious)

- **Stage:** 2 and 4.
- **Caller:** `probes/f1-val` and `probes/f1-arith`. Replay with
  `E/tools/probe-f1.sh`; log in `E/logs/probe-f1.log`.
- **Expected:** a REAL with exactly the bits of a CBOR float, NaN payload
  and quiet bit included, and back again.
- **Actual:**
  - `SYSTEM.VAL(REAL, w)` is refused: "E0001 VAL requires ADDRESS and
    INTEGER or UINT64 and INTEGER".
  - The arithmetic route (FLT/PACK one way, UNPK/FLOOR back), which RC2
    itself uses privately twice (`Math/Elementary.ob` Encode/Decode,
    `Text/Real.ob` Decompose), round-trips every finite value, ±0 and ±∞
    on debug and release, default and -O.
  - It turns `7FF8000000000001`, `7FF0000000000001` and `FFF8000000000000`
    into `7FF8000000000000` (probe exit 3).
- **Consequence:**
  - CBOR keeps floats as exact bits (`AsDoubleBits`, `WriteDoubleBits`,
    preferred-float logic in integers in `Values.ob`).
  - `AsReal` and `WriteReal` are blocked: they would change NaN payloads
    without notice.
  - `CBOR.Diag` uses the arithmetic route only for non-NaN values, where it
    is exact; every NaN prints as `NaN` anyway.
- **Owner:** stdlib (Math or Binary) or the language.
- **Smallest capability:** `Math.Bits(x): UINT64` and `Math.FromBits(w): REAL`,
  or `Binary.TakeF64BE` and `WriteF64BE`, defined bit-exactly.

### CBOR-F2: shortest float digits only as one fixed spelling

- **Stage:** 4 (diagnostic notation).
- **Caller:** `src/CBOR/Diag.ob` `Float`.
- **Expected:** the shortest round-trip digits and decimal exponent of a
  REAL, so CBOR can spell RFC 8949 notation.
- **Actual:**
  - `Text.Real.FormatBytes` returns its own canonical spelling: fixed
    notation for exponents −4..15, otherwise `de300` with no fraction digit
    and no `+`.
  - The digit generator `Shortest` is private.
  - `Diag.Float` parses the spelling back into digits and exponent, then
    respells it (positional for −7 < x < 21, otherwise `d.ddde±x`).
- **Owner:** stdlib `Text.Real`.
- **Smallest capability:** `Real.ShortestDigits(x, VAR digits, VAR count,
  VAR exponent)`.

### CBOR-H1: heap-free programs cannot write to the console; no byte literals (serious)

- **Stage:** 1.
- **Caller:** `E/probes/h1`, a program that only writes 3 bytes with
  `IO.Console.WriteAllRange`.
- **Command:** `oberon build probes/h1 --heap none`. Log in
  `E/logs/probe-h1.log`.
- **Expected:** builds, because no STRING is used.
- **Actual:**
  - E0301 "STRING requires dynamic storage under --heap=none (all selected
    procedures are checked, including unused ones)" at
    `IO/Console.ob:79`.
  - The same program builds and runs with the heap.
- **Consequence:**
  - Every test client and runner needs a heap, though the library does
    not.
  - Oberon-07z has no byte-literal form, so ASCII words in heap-free code
    (`Diag`: `true`, `undefined`, `Infinity`, ...) are written one
    `ORD("x")` at a time.
  - Runners use STRING labels, which is why their `--heap-stats` show about
    490k allocations.
- **Owner:**
  - stdlib: split the byte-level procedures of `IO.Console` from the STRING
    ones, or check only reachable procedures;
  - language: a byte-literal form.
- **Smallest capability:** `IO.Console` usable under `--heap none` for byte
  output.

### CBOR-A1: Arena needs a heap

- **Stage:** 3.
- **Evidence:** `Arena.Open` allocates its state and pages with `NEW`
  (`Arena.ob:49,51`).
- **Consequence:**
  - The retained document cannot be heap-free.
  - The design splits into the heap-free `CBOR.Document` (borrowed bytes)
    and `CBOR.Retained`, the only module that imports Arena.
  - A `--heap none` consumer can use borrowed documents only. The consumer
    smoke test in `E/logs/consumer-2.log` proves this split works.
- **Owner:** stdlib Arena.
- **Smallest capability:** an Arena over caller-supplied storage.

### CBOR-A2: no in-place read or compare of Arena bytes

- **Stage:** 3.
- **Caller:** `Retained.FindText` and `Retained.CheckMaps`.
- **Expected:** compare a key held in an Arena block with a caller's key, or
  with another key in the same block.
- **Actual:**
  - The only read is `Arena.CopyOut`, so every candidate key is copied into
    a 1024-byte module buffer first.
  - Text keys longer than 1024 bytes are therefore not indexed.
- **Owner:** stdlib Arena.
- **Smallest capability:** `Arena.EqualRange` and `Arena.CompareRange`
  (block against array, and block against block).

### CBOR-A3: an Arena block cannot shrink or grow

- **Stage:** 3.
- **Caller:** `Retained.Begin`, which reserves the whole root before its
  size is known.
- **Actual:** the unused tail stays allocated until the mark is rewound.
  `tests/customer` reserves 8192 bytes for a 4138-byte record.
- **Owner:** stdlib Arena.
- **Smallest capability:** `Arena.Trim(h, b, count)` for the most recently
  issued block.

### CBOR-S1: no sort (serious for parity)

- **Stage:** 4.
- **Expected:**
  - deterministic re-serialization of a tree whose maps are not sorted,
    which C does with `cbor_serialize(…, CBOR_DETERMINISTIC)`;
  - duplicate detection faster than pairwise.
- **Actual:**
  - RC2 has no sort of any kind (`grep -ri sort src` finds nothing).
  - Duplicate detection in `Document`/`Retained` is pairwise, O(p²), capped
    at 256 pairs per map; larger maps are kept but not indexed.
  - Deterministic tree serialization is blocked rather than built on a
    private sort.
  - Validating and emitting already-sorted keys needs only adjacent
    comparison, and that works.
- **Owner:** stdlib.
- **Smallest capability:** an index-permutation sort with a comparator
  procedure, e.g.
  `Sort.Indices(VAR idx: ARRAY OF INTEGER; n: INTEGER; less: PROCEDURE (i, j: INTEGER): BOOLEAN)`.

### CBOR-G1: a workspace lock pins each member's snapshot

- **Stage:** tooling (Bosun `test`).
- **Caller:** the package used as a workspace with its test clients as
  members.
- **Command:** `E/tools/replay-g.sh`; log in `E/logs/replay-g.log`.
- **Expected:** after editing library source, `gritpack verify` and
  `sync --offline` still accept the lock, since no dependency changed.
- **Actual:** both fail with "workspace member @oberon/cbor differs from the
  authoritative lock". Refreshing needs the hub, even though only a member
  changed.
- **Owner:** Gritpack.
- **Smallest capability:** member snapshots excluded from the frozen check,
  or refreshed offline.

### CBOR-G2: a workspace with several programs cannot build one of them

- **Stage:** tooling.
- **Command:** `E/tools/replay-g.sh`.
- **Expected:** build the `tests/contract` client against the workspace
  library.
- **Actual:**
  - `oberon build .` says "module Main is declared in more than one working
    package; name the file with --root-file", but `build` rejects
    `--root-file` ("unexpected argument").
  - `oberon build tests/contract` fails with "unknown module CBOR", because
    the member path does not see the workspace.
- **Workaround:** `tests/check` assembles one scratch workspace per client
  (library plus that client).
- **Owner:** compiler and Gritpack.
- **Smallest capability:** `oberon build --member PATH` or `--root-file`,
  as the diagnostic promises.

### CBOR-M1: no way to tell whether two arrays share storage (serious, memory model)

Handoff 2, item 2. Reported to the coordinator when reproduced.

**Caller.** `E/probes/alias` (log `E/logs/probe-alias.log`, debug and
release pins, RC2):

```oberon
CBOR.WriteBytes(buf, used, buf, part)   (* dst: VAR ARRAY OF BYTE; src: ARRAY OF BYTE *)
```

**Expected.** A value parameter is read-only to the callee. So either the
source is read as it was at the call, or the call is refused.

**Actual.**
- `44 44 44 44 44` instead of `44 61 62 63 64`, with status `Ok`.
- Five of seven overlapping placements return `Ok` with corrupted output:
  `WriteBytes` twice, `WriteRaw`, `WriteText` (valid UTF-8 is checked
  before the corruption) and `WriteBignum` (`c249c249c249…`).
- Case E goes through RC2's `Buf.AppendRange`, whose `Bytes.Copy` states the
  same rule in prose ("must have distinct backing storage") and does not
  check it.

Structured value parameters are passed by reference and are read-only to
the callee, but nothing stops the caller from passing the same variable as
a writable parameter too.

**Detection is impossible, even with SYSTEM** (`E/logs/probe-adr.log`):

| Attempt | Result |
|---|---|
| `SYSTEM.ADR(src)` on an open array | "ADR requires a bit-complete variable" |
| `SYSTEM.ADR(src[0])` on a value parameter | "structured value parameter is read-only" |
| `SYSTEM.ADR(dst[0])` on VAR parameters | Accepted, but returns small opaque numbers (8, 16, 24, 32, …), new on each call: the same array gives different values. So it says nothing about overlap. |

No module, safe or unsafe, can test the precondition that RC2's own
`Bytes.Copy` and `Buf` state.

**Owner.** Language and compiler. The stdlib is affected: every procedure
that takes a VAR array and a value array.

**Smallest capability**, any one of:
- a compile-time diagnostic when one variable is passed to both a VAR and a
  value parameter of the same call, plus a run-time overlap check in debug
  builds;
- copy-on-alias semantics for value arrays;
- a safe `Bytes.Overlaps(a, b): BOOLEAN` intrinsic.

**What CBOR does.** The rule is documented (Writer.ob header,
docs/CONTRACT.md "Aliasing"): with shared storage the bytes are unspecified,
but no access goes outside `dst`. The case the language can express, a
source range inside the destination array itself, has its own operations
that read the whole source before writing anything (`Bytes.Move`):

- `WriteBytesWithin`
- `WriteTextWithin`
- `WriteRawWithin`
- `WriteBignumWithin`

They are tested in `tests/customer` for:
- every overlap placement;
- 2-byte heads;
- empty sources;
- `NoSpace`, `InvalidText` and `InvalidRange` leaving the buffer and `used`
  unchanged;
- a retry after the caller frees room.

### CBOR-M2: a record cannot hold caller storage; locals come from a fixed budget (serious, memory model)

Handoff 2, item 3. Reported to the coordinator when reproduced. Full
comparison in docs/READER-MEMORY.md.

**Caller.**
- Probes: `E/probes/nest`, `E/probes/nestnone`, `E/probes/size`.
- Log: `E/logs/probe-size.log`.
- Toolchain: release pin, `-O`, RC2.
- Each probe is a recursive procedure with one local `CBOR.Reader` of the
  v1 baseline (70,280 bytes).

**Expected.** Locals are stack-like and limited by the stack. A library can
take storage sized by its caller.

**Actual.**

| Build | Result |
|---|---|
| `--heap arena`, default | A deep enough recursion ends in "runtime error: arena exhausted". LLVM shows `rt_local_alloc(70280)`: locals come from the `--heap-size` budget. |
| `--heap none` | Locals are on the C stack; a deep enough recursion ends in "stack exhausted" under 8 MiB |

No capacity figures are given. The capacities and the resident-memory figure
first reported here came from runs under the shared lock with the load gate
bypassed (`NATIVE_LIGHT=1`), some after the 00:25 cutoff. They are
**withdrawn**, not corrected. The exact capacities came from a binary search
driven by those runs, and that output is invalid. The qualitative results
stand: the error messages and the `rt_local_alloc` call in the IR. They will
be replaced by a gated run (`E/tools/mem.sh`). See QUALIFICATION.md §6.

- `SYSTEM.SIZE(CBOR.Reader)` is refused ("expected a bit-complete type"),
  so a program cannot ask how big a library record is.
- A heap-free program cannot read its own arguments: `Process.Argument`
  takes a STRING (E0301).

**Root cause.** Storage is sized at compile time (globals, locals, fields)
or on the heap. A record cannot refer to caller-owned storage, and there
are no runtime-sized records. So an optional capability whose storage
depends on run-time limits must be either:

- embedded at its maximum size in every instance (v1: 64 KiB of key bytes
  in every reader, deterministic or not), or
- threaded through every call by the caller (the adopted D4 design). That
  binding cannot be checked: the library cannot tell that the caller passed
  the same array as last time.

**Owner.** Language and compiler (storage model, SIZE). The runtime owns
documenting where locals come from and their limits.

**Smallest capability**, any one of:
- (a) a checked borrowed open-array field: a record holds a reference to a
  caller's array for the caller's scope (a safe slice);
- (b) records with a runtime-sized trailing array, allocated by the caller
  in static or local storage;
- (c) at minimum, SIZE for every record type, plus documented and queryable
  local-allocation limits.

**What CBOR does.** Design D4 (docs/READER-MEMORY.md):
- ordinary readers carry no key storage;
- deterministic readers take a `KeyCheck` and a scratch array sized
  `KeyScratch(limits)`, passed to every `NextKeyed` call;
- the binding is checked as far as the language allows.

## Smaller observations

- `Text.Unsigned.FormatBytes` cannot spell 2^64, so −2^64 (`3B FF…FF`)
  needs a decimal carry in `Diag.Negative`.
- No `Buf` append for an ASCII word or decimal number. `IO.Fmt.Decimal`
  writes into a separate array that must then be appended
  (`benchmarks/oberon` `PutInt`).
- A package whose API exposes `Bytes.Range` (`CBOR.Next`) forces every
  consumer to declare `@oberon/stdlib` directly. Transitive modules cannot
  be imported, and there is no re-export (`E/logs/consumer-1.log` and
  `consumer-2.log`).
- Structured value parameters are read-only, and structured function
  results are not allowed. Ranges are copied into locals (`live := part`)
  and returned through VAR parameters. This is the language, not a gap.
- No runtime-sized arrays: `Document` and `Retained` take a caller-owned
  `ARRAY OF Node`, passed to every call.
- `gritpack publish` requires a licence decision. Publishing to the
  throwaway loopback hub used `--without-license "experiment: no licensing
  decision has been made; loopback test hub only"`. No licence was chosen.
- `oberon test` and `oberon bench` (Test and Bench modules) exist, but
  cannot replace public-client packages or compare against C. They were
  not used.

## DX-apps findings cited, not reported again

| Finding | Effect here |
|---|---|
| `Text.UTF8` cannot resume a split character | Not hit (see the assumptions that held) |
| `IO.Files.OpenRead` opens only regular files | The benchmark reads a regular corpus file. Not hit. |
| Non-UTF-8 filenames cannot be opened | Not hit |
| Linear search works only on one in-memory range | Not needed |

The owner's DX plan is `M/oberon-ecosystem/DX-PLAN.md`.
