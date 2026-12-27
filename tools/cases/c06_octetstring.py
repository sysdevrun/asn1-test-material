"""OCTET STRING (clause 17) and the general length determinant (11.9)."""
from refuper.ir import *
from refuper.dsl import module, V


def data(n, seed=0):
    return bytes((seed + i * 7 + (i >> 8)) & 0xFF for i in range(n))


m = module('OctetStringFixed', '06-octetstring', 'OCTET STRING of fixed size',
           doc='No length determinant for a fixed size below 64K octets (17.6, 17.7).',
           clauses=['17.6', '17.7'], tags=['octetstring', 'fixed-size'])
for n in [1, 2, 3, 4, 8, 16, 17, 32, 127, 128, 255, 256]:
    m.add('Octets%d' % n, OctetString(n, n), [bytes(n), bytes([0xFF]) * n, data(n, 1)])
m.add('InSequence', Sequence([F('flag', Boolean()), F('a', OctetString(2, 2)), F('b', OctetString(3, 3))]),
      [{'flag': True, 'a': b'\x12\x34', 'b': b'\x56\x78\x9a'}, {'flag': False, 'a': b'\x00\x00', 'b': b'\xff\xff\xff'}],
      note='not octet-aligned: the contents start right after the BOOLEAN bit')
m.encode_reject('Octets4', b'\x01\x02\x03', 'three octets for SIZE (4)')
m.encode_reject('Octets4', b'\x01\x02\x03\x04\x05', 'five octets for SIZE (4)')

m = module('OctetStringVariable', '06-octetstring', 'OCTET STRING of variable size',
           doc='''Length determinant in octets: constrained whole number when the upper bound is below
           64K, the general form otherwise (17.8, 11.9.4).''',
           clauses=['17.8', '11.9.4.1'], tags=['octetstring', 'variable-size'])
m.add('Max1', OctetString(0, 1), [b'', b'\x00', b'\xff'])
m.add('From1To2', OctetString(1, 2), [b'\xab', b'\xab\xcd'])
m.add('Max2', OctetString(0, 2), [b'', b'\x01', b'\x01\x02'])
m.add('From3To6', OctetString(3, 6), [data(3), data(4), data(6)])
m.add('Max255', OctetString(0, 255), [b'', data(1), data(255)])
m.add('From1To256', OctetString(1, 256), [data(1), data(256)])
m.add('Max256', OctetString(0, 256), [b'', data(256)], note='257 possible sizes: nine bits of length')
m.add('From10To20', OctetString(10, 20), [data(10), data(15), data(20)])
m.add('From500To600', OctetString(500, 600), [data(500), data(600)])
m.add('Max65535', OctetString(0, 65535), [b'', data(1), data(300)], note='16 bits of length')
m.encode_reject('From3To6', b'\x01\x02', 'two octets for SIZE (3..6)')
m.encode_reject('From3To6', bytes(7), 'seven octets for SIZE (3..6)')

m = module('OctetStringUnconstrained', '06-octetstring', 'OCTET STRING without size constraint',
           doc='''General length determinant (11.9.3.5 - 11.9.3.7): one octet up to 127, two octets up to
           16383.  Longer values are fragmented; see the fragmentation area.''',
           clauses=['17.8', '11.9.3.6', '11.9.3.7'], tags=['octetstring', 'length-determinant'])
m.add('Octets', OctetString(),
      [b'', b'\x00', b'\xff', data(2), data(126), V(data(127), 'longest value with a one-octet length'),
       V(data(128), 'two-octet length'), data(129), data(255), data(256), data(1000), data(4096),
       V(data(16383), 'longest unfragmented value')])
m.add('SemiFrom0', OctetString(0, None, asn1='OCTET STRING (SIZE (0..MAX))'), [b'', data(5), data(130)])
m.add('SemiFrom4', OctetString(4, None), [data(4), data(5), data(128)],
      note='no upper bound: the length determinant carries the size itself, not size - lower bound',
      clauses=['11.9.3.5'])
m.add('UpperAbove64K', OctetString(1, 100000), [data(1), data(127), data(128), data(300)],
      note='upper bound of 64K or more: encoded as if the length were unconstrained (11.9.4.2 NOTE)',
      clauses=['11.9.4.2'])
m.add('InSequence', Sequence([F('flag', Boolean()), F('data', OctetString()), F('tail', Boolean())]),
      [{'flag': True, 'data': b'', 'tail': True}, {'flag': True, 'data': b'\x01\x02\x03', 'tail': False},
       {'flag': False, 'data': data(200), 'tail': True}])
m.encode_reject('SemiFrom4', b'\x01\x02\x03', 'three octets for SIZE (4..MAX)')

m = module('OctetStringExtensible', '06-octetstring', 'OCTET STRING with an extensible size constraint',
           doc='One extension bit; sizes outside the root use the general length determinant (17.3).',
           clauses=['17.3'], tags=['octetstring', 'extensible'])
m.add('Fixed4Ext', OctetString(4, 4, ext=True), [data(4), V(data(3), 'outside the root'), data(5), b'', data(128)])
m.add('Max4Ext', OctetString(0, 4, ext=True), [b'', data(4), data(5), data(200)])
m.add('From1To8Ext', OctetString(1, 8, ext=True, asn1='OCTET STRING (SIZE (1..8, ..., 16))'),
      [data(1), data(8), V(b'', 'size 0 is below the root'), data(16), data(9)])
m.add('ZeroExt', OctetString(0, 0, ext=True), [V(b'', 'extension bit only'), b'\x01'])
m.add('SemiExt', OctetString(2, None, ext=True), [data(2), data(300), V(b'\x01', 'below the root lower bound')])

m = module('OctetStringContaining', '06-octetstring', 'OCTET STRING with a contents constraint',
           doc='''A contents constraint is not PER-visible: the type is encoded as a plain OCTET STRING whose
           value is the complete encoding (padded to whole octets, 11.1.3.1) of the contained type.
           Values are given as the raw octets.''',
           clauses=['11.1.1', '17.8'], tags=['octetstring', 'containing'])
m.add('Inner', Sequence([F('a', Integer(0, 7)), F('b', Boolean())]), [{'a': 5, 'b': True}])
m.add('Wrapped', OctetString(asn1='OCTET STRING (CONTAINING Inner)'),
      [V(b'\xB0', 'contains Inner { a 5, b TRUE }: four bits padded to one octet')])
m.add('WrappedNull', OctetString(asn1='OCTET STRING (CONTAINING NULL)'),
      [V(b'\x00', 'contains NULL: the empty encoding becomes one zero octet')])
m.add('WrappedSized', OctetString(1, 4, asn1='OCTET STRING (SIZE (1..4)) (CONTAINING Inner)'),
      [V(b'\xB0', 'the size constraint stays PER-visible')])
