# What remains

- [ ] For 1.1: a call of `CBOR.Sequence` that appends to a file, `Append` beside `Create`. Until then a program copies the old values, as
  the README shows. Open is what holds when the program is stopped in the middle: a cut value at the end must not make the log unreadable.
- [ ] An index for looking up values without a heap. The first one, `CBOR.Index`, compared all keys in pairs and could not search a
  map of more than 256 entries, so it was left out of 1.0.0.
- [ ] `ResetWithStack` refuses `Deterministic`, because a `KeyCheck` is an array of 64 levels inside a record. An array of the
  caller for it would lift that. `CBOR.Document` checks the deterministic form in any depth.
- [ ] A call that puts the statuses of module `CBOR` in words. It has to stand in another module, because `CBOR` works without STRING.
- [ ] STOPGAP: `Encoded` in `src/CBOR/Document/Room.ob` is there because
  `Text.Encode` of the stdlib 1.0.0 takes about 0.6 us for each character, with
  Oberon 1.2.0 and 1.3.0. Remove
  it, here and in JSON.Document, when the stdlib is faster.
- [ ] The stdlib does not say that `Files.Replace` gives the new file the mode 0600
  and replaces a link. The README and `SaveFile` say it from a measurement on
  Linux and macOS.
- [ ] `IsUnsafe` escapes other characters in JSON, TOML and YAML than here: of
  U+FEFF, U+FFFE and U+FFFF, YAML all, JSON and CBOR the first, TOML none. One
  rule should hold in all four; which one is not decided.
- [ ] STOPGAP: `Quote`, `IsUnsafe` and the text steps of a path in
  `src/CBOR/Document/Access.ob` are a copy of those in JSON.Document. TOML and
  YAML have such copies too. One shared place in the stdlib would replace them.
- [ ] Speed: a map with a million text keys, not in order, takes 7 to 10 s to
  read. The time goes into sorting: about 20 comparisons for each key, each
  reading places and keys at random in memory. Correct, only slow.
- [ ] Not explained: since `NextWithStack` was added, `Next` takes 3 to 4 % longer
  for each event (126 against 122 ns). Its code is the same.
- [ ] STOPGAP: `FrozenPart` in `src/CBOR/Document/Room.ob` is there because
  `Managed.Freeze` of the stdlib 1.0.0 takes 4 to 15 ns for each byte, with
  Oberon 1.2.0 and 1.3.0, unless it gets the whole array: for a part it calls
  `Bytes.Copy`. The same text as a procedure of the program itself takes less
  than 0.2 ns.
- [ ] No REAL in module `CBOR`, only its 64 bits: `AsDoubleBits`, `WriteDoubleBits`. `SYSTEM.VAL(REAL, bits)` gives the REAL, as
  `CBOR.Document` does it. Two calls, `AsReal` and `WriteReal`, can be added without a change to the others.
- [ ] `CBOR.Diag` takes the spelling of `Text.Real.FormatBytes` apart again, because the stdlib has no call that gives the shortest
  digits and the exponent.
- [ ] A program without a heap cannot print what it read: `IO.Console` of the stdlib 1.0.0 needs a heap even for bytes, with Oberon
  1.2.0 and 1.3.0.
- [ ] A source in the array that is written to, and another scratch array of the same length for `NextKeyed`, are mistakes that the
  library cannot notice, because Oberon has no way to ask if two arrays are the same. docs/CONTRACT.md
  warns of both.
- [ ] Not there, though RFC 8949 or other libraries have it, until somebody needs it: a call that skips one value, a check of what a tag
  may stand before (5.3.2), one form for all NaNs, and the widths of numbers and escapes for non-ASCII in the diagnostic notation.
- [ ] Do not add tag interpretation, networking or protocol-specific claim
  semantics to the CBOR core until a program needs it.
