# Benchmarks

This compares Oberon and the C reference on identical in-memory data with
matched validation settings. There is no speed target.

## Corpus

`corpus.py` writes an array of 4000 customer records, encoded
deterministically by the independent oracle: 357055 bytes, SHA-256
`4c877199…ff6a5`. Record i is:

```text
{1: i, 2: "customer-NNNNN", 3: h'32 bytes', 4: 2^64-1-i,
 "tags": [i mod 24, 24 + i mod 200, 1000 + i], "tier": "gold"|"silver"|"bronze"}
```

That is 64001 items in all. Both programs read the file once, before any
timing, so no disk I/O is timed.

## Workloads

Each line is printed as `workload rep ns checksum`. `run.py` checks every
checksum against values derived from the corpus formula, never from either
implementation.

| Workload | Oberon | C | Checksum |
|---|---|---|---|
| scan | `Next` over the whole buffer, bounded policy | `cbor_decoder_next` loop, `CHECK_UTF8` | 64001 events |
| scan-det | `Next`, `Deterministic` | decoder, `CHECK_UTF8\|DETERMINISTIC` | 64001 |
| encode | Rebuild the corpus with `Write*` | Rebuild with `cbor_encode_*` into a fixed buffer | 1 = bytes equal the corpus |
| tree | `Document` borrowed index (no copy) | `cbor_parser_parse` with `ZERO_COPY`, reused parser | Oberon: 64001 nodes; C: 1 |
| lookup | Per record: `FindInt(1)` and `FindText("tier")`, iterating with `NextSibling` | `cbor_array_get`, `cbor_map_get_int`, `cbor_map_get_cstr` | Sum of ids + tier lengths = 8019332 |
| serialize | `Document.Write` (preferred) | `cbor_serialize_to`, fixed buffer, flags 0 | 1 = bytes equal the corpus |

Unmatched workloads are reported separately:

| Workload | Side | What it measures |
|---|---|---|
| validate | C only | `cbor_validate`, `CHECK_UTF8` |
| tree-copy | C only | Parse that copies strings |
| free | C only | Freeing the tree |

Oberon has no counterpart for `free`: the node array is reused.

## Method

- 31 repetitions. The first is dropped as warm-up.
- Reported per workload: median, interquartile range, minimum, throughput
  over the corpus size.
- Heap counters come from the Oberon binary's `--heap-stats`.
- Oberon: release pin, `-O` (Clang -O2). C: clang 18 `-O2 -DNDEBUG`, built
  out of tree.
- Runs only through the native gate: never 00:45–09:00, and only with load
  below 12 and 4 GiB free.

The Oberon client is `benchmarks/oberon` (a Gritpack package). The C client
and the run script live outside the package (`E/oracle/c/bench.c`,
`E/tools/bench.sh`), because they link the proprietary C library.

```sh
python3 benchmarks/corpus.py corpus.cbor 4000
python3 benchmarks/run.py --corpus corpus.cbor --reps 31 --out results.json \
    oberon=PATH/TO/bench c=PATH/TO/c-bench
```

Results and their identities are in QUALIFICATION.md.
