# Defects

This file lists defects found in this library, its test tooling and the
toolchain while building it. Gaps in RC2 that forced a workaround are in
DX.md. `E` is `M/.stdlib-work/fix/CBOR`.

Every library defect below is fixed. Each has a regression case, and a
planted copy of the defect was shown to fail that case.

## Library

| ID | Stage | Defect | Found by | Regression |
|---|---|---|---|---|
| CBOR-D1 | 2 | `WidthOf(31)` returned 8, so an indefinite head (`5F`, `9F`, …) waited for 8 argument bytes. Fragmented input stalled, and short final input was `Truncated` instead of the right status. | First differential run: 95 mismatches | Appendix F indefinite groups, every truncation |
| CBOR-D2 | 2 | `ValidLimits` required payload ≤ root, which made the oracle's small-root policies (`root=8`) invalid, and `Reset` asserted on them. The rule is not in the contract: each budget is checked on its own. | Differential run | Limits group |
| CBOR-D3 | 4 | Under `Strict`/`Deterministic` the reader accepted non-preferred bignums: tag 2 or 3 holding a byte string of at most 8 bytes, or one with a leading zero byte (RFC 8949 §3.4.3, required by §4.2.1). Smallest input: `c240` (det). | C cross-check (generated case `G167-s20261218-det`, C `not preferred serialization@38`) | `bignums()` group: 16 inputs × 4 profiles |
| CBOR-D4 | 3 | `Document.CheckMap` skipped the duplicate check for maps over 256 pairs, but left them marked indexed. `FindInt`/`FindText` then answered on a map whose keys were never checked for duplicates. | Code review while writing `Document.Write` | `tests/customer` "257-pair map is kept but not indexed". Mutant: `E/logs/mutation-d4.log` |
| CBOR-D5 | 2 | After a deterministic key failure, `Depth(r)` had already counted the containers closed by the undelivered event (input `a2 a10102 00 a10102 …`, det: `Depth` 1 where the last delivered event leaves 2). `Offset(r)` was right: the reader position was not committed as one. | New layout column (handoff 2, item 1): `D-nested-key-dup` layout, `=7/2` expected, `=7/1` actual (`E/logs/i1/report.json`, baseline v1 runner) | `Depth` reports the depth committed with `consumed` at delivery (`r.level`); contract "Reader position". Suite: 1689 cases, 0 failures (`E/logs/i1/report2.json`). |

## Test tooling

| ID | Defect | Found by | Fix |
|---|---|---|---|
| CBOR-T1 | The `tests/check` negative control counted any non-zero exit as detection, so a Python crash (missing RFC file) was reported as "detected". | Mutation replay in a copy (`E/logs/mutation-1.log`, first run) | Requires exactly baseline + 1 reported mismatches |
| CBOR-T2 | The oracle read RFC 8949 from a fixed path relative to the monorepo, so the suite failed in any copy. | Same replay | `CBOR_RFC8949` overrides; documented in README and `tests/check` |
| CBOR-T3 | The runner output was split with `str.splitlines()`, which also splits on U+0085, U+2028 and similar characters inside rendered text. | Review when the diag column was added | Split on `\n` only (`tests/run.py`, cross-check) |

## Toolchain

| ID | Defect | Evidence | Owner |
|---|---|---|---|
| CBOR-X1 | `oberon build` suggests a flag it rejects: "module Main is declared in more than one working package; name the file with --root-file", then "unexpected argument '--root-file'". | `E/logs/replay-g.log` | Compiler. See DX.md CBOR-G2. |

## C reference (libcbor8949 0.1.3)

No defect was found. The 884 inputs both implementations accept get
identical diagnostic notation. Every disagreement on the 1473 cases is
classified in PARITY.md, and each is a deliberate profile, limit or
offset-convention difference.
