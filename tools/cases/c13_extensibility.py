"""Extensible SEQUENCE and SET (19.1, 19.6 - 19.9), extension addition groups, version compatibility."""
import itertools

from refuper.ir import *
from refuper.dsl import module, V

m = module('SequenceExtensible', '13-extensibility', 'SEQUENCE with extension additions',
           doc='''An extension bit precedes the preamble.  When additions are present, the root is
           followed by the number of additions as a normally small length, a presence bitmap, and each
           addition present wrapped as an open type (19.6 - 19.9, 11.2).''',
           clauses=['19.1', '19.7', '19.8', '19.9', '11.2'], tags=['sequence', 'extensible'])
m.add('NoAdditions', Sequence([F('a', Integer(0, 7))], ext=[]), [V({'a': 5}, 'extension bit 0')])
m.add('EmptyRoot', Sequence([], ext=[]), [V({}, 'the extension bit only')])
m.add('OneAddition', Sequence([F('a', Integer(0, 7))], ext=[F('b', Boolean())]),
      [V({'a': 5}, 'value of the first version: addition absent'), {'a': 5, 'b': True}, {'a': 0, 'b': False}])
m.add('OptionalAddition', Sequence([F('a', Integer(0, 7))], ext=[OPT('b', Integer(0, 255))]),
      [{'a': 1}, {'a': 1, 'b': 200}])
T = Sequence([F('a', Integer(0, 7)), OPT('o', Boolean())],
             ext=[OPT('b', Integer(0, 255)), OPT('c', CharString('IA5String')), OPT('d', Null())])
full = {'b': 77, 'c': 'ext', 'd': None}
m.add('ThreeAdditions', T,
      [dict({'a': 3}, **{k: full[k] for k in combo}) for n in range(4) for combo in itertools.combinations('bcd', n)]
      + [{'a': 3, 'o': True, 'b': 0, 'c': '', 'd': None}],
      note='all presence combinations; the bitmap always has one bit per addition of the type (19.7)')
m.add('DefaultAddition', Sequence([F('a', Integer(0, 7))], ext=[DEF('b', Integer(0, 255), 9), DEF('c', Boolean(), False)]),
      [V({'a': 1}, 'additions absent: abstract value has b = 9, c = FALSE'),
       V({'a': 1, 'b': 9, 'c': False}, 'default values are not encoded: no extension at all'),
       {'a': 1, 'b': 10}, {'a': 1, 'c': True}, {'a': 1, 'b': 0, 'c': True}], tags=['default'])
m.add('AdditionKinds', Sequence([F('a', Boolean())],
                                ext=[OPT('n', Null()), OPT('i', Integer()), OPT('s', OctetString()),
                                     OPT('q', SequenceOf(Integer(0, 3))),
                                     OPT('r', Sequence([F('x', Integer(0, 7)), F('y', Integer(0, 7))])),
                                     OPT('e', Enumerated(['p', 'q'], ext=['r'])),
                                     OPT('z', Integer(4, 4))]),
      [V({'a': True, 'n': None}, 'NULL addition: open type of one zero octet', clauses=['11.1.3.1']),
       {'a': True, 'i': -1}, {'a': True, 'i': 1 << 40}, {'a': False, 's': b''}, {'a': False, 's': b'\x01\x02'},
       V({'a': True, 's': bytes(range(126))}, 'open type of 127 octets'),
       V({'a': True, 's': bytes(range(127))}, 'open type of 128 octets: two-octet length', clauses=['11.9.3.7']),
       {'a': True, 'q': []}, {'a': True, 'q': [1, 2, 3]}, {'a': True, 'r': {'x': 1, 'y': 2}}, {'a': True, 'e': 'r'},
       V({'a': True, 'z': 4}, 'single-valued INTEGER addition: open type of one zero octet', clauses=['11.1.3.1']),
       {'a': True, 'n': None, 'i': 5, 's': b'\xff', 'q': [0], 'r': {'x': 7, 'y': 7}, 'e': 'p', 'z': 4}])
