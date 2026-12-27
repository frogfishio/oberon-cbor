# Benchmarks

This measures the library on data in memory. `speed.sh` holds it to a [least speed](#least-speed).

## Corpus

`trace corpus` of `tests/trace` writes an array of 4000 customer records, encoded
deterministically by a program that does not use the library: 357055 bytes, SHA-256
`4c877199…ff6a5`. Record i is:

```text
{1: i, 2: "customer-NNNNN", 3: h'32 bytes', 4: 2^64-1-i,
 "tags": [i mod 24, 24 + i mod 200, 1000 + i], "tier": "gold"|"silver"|"bronze"}
```

That is 64001 items in all. The program reads the file once, before any
timing, so no disk I/O is timed.

## Workloads

Each line is printed as `workload rep ns checksum`. `summary` checks every
checksum against values derived from the corpus formula, never from the library.

| Workload | What it does | Checksum |
|---|---|---|
| scan | `Next` over the whole buffer, bounded policy | 64001 events |
| scan-det | `Next`, `Deterministic` | 64001 |
| encode | Rebuild the corpus with `Write*` | 1 = bytes equal the corpus |
| tree | `Document.Parse` | 4000 records |
| lookup | Per record: `IntOr("{1}")` and `TextOr("tier")`, iterating with `Next` | Sum of ids + tier lengths = 8019332 |
| serialize | `Document.Format` (deterministic) | 1 = bytes equal the corpus |

`Document.Parse` checks the whole input, copies it and sorts the keys of each map,
so that `lookup` does not search from the beginning.

## Method

- 31 repetitions. The first is dropped as warm-up.
- Reported per workload: median, interquartile range, minimum, throughput
  over the corpus size.

With `trace`, `bench` and `summary` built with `-O` from `tests/trace`,
`benchmarks/oberon` and `benchmarks/summary`:

```sh
trace corpus >corpus.cbor
bench corpus.cbor 31 | summary
```

## Least speed

`speed.sh` lets the same client do one workload many times, `bench scan 60`, and
measures its CPU time. No other program and no file is needed: the client makes the corpus itself.

MB of corpus for each second of CPU time, optimized, with Oberon 1.2.0 and 1.3.0:

| Workload | Mac, Apple silicon | Linux x86-64, 25 to 30 programs waiting | At least |
|---|---|---|---|
| scan | 32 to 40 | 15 to 23 | 4 |
| scan-det | 27 to 29 | 13 to 17 | 4 |
| encode | 49 to 55 | 27 to 35 | 8 |
| tree | 9 to 11 | 4 to 6 | 1 |
| lookup | 10 to 16 | 5 to 9 | 1 |
| serialize | 6 to 7 | 3 to 4 | 1 |

The minimum notices when something takes many times as long as before. It is so far below the measurements because a slower
computer, or a busy one, must not make it fail.
