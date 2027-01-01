# Limits

Every number this library holds something to is here, with the reason its
users need it and what happens when it is reached. The wire format fixes most
of them: [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949), which defines
CBOR, and the IEEE 754 floating-point formats it names.

You choose how deep, how many events, how long a string, how large a root and
how long a map key a reader accepts, in `Limits`. Your arrays hold what is read
and written, the nodes of a document and the bytes of a retained one.

## defaults
- Value: 32, 65536, 65536, 1048576, 1024
- Why: `Defaults`, `Full` and `Canonical` start a `Limits` from these: depth 32, 65,536 events, 65,536 bytes in one string, a 1 MiB root and 1,024 bytes in one map key. They are a starting point for input you do not trust, not a bound of the library: every field is yours to set before you call `Reset`.
- At the limit: the reader stops with TooDeep, TooMany or TooLarge at the offset of the head that goes past it, before it waits for the bytes that head declares.

## rfc-8949-head
- Value: 9, 23, 24, 25, 26, 27, 28, 30, 31, 256, 65536, 4294967296
- Why: RFC 8949 section 3 writes every item as a head: a byte whose low five bits, the additional information, hold an argument below 24 or say that 1, 2, 4 or 8 bytes follow (24 to 27). 28 to 30 are reserved and 31 means an indefinite length, so a head is at most 9 bytes. An argument that fits a narrower field (below 24, 256, 65536 or 4294967296) is not the shortest head, which the preferred and deterministic encodings of section 4 require. Another decoder reads these bytes in exactly this way, so any other reading would give it a different value.
- At the limit: the reader stops with Malformed at a reserved head, and with NotMinimal at a longer head than needed under `Strict`. The writer always writes the shortest head. `ReadUInt64` gives Malformed or NotMinimal and changes nothing.

## rfc-8949-types
- Value: 2, 3, 4, 5, 6, 7
- Why: RFC 8949 section 3.1 has eight major types: 0 and 1 integers, 2 byte and 3 text strings, 4 arrays, 5 maps, 6 tags and 7 simple values and floats. Only 2 to 5 may have an indefinite length, and a head with a major type above 6 has no argument to write.
- At the limit: `WriteHead` gives InvalidArgument for a major type outside 0 to 6 and `WriteIndefinite` for one outside 2 to 5, and neither writes anything. The reader gives Malformed for an indefinite length of another major type.

## rfc-8949-simple
- Value: 20, 21, 22, 23, 24, 31, 32, 255
- Why: RFC 8949 section 3.3 gives simple values 20 to 23 to false, true, null and undefined. A simple value of 24 to 31 cannot be written in one byte, and RFC 8949 section 3.3 makes its two-byte form, with a value below 32, not well-formed. A simple value is one byte, so 255 is the largest.
- At the limit: `WriteSimple` gives InvalidArgument for 24 to 31 and for values outside 0 to 255, and writes nothing. The reader gives Malformed for a two-byte simple value below 32.

## rfc-8949-bignum
- Value: 2, 3, 8
- Why: RFC 8949 section 3.4.3 makes tags 2 and 3 a bignum: a byte string holding the magnitude. Its preferred serialization writes a value that fits in 8 bytes as a plain integer instead, with no leading zero bytes, so two encoders give the same bytes for the same number.
- At the limit: `WriteBignum` writes a magnitude of at most 8 bytes as an integer. Under `Strict` the reader gives NotMinimal for a bignum of at most 8 bytes or with a leading zero byte.

## ieee-754
- Value: 2, 4, 5, 8, 10, 23, 52, 1023, 1074, 1075, 2047, 65536, 4294967296, 4503599627370496
- Why: RFC 8949 section 3.3 carries floats as IEEE 754 binary16, binary32 and binary64, in 2, 4 or 8 bytes. Their exponents have 5, 8 and 11 bits and their fractions 10, 23 and 52; a binary64 has a bias of 1023, its largest exponent field is 2047 and its smallest subnormal is 2^-1074. The library keeps floats as these exact bits, so a value and its NaN payload survive reading and writing unchanged.
- At the limit: `WriteFloatBits` gives InvalidArgument for bits that do not fit the width, and writes nothing. `WriteDoubleBits` writes the narrowest width that keeps the value exactly. Under `Deterministic` the reader gives NotMinimal for a float that a narrower width would hold exactly.
