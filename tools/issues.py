"""Feature rows of COMPATIBILITY.md and the notes that explain the differences found.

A row selects vectors by a regular expression on the vector id (<Module>.<Type>.<n>) or by a
function of the vector.  Rows are tried in order and a vector belongs to the first row that selects
it; vectors selected by no row fall into an automatic row for their module.
"""


def zero_bits(v):
    return v.kind == 'roundtrip' and v.bits == 0


FEATURES = [
    # id, title, clause, selector
    ('EMPTY-ENCODING', 'Value without any bit: the encoding is one zero octet', '11.1.3.1', zero_bits),
    ('INT-EXT-UNBOUNDED', 'Extensible INTEGER whose root has a single bound', '13.1',
     r'^IntegerExtensible\.(ExtSemi|ExtUpper)\.'),
    ('STRING-SIZE-EXT', 'Character string with an extensible size constraint', '30.4',
     r'^(VisibleStringBasic\.Max15Ext|PrintableStringBasic\.From1To10Ext|NumericStringBasic\.Max3Ext|'
     r'BMPStringBasic\.From1To4Ext|PermittedAlphabetSized\.UpperExt)\.'),
    ('ALPHABET-ABOVE-64', 'Permitted alphabet where the characters keep their own value (no re-indexing)',
     '30.5.4', r'^PermittedAlphabet\.(Alnum65|Printable95|Space2Question)\.'),
    ('DEFAULT-IN-EXTENSION', 'DEFAULT value of an extension addition is not encoded', '19.5',
     r'^(SequenceExtensible\.DefaultAddition|SequenceExtensionGroups\.GroupDefault)\.'),
    ('SECOND-ROOT', 'Root components after the extension marker pair', '19.9 NOTE 2',
     r'^SequenceExtensible\.SecondRoot\.'),
    ('EXT-COUNT-ABOVE-64', 'More than 64 extension additions (count as normally small length)', '11.9.3.4',
     r'^SequenceManyExtensions\.(Ext65|Ext130)\.'),
    ('SET-UNTAGGED-CHOICE', 'SET ordering with untagged CHOICE components (the example of clause 21)', '21',
     r'^SetImplicitTags\.'),
    ('CONSTR-INT-UNION', 'INTEGER constrained by a union of ranges or values', '10.3.18',
     r'^ConstraintsIntegerSetArithmetic\.(Union|UnionKeyword|SingleValues|TwoValues|UnionWithMax|UnionWithMin|Mixed)\.'),
    ('CONSTR-INT-INTERSECTION', 'INTEGER constrained by an intersection', '10.3.21',
     r'^ConstraintsIntegerSetArithmetic\.(Intersection|IntersectionKeyword)\.'),
    ('CONSTR-EXCEPT', 'EXCEPT clauses are ignored', '10.3.21',
     r'^(ConstraintsIntegerSetArithmetic\.(Except|ExceptEdge|AllExcept)|ConstraintsSize\.SizeExcept|'
     r'ConstraintsAlphabetNotVisible\.AlphaExcept)\.'),
    ('CONSTR-OPEN-RANGE', 'Range with excluded endpoints (0<..<10)', 'X.680 51.4',
     r'^ConstraintsIntegerSetArithmetic\.OpenRanges\.'),
    ('CONSTR-CONTAINED', 'Contained subtype constraints', '10.3.19',
     r'^ConstraintsIntegerSerial\.(Included|IncludesKeyword|IncludedUnion|IncludedExt)\.'),
    ('CONSTR-INT-SERIAL', 'INTEGER with constraints applied in series, directly or through references', '10.3.20',
     r'^ConstraintsIntegerSerial\.'),
    ('CONSTR-INT-ROOT-GAP', 'Value between two parts of an extension root', '13.1',
     r'^ConstraintsIntegerExtensible\.RootUnion\.'),
    ('CONSTR-USER-DEFINED', 'User-defined constraints (CONSTRAINED BY)', '10.3.3, 10.3.20',
     r'^ConstraintsNotVisible\.UserDefined'),
    ('CONSTR-INNER', 'Inner type constraints (WITH COMPONENT / WITH COMPONENTS)', '10.3.18',
     r'^ConstraintsNotVisible\.(RecNarrowed|RecPresent|ListNarrowed|PickNarrowed)\.'),
    ('CONSTR-SIZE-ON-REFERENCE', 'Size constraint applied to a referenced SEQUENCE OF', '10.3.9',
     r'^ConstraintsNotVisible\.ListSized\.'),
    ('CONSTR-SIZE-UNION', 'Size constraint with a union of sizes', '10.3.10',
     r'^ConstraintsSize\.(SizeUnion|SizeUnionOuter|SizeTwoValues|ListSizeUnion)\.'),
    ('CONSTR-SIZE-SERIAL', 'Size constraints in series, intersected, or applied to a reference', '10.3.20',
     r'^ConstraintsSize\.(SizeSerial|SizeIntersection|StrNarrowed|StrFixed|ExtStrNarrowed)\.'),
    ('CONSTR-ALPHA-SETS', 'Permitted alphabets combined by union and intersection (Annex B examples)',
     '10.3.12, B.2', r'^ConstraintsAlphabet\.(AlphaUnion|AlphaUnionInner|AlphaIntersection|AnnexB|AnnexB235)\.'),
    ('CONSTR-ALPHA-SERIAL', 'Permitted alphabet and size in series or through references', '10.3.20',
     r'^ConstraintsAlphabet\.'),
    ('CONSTR-ALPHA-EXTENSIBLE', 'Extensible permitted alphabet is not PER-visible', '10.3.11',
     r'^ConstraintsAlphabetNotVisible\.(ExtensibleAlphabet|NoteA|NoteB|NoteIntersection)\.'),
    ('CONSTR-STRING-VALUE', 'Single-value and PATTERN constraints on strings are not PER-visible', '10.3.8, 10.3.17',
     r'^ConstraintsAlphabetNotVisible\.'),
    ('REAL-EXACT', 'REAL: mantissa and exponent beyond binary64', '15', r'^RealBinary\.Exact\.'),
    ('REAL-SPECIAL', 'REAL: infinities, NaN and minus zero', '15', r'^RealBinary\.Special\.'),
    ('REJECT-TRAILING-DATA', 'Strictness: octets after the value, padding bits that are not zero', '11.1',
     r'^InvalidNonMinimal\.(Flag|Byte)\.'),
    ('REJECT-NON-MINIMAL', 'Strictness: lengths and integers in more octets than necessary', '11.3.6, 11.4.6, 11.9.3.6',
     r'^InvalidNonMinimal\.(Any|Natural|Octets|Id)\.'),
    ('REJECT-EXT-FORM', 'Strictness: extension forms used for root values', '13.1, 19.1, 11.6',
     r'^InvalidNonMinimal\.(ExtInt|ExtSized|ExtColor|ExtPick|ExtSeq)\.'),
    ('REJECT-REAL-FORM', 'Strictness: REAL forms that CER/DER exclude', '15.3', r'^InvalidNonMinimal\.Num\.'),
]

