"""PER-visible constraints (10.3) and effective constraints (Annex B).

The model given to the reference encoder is the effective constraint, derived by hand from 10.3 and
Annex B; the ASN.1 text is what a tool has to analyse to arrive at the same model.
"""
from refuper.ir import *
from refuper.dsl import module, V

UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'

# ------------------------------------------------------------------ integers
m = module('ConstraintsIntegerSetArithmetic', '14-constraints', 'INTEGER: unions, intersections and EXCEPT',
           doc='''Only the lowest and the highest permitted value matter for the encoding; holes in the value
           set are ignored.  An EXCEPT clause is ignored entirely (10.3.21).''',
           clauses=['10.3.18', '10.3.21', '13.2.2'], tags=['constraints', 'integer', 'set-arithmetic'])
m.add('Union', Integer(1, 20, asn1='INTEGER (1..5 | 10..20)'), [1, 5, 10, 20],
      note='effective range 1..20: five bits')
m.add('UnionKeyword', Integer(1, 20, asn1='INTEGER (1..5 UNION 10..20)'), [1, 20])
m.add('SingleValues', Integer(1, 7, asn1='INTEGER (1 | 3 | 7)'), [1, 3, 7], note='effective range 1..7: three bits')
m.add('TwoValues', Integer(0, 1000, asn1='INTEGER (0 | 1000)'), [0, 1000], note='ten bits, not one')
m.add('Intersection', Integer(5, 10, asn1='INTEGER (1..10 ^ 5..20)'), [5, 7, 10], note='effective range 5..10')
m.add('IntersectionKeyword', Integer(5, 10, asn1='INTEGER (1..10 INTERSECTION 5..20)'), [5, 10])
m.add('Except', Integer(0, 10, asn1='INTEGER (0..10 EXCEPT 5)'), [0, 4, 6, 10],
      note='EXCEPT ignored: effective range 0..10')
m.add('ExceptEdge', Integer(0, 10, asn1='INTEGER (0..10 EXCEPT 10)'), [0, 9],
      note='even though 10 is excluded the upper bound stays 10 for PER: four bits', tags=['interpretation'])
m.add('AllExcept', Integer(asn1='INTEGER (ALL EXCEPT 0)'), [1, -1, 1000],
      note='ALL EXCEPT ...: nothing PER-visible remains, the type is unconstrained', tags=['interpretation'])
m.add('Mixed', Integer(-5, 100, asn1='INTEGER ((-5..5 | 50..100) ^ (-100..200))'), [-5, 0, 50, 100])
m.add('OpenRanges', Integer(1, 9, asn1='INTEGER (0<..<10)'), [1, 5, 9], note='0<..<10 means 1..9', tags=['open-range'])
m.add('UnionWithMax', Integer(0, None, asn1='INTEGER (0..10 | 100..MAX)'), [0, 10, 100, 100000],
      note='union with an unbounded part: semi-constrained from 0')
m.add('UnionWithMin', Integer(None, 10, asn1='INTEGER (MIN..-1 | 5..10)'), [-1000, -1, 5, 10],
      note='no lower bound: unconstrained encoding')

m = module('ConstraintsIntegerSerial', '14-constraints', 'INTEGER: serial constraints and constrained references',
           doc='''A constraint applied to an already constrained type narrows it; the last constraint decides on
           extensibility (X.680 50.11, X.691 10.3.20).''',
           clauses=['10.3.20', '13.1', '13.2.2'], tags=['constraints', 'integer', 'serial-constraints'])
m.add('Serial', Integer(10, 20, asn1='INTEGER (0..100) (10..20)'), [10, 15, 20])
m.add('SerialDropsExt', Integer(10, 20, asn1='INTEGER (0..100, ...) (10..20)'), [10, 20],
      note='the second constraint is not extensible, so the result is not extensible: no extension bit')
m.add('SerialAddsExt', Integer(10, 20, ext=True, asn1='INTEGER (0..100) (10..20, ...)'), [10, 20],
      note='extensible root 10..20; values outside 0..100 are not in the parent type')
