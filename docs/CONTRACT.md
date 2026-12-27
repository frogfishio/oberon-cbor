# @oberon/cbor contract

The first form of this contract was written before the code; it was extended
later. The independent oracle (`Model` and `Show` in `tests/trace`) implements
this text, not the code of the library. Expectations always come from the oracle
or from RFC 8949, never from the implementation.

## Reader

`CBOR.Next(VAR r, data, VAR remaining, final, VAR ev): INTEGER` reads one
event from `data[remaining.start ..+ remaining.count]`.

- It never allocates and never keeps `data`. It never returns part of an
  event.
- An event is one head. For a definite string or chunk, the payload belongs
  to the same event.
- On `Ready`, the event's bytes are consumed from `remaining`. Every other
  result leaves `remaining` unchanged.
- `NeedMore` (input ends inside an event and `final` is FALSE) changes
  nothing. The caller may move the unread bytes, append more and call again.
- `End`: the root is complete and no bytes follow. With `Sequence`, `End`
  means every item is complete.
- A failure is sticky. Later calls return `InvalidState` until `Reset`.
  `ErrorAt(r)` gives the stream offset.

Deterministic reading. Key order is checked after the caller may have
discarded the input, so earlier keys are kept: the one before in every open
map, and the one being read. That is at most `(depth + 1) × keys` bytes. A
record cannot refer to an array of the caller, and inside the reader it
would be 64 KB in every reader, so the caller passes it with each call:

- `Reset(r, limits)` starts an ordinary reader. It refuses limits with
  `Deterministic`.
- `ResetKeyed(r, k, scratch, limits)` starts a keyed reader. It binds a
  `KeyCheck` and a scratch array of at least `KeyScratch(limits)` =
  `(depth + 1) × keys` bytes. It refuses a shorter array.
- A keyed reader is read with
  `NextKeyed(r, k, scratch, data, remaining, final, ev)`, which has the same
  semantics as `Next`.
- `NextKeyed` gives `InvalidState` and changes nothing for a `KeyCheck` of
  another reader, a scratch array of another length, or a reader started
  with `Reset`. `Next` gives `InvalidState` for a keyed reader.
- The caller passes the same scratch array, unchanged, to every call of one
  stream. A different array of the same length is not detected.
- `InvalidRange` (bad coordinates) changes nothing.

Event fields:

| Field | Meaning |
|---|---|
| `kind` | `Unsigned`, `Negative`, `ByteString`, `String`, `Array`, `Map`, `Tagged`, `Boolean`, `Null`, `Undefined`, `Simple`, `Float`, `Break` |
| `arg` | Value, raw n of −1−n, length, count, tag number, simple value or raw float bits |
| `width` | Argument bytes |
| `indefinite`, `chunk` | Indefinite start; definite chunk of an indefinite string |
| `depth` | Open items that enclose this event. A chunk and a break are inside their indefinite item, so their depth is that item's depth + 1. A tag's content is inside the tag. |
| `offset` | Stream offset of the head |
| `size` | Head plus payload bytes |
| `head`, `payload` | Ranges in `data`. They are valid until the caller moves those bytes. |
| `closed` | Containers and tags this event completed: an empty definite array or map closes itself; a break closes its indefinite item; the last event of a container's last member, or of a tag's content, closes it, and every enclosing item completed by the same event is counted too |
| `complete` | This event completes a root |

Reader position:

- `Offset(r)` is the stream offset just after the last delivered event (0
  before any). An event that fails a check is not delivered, so it does
  not move the offset; `NeedMore` never moves it.
- `Depth(r)` is the number of open items after the last delivered event:
  the event's depth, + 1 if it opens an item (any array, map or tag head,
  or an indefinite string head; an empty definite array or map opens and
  closes itself), − `closed`.
- After `End`, `Offset(r)` is the length of the input and `Depth(r)` is 0.

### Check order

For each head, the first failing check decides the status. The offset is the
head's stream offset, except where noted.