m.add('SecondRoot', Sequence([F('a', Integer(0, 7))], ext=[OPT('x', Integer(0, 255))], root2=[F('b', Integer(0, 7)),
                                                                                             OPT('c', Boolean())]),
      [{'a': 1, 'b': 2}, {'a': 1, 'b': 2, 'c': True}, {'a': 1, 'x': 200, 'b': 2},
       {'a': 7, 'x': 0, 'b': 7, 'c': False}],
      note='root components after the second extension marker are encoded with the root, before the additions '
           '(19.9 NOTE 2)', tags=['second-root'])
m.add('Inner', Sequence([F('p', Integer(0, 3))], ext=[OPT('q', Integer(0, 3))]))
m.add('NestedExtensible', Sequence([F('i', Ref('Inner'))], ext=[OPT('j', Ref('Inner'))]),
      [{'i': {'p': 1}}, {'i': {'p': 1, 'q': 2}}, {'i': {'p': 1}, 'j': {'p': 3}}, {'i': {'p': 1, 'q': 2}, 'j': {'p': 3, 'q': 0}}],
      note='extension additions inside the root and inside an addition')

m = module('SequenceExtensionGroups', '13-extensibility', 'SEQUENCE with extension addition groups',
           doc='''A group [[ ... ]] counts as one extension addition.  It is encoded as an open type holding a
           SEQUENCE made of the group's components, with its own preamble; a group whose components
           are all absent is itself absent (19.9).''',
           clauses=['19.9', '19.7'], tags=['sequence', 'extensible', 'extension-group'])
m.add('OneGroup', Sequence([F('a', Integer(0, 7))], ext=[Group([F('b', Integer(0, 255)), F('c', Boolean())])]),
      [{'a': 1}, {'a': 1, 'b': 200, 'c': True}])
m.add('GroupOptional', Sequence([F('a', Integer(0, 7))],
                                ext=[Group([OPT('b', Integer(0, 255)), OPT('c', Boolean())])]),
      [V({'a': 1}, 'all components of the group absent: the group is absent'), {'a': 1, 'b': 5}, {'a': 1, 'c': False},
       {'a': 1, 'b': 5, 'c': True}])
m.add('GroupDefault', Sequence([F('a', Integer(0, 7))],
                               ext=[Group([DEF('b', Integer(0, 255), 1), F('c', Boolean())])]),
      [{'a': 1}, V({'a': 1, 'c': True}, 'b takes its default'), {'a': 1, 'b': 1, 'c': True}, {'a': 1, 'b': 2, 'c': False}],
      tags=['default'])
m.add('VersionedGroups', Sequence([F('a', Integer(0, 7))],
                                  ext=[Group([F('b', Integer(0, 15))], version=2),
                                       Group([F('c', Integer(0, 15)), OPT('d', Integer(0, 15))], version=3),
                                       Group([F('e', Null())], version=4)]),
      [{'a': 1}, {'a': 1, 'b': 2}, {'a': 1, 'b': 2, 'c': 3}, {'a': 1, 'b': 2, 'c': 3, 'd': 4},
       {'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': None}, V({'a': 1, 'e': None}, 'only the last group present')],
      note='version numbers in the brackets do not affect the encoding')
m.add('Mixed', Sequence([F('a', Integer(0, 7)), OPT('o', Boolean())],
                        ext=[OPT('b', Integer(0, 255)), Group([F('c', Boolean()), OPT('d', CharString('IA5String', 0, 7))]),
                             OPT('e', OctetString(1, 2)), Group([OPT('f', Null()), OPT('g', Integer())])]),
      [{'a': 1}, {'a': 1, 'b': 9}, {'a': 1, 'c': True}, {'a': 1, 'c': False, 'd': 'grp'}, {'a': 1, 'e': b'\xab'},
       {'a': 1, 'f': None}, {'a': 1, 'g': 1000}, {'a': 1, 'o': False, 'b': 0, 'c': True, 'd': '', 'e': b'\x01\x02', 'f': None, 'g': -1}],
      note='four extension additions: b, [[c, d]], e, [[f, g]]')