m.add('Byte', Integer(0, 255), [0, 255])
m.add('Nibble', Integer(0, 15, asn1='Byte (0..15)'), [0, 15], note='reference narrowed: four bits')
m.add('NibbleOfNibble', Integer(4, 7, asn1='Nibble (4..7)'), [4, 7], note='two levels of narrowing: two bits')
m.add('ExtBase', Integer(0, 7, ext=True), [0, 7, 8])
m.add('ExtBaseAlias', Integer(0, 7, ext=True, asn1='ExtBase'), [0, 7, 8, -1],
      note='a plain reference keeps the extensibility of the referenced type')
m.add('ExtBaseNarrowed', Integer(0, 3, asn1='ExtBase (0..3)'), [0, 3],
      note='constraining an extensible type removes its extensibility: two bits, no extension bit')
m.add('ExtBaseNarrowedExt', Integer(0, 3, ext=True, asn1='ExtBase (0..3, ...)'), [0, 3],
      note='extensible again, with root 0..3')
m.add('Included', Integer(0, 255, asn1='INTEGER (Byte)'), [0, 255], note='contained subtype', tags=['contained-subtype'])
m.add('IncludesKeyword', Integer(0, 255, asn1='INTEGER (INCLUDES Byte)'), [0, 255], tags=['contained-subtype'])
m.add('IncludedUnion', Integer(0, 1000, asn1='INTEGER (Byte | 1000)'), [0, 255, 1000], tags=['contained-subtype'])
m.add('IncludedExt', Integer(0, 7, asn1='INTEGER (ExtBase)'), [0, 7],
      note='a contained subtype brings in only the root values and no extensibility (X.680 51.3.3 / 50.11): '
           'three bits, no extension bit', tags=['contained-subtype', 'interpretation'])
m.encode_reject('SerialDropsExt', 21, 'not extensible any more')
m.encode_reject('ExtBaseNarrowed', 4, 'not extensible any more')

m = module('ConstraintsIntegerBounds', '14-constraints', 'INTEGER: MIN, MAX, named numbers and value references',
           clauses=['13.2.2', '13.2.3', '13.2.4', '11.5.2'], tags=['constraints', 'integer'],
           extra='''lowest INTEGER ::= -20
highest INTEGER ::= 43
sixteen INTEGER ::= 16
''')
m.add('MinToMax', Integer(asn1='INTEGER (MIN..MAX)'), [0, -1, 128])
m.add('MinTo10', Integer(None, 10, asn1='INTEGER (MIN..10)'), [10, 0, -129])
m.add('ZeroToMax', Integer(0, None, asn1='INTEGER (0..MAX)'), [0, 255, 256])
m.add('ByValueRef', Integer(-20, 43, asn1='INTEGER (lowest..highest)'), [-20, 0, 43],
      note='bounds given by value references: range 64, six bits', tags=['value-reference'])
m.add('ByValueRefSingle', Integer(16, 16, asn1='INTEGER (sixteen)'), [16], tags=['value-reference', 'zero-bits'])
m.add('ByNamedNumber', Integer(3, 10, named=[('lo', 3), ('hi', 10)], asn1='INTEGER { lo(3), hi(10) } (lo..hi)'),
      [3, 10], tags=['named-numbers'])
m.add('BaseRange', Integer(0, 100), [0, 100])
m.add('ParentMin', Integer(0, 50, asn1='BaseRange (MIN..50)'), [0, 50],
      note='MIN refers to the lowest value of the parent type: 0..50', tags=['min-max-of-parent'])
m.add('ParentMax', Integer(50, 100, asn1='BaseRange (50..MAX)'), [50, 100],
      note='MAX refers to the highest value of the parent type: 50..100', tags=['min-max-of-parent'])

