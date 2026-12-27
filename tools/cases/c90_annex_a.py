"""ITU-T X.691 Annex A examples (the encodings are quoted from the Recommendation)."""
from refuper.ir import *
from refuper.dsl import module

VALUE = {
    'name': {'givenName': 'John', 'initial': 'P', 'familyName': 'Smith'},
    'title': 'Director',
    'number': 51,
    'dateOfHire': '19710917',
    'nameOfSpouse': {'givenName': 'Mary', 'initial': 'T', 'familyName': 'Smith'},
    'children': [
        {'name': {'givenName': 'Ralph', 'initial': 'T', 'familyName': 'Smith'}, 'dateOfBirth': '19571111'},
        {'name': {'givenName': 'Susan', 'initial': 'B', 'familyName': 'Jones'}, 'dateOfBirth': '19590717'},
    ],
}

A1_HEX = ('824ADFA3 700D005A 7B74F4D0 02661113 4F2CB8FA 6FE410C5 CB762C1C B16E0937'
          '0F2F2035 0169EDD3 D340102D 2C3B3868 01A80B4F 6E9E9A02 18B96ADD 8B162C41'
          '69F5E787 700C2059 5BF765E6 10C5CB57 2C1BB16E').replace(' ', '')
A2_HEX = ('865D51D2 888A5125 F1809984 44D3CB2E 3E9BF90C B8848B86 7396E8A8 8A5125F1'
          '81089B93 D71AA229 4497C632 AE222222 985CE521 885D54C1 70CAC838 B8').replace(' ', '')


def personnel(m, name_t, date_t):
    m.add('PersonnelRecord', Tagged('[APPLICATION 0] IMPLICIT', Set([
        F('name', Ref('Name')),
        F('title', CharString('VisibleString'), tag='[0]'),
        F('number', Ref('EmployeeNumber')),
        F('dateOfHire', Ref('Date'), tag='[1]'),
        F('nameOfSpouse', Ref('Name'), tag='[2]'),
        DEF('children', SequenceOf(Ref('ChildInformation')), [], tag='[3] IMPLICIT'),
    ])))
    m.add('ChildInformation', Set([F('name', Ref('Name')), F('dateOfBirth', Ref('Date'), tag='[0]')]))
    m.add('Name', Tagged('[APPLICATION 1] IMPLICIT', name_t))
    m.add('EmployeeNumber', Tagged('[APPLICATION 2] IMPLICIT', Integer()))
    m.add('Date', Tagged('[APPLICATION 3] IMPLICIT', date_t))


m = module('AnnexA1', '20-composite', 'X.691 A.1: personnel record without subtype constraints',
           doc='The example of ITU-T X.691 (02/2021) A.1; expected encoding quoted from A.1.4.1.',
           tagging='EXPLICIT', clauses=['A.1'], tags=['annex-a', 'set', 'sequence', 'visiblestring'])
personnel(m, Sequence([F('givenName', CharString('VisibleString')), F('initial', CharString('VisibleString')),
                       F('familyName', CharString('VisibleString'))]),
          CharString('VisibleString'))
v = m.vec('PersonnelRecord', VALUE, note='Record value of A.1.2; encoding as printed in A.1.4.1 (84 octets)', tags=['spec-example'])
assert v.hex == A1_HEX, v.hex

m = module('AnnexA2', '20-composite', 'X.691 A.2: personnel record with subtype constraints',
           doc='The example of ITU-T X.691 (02/2021) A.2; expected encoding quoted from A.2.4.1.',
           tagging='EXPLICIT', clauses=['A.2'], tags=['annex-a', 'set', 'sequence', 'permitted-alphabet', 'size'])
NAME_ALPHA = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-.'
personnel(m, Sequence([F('givenName', Ref('NameString')),
                       F('initial', CharString('VisibleString', 1, 1, alphabet=NAME_ALPHA, asn1='NameString (SIZE (1))')),
                       F('familyName', Ref('NameString'))]),
          CharString('VisibleString', 8, 8, alphabet='0123456789',
                     asn1='VisibleString (FROM ("0".."9") ^ SIZE (8))'))
m.add('NameString', CharString('VisibleString', 1, 64, alphabet=NAME_ALPHA,
                               asn1='VisibleString (FROM ("a".."z" | "A".."Z" | "-.") ^ SIZE (1..64))'))
v = m.vec('PersonnelRecord', VALUE, note='Record value of A.2.2; encoding as printed in A.2.4.1 (61 octets)', tags=['spec-example'])
assert v.hex == A2_HEX, v.hex

# ---------------------------------------------------------------------- A.3
A3_HEX = ('40CBAA3A 5108A512 5F180330 889A7965 C7D37F20 CB8848B8 19CE5BA2 A114A24B'
          'E3011372 7AE35422 94497C61 95711118 22985CE5 21842EAA 60B832B2 0E2E0202 80').replace(' ', '')
