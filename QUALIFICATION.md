# CBOR 0.1.0 qualification

**Technically accepted by Astra · 2026-12-20 UTC.** I verified all 34 paired executable identities, including independent differential checks, ownership regressions and restored cases. The external RFC text is a test input only and excluded from the candidate. Any future redistribution of that input requires separate provenance review. [Accepted capsule and integration checks](evidence/stream/accepted/). Publication requires separate authorization.

The final capsule and
consumer results appear in the final installation section below.

The candidate packages the existing reader, writer, borrowed document, retained
document and diagnostic facilities with exact `@oberon/stdlib =1.0.0`.
[The prior RC2 qualification](evidence/archive/QUALIFICATION-original.md),
[tests](evidence/archive/tests), [baseline inventory](evidence/archive/inputs.sha256),
and existing evidence are historical records and remain preserved.

The [installed public consumer](examples/Main.ob) writes `[1,2]`, reads one
byte at a time, copies each event into a retained document, reuses scratch,
checks exact bytes, resets the arena and verifies Retained returns Stale. It
then releases the arena. This tests its assumption that the caller can retain
an owned document without retaining the input chunk. It uses an allocating
heap and direct stdlib dependency; the installed run passed as recorded below.

## Provenance and release boundary

The first-party MIT text follows the stdlib notice, as approved for this batch.
No copyright or license notices were found in package source or test code by a
text scan; this is not a complete provenance audit. The test-only Python oracle
states it was written from RFC 8949 and the local contract and extracts Appendix
A/F data from an externally supplied RFC text. The RFC text and C reference are
not bundled in this package. Third-party terms and provenance of supplied test
inputs remain a review item; do not infer a license for them from the package
license. Publication requires separate authorization.

## Pattern disposition

