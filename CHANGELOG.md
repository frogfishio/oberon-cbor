# Changelog

## 1.0.1

- Works with every later 1.x of the standard library. 1.0.0 asked for exactly 1.0.0 of it, so a project could not take a newer
  one. The code has not changed.

## 1.0.0

- The first version.
- `CBOR.Document`: a document as one value. Read it by path, change it, build it, load and save files, and show it in the diagnostic
  notation of RFC 8949. It always writes the deterministic form.
- `CBOR.Sequence`: files of many values, one after the other, RFC 8742. Writing one makes a new file in the place of the old one;
  no call appends to a file yet.
- `CBOR`: a reader that gives one event after the other and a writer into your own array, without a heap.
- `CBOR.Diag`: CBOR as text for people, without a heap.
