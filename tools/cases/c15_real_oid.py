"""REAL (clause 15), OBJECT IDENTIFIER (24) and RELATIVE-OID (25)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('RealBinary', '15-real', 'REAL: base 2 values and special values',
           doc='''The contents octets of the CER/DER encoding (X.690 8.5 and 11.3) preceded by a length
           determinant: base 2 with an odd mantissa (or zero), no scaling factor, exponent in the fewest
           octets.  Zero has no contents octets.  JSON numbers stand for base 2 values.''',
           clauses=['15.2'], tags=['real', 'real-base2'])
m.add('Number', Real(),
      [V(0.0, 'zero: length 0, no contents'), V(1.0, 'mantissa 1, exponent 0: 80 00 01'), -1.0, 2.0, 0.5, -0.5, 3.0,
       10.0, 100.0, 0.25, 1.5, -1.5, 0.1, 3.141592653589793, 2.718281828459045, 1e10, 1e-10, 123456789.0,
       1.0 / 3.0, 255.0, 256.0, 65536.0, 4294967296.0, 9007199254740992.0,
       V(1e300, 'exponent needs two octets'), V(1e-300, 'exponent needs two octets'),
       V(1.7976931348623157e308, 'largest double'), V(5e-324, 'smallest subnormal double'),
       V(2.2250738585072014e-308, 'smallest normal double'), V(-1.7976931348623157e308, 'most negative double')])
m.add('Special', Real(),
      [V('INF', 'PLUS-INFINITY: one octet 40'), V('-INF', 'MINUS-INFINITY: one octet 41'),
       V('NaN', 'NOT-A-NUMBER: one octet 42', tags=['real-nan']), V('-0', 'minus zero: one octet 43', tags=['real-minus-zero'])],
      tags=['real-special'], clauses=['15.2'])
m.add('InSequence', Sequence([F('flag', Boolean()), F('x', Real()), F('y', Real())]),
      [{'flag': True, 'x': 0.0, 'y': 1.0}, {'flag': False, 'x': -2.5, 'y': 1024.0}])
m.add('Exact', Real(),
      [V(('b2', 1, 200), 'mantissa 1, exponent 200: exponent in two octets'),
       V(('b2', 1, -200), 'negative two-octet exponent'),
       V(('b2', 1, 40000), 'exponent in three octets', tags=['real-big-exponent']),
       V(('b2', 1, -40000), 'exponent in three octets', tags=['real-big-exponent']),
       V(('b2', 1, 10000000), 'exponent in four octets: first octet 83, then the exponent length',
         tags=['real-big-exponent']),
       V(('b2', 2 ** 70 + 1, 0), 'mantissa of nine octets, more than a double holds', tags=['real-big-mantissa']),
       V(('b2', -(2 ** 70 + 1), -5), tags=['real-big-mantissa']),
       V(('b2', 3, 0), 'the value 3')],
      note='values given exactly as mantissa x 2^exponent', tags=['real-exact'])

m = module('RealDecimal', '15-real', 'REAL: base 10 values',
           doc='''A base 10 abstract value keeps base 10 in the encoding (15.1): one octet 03 followed by the
           ISO 6093 NR3 text in the restricted form of X.690 11.3.2 (no leading or trailing zeros in the
           mantissa, "." before "E", "+0" for a zero exponent).''',
           clauses=['15.1', '15.2'], tags=['real', 'real-base10'])
m.add('Decimal', Real(),
      [V(('b10', 1, 0), '"1.E+0"'), V(('b10', 15, -1), '1.5 as "15.E-1"'), V(('b10', -1, -3), '"-1.E-3"'),
       V(('b10', 1, 100), '"1.E100"'), V(('b10', 123456789, -4), '"123456789.E-4"'),
       V(('b10', 314159, -5), '"314159.E-5"'), V(('b10', -5, 0), '"-5.E+0"'), V(('b10', 1, 1), 'ten as "1.E1"'),
       V(('b10', 7, -10), '"7.E-10"')])

m = module('ObjectIdentifierBasic', '16-object-identifier', 'OBJECT IDENTIFIER',
           doc='''The contents octets of the BER encoding preceded by a length determinant (clause 24).  The
           first two arcs share one subidentifier: 40 x first + second.''',
           clauses=['24'], tags=['object-identifier'])
m.add('Oid', ObjectIdentifier(),
      ['0.0', '0.39', '1.0', '1.2', '1.39', '2.0', '2.5.4.3', '1.2.840.113549', '1.2.840.113549.1.1.11',
       '1.3.6.1.4.1.311.21.20', '0.4.0.127.0.7', '2.16.840.1.101.3.4.2.1',
       V('2.40', 'first subidentifier 120'), V('2.47', 'first subidentifier 127: last value in one octet'),
       V('2.48', 'first subidentifier 128: two octets'), V('2.999', 'first subidentifier 1079: two octets'),
       V('2.999.3', 'the example arc of X.660'), V('1.2.127', 'arc 127: one octet'), V('1.2.128', 'arc 128: two octets'),
       V('1.2.16383', 'largest two-octet arc'), V('1.2.16384', 'three octets'), V('1.2.2097151', 'largest three-octet arc'),
       V('1.2.4294967295', 'arc 2^32-1: five octets'), V('1.2.4294967296', 'arc 2^32', tags=['big-arc']),
       V('1.2.18446744073709551615', 'arc 2^64-1: ten octets', tags=['big-arc']),
       V('1.2.18446744073709551616', 'arc 2^64', tags=['big-arc', 'beyond-64-bit']),
       V('2.18446744073709551535', 'second arc such that the first subidentifier is 2^64-1', tags=['big-arc']),
       V('2.25.329800735698586629295641978511506172918', 'UUID-based arc of 128 bits', tags=['big-arc', 'beyond-64-bit']),
       V('1.2.' + '.'.join(str(i) for i in range(1, 126)), '127 contents octets: one-octet length'),
       V('1.2.' + '.'.join(str(i) for i in range(1, 127)), '128 contents octets: two-octet length',
         clauses=['11.9.3.7'])])
m.add('InSequence', Sequence([F('flag', Boolean()), F('alg', ObjectIdentifier()), F('n', Integer(0, 7))]),
      [{'flag': True, 'alg': '1.2.840.113549.1.1.1', 'n': 5}])

m = module('RelativeOidBasic', '16-object-identifier', 'RELATIVE-OID',
           doc='BER contents octets with a length determinant; every arc is its own subidentifier (clause 25).',
           clauses=['25'], tags=['relative-oid'])
m.add('Rel', RelativeOid(),
      ['0', '1', '127', V('128', 'two octets'), '1.2.3', '8571.3.2', '0.0.0', '16383.16384',
       V('4294967295', 'arc 2^32-1'), V('4294967296', 'arc 2^32', tags=['big-arc']), '40.50.60.70.80.90.100'])
m.add('InSequence', Sequence([F('base', ObjectIdentifier()), F('rel', RelativeOid())]),
      [{'base': '1.3.6.1', 'rel': '4.1.311'}])
