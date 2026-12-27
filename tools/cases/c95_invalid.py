"""Encodings a decoder has to refuse, or may refuse.

Vectors tagged ``invalid`` cannot be decoded at all: data is missing or a field holds a value that
has no meaning for the type.  Vectors tagged ``lenient-accept`` decode to a value, but break a rule
of X.691 that leaves the encoder no choice (non-minimal lengths, padding that is not zero, data
after the value...); a strict decoder refuses them, many decoders accept them.
"""
from refuper.ir import *
from refuper.dsl import module, V
from refuper.encoder import Encoder

K16 = 16384


def H(bits):
    """Hex of a bit string written with spaces, padded with zero bits."""
    b = bits.replace(' ', '').replace('.', '')
    b += '0' * (-len(b) % 8)
    return '%0*X' % (len(b) // 4, int(b, 2)) if b else ''


AREA = '22-invalid'

# ------------------------------------------------------------------ truncated
m = module('InvalidTruncated', AREA, 'Truncated encodings',
           doc='The input ends before the value does.  A decoder must report an error, not read past the end.',
           clauses=['11.1'], tags=['negative', 'truncated'])
m.add('Byte', Integer(0, 255), [200])
m.reject('Byte', '', 'no octet at all')
m.add('Word', Integer(0, 65535), [4660])
m.reject('Word', '12', 'one octet for a 16-bit field')
m.add('Any', Integer(), [4660])
m.reject('Any', '02 12', 'length 2, one contents octet')
m.reject('Any', '04 12 34 56', 'length 4, three contents octets')
m.reject('Any', '81', 'first octet of a two-octet length and nothing else')
m.add('Octets', OctetString(), [b'\x01\x02\x03'])
m.reject('Octets', '05 01 02', 'length 5, two octets')
m.reject('Octets', '80', 'two-octet length cut after its first octet')
m.reject('Octets', '81 00' + '00' * 255, 'length 256, 255 octets')
m.reject('Octets', 'C1' + '55' * 100, 'a fragment of 16K octets announced, 100 octets present', tags=['fragmentation'])
m.reject('Octets', 'C1' + '55' * K16, 'the 16K fragment is complete but the final length determinant is missing',
         clauses=['11.9.3.8.3'], tags=['fragmentation', 'large'])
m.reject('Octets', 'C1' + '55' * K16 + '03 55 55', 'last fragment of 3 octets announced, 2 present',
         tags=['fragmentation', 'large'])
m.add('Text', CharString('IA5String'), ['abc'])
m.reject('Text', '03 C3 89', 'three characters of 7 bits need 21 bits, 16 present')
m.add('Bits', BitString(), ['101'])
m.reject('Bits', '09 FF', 'nine bits announced, eight present')
m.add('Pair', Sequence([F('a', Integer(0, 255)), F('b', Boolean())]), [{'a': 255, 'b': True}])
m.reject('Pair', 'FF', 'the ninth bit (component b) is missing')
m.add('Opt', Sequence([OPT('a', Integer(0, 255)), OPT('b', Integer(0, 255))]), [{'a': 1, 'b': 2}])
m.reject('Opt', H('11 00000001 000000'), 'both components announced, the second one is cut short')
m.add('List', SequenceOf(Integer(0, 255)), [[1, 2, 3]])
m.reject('List', '03 01 02', 'three components announced, two present')
m.add('Fixed', SequenceOf(Integer(0, 255), 4, 4), [[1, 2, 3, 4]])
m.reject('Fixed', '01 02 03', 'three of the four components')
m.add('Pick', Choice([F('a', Integer(0, 255)), F('b', OctetString(2, 2))]), [{'b': b'\x01\x02'}])
m.reject('Pick', H('1 00000001 0000000'), 'alternative b needs 16 bits, 15 present')
m.add('Ext', Sequence([F('a', Boolean())], ext=[OPT('b', Integer(0, 65535))]), [{'a': True, 'b': 4660}])
m.reject('Ext', H('1 1 0000000 1 00000010 00010010'), 'open type of 2 octets announced, 1 octet present',
         tags=['open-type', 'extensible'])
m.reject('Ext', H('1 1 0000000 1 00000001 00010010'),
         'the open type holds one octet but the INTEGER (0..65535) inside needs two',
         tags=['open-type', 'extensible'])
m.reject('Ext', H('1 1 0000000 1'), 'the open type of the extension addition is missing', tags=['extensible'])
m.add('Num', Real(), [1.5])
m.reject('Num', '03 80 FF', 'REAL contents of 3 octets announced, 2 present', tags=['real'])
m.add('Id', ObjectIdentifier(), ['1.2.840'])
m.reject('Id', '03 2A 86', 'three contents octets announced, two present', tags=['object-identifier'])

# ----------------------------------------------------------------- bad values
m = module('InvalidValues', AREA, 'Field values that do not exist in the type',
           doc='''Fields of n bits can carry bit patterns above the range of the type.  Each encoding
           here is complete, but holds an index, a size or a number that no value of the type has.''',
           tags=['negative', 'out-of-range'])
m.add('UpTo5', Integer(0, 5), [5], clauses=['11.5'])
m.reject('UpTo5', H('110'), 'three-bit field holding 6 for INTEGER (0..5)')
m.reject('UpTo5', H('111'), 'three-bit field holding 7 for INTEGER (0..5)')
m.add('From10To12', Integer(10, 12), [12])
m.reject('From10To12', H('11'), 'two-bit field holding 3: the value would be 13')
m.add('Wide', Integer(0, 1000), [1000])
m.reject('Wide', H('1111101001'), 'ten-bit field holding 1001')
m.reject('Wide', 'FFC0', 'ten-bit field holding 1023')
m.add('ExtRange', Integer(0, 5, ext=True), [5, 6])
m.reject('ExtRange', H('0 111'), 'extension bit 0, then 7 in the three-bit root field', tags=['extensible'])
m.add('Color', Enumerated(['red', 'green', 'blue']), ['blue'], clauses=['14.2'])
m.reject('Color', H('11'), 'enumeration index 3 of 3')
m.add('ExtColor', Enumerated(['red', 'green', 'blue'], ext=['black']), ['black'])
m.reject('ExtColor', H('0 11'), 'root enumeration index 3 of 3', tags=['extensible'])
m.add('Pick', Choice([F('a', Null()), F('b', Null()), F('c', Null())]), [{'c': None}], clauses=['23.6'])
m.reject('Pick', H('11'), 'choice index 3 of 3')
m.add('Five', Choice([F(n, Boolean()) for n in 'abcde'], ext=[]), [{'e': True}])
m.reject('Five', H('0 101 1'), 'choice index 5 of 5', tags=['extensible'])
m.reject('Five', H('0 111 1'), 'choice index 7 of 5', tags=['extensible'])
m.add('Sized', OctetString(1, 3), [b'\x01\x02\x03'], clauses=['11.9.4.1'])
m.reject('Sized', H('11') + '', 'length field 3: size 4 for SIZE (1..3), and no data', tags=['size'])
m.reject('Sized', H('11 00000001 00000010 00000011 00000100'), 'length field 3: size 4 for SIZE (1..3), with four octets',
         tags=['size'])
m.add('Max5', SequenceOf(Boolean(), 0, 5), [[True] * 5])
m.reject('Max5', H('110 111111'), 'six components for SIZE (0..5)', tags=['size'])
m.reject('Max5', H('111 1111111'), 'seven components for SIZE (0..5)', tags=['size'])
m.add('ExtSized', OctetString(1, 3, ext=True), [b'\x01', b'\x01\x02\x03\x04'])
m.reject('ExtSized', H('0 11 00000001 00000010 00000011 00000100'), 'root length field 3: size 4 for SIZE (1..3, ...)',
         tags=['size', 'extensible'])
m.add('Abc', CharString('IA5String', 1, 1, alphabet='ABC'), ['C'], clauses=['30.5.4'])
m.reject('Abc', H('11'), 'character index 3 in an alphabet of three characters', tags=['permitted-alphabet'])
m.add('Digits', CharString('NumericString'), ['0 9'])
m.reject('Digits', H('00000001 1011'), 'character index 11 in the NumericString alphabet of 11 characters',
         tags=['numericstring'])
m.reject('Digits', H('00000010 0001 1111'), 'character index 15', tags=['numericstring'])
m.add('Visible', CharString('VisibleString'), ['~'])
m.reject('Visible', H('00000001 0000111'), 'character 7 (BEL) is not a VisibleString character', tags=['visiblestring'])
m.reject('Visible', H('00000001 1111111'), 'character 127 (DEL) is not a VisibleString character', tags=['visiblestring'])
m.add('Printable', CharString('PrintableString'), ['a'])
m.reject('Printable', H('00000001 1000000'), 'character "@" is not a PrintableString character',
         tags=['printablestring'])
m.add('Universal', CharString('UniversalString'), ['a'])
m.reject('Universal', '01 00 11 00 00', 'character value 0x110000 is above the last Unicode code point',
         tags=['universalstring'])
m.reject('Universal', '01 FF FF FF FF', 'character value 0xFFFFFFFF', tags=['universalstring'])

m = module('InvalidLengths', AREA, 'Impossible length determinants and contents',
           tags=['negative', 'length-determinant'])
m.add('Any', Integer(), [0], clauses=['11.4', '13.2.6'])
m.reject('Any', '00', 'an INTEGER of zero octets')
m.add('Natural', Integer(0, None), [0])
m.reject('Natural', '00', 'a semi-constrained INTEGER of zero octets')
m.add('Octets', OctetString(), [b''], clauses=['11.9.3.8'])
m.reject('Octets', 'C0 00', 'fragment with multiplier 0', tags=['fragmentation'])
m.reject('Octets', 'C5' + 'AA' * (5 * K16) + '00', 'fragment with multiplier 5 (80K octets follow)',
         tags=['fragmentation', 'large'])
m.reject('Octets', 'FF', 'fragment with multiplier 63', tags=['fragmentation'])
m.add('Id', ObjectIdentifier(), ['1.2.3'], clauses=['24'])
m.reject('Id', '00', 'an OBJECT IDENTIFIER of zero octets', tags=['object-identifier'])
m.reject('Id', '02 2A 86', 'the last subidentifier is not terminated (high bit set in the last octet)',
         tags=['object-identifier'])
m.add('Rel', RelativeOid(), ['1.2'], clauses=['25'])
m.reject('Rel', '00', 'a RELATIVE-OID of zero octets', tags=['relative-oid'])
m.reject('Rel', '01 81', 'unterminated subidentifier', tags=['relative-oid'])
m.add('Ext', Sequence([F('a', Boolean())], ext=[OPT('b', Null()), OPT('c', Boolean())]), [{'a': True, 'b': None}],
      clauses=['11.2', '19.9'])
m.reject('Ext', H('1 1 0000001 10 00000000'), 'an open type of zero octets: even a NULL takes one octet',
         tags=['open-type', 'extensible'])
m.add('PickExt', Choice([F('a', Boolean())], ext=[F('b', Null())]), [{'b': None}], clauses=['11.2', '23.8'])
m.reject('PickExt', H('1 0000000 00000000'), 'extension alternative carried in an open type of zero octets',
         tags=['open-type', 'extensible'])
m.add('ExtInt', Integer(0, 7, ext=True), [8], clauses=['13.1', '13.2.4'], tags=['extensible'])
m.reject('ExtInt', H('1 00000000'), 'an extension value of zero octets', tags=['extensible'])
m.add('Utf8', CharString('UTF8String'), ['\u00e9'], clauses=['30.6'])
m.reject('Utf8', '02 C3 28', 'invalid UTF-8: a lead octet followed by an ASCII character', tags=['utf8string'])
m.reject('Utf8', '01 FF', 'invalid UTF-8: octet FF', tags=['utf8string'])
m.reject('Utf8', '01 C3', 'invalid UTF-8: the two-octet character is cut', tags=['utf8string'])
m.reject('Utf8', '02 C0 80', 'invalid UTF-8: overlong encoding of U+0000', tags=['utf8string'])
m.reject('Utf8', '03 ED A0 80', 'invalid UTF-8: a surrogate code point (U+D800)', tags=['utf8string'])
m.reject('Utf8', '04 F4 90 80 80', 'invalid UTF-8: beyond U+10FFFF', tags=['utf8string'])
m.add('Num', Real(), [1.0], clauses=['15'])
m.reject('Num', '01 44', 'REAL special value 0x44 is reserved', tags=['real'])
m.reject('Num', '01 80', 'binary REAL with nothing after the first octet', tags=['real'])
m.reject('Num', '02 80 00', 'binary REAL with an exponent but no mantissa', tags=['real'])
m.reject('Num', '03 83 00 01', 'binary REAL: exponent length octet 0', tags=['real'])
m.reject('Num', '03 B0 00 01', 'binary REAL with the reserved base (bits 6-5 = 11)', tags=['real'])
m.reject('Num', '04 03 31 2E 78', 'decimal REAL whose text is not a number ("1.x")', tags=['real'])

# ------------------------------------------------------------ strict / lenient
m = module('InvalidNonMinimal', AREA, 'Decodable encodings that break an encoding rule',
           doc='''These encodings decode to a value, but no conforming encoder produces them, because
           X.691 fixes the form to use.  A strict decoder refuses them; accepting them is the common
           behaviour.  They matter where a single encoding per value is relied upon (signatures,
           comparisons of encodings).''',
           tags=['negative', 'strictness'])
m.add('Flag', Boolean(), [True], clauses=['11.1'])
m.reject('Flag', '81', 'padding bits that are not zero', tags=['padding'])
m.reject('Flag', 'FF', 'padding bits all ones', tags=['padding'])
m.reject('Flag', '80 00', 'an extra octet after the value', tags=['trailing-data'])
m.reject('Flag', '80 12 34', 'two extra octets after the value', tags=['trailing-data'])
m.add('Byte', Integer(0, 255), [7])
m.reject('Byte', '07 07', 'an extra octet after the value', tags=['trailing-data'])
m.add('Any', Integer(), [1, -1, 128], clauses=['11.4.6', '13.2.6'])
m.reject('Any', '02 00 01', "1 in two octets: 2's complement must be minimal", tags=['non-minimal'])
m.reject('Any', '02 FF FF', '-1 in two octets', tags=['non-minimal'])
m.reject('Any', '03 00 00 80', '128 in three octets', tags=['non-minimal'])
m.reject('Any', '80 01 05', 'length 1 in the two-octet form', clauses=['11.9.3.6'], tags=['non-minimal', 'length-determinant'])
m.add('Natural', Integer(0, None), [5, 256], clauses=['11.3.6', '13.2.6'])
m.reject('Natural', '02 00 05', '5 in two octets', tags=['non-minimal'])
m.reject('Natural', '03 00 01 00', '256 in three octets', tags=['non-minimal'])
m.add('Octets', OctetString(), [b'\x01\x02'], clauses=['11.9.3.6', '11.9.3.7'])
m.reject('Octets', '80 02 01 02', 'length 2 in the two-octet form', tags=['non-minimal', 'length-determinant'])
m.reject('Octets', '80 00', 'length 0 in the two-octet form', tags=['non-minimal', 'length-determinant'])
m.reject('Octets', 'C1' + '11' * K16 + 'C1' + '22' * K16 + '00',
         'two fragments of 16K where one fragment of 32K is required', clauses=['11.9.3.8.1'],
         tags=['non-minimal', 'fragmentation', 'large'])
m.add('ExtInt', Integer(0, 7, ext=True), [5, 8], clauses=['13.1'])
m.reject('ExtInt', H('1 00000001 00000101'), 'extension bit set for 5, which is in the extension root',
         tags=['extensible'])
m.add('ExtSized', OctetString(1, 2, ext=True), [b'\x01', b'\x01\x02\x03'], clauses=['17.6'])
m.reject('ExtSized', H('1 00000001 00000001'), 'extension bit set for a size that is in the extension root',
         tags=['extensible', 'size'])
m.add('ExtColor', Enumerated(['red'], ext=['green', 'blue']), ['blue'], clauses=['11.6', '14.3'])
m.reject('ExtColor', H('1 1 00000001 00000001'),
         'index 1 of the additions as a semi-constrained number instead of the six-bit form',
         tags=['extensible', 'normally-small'])
m.add('ExtPick', Choice([F('a', Boolean())], ext=[F('b', Boolean())]), [{'b': True}], clauses=['11.6', '23.8'])
m.reject('ExtPick', H('1 1 00000001 00000000 00000001 10000000'),
         'index 0 of the extension alternatives in the long form of a normally small number',
         tags=['extensible', 'normally-small'])
m.reject('ExtPick', H('1 0000000 00000010 10000000 00000000'), 'open type of two octets where one is enough',
         clauses=['11.2'], tags=['extensible', 'open-type'])
m.reject('ExtPick', H('1 0000000 00000001 10000001'), 'padding inside the open type is not zero',
         clauses=['11.2'], tags=['extensible', 'open-type', 'padding'])
m.add('ExtSeq', Sequence([F('a', Boolean())], ext=[OPT('b', Boolean())]), [{'a': True}, {'a': True, 'b': True}],
      clauses=['19.1', '19.7'])
m.reject('ExtSeq', H('1 1 0000000 0'), 'extension bit set although no extension addition is present',
         tags=['extensible'])
m.add('Id', ObjectIdentifier(), ['1.2.1'], clauses=['24'])
m.reject('Id', '03 2A 80 01', 'subidentifier with a leading 0x80 octet (X.690 8.19.2)',
         tags=['object-identifier', 'non-minimal'])
m.add('Num', Real(), [1.0, 2.0], clauses=['15.3'])
m.reject('Num', '03 80 00 02', 'REAL 2 with an even mantissa (2 x 2^0 instead of 1 x 2^1)', tags=['real'])
m.reject('Num', '03 90 00 01', 'REAL 1 in base 8', tags=['real'])
m.reject('Num', '03 A0 00 01', 'REAL 1 in base 16', tags=['real'])
m.reject('Num', '03 84 00 01', 'REAL 1 with a scaling factor', tags=['real'])
m.reject('Num', '04 81 00 00 01', 'REAL 1 with a two-octet exponent', tags=['real'])
m.reject('Num', '02 01 31', 'REAL 1 in the ISO 6093 NR1 form "1"', tags=['real'])
m.reject('Num', '04 02 31 2E 30', 'REAL 1 in the ISO 6093 NR2 form "1.0"', tags=['real'])
m.reject('Num', '06 03 31 30 2E 45 2D 31', 'REAL 1 in NR3 with a mantissa ending in zero ("10.E-1")', tags=['real'])
