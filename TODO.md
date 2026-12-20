# CBOR · current package scope

The existing implementation provides streaming events, bounded writer,
borrowed documents, arena-retained documents and diagnostics. The previous
reserved-package plan is preserved in `evidence/archive/TODO.md`. This record
separates implemented work from the remaining release gates.

- [x] Provide definite reader/writer operations, strict and deterministic
  policies, caller limits, exact offsets and atomic output refusals.
- [x] Provide UINT64 helpers and bounded document lookup; retain events into
  caller-owned arena storage when scratch must be reused.
- [x] Reproduce published-input profiles, differential cases, fragmentation,
  retained ownership, defects and mutation controls; preserve legacy parity.
- [x] Verify the exact licensed capsule, installed consumer and cold frozen
  restore with the local fixture.
- [ ] Resolve the provenance and applicable terms of the external test-only
  RFC text before considering release readiness.
- [ ] Defer the separate `CBOR.Real` candidate and compiler-dependent APIs;
  raw binary64 bit operations remain the current package interface.
- [ ] Do not add tag interpretation, networking or protocol-specific claim
  semantics to the CBOR core without a concrete consumer and approved scope.