m = module('ConstraintsMinMaxOfParent', '14-constraints', 'MIN and MAX in a constraint on a constrained type',
           doc='''A serial constraint selects from the values of its parent type, so an open end never widens
           the parent: MIN and MAX in a value range stand for the bounds of the parent (B.3, type A4: "MIN is
           1").  An open size range keeps the size bounds of the parent; no example of X.691 shows that
           case, and the encoding follows from 10.3.10 (a size is permitted if some value of the constrained
           type has it), so those types are tagged `interpretation`.''',
           clauses=['10.3.20', 'B.3'], tags=['constraints', 'serial-constraints', 'min-max-of-parent'])
m.add('Base', Integer(10, 100), [10, 100])
m.add('BaseMinToMax', Integer(10, 100, asn1='Base (MIN..MAX)'), [10, 55, 100], note='unchanged: 10..100')
m.add('BaseMinTo50', Integer(10, 50, asn1='Base (MIN..50)'), [10, 50], note='10..50: six bits')
m.add('BaseTwice', Integer(20, 50, asn1='BaseMinTo50 (20..MAX)'), [20, 50], note='20..50: five bits')
m.add('BaseMinTo50Ext', Integer(10, 50, ext=True, asn1='Base (MIN..50, ...)'), [10, 50],
      note='extensible root 10..50: extension bit, then six bits', tags=['extensible'])
m.add('Inline', Integer(1, 20, asn1='INTEGER (1..32) (MIN..20)'), [1, 20], note='1..20: five bits')
m.add('Positive', Integer(1, None), [1, 256])
m.add('PositiveTo10', Integer(1, 10, asn1='Positive (MIN..10)'), [1, 10],
      note='one bound from the parent, one from the constraint: 1..10')
m.add('PositiveFrom5', Integer(5, None, asn1='Positive (5..MAX)'), [5, 260],
      note='the parent has no upper bound: semi-constrained from 5')
m.add('ExtBase', Integer(10, 100, ext=True), [10, 100, 101], tags=['extensible'])
m.add('ExtBaseTo50', Integer(10, 50, asn1='ExtBase (MIN..50)'), [10, 50],
      note='only the root of the parent counts, and the result is not extensible: 10..50, no extension bit')
m.add('ExtBaseFrom50', Integer(50, 100, asn1='ExtBase (50..MAX)'), [50, 100],
      note='only the root of the parent counts, and the result is not extensible: 50..100, no extension bit')
size_tags = ['size']
open_size = ['size', 'interpretation']
size_clauses = ['10.3.10']
m.add('Octets', OctetString(2, 8), [bytes(2), bytes(8)], clauses=size_clauses, tags=size_tags)
m.add('OctetsFrom4', OctetString(4, 8, asn1='Octets (SIZE (4..MAX))'), [bytes(4), bytes(8)],
      note='sizes 4..8: three bits of length', clauses=size_clauses, tags=open_size)
m.add('OctetsTo5', OctetString(2, 5, asn1='Octets (SIZE (MIN..5))'), [bytes(2), bytes(5)],
      note='sizes 2..5: two bits of length', clauses=size_clauses, tags=open_size)
m.add('OctetsInline', OctetString(4, 8, asn1='OCTET STRING (SIZE (2..8)) (SIZE (4..MAX))'), [bytes(4), bytes(8)],
      clauses=size_clauses, tags=open_size)
m.add('ExtOctets', OctetString(2, 8, ext=True), [bytes(2), bytes(9)], clauses=size_clauses, tags=size_tags + ['extensible'])
m.add('ExtOctetsFrom4', OctetString(4, 8, asn1='ExtOctets (SIZE (4..MAX))'), [bytes(4), bytes(8)],
      note='sizes 4..8, not extensible', clauses=size_clauses, tags=open_size)