| Step | Check | Status |
|---|---|---|
| 1 | Reserved additional information 28–30 | `Malformed` |
| 2 | Chunk of the wrong major type, or nested indefinite chunk | `Malformed` |
| 3 | Additional information 31: on major 0, 1 or 6, or a misplaced break | `Malformed` |
| 3 | Additional information 31 without the `Indefinite` policy | `Unsupported` |
| 4 | Head incomplete | `NeedMore` / `Truncated` |
| 5 | Two-byte simple value below 32 | `Malformed` |
| 6 | Float without `Floats`; undefined or other simple value without `Simples` | `Unsupported` |
| 7 | Under `Strict`: head not shortest | `NotMinimal` |
| 7 | Under `Strict`: a definite byte string of at most 8 bytes directly inside tag 2 or 3 (RFC 8949 §3.4.3) | `NotMinimal` |
| 7 | Under `Deterministic`: a float that a narrower width represents exactly | `NotMinimal` |
| 8 | Nesting beyond `depth` | `TooDeep` |
| 9 | Events beyond `items`, or declared members beyond the remaining budget | `TooMany` |
| 10 | Declared payload beyond `payload`, or declared size beyond `root` | `TooLarge` |
| 11 | Payload incomplete | `NeedMore` / `Truncated` |
| 12 | Text not UTF-8 (unless `RawText`) | `InvalidUTF8` |
| 12 | Under `Strict`: a bignum byte string with a leading zero byte | `NotMinimal` |
| 13 | Root size beyond `root`; deterministic key bytes beyond `keys` (offset: start of the outermost key) | `TooLarge` |
| 14 | Under `Deterministic`: a completed key is compared with the previous key of its map. The completing event is not delivered. | `OutOfOrder` / `Duplicate` |

Notes on the table:

- At step 14 the offset is the key's first byte.
- Bytes after a complete root (without `Sequence`) give `Trailing` at their
  offset.

### Policies and limits

| Flag | Effect |
|---|---|
| `Strict` | Shortest heads and preferred bignums |
| `Deterministic` | Implies `Strict`; preferred floats; bytewise key order without repeats (RFC 8949 §4.2.1); no `Indefinite` |
| `LengthFirst` | With `Deterministic`: §4.2.3 order |
| `Indefinite`, `Floats`, `Simples` | Accept those items |
| `Sequence` | RFC 8742 |
| `RawText` | Skip UTF-8 validation |

Profiles:

| Profile | Flags |
|---|---|
| `Defaults` (bounded) | None |
| `Full` | Indefinite, Floats, Simples |
| `Canonical` | Strict, Deterministic, Floats, Simples |

Default limits: depth 32 (at most 64), items 65536, payload 65536, root
1 MiB, keys 1024.

`items`, `payload` and `root` have no maximum. `ValidLimits` enforces two rules for `Deterministic`:

- `1 ≤ keys`, and `(depth + 1) × keys`, the size of the caller's scratch
  array, is an INTEGER;
- `Indefinite` is off.

`Reset` and `ResetKeyed` refuse invalid limits.

Two keys that RFC 8949 §5.6.1 calls equal are not found here if their
deterministic bytes differ: `0.0` beside `-0.0`, and a NaN beside the same NaN
with its sign set, alone or inside a key that is an array, a map or a tag. Such
keys need not follow each other, and the reader keeps only the previous key of
each map. `CBOR.Keys` compares in the same way. `CBOR.Document` finds
them, because it holds all keys of a map.

### More depth: the caller's stack

A `Reader` has room for 64 open items. `ResetWithStack(r, stack, limits)` and
`NextWithStack(r, stack, …)` keep more of them in an array of the caller, one
`Frame` for each. The depth may then be up to `LEN(stack)`. The check order and statuses are the same.
`Deterministic` is refused: its key state has 64 levels. A reader of one kind
gives `InvalidState` to the calls of the others and is unchanged.

## Writer

Every `Write*` appends to `dst` after `used`. It returns:

- `Ok`;
- `NoSpace`, with nothing written: `used` and every byte of `dst` are
  unchanged;
- `InvalidRange` for bad coordinates;
- `InvalidValue` for a value with no encoding (simple 24..31, or a kind that
  `WriteHead` or `WriteIndefinite` does not take);
- `InvalidUTF8` for text that is not UTF-8.

What the writer guarantees:

- Heads are always shortest.
- `WriteDoubleBits` writes the shortest width that keeps the exact bits,
  NaN payloads included.
- `WriteBignum` writes the preferred form: an integer when it fits.
- `WriteEvent` re-emits a reader event: its head canonicalised, its payload
  copied.
- `CBOR.Keys` checks caller-sorted map keys: one adjacent comparison per
  key. A key out of order is removed again.

Aliasing:

- `WriteBytes`, `WriteText`, `WriteRaw`, `WriteBignum` and `WriteEvent`
  take a source array. It must not share storage with `dst`, the rule of
  `Bytes.Copy` and `Buf` in the stdlib. The language gives no way to check this.
