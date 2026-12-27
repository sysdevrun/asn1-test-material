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
NOTES = {}

# Text shown for one tool in a row: (tool, row id) -> text.
TOOL_NOTES = {}

# Markdown text of the "Findings" section.
FINDINGS = '''
(to be written)
'''
