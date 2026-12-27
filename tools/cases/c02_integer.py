"""INTEGER (clause 13) and the whole-number encodings of 11.3 - 11.8."""
from refuper.ir import *
from refuper.dsl import module, V


def uniq(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def edges(lb, ub):
    mid = (lb + ub) // 2
    return uniq([lb, lb + 1, mid, ub - 1, ub] if ub - lb >= 4 else list(range(lb, ub + 1)))


# ---------------------------------------------------------------- constrained
m = module('IntegerConstrained', '02-integer', 'Constrained INTEGER: non-negative ranges',
           doc='''A constrained whole number is encoded as (value - lower bound) in the minimum
           number of bits needed for the range, whatever the size of the range (11.5.6).''',
           clauses=['13.2.2', '11.5.6'], tags=['integer', 'constrained'])
for ub in [1, 2, 3, 4, 6, 7, 8, 14, 15, 16, 30, 31, 32, 62, 63, 64, 126, 127, 128, 254, 255, 256, 257,
           510, 511, 512, 1023, 1024, 4095, 4096, 32767, 32768, 65534, 65535, 65536, 65537,
           16777215, 16777216, 2147483647, 2147483648, 4294967295]:
    m.add('R0to%d' % ub, Integer(0, ub), edges(0, ub))

m = module('IntegerConstrainedOffset', '02-integer', 'Constrained INTEGER: non-zero and negative lower bounds',
           doc='The offset from the lower bound is encoded, never the value itself.',
           clauses=['13.2.2', '11.5.6'], tags=['integer', 'constrained'])
for lb, ub in [(1, 2), (1, 8), (1, 9), (3, 6), (10, 20), (100, 163), (100, 164), (1000, 1001), (255, 256),
               (256, 511), (65535, 65536), (65536, 131071), (1000000, 1000255), (4294967295, 4294967296),
               (-1, 0), (-1, 1), (-8, 7), (-128, 127), (-129, 127), (-128, 128), (-255, 255), (-256, 255),
               (-32768, 32767), (-32769, 32767), (-100, -1), (-1000, -990), (-2147483648, 2147483647),
               (-2147483648, -1), (-99999, 99999)]:
    name = 'R%sto%s' % (str(lb).replace('-', 'M'), str(ub).replace('-', 'M'))
    m.add(name, Integer(lb, ub), edges(lb, ub))

m = module('IntegerSingleValue', '02-integer', 'INTEGER restricted to a single value',
           doc='No bits are produced (13.2.1); as an outermost value the encoding is one zero octet.',
           clauses=['13.2.1', '11.5.4'], tags=['integer', 'constrained', 'zero-bits'])
for v in [0, 1, 5, -1, 255, 65536, -1000000, 2 ** 40]:
    m.add('Only%s' % str(v).replace('-', 'M'), Integer(v, v), [v])
m.add('InSequence', Sequence([F('a', Boolean()), F('k', Integer(7, 7)), F('b', Boolean())]),
      [{'a': True, 'k': 7, 'b': True}, {'a': False, 'k': 7, 'b': True}],
      note='the single-valued component leaves no trace between the two BOOLEAN bits')

m = module('IntegerConstrainedWide', '02-integer', 'Constrained INTEGER: ranges of 33 to 64 bits',
           doc='''In the UNALIGNED variant even very large ranges use a fixed-width bit-field
           (13 NOTE 2); there is never a length determinant.''',
           clauses=['13.2.2', '11.5.6'], tags=['integer', 'constrained', 'wide-range'])
for lb, ub, name in [(0, 2 ** 32, 'U33'), (0, 2 ** 40 - 1, 'U40'), (0, 2 ** 48 - 1, 'U48'), (0, 2 ** 53 - 1, 'U53'),
                     (0, 2 ** 53, 'U53plus1'), (0, 2 ** 56 - 1, 'U56'), (0, 2 ** 63 - 1, 'U63'),
                     (0, 2 ** 64 - 1, 'U64'), (-2 ** 63, 2 ** 63 - 1, 'S64'), (-2 ** 47, 2 ** 47 - 1, 'S48'),
                     (1, 2 ** 64, 'From1To2pow64'), (2 ** 63, 2 ** 64 - 1, 'UpperHalfU64')]:
    m.add(name, Integer(lb, ub), edges(lb, ub), tags=['big-integer'] if max(abs(lb), abs(ub)) >= 2 ** 53 else [])
m.add('OddBounds', Integer(2 ** 53 + 1, 2 ** 53 + 16), [2 ** 53 + 1, 2 ** 53 + 2, 2 ** 53 + 15, 2 ** 53 + 16],
      note='a small range (four bits) whose bounds are not binary64 numbers', tags=['big-integer'])
m.add('OddNegBounds', Integer(-(2 ** 53 + 3), -(2 ** 53 + 1)), [-(2 ** 53 + 3), -(2 ** 53 + 2), -(2 ** 53 + 1)],
      note='two bits', tags=['big-integer'])

m = module('IntegerConstrainedHuge', '02-integer', 'Constrained INTEGER: ranges wider than 64 bits',
           doc='Ranges that do not fit a 64-bit machine word still encode as one fixed-width bit-field.',
           clauses=['13.2.2', '11.5.6'], tags=['integer', 'constrained', 'wide-range', 'big-integer', 'beyond-64-bit'])
for lb, ub, name in [(0, 2 ** 64, 'U65'), (-2 ** 64, 2 ** 64, 'S66'), (0, 2 ** 100, 'U101'),
                     (0, 2 ** 128 - 1, 'U128'), (-2 ** 127, 2 ** 127 - 1, 'S128'), (0, 2 ** 256 - 1, 'U256')]:
    m.add(name, Integer(lb, ub), edges(lb, ub))

# ----------------------------------------------------------- semi-constrained
m = module('IntegerSemiConstrained', '02-integer', 'Semi-constrained INTEGER (lower bound only)',
           doc='''(value - lower bound) in the minimum number of octets, preceded by a length
           determinant counting those octets (13.2.3, 11.7, 11.9).''',
           clauses=['13.2.3', '11.7.4', '11.9.3.6'], tags=['integer', 'semi-constrained'])
OFFS = [0, 1, 127, 128, 255, 256, 32767, 32768, 65535, 65536, 2 ** 24 - 1, 2 ** 24, 2 ** 31 - 1, 2 ** 31,
        2 ** 32 - 1, 2 ** 32, 2 ** 40]
for lb in [0, 1, -1, 100, -100, 256, -256, 65536, -2 ** 31]:
    m.add('From%s' % str(lb).replace('-', 'M'), Integer(lb, None), [lb + o for o in OFFS])

m = module('IntegerSemiConstrainedBig', '02-integer', 'Semi-constrained INTEGER: values beyond 64 bits',
           clauses=['13.2.3', '11.7.4', '11.9.3.6', '11.9.3.7'],
           tags=['integer', 'semi-constrained', 'big-integer'])
m.add('Natural', Integer(0, None),
      [2 ** 53, 2 ** 56 - 1, 2 ** 63 - 1, 2 ** 63, 2 ** 64 - 1,
       V(2 ** 64, 'nine octets', tags=['beyond-64-bit']), V(2 ** 100, tags=['beyond-64-bit']),
       V(2 ** 1016 - 1, '127 octets: longest value with a one-octet length', tags=['beyond-64-bit']),
       V(2 ** 1016, '128 octets: length determinant takes two octets (10xxxxxx xxxxxxxx)', tags=['beyond-64-bit'])])
m.add('FromBigBound', Integer(2 ** 64, None), [2 ** 64, 2 ** 64 + 1, 2 ** 64 + 255, 2 ** 64 + 256, 2 ** 65],
      tags=['beyond-64-bit'])
m.add('FromNegBigBound', Integer(-2 ** 64, None), [-2 ** 64, -2 ** 64 + 1, 0, 1, 2 ** 64], tags=['beyond-64-bit'])
m.add('FromOddBound', Integer(2 ** 53 + 1, None), [2 ** 53 + 1, 2 ** 53 + 2, 2 ** 53 + 257],
      note='the lower bound 9007199254740993 is not a binary64 number: rounding it shifts every value by one',
      tags=['bigint'])
m.add('FromOddNegBound', Integer(-(2 ** 53 + 1), None), [-(2 ** 53 + 1), -(2 ** 53), 0, 1],
      note='lower bound -9007199254740993: value 0 is sent as 9007199254740993 (07 20 00 00 00 00 00 01)',
      tags=['bigint'])

# -------------------------------------------------------------- unconstrained
m = module('IntegerUnconstrained', '02-integer', 'Unconstrained INTEGER',
           doc='''2's-complement in the minimum number of octets, preceded by a length determinant.
           A type with an upper bound but no lower bound is also encoded this way (13.2.4).''',
           clauses=['13.2.4', '11.8.3', '11.4.6', '11.9.3.6'], tags=['integer', 'unconstrained'])
VALS = [0, 1, -1, 2, -2, 127, 128, -128, -129, 255, 256, -255, -256, 32767, 32768, -32768, -32769, 65535, 65536,
        2 ** 23 - 1, 2 ** 23, -2 ** 23, -2 ** 23 - 1, 2 ** 31 - 1, 2 ** 31, -2 ** 31, -2 ** 31 - 1, 2 ** 32 - 1, 2 ** 32,
        2 ** 39 - 1, 2 ** 39, -2 ** 39, 2 ** 47 - 1, -2 ** 47, 2 ** 53 - 1, -(2 ** 53 - 1)]
m.add('Int', Integer(), VALS)
m.add('IntMinMax', Integer(asn1='INTEGER (MIN..MAX)'), [0, 1, -1, 128, -129, 65536])
m.add('UpTo10', Integer(None, 10), [10, 9, 0, -1, -128, -129, -65536],
      note='upper bound only: not a semi-constrained whole number, so encoded as unconstrained')
m.add('UpToM1', Integer(None, -1), [-1, -2, -128, -129, -32769])
m.add('InSequence', Sequence([F('flag', Boolean()), F('n', Integer()), F('tail', Boolean())]),
      [{'flag': True, 'n': 0, 'tail': True}, {'flag': False, 'n': -1, 'tail': False},
       {'flag': True, 'n': 300, 'tail': False}],
      note='the length octet and the contents are not octet-aligned in the UNALIGNED variant')
m.encode_reject('UpTo10', 11, 'value above the upper bound')

m = module('IntegerUnconstrainedBig', '02-integer', 'Unconstrained INTEGER: 64 bits and beyond',
           clauses=['13.2.4', '11.8.3', '11.4.6', '11.9.3.6', '11.9.3.7'],
           tags=['integer', 'unconstrained', 'big-integer'])
m.add('Int', Integer(),
      [2 ** 53, -2 ** 53, 2 ** 55 - 1, 2 ** 55, -2 ** 55, -2 ** 55 - 1, 2 ** 63 - 1, -2 ** 63,
       V(2 ** 63, 'nine octets: does not fit a signed 64-bit integer', tags=['beyond-64-bit']),
       V(-2 ** 63 - 1, 'nine octets', tags=['beyond-64-bit']),
       V(2 ** 64 - 1, tags=['beyond-64-bit']), V(2 ** 64, tags=['beyond-64-bit']),
       V(-2 ** 64, tags=['beyond-64-bit']), V(2 ** 100, tags=['beyond-64-bit']), V(-2 ** 100, tags=['beyond-64-bit']),
       V(10 ** 30, tags=['beyond-64-bit']), V(-10 ** 30, tags=['beyond-64-bit']),
       V(2 ** 1015 - 1, '127 octets: longest value with a one-octet length', tags=['beyond-64-bit']),
       V(2 ** 1015, '128 octets: two-octet length determinant', tags=['beyond-64-bit']),
       V(-2 ** 1015, '127 octets', tags=['beyond-64-bit']),
       V(-2 ** 1015 - 1, '128 octets: two-octet length determinant', tags=['beyond-64-bit'])])

# ----------------------------------------------------------------- extensible
m = module('IntegerExtensible', '02-integer', 'INTEGER with an extensible constraint',
           doc='''One extension bit; values inside the root use the root encoding, all other values
           are encoded as an unconstrained INTEGER with a length determinant (13.1).''',
           clauses=['13.1', '13.2.4'], tags=['integer', 'extensible'])
m.add('Ext0to7', Integer(0, 7, ext=True), [0, 3, 7, 8, -1, 127, 128, 255, 256, 65536, -129, 2 ** 40, -2 ** 40])
m.add('Ext1to10', Integer(1, 10, ext=True), [1, 10, 0, 11, 1000])
m.add('ExtM1to1', Integer(-1, 1, ext=True), [-1, 0, 1, 2, -2])
m.add('Ext0to255', Integer(0, 255, ext=True), [0, 255, 256, -1])
m.add('ExtSingle', Integer(5, 5, ext=True), [V(5, 'root is one value: extension bit only'), 4, 6, 0])
m.add('ExtWithAdditions', Integer(1, 10, ext=True, asn1='INTEGER (1..10, ..., 20..30)'),
      [1, 10, V(20, 'extension addition value: encoded as unconstrained'), 30, V(15, 'outside root')])
m.add('ExtRootRepeated', Integer(0, 10, ext=True, asn1='INTEGER (0..10, ..., 5)'),
      [V(5, 'present in root and in the additions: encoded as a root value', clauses=['10.4.3']), 0, 10, 11])
m.add('ExtSemi', Integer(0, None, ext=True), [0, 1, 255, 256, V(-1, 'below the root: extension'), -129],
      note='extensible semi-constrained root')
m.add('ExtUpper', Integer(None, 0, ext=True), [0, -1, -129, V(1, 'above the root: extension'), 128],
      note='extensible root without lower bound: both branches use the unconstrained encoding')
m.add('ExtWide', Integer(0, 2 ** 32 - 1, ext=True), [0, 2 ** 32 - 1, 2 ** 32, -1])
m.add('InSequence', Sequence([F('a', Integer(0, 7, ext=True)), F('b', Integer(0, 7, ext=True))]),
      [{'a': 1, 'b': 2}, {'a': 8, 'b': 2}, {'a': 1, 'b': 300}, {'a': -1, 'b': -1}])

m = module('IntegerExtensibleUnbounded', '02-integer', 'INTEGER with an extensible constraint that has no bound',
           doc='''The constraint is extensible, so there is an extension bit, although every value is in the
           root: "A is extensible, but the root is unconstrained and the extensibility bit is always set
           to zero" (B.3).  The value follows as an unconstrained INTEGER (13.1, 13.2.4).''',
           clauses=['13.1', '13.2.4', 'B.3'], tags=['integer', 'extensible'])
m.add('MinMaxExt', Integer(ext=True, asn1='INTEGER (MIN..MAX, ...)'),
      [0, 5, -1, 127, 128, -128, -129, 65536, 2 ** 40, -2 ** 40])
m.add('AnnexB', Integer(ext=True, asn1='INTEGER (MIN..MAX, ..., 1..10)'),
      [V(5, 'listed as an addition, but also in the root: encoded as a root value', clauses=['10.4.3']), 0, 11, -1],
      note='type A of X.691 B.3', tags=['annex-b'])
m.add('InSequence', Sequence([F('a', Integer(ext=True, asn1='INTEGER (MIN..MAX, ...)')), F('b', Integer(0, 7))]),
      [{'a': 5, 'b': 2}, {'a': -300, 'b': 7}])

m = module('IntegerNamedNumbers', '02-integer', 'INTEGER with named numbers',
           doc='Named numbers do not constrain the type and do not change the encoding.',
           clauses=['13'], tags=['integer', 'named-numbers'])
m.add('Level', Integer(named=[('low', 1), ('medium', 5), ('high', 10)]), [1, 5, 10, 0, 11, -1, 1000])
m.add('LevelBounded', Integer(0, 15, named=[('low', 1), ('medium', 5), ('high', 10)]), [0, 1, 5, 10, 15])
m.add('LevelByName', Integer(1, 10, named=[('low', 1), ('medium', 5), ('high', 10)],
                             asn1='INTEGER { low(1), medium(5), high(10) } (low..high)'),
      [1, 5, 10, 7], note='bounds given through named numbers: effective range 1..10')