m.add('Bits', BitString(2, 8), ['10', '10101010'], clauses=size_clauses, tags=size_tags)
m.add('BitsFrom4', BitString(4, 8, asn1='Bits (SIZE (4..MAX))'), ['1010', '10101010'], clauses=size_clauses, tags=open_size)
m.add('Text', CharString('IA5String', 2, 8), ['ab', 'abcdefgh'], clauses=size_clauses, tags=size_tags)
m.add('TextFrom4', CharString('IA5String', 4, 8, asn1='Text (SIZE (4..MAX))'), ['abcd', 'abcdefgh'], clauses=size_clauses, tags=open_size)
m.add('TextTo5', CharString('IA5String', 2, 5, asn1='Text (SIZE (MIN..5))'), ['ab', 'abcde'], clauses=size_clauses, tags=open_size)
m.add('List', SequenceOf(Integer(0, 7), 2, 8), [[1, 2], [0, 1, 2, 3, 4, 5, 6, 7]], clauses=size_clauses, tags=size_tags)
m.add('ListFrom4', SequenceOf(Integer(0, 7), 4, 8, asn1='List (SIZE (4..MAX))'),
      [[1, 2, 3, 4], [0, 1, 2, 3, 4, 5, 6, 7]], clauses=size_clauses, tags=open_size)
m.add('ListTo5', SequenceOf(Integer(0, 7), 2, 5, asn1='List (SIZE (MIN..5))'), [[1, 2], [1, 2, 3, 4, 5]], clauses=size_clauses, tags=open_size)
m.encode_reject('BaseMinTo50', 9, 'below the lower bound of the parent type')
m.encode_reject('BaseTwice', 51, 'above the upper bound of the parent type')
m.encode_reject('OctetsFrom4', bytes(9), 'longer than the parent type permits', clauses=size_clauses, tags=open_size)
m.encode_reject('OctetsTo5', bytes(1), 'shorter than the parent type permits', clauses=size_clauses, tags=open_size)
m.add('BaseLast', Integer(100, 100, asn1='Base (100..MAX)'), [100], note='one value is left: no bits', tags=['zero-bits'])
m.add('OctetsLast', OctetString(8, 8, asn1='Octets (SIZE (8..MAX))'), [bytes(range(8))],
      note='one size is left: no length field', clauses=size_clauses, tags=open_size)
m.add('OctetsFrom4Ext', OctetString(4, 8, ext=True, asn1='Octets (SIZE (4..MAX, ...))'), [bytes(4), bytes(8)],
      note='extensible root 4..8: extension bit, then three bits of length', clauses=size_clauses,
      tags=open_size + ['extensible'])
m.encode_reject('ExtBaseTo50', 60, 'in the root of the parent type, above the new upper bound')
m.encode_reject('ExtBaseFrom50', 101, 'an extension value of the parent type: the constraint drops the extensibility')
m.encode_reject('ExtOctetsFrom4', bytes(9), 'an extension size of the parent type: the constraint drops the extensibility',
                clauses=size_clauses, tags=open_size)

m = module('ConstraintsIntegerExtensible', '14-constraints', 'INTEGER: extensible constraints in combination',
           clauses=['13.1', '10.3.20', '10.4.3'], tags=['constraints', 'integer', 'extensible'])
m.add('RootUnion', Integer(1, 20, ext=True, asn1='INTEGER (1..5 | 10..20, ...)'), [1, 20, 0, 21, V(7, 'between the root parts')],
      note='root 1..20 for PER; 7 lies within those bounds and encodes as a root value',
      tags=['interpretation'])
m.decode_only('RootUnion', 7, 'the same value 7 sent as an extension value: tools that test membership of the root '
              'value set (1..5 | 10..20) instead of its range produce this', hex='80 83 80',
              tags=['interpretation'])
m.add('WithAdditions', Integer(1, 10, ext=True, asn1='INTEGER (1..10, ..., 11..20)'), [1, 10, 11, 20])
m.add('AdditionInsideRoot', Integer(0, 10, ext=True, asn1='INTEGER (0..10, ..., 5)'), [5, 0, 10], clauses=['10.4.3'])
m.add('AdditionBelowRoot', Integer(10, 20, ext=True, asn1='INTEGER (10..20, ..., 0..9)'), [10, 20, 0, 9])
m.add('ExtSingleValue', Integer(7, 7, ext=True, asn1='INTEGER (7, ...)'), [7, 8])

