# Claude handoff · migrate CBOR to frozen stdlib RC3

Own oberon-cbor only. Preserve concurrent work and the old qualification evidence.
Use [the compiler handoff](../../oberon/validation/rc2/STDLIB-HANDOFF.md),
[RC3 evidence](../../oberon/validation/rc2/RC3.md) and the
[build 244 hashes](../../oberon/validation/safety/BUILD-244.md).
Keep RC3 immutable. No public upload or compiler edits.

1. Change all five authored gritpack.toml dependencies to exact
   `"@oberon/stdlib" = "=1.0.0-rc.3"` together. Check the package root,
   tests/contract, tests/customer, tests/trace **and benchmarks/oberon**.
   Audit Bosun, scripts and current docs for stale instructions. Preserve
   historical measurements. Never edit installed packages or generated workspaces.
2. Verify [the 101-file capsule](../.stdlib-work/reviews/codex-rc3/stdlib.capsule)
   SHA-256 `261a036d22af1a659c9d9e9a3b40225646e9d2a5e80c718619664f2a4b13ba86`
   and payload `3d4e6fe5576234bdc03a518243ac35a084cbe00c4362feba833e22f103b0a711`.
   Use Gritpack 1.2.89+build-1354 and a private loopback hub. Pin the tool
   on PATH for compiler subprocesses. Regenerate tracked locks with Gritpack.
   Capture per-client locks in evidence. Do not commit generated caches.
3. For every graph, install from the hub into a clean project with empty
   package storage, save the lock and package digests, then restore from
   the unchanged lock with frozen resolution into a second clean environment.
   Verify the lock is byte-identical and the installed stdlib matches the
   approved capsule. Distinguish cold restore using the hub from a separate
   offline replay with the required cache. No stdlib workspace substitution.
   Show a mismatched pin fails frozen resolution without rewriting the lock.
4. Use both build 244 binaries in oberon/target/closure-6a37e21/target,
   default and -O. Run tests/check with isolated CBOR_WORK, OBERON,
   GRITPACK, GRITPACK_SYNC_ARGS and CBOR_BUILD_FLAGS. Verify the actual
   frozen install is used by each build. Exercise contract, customer and
   trace with 1,689 comparisons per configuration, 6,756 total, and one
   planted mismatch caught per configuration. Retain the five CBOR-M1
   observations separately and use Within for intentional overlap.
   WithinCap already resides in the opening CONST section. Build and
   smoke-test the benchmark client without timing on Victus.
5. Use the current host gate per native unit. Record deferred and unjudged
   separately. Return the five manifest diffs, locks, platform, heap, compiler,
   tool and result hashes, restore commands, Bosun results and any blockers.
   Keep upstream RC3, RC4 work and the compiler checkout unchanged.