# -------------------------------------------------------- version compatibility
m = module('SequenceVersions', '13-extensibility', 'Encodings exchanged between versions of a type',
           doc='''V1, V2 and V3 are three versions of one type.  The decode-only vectors give an encoding
           produced by another version: a receiver must skip additions it does not know (using the open
           type lengths) and accept a bitmap that is shorter or longer than its own.''',
           clauses=['19.7', '19.9', '11.2'], tags=['sequence', 'extensible', 'version-compat'])
V1 = Sequence([F('id', Integer(0, 255)), OPT('name', CharString('IA5String', 1, 8))], ext=[])
V2 = Sequence([F('id', Integer(0, 255)), OPT('name', CharString('IA5String', 1, 8))],
              ext=[F('flags', BitString(4, 4)), OPT('note', CharString('UTF8String'))])
V3 = Sequence([F('id', Integer(0, 255)), OPT('name', CharString('IA5String', 1, 8))],
              ext=[F('flags', BitString(4, 4)), OPT('note', CharString('UTF8String')),
                   Group([F('prio', Integer(0, 7)), OPT('ttl', Integer())]), OPT('blob', OctetString())])
m.add('V1', V1, [{'id': 7}, {'id': 7, 'name': 'seven'}])
m.add('V2', V2, [{'id': 7, 'name': 'seven', 'flags': '1010'}, {'id': 7, 'flags': '0001', 'note': 'n'}])
m.add('V3', V3, [{'id': 7, 'name': 'seven', 'flags': '1010', 'prio': 3},
                 {'id': 7, 'flags': '1111', 'note': 'hello', 'prio': 7, 'ttl': 3600, 'blob': b'\x00\x01\x02'}])
v3full = {'id': 7, 'name': 'seven', 'flags': '1010', 'note': 'hi', 'prio': 3, 'ttl': 60, 'blob': b'\xca\xfe'}
m.decode_only('V1', {'id': 7, 'name': 'seven'}, 'sent by V2: V1 skips two unknown additions',
              via='V2', via_value={'id': 7, 'name': 'seven', 'flags': '1010', 'note': 'hi'}, tags=['unknown-extension'])
m.decode_only('V1', {'id': 7, 'name': 'seven'}, 'sent by V3: V1 skips four unknown additions, one of them a group',
              via='V3', via_value=v3full, tags=['unknown-extension'])
m.decode_only('V1', {'id': 9}, 'sent by V3 with only the last addition present',
              via='V3', via_value={'id': 9, 'blob': b'\x01'}, tags=['unknown-extension'])
m.decode_only('V2', {'id': 7, 'name': 'seven', 'flags': '1010', 'note': 'hi'},
              'sent by V3: bitmap of four bits where V2 knows two additions; V2 skips the last two',
              via='V3', via_value=v3full, tags=['unknown-extension'])
m.decode_only('V2', {'id': 7, 'flags': '0110'}, 'sent by V3: the unknown group is present, the optional note is not',
              via='V3', via_value={'id': 7, 'flags': '0110', 'prio': 1}, tags=['unknown-extension'])
m.decode_only('V2', {'id': 7}, 'sent by V1: extension bit 0, so the additions are absent although "flags" is not '
              'OPTIONAL', via='V1', via_value={'id': 7}, tags=['older-version'])
m.decode_only('V3', {'id': 7, 'name': 'seven', 'flags': '1010', 'note': 'hi'},
              'sent by V2: bitmap of two bits where V3 knows four additions',
              via='V2', via_value={'id': 7, 'name': 'seven', 'flags': '1010', 'note': 'hi'}, tags=['older-version'])
m.decode_only('V3', {'id': 7, 'name': 'seven'}, 'sent by V1', via='V1', via_value={'id': 7, 'name': 'seven'},
              tags=['older-version'])

m.add('D1', Sequence([F('id', Integer(0, 255))], ext=[]), [{'id': 7}])
m.add('D2', Sequence([F('id', Integer(0, 255))], ext=[OPT('note', CharString('IA5String'))]), [{'id': 7, 'note': 'hi'}])
m.add('D3', Sequence([F('id', Integer(0, 255))],
                     ext=[OPT('note', CharString('IA5String')), DEF('level', Integer(0, 255), 9)]),
      [{'id': 7, 'note': 'hi', 'level': 10}], tags=['default'])