# Notes shown in the details section: row id -> text.
NOTES = {
    'EMPTY-ENCODING': """
        X.691 11.1.3.1: "If the result of encoding the outermost value is an empty bit string, the bit string
        shall be replaced with a single octet with all bits set to 0." A tool that returns zero octets for
        such a value, or refuses to decode the single zero octet, fails here.""",
    'ChoiceTagOrder': """
        X.691 23.2 numbers the alternatives "taking the alternatives in the canonical order specified in
        Rec. ITU-T X.680 | ISO/IEC 8824-1, 8.6", that is by tag: universal, application, context-specific,
        private, then by tag number. With AUTOMATIC TAGS that is the textual order, which is why the
        difference goes unnoticed in most schemas. In a module with EXPLICIT or IMPLICIT TAGS, or with
        manual tags, the textual order gives a different index.""",
    'SetExplicitTags': """
        Clause 21: the root components of a SET are "sorted into the canonical order" of X.680 8.6 and "shall
        then be encoded as if it had been declared a sequence type". The preamble bits for OPTIONAL and
        DEFAULT components therefore follow the sorted order too. A tool that sorts the components but
        leaves the preamble bits in textual order swaps presence bits whenever two optional components are
        not written in tag order.""",
    'SET-UNTAGGED-CHOICE': """
        The type A is the example printed in clause 21 ("the order in which the components of the set are
        encoded will always be e, b, a"). Failures here can also come from the index of the untagged CHOICE
        components (see the CHOICE tag order row).""",
    'DirectoryEntry': """
        A SET with tags of three classes and with optional and default components, so the preamble order
        described under "SET in an EXPLICIT TAGS module" decides every encoding.""",
    'DEFAULT-IN-EXTENSION': """
        19.5: "For BASIC-PER, encodings of components marked DEFAULT shall always be absent if the value to
        be encoded is the default value of a simple type". The sentence is not limited to the extension
        root, and 19.9 applies 19.2 to 19.6 to extension addition groups explicitly. An extension addition
        that has its default value is therefore absent, and if no other addition is present the extension
        bit is 0. Decoders have to accept both forms; the explicit form is given as `decode-only` vectors.""",
    'CONSTR-INT-ROOT-GAP': """
        For INTEGER (1..5 | 10..20, ...), 13.1 sets the extension bit "if the value to be encoded is not
        within the range of the extension root". The value 7 is not a root value, but lies within the range
        1..20, and Annex B.2.2.5 says that such values "encode in PER as root values". The reference
        encodes it in the five-bit root field. Tools that test membership of the root set send it as an
        extension value instead, or refuse it; the extension form is in the corpus as a `decode-only`
        vector. Tagged `interpretation`.""",
    'CONSTR-USER-DEFINED': """
        10.3.20 NOTE 1: "If the final constraint in a serial application is not PER-visible, then the type is
        not extensible for PER-encodings, and is encoded without an extension bit." So
        INTEGER (0..7, ...) (CONSTRAINED BY {...}) takes three bits and no extension bit. Tools that drop the
        user-defined constraint without applying this rule keep the extension bit.""",
    'CONSTR-EXCEPT': """
        10.3.21: "If a constraint has an EXCEPT clause, the EXCEPT and the following value set is completely
        ignored". INTEGER (0..10 EXCEPT 10) keeps the upper bound 10, and a permitted alphabet
        FROM ("A".."Z") EXCEPT FROM ("Q") keeps 26 characters.""",
    'CONSTR-SIZE-UNION': """
        10.3.10 defines one effective size constraint for the type; the length field uses its lowest and
        highest size (Annex B.2.1.11: SIZE (20) and SIZE (3) in a union give 3..20). SIZE (4) | SIZE (8)
        encodes the length in three bits as size - 4.""",
    'CONSTR-ALPHA-SETS': """
        The types AnnexB and AnnexB235 are the examples of X.691 B.2.1.10 and B.2.3.5, whose effective
        constraints are stated there: SIZE (3..20) with FROM ("A".."K"), and SIZE (10..20) with FROM ("AB").""",
    'CONSTR-ALPHA-EXTENSIBLE': """
        10.3.11: a permitted-alphabet constraint that is extensible is not PER-visible. The types NoteA and
        NoteB are the examples of 10.3.20 NOTE 2, which states that both have "the entire IA5String
        alphabet" and the effective size constraint SIZE (1..4).""",
    'EXT-COUNT-ABOVE-64': """
        19.8 encodes the number of extension additions "as a normally small length" (11.9.3.4): for more than
        64 additions a single bit 1 is followed by a general length determinant holding the number itself.
        This is not the normally small non-negative whole number of 11.6, which would hold the number minus
        one after a different prefix.""",
    'SECOND-ROOT': """
        19.9 NOTE 2: root components defined after the extension marker pair "are encoded as if they were
        defined immediately before the extension marker pair": their presence bits are in the root preamble
        and their values precede the extension additions.""",
    'IntegerSemiConstrained': """
        11.7: a semi-constrained whole number is sent as the offset from the lower bound, as a non-negative
        binary integer in the fewest octets, after a length. For INTEGER (0..MAX) the value 128 is 01 80 and
        255 is 01 FF; a 2's-complement encoding (02 00 80) is the unconstrained form of 11.8 and is wrong
        here.""",
    'IntegerExtensibleUnbounded': """
        B.3 gives the type A ::= INTEGER (MIN .. MAX, ..., 1..10) and states: "A is extensible, but the root is
        unconstrained and the extensibility bit is always set to zero". 13.1 adds the bit because an extension
        marker is present; the missing bounds do not matter. The value 5 is therefore 0, then 01 05.""",
    'ConstraintsSizeExtensibleUnbounded': """
        The same rule for sizes. B.3 describes its type A15 as having "an extensible effective size
        constraint, but from MIN to MAX, with all values in the root, encoding with an extensibility bit
        always set to zero".""",
    'ConstraintsMinMaxOfParent': """
        A serial constraint selects values of its parent type. B.3, type A4, INTEGER (1..32) (MIN .. 63):
        "MIN is 1, and 63 is illegal". X.691 has no such example for sizes; the types with an open size range
        are tagged `interpretation`, and are encoded with the sizes the parent also permits.""",
    'REJECT-TRAILING-DATA': """
        These encodings decode to a value but carry non-zero padding bits or octets after the value. Whether
        a decoder reports this depends on its interface (some return the number of bits consumed and leave
        the check to the caller); accepting them is shown as 🟡.""",
}

