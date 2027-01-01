# @oberon/cbor

What is planned and not done. What the library does belongs in its README.

- Let the caller choose how deep a reader, a key check and diagnostic notation
  may nest, with frames in storage the caller owns, instead of `MaxDepth`.
- Search and check the keys of a map of any size, and retained text keys of any
  length, instead of `MaxPairs` and `Retained.KeyBytes`.
- A REAL entry point for floats, if the standard library gains an exact
  binary64 bit cast. Floats are exact bit patterns until then.
- Tag interpretation and protocol rules stay out of this package: they belong
  in layers on top of it.

## Oberon Patterns

It follows the existing pattern for streaming readers: the caller owns the
buffers, and each call says whether it needs input, delivered an item or ended.
Stale references are refused by stamping each build, the pattern of handles
that outlive their storage.
