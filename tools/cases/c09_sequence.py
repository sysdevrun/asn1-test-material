"""SEQUENCE (clause 19): preamble, OPTIONAL and DEFAULT."""
import itertools

from refuper.ir import *
from refuper.dsl import module, V

m = module('SequenceBasic', '09-sequence', 'SEQUENCE without optional components',
           doc='Components are concatenated in order with no padding between them (19.4).',
           clauses=['19.4'], tags=['sequence'])
m.add('Pair', Sequence([F('a', Integer(0, 7)), F('b', Integer(0, 255))]),
      [{'a': 0, 'b': 0}, {'a': 7, 'b': 255}, {'a': 5, 'b': 0x5A}])
m.add('Mixed', Sequence([F('flag', Boolean()), F('level', Enumerated(['low', 'mid', 'high'])),
                         F('count', Integer(1, 100)), F('label', CharString('IA5String', 1, 8)),
                         F('data', OctetString(2, 2))]),
      [{'flag': True, 'level': 'high', 'count': 42, 'label': 'abc', 'data': b'\xbe\xef'},
       {'flag': False, 'level': 'low', 'count': 1, 'label': 'x', 'data': b'\x00\x00'},
       {'flag': True, 'level': 'mid', 'count': 100, 'label': 'ABCDEFGH', 'data': b'\xff\xff'}])
m.add('Inner', Sequence([F('x', Integer(-8, 7)), F('y', Integer(-8, 7))]), [{'x': -8, 'y': 7}, {'x': 0, 'y': 0}])
m.add('Nested', Sequence([F('id', Integer(0, 15)), F('pos', Ref('Inner')),
                          F('inline', Sequence([F('p', Boolean()), F('q', Boolean())])), F('tail', Integer(0, 3))]),
      [{'id': 9, 'pos': {'x': -1, 'y': 1}, 'inline': {'p': True, 'q': False}, 'tail': 3},
       {'id': 0, 'pos': {'x': 0, 'y': 0}, 'inline': {'p': False, 'q': False}, 'tail': 0}])
m.add('Deep', Sequence([F('l1', Sequence([F('l2', Sequence([F('l3', Sequence([F('v', Integer(0, 1))]))]))]))]),
      [{'l1': {'l2': {'l3': {'v': 1}}}}, {'l1': {'l2': {'l3': {'v': 0}}}}])
m.add('Single', Sequence([F('only', Integer(0, 65535))]), [{'only': 0}, {'only': 65535}, {'only': 0x1234}])
m.add('Empty', Sequence([]), [V({}, 'no bits')], clauses=['11.1.3.1'])
m.add('WithEmpty', Sequence([F('a', Boolean()), F('e', Ref('Empty')), F('b', Boolean())]),
      [{'a': True, 'e': {}, 'b': True}, {'a': False, 'e': {}, 'b': True}])
m.add('Unaligned', Sequence([F('a', Integer(0, 1)), F('s', OctetString()), F('t', CharString('UTF8String')),
                             F('n', Integer())]),
      [{'a': 1, 's': b'\x01\x02', 't': 'hi', 'n': 1000}, {'a': 0, 's': b'', 't': '', 'n': 0}],
      note='length determinants and octet-oriented contents are not aligned in the UNALIGNED variant')
m.encode_reject('Pair', {'a': 8, 'b': 0}, 'component a out of range')
m.encode_reject('Pair', {'a': 1}, 'mandatory component b missing')

m = module('SequenceOptional', '09-sequence', 'SEQUENCE with OPTIONAL components',
           doc='''One preamble bit per OPTIONAL or DEFAULT component of the root, in textual order,
           before any component (19.2).''',
           clauses=['19.2', '19.4'], tags=['sequence', 'optional'])