m = module('ConstraintsNotVisible', '14-constraints', 'Constraints that are not PER-visible',
           doc='''User-defined constraints, constraints on types other than INTEGER and the known-multiplier
           strings, and inner type constraints do not change the encoding (10.3.3, 10.3.18).  A
           non-visible constraint applied in series still removes earlier extensibility (10.3.20).''',
           clauses=['10.3.3', '10.3.18', '10.3.20'], tags=['constraints', 'per-invisible'])
m.add('UserDefined', Integer(asn1='INTEGER (CONSTRAINED BY { -- must be prime -- })'), [2, 3, 65537],
      note='user-defined constraint only: unconstrained', tags=['user-defined-constraint'])
m.add('UserDefinedAfterRange', Integer(0, 7, asn1='INTEGER (0..7) (CONSTRAINED BY { -- odd -- })'), [1, 7],
      note='the range stays visible: three bits', tags=['user-defined-constraint'])
m.add('UserDefinedAfterExt', Integer(0, 7, asn1='INTEGER (0..7, ...) (CONSTRAINED BY { -- odd -- })'), [1, 7],
      note='10.3.20 NOTE 1: the non-visible final constraint removes the extensibility: three bits, no '
           'extension bit', tags=['user-defined-constraint', 'interpretation'])
m.add('BooleanTrue', Boolean(asn1='BOOLEAN (TRUE)'), [True], note='still one bit')
m.add('Color', Enumerated(['red', 'green', 'blue', 'white']), ['red', 'white'])
m.add('Warm', Enumerated(['red', 'green', 'blue', 'white'], asn1='Color (red | white)'), ['red', 'white'],
      note='a subset of an ENUMERATED is encoded like the parent: two bits (14.3 NOTE)')
m.add('RealRange', Real(asn1='REAL (0..100)'), [0.0, 1.0, 100.0], note='10.3.14', clauses=['10.3.14'])
m.add('OidFixed', ObjectIdentifier(asn1='OBJECT IDENTIFIER ({ 1 2 3 })'), ['1.2.3'])
m.add('Rec', Sequence([F('a', Integer(0, 255)), OPT('b', Boolean())]), [{'a': 1}, {'a': 1, 'b': True}])
m.add('RecNarrowed', Sequence([F('a', Integer(0, 255)), OPT('b', Boolean())],
                              asn1='Rec (WITH COMPONENTS { a (0..15), b ABSENT })'),
      [{'a': 1}, {'a': 15}],
      note='inner type constraint: a still takes eight bits and the presence bit of b is still encoded',
      tags=['inner-type-constraint'])
m.add('RecPresent', Sequence([F('a', Integer(0, 255)), OPT('b', Boolean())],
                             asn1='Rec (WITH COMPONENTS { ..., b PRESENT })'),
      [{'a': 1, 'b': False}], tags=['inner-type-constraint'])
m.add('List', SequenceOf(Integer(0, 255)), [[1, 2]])
m.add('ListNarrowed', SequenceOf(Integer(0, 255), asn1='List (WITH COMPONENT (0..15))'), [[1, 15]],
      note='inner type constraint on the components: still eight bits each', tags=['inner-type-constraint'])
m.add('ListSized', SequenceOf(Integer(0, 255), 1, 4, asn1='List (SIZE (1..4))'), [[1], [1, 2, 3, 4]],
      note='a size constraint on a referenced SEQUENCE OF is PER-visible', clauses=['10.3.9'])
m.add('Pick', Choice([F('n', Integer(0, 255)), F('b', Boolean())]), [{'n': 1}])
m.add('PickNarrowed', Choice([F('n', Integer(0, 255)), F('b', Boolean())],
                             asn1='Pick (WITH COMPONENTS { n })'), [{'n': 1}],
      note='the index is still encoded although only one alternative is permitted (23.1)',
      clauses=['23.1'], tags=['inner-type-constraint'])

# --------------------------------------------------------------------- sizes
m = module('ConstraintsSize', '14-constraints', 'Size constraints in combination',
           doc='The effective size constraint keeps the smallest and the largest permitted size (10.3.10).',
           clauses=['10.3.9', '10.3.10'], tags=['constraints', 'size'])