The installed caller uses [live prefix](../oberon-ecosystem/patterns/bytes.md#1-live-prefix) and [keep on escape](../oberon-ecosystem/patterns/lifetimes.md#4-keep-on-escape): it passes a bounded
input range and copies each event before scratch reuse. The retained document
uses caller-owned arena storage and stale checking after reset. Existing
`tests/customer` exercises fragmented records, failed builds and arena rewind.
No new handbook pattern is proposed; the current consumer and ownership replay exercise the existing designs.

Terra dist authored distribution and the example; Terra runner owns automation.
Astra independently ran the profile, differential, mutation, installation
and frozen restore checks below; final technical acceptance remains Astra’s decision.

## Published-input baseline in progress

Astra verified the published stdlib source capsule SHA-256
`2a319118fa7d03727de170a5d325b6a0bd64a717c2fd8850b1ff6605045effc8`,
the installed stdlib files and the published compiler. The external RFC input
used by the test-only oracle has SHA-256
`f1164a5b31a39350ad46abe29b83575eb933ca6c45366989c118b6b1058a214a`
([pins and gate record](evidence/stream/cbor.pins.log)). It is an identified
external test input, not a file bundled in this package.

The legacy contract and trace clients passed debug and optimized. The
differential trace reported 1,689 cases and zero failures. The original customer
client failed to compile because an existing `CONST` declaration followed
procedures; it was corrected in the test by moving the declaration, then the
customer passed debug and optimized. The original failure and corrected logs
are retained. The initial heap-free probes incorrectly combined `--heap-stats`
with `--heap none`; the compiler refused that setup. A later core-client syntax
probe also failed and is being corrected. These are not passing heap-free
evidence or compiler defects. See the `cbor.legacy*` logs and gate JSON in
[evidence/stream](evidence/stream/). Subsequent matrix, controls and installation results are recorded below.

## Runner comparison and installation

Astra ran eleven Bosun/legacy pairs: contract, customer, trace, wrong-oracle
and core in debug and optimized, plus core under optimized `--heap none`. All paired
executable digests matched ([parity matrix](evidence/stream/parity.json)); the
wrong control uses the legacy trace executable and separate outcome log. Both
differential profiles checked 1,689 cases with zero mismatches; each negative
control produced exactly one mismatch, `A00-full`. The core heap-free run
passed after correcting the initial fixture syntax. These results are local
unsigned observations; the mutation evidence is recorded separately below.

For a source checkout, set absolute paths `compiler`, `stdlib` and `rfc` to
the pinned compiler, verified stdlib source tree and externally supplied RFC
text, then run one gated unit with a fresh scratch per suite and profile:

```sh
bosun test compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=trace profile=debug
```

The trace task invokes `python3 -I -B tests/run.py --runner ABS_TRACE --rfc
"$rfc" --report ABS_REPORT`. The same client with `--negative-control` must
report exactly one designated mismatch. No RFC text is shipped.

The first licensed capsule, before the final README instructions, had SHA-256
`bf5e64c25ece94a4beb37e48050a3a248dcc0e0660fe706ddbbc94a29dff964e`.
Astra ran local clean install and frozen restore with the exact pinned stdlib:
19 and 16 steps passed respectively, with one GET for each capsule per run.
All 11 CBOR installed files, locks and executables matched. Both examples
returned zero and reported zero live records; executable SHA-256 was
`4cd55ccf4ba0161820de8304d25a1a6d2df962eb0614905e9e5e226d87d097b0` and
[historical consumer lock](evidence/stream/pre-final-readme/consumer.lock) SHA-256 was
`62cf876d9fe29e8831fc2a298e80d720b247642437cc8e3755fff588f5f9c997`.
The final README changed after this run; the later final-byte installation
and restore are recorded below. The local fixture does not establish
public registry availability.

## Mutation and restoration replay

Astra ran each isolated implementation mutation through Bosun and the
comparison-only legacy driver in debug and optimized; `writer-exact` and
`node-limit` also ran optimized `--heap none`. All 14 paired executable
digests matched and failed at the targeted observation below. Nine restored
pairs matched and passed. With the 11 clean and wrong-control pairs, all 34
paired binary comparisons are retained in [paired results](evidence/stream/paired-results.json).
Logs, reports, isolated source diffs and gate JSON are adjacent.

| Fault | Suite | Intended observation |
|---|---|---|
| reader-width | trace | Indefinite head width regression changes trace, layout and truncation |
| writer-exact | core | Exact-fit refusal triggers client exit 47 |
| node-limit | core | Premature node exhaustion triggers client exit 49 |
| retained-stale | customer | Retired storage `Get is Stale` and reset checks fail |
| d4 | customer | 257-pair map incorrectly indexed assertion fails |
| d5 | trace | `D-nested-key-dup` committed-depth layout differs |

No build failure or wrong-oracle control counts as mutation detection. For each
profile run one gate unit per command, with fresh `scratch`, and matching
`compiler`, verified local `stdlib` and external `rfc` absolute paths:

```sh
bosun test compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=core profile=heap-free
bosun mutate compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=core profile=heap-free fault=writer-exact
bosun test compiler="$compiler" stdlib="$stdlib" rfc="$rfc" scratch="$(mktemp -d)" suite=core profile=heap-free
```

Run `reader-width` and `d5` with `trace`; `writer-exact` and `node-limit`
with `core`; `retained-stale` and `d4` with `customer`. Each uses debug and
optimized; core mutations additionally use heap-free. The trace runner invokes
`tests/run.py --runner ABS_TRACE --rfc ABS_RFC --report ABS_REPORT` with
Python 3. The wrong control adds `--negative-control` and must identify only
`A00-full`. The original and comparison-only legacy runners are archived;
the active Python wrapper path was retired after parity. Astra independently
replayed the archived `legacy-one.sh` core heap-free case; see `cbor.archive`
log and gate record.

## Final installation

The final capsule SHA-256 is
`12ba40545edbaa5a81552cc6267401a73dd384fcb08475733bbd02b4b955daa9`.
Astra repacked after the README change and ran clean install and frozen restore
against a local read-only hub with pinned stdlib. Install passed 19 steps and
restore 16, with one GET per package per run. All 11 installed CBOR files,
stdlib, locks and executables matched. Both examples passed with zero live
records and executable SHA-256
`4cd55ccf4ba0161820de8304d25a1a6d2df962eb0614905e9e5e226d87d097b0`.
The final [consumer lock](evidence/stream/consumer.lock) SHA-256 is
`aca83d2f7bef74e2060de55b284568e408d758258ec14acbe2fdf4f14279a90b`.
`cbor2` logs and gate records are retained. The [current input inventory](evidence/stream/inputs.sha256)
includes product, tests and example, excluding evidence, runtime caches and
this record. Local fixture results do not establish public availability.
