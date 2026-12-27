# Vector format

Format identifier: `asn1-test-material/1`. A machine-readable description is in
[`vector.schema.json`](vector.schema.json).

## Layout

```
schemas/<area>/<Module>.asn      one ASN.1 module, with the types under test
vectors/<area>/<Module>.json     the vectors for the types of that module
vectors/index.json               list of all modules with counts
```

A module holds many small types. Each vector names one type of its module and gives a value and
its encoding. Every type can be the outermost type of an encoding: the encodings are *complete
encodings* in the sense of X.691 11.1 (padded with zero bits to a whole number of octets, and at
least one octet long).

All encodings are BASIC-PER, UNALIGNED variant, of ITU-T X.691 (02/2021).

## Vector file

```json
{
  "format": "asn1-test-material/1",
  "encodingRules": "BASIC-PER UNALIGNED",
  "module": "SequenceExtensible",
  "schema": "schemas/13-extensibility/SequenceExtensible.asn",
  "title": "SEQUENCE with extension additions",
  "vectors": [ ... ]
}
```

## Vector

| Field | Present | Meaning |
|---|---|---|
| `id` | always | `<Module>.<Type>.<number>`. Ids are not reused for a different vector. |
| `type` | always | The type of the module that the vector is for. |
| `kind` | always | `roundtrip`, `decode-only`, `reject` or `encode-reject`, see below. |
| `note` | sometimes | What the vector is about. |
| `value` | all but `reject` | The abstract value as JSON, see [Values](#values). |
| `asn1` | all but `reject` | The same value in ASN.1 value notation. Left out above 4000 characters. |
| `hex` | all but `encode-reject` | The complete encoding, upper-case hexadecimal. |
| `bits` | with `hex` | Number of bits of the encoding before the last octet was padded. |
| `canonical` | `roundtrip`, `decode-only` | `true` if `hex` is also the CANONICAL-PER encoding. |
| `alternatives` | some `roundtrip` | Other BASIC-PER encodings of the same value that an encoder may produce, see [Sender's options](#senders-options). |
| `canonicalHex` | `decode-only` | What an encoder produces for the decoded value. |
| `reason` | `reject` | Why the reference decoder refuses the encoding. |
| `strictObjections` | `decode-only` | Rules that the encoding breaks although it has a value. |
| `clauses` | always | Clauses of X.691 that the vector exercises. |
| `tags` | always | Keywords for selecting vectors, see [Tags](#tags). |
| `verification` | always | Which tools agree with the vector, see [Verification](#verification). |
| `breakdown` | up to 120 fields | The encoding field by field, see [Breakdown](#breakdown). |

### Kinds

| Kind | Encoder test | Decoder test |
|---|---|---|
| `roundtrip` | encoding `value` gives `hex` | decoding `hex` gives `value` |
| `decode-only` | none (encoding `value` gives `canonicalHex`) | decoding `hex` gives `value` |
| `reject` | none | decoding `hex` fails |
| `encode-reject` | encoding `value` fails | none |

`decode-only` vectors are valid encodings that did not come from encoding `value` as `type`: values
written by a newer or older version of an extensible type, DEFAULT values that were encoded, a SET OF
in another order, and encodings that follow a different reading of an ambiguous rule.

`reject` vectors carry one of two tags:

- `invalid`: the encoding has no value. Data is missing, or a field holds an index, size or
  number that the type does not have. Every decoder has to report an error.
- `lenient-accept`: the encoding can be decoded, but breaks a rule that leaves the encoder no
  choice: padding bits that are not zero, octets after the value, a length or an integer in more
  octets than necessary, an extension bit set for a root value. A strict decoder refuses these.
  Accepting them is common and is not counted as a failure in
  [COMPATIBILITY.md](../COMPATIBILITY.md).

### Sender's options

BASIC-PER leaves two choices to the encoder:

- the order of the components of a SET OF (clause 22.2; CANONICAL-PER sorts them, 22.1);
- whether to encode a DEFAULT component that has its default value, when its type is a SET,
  SEQUENCE, SET OF, SEQUENCE OF or CHOICE (clause 19.5; for all other types it must be absent).

For a value where these choices matter, `hex` is the encoding with the SET OF components in the
order of `value` and with the default values absent, and `alternatives` lists the other encodings.
An encoder passes if it produces `hex` or one of the `alternatives`. A decoder must accept all of
them and return the same value; since a SET OF has no order, compare its components as a multiset.

`"canonical": false` on a `roundtrip` vector means that `hex` is not the CANONICAL-PER encoding
(the SET OF components of `value` are not in canonical order); one of the `alternatives` is.

## Values

`value` follows the JSON Encoding Rules (ITU-T X.697) where they are practical, with a few
deviations that make the vectors easier to consume.

| ASN.1 type | JSON | Example |
|---|---|---|
| BOOLEAN | boolean | `true` |
| NULL | `null` | `null` |
| INTEGER | number; a decimal string if the absolute value exceeds 2^53 − 1 | `-5`, `"18446744073709551615"` |
| ENUMERATED | the identifier, as a string | `"green"` |
| REAL | number; `"INF"`, `"-INF"`, `"NaN"`, `"-0"`; or an exact form, see below | `1.5` |
| BIT STRING | object with `value` (hexadecimal, padded with zero bits) and `length` (bits) | `{"value": "A0", "length": 3}` |
| OCTET STRING | hexadecimal string | `"DEADBEEF"` |
| character strings, UTCTime, GeneralizedTime | string | `"abc"` |
| OBJECT IDENTIFIER, RELATIVE-OID | dotted string | `"1.2.840.113549"` |
| SEQUENCE, SET | object; one member per component that has a value | `{"a": 1, "b": true}` |
| CHOICE | object with a single member, named after the alternative | `{"b": 7}` |
| SEQUENCE OF, SET OF | array | `[1, 2, 3]` |
| open type | hexadecimal string: the octets carried by the open type | `"A0"` |

Points to know:

- **DEFAULT components are always written out.** `value` is the abstract value: a component that
  is absent from the encoding because it has its default value still appears in `value`. Compare
  decoded values after filling in defaults, or ignore members equal to the default.
- **OPTIONAL components** that are absent are left out of the object.
- **BIT STRING** always uses the object form, whether or not its size is fixed. Bit 0 of the
  ASN.1 value is the most significant bit of the first octet. Trailing zero bits of types with
  named bits are given as they are encoded; they are not significant (X.680 22.7), so a library
  that returns the names of the bits, or a shorter string, returns the same value. Compare such
  values after removing trailing zero bits.
- **REAL** values that a binary64 number does not represent exactly, or whose encoding depends
  on the base, are written as `{"base2Value": {"mantissa": m, "exponent": e}}` (m × 2^e) or
  `{"base10Value": {"mantissa": m, "exponent": e}}` (m × 10^e). A JSON number stands for a
  base-2 REAL. In `value`, `-0` is the string `"-0"`.
- **Non-ASCII characters** are escaped (`\uXXXX`) in the files, so the files are ASCII.
- **Open types** are not decoded further. The `note` names the type and the value they hold, and
  the octets are a complete encoding of that value.
- **SET** members appear in the order of the type definition; the order has no meaning.

## Breakdown

`breakdown` lists the fields of the encoding in order. The entries cover the encoding without a
gap, from bit 0 to the end of the last octet.

```json
{"offset": 1, "length": 3, "bits": "101", "path": "a",
 "desc": "constrained whole number 5, as 5-(0)=5 in 3 bits", "clause": "13.2.2, 11.5.6"}
```

`offset` and `length` are in bits. `bits` is left out for fields longer than 64 bits. `path` is the
component the field belongs to (`a.b`, `list[2]`), empty for the outermost type. The breakdown is
there to find out where an implementation goes wrong; it is omitted for vectors with more than
120 fields.

## Verification

```json
"verification": {"level": "confirmed", "agree": ["asn1c", "pycrate", "rasn"],
                 "disagree": ["asn1tools"], "unsupported": ["asn1-per-ts"], "issues": ["CHOICE-TAG-ORDER"]}
```

| Level | Meaning |
|---|---|
| `spec` | The encoding is printed in X.691 Annex A. |
| `confirmed` | Two or more independent tools give the same result as the vector. |
| `single` | One tool does. |
| `reference-only` | Only the reference implementation of this repository does. |

`agree`, `disagree` and `unsupported` list the tools; `issues` names the entries of
[COMPATIBILITY.md](../COMPATIBILITY.md) that explain the disagreements. A vector is kept even if
every tool disagrees with it: the expected result was then derived from the text of X.691, and the
vector is tagged `interpretation` where that text can be read in more than one way.

## Tags

Tags select vectors by feature. The most useful ones:

| Tag | Vectors |
|---|---|
| `spec-example` | encodings printed in X.691 Annex A |
| `random` | pseudo-random values of the composite schemas (reproducible) |
| `interpretation` | the expected result depends on a reading of the standard that tools do not share |
| `extensible`, `extension-group`, `second-root`, `version-compat`, `unknown-extension` | extension markers |
| `fragmentation`, `64k-boundary`, `large` | values of 16K items and more; `large` marks encodings of more than a few kilobytes |
| `bigint`, `big-integer`, `beyond-64-bit` | integers that do not fit a binary64 number or 64 bits |
| `tag-order` | the order of SET components and CHOICE alternatives depends on tags |
| `permitted-alphabet`, `size`, `constraints`, `per-invisible`, `set-arithmetic` | constraints |
| `zero-bits` | values that are encoded in no bits |
| `open-type`, `information-object-class` | open types |
| `negative`, `invalid`, `lenient-accept`, `truncated`, `out-of-range`, `non-minimal` | encodings to refuse |
| `non-ascii`, `astral`, `control-characters` | character repertoire |

Type names are tags too: `integer`, `enumerated`, `real`, `bitstring`, `octetstring`, `ia5string`,
`utf8string`, `sequence`, `set`, `choice`, `sequence-of`, `set-of`, `object-identifier`...

## Using the vectors

```python
import json

index = json.load(open("vectors/index.json"))
for entry in index["modules"]:
    codec = compile_asn1(open(entry["schema"]).read())          # your library
    for v in json.load(open(entry["vectors"]))["vectors"]:
        data = bytes.fromhex(v.get("hex", ""))
        if v["kind"] == "roundtrip":
            assert codec.encode(v["type"], from_json(v["value"])) == data
            assert to_json(codec.decode(v["type"], data)) == v["value"]
        elif v["kind"] == "decode-only":
            assert to_json(codec.decode(v["type"], data)) == v["value"]
        elif v["kind"] == "reject":
            if "invalid" in v["tags"] or STRICT:
                assert_raises(lambda: codec.decode(v["type"], data))
        elif v["kind"] == "encode-reject":
            assert_raises(lambda: codec.encode(v["type"], from_json(v["value"])))
```

The adapters in [`tools/oracles`](../tools/oracles) do this for six libraries and can serve as
examples.

If a library cannot compile a whole module, give it the types one at a time: every type refers
only to types of its own module.
