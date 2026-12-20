# Parity with the C reference

The reference is `libcbor8949` 0.1.3 at
`9e85f7f9b606f9ecb372ff1d3cdad5308ddcf5c8`. It was built out of tree as a
separate test oracle; its tree has 0 dirty files, and its identities are in
`E/oracle/c/identity.txt`. Every public operation of `include/cbor.h` is
listed here by behaviour. `E` is `M/.stdlib-work/fix/CBOR`. No C source,
harness or fixture is part of this package.

Status values:

- **passed**: covered by a test that compares against the RFC, the
  independent oracle or C, and that test passes;
- **blocked**: needs a missing RC2 capability (DX.md ID given);
- **deferred**: possible on RC2 but not built in this experiment;
- **n/a**: no counterpart is needed in Oberon;
- **untested**: built but no test covers it.

## Cross-check on identical inputs

`E/oracle/c/crosscheck.py` runs all 1473 cases of `tests/cases.py` through C
`cbor_validate`, `cbor_parse`, `cbor_serialize` and `cbor_diag`. Profiles
map to C flags as follows:

| Profile | C flags |
|---|---|
| bounded, full | `CHECK_UTF8` |
| strict | `PREFERRED` |
| det | `DETERMINISTIC` |
| detlf | `DETERMINISTIC` + `LENGTH_FIRST` |
| seq | `SEQUENCE` |

The Oberon runner agrees with the oracle on every case, so the oracle stands
in for Oberon here. Result (`E/evidence/crosscheck-c.json`):