m.decode_only('D3', {'id': 7}, 'sent by D1: extension bit 0, "level" takes its default value 9',
              via='D1', via_value={'id': 7}, clauses=['19.5'], tags=['older-version'])
m.decode_only('D3', {'id': 7, 'note': 'hi'}, 'sent by D2: the bitmap has no bit for "level", which takes its default '
              'value 9', via='D2', via_value={'id': 7, 'note': 'hi'}, clauses=['19.5'], tags=['older-version'])
m.decode_only('D3', {'id': 7, 'level': 9}, 'the default value of the addition encoded explicitly: forbidden to the '
              'sender by 19.5, but decodable', encode_defaults=True, clauses=['19.5'], tags=['default-encoded', 'lenient'])

m = module('ChoiceVersions', '13-extensibility', 'Encodings exchanged between versions of a CHOICE and ENUMERATED',
           doc='''A receiver of version 1 cannot decode an alternative or enumeration added later, but it can
           skip it when it is inside a SEQUENCE OF: the reject vectors document the bare case.''',
           clauses=['23.8', '14.3'], tags=['choice', 'extensible', 'version-compat'])
m.add('C1', Choice([F('a', Integer(0, 15)), F('b', Boolean())], ext=[]), [{'a': 3}])
m.add('C2', Choice([F('a', Integer(0, 15)), F('b', Boolean())], ext=[F('c', CharString('IA5String'))]), [{'c': 'new'}])
m.decode_only('C2', {'a': 3}, 'sent by version 1', via='C1', via_value={'a': 3}, tags=['older-version'])
m.decode_only('C1', {'b': True}, 'sent by version 2, root alternative', via='C2', via_value={'b': True},
              tags=['newer-version'])

m = module('SequenceManyExtensions', '13-extensibility', 'SEQUENCE with 64 and 65 extension additions',
           doc='''The number of extension additions is a normally small length: n-1 in six bits up to 64,
           and a one bit followed by a general length determinant above (11.9.3.4).''',
           clauses=['19.8', '11.9.3.4'], tags=['sequence', 'extensible', 'normally-small-length'])
for n in [63, 64, 65, 130]:
    exts = [OPT('e%d' % i, Integer(0, 255)) for i in range(n)]
    tags = ['normally-small-long-form'] if n > 64 else []
    m.add('Ext%d' % n, Sequence([F('a', Boolean())], ext=exts),
          [{'a': True}, {'a': True, 'e0': 1}, {'a': True, 'e%d' % (n - 1): 255},
           dict({'a': False}, **{'e%d' % i: i for i in range(0, n, 7)})], tags=tags)

m = module('SetExtensible', '13-extensibility', 'SET with extension additions',
           doc='''Root components in canonical tag order, extension additions in the order of their
           definition (clause 21).''',
           tagging='EXPLICIT', clauses=['21', '19.9'], tags=['set', 'extensible', 'tag-order'])
m.add('Shuffled', Set([F('c', Integer(0, 15), tag='[2]'), F('a', Integer(0, 15), tag='[0]')],
                      ext=[OPT('z', Integer(0, 15), tag='[9]'), OPT('y', Integer(0, 15), tag='[10]')]),
      [V({'c': 0xC, 'a': 0xA}, 'root as a, c'), {'c': 0xC, 'a': 0xA, 'z': 1}, {'c': 0xC, 'a': 0xA, 'y': 2},
       {'c': 0xC, 'a': 0xA, 'z': 1, 'y': 2}])
m.add('WithGroup', Set([F('b', Boolean(), tag='[1]'), F('a', Integer(0, 15), tag='[0]')],
                       ext=[Group([F('g1', Integer(0, 15), tag='[2]'), OPT('g2', Boolean(), tag='[3]')])]),
      [{'b': True, 'a': 1}, {'b': True, 'a': 1, 'g1': 5}, {'b': False, 'a': 1, 'g1': 5, 'g2': True}],
      tags=['extension-group'])