m.add('SizeUnion', OctetString(1, 12, asn1='OCTET STRING (SIZE (1..4 | 8..12))'), [b'\x01', bytes(4), bytes(8), bytes(12)],
      note='effective size 1..12: four bits of length')
m.add('SizeUnionOuter', OctetString(4, 8, asn1='OCTET STRING (SIZE (4) | SIZE (8))'), [bytes(4), bytes(8)],
      note='effective size 4..8: three bits of length; the type is not of fixed size')
m.add('SizeTwoValues', BitString(3, 9, asn1='BIT STRING (SIZE (3 | 9))'), ['101', '101010101'])
m.add('SizeSerial', OctetString(2, 5, asn1='OCTET STRING (SIZE (1..10)) (SIZE (2..5))'), [bytes(2), bytes(5)])
m.add('SizeIntersection', OctetString(4, 6, asn1='OCTET STRING (SIZE (1..6) ^ SIZE (4..10))'), [bytes(4), bytes(6)])
m.add('SizeExcept', OctetString(1, 8, asn1='OCTET STRING (SIZE (1..8 EXCEPT 3))'), [bytes(1), bytes(8)],
      note='EXCEPT ignored', tags=['interpretation'])
m.add('Str', OctetString(1, 8), [bytes(1), bytes(8)])
m.add('StrNarrowed', OctetString(2, 4, asn1='Str (SIZE (2..4))'), [bytes(2), bytes(4)])
m.add('StrFixed', OctetString(4, 4, asn1='Str (SIZE (4))'), [b'\x01\x02\x03\x04'])
m.add('ExtStr', OctetString(1, 8, ext=True), [bytes(1), bytes(9)])
m.add('ExtStrNarrowed', OctetString(2, 4, asn1='ExtStr (SIZE (2..4))'), [bytes(2), bytes(4)],
      note='the narrowing constraint is not extensible: no extension bit')
m.add('SizeByValue', OctetString(0, 16, asn1='OCTET STRING (SIZE (0..maxLen))'), [b'', bytes(16)],
      tags=['value-reference'])
m.add('SizeMin', OctetString(0, 5, asn1='OCTET STRING (SIZE (MIN..5))'), [b'', bytes(5)], note='MIN of a size is 0')
m.add('ListSizeOuter', SequenceOf(Integer(0, 7), 1, 3, asn1='SEQUENCE (SIZE (1..3)) OF INTEGER (0..7)'), [[1], [1, 2, 3]])
m.add('ListSizeBare', SequenceOf(Integer(0, 7), 1, 3, asn1='SEQUENCE SIZE (1..3) OF INTEGER (0..7)'), [[1], [1, 2, 3]],
      note='the form without parentheses')
m.add('ListSizeUnion', SequenceOf(Boolean(), 2, 6, asn1='SEQUENCE (SIZE (2 | 4 | 6)) OF BOOLEAN'),
      [[True, True], [True] * 4, [False] * 6])
m.extra = 'maxLen INTEGER ::= 16\n'

m = module('ConstraintsSizeExtensibleUnbounded', '14-constraints', 'Extensible size constraints that have no bound',
           doc='''The size constraint is extensible, so there is an extension bit, although every size is in
           the root: "encoding with an extensibility bit always set to zero" (B.3, type A15).  The length
           follows as a semi-constrained whole number.''',
           clauses=['B.3', '11.9.4.2'], tags=['constraints', 'size', 'extensible'])
m.add('Octets', OctetString(0, None, ext=True), [b'', b'\x01', bytes(128)], clauses=['17.3'])
m.add('OctetsMin', OctetString(0, None, ext=True, asn1='OCTET STRING (SIZE (MIN..MAX, ...))'), [b'', b'\x01'],
      clauses=['17.3'], note='MIN of a size is 0')
