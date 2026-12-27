"""CHOICE (clause 23)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('ChoiceBasic', '11-choice', 'CHOICE without extension marker',
           doc='The index of the chosen alternative is a constrained whole number 0..n-1 (23.6).',
           clauses=['23.6', '23.2'], tags=['choice'])
m.add('One', Choice([F('only', Integer(0, 255))]), [V({'only': 0xA5}, 'single alternative: no index')],
      clauses=['23.4'])
for n in [2, 3, 4, 5, 8, 9, 16, 17, 33]:
    alts = [F('a%d' % i, Integer(0, 15)) for i in range(n)]
    m.add('Alts%d' % n, Choice(alts), [{'a%d' % i: (i + 1) % 16} for i in sorted({0, 1, n // 2, n - 1})])
m.add('Kinds', Choice([F('flag', Boolean()), F('number', Integer()), F('text', CharString('IA5String')),
                       F('raw', OctetString()), F('nothing', Null()),
                       F('pair', Sequence([F('x', Integer(0, 7)), F('y', Integer(0, 7))])),
                       F('list', SequenceOf(Integer(0, 255)))]),
      [{'flag': True}, {'flag': False}, {'number': -1}, {'number': 70000}, {'text': 'hi'}, {'text': ''},
       {'raw': b'\xde\xad'}, V({'nothing': None}, 'index only'), {'pair': {'x': 1, 'y': 2}}, {'list': [1, 2, 3]}])
m.add('Nested', Choice([F('inner', Choice([F('p', Integer(0, 3)), F('q', Boolean()), F('r', Null())])),
                        F('leaf', Integer(0, 3))]),
      [{'inner': {'p': 3}}, {'inner': {'q': True}}, {'inner': {'r': None}}, {'leaf': 2}])
m.add('InSequence', Sequence([F('before', Boolean()), F('c', Ref('Nested')), F('after', Boolean())]),
      [{'before': True, 'c': {'leaf': 1}, 'after': True}, {'before': False, 'c': {'inner': {'q': False}}, 'after': True}])

m = module('ChoiceTagOrder', '11-choice', 'CHOICE index and canonical tag order',
           doc='''Alternatives are indexed in canonical tag order, not in textual order (23.2).  In this
           EXPLICIT TAGS module the tags written in the type decide.''',
           tagging='EXPLICIT', clauses=['23.2', '10.2'], tags=['choice', 'tag-order'])
m.add('ContextShuffled', Choice([F('c', Integer(0, 15), tag='[2]'), F('a', Integer(0, 15), tag='[0]'),
                                 F('b', Integer(0, 15), tag='[1]')]),
      [V({'a': 1}, 'index 0'), V({'b': 2}, 'index 1'), V({'c': 3}, 'index 2')])
m.add('UniversalOrder', Choice([F('s', CharString('IA5String', 1, 4)), F('o', OctetString(1, 1)),
                                F('i', Integer(0, 255)), F('b', Boolean())]),
      [V({'b': True}, 'BOOLEAN (1): index 0'), V({'i': 7}, 'INTEGER (2): index 1'),
       V({'o': b'\x55'}, 'OCTET STRING (4): index 2'), V({'s': 'ab'}, 'IA5String (22): index 3')])
m.add('ClassOrder', Choice([F('p', Null(), tag='[PRIVATE 1]'), F('c', Null(), tag='[1]'),
                            F('a', Null(), tag='[APPLICATION 1]'), F('u', Null())]),
      [V({'u': None}, 'index 0'), V({'a': None}, 'index 1'), V({'c': None}, 'index 2'), V({'p': None}, 'index 3')])
m.add('NestedUntagged', Choice([F('x', Integer(0, 15), tag='[3]'),
                                F('sub', Choice([F('m', Integer(0, 15), tag='[5]'), F('n', Integer(0, 15), tag='[1]')])),
                                F('y', Integer(0, 15), tag='[2]')]),
      [V({'sub': {'n': 1}}, 'sub sorts as [1]: index 0; inside, n [1] is index 0'),
       V({'sub': {'m': 2}}, 'outer index 0, inner index 1'), V({'y': 3}, '[2]: index 1'), V({'x': 4}, '[3]: index 2')],
      clauses=['23.3'], tags=['untagged-choice'])
m.add('TaggedA', Tagged('[APPLICATION 1]', Integer(0, 15)))
m.add('TaggedB', Tagged('[APPLICATION 2]', Integer(0, 15)))
m.add('Named', Choice([F('first', Ref('TaggedB')), F('second', Ref('TaggedA'))]),
      [V({'second': 1}, '[APPLICATION 1]: index 0'), V({'first': 2}, '[APPLICATION 2]: index 1')],
      note='tags taken from the referenced type definitions')

m.add('NestedUniversal', Choice([F('text', CharString('IA5String', 1, 4)),
                                 F('sub', Choice([F('o', OctetString(1, 1)), F('b', Boolean())])),
                                 F('num', Integer(0, 255))]),
      [V({'sub': {'b': True}}, 'sub sorts as BOOLEAN (1): index 0; inside, b is index 0'),
       V({'sub': {'o': b'\x55'}}, 'outer index 0, inner index 1'), V({'num': 7}, 'INTEGER (2): index 1'),
       V({'text': 'ab'}, 'IA5String (22): index 2')],
      note='no tag is written anywhere: the universal tags decide', clauses=['23.3'], tags=['untagged-choice'])
m.add('NestedExtensible', Choice([F('y', Integer(0, 15), tag='[2]'),
                                  F('sub', Choice([F('m', Integer(0, 15), tag='[3]')],
                                                  ext=[F('n', Integer(0, 15), tag='[1]')]))]),
      [V({'y': 1}, '[2]: index 0'), V({'sub': {'m': 2}}, 'sub sorts as [3], its smallest root tag: index 1'),
       V({'sub': {'n': 3}}, 'the tag [1] of the addition does not count for the order: index 1')],
      note='only the tags in the extension root of an untagged CHOICE count (23.3)', clauses=['23.3', '23.8'],
      tags=['untagged-choice', 'extensible'])

m.add('NestedTwice', Choice([F('x', Integer(0, 15), tag='[2]'),
                             F('outer', Choice([F('y', Integer(0, 15), tag='[4]'),
                                                F('inner', Choice([F('z', Integer(0, 15), tag='[3]'),
                                                                   F('w', Integer(0, 15), tag='[1]')]))]))]),
      [V({'outer': {'inner': {'w': 1}}}, 'outer sorts as [1], found two levels down: index 0; inside, inner is index 0'),
       {'outer': {'inner': {'z': 2}}}, V({'outer': {'y': 3}}, 'outer index 0, then [4]: index 1'),
       V({'x': 4}, '[2]: index 1')],
      clauses=['23.3'], tags=['untagged-choice'])
m.add('ShuffledExtensible', Choice([F('b', Integer(0, 15), tag='[1]'), F('a', Integer(0, 15), tag='[0]')],
                                   ext=[F('c', Integer(0, 15), tag='[2]'), F('d', Integer(0, 15), tag='[3]')]),
      [V({'a': 1}, '[0]: root index 0'), V({'b': 2}, '[1]: root index 1'), V({'c': 3}, 'addition index 0'),
       V({'d': 4}, 'addition index 1')],
      note='only the root alternatives are sorted', clauses=['23.7', '23.8'], tags=['extensible'])

m = module('ChoiceExtensible', '11-choice', 'CHOICE with extension marker',
           doc='''One extension bit.  Root alternatives: constrained index.  Extension alternatives: index
           among the additions as a normally small non-negative whole number, then the value as an
           open type (23.5 - 23.8, 11.2).''',
           clauses=['23.5', '23.7', '23.8', '11.2', '11.6'], tags=['choice', 'extensible'])
m.add('NoAdditions', Choice([F('a', Integer(0, 15)), F('b', Boolean())], ext=[]), [{'a': 9}, {'b': True}])
m.add('OneRoot', Choice([F('only', Integer(0, 15))], ext=[]), [V({'only': 9}, 'extension bit, no index')])
m.add('Additions', Choice([F('a', Integer(0, 15)), F('b', Boolean())],
                          ext=[F('c', Integer(0, 15)), F('d', Null()), F('e', CharString('IA5String')),
                               F('f', OctetString()), F('g', Sequence([F('x', Boolean()), F('y', Integer())]))]),
      [{'a': 9}, {'b': False},
       V({'c': 9}, 'four bits, padded to one octet inside the open type'),
       V({'d': None}, 'NULL in an open type: one zero octet (11.1.3.1)', clauses=['11.1.3.1']),
       {'e': 'hello'}, {'e': ''}, {'f': b'\x01\x02\x03'}, {'f': b''},
       V({'f': bytes(range(126))}, 'open type of 127 octets: one-octet length'),
       V({'f': bytes(range(127))}, 'open type of 128 octets: two-octet length', clauses=['11.9.3.7']),
       {'g': {'x': True, 'y': -300}}])
m.add('Groups', Choice([F('a', Integer(0, 15))],
                       ext=[Group([F('b', Integer(0, 15)), F('c', Boolean())]), F('d', Integer(0, 255)),
                            Group([F('e', Null())], version=3)]),
      [{'a': 1}, V({'b': 2}, 'addition index 0'), V({'c': True}, 'addition index 1'), V({'d': 200}, 'addition index 2'),
       V({'e': None}, 'addition index 3')],
      note='version brackets have no effect on the encoding of a CHOICE (23.8 NOTE)', tags=['extension-group'])
alts = [F('x%d' % i, Integer(0, 255)) for i in range(70)]
m.add('ManyAdditions', Choice([F('r', Null())], ext=alts),
      [{'r': None}, {'x0': 1}, {'x1': 2}, V({'x63': 3}, 'largest index in the short form'),
       V({'x64': 4}, 'index 64: long form of the normally small number (11.6.2)', tags=['normally-small-long-form']),
       V({'x69': 5}, tags=['normally-small-long-form'])], clauses=['11.6.1', '11.6.2'])
m.add('ExtInExt', Choice([F('a', Null())], ext=[F('inner', Choice([F('p', Null())], ext=[F('q', Integer(0, 7))]))]),
      [{'a': None}, {'inner': {'p': None}}, V({'inner': {'q': 5}}, 'an open type inside an open type')])
m.add('InSequence', Sequence([F('before', Integer(0, 7)), F('c', Ref('Additions')), F('after', Integer(0, 7))]),
      [{'before': 5, 'c': {'a': 1}, 'after': 5}, {'before': 5, 'c': {'c': 1}, 'after': 5},
       {'before': 0, 'c': {'e': 'abc'}, 'after': 7}],
      note='the open type is octet-counted but starts at an arbitrary bit position')
