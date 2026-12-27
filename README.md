# @oberon/cbor

CBOR, the binary form of data like JSON, by [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949): read, change and build whole documents,
write and read files of many values, or go through CBOR event by event without a heap. For Oberon-07z.

```oberon
MODULE Main;
IMPORT D := CBOR.Document, C := IO.Console;

PROCEDURE Say(s: STRING);
VAR ignored: INTEGER;
BEGIN ignored := C.PrintLine(s)
END Say;

PROCEDURE main(): INTEGER;
VAR b: D.Builder; data: BYTES; doc: D.Value; err: D.Error; status: INTEGER;
BEGIN
  D.BeginMap(b);
    D.PutText(b, "name", "Ada");
    D.AddKey(b, "scores"); D.BeginArray(b); D.AddInt(b, 7); D.AddReal(b, 1.5); D.EndArray(b);
    D.AddLabel(b, 3); D.AddBool(b, TRUE);
  D.EndMap(b);
  status := D.Finish(b, data, err);                  (* data is what you send *)

  IF status = D.Ok THEN status := D.Parse(data, doc, err) END;
  IF status # D.Ok THEN Say(D.Explain(err))
  ELSE
    Say(D.TextOr(doc, "name", "nobody"));
    status := D.SetInt(doc, "scores[0]", 8);
    IF status # D.Ok THEN Say("scores[0]: " + D.Describe(status)) END;
    Say(D.Diagnose(doc))                             (* {3: true, "name": "Ada", "scores": [8, 1.5]} *)
  END
RETURN status END main;
END Main.
```

Run it as shown below and it prints:

```text
Ada
{3: true, "name": "Ada", "scores": [8, 1.5]}
```

## Getting started