# Text shown for one tool in a row: (tool, row id) -> text.
TOOL_NOTES = {}

# Markdown text of the "Findings" section.
FINDINGS = """
Every disagreement between the tools and the reference was checked against the text of X.691. In
each case the text supports the reference, and nearly always at least one tool agrees with it. The lists
below give the cause of the failures, tool by tool; the [details](#details-of-the-failures) give
an example vector for each.

"Not testable" is mostly about the ASN.1 compiler of a tool, not its PER codec: one construct that
the compiler does not accept makes every vector of that type untestable.

### Errors shared by several tools

| Rule | X.691 | Tools that break it | Tools that follow it |
|---|---|---|---|
| The index of a CHOICE alternative follows the canonical order of the tags, not the order of the text. The two differ as soon as tags are not automatic. | 23.2, X.680 8.6 | Erlang/OTP, pycrate, asn1tools, rasn, asn1-per-ts | asn1c |
| The components of a SET are sorted by tag, then encoded as a SEQUENCE; the bits for OPTIONAL and DEFAULT components are in sorted order too. | 21 | Erlang/OTP and pycrate (sorted components, bits in text order) | asn1c, asn1tools |
| An extension addition with a DEFAULT, set to its default value, is not encoded. | 19.5 | Erlang/OTP, pycrate, asn1tools, asn1-per-ts | asn1c |
| Components after the second `...` belong to the root. | 19.9 NOTE 2 | asn1c, pycrate (both treat them as additions) | Erlang/OTP, asn1tools, asn1-per-ts |
| A value of zero bits is sent as one zero octet. | 11.1.3.1 | asn1tools (sends nothing) | the other five |
| The number of extension additions is a normally small length: above 64 it takes the general form. | 11.9.3.4 | pycrate, asn1tools | asn1c, Erlang/OTP, rasn, asn1-per-ts |
| An extensible constraint without any bound, `INTEGER (MIN..MAX, ...)`, still gives an extension bit. | 13.1, B.3 | asn1c, Erlang/OTP, rasn, asn1-per-ts | pycrate; asn1tools decodes it but cannot encode it |
| A constraint applied after an extensible one removes the extensibility; an extensible permitted alphabet is ignored. | 10.3.20, 10.3.11 | each tool on some combination, see area 14 | asn1c passes all but two rows of area 14 |
| A decoder refuses encodings that no encoder can produce (wrong padding, non-minimal lengths, values outside the type). | 11.1.2, 11.9.3 | all six accept some of them | |

### asn1c (mouse07410 fork)

The adapter runs the PER codec alone. The generated constraint checker is left out because it
refuses every value outside the root of an extensible constraint (`ASN1C_CHECK=1` adds it).

- Components after the second `...` of a SEQUENCE are treated as extension additions. This breaks
  the X.691 A.4 example itself.
- `NumericString (FROM ("0".."7"))` and similar: the field width is right but the characters keep
  the index they have in the full NumericString alphabet (30.5.4).
- `INTEGER (MIN..0, ...)` and `INTEGER (MIN..MAX, ...)` get no extension bit.
- SEQUENCE OF and SET OF with `SIZE (0..MAX, ...)`: the extension bit is 1 for a list that is not
  empty, although every size is in the root.
- A bound of 2^64 or more is dropped without a message and the type is encoded as unconstrained.
  Ranges that need 64 bits fail at run time; bounds of 128 bits and more do not compile.
- The decoder refuses SEQUENCE OF values of more than 200 small elements (`INTEGER (0..1)`, NULL,
  `INTEGER (0..255)`): a guard against "compression bombs" fires. This also blocks fragmented lists.
- An OCTET STRING shorter than the root of its extensible size gets no extension bit.
- A contained subtype of a type with an extensible alphabet still applies that alphabet (10.3.20 NOTE 2).
- The generated C does not compile for `SET { }` and for an object set that contains NULL.
- Not accepted by the compiler: `[[ 2: ... ]]` with a version number, a CHOICE value as DEFAULT,
  `0<..<10`, `''B`, quadruples, INSTANCE OF.
- The codec alone validates little: 40 invalid encodings are decoded and 5 values outside their
  type are encoded.
- Always sorts SET OF components and always encodes a composite DEFAULT value. Both are allowed.
- API limits: OID arcs are 32 bits, REAL values must fit a C double.

### Erlang/OTP asn1

The adapter uses the record mapping (`[uper]`). The `maps` option adds compiler errors of its own
in OTP 25 (`ERLANG_ASN1_MODE=maps` selects it).

- CHOICE index in text order.
- SET: the components are sorted, but the bits for OPTIONAL and DEFAULT components stay in text
  order. A SET with a `[[ ]]` group counts the group as two additions.
- SEQUENCE: when a `[[ ]]` group of two or more components is followed by another addition, the
  generated encoder reads the wrong fields of the record. It then fails or drops the later
  addition. Decoding is right.
- An extension addition with its DEFAULT value is encoded.
- A constraint applied to a type reference is ignored: with `Byte ::= INTEGER (0..255)`,
  `Byte (0..15)` still takes 8 bits. The same for SIZE on a referenced SEQUENCE OF. With MIN the
  parent's bounds are lost too: with `Base ::= INTEGER (10..100)`, `Base (MIN..50)` is unconstrained.
- A constraint applied after an extensible one keeps the extension bit (10.3.20). EXCEPT and
  INCLUDES make the type unconstrained; an intersection keeps its first operand; a union of sizes
  becomes unconstrained.
- `OCTET STRING (SIZE (2..MAX, ...))` gets no extension bit; the same for `INTEGER (MIN..MAX, ...)`
  and for `SIZE (0..MAX, ...)` on every type.
- `UTCTime (SIZE (13))`: the size is applied, although constraints on the time types are not
  PER-visible. The length octet is missing.
- REAL: zero, PLUS-INFINITY and MINUS-INFINITY can be neither encoded nor decoded; NaN, minus zero
  and exponents of four octets fail on decode.
- A fragmented UTF8String loses everything after the first fragment on decode, without an error.
- A permitted alphabet of one character generates Erlang code that does not compile.
- OBJECT IDENTIFIER arcs are limited to 16 octets on decode.
- The decoder does not validate: ranges, sizes, alphabets, UTF-8, minimal forms and padding are
  not checked. All 58 invalid encodings that are not truncated are accepted. The encoder accepts
  characters outside IA5String, PrintableString and VisibleString.
- Internal compiler errors on `(0..10 | 100..MAX)`, a range that is open at
  one end applied to a type whose range is open at the other end (`Positive (MIN..10)` with `Positive ::= INTEGER (1..MAX)`), `SIZE (MIN..5)`, `SIZE (1..8 EXCEPT 3)`,
  `FROM ("ABCD", ...)`, quadruples, and a `''B` default in an object class. ISO646String is unknown.
- Not tested: open types with a component relation constraint (`{Operations}{@code}`). Erlang
  takes the value of the actual type there, the corpus has its encoding.

### pycrate

- CHOICE index in text order; SET optional bits in text order.
- Components after the second `...` are treated as additions (also X.691 A.4).
- With more than 64 extension additions the count is sent as a normally small number, not a length.
- Extension additions with their DEFAULT value are encoded; `[[ ]]` groups whose components all
  have DEFAULT values raise an error; SET with a `[[ ]]` group raises `AttributeError`.
- COMPONENTS OF: the included components are encoded in the wrong place.
- A string type whose alphabet has one character (zero bits per character) raises `NameError` on decode.
- REAL: PLUS-INFINITY, MINUS-INFINITY and NOT-A-NUMBER cannot be encoded; base 10 values get a
  wrong NR3 form; an exponent of four octets or more gets a wrong length.
- IA5String refuses DEL (0x7F).
- The extension marker of a constraint on a constrained type is lost: with
  `Base ::= INTEGER (10..100)`, `Base (MIN..50, ...)` gets no extension bit.
- Fragmented BIT STRING: the fragments are counted in octets instead of bits. Fragmented UTF8String
  and one-character strings fail on decode.
- The decoder checks very little: 40 invalid encodings are accepted.
- Not accepted by the compiler: `^`, `|` and EXCEPT inside FROM or SIZE, INCLUDES, some
  parenthesised unions.

### asn1tools

- A semi-constrained INTEGER (`INTEGER (5..MAX)`) is encoded as an unconstrained one: two's
  complement of the value instead of the offset from the lower bound (13.2.3). 141 of 153 vectors,
  and every schema with `INTEGER (0..MAX)` in the composite area.
- A value of zero bits is returned as zero octets. The same error inside an open type: an
  extension addition of zero bits (NULL, an empty SEQUENCE) is sent with length 0 instead of one
  zero octet (11.2.1).
- CHOICE index in text order.
- An extensible SIZE on BIT STRING, OCTET STRING and character strings is "not yet implemented"
  for sizes outside the root; this is why 15 of the X.691 A.3 vectors fail. An extensible INTEGER
  or SIZE with an open end (MIN or MAX) is decoded with its extension bit, but encoding it raises a
  TypeError (except on character strings). With only a lower bound, the offset from that bound is
  missing in an extensible INTEGER too.
- Unions, intersections and serial constraints: only part of the constraint is used.
- Permitted alphabet on NumericString and PrintableString: the 30.5.4 rule that decides whether
  characters are re-indexed is not applied. FROM on BMPString and UniversalString is ignored, and
  so is SIZE on UniversalString.
- More than 64 extension additions is refused; default-valued additions are encoded.
- A component set to its DEFAULT value is still encoded for some types; a DEFAULT of SEQUENCE or
  CHOICE type breaks the decoder.
- Open types constrained by an information object set, and fragmented open types, are encoded wrong.
- REAL: base 10 is not supported, exponents of three octets are refused, mantissas beyond 53 bits
  lose precision.
- OBJECT IDENTIFIER: a first octet group of 120 or more is decoded as arc 3 (`2.80` becomes `3.0`).
- Unknown types: RELATIVE-OID, ISO646String, T61String, VideotexString.

### rasn (with rasn-compiler)

Most of the untestable vectors come from rasn-compiler: the generated Rust does not compile, or a
construct is dropped.

- CHOICE index in text order. A CHOICE nested without tag in a CHOICE fails ("Selected Variant not found").
- ENUMERATED index follows the text, not the values (14.1): `{ c(3), a(1), b(2) }` is encoded wrong.
- A constraint under an explicit tag is lost: `[APPLICATION 7] INTEGER (0..15)` takes 8 bits or more.
- UniversalString is encoded as UTF8String. BMPString refuses U+FFFF.
- RELATIVE-OID is treated as OBJECT IDENTIFIER. OID arcs of 2^32 and more are refused.
- COMPONENTS OF: the included components are placed at the end.
- A SET with an absent DEFAULT component cannot be decoded ("Missing field"); this breaks the
  X.691 A.1 and A.2 values.
- A mandatory extension addition is a mandatory field in Rust, so an encoding of the previous
  version cannot be decoded.
- `INTEGER (MIN..MAX, ...)` and `SIZE (MIN..MAX, ...)` get no extension bit; `SIZE (0..MAX, ...)` does.
- Union of ranges: only the first is used. Contained subtypes and named-number bounds are ignored.
  The extension marker of the last constraint of a series is lost; the extension bit stays after
  CONSTRAINED BY.
- Ranges beyond 128 bits fail; `INTEGER (-2^127..2^127-1)` cannot decode its own output.
- REAL is not supported in PER.
- Does not compile: SET with a constrained component, `SET { }`, `[[ ]]` in CHOICE and SET,
  components after the second `...`, a DEFAULT of SEQUENCE or CHOICE type, a DEFAULT on an
  extension addition, INSTANCE OF. An inline ENUMERATED with a DEFAULT loses the DEFAULT.

### asn1-per-ts

The codec itself passes almost everything it can be given. The schema parser is the limit: 1363
vectors are in types it does not parse.

Errors of version 2.2.0 (most of them reported as [issues 52 to 58](https://github.com/sysdevrun/asn1-per-ts/issues)
of asn1-per-ts):

- CHOICE index in text order when the module does not use AUTOMATIC TAGS.
- A constraint on a type reference replaces the constraint of the referenced type instead of
  intersecting with it: with `Base ::= INTEGER (0..100)`, `Base (MIN..50)` loses its lower bound.
- A bound beyond 2^53 is rounded while parsing: `INTEGER (-9007199254740993..MAX)` encodes 0 as
  `0720000000000000` instead of `0720000000000001`.
- Numbers beyond 2^53 are rounded in ENUMERATED too, so two enumerations can get the same index.
- A constraint that is extensible but has no bound, `INTEGER (MIN..MAX, ...)`, gets no extension bit.
- An extension addition with a DEFAULT is encoded when it has the default value, and is not filled
  in on decode when absent.
- Invalid UTF-8 is replaced by U+FFFD without an error, and a leading U+FEFF is dropped.
- The decoder does not check that the input is used up. It accepts 32 invalid or non-minimal
  encodings, among them a zero-octet INTEGER and a zero-octet open type.

Limits:

- INTEGER values and bounds beyond 2^53 are refused (also a bound of exactly 2^53).
- Lengths of 16384 and more (fragmentation, 11.9.3.8) are not supported.
- Not parsed: named numbers and named bits, `SET { }`, `[[ ]]`, FROM, REAL, tags, `|` `^` EXCEPT,
  additions after `...` in a constraint, a DEFAULT of SEQUENCE type, NumericString, PrintableString,
  BMPString, SET OF, value assignments, a module identifier with an OID, `/* */` comments.
- `T ::= SEQUENCE OF T` overflows the stack.
"""