- With shared storage, the status is the one distinct arrays would give and
  nothing outside `dst` is touched, but the bytes written are unspecified.
- `WriteBytesWithin`, `WriteTextWithin`, `WriteRawWithin` and
  `WriteBignumWithin(VAR buf, VAR used, …, part)` take the source as a range
  of `buf` itself. Any overlap with the bytes being written is allowed:
  - the whole source is read before anything is written (payload moved
    first, then the head);
  - text is validated before anything is written;
  - every refusal leaves `buf` and `used` unchanged.

## Values

| Procedure | Behaviour |
|---|---|
| `AsUInt64` | Unsigned value |
| `AsInt` | FALSE outside INTEGER |
| `AsDoubleBits` | Exact binary64 bits of any float width |
| `AsBool` | Boolean value |
| `Length` | Bytes of a definite string or chunk, −1 for everything else |
| `ReadUInt64(data, VAR remaining, VAR value)` | Reads one major-0 item directly, with the reader's statuses (`WrongType` for another major type) |

## Diagnostic notation (CBOR.Diag, heap-free)

`Diag.Render(data, part, limits, VAR scratch, VAR dst, VAR used, VAR errorAt)` renders
every item under `limits` as RFC 8949 §8 notation. The spelling:

| Item | Spelling |
|---|---|
| Unsigned and negative integers | Decimal, including −2^64 |
| Byte string | `h'hex'` |
| Text string | Double quotes; `"`, `\` and bytes below 20H escaped (`\u00XX`); other bytes copied as they are |
| Indefinite string | `(_ chunk, ...)`, or `''_` / `""_` when empty |
| Array | `[...]`, or `[_ ...]` when indefinite |
| Map | `{k: v, ...}`, or `{_ ...}` when indefinite |
| Tag | `N(item)` |
| Simple values | `false`, `true`, `null`, `undefined`, `simple(N)` |
| Float | Shortest round-trip decimal: positional for decimal exponents −7 < x < 21, otherwise `d.ddde±x` with at least one fraction digit; `Infinity`, `-Infinity`, `NaN` (every payload) |
| Sequence | Items separated by `, ` |

On failure it returns the reader's status with `errorAt`, or `NoSpace`.
`used` is then unchanged.

Deliberate differences from RFC 8949 Appendix A:

- Bignums print as `2(h'…')`, not as their value.
- Non-ASCII text prints as UTF-8, not as `\u` escapes.

5 of the 81 Appendix A rows differ for these reasons.

## Differential trace format

`tests/trace` makes its own cases, each a policy and an input, and compares a line
of seven tab-separated columns for each of them: one from the library, one from the
oracle. `trace cases` prints the cases as lines `POLICY HEX`.

`POLICY` is a profile name with optional limit settings:

- name: `bounded`, `strict`, `full`, `det`, `detlf` or `seq`;
- settings: `,depth=N`, `items`, `payload`, `root` or `keys`.

The columns:

1. **trace**: one token per event, then `.` or `!Status@offset`. Tokens:

   | Token | Event |
   |---|---|
   | `uN` | Unsigned N |
   | `nN` | Negative with raw argument N |
   | `bL:hex`, `tL:hex` | Byte and text strings |
   | `b_`, `t_` | Indefinite strings |
   | `aN`, `a_` | Arrays |
   | `mN`, `m_` | Maps |
   | `gN` | Tag N |
   | `sN` | Simple and boolean values |
   | `fW:hex` | Float of width W |
   | `x` | Break |

2. **truncations**: for every prefix length k < n, `k:Status@offset` with
   `final` set.
3. **splits**: `ok` if every two-fragment split gives the same trace.
4. **re-encoding**: `WriteEvent` of every event, as hex, or `-` on failure.
5. **atomic**: `ok` if every write into every too-short destination wrote
   nothing.
6. **diag**: `Diag.Render` output, or `!Status@offset`.
7. **layout**: one token per delivered event, `offset+size:wWIDTH:dDEPTH:cCLOSED`,
   with `:r` appended when the event completes a root; then
   `=OFFSET/DEPTH`, the reader's `Offset` and `Depth` after the final
   status. The splits column also compares this column, so every split must
   give the same offsets, sizes, widths, depths, closings and completions.

Columns 2, 3 and 5 are `-` for inputs longer than 256 bytes. For
shorter ones the oracle expects `ok` in columns 3 and 5; it computes the others.
