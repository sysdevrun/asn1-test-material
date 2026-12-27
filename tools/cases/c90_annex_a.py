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
v = m.vec('PersonnelRecord', VALUE, note='Record value of A.1.2; encoding as printed in A.1.4.1 (84 octets)')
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
v = m.vec('PersonnelRecord', VALUE, note='Record value of A.2.2; encoding as printed in A.2.4.1 (61 octets)')
assert v.hex == A2_HEX, v.hex
