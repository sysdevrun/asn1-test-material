# asn1-test-material

Test material for implementations of the ASN.1 **Packed Encoding Rules, unaligned variant**
(UPER, ITU-T X.691 | ISO/IEC 8825-2): ASN.1 schemas, values, and the encodings of those values,
ready to be fed to an encoder or a decoder.

<!-- counts:begin -->
- **4711 test vectors** for **993 types** in **100 ASN.1 modules**
<!-- counts:end -->
- every vector gives the value twice (JSON and ASN.1 value notation), the encoding in
  hexadecimal, and a field-by-field explanation of the bits with the clause of X.691 behind each
  field
- encodings to accept, encodings to refuse, and values that an encoder has to refuse
- every vector was run through six existing implementations; the differences are listed in
  [COMPATIBILITY.md](COMPATIBILITY.md)

<!-- example:begin -->
```json
{
  "id": "SequenceExtensible.OneAddition.001",
  "type": "OneAddition",
  "kind": "roundtrip",
  "value": {"a": 5, "b": true},
  "asn1": "{ a 5, b TRUE }",
  "hex": "D0101800",
  "bits": 28,
  "canonical": true,
  "clauses": ["19.1", "19.7", "19.8", "19.9", "11.2"],
  "tags": ["sequence", "extensible"],
  "verification": {"agree": ["asn1c", "erlang", "pycrate", "asn1tools", "rasn", "asn1-per-ts"], "level": "confirmed"},
  "breakdown": [
    {"offset": 0, "length": 1, "bits": "1", "path": "", "desc": "extension bit: extension additions present", "clause": "19.1"},
    {"offset": 1, "length": 3, "bits": "101", "path": "a", "desc": "constrained whole number 5, as 5-(0)=5 in 3 bits", "clause": "13.2.2, 11.5.6"},
    {"offset": 4, "length": 7, "bits": "0000000", "path": "", "desc": "number of extension additions 1, as normally small length (n-1=0)", "clause": "19.8, 11.9.3.4"},
    {"offset": 11, "length": 1, "bits": "1", "path": "", "desc": "extension addition presence bitmap", "clause": "19.7"},
    {"offset": 12, "length": 8, "bits": "00000001", "path": "b", "desc": "length determinant: 1 octets of open type (extension addition b)", "clause": "11.9.3.6"},
    {"offset": 20, "length": 1, "bits": "1", "path": "b", "desc": "BOOLEAN TRUE", "clause": "12.2"},
    {"offset": 21, "length": 7, "bits": "0000000", "path": "b", "desc": "open type: padding to an octet boundary", "clause": "11.1.3.1"},
    {"offset": 28, "length": 4, "bits": "0000", "path": "", "desc": "padding to an octet boundary", "clause": "11.1.3.1"}
  ]
}
```
<!-- example:end -->

## Contents

| Path | What |
|---|---|
| [`schemas/`](schemas) | ASN.1 modules, one directory per feature area |
| [`vectors/`](vectors) | one JSON file of vectors per module, and `index.json` |
| [`docs/FORMAT.md`](docs/FORMAT.md) | the vector format, and how to use the vectors |
| [`docs/vector.schema.json`](docs/vector.schema.json) | JSON Schema of the vector files |
| [`COMPATIBILITY.md`](COMPATIBILITY.md) | which tool passes which vectors, and what goes wrong |
| [`results/`](results) | raw outcome of every tool on every vector |
| [`tools/`](tools) | the generator: reference encoder and decoder, case definitions, tool adapters |

## Coverage

<!-- areas:begin -->
| Area | Modules | Vectors | Covers |
|---|---:|---:|---|
| [`01-boolean-null`](schemas/01-boolean-null) | 1 | 22 | BOOLEAN, NULL |
| [`02-integer`](schemas/02-integer) | 14 | 1871 | constrained, semi-constrained, unconstrained and extensible INTEGER; every field width; big integers |
| [`03-enumerated`](schemas/03-enumerated) | 3 | 133 | ENUMERATED: numbering, extension additions, up to 257 enumerations |
| [`05-bitstring`](schemas/05-bitstring) | 5 | 194 | BIT STRING: fixed, variable and extensible sizes, named bits, CONTAINING |
| [`06-octetstring`](schemas/06-octetstring) | 5 | 118 | OCTET STRING: fixed, variable and extensible sizes, CONTAINING |
| [`07-charstring-known`](schemas/07-charstring-known) | 10 | 274 | IA5String, VisibleString, PrintableString, NumericString, BMPString, UniversalString; permitted alphabets |
| [`08-charstring-other`](schemas/08-charstring-other) | 3 | 59 | UTF8String, TeletexString, VideotexString, GraphicString, GeneralString, ObjectDescriptor |
| [`09-sequence`](schemas/09-sequence) | 4 | 231 | SEQUENCE: OPTIONAL, DEFAULT, COMPONENTS OF, preambles of up to 65 bits |
| [`10-set`](schemas/10-set) | 4 | 74 | SET: canonical order under automatic, explicit and implicit tagging |
| [`11-choice`](schemas/11-choice) | 3 | 155 | CHOICE: index width, canonical tag order, extension alternatives |
| [`12-sequence-of`](schemas/12-sequence-of) | 5 | 167 | SEQUENCE OF and SET OF: fixed, variable and extensible sizes, nesting |
| [`13-extensibility`](schemas/13-extensibility) | 6 | 247 | extension additions and groups, second root, exchanges between versions, more than 64 additions |
| [`14-constraints`](schemas/14-constraints) | 10 | 303 | PER-visible and invisible constraints, set arithmetic, serial constraints, the examples of Annex B |
| [`15-real`](schemas/15-real) | 2 | 53 | REAL: base 2, base 10, special values |
| [`16-object-identifier`](schemas/16-object-identifier) | 2 | 43 | OBJECT IDENTIFIER, RELATIVE-OID |
| [`17-useful-types`](schemas/17-useful-types) | 1 | 11 | UTCTime, GeneralizedTime |
| [`18-open-types`](schemas/18-open-types) | 2 | 37 | open types from information object classes, TYPE-IDENTIFIER, INSTANCE OF |
| [`19-fragmentation`](schemas/19-fragmentation) | 6 | 70 | values of 16K items and more, the 64K boundary of length determinants |
| [`20-composite`](schemas/20-composite) | 9 | 451 | the four examples of X.691 Annex A; five protocol-style schemas with pseudo-random values |
| [`21-complete-encoding`](schemas/21-complete-encoding) | 1 | 36 | padding of the last octet, values without bits |
| [`22-invalid`](schemas/22-invalid) | 4 | 162 | encodings to refuse: truncated, out of range, impossible lengths, non-minimal forms |

