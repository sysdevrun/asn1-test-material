"""Fragmentation of long values (11.9.3.8) and the 64K boundaries of length determinants."""
from refuper.ir import *
from refuper.dsl import module, V

K16 = 16384
K64 = 65536


def rnd(n, seed=1):
    """Deterministic pseudo-random octets (so that a misplaced fragment is noticed)."""
    out = bytearray()
    x = seed
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def rbits(n, seed=1):
    return ''.join(format(b, '08b') for b in rnd((n + 7) // 8, seed))[:n]


def rtext(n, alphabet, seed=1):
    return ''.join(alphabet[b % len(alphabet)] for b in rnd(n, seed))


def frag_note(n):
    parts, rest = [], n
    while rest >= K16:
        k = min(rest // K16, 4)
        parts.append('%dx16K' % k)
        rest -= k * K16
    parts.append(str(rest))
    return '%d = %s' % (n, ' + '.join(parts))


FRAG = ['fragmentation', 'large']

m = module('FragmentationOctetString', '19-fragmentation', 'Fragmented OCTET STRING',
           doc='''From 16384 items on, a value with a general length determinant is sent in fragments of
           1 to 4 times 16K items, each preceded by an octet 11xxxxxx, and always ends with a length
           determinant for the remaining 0..16383 items (11.9.3.8).''',
           clauses=['11.9.3.8', '11.9.3.8.1', '11.9.3.8.3', '17.8'], tags=FRAG + ['octetstring'])
m.add('Octets', OctetString(),
      [V(rnd(n, n), frag_note(n)) for n in
       [K16, K16 + 1, 2 * K16 - 1, 2 * K16, 2 * K16 + 1, 3 * K16, K64 - 1, K64, K64 + 1, 5 * K16, 8 * K16, 144 * 1024 + 1]])
m.add('InSequence', Sequence([F('before', Integer(0, 7)), F('data', OctetString()), F('after', Integer(0, 7))]),
      [V({'before': 5, 'data': rnd(K16 + 3, 7), 'after': 2},
         'fragments start at an arbitrary bit position and are followed by further components')])

m = module('FragmentationBitString', '19-fragmentation', 'Fragmented BIT STRING',
           doc='The unit of fragmentation is the bit: fragments of 16K bits are 2048 octets long.',
           clauses=['11.9.3.8', '16.11'], tags=FRAG + ['bitstring'])
m.add('Bits', BitString(), [V(rbits(n, n), frag_note(n) + ' bits') for n in
                            [K16, K16 + 1, 2 * K16, K64 - 1, K64, K64 + 1, 100000, 2 * K64 + 1]])

m = module('FragmentationCharString', '19-fragmentation', 'Fragmented character strings',
           doc='''Known-multiplier strings are fragmented by characters, whatever the number of bits per
           character; the other strings by octets, possibly in the middle of a character.''',
           clauses=['11.9.3.8', '30.5.7', '30.6.3'], tags=FRAG + ['charstring'])
LOWER = 'abcdefghijklmnopqrstuvwxyz'
m.add('Ia5', CharString('IA5String'), [V(rtext(n, LOWER + ' ', n), frag_note(n) + ' characters of 7 bits')
                                       for n in [K16, K16 + 1, K64]], tags=['ia5string'])
m.add('Numeric', CharString('NumericString'), [V(rtext(K16 + 5, '0123456789', 3), 'characters of 4 bits')],
      tags=['numericstring'])
m.add('Dna', CharString('IA5String', alphabet='ACGT'), [V(rtext(2 * K16 + 1, 'ACGT', 4), 'characters of 2 bits')],
      tags=['permitted-alphabet'])
m.add('OneChar', CharString('IA5String', alphabet='A'),
      [V('A' * K16, 'zero bits per character: the encoding is just the two length octets C1 00'),
       V('A' * (K64 + 1), 'C4 then 01')], tags=['permitted-alphabet', 'zero-bits'])
m.add('Bmp', CharString('BMPString'), [V(rtext(K16 + 1, LOWER, 5), 'characters of 16 bits')], tags=['bmpstring'])
m.add('Utf8', CharString('UTF8String'),
      [V(rtext(K16, LOWER, 6), '16384 octets'),
       V('\u00e9' * (K16 // 2), '8192 two-octet characters: 16384 octets', tags=['non-ascii']),
       V('a' + '\u00e9' * (K16 // 2), '16385 octets: the fragment boundary falls inside a character',
         tags=['non-ascii'])], tags=['utf8string'])

m = module('FragmentationSequenceOf', '19-fragmentation', 'Fragmented SEQUENCE OF and SET OF',
           doc='''The unit is the component; fragment boundaries fall between components and need not be
           on an octet boundary (20.6 NOTE 2).''',
           clauses=['11.9.3.8', '20.6'], tags=FRAG + ['sequence-of'])
m.add('Bools', SequenceOf(Boolean()),
      [V([bool(b & 1) for b in rnd(n, n)], frag_note(n) + ' components of one bit') for n in [K16, K16 + 1, K64]])
m.add('Nulls', SequenceOf(Null()),
      [V([None] * K16, 'components without bits: the encoding is C1 00'),
       V([None] * (2 * K16 + 5), 'C2 05'), V([None] * 70000, 'C4 then 91 70 (4464 as a two-octet length)')],
      tags=['zero-bits'])
m.add('Bytes', SequenceOf(Integer(0, 255)), [V(list(rnd(K16 + 2, 9)), '16K + 2 components of eight bits')])
m.add('Ints', SequenceOf(Integer()), [V([b - 128 for b in rnd(K16, 11)],
                                        '16K components, each with its own length octet')])
m.add('Records', SequenceOf(Sequence([F('on', Boolean()), OPT('n', Integer(0, 7))])),
      [V([dict({'on': bool(b & 1)}, **({'n': b >> 5} if b & 2 else {})) for b in rnd(K16 + 1, 13)],
         '16K + 1 components of variable length')])
m.add('SetOfBits', SetOf(Integer(0, 3)), [V(sorted(b & 3 for b in rnd(K16, 15)), '16K components')],
      tags=['set-of'])

m = module('LengthBoundary64K', '19-fragmentation', 'Length determinants around the 64K boundary',
           doc='''With an upper bound below 64K the length is a constrained whole number and the value is
           never fragmented, however long it is.  With an upper bound of 64K or more, even for a fixed
           size, the general length determinant is used, with fragmentation (11.9.4.2 and its NOTE).''',
           clauses=['11.9.4.1', '11.9.4.2', '11.9.1'], tags=['length-determinant', 'large', '64k-boundary'])
m.add('Max65535', OctetString(0, K64 - 1),
      [V(rnd(K16, 21), '16-bit length, no fragmentation although the value has 16K octets'),
       V(rnd(K64 - 1, 22), 'longest value: length field FFFF')], tags=['octetstring'])
m.add('Max65536', OctetString(0, K64),
      [V(rnd(100, 23), 'upper bound 64K: general length, one octet'), V(rnd(K16, 24), 'fragmented'),
       V(rnd(K64, 25), 'C4, 64K octets, then 00')], tags=['octetstring', 'fragmentation'])
m.add('From1To65536', OctetString(1, K64),
      [V(rnd(1, 26), 'the general length carries the size itself (1), not size - lower bound')],
      tags=['octetstring'])
m.add('Fixed65535', OctetString(K64 - 1, K64 - 1), [V(rnd(K64 - 1, 27), 'fixed size below 64K: no length determinant')],
      tags=['octetstring', 'fixed-size'])
m.add('Fixed65536', OctetString(K64, K64),
      [V(rnd(K64, 28), 'fixed size of 64K: length determinant and fragmentation are required (11.9.1)')],
      tags=['octetstring', 'fixed-size', 'fragmentation'])
m.add('Fixed16384', OctetString(K16, K16), [V(rnd(K16, 29), 'fixed size of 16K: no length determinant, no fragment')],
      tags=['octetstring', 'fixed-size'])
m.add('Around16K', OctetString(16000, 17000), [V(rnd(K16, 30), 'ten bits of length, no fragmentation'),
                                               rnd(16000, 31), rnd(17000, 32)], tags=['octetstring'])
m.add('ExtSmallRoot', OctetString(0, 10, ext=True),
      [V(rnd(K16 + 1, 33), 'outside the root: extension bit, then a fragmented value')],
      tags=['octetstring', 'extensible', 'fragmentation'])
m.add('NoteB', CharString('IA5String', 40000, 40254), [V(rtext(40000, LOWER, 34), 'eight bits of length (value 0)'),
                                                       V(rtext(40254, LOWER, 35), 'length field FE')],
      note='type B of X.691 11.9.3.3 NOTE 1', clauses=['11.9.3.3'], tags=['ia5string'])
m.add('NoteD', CharString('IA5String', 64000, 64000), [V(rtext(64000, LOWER, 36), 'no length determinant')],
      note='type D of X.691 11.9.3.3 NOTE 1', clauses=['11.9.3.3'], tags=['ia5string', 'fixed-size'])
m.add('BitsFixed65535', BitString(K64 - 1, K64 - 1), [V(rbits(K64 - 1, 37), 'no length determinant')],
      tags=['bitstring', 'fixed-size'])
m.add('BitsFixed65536', BitString(K64, K64), [V(rbits(K64, 38), 'C4, 64K bits, then 00')],
      tags=['bitstring', 'fixed-size', 'fragmentation'])
m.add('BitsMax70000', BitString(0, 70000), [V(rbits(20000, 39), 'fragmented: 1x16K + 3616'), V('101', 'one length octet')],
      tags=['bitstring', 'fragmentation'])
m.add('BoolsMax65535', SequenceOf(Boolean(), 0, K64 - 1), [V([bool(b & 1) for b in rnd(K16, 40)], '16-bit length')],
      tags=['sequence-of'])
m.add('BoolsFixed16384', SequenceOf(Boolean(), K16, K16), [V([bool(b & 1) for b in rnd(K16, 41)], 'no length determinant')],
      tags=['sequence-of', 'fixed-size'])
m.add('BoolsFixed65536', SequenceOf(Boolean(), K64, K64), [V([bool(b & 1) for b in rnd(K64, 42)], 'C4, 64K bits, then 00')],
      tags=['sequence-of', 'fixed-size', 'fragmentation'], clauses=['20.2', '20.5'])

m = module('FragmentationOpenType', '19-fragmentation', 'Fragmented open types',
           doc='''An open type of 16K octets or more is fragmented without regard to the structure of the value
           it carries (11.2.2 NOTE).''',
           clauses=['11.2.2', '11.9.3.8'], tags=FRAG + ['open-type', 'extensible'])
m.add('SeqExt', Sequence([F('a', Boolean())], ext=[OPT('blob', OctetString()), OPT('fixed', OctetString(K16, K16)),
                                                   OPT('odd', OctetString(20000, 20000))]),
      [V({'a': True, 'blob': rnd(K16, 51)},
         'the OCTET STRING is fragmented (16386 octets), and so is the open type that carries it: '
         'C1, 16384 octets, 02, 2 octets'),
       V({'a': True, 'fixed': rnd(K16, 52)}, 'open type of exactly 16384 octets: C1, the octets, 00'),
       V({'a': False, 'odd': rnd(20000, 53)}, 'open type of 20000 octets: C1, 16384 octets, 8E 20, 3616 octets'),
       V({'a': True, 'blob': rnd(16381, 54)}, 'OCTET STRING of 16381 octets: open type of 16383 octets, not fragmented')])
m.add('ChoiceExt', Choice([F('a', Null())], ext=[F('big', OctetString(K16 + 1, K16 + 1))]),
      [V({'big': rnd(K16 + 1, 55)}, 'open type of 16385 octets: C1, 16384 octets, 01, 1 octet')], tags=['choice'])