m.add('OneOptional', Sequence([OPT('a', Integer(0, 255))]), [{}, {'a': 0}, {'a': 255}])
m.add('LeadingOptional', Sequence([OPT('a', Integer(0, 255)), F('b', Boolean())]),
      [{'b': True}, {'a': 1, 'b': True}, {'a': 255, 'b': False}])
m.add('TrailingOptional', Sequence([F('a', Boolean()), OPT('b', Integer(0, 255))]),
      [{'a': True}, {'a': True, 'b': 1}, {'a': False, 'b': 255}],
      note='the presence bit comes first even though the optional component is last')
T3 = Sequence([OPT('a', Integer(0, 7)), OPT('b', Boolean()), OPT('c', CharString('IA5String', 1, 4))])
full = {'a': 5, 'b': True, 'c': 'xy'}
m.add('ThreeOptionals', T3,
      [{k: full[k] for k in combo} for n in range(4) for combo in itertools.combinations('abc', n)],
      note='all eight presence combinations')
m.add('Interleaved', Sequence([F('m1', Integer(0, 3)), OPT('o1', Integer(0, 3)), F('m2', Integer(0, 3)),
                               OPT('o2', Integer(0, 3)), F('m3', Integer(0, 3))]),
      [{'m1': 1, 'm2': 2, 'm3': 3}, {'m1': 1, 'o1': 0, 'm2': 2, 'm3': 3}, {'m1': 1, 'm2': 2, 'o2': 0, 'm3': 3},
       {'m1': 1, 'o1': 3, 'm2': 2, 'o2': 3, 'm3': 3}])
m.add('OptionalNull', Sequence([OPT('n', Null()), OPT('m', Null())]), [{}, {'n': None}, {'m': None}, {'n': None, 'm': None}],
      note='an optional NULL is carried entirely by its presence bit')
m.add('OptionalStruct', Sequence([OPT('inner', Sequence([OPT('x', Boolean()), F('y', Integer(0, 3))])),
                                  F('z', Boolean())]),
      [{'z': True}, {'inner': {'y': 2}, 'z': True}, {'inner': {'x': True, 'y': 3}, 'z': False}],
      note='the nested preamble follows the outer one, at the position of the component')
for n in [8, 9, 16, 17, 33, 64, 65]:
    fields = [OPT('f%d' % i, Integer(0, 1)) for i in range(n)]
    vals = [{}, {'f0': 1}, {'f%d' % (n - 1): 1}, {'f%d' % i: i & 1 for i in range(n)},
            {'f%d' % i: 1 for i in range(0, n, 2)}, {'f%d' % i: 0 for i in range(1, n, 3)}]
    m.add('Optionals%d' % n, Sequence(fields), vals)

m = module('SequenceDefault', '09-sequence', 'SEQUENCE with DEFAULT components',
           doc='''DEFAULT components have a presence bit like OPTIONAL ones.  A value equal to the default
           of a simple type shall not be encoded (19.5); for other types BASIC-PER leaves the choice to
           the sender, and the vectors that do encode it are marked decode-only.  The JSON value of
           every vector shows the abstract value, with defaults filled in.''',
           clauses=['19.2', '19.5'], tags=['sequence', 'default'])
m.add('IntDefault', Sequence([DEF('a', Integer(0, 255), 5)]),
      [V({}, 'absent: the abstract value is a = 5'), V({'a': 5}, 'equal to the default: not encoded'),
       {'a': 6}, {'a': 0}, {'a': 255}])
m.add('Defaults', Sequence([DEF('flag', Boolean(), True), DEF('level', Enumerated(['low', 'mid', 'high']), 'mid'),
                            DEF('count', Integer(), 0), DEF('label', CharString('IA5String'), 'none'),
                            DEF('mask', BitString(4, 4), '1010'), DEF('key', OctetString(), b'\x00\xff'),
                            F('end', Boolean())]),
      [{'end': True},
       {'flag': True, 'level': 'mid', 'count': 0, 'label': 'none', 'mask': '1010', 'key': b'\x00\xff', 'end': True},
       {'flag': False, 'end': True}, {'level': 'high', 'end': False}, {'count': -1, 'end': True},
       {'label': '', 'end': True}, {'mask': '0101', 'end': True}, {'key': b'', 'end': True},
       {'flag': False, 'level': 'low', 'count': 1000, 'label': 'x', 'mask': '1111', 'key': b'\x01', 'end': False}])