Vectors by kind: 4556 round trips, 17 decode-only (valid, from another version or sender), 103 encodings to refuse, 35 values to refuse.
<!-- areas:end -->

Not covered: the ALIGNED variant, and the types TIME, DATE, TIME-OF-DAY, DATE-TIME, DURATION,
EXTERNAL, EMBEDDED PDV, CHARACTER STRING, OID-IRI and RELATIVE-OID-IRI.

## How the expected encodings were obtained

No single implementation was trusted to define the expected results.

1. **A reference encoder written for this corpus** ([`tools/refuper`](tools/refuper)) follows
   X.691 (02/2021) clause by clause and records, for every field it writes, the clause that
   requires it. It is deliberately simple and has no ASN.1 parser: the types are described in
   Python ([`tools/cases`](tools/cases)), next to the ASN.1 text given to the tools.
2. **The worked examples of X.691 Annex A** (A.1 to A.4) are part of the corpus. The reference
   encoder reproduces the four printed encodings bit for bit.
3. **A reference decoder**, written separately, reads every encoding back and has to return the
   value it started from. It also establishes that the encodings to refuse are refused.
4. **Six independent implementations** encode and decode every vector:
   [asn1c](https://github.com/mouse07410/asn1c), [Erlang/OTP asn1](https://www.erlang.org/doc/apps/asn1/),
   [pycrate](https://github.com/pycrate-org/pycrate), [asn1tools](https://github.com/eerimoq/asn1tools),
   [rasn](https://github.com/librasn/rasn) and [asn1-per-ts](https://github.com/sysdevrun/asn1-per-ts).
5. **Every disagreement was checked against the text of the standard.** In each case examined the
   standard supports the reference; the tool behaviour is recorded in
   [COMPATIBILITY.md](COMPATIBILITY.md). Agreement between tools is not proof either: several
   tools share the same deviation from the standard on the order of CHOICE alternatives.

<!-- levels:begin -->
Each vector states how well it is confirmed (`verification.level`): 4 encodings are printed in the standard (`spec`), 4569 are confirmed by two or more tools (`confirmed`), 123 by one tool (`single`), and 15 rest on the reference implementation alone (`reference-only`).
<!-- levels:end -->
Vectors whose expected result rests on a reading of the standard that tools do not share are
tagged `interpretation`.

A vector is never removed because a tool fails on it.

## Using the vectors

Read [`vectors/index.json`](vectors/index.json), compile each `schema` with the library under
test, and for each vector of each file compare `encode(value)` with `hex` and `decode(hex)` with
`value`. [docs/FORMAT.md](docs/FORMAT.md) has the details, the JSON conventions for values, the
meaning of the four kinds of vector, and the few cases where an encoder may produce another
encoding (`alternatives`). The adapters in [`tools/oracles`](tools/oracles) are
working examples for six libraries in five languages.

Large vectors (fragmentation, up to 150 kB) are tagged `large` and can be skipped by tag.

## Regenerating

The generator needs Python 3.10 or later and nothing else.

```sh
python tools/build.py            # rewrites schemas/ and vectors/ from tools/cases
python tools/check.py            # what CI runs: rebuild, compare with git, validate (needs jsonschema)
```

To run the tools again and refresh the compatibility report:

```sh
pip install -r requirements.txt
python tools/oracles/asn1tools_oracle.py       # writes results/asn1tools.json
python tools/oracles/pycrate_oracle.py
sh tools/oracles/setup_asn1c.sh        && python tools/oracles/asn1c_oracle.py
sh tools/oracles/setup_erlang.sh       && python tools/oracles/erlang_oracle.py
bash tools/oracles/setup_rasn.sh       && python tools/oracles/rasn_oracle.py
sh tools/oracles/setup_asn1_per_ts.sh  && python tools/oracles/asn1_per_ts_oracle.py
python tools/report.py           # merges results/ into COMPATIBILITY.md
python tools/build.py            # copies the verification data into the vector files
```

Every adapter accepts `--only <regex>` to run some modules and `--show` to print what differs.
Adding a tool means writing one adapter: see [`tools/oracles/ADAPTERS.md`](tools/oracles/ADAPTERS.md).

To add vectors, edit or add a file in [`tools/cases`](tools/cases) and rebuild. The build fails if
the reference decoder does not return the value that was encoded.

## Licence and attribution

MIT, see [LICENSE](LICENSE). The schemas are original work, except the four record types of
X.691 Annex A (`schemas/20-composite/AnnexA*.asn`), which are the examples of Recommendation
ITU-T X.691 (02/2021) and are reproduced here for interoperability testing together with the
encodings printed in that annex. The standard itself is available from the
[ITU-T](https://www.itu.int/rec/T-REC-X.691).
