"""SEQUENCE OF (clause 20) and SET OF (clause 22)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('SequenceOfFixed', '12-sequence-of', 'SEQUENCE OF with a fixed number of components',
           doc='No length determinant when the size is fixed and below 64K (20.5).',
           clauses=['20.5'], tags=['sequence-of', 'fixed-size'])
m.add('Zero', SequenceOf(Boolean(), 0, 0), [V([], 'no bits')])
m.add('OneBool', SequenceOf(Boolean(), 1, 1), [[True], [False]])
m.add('EightBools', SequenceOf(Boolean(), 8, 8), [[True] * 8, [False] * 8, [True, False] * 4])
m.add('ThreeBytes', SequenceOf(Integer(0, 255), 3, 3), [[1, 2, 3], [0, 0, 0], [255, 255, 255]])
m.add('FiveNibbles', SequenceOf(Integer(0, 15), 5, 5), [[1, 2, 3, 4, 5], [15] * 5])
m.add('TwoStrings', SequenceOf(CharString('IA5String', 0, 3), 2, 2), [['', 'abc'], ['a', 'b']])
m.add('Matrix', SequenceOf(SequenceOf(Integer(0, 3), 2, 2), 2, 2), [[[0, 1], [2, 3]], [[3, 3], [3, 3]]])
m.encode_reject('ThreeBytes', [1, 2], 'two components for SIZE (3)')
m.encode_reject('ThreeBytes', [1, 2, 3, 4], 'four components for SIZE (3)')

m = module('SequenceOfVariable', '12-sequence-of', 'SEQUENCE OF with a variable number of components',
           doc='''A length determinant counting components precedes them: constrained whole number when the
           upper bound is below 64K, the general form otherwise (20.6).''',
           clauses=['20.6', '11.9.4.1', '11.9.3.6'], tags=['sequence-of', 'variable-size'])
m.add('Bools', SequenceOf(Boolean()), [[], [True], [False], [True, False, True], [True] * 127,
                                       V([False, True] * 64, '128 components: two-octet length determinant'),
                                       [True] * 1000])
m.add('Ints', SequenceOf(Integer()), [[], [0], [1, -1, 128, -129, 65536]])
m.add('Bytes', SequenceOf(Integer(0, 255)), [[], [1, 2, 3], list(range(200))])
m.add('Max3', SequenceOf(Integer(0, 7), 0, 3), [[], [1], [1, 2], [1, 2, 3]])
m.add('From1To4', SequenceOf(Integer(0, 7), 1, 4), [[7], [1, 2], [1, 2, 3, 4]])
m.add('From2To5', SequenceOf(Boolean(), 2, 5), [[True, True], [True, False, True, False, True]])
m.add('Max255', SequenceOf(Integer(0, 1), 0, 255), [[], [1] * 255])
m.add('Max256', SequenceOf(Integer(0, 1), 0, 256), [[], [1] * 256], note='257 possible sizes: nine bits of length')
m.add('SemiFrom2', SequenceOf(Integer(0, 7), 2, None), [[1, 2], [1, 2, 3], [5] * 130],
      note='no upper bound: general length determinant carrying the number of components itself')
m.add('UpperAbove64K', SequenceOf(Integer(0, 7), 4, 123456), [[1, 2, 3, 4], [6] * 130],
      note='the example B of X.691 11.9.3.6: upper bound above 64K, one length octet for four items',
      clauses=['11.9.4.2', '20.2'])
m.add('Nulls', SequenceOf(Null()), [[], [None], [None] * 5, [None] * 127, [None] * 128, [None] * 1000],
      note='components without bits: only the length determinant is encoded', tags=['zero-bits'])
m.add('NullsMax7', SequenceOf(Null(), 0, 7), [[], [None] * 7], tags=['zero-bits'])
m.encode_reject('From1To4', [], 'no component for SIZE (1..4)')
m.encode_reject('From1To4', [1, 2, 3, 4, 5], 'five components for SIZE (1..4)')

m = module('SequenceOfStructured', '12-sequence-of', 'SEQUENCE OF structured components',
           clauses=['20.3', '20.6'], tags=['sequence-of'])
m.add('Point', Sequence([F('x', Integer(-100, 100)), F('y', Integer(-100, 100)), OPT('label', CharString('IA5String', 1, 8))]))
m.add('Path', SequenceOf(Ref('Point'), 0, 16),
      [[], [{'x': 0, 'y': 0}], [{'x': -100, 'y': 100, 'label': 'start'}, {'x': 1, 'y': 2}, {'x': 100, 'y': -100, 'label': 'end'}]])
m.add('Choices', SequenceOf(Choice([F('n', Integer(0, 255)), F('s', CharString('IA5String')), F('z', Null())])),
      [[], [{'n': 1}, {'s': 'two'}, {'z': None}, {'n': 255}]])
m.add('Nested', SequenceOf(SequenceOf(Integer(0, 15), 0, 3)), [[], [[]], [[1], [], [1, 2, 3]], [[15, 15, 15]] * 4])
m.add('Strings', SequenceOf(CharString('UTF8String')), [[], [''], ['a', 'bc', 'def']])
m.add('Octets', SequenceOf(OctetString(0, 4), 1, 4), [[b''], [b'\x01', b'\x02\x03', b'\x04\x05\x06\x07']])
m.add('Enums', SequenceOf(Enumerated(['red', 'green', 'blue'], ext=['alpha']), 0, 7),
      [[], ['red', 'green', 'blue'], ['alpha', 'red']])

m = module('SequenceOfExtensible', '12-sequence-of', 'SEQUENCE OF with an extensible size constraint',
           doc='One extension bit; sizes outside the root use the general length determinant (20.4).',
           clauses=['20.4'], tags=['sequence-of', 'extensible'])
m.add('Fixed2Ext', SequenceOf(Integer(0, 7), 2, 2, ext=True), [[1, 2], V([1], 'outside the root'), [1, 2, 3], []])
m.add('Max3Ext', SequenceOf(Integer(0, 7), 0, 3, ext=True), [[], [1, 2, 3], [1, 2, 3, 4], [7] * 130])
m.add('From1To4Ext', SequenceOf(Boolean(), 1, 4, ext=True, asn1='SEQUENCE (SIZE (1..4, ..., 8)) OF BOOLEAN'),
      [[True], [True] * 4, V([], 'size 0'), [False] * 8, [True] * 5])
m.add('ZeroExt', SequenceOf(Null(), 0, 0, ext=True), [V([], 'extension bit only'), [None]])

m = module('SetOfBasic', '12-sequence-of', 'SET OF',
           doc='''BASIC-PER encodes a SET OF exactly like a SEQUENCE OF, keeping the order given by the
           sender (22.2).  The "canonical" flag of a vector tells whether that order is also the
           CANONICAL-PER order of 22.1.''',
           clauses=['22.2', '22.1'], tags=['set-of'])
m.add('Bytes', SetOf(Integer(0, 255)), [[], [1], [1, 2, 3], V([3, 1, 2], 'not in canonical order'), [5, 5, 5]])
m.add('Max4', SetOf(Integer(0, 7), 0, 4), [[], [0, 1, 2, 3], V([3, 2, 1, 0], 'not in canonical order')])
m.add('Fixed3', SetOf(Boolean(), 3, 3), [[False, False, True], V([True, False, False], 'not in canonical order')])
m.add('Strings', SetOf(CharString('IA5String', 0, 7)), [[], ['a', 'ab', 'b'], V(['b', 'a'], 'not in canonical order')])
m.add('Ext', SetOf(Integer(0, 7), 1, 2, ext=True), [[1], [1, 2], [1, 2, 3], []], tags=['extensible'])
m.add('Records', SetOf(Sequence([F('k', Integer(0, 15)), OPT('v', Boolean())])),
      [[], [{'k': 1}, {'k': 2, 'v': True}]])
m.add('SizeSyntax', SetOf(Integer(0, 7), 1, 3, asn1='SET SIZE (1..3) OF INTEGER (0..7)'), [[1], [1, 2, 3]],
      note='the form "SET SIZE (..) OF", without parentheses around the size constraint')