The commands below use a Unix shell. Gritpack shows you the [Oberon](https://oberonlang.org) compiler licence and asks you to accept it.

```sh
curl -fsSL https://get.gritpack.org/install/gritpack | sh
export PATH="$HOME/.frogfish/gritpack/bin:$PATH"
gritpack install oberon
oberon new demo
cd demo
gritpack add @oberon/cbor '=1.0.0'
gritpack add @oberon/stdlib '=1.0.0'
```

Then put the program above in `src/main.ob` and run it with `oberon run`. You need Oberon 1.2.0 or later.

## Which module

| You have | Use |
|---|---|
| A whole value, as `BYTES` or in a file, to read, change or build | `CBOR.Document` |
| A file of many values, one after the other | `CBOR.Sequence` |
| Data that comes in pieces, or no heap | `CBOR` |
| Data that comes in pieces, or no heap, and you want to see it as text | `CBOR.Diag` |

**To find a value by its key you need `CBOR.Document`, and so a heap.** Without a heap you go through the events yourself:
[an example](#event-by-event-without-a-heap) finds the key 3 in a map.

## Reading

A path is one step after the other: `name`, `users[0].name`. A dot stands only before a text key that is not the first step, never
before `[`, `{` or `(`. CBOR has more kinds of keys than JSON:

| Step | Goes to |
|---|---|
| `name`, `"a key"`, `'a key'` | The value of a text key. `Quote` writes it. |
| `[0]` | A place in an array, from 0. |
| `{3}`, `{-2}` | The value of an integer key. `Label` writes it. |
| `(18)` | The value after the tag 18. |
| `{=f5}` | The value of any other key, by its bytes. |
| `a.b[2](18){3}.c` | All together: in `a` the key `b`, there the third item, after its tag 18 the key 3, and there `c`. |

A key with anything but letters, digits, `-` and `_` stands in quotes:

- **In double quotes** a `\` begins an escape, as in JSON: `"a\"b\\c"` is the key `a"b\c`, and `"\u00e9"` is `é`.
- **In single quotes** every character stands for itself, also `\`: `'a"b\c'` is the same key. A `'` cannot be in it.

In a STRING of Oberon, `"` and `\` need a `\` themselves, so single quotes are shorter there: `D.Get(doc, "'a.example'.port", v)`.

`Path` gives the path of any value, and `Get` finds that value again by it.

- `Missing` means that nothing is there: no such key, no such place in an array, or another tag than the one in the path.
- `WrongType` means that a step does not fit: a key where an array is, or a place where a map is.

- `Parse` takes every valid form. `ParseDeterministic` takes only that of RFC 8949, 4.2.1. `ParseNext` reads one value
  after the other from a sequence, RFC 8742.
- A key that is there twice is always refused, however differently it is written, also `0.0` beside `-0.0`.
- An integer and a float are different kinds, and `1` and `1.0` are two keys.
- A bignum that fits in 64 bits is the integer. This is a choice: the RFC allows it and does not demand it.
- A NaN keeps its bits.
- `Format` writes the deterministic form. **After `Parse` these can be other bytes than came in, and a signature over the
  old bytes no longer fits.** `GetSource` gives the bytes as they came.

## Building

A `Builder` takes the document call by call: `PutInt`, `PutText` and so on for a text key and its value in a map, `AddInt`,
`AddText` and so on in an array, `AddLabel` for an integer key, `AddTag` before a value.

- The calls give no status. The Builder keeps the first mistake and ignores what follows, and `Finish` names it:
  `call 4, in x: a key belongs only in a map`. The number counts your calls from 1.
- What comes out is always the deterministic form, whatever the order of your calls.
- There is no limit on depth or size. A document deeper than 100 needs `ParseWithin` to be read again.

## Changing

`Set`, `SetInt`, `SetText` and so on put a value at a path, and `Remove` takes one away.

- **`Set` makes what is missing on the way.** A typing mistake in a path makes a new key, without an error. It gives `Missing`
  where it can make nothing: after the end of an array, and for another tag than the one that is there.
- A Value never changes: what you took from the document before is as it was.
- The new document is in the deterministic form, so its bytes and the order of its keys can differ from what came in.
- Each call copies the whole document. In one with 1,000 keys that is about 0.1 ms, a tenth of reading it. The first change
  of a document that you read also writes it in the deterministic form, and costs two to three times as much as reading.
  To fill a large document, take a Builder.

## Files

```oberon
MODULE Main;
IMPORT D := CBOR.Document, C := IO.Console;

PROCEDURE main(): INTEGER;
VAR doc: D.Value; err: D.Error; status, ignored: INTEGER;
BEGIN
  status := D.LoadFile("user.cbor", doc, err);
  IF status = D.FileMissing THEN status := D.Ok END;            (* begin with an empty document *)
  IF status # D.Ok THEN ignored := C.PrintLine(D.Explain(err))
  ELSE
    status := D.SetInt(doc, "logins", D.IntOr(doc, "logins", 0) + 1);
    IF status # D.Ok THEN ignored := C.PrintLine("logins: " + D.Describe(status))
    ELSE
      status := D.SaveFile("user.cbor", doc, err);
      IF status # D.Ok THEN ignored := C.PrintLine(D.Explain(err)) END
    END
  END
RETURN status END main;
END Main.
```

`SaveFile` writes a new file and gives it the name of the old one when it is whole. So another program sees the old file or
the new one, and a failure leaves the old one. It also means:

- The new file can be read and written only by its owner (mode 0600), whatever the rights of the old one were. A read-only
  file is replaced too.
- It belongs to whoever runs the program.
- If the path is a symbolic link, the link is replaced by the file, and what it pointed to stays as it was. A second name
  of the old file, a hard link, keeps the old content.
- A program that is killed in between can leave a temporary file beside it.

## Files of many values

**`Create` begins an empty file, and `Finish` puts it in the place of the old one. There is no call yet that appends to a file.** To
continue a log, copy what it has and add to it, as here. Each run of this program adds one value and prints how many there are:

```oberon
MODULE Main;
IMPORT D := CBOR.Document, S := CBOR.Sequence, C := IO.Console, Text;

PROCEDURE main(): INTEGER;
VAR w: S.Writer; r: S.Reader; b: D.Builder; doc: D.Value; err: D.Error; count, status, ignored: INTEGER;
BEGIN
  count := 0; status := S.Create(w, "log.cborseq", err);        (* the old file is there until Finish *)
  IF status = D.Ok THEN
    status := S.Open(r, "log.cborseq", err);
    IF status = D.FileMissing THEN status := D.Ok               (* the first run *)
    ELSIF status = D.Ok THEN
      WHILE (status = D.Ok) & S.Next(r, doc, err) DO status := S.AddValue(w, doc, err); INC(count) END;
      S.Close(r); status := err.code                            (* Ok: the old file ended after a whole value *)
    END
  END;
  IF status # D.Ok THEN S.Cancel(w)                             (* the old file stays as it was *)
  ELSE
    D.BeginMap(b); D.PutInt(b, "id", count); D.PutText(b, "event", "login"); D.EndMap(b);
    status := S.Add(w, b, err); status := S.Finish(w, err)      (* Finish also gives an earlier failure *)
  END;
  IF status = D.Ok THEN ignored := C.PrintLine(Text.FromInt(count + 1)) ELSE ignored := C.PrintLine(D.Explain(err)) END
RETURN status END main;
END Main.
```

This reads and writes the whole file each time. For a long log, add many values in one run, or begin a new file each time and give it
another name.

Only one value is in memory at a time, so the file can be larger than that. At the end `Next` is FALSE, and `err` tells a
clean end from a file that was cut in the middle of a value (`err.cut`) and from a damaged value, whose place is
`err.offset`. The limits hold for each value.

## Limits of a document

| Limit | Default | Without it |
|---|---|---|
| `bytes` | 16 MiB | One message can take all the memory. |
| `depth` | 100 | Nothing breaks: memory is the only end. It refuses what no honest sender writes. |
| `entries` | 2,000,000 values and keys | A small message can take much memory: see below. |

`ParseWithin` takes your own, and none has a highest value. Whoever raises them takes over what they protect: Linux
promises memory that it does not have, and ends the program when it is used. With a limit of 2 GiB or more for `bytes`, the
index has places of 8 bytes for every document, not of 4, and takes about twice the memory.

Measured on Linux x86-64, optimized, on a busy machine, with nearly 2,000,000 values each. Memory is what the whole program
held at its highest, with the input.

| Input | Time for each MB of input | Memory for each byte of input |
|---|---|---|
| Integers | 0.14 s | 6 |
| Records of four fields | 0.35 s | 11 |
| A map with a million text keys, not in order | 0.6 to 0.8 s | 8 |
| Worst for time: maps as keys, in each other 90 deep | 1.3 to 1.6 s | 74 |
| Worst for memory: only empty arrays | 1.6 s | 97 |

With the default limits, 16 MiB and 2,000,000 values, the slowest document that was found took 10 s and the largest 194 MB.
The slowest was the map with a million text keys: sorting them takes the time, and nobody has to be hostile to send it.

**For a server:** with a limit of N MB and M million values, count on up to 6 M + 0.2 N seconds for one message. For 1 MB and
50,000 values that is half a second.

## Event by event, without a heap

Module `CBOR` gives one event for each number, string, array, map or tag, and allocates nothing.

```oberon
MODULE Main;
(* Find the key 3 in the map {1: [3, 4], 3: 5}. Build it with `oberon build . --heap none` if you like. *)
IMPORT C := CBOR, Bytes;

(* The integer that belongs to an integer key of the outer map, without a heap. FALSE if the key is not there or there twice, if
   its value is no integer, or if the data is not one whole map. *)
PROCEDURE Find(data: ARRAY OF BYTE; count, wanted: INTEGER; VAR value: INTEGER): BOOLEAN;
VAR r: C.Reader; limits: C.Limits; e: C.Event; rest: Bytes.Range; status, items, key, found: INTEGER; here, map: BOOLEAN;
BEGIN
  C.Defaults(limits); ASSERT(C.Reset(r, limits));
  rest.start := 0; rest.count := count; items := 0; found := 0; here := FALSE; map := FALSE;
  REPEAT
    status := C.Next(r, data, rest, TRUE, e);
    IF status # C.Ready THEN                              (* the end, or a mistake *)
    ELSIF e.depth = 0 THEN map := e.kind = C.Map
    ELSIF e.depth = 1 THEN                                (* a key, its value, the next key: what is deeper belongs to one of them *)
      IF ~ODD(items) THEN here := C.AsInt(e, key) & (key = wanted)
      ELSIF here THEN IF C.AsInt(e, value) THEN INC(found) ELSE found := 2 END END;
      INC(items)
    END
  UNTIL status # C.Ready
RETURN map & (found = 1) & (status = C.End)
END Find;

PROCEDURE main(): INTEGER;
VAR data: ARRAY 16 OF BYTE; used, value, status: INTEGER;
BEGIN
  used := 0; status := C.WriteMap(data, used, 2);
  IF status = C.Ok THEN status := C.WriteInt(data, used, 1) END;
  IF status = C.Ok THEN status := C.WriteArray(data, used, 2) END;
  IF status = C.Ok THEN status := C.WriteInt(data, used, 3) END;
  IF status = C.Ok THEN status := C.WriteInt(data, used, 4) END;
  IF status = C.Ok THEN status := C.WriteInt(data, used, 3) END;
  IF status = C.Ok THEN status := C.WriteInt(data, used, 5) END;
  IF status = C.Ok THEN ASSERT(Find(data, used, 3, value) & (value = 5)) END
RETURN status END main;
END Main.
```

It prints nothing; its exit status is 0. Nobody searches for the key: every event goes by, and one level deep a key and its
value take turns.

`Next` reads from `rest`, a range of your array, and moves it forward.

- **`NeedMore`**: the event is not whole yet. Keep the bytes that are left, add more after them, and call again. Set `final` only when
  no more will come.
- **`Ready`**: `payload` says where the bytes of a string are in your array. They are right until you overwrite them.
- After a mistake the reader is of no use until the next `Reset`. `ErrorAt` says where the mistake is.
- With a range outside the array, `InvalidRange`, nothing has changed and you can go on.

What a reader accepts is in its `Limits`:

| Call | Accepts |
|---|---|
| `Defaults` | Integers, strings, arrays, maps, tags, false, true, null. No floats, and nothing without a length. |
| `Full` | Every valid form |
| `Canonical` | Only the deterministic form of RFC 8949, 4.2.1. Use `ResetKeyed` and `NextKeyed`. |

All three set 32 levels, 65,536 events, 64 KiB for one string, 1 MiB for a value and 1,024 bytes for a key. Set the fields to change that.
Only the depth has a maximum, 64; for more take `ResetWithStack`. Only a reader with `Deterministic` finds keys that are there twice.

Each `Write*` call appends at `used`. If it does not succeed, nothing was written. A call for an array, a map or a tag
writes only its head, and what belongs into it comes with the next calls. The source must be another array than the destination, except for
the calls that end in `Within`. Floats go through `AsDoubleBits` and `WriteDoubleBits` as 64 bits.

## Every status

`Describe(status)` and `Explain(err)` of `CBOR.Document` give a sentence for these. `Explain` says where, too.

| `CBOR.Document`, `CBOR.Sequence` | Meaning |
|---|---|
| `Ok` | It worked. |
| `Missing` | There is no value at that path. |
| `WrongType` | There is a value at that path, but of another kind. |
| `InvalidPath` | The path is not written correctly. |
| `Syntax` | This is not CBOR, or it ends too early. |
| `Duplicate` | A map has the same key twice, perhaps written in two ways. |
| `InvalidUTF8` | A text is not UTF-8. |
| `Overflow` | The variable cannot hold the number. |
| `TooLarge` | The input is over one of the limits. |
| `InvalidRange` | A limit is below 1, or the position is outside the data. |
| `NoSpace` | There is not enough memory. |
| `NotDeterministic` | It is CBOR, but not in the deterministic form, and only that was wanted. |
| `FileMissing` | There is no such file. |
| `CannotRead` | The file cannot be read. `Explain` says why. |
| `CannotWrite` | The file cannot be written. The old one is as it was. |
| `InvalidState` | The calls do not fit together, or nothing was read into the Value. |
| `InvalidValue` | No tag or simple value can have this number. |

Module `CBOR` says more exactly what is wrong. A name that is in both tables is the same status with the same number, and no number
means two things. The kinds are shared in the same way. `CBOR.Diag` uses these too.

| `CBOR` | Meaning |
|---|---|
| `Ok`, `Ready` | It worked; there is an event. |
| `End` | The input ended after a whole value. |
| `NeedMore` | The input ends inside an event, and more can come. |
| `Truncated` | The input ends inside a value, and no more will come. |
| `Malformed` | This is not CBOR. |
| `Unsupported` | This is CBOR, but your policy does not allow it. |
| `TooLarge` | A string, the whole value or a key is over its limit. |
| `TooDeep` | More levels than `depth`. |
| `TooMany` | More events than `items`, or an array or map that announces more. |
| `InvalidUTF8` | A text is not UTF-8. |
| `NotMinimal` | `Strict`, `Deterministic`: a number could be shorter. |
| `OutOfOrder` | `Deterministic`: a key belongs before the one that came before it. |
| `Duplicate` | `Deterministic`: a key is there twice. |
| `Trailing` | Bytes follow the value. |
| `NoSpace` | The array is too small for what should be written. |
| `InvalidValue` | This call cannot write that number, or the limits are not valid. |
| `InvalidRange` | `used` or a range is outside the array. |
| `InvalidState` | The reader was not reset, it failed before, or it was reset for another kind of `Next`. |
| `WrongType` | `ReadUInt64` found another kind of value. |

## What was checked

Tested on macOS arm64 and Linux x86-64 with Oberon 1.2.0. [LIMITS.md](LIMITS.md) gives the reason for every fixed number.

The package holds only the library. Its tests are in the repository,
[github.com/frogfishio/oberon-cbor](https://github.com/frogfishio/oberon-cbor), and `docs/CONTRACT.md` there says exactly what the
reader does in which order.

`tests/trace` compares the library with a second reader, written from RFC 8949 and docs/CONTRACT.md, which shares nothing with the
library. Its 1,689 inputs are the examples of appendices A and F of the RFC, boundaries of every rule, and random items, whole and
damaged.

24 mistakes were put into the code on purpose, one at a time, and a test noticed each of them.

## Running the tests

```sh
git clone https://github.com/frogfishio/oberon-cbor.git
cd oberon-cbor
gritpack sync
oberon run --release --member tests/core
oberon run --release --member tests/contract
oberon run --release --member tests/document
oberon run --release --member tests/trace
```

Exit status 0 means that every test passed. `contract` and `document` then end with `all checks passed`, `trace` with
`1689 cases, 0 failures`, and print what failed otherwise. `core` prints nothing; its exit status is the number of the check that
failed.

## Licence

MIT, see [LICENSE](LICENSE).