m.add('NegativeDefault', Sequence([DEF('t', Integer(-50, 50), -10), F('u', Integer(0, 3))]),
      [{'u': 0}, {'t': -10, 'u': 1}, {'t': -50, 'u': 2}, {'t': 50, 'u': 3}])
m.add('OptionalAndDefault', Sequence([OPT('o', Integer(0, 7)), DEF('d', Integer(0, 7), 3), F('m', Integer(0, 7))]),
      [{'m': 1}, {'o': 3, 'm': 1}, {'d': 3, 'm': 1}, {'d': 4, 'm': 1}, {'o': 0, 'd': 0, 'm': 0}])
m.add('StructDefault', Sequence([DEF('point', Sequence([F('x', Integer(0, 15)), F('y', Integer(0, 15))]), {'x': 1, 'y': 2}),
                                 DEF('list', SequenceOf(Integer(0, 7)), []),
                                 DEF('pick', Choice([F('n', Integer(0, 7)), F('b', Boolean())]), {'n': 0})]),
      [{}, {'point': {'x': 1, 'y': 2}, 'list': [], 'pick': {'n': 0}}, {'point': {'x': 2, 'y': 1}},
       {'list': [1, 2, 3]}, {'pick': {'b': True}}, {'pick': {'n': 1}}],
      note='defaults of constructed types', tags=['default-constructed'])
m.decode_only('IntDefault', {'a': 5}, 'default value of a simple type encoded explicitly: forbidden to the sender '
              'by 19.5, but decodable', encode_defaults=True, tags=['default-encoded', 'lenient'])
m.decode_only('Defaults', {'flag': True, 'level': 'mid', 'count': 0, 'label': 'none', 'mask': '1010',
                           'key': b'\x00\xff', 'end': True},
              'every default value encoded explicitly', encode_defaults=True, tags=['default-encoded', 'lenient'])
m.decode_only('StructDefault', {'point': {'x': 1, 'y': 2}, 'list': [], 'pick': {'n': 0}},
              'default values of constructed types encoded explicitly: a sender option in BASIC-PER (19.5)',
              encode_defaults=True, tags=['default-encoded', 'default-constructed'])

m.add('DefaultAboveBinary64', Sequence([DEF('a', Integer(0, 2 ** 64 - 1), 2 ** 53 + 1), F('b', Boolean())]),
      [{'b': True}, V({'a': 2 ** 53 + 1, 'b': True}, 'equal to the default: not encoded'),
       V({'a': 2 ** 53, 'b': True}, 'not the default, although both round to the same binary64 number')],
      note='the default 9007199254740993 is not a binary64 number', tags=['big-integer'])

m = module('SequenceComponentsOf', '09-sequence', 'SEQUENCE with COMPONENTS OF',
           doc='COMPONENTS OF is replaced by the root components of the referenced type before encoding.',
           clauses=['19.2', '19.4'], tags=['sequence', 'components-of'])
m.add('Base', Sequence([F('a', Integer(0, 7)), OPT('b', Boolean())]), [{'a': 1}, {'a': 2, 'b': True}])
m.add('Derived', Sequence([F('pre', Boolean()), F('a', Integer(0, 7)), OPT('b', Boolean()), F('post', Integer(0, 3))],
                          asn1='SEQUENCE {\n    pre BOOLEAN,\n    COMPONENTS OF Base,\n    post INTEGER (0..3)\n}'),
      [{'pre': True, 'a': 5, 'post': 2}, {'pre': False, 'a': 7, 'b': False, 'post': 0}])