m.add('Bits', BitString(0, None, ext=True), ['', '101', '10' * 64], clauses=['16.6'])
m.add('Text', CharString('IA5String', 0, None, ext=True), ['', 'a', 'hello'], clauses=['30.4'])
m.add('List', SequenceOf(Integer(0, 7), 0, None, ext=True), [[], [5], [1, 2, 3]], clauses=['20.4'])
m.add('Bag', SetOf(Integer(0, 7), 0, None, ext=True), [[], [5]], clauses=['22.2', '20.4'])
m.add('AnnexB', CharString('IA5String', 0, None, ext=True,
                           asn1='IA5String (SIZE (1..10, ...) | FROM ("A".."D"), ...)'),
      [V('A', 'one extension bit, then a length octet'), 'xyz', V('ABCDABCDABCD', 'twelve characters are in the root'), ''],
      note='type A15 of X.691 B.3: extensible effective size from MIN to MAX, whole IA5 alphabet. '
           'The informative Annex B states the result, the normative text only implies it',
      clauses=['30.4'], tags=['annex-b', 'interpretation'])
m.add('InSequence', Sequence([F('a', OctetString(0, None, ext=True)), F('b', Integer(0, 7))]),
      [{'a': b'\x01\x02', 'b': 5}, {'a': b'', 'b': 5}], clauses=['17.3'])

# ----------------------------------------------------------- character strings
m = module('ConstraintsAlphabet', '14-constraints', 'Permitted alphabets in combination',
           doc='''The effective permitted alphabet is the set of characters that can occur in some value
           (10.3.12); unions add alphabets, intersections narrow them.''',
           clauses=['10.3.11', '10.3.12', '30.5.1'], tags=['constraints', 'permitted-alphabet'])
m.add('AlphaUnion', CharString('IA5String', alphabet='ABCXYZ', asn1='IA5String (FROM ("A".."C") | FROM ("X".."Z"))'),
      ['AXBYCZ', ''], note='six characters: three bits')
m.add('AlphaUnionInner', CharString('IA5String', alphabet='ABCXYZ', asn1='IA5String (FROM ("A".."C" | "X".."Z"))'),
      ['AXBYCZ'])
m.add('AlphaIntersection', CharString('IA5String', alphabet='MNOP',
                                      asn1='IA5String (FROM ("A".."P") ^ FROM ("M".."Z"))'), ['MNOP', 'POP'],
      note='four characters: two bits')
m.add('AlphaSerial', CharString('IA5String', alphabet='ABC', asn1='IA5String (FROM ("A".."Z")) (FROM ("A".."C"))'),
      ['CAB'])
m.add('AlphaAndSizeSerial', CharString('IA5String', 2, 4, alphabet='AB', asn1='IA5String (FROM ("AB")) (SIZE (2..4))'),
      ['AB', 'ABBA'])
m.add('SizeAndAlphaSerial', CharString('IA5String', 2, 4, alphabet='AB', asn1='IA5String (SIZE (2..4)) (FROM ("AB"))'),
      ['AB', 'ABBA'])
m.add('AlphaAndSizeIntersection', CharString('IA5String', 2, 4, alphabet='AB',
                                             asn1='IA5String (FROM ("AB") ^ SIZE (2..4))'), ['AB', 'ABBA'])
m.add('Upper', CharString('IA5String', alphabet=UPPER), ['ABC'])
m.add('UpperNarrowed', CharString('IA5String', alphabet='ABCDEF', asn1='Upper (FROM ("A".."F"))'), ['FACE'],
      note='reference narrowed: six characters, three bits')
m.add('UpperSized', CharString('IA5String', 1, 4, alphabet=UPPER, asn1='Upper (SIZE (1..4))'), ['A', 'ABCD'],
      note='the alphabet of the referenced type is kept: five bits per character')
m.add('AnnexB', CharString('VisibleString', 3, 20, alphabet='ABCDEFGHIJK',
                           asn1='VisibleString (SIZE (20) INTERSECTION FROM ("A".."F") UNION '
                                'SIZE (3) INTERSECTION FROM ("F".."K"))'),
      ['FGK', 'ABCDEFABCDEFABCDEFAB'],
      note='X.691 B.2.1.10: effective size 3..20, effective alphabet "A".."K"', clauses=['B.2.1.10', 'B.2.1.11'],
      tags=['annex-b'])
