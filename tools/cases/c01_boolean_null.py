"""BOOLEAN (clause 12), NULL (clause 18) and production of the complete encoding (11.1)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('BooleanNull', '01-boolean-null', 'BOOLEAN and NULL',
           doc='A BOOLEAN is one bit; a NULL contributes no bits at all.',
           clauses=['12', '18'], tags=['boolean', 'null'])
m.add('Flag', Boolean(), [True, False], clauses=['12.2'])
m.add('Nothing', Null(), [V(None, 'empty field-list replaced by one zero octet', clauses=['11.1.3.1'])])
m.add('TwoFlags', Sequence([F('a', Boolean()), F('b', Boolean())]),
      [{'a': x, 'b': y} for x in (False, True) for y in (False, True)])
m.add('EightFlags', Sequence([F('b%d' % i, Boolean()) for i in range(8)]),
      [{'b%d' % i: bool(p >> (7 - i) & 1) for i in range(8)} for p in (0x00, 0xFF, 0xA5, 0x01, 0x80)])
m.add('NineFlags', Sequence([F('b%d' % i, Boolean()) for i in range(9)]),
      [{'b%d' % i: bool(p >> (8 - i) & 1) for i in range(9)} for p in (0x000, 0x1FF, 0x001, 0x100, 0x0AA)],
      note='nine bits: the ninth bit starts a second octet')
m.add('FlagAndNull', Sequence([F('a', Null()), F('b', Boolean()), F('c', Null())]),
      [{'a': None, 'b': True, 'c': None}, {'a': None, 'b': False, 'c': None}])
m.add('NullOnly', Sequence([F('a', Null()), F('b', Null())]), [V({'a': None, 'b': None}, 'no bits -> 00')],
      clauses=['11.1.3.1'])
m.reject('Flag', '', 'empty input: a BOOLEAN needs one bit', tags=['truncated'])
m.reject('NineFlags', 'FF', 'only eight of the nine bits are available', tags=['truncated'])

m = module('CompleteEncoding', '21-complete-encoding', 'Production of the complete encoding',
           doc='''X.691 11.1.3.1 (UNALIGNED): an empty field-list is replaced by a single zero octet,
           anything else is padded with zero bits to a multiple of eight bits.''',
           clauses=['11.1.3.1'], tags=['complete-encoding'])
m.add('SingleValue', Integer(5, 5), [V(5, 'INTEGER (5): no bits -> 00')], clauses=['13.2.1'])
m.add('EmptySequence', Sequence([]), [V({}, 'no components: no bits -> 00')])
m.add('EmptyList', SequenceOf(Boolean(), 0, 0), [V([], 'SIZE (0): no length, no components -> 00')])
m.add('ZeroSizeOctets', OctetString(0, 0), [V(b'', 'SIZE (0) -> 00')], clauses=['17.5'])
m.add('ZeroSizeBits', BitString(0, 0), [V('', 'SIZE (0) -> 00')], clauses=['16.8'])
m.add('OneAlternative', Choice([F('only', Null())]), [V({'only': None}, 'no index, no value -> 00')],
      clauses=['23.4'])
m.add('OneEnumeration', Enumerated(['single']), [V('single', 'index in zero bits -> 00')], clauses=['14.2'])
for n in range(1, 10):
    m.add('Bits%d' % n, Integer(0, (1 << n) - 1), [0, (1 << n) - 1, 1 << (n - 1)],
          note='%d bit(s) of content, %d bit(s) of padding' % (n, (-n) % 8))
m.add('ListOfNull', SequenceOf(Null()), [V([None] * 3, 'only the length determinant contributes bits'), []])
