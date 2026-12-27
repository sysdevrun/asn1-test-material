"""SET (clause 21): canonical ordering of components by tag."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('SetAutomaticTags', '10-set', 'SET in an AUTOMATIC TAGS module',
           doc='''With automatic tagging the components get context tags [0], [1], ... in textual order, so
           the canonical order is the textual order.''',
           clauses=['21', '10.2'], tags=['set', 'automatic-tags'])
m.add('Pair', Set([F('a', Integer(0, 7)), F('b', Boolean())]), [{'a': 5, 'b': True}, {'a': 0, 'b': False}])
m.add('ReverseTypes', Set([F('s', CharString('IA5String', 1, 4)), F('o', OctetString(1, 1)), F('i', Integer(0, 255)),
                           F('b', Boolean())]),
      [{'s': 'ab', 'o': b'\x7f', 'i': 200, 'b': True}],
      note='universal tags would give b, i, o, s; automatic tags keep the textual order s, o, i, b')
m.add('WithOptional', Set([OPT('a', Integer(0, 7)), F('b', Boolean()), DEF('c', Integer(0, 7), 1)]),
      [{'b': True}, {'a': 7, 'b': False}, {'b': True, 'c': 2}, {'a': 1, 'b': True, 'c': 1}])
m.add('Empty', Set([]), [{}])

m = module('SetExplicitTags', '10-set', 'SET in an EXPLICIT TAGS module',
           doc='''Components are encoded in canonical tag order: UNIVERSAL, APPLICATION, context-specific,
           PRIVATE, then by tag number (X.680 8.6), independently of the textual order.''',
           tagging='EXPLICIT', clauses=['21', '10.2'], tags=['set', 'tag-order'])
m.add('ContextShuffled', Set([F('c', Integer(0, 255), tag='[2]'), F('a', Integer(0, 255), tag='[0]'),
                              F('b', Integer(0, 255), tag='[1]')]),
      [V({'c': 0xCC, 'a': 0xAA, 'b': 0xBB}, 'encoded as a, b, c -> AA BB CC')])
m.add('UniversalOrder', Set([F('s', CharString('IA5String', 1, 4)), F('o', OctetString(1, 1)), F('i', Integer(0, 255)),
                             F('b', Boolean())]),
      [V({'s': 'ab', 'o': b'\x7f', 'i': 200, 'b': True}, 'encoded as b (1), i (2), o (4), s (22)')])
m.add('UniversalMany', Set([F('u', CharString('UTF8String')), F('e', Enumerated(['x', 'y'])), F('n', Null()),
                            F('bs', BitString(4, 4)), F('seq', Sequence([F('v', Boolean())])),
                            F('r', CharString('PrintableString', 1, 1)), F('ok', Boolean())]),
      [V({'u': 'z', 'e': 'y', 'n': None, 'bs': '1001', 'seq': {'v': True}, 'r': 'Q', 'ok': False},
         'order: ok BOOLEAN(1), bs BIT STRING(3), n NULL(5), e ENUMERATED(10), u UTF8String(12), '
         'seq SEQUENCE(16), r PrintableString(19)')])
m.add('ClassOrder', Set([F('p', Integer(0, 15), tag='[PRIVATE 0]'), F('c', Integer(0, 15), tag='[0]'),
                         F('a', Integer(0, 15), tag='[APPLICATION 0]'), F('u', Integer(0, 15))]),
      [V({'p': 0xD, 'c': 0xC, 'a': 0xA, 'u': 0x1}, 'encoded as u, a, c, p -> 1 A C D')])
m.add('NumbersNotDense', Set([F('x', Integer(0, 15), tag='[30]'), F('y', Integer(0, 15), tag='[5]'),
                              F('z', Integer(0, 15), tag='[100]'), F('w', Integer(0, 15), tag='[31]')]),
      [V({'x': 1, 'y': 2, 'z': 3, 'w': 4}, 'encoded as y [5], x [30], w [31], z [100] -> 2 1 4 3')])
m.add('OptionalShuffled', Set([OPT('c', Integer(0, 15), tag='[2]'), F('a', Integer(0, 15), tag='[0]'),
                               OPT('b', Integer(0, 15), tag='[1]')]),
      [{'a': 1}, V({'a': 1, 'c': 3}, 'preamble bits are in canonical order too: b absent, c present -> 01'),
       V({'a': 1, 'b': 2}, 'preamble 10'), {'a': 1, 'b': 2, 'c': 3}])
m.add('Tagged', Tagged('[APPLICATION 7]', Integer(0, 15)), [9])
m.add('ViaReferences', Set([F('k', Integer(0, 15), tag='[1]'), F('t', Ref('Tagged')), F('b', Boolean())]),
      [V({'k': 1, 't': 2, 'b': True}, 'encoded as b (UNIVERSAL 1), t ([APPLICATION 7] from the referenced type), k [1]')])

m = module('SetImplicitTags', '10-set', 'SET in an IMPLICIT TAGS module with untagged CHOICE components',
           doc='''An untagged CHOICE is ordered by the smallest tag among its root alternatives, looking
           into nested untagged choices (clause 21).  Type A is the example given in clause 21.''',
           tagging='IMPLICIT', clauses=['21', '23.3'], tags=['set', 'tag-order', 'untagged-choice'])
m.add('A', Set([
    F('a', Integer(), tag='[3]'),
    F('b', Choice([F('c', Integer(), tag='[2]'), F('d', Integer(), tag='[4]')]), tag='[1]'),
    F('e', Choice([F('f', Choice([F('g', Integer(), tag='[5]'), F('h', Integer(), tag='[6]')])),
                   F('i', Choice([F('j', Integer(), tag='[0]')]))])),
]), [V({'a': 1, 'b': {'c': 2}, 'e': {'f': {'g': 3}}}, 'order e, b, a as stated in clause 21'),
     {'a': -1, 'b': {'d': 300}, 'e': {'i': {'j': 0}}},
     {'a': 0, 'b': {'c': 0}, 'e': {'f': {'h': 127}}}])
m.add('Small', Set([F('n', Integer(0, 15), tag='[9]'),
                    F('pick', Choice([F('x', Integer(0, 15), tag='[12]'), F('y', Integer(0, 15), tag='[4]')])),
                    F('flag', Boolean(), tag='[7]')]),
      [V({'n': 1, 'pick': {'x': 2}, 'flag': True}, 'pick sorts as [4]: order pick, flag, n'),
       {'n': 15, 'pick': {'y': 0}, 'flag': False}])

m = module('SetAutomaticOverridden', '10-set', 'SET with manual tags in an AUTOMATIC TAGS module',
           doc='''Automatic tagging is not applied to a type in which any component already carries a
           tag (X.680 25.7); the manual tags then decide the canonical order.''',
           clauses=['21', '10.2'], tags=['set', 'tag-order', 'automatic-tags'])
m.add('Manual', Set([F('z', Integer(0, 15), tag='[5]'), F('y', Integer(0, 15), tag='[3]'), F('x', Integer(0, 15), tag='[1]')]),
      [V({'z': 0xC, 'y': 0xB, 'x': 0xA}, 'encoded as x [1], y [3], z [5] -> A B C')])
m.add('Automatic', Set([F('z', Integer(0, 15)), F('y', Integer(0, 15)), F('x', Integer(0, 15))]),
      [V({'z': 0xC, 'y': 0xB, 'x': 0xA}, 'no manual tag: textual order z, y, x -> C B A')])
