"""BIT STRING (clause 16)."""
from refuper.ir import *
from refuper.dsl import module, V


def pat(n, kind):
    if kind == 'zeros':
        return '0' * n
    if kind == 'ones':
        return '1' * n
    if kind == 'alt':
        return ('10' * n)[:n]
    if kind == 'last':
        return '0' * (n - 1) + '1' if n else ''
    return ('1' + '0' * (n - 1)) if n else ''


def pats(n):
    out = []
    for k in ('zeros', 'ones', 'alt', 'last', 'first'):
        p = pat(n, k)
        if p not in out:
            out.append(p)
    return out


m = module('BitStringFixed', '05-bitstring', 'BIT STRING of fixed size',
           doc='''No length determinant for a fixed size below 64K bits (16.9, 16.10).  In the UNALIGNED
           variant sizes of 16 bits or less and of more than 16 bits are encoded alike.''',
           clauses=['16.9', '16.10'], tags=['bitstring', 'fixed-size'])
for n in [1, 2, 3, 7, 8, 9, 15, 16, 17, 23, 24, 25, 31, 32, 33, 63, 64, 65, 100, 128, 129, 256]:
    m.add('Bits%d' % n, BitString(n, n), pats(n))
m.add('InSequence', Sequence([F('a', BitString(3, 3)), F('b', BitString(5, 5)), F('c', BitString(17, 17))]),
      [{'a': '101', 'b': '11111', 'c': '1' + '0' * 15 + '1'}, {'a': '000', 'b': '00000', 'c': '0' * 17}])
m.encode_reject('Bits8', '1010101', 'seven bits for SIZE (8)')
m.encode_reject('Bits8', '101010101', 'nine bits for SIZE (8)')

m = module('BitStringVariable', '05-bitstring', 'BIT STRING of variable size',
           doc='''A length determinant in bits precedes the value: a constrained whole number when the
           upper bound is below 64K, the general form otherwise (16.11, 11.9.4).''',
           clauses=['16.11', '11.9.4.1', '11.9.3.6'], tags=['bitstring', 'variable-size'])
m.add('Any', BitString(), ['', '0', '1', '1010', '11111111', '111111111', '0' * 16, '1' * 17,
                           pat(127, 'alt'), V(pat(128, 'alt'), '128 bits: two-octet length determinant',
                                              clauses=['11.9.3.7']),
                           pat(129, 'ones'), pat(1000, 'alt'), V(pat(16383, 'alt'), 'longest unfragmented value')])
m.add('Max7', BitString(0, 7), ['', '1', '101', '1111111'])
m.add('From1To8', BitString(1, 8), ['1', '0', '10101010', '11111111'])
m.add('Max16', BitString(0, 16), ['', '1', '1' * 16, '0' * 16])
m.add('From4To12', BitString(4, 12), ['1010', '10101', '1' * 12])
m.add('Max255', BitString(0, 255), ['', '1', pat(255, 'alt')])
m.add('Max256', BitString(0, 256), ['', pat(256, 'alt')])
m.add('From10To10000', BitString(10, 10000), [pat(10, 'alt'), pat(11, 'ones'), pat(300, 'alt')])
m.add('SemiFrom0', BitString(0, None, asn1='BIT STRING (SIZE (0..MAX))'), ['', '1', pat(200, 'alt')])
m.add('SemiFrom8', BitString(8, None), [pat(8, 'alt'), pat(9, 'ones'), pat(130, 'alt')],
      note='no upper bound: the general length determinant carries the size itself, not size - lower bound',
      clauses=['11.9.3.5'])
m.encode_reject('From4To12', '101', 'three bits for SIZE (4..12)')
m.encode_reject('Max7', '11111111', 'eight bits for SIZE (0..7)')

m = module('BitStringExtensible', '05-bitstring', 'BIT STRING with an extensible size constraint',
           doc='''One extension bit; sizes outside the root use the general (semi-constrained) length
           determinant (16.6).''',
           clauses=['16.6'], tags=['bitstring', 'extensible'])
m.add('Fixed4Ext', BitString(4, 4, ext=True), ['1010', V('101', 'three bits: outside the root'), '10101', '',
                                               pat(130, 'alt')])
m.add('Max8Ext', BitString(0, 8, ext=True), ['', '1', '11111111', '111111111', pat(200, 'alt')])
m.add('From2To6Ext', BitString(2, 6, ext=True, asn1='BIT STRING (SIZE (2..6, ..., 10..12))'),
      ['10', '101010', '1', '1010101', '1010101010'])
m.add('ZeroExt', BitString(0, 0, ext=True), [V('', 'root is SIZE (0): extension bit only'), '1'])

m = module('BitStringNamed', '05-bitstring', 'BIT STRING with named bits',
           doc='''With a NamedBitList trailing zero bits carry no information: the encoder sends the
           shortest bit string that carries the value and satisfies the size constraint (16.2, 16.3).
           The value given in each vector is the bit string as transmitted.''',
           clauses=['16.2', '16.3'], tags=['bitstring', 'named-bits'])
NB = [('read', 0), ('write', 1), ('exec', 2), ('admin', 7)]
m.add('Perms', BitString(named=NB),
      [V('', 'no bit set: empty bit string'), V('1', '{read}'), V('01', '{write}'), V('101', '{read, exec}'),
       V('00000001', '{admin}'), V('11100001', '{read, write, exec, admin}')])
m.add('Perms8', BitString(8, 8, named=NB),
      [V('00000000', 'no bit set, padded to the fixed size'), V('10000000', '{read}'), V('00000001', '{admin}'),
       '11100001'])
m.add('Perms4To8', BitString(4, 8, named=NB),
      [V('0000', 'no bit set, padded to the lower bound'), V('1000', '{read}'), V('0010', '{exec}'),
       V('00000001', '{admin}')])
m.add('PermsMax16', BitString(0, 16, named=NB), ['', '1', '00000001'])
m.add('PermsExt', BitString(4, 8, ext=True, named=NB),
      [V('1000', '{read}'), V('00000001', '{admin}')])

m = module('BitStringContaining', '05-bitstring', 'BIT STRING with a contents constraint',
           doc='''A contents constraint (CONTAINING) is not PER-visible.  When a PER encoding is carried in a
           bit string it is not padded to an octet boundary, and an empty encoding becomes a single zero
           bit (11.1.3.2).  Values are given as the raw bit string.''',
           clauses=['11.1.3.2', '16.11'], tags=['bitstring', 'containing'])
m.add('Inner', Integer(0, 7), [5])
m.add('Wrapped', BitString(asn1='BIT STRING (CONTAINING Inner)'),
      [V('101', 'contains Inner value 5 (three bits, no padding)'), V('000', 'contains Inner value 0')])
m.add('WrappedNull', BitString(asn1='BIT STRING (CONTAINING NULL)'),
      [V('0', 'contains NULL: the empty encoding is replaced by a single zero bit')])
