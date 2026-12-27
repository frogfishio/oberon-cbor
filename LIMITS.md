# Limits

What a user can set, and what it is for, is in the README under "Limits of a document" and "Event by event". This page gives the
reason for each number that stands in the code.

## fixed-by-the-standard
- Value: 2, 4, 5, 6, 7, 8, 9, 16, 20, 24, 28, 30, 31, 32, 64, 255, 256, 1074, 31744, 65536, 2147483648, 4294967296,
  9218868437227405312, 9223372036854775807, 9223372036854775808.0
- Why: RFC 8949 and the size of a byte, a set or an INTEGER fix them: where a length begins to need one, two, four or eight bytes
  more, which major type and which simple value has which number, how binary16, binary32 and binary64 are laid out, and the least
  and largest number that fits. With any other number the result is wrong. Buffers of 9, 16 and 24 bytes hold the longest head and
  the longest number in digits.
- At the limit: nothing happens. No input can reach these numbers as a limit.

## defaults-of-a-document
- Value: 16777216, 100, 2000000
- Why: `Defaults` of `CBOR.Document` protects a program that reads input from strangers. Without `bytes` one message could take
  all the memory. Without `entries` a small message could: an empty array has one byte and takes about 97 bytes of memory. `depth`
  protects nothing in this library; it refuses what no honest sender writes. Every call `...Within` takes your own numbers, and
  none has a maximum.
- At the limit: `Parse`, `LoadFile` and the others give `TooLarge`, and `Explain` says which limit it was.

## defaults-of-a-reader
- Value: 32, 65536, 1048576, 1024, 9223372036854775807
- Why: `Defaults` of module `CBOR` is meant for small programs that read input from strangers: 32 levels, 65,536 events, 65,536
  bytes for a string, 1 MiB for a value, 1,024 bytes for a key. Without them a stream that never ends would never be refused. You
  can set each of them, up to the largest INTEGER; only `depth` ends at 64, and `keys` where `KeyScratch` would be no INTEGER any
  more.
- At the limit: `Next` gives `TooDeep`, `TooMany` or `TooLarge`, and `ErrorAt` says where.

## depth-inside-a-reader
- Value: 64, 32
- Why: a Reader works without a heap, so its room for open arrays, maps, tags and strings is an array of fixed length inside it,
  about 2 KB. A longer one would make every Reader larger, also for input that is three levels deep. `ResetWithStack` takes an
  array of yours for more: the Reader keeps the innermost 64 and moves 32 at a time. Not with `Deterministic`, because a KeyCheck
  has 64 levels too; `CBOR.Document` checks that form in any depth.
- At the limit: `Reset` refuses a larger `depth`, and input that is deeper than your `depth` gives `TooDeep`.

## sizes-of-room
- Value: 128, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576, 2097152, 4194304, 8388608,
  16777216, 33554432, 67108864, 134217728, 268435456, 536870912, 1073741824, 4294967296, 17179869184, 68719476736, 274877906944,
  1099511627776
- Why: the length of an array is fixed in Oberon, so `CBOR.Document` has one array for each of many sizes, each four times as long
  as the one before, and works in the smallest that fits. It is freed before the call returns, and what is not used of it takes
  addresses but no memory.
- At the limit: a document whose index needs more than 1 TiB, or that is more than 536,870,912 deep, gives `NoSpace`. No machine
  that we know has the memory for it.

## first-reading-of-a-value
- Value: 65536, 128, 256
- Why: `CBOR.Sequence` and `ParseNext` do not know how long the next value is. They begin with 64 KiB of the file, or 256 bytes
  and 128 levels, and take more each time that is not enough, so that a long value costs a few times its size and a short one
  little.
- At the limit: nothing happens but another attempt.

## levels-of-a-builder
- Value: 4096, 2048, 256, 8
- Why: a Builder remembers for each open array or map which of the two it is, one bit each. The innermost 4,096 are in the record;
  when they are full, 2,048 of them, 256 bytes, move to a value of type BYTES that grows.
- At the limit: nothing happens. The depth of a document that is built has no limit but the memory.

## blocks-for-copying
- Value: 64, 512, 1024, 4096, 16384
- Why: bytes are gathered in an array and added to a value of type BYTES or STRING a block at a time, because adding them one by
  one copies the whole value each time. Between 512 and 16,384 the size makes little difference.
- At the limit: nothing happens. The block is handed over and the next one begins.

## length-of-a-name
- Value: 200
- Why: `Explain` puts names of files, paths and keys into its sentence, and those can come from a stranger. Without this a log
  could get a line of a megabyte.
- At the limit: the name is cut after 200 characters and `...` follows. The Error itself has the whole name.
