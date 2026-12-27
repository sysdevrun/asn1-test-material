"""ENUMERATED (clause 14)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('EnumeratedBasic', '03-enumerated', 'ENUMERATED without extension marker',
           doc='The enumeration index is encoded as a constrained whole number 0..n-1 (14.2).',
           clauses=['14.1', '14.2'], tags=['enumerated'])
for n in [1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 32, 33, 64, 65, 127, 128, 129, 255, 256, 257]:
    names = ['e%d' % i for i in range(n)]
    vals = [names[i] for i in sorted({0, 1 % n, n // 2, n - 1})]
    m.add('Enum%d' % n, Enumerated(names), vals)

m = module('EnumeratedNumbered', '03-enumerated', 'ENUMERATED with explicit numbers',
           doc='''Enumerations are sorted by their numeric value before indexes are assigned (14.1);
           the textual order is irrelevant.''',
           clauses=['14.1', '14.2'], tags=['enumerated', 'enumerated-numbered'])
m.add('Unsorted', Enumerated([('c', 5), ('a', 0), ('b', 2)]),
      [V('a', 'value 0 -> index 0'), V('b', 'value 2 -> index 1'), V('c', 'value 5 -> index 2')])
m.add('Reversed', Enumerated([('d', 3), ('c', 2), ('b', 1), ('a', 0)]), ['a', 'b', 'c', 'd'])
m.add('Negative', Enumerated([('pos', 1), ('zero', 0), ('neg', -1)]),
      [V('neg', 'value -1 -> index 0'), 'zero', 'pos'])
m.add('Sparse', Enumerated([('first', 10), ('second', 1000000), ('third', 20)]),
      ['first', V('third', 'value 20 -> index 1'), V('second', 'value 1000000 -> index 2')])
m.add('MixedAuto', Enumerated([('a', 5), 'b', ('c', 0), 'd']),
      [V('c', 'explicit 0 -> index 0'), V('b', 'automatically numbered 1 -> index 1'),
       V('d', 'automatically numbered 2 -> index 2'), V('a', 'explicit 5 -> index 3')],
      note='identifiers without number take the smallest values not used explicitly (X.680 20.3)')
m.add('BigGaps', Enumerated([('x', 2147483647), ('y', -2147483648), ('z', 0)]), ['y', 'z', 'x'])

m.add('AboveBinary64', Enumerated([('c', 2 ** 53 + 2), ('b', 2 ** 53 + 1), ('a', 2 ** 53)]),
      [V('a', 'value 2^53 -> index 0'), V('b', 'value 2^53 + 1 -> index 1'), V('c', 'value 2^53 + 2 -> index 2')],
      note='2^53 + 1 is not a binary64 number: rounding it makes two enumerations equal', tags=['big-integer'])

m = module('EnumeratedExtensible', '03-enumerated', 'ENUMERATED with extension marker',
           doc='''One extension bit, then either the root index (constrained) or the index among the
           extension additions as a normally small non-negative whole number (14.3, 11.6).''',
           clauses=['14.3', '11.6'], tags=['enumerated', 'extensible'])
m.add('NoAdditions', Enumerated(['a', 'b'], ext=[]), ['a', 'b'])
m.add('OneRoot', Enumerated(['only'], ext=[]), [V('only', 'extension bit only')])
m.add('OneRootOneExt', Enumerated(['a'], ext=['b']), ['a', 'b'])
m.add('Additions', Enumerated(['a', 'b', 'c'], ext=['d', 'e']), ['a', 'b', 'c', 'd', 'e'])
m.add('NumberedExt', Enumerated([('b', 2), ('a', 1)], ext=[('c', 3), ('d', 10)]),
      [V('a', 'root index 0'), V('b', 'root index 1'), V('c', 'addition index 0'), V('d', 'addition index 1')])
m.add('ExtBelowRoot', Enumerated([('hi', 10), ('lo', 5)], ext=[('x', 0), ('y', 1)]),
      [V('lo', 'root index 0'), V('hi', 'root index 1'), V('x', 'addition index 0'), V('y', 'addition index 1')],
      note='additions keep their definition order whatever their numbers are')
names = ['x%d' % i for i in range(130)]
m.add('ManyAdditions', Enumerated(['r0', 'r1'], ext=names),
      ['r0', 'r1', 'x0', 'x1', 'x62', V('x63', 'largest index in the short form (11.6.1)'),
       V('x64', 'index 64: long form of the normally small number (11.6.2)', tags=['normally-small-long-form']),
       V('x65', tags=['normally-small-long-form']), V('x127', tags=['normally-small-long-form']),
       V('x128', tags=['normally-small-long-form']), V('x129', tags=['normally-small-long-form'])],
      clauses=['11.6.1', '11.6.2'])
m.add('InSequence', Sequence([F('a', Enumerated(['p', 'q'], ext=['r'])), F('b', Boolean())]),
      [{'a': 'p', 'b': True}, {'a': 'r', 'b': True}, {'a': 'q', 'b': False}])