m = module('AnnexA3', '20-composite', 'X.691 A.3: personnel record with extension markers',
           doc='The example of ITU-T X.691 (02/2021) A.3; expected encoding quoted from A.3.4.1.',
           tagging='EXPLICIT', clauses=['A.3'],
           tags=['annex-a', 'set', 'sequence', 'extensible', 'permitted-alphabet', 'size'])
m.add('PersonnelRecord', Tagged('[APPLICATION 0] IMPLICIT', Set([
    F('name', Ref('Name')),
    F('title', CharString('VisibleString'), tag='[0]'),
    F('number', Ref('EmployeeNumber')),
    F('dateOfHire', Ref('Date'), tag='[1]'),
    F('nameOfSpouse', Ref('Name'), tag='[2]'),
    OPT('children', SequenceOf(Ref('ChildInformation'), 2, 2, ext=True), tag='[3] IMPLICIT'),
], ext=[])))
m.add('ChildInformation', Set([F('name', Ref('Name')), F('dateOfBirth', Ref('Date'), tag='[0]')],
                              ext=[OPT('sex', Enumerated([('male', 1), ('female', 2), ('unknown', 3)]),
                                       tag='[1] IMPLICIT')]))
m.add('Name', Tagged('[APPLICATION 1] IMPLICIT', Sequence([
    F('givenName', Ref('NameString')),
    F('initial', CharString('VisibleString', 1, 1, alphabet=NAME_ALPHA, asn1='NameString (SIZE (1))')),
    F('familyName', Ref('NameString'))], ext=[])))
m.add('EmployeeNumber', Tagged('[APPLICATION 2] IMPLICIT', Integer(0, 9999, ext=True)))
m.add('Date', Tagged('[APPLICATION 3] IMPLICIT',
                     CharString('VisibleString', 8, 8, ext=True, alphabet='0123456789',
                                asn1='VisibleString (FROM ("0".."9") ^ SIZE (8, ..., 9..20))')))
m.add('NameString', CharString('VisibleString', 1, 64, ext=True, alphabet=NAME_ALPHA,
                               asn1='VisibleString (FROM ("a".."z" | "A".."Z" | "-.") ^ SIZE (1..64, ...))'))
VALUE3 = {
    'name': {'givenName': 'John', 'initial': 'P', 'familyName': 'Smith'},
    'title': 'Director',
    'number': 51,
    'dateOfHire': '19710917',
    'nameOfSpouse': {'givenName': 'Mary', 'initial': 'T', 'familyName': 'Smith'},
    'children': [
        {'name': {'givenName': 'Ralph', 'initial': 'T', 'familyName': 'Smith'}, 'dateOfBirth': '19571111'},
        {'name': {'givenName': 'Susan', 'initial': 'B', 'familyName': 'Jones'}, 'dateOfBirth': '19590717',
         'sex': 'female'},
    ],
}
v = m.vec('PersonnelRecord', VALUE3, note='Record value of A.3.2; encoding as printed in A.3.4.1 (65 octets)', tags=['spec-example'])
assert v.hex == A3_HEX, v.hex
no_children = dict(VALUE3)
del no_children['children']
m.vec('PersonnelRecord', no_children, note='same record without the optional children')
big = dict(VALUE3, number=10000, dateOfHire='1971091700')
m.vec('PersonnelRecord', big, note='employee number and date outside their extension roots')
three = dict(VALUE3, children=VALUE3['children'] + [
    {'name': {'givenName': 'Ann', 'initial': 'X', 'familyName': 'Smith'}, 'dateOfBirth': '19620101', 'sex': 'unknown'}])
m.vec('PersonnelRecord', three, note='three children: size outside the extension root SIZE (2, ...)')

# ---------------------------------------------------------------------- A.4
m = module('AnnexA4', '20-composite', 'X.691 A.4: record with extension addition groups',
           doc='The example of ITU-T X.691 (02/2021) A.4; expected encoding quoted from A.4.4.1.',
           clauses=['A.4'], tags=['annex-a', 'sequence', 'choice', 'extensible', 'extension-group', 'second-root'])
m.add('Ax', Sequence(
    [F('a', Integer(250, 253)), F('b', Boolean()),
     F('c', Choice([F('d', Integer())], ext=[Group([F('e', Boolean()), F('f', CharString('IA5String'))])]))],
    ext=[Group([F('g', CharString('NumericString', 3, 3)), OPT('h', Boolean())])],
    root2=[OPT('i', CharString('BMPString')), OPT('j', CharString('PrintableString'))]))
v = m.vec('Ax', {'a': 253, 'b': True, 'c': {'e': True}, 'g': '123', 'h': True},
          note='Value of A.4.2; encoding as printed in A.4.4.1 (8 octets)', tags=['spec-example'])
assert v.hex == '9E000600040A4690', v.hex
m.vec('Ax', {'a': 250, 'b': False, 'c': {'d': 0}}, note='root only')
m.vec('Ax', {'a': 251, 'b': True, 'c': {'f': 'text'}, 'g': '007', 'i': 'bmp', 'j': 'Print'},
      note='both optional components of the second root part and the group without h')
m.vec('Ax', {'a': 252, 'b': True, 'c': {'d': -70000}, 'j': 'only j'}, note='second root part only')