m.add('AnnexB235', CharString('VisibleString', 10, 20, alphabet='AB',
                              asn1='VisibleString (SIZE (10) INTERSECTION FROM ("A") UNION '
                                   'SIZE (20) INTERSECTION FROM ("B"))'),
      ['AAAAAAAAAA', 'BBBBBBBBBBBBBBBBBBBB'],
      note='X.691 B.2.3.5: only two values exist, yet the effective constraints are SIZE (10..20) and FROM ("AB")',
      clauses=['B.2.3.5'], tags=['annex-b'])

m = module('ConstraintsAlphabetNotVisible', '14-constraints', 'Character string constraints that are not PER-visible',
           doc='''Extensible permitted alphabets (10.3.11), single value constraints on strings (10.3.17) and
           pattern constraints (10.3.8) are not PER-visible.''',
           clauses=['10.3.8', '10.3.11', '10.3.17', '10.3.20', '10.3.21'],
           tags=['constraints', 'permitted-alphabet', 'per-invisible'])
m.add('ExtensibleAlphabet', CharString('IA5String', asn1='IA5String (FROM ("ABCD", ...))'), ['ABCD', 'xyz'],
      note='extensible permitted alphabet: ignored, seven bits per character and no extension bit')
m.add('NoteA', CharString('IA5String', 1, 4, asn1='IA5String (SIZE (1..4)) (FROM ("ABCD", ...))'), ['A', 'ABCD'],
      note='type A of 10.3.20 NOTE 2: effective size 1..4, whole IA5 alphabet, not extensible')
m.add('NoteB', CharString('IA5String', 1, 4, asn1='IA5String (NoteA)'), ['A', 'ABCD'],
      note='type B of 10.3.20 NOTE 2: same effective constraints as NoteA', tags=['contained-subtype'])
m.add('NoteIntersection', CharString('IA5String', 1, 4, asn1='IA5String (SIZE (1..4) INTERSECTION FROM ("ABCD", ...))'),
      ['A', 'ABCD'], note='the example of 10.3.21: size 1..4 visible, the extensible alphabet is not')
m.add('SingleValues', CharString('IA5String', asn1='IA5String ("yes" | "no")'), ['yes', 'no'],
      note='single value constraints on a string are not PER-visible: plain IA5String', tags=['single-value-string'])
m.add('SingleValueAndSize', CharString('IA5String', 2, 3, asn1='IA5String (SIZE (2..3) ^ ("yes" | "no"))'),
      ['yes', 'no'], note='V INTERSECTION I => V: the size constraint stays visible',
      clauses=['B.2.2.10'], tags=['single-value-string', 'annex-b'])
m.add('SingleValueOrSize', CharString('IA5String', asn1='IA5String (SIZE (2) | "abc")'), ['ab', 'abc'],
      note='V UNION I => I: nothing is visible, plain IA5String', clauses=['B.2.2.10'],
      tags=['single-value-string', 'annex-b'])
m.add('Pattern', CharString('VisibleString', asn1='VisibleString (PATTERN "[a-z]+")'), ['abc'],
      tags=['pattern-constraint'])
m.add('PatternAndSize', CharString('VisibleString', 1, 8, asn1='VisibleString (SIZE (1..8)) (PATTERN "[a-z]+")'),
      ['abc'], tags=['pattern-constraint'])
m.add('AlphaExcept', CharString('IA5String', alphabet=UPPER, asn1='IA5String (FROM ("A".."Z") EXCEPT FROM ("Q"))'),
      ['A', 'P', V('R', 'index 17, as if Q were still permitted'), 'Z'],
      note='the EXCEPT clause is ignored (10.3.21): 26 characters, "R".."Z" keep the index they have in "A".."Z"',
      tags=['interpretation'])