| Class | Cases | Meaning |
|---|---|---|
| Both accept | 884 | |
| Both reject at the same offset | 460 | The C error matches the Oberon status in every pair, e.g. NotMinimal ↔ "not preferred serialization", Truncated ↔ "unexpected end of input" |
| profile | 104 | Oberon `Unsupported`: the bounded and strict profiles switch off indefinite lengths, floats or simple values, which C cannot switch off |
| limit | 18 | Oberon `TooDeep`, `TooMany` or `TooLarge` under a budget C does not have (items, payload, root, key bytes; depth 32 against C's 128) |
| key-offset | 7 | Deterministic key failure: Oberon reports the key's first byte, C the byte after it. Deliberate (docs/CONTRACT.md step 14). |
| Unexplained | **0** | |
| Diagnostic notation identical | **884 / 884** | |

The first cross-check run found one real defect in this library: CBOR-D3,
non-preferred bignums. It is fixed.

## Operations

| C operation | Oberon | Status | Evidence / note |
|---|---|---|---|
| `cbor_version`, `cbor_strerror` | Status constants in `CBOR`, `CBOR.Document` | n/a | No status→text procedure. Writing names without byte literals is costly (CBOR-H1). |
| `cbor_utf8_valid` | `Text.UTF8.Validate` (RC2) | n/a | |
| `cbor_half_to_double`, `cbor_float_to_double` | `AsDoubleBits` (any width → exact binary64 bits) | passed (bits) | Differential floats; Appendix A |
| `cbor_double_to_half`, `cbor_double_to_float` | Private `Narrow`/`Fits`; used by `WriteDoubleBits` | passed (bits) | Shortest-float re-encoding |
| Same, on `double`/`float` values | — | blocked | CBOR-F1 |
| `cbor_encoder_init` (fixed buffer), `_error`, `_len` | `Write*` on `ARRAY OF BYTE` + `used` | passed | Atomic column; contract NoSpace |
| `cbor_encoder_init_dynamic`, `_take`, `_destroy` | — | n/a | No runtime-sized arrays in Oberon-07z. Callers size the array. |
| `cbor_encode_head` | `WriteHead` (shortest only) | passed | Re-encode column |
| `cbor_encode_uint`, `_negint`, `_int` | `WriteUInt64`, `WriteNegative`, `WriteInt` | passed | Widths group; −2^64 |
| `cbor_encode_bytes`, `_text`, `_cstr` | `WriteBytes`, `WriteText` | passed | Difference: `WriteText` refuses invalid UTF-8 (`InvalidText`) |
| `cbor_encode_*_indef`, `cbor_encode_break` | `WriteIndefinite`, `WriteBreak` | passed | Appendix F indefinite re-encoding |
| `cbor_encode_array`, `_map`, `_tag` | `WriteArray`, `WriteMap`, `WriteTag` | passed | |
| `cbor_encode_simple`, `_bool`, `_null`, `_undefined` | `WriteSimple`, `WriteBool`, `WriteNull`, `WriteUndefined` | passed | Simple-value cases |
| `cbor_encode_float16_bits` | `WriteFloatBits(2, bits)` | passed | |
| `cbor_encode_double`, `_float`, `_float32`, `_float64` on values | `WriteDoubleBits` / `WriteFloatBits` on bits | passed (bits); blocked for REAL | CBOR-F1 |
| `cbor_encode_bignum` | `WriteBignum` | passed | `tests/customer`: 7 checks against RFC Appendix A rows |
| `cbor_encode_raw` | `WriteRaw` | passed | Used by `Document.Write` |
| `cbor_decoder_init`, `_next` | `Reset`, `Next` | passed | 1473 cases × every truncation and split. Resumable across fragments, which C's decoder is not. |
| `cbor_decoder_skip` | — | deferred | Skip one item. Callers count `ev.depth`. |
| `cbor_decoder_at_top`, `_offset` | `Depth(r) = 0`, `Offset(r)` | passed | |
| `cbor_validate` | `Next` until `End` | passed | Cross-check above |
| Flag `CBOR_SEQUENCE` | `Sequence` | passed | `seq` cases |
| Flag `CBOR_CHECK_UTF8` | Always on; `RawText` turns it off | passed | Text group |
| Flag `CBOR_PREFERRED` | `Strict` (shortest heads, preferred bignums) | passed | |
| Flag `CBOR_DETERMINISTIC` | `Deterministic` | passed | |
| Flag `CBOR_LENGTH_FIRST` | `LengthFirst` | passed | |
| Flag `CBOR_ZERO_COPY` | `Document` Borrowed mode | passed | `tests/customer` borrowed checks |
| Flags `CBOR_ALLOW_DUPLICATE_KEYS`, `CBOR_ALLOW_INVALID_UTF8` | `RawText` for text. The reader allows duplicates unless `Deterministic`; documents always check. | passed / difference | Documents have no allow-duplicates switch |
| `cbor_set_allocator`, `cbor_alloc`, `cbor_free` | — | n/a | Caller arrays, or `Arena` (`Retained`) |
| `cbor_parse`, `cbor_parser_parse` (tree) | `Document.Add` per event (Borrowed); `Retained.Add` (copied into an Arena) | passed | `tests/customer`; benchmark `tree` |
| `cbor_parse_prefix` (one item of a sequence) | `Next` with `Sequence` plus one document per root | untested | No client builds documents from a sequence |
| Duplicate keys in the data model (`cbor_parse`) | Integer keys by value, text keys by bytes; other key kinds → `NotIndexed` | partial | C also equates bignums with integers and compares arrays, floats and maps as keys. Not built: needs data-model equality. |
| `cbor_item_get_uint64`, `_int64`, `_bool` | `AsUInt64`, `AsInt`, `AsBool` (`Document.Get` gives `arg` and `kind`) | passed | Contract; customer |
| `cbor_item_get_double` | `AsDoubleBits` | passed (bits); blocked for REAL | CBOR-F1 |
| `cbor_item_is_null`, `_is_undefined` | `kind = Null` / `Undefined` | passed | |
| `cbor_array_get` | `Child(r, i)` (walks i siblings), `First`/`NextSibling` | passed | Benchmark `lookup` |
| `cbor_map_get_int`, `cbor_map_get_cstr` | `FindInt`, `FindText` (`Retained.FindText`) | passed | Customer; benchmark |
| `cbor_map_get` (any key) | — | deferred | Integer and text keys only |
| `cbor_new_*`, `cbor_array_push`, `cbor_map_add`, `cbor_map_set`, `cbor_item_free`, `cbor_item_clone` | — | deferred | A mutable tree would need a heap and NEW (possible). The documents here are read-only indexes. To edit, re-encode with the writer (contract client: edited re-encoding equals the oracle bytes). |
| `cbor_item_equal` | — | deferred | Data-model equality |
| `cbor_item_check_tags`, flag `CBOR_CHECK_TAGS` | — | deferred | RFC 8949 §5.3.2 tag validity. The reader checks only preferred bignums under `Strict`. |
| `cbor_serialize` (preferred) | `Document.Write` | passed | Customer (equals input; atomic NoSpace); benchmark `serialize` checksum |
| `cbor_serialize` with `CBOR_DETERMINISTIC` on unsorted maps | — | **blocked** | CBOR-S1: no sort in RC2 |
| `cbor_serialize` with `CBOR_CANONICAL_NAN` | — | deferred | `Write` keeps NaN bits exactly |
| `cbor_diag`, `cbor_diag_alloc` | `Diag.Render` | passed | 884/884 identical to C. 1473 cases against the oracle (diag column). 76/81 RFC Appendix A rows identical; the other 5 are deliberate (bignum value notation, `\u` escapes). |
| Flag `CBOR_DIAG_ASCII` | — | deferred | |
| Flag `CBOR_DIAG_INDICATORS` | — | deferred | |
| Max depth 128 (≤ 256) | `MaxDepth` 64, default 32 | difference | Fixed-size frame arrays. Raising the constant is enough. |

## Beyond C

| Oberon operation | Status | Evidence / note |
|---|---|---|
| Resumable reading with explicit budgets (items, payload, root, key bytes) | passed | Every truncation and split column; limits group |
| `CBOR.Keys`: checked emission of caller-sorted deterministic maps | passed | `tests/customer` keys checks |
| `ReadUInt64` | passed | Customer |
| Exact original spans (`Span`, `CopySpan`) and stale references | passed | Customer |
| Arena-retained documents with rewind and reuse | passed | Customer |
