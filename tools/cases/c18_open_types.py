"""Open types (11.2) coming from information object classes.

The decoded value of an open type field is given as the octets it carries (a complete encoding of
some other type of the module); the note of each vector names that type and its value.
"""
from refuper.ir import *
from refuper.dsl import module, V
from refuper.encoder import Encoder


def inner(m, type_name, value):
    return Encoder(m).encode(type_name, value)[0]


CLASS_TEXT = '''OPERATION ::= CLASS {
    &code INTEGER (0..255) UNIQUE,
    &Argument
} WITH SYNTAX { CODE &code ARGUMENT &Argument }

ping OPERATION ::= { CODE 1 ARGUMENT NULL }
setLevel OPERATION ::= { CODE 2 ARGUMENT Level }
move OPERATION ::= { CODE 3 ARGUMENT Point }
log OPERATION ::= { CODE 4 ARGUMENT Text }
flag OPERATION ::= { CODE 5 ARGUMENT BOOLEAN }

Operations OPERATION ::= { ping | setLevel | move | log | flag }
'''

m = module('OpenTypeTable', '18-open-types', 'Open types constrained by an information object set',
           doc='''A component whose type is taken from an information object class field is an open type:
           a length in octets followed by a complete encoding (padded to whole octets; one zero octet if
           the value has no bits).  Table and component relation constraints are not PER-visible
           (10.3.3), so the code is encoded as INTEGER (0..255) and the argument has no relation to it
           in the encoding.''',
           clauses=['11.2', '11.1', '10.3.3'], tags=['open-type', 'information-object-class'], extra=CLASS_TEXT)
m.add('Level', Integer(0, 7))
m.add('Point', Sequence([F('x', Integer(-128, 127)), F('y', Integer(-128, 127)), OPT('label', CharString('IA5String', 1, 8))]))
m.add('Text', CharString('IA5String'))
INVOKE = Sequence([F('invokeId', Integer(0, 65535)),
                   F('code', Integer(0, 255, asn1='OPERATION.&code ({Operations})')),
                   F('argument', OpenType('OPERATION.&Argument ({Operations}{@code})'))])
m.add('Invoke', INVOKE, [
    V({'invokeId': 1, 'code': 1, 'argument': b'\x00'}, 'argument NULL: no bits, so the open type holds one zero octet',
      tags=['zero-bits']),
    V({'invokeId': 2, 'code': 2, 'argument': inner(m, 'Level', 5)}, 'argument Level : 5 (three bits, padded to A0)'),
    V({'invokeId': 3, 'code': 3, 'argument': inner(m, 'Point', {'x': -1, 'y': 100})}, 'argument Point : { x -1, y 100 }'),
    V({'invokeId': 4, 'code': 3, 'argument': inner(m, 'Point', {'x': 0, 'y': 0, 'label': 'origin'})},
      'argument Point : { x 0, y 0, label "origin" }'),
    V({'invokeId': 65535, 'code': 4, 'argument': inner(m, 'Text', 'hello, world')}, 'argument Text : "hello, world"'),
    V({'invokeId': 5, 'code': 4, 'argument': inner(m, 'Text', '')}, 'argument Text : "" (a single length octet 00)'),
    V({'invokeId': 6, 'code': 5, 'argument': b'\x80'}, 'argument BOOLEAN : TRUE'),
    V({'invokeId': 7, 'code': 4, 'argument': inner(m, 'Text', 'x' * 200)},
      'argument Text of 200 characters: 177 octets, so the open type length takes two octets',
      tags=['length-determinant']),
])
m.add('InvokeExt', Sequence([F('code', Integer(0, 255, asn1='OPERATION.&code ({Operations})')),
                             OPT('argument', OpenType('OPERATION.&Argument ({Operations}{@code})')),
                             DEF('urgent', Boolean(), False)],
                            ext=[OPT('trailer', OpenType('OPERATION.&Argument ({Operations})'))]),
      [V({'code': 1}, 'no argument'),
       V({'code': 2, 'argument': inner(m, 'Level', 7), 'urgent': True}, 'argument Level : 7'),
       V({'code': 3, 'argument': inner(m, 'Point', {'x': 1, 'y': 2}), 'trailer': inner(m, 'Level', 1)},
         'an open type as extension addition: an open type (the addition) holding an open type (the field)',
         tags=['extensible'])])
m.add('Batch', SequenceOf(INVOKE, 0, 4, asn1='SEQUENCE (SIZE (0..4)) OF Invoke'),
      [V([], 'empty batch'),
       V([{'invokeId': 1, 'code': 1, 'argument': b'\x00'}, {'invokeId': 2, 'code': 2, 'argument': inner(m, 'Level', 3)},
          {'invokeId': 3, 'code': 5, 'argument': b'\x00'}], 'three invocations; open types start at any bit position')])
m.add('Either', Choice([F('known', Ref('Point')), F('other', OpenType('OPERATION.&Argument ({Operations})'))]),
      [V({'other': inner(m, 'Text', 'abc')}, 'open type as CHOICE alternative: Text : "abc"'),
       {'known': {'x': 1, 'y': 1}}], tags=['choice'])

m = module('OpenTypeBuiltinClasses', '18-open-types', 'TYPE-IDENTIFIER, ABSTRACT-SYNTAX and INSTANCE OF',
           doc='''The built-in classes give an OBJECT IDENTIFIER and an open type.  INSTANCE OF is encoded as
           the SEQUENCE { type-id, value [0] } it stands for (X.681 Annex C).''',
           clauses=['11.2', '24'], tags=['open-type', 'information-object-class', 'object-identifier'])
m.add('Number', Integer(0, 1000))
m.add('Typed', Sequence([F('id', ObjectIdentifier(asn1='TYPE-IDENTIFIER.&id')),
                         F('value', OpenType('TYPE-IDENTIFIER.&Type'))]),
      [V({'id': '1.3.6.1.4.1.99999.1', 'value': inner(m, 'Number', 1000)}, 'value Number : 1000'),
       V({'id': '2.999.1', 'value': b'\x00'}, 'value NULL'),
       V({'id': '2.999.2', 'value': bytes(range(1, 130))}, 'any 129 octets: two-octet length',
         tags=['length-determinant'])])
m.add('Bare', OpenType('TYPE-IDENTIFIER.&Type'),
      [V(b'\x00', 'a top-level open type: length 1, one zero octet'), V(inner(m, 'Number', 513), 'Number : 513')],
      note='an open type as the outermost type')
m.add('Instance', Sequence([F('type-id', ObjectIdentifier()), F('value', OpenType(''))],
                           asn1='INSTANCE OF TYPE-IDENTIFIER'),
      [V({'type-id': '2.999.3', 'value': inner(m, 'Number', 7)}, 'value Number : 7')], tags=['instance-of'])
m.add('Syntaxes', SequenceOf(Sequence([F('id', ObjectIdentifier(asn1='ABSTRACT-SYNTAX.&id')),
                                       DEF('property', BitString(named=[('handles-invalid-encodings', 0)],
                                                                 asn1='ABSTRACT-SYNTAX.&property'), '')])),
      [V([{'id': '2.999.4'}, {'id': '2.999.5', 'property': '1'}], 'two abstract syntax identifications')],
      tags=['named-bits'])
