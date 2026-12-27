"""Restricted character strings (clause 30)."""
from refuper.ir import *
from refuper.dsl import module, V

ASCII_PRINT = ''.join(chr(c) for c in range(32, 127))
PRINTABLE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 '()+,-./:=?"

# ----------------------------------------------------------- known-multiplier
m = module('IA5StringBasic', '07-charstring-known', 'IA5String',
           doc='128 characters: seven bits per character, the character value used directly (30.5).',
           clauses=['30.5.2', '30.5.4', '30.5.7'], tags=['charstring', 'ia5string'])
m.add('Text', CharString('IA5String'),
      ['', 'A', 'hello', 'Hello, World!', ASCII_PRINT, 'x' * 127, V('y' * 128, 'two-octet length determinant'),
       'z' * 1000])
m.add('Fixed1', CharString('IA5String', 1, 1), ['A', '~', ' '], clauses=['30.5.6'])
m.add('Fixed2', CharString('IA5String', 2, 2), ['AB', 'zz'], clauses=['30.5.6'])
m.add('Fixed3', CharString('IA5String', 3, 3), ['ABC', '   '], clauses=['30.5.6'])
m.add('Fixed8', CharString('IA5String', 8, 8), ['ABCDEFGH', '12345678'], clauses=['30.5.6'])
m.add('Max7', CharString('IA5String', 0, 7), ['', 'A', 'ABCDEFG'])
m.add('From1To8', CharString('IA5String', 1, 8), ['A', 'ABCD', 'ABCDEFGH'])
m.add('From3To6', CharString('IA5String', 3, 6), ['abc', 'abcd', 'abcdef'],
      note='X.691 11.9.3.3 NOTE 1 type A: two bits of length')
m.add('Max255', CharString('IA5String', 0, 255), ['', 'x' * 255])
m.add('Max32000', CharString('IA5String', 0, 32000), ['', 'abc', 'q' * 300],
      note='X.691 11.9.3.3 NOTE 1 type C: 15 bits of length in the UNALIGNED variant')
m.add('SemiFrom2', CharString('IA5String', 2, None), ['ab', 'abc', 'x' * 130])
m.encode_reject('Fixed3', 'AB', 'two characters for SIZE (3)')
m.encode_reject('From3To6', 'abcdefg', 'seven characters for SIZE (3..6)')
m.encode_reject('Text', 'caf\u00e9', 'character outside IA5', tags=['alphabet'])

m = module('IA5StringControl', '07-charstring-known', 'IA5String with control characters',
           doc='IA5String includes NUL, the C0 control characters and DEL.',
           clauses=['30.5.3'], tags=['charstring', 'ia5string', 'control-characters'])
m.add('Text', CharString('IA5String'),
      ['\x00', 'a\x00b', '\t\r\n', 'line1\nline2', '\x7f', ''.join(chr(c) for c in range(0, 32)), '\x1b[0m'])

m = module('VisibleStringBasic', '07-charstring-known', 'VisibleString / ISO646String',
           doc='''95 characters (32..126): seven bits per character; 126 fits in seven bits so the
           character value is used directly (30.5.4 a).''',
           clauses=['30.5.2', '30.5.4'], tags=['charstring', 'visiblestring'])
m.add('Text', CharString('VisibleString'), ['', 'A', 'Director', ASCII_PRINT, ' ', '~', 'x' * 128])
m.add('Iso646', CharString('ISO646String'), ['', 'ISO 646', '~~~'])
m.add('Fixed4', CharString('VisibleString', 4, 4), ['John', '1971'])
m.add('From1To64', CharString('VisibleString', 1, 64), ['a', 'Smith', 'x' * 64])
m.add('Max15Ext', CharString('VisibleString', 0, 15, ext=True), ['', 'abc', 'x' * 15, 'x' * 16, 'y' * 200],
      clauses=['30.4'], tags=['extensible'])
m.encode_reject('Text', 'tab\there', 'control character outside VisibleString', tags=['alphabet'])

m = module('PrintableStringBasic', '07-charstring-known', 'PrintableString',
           doc='''74 characters: seven bits per character; the largest value ("z" = 122) fits in seven
           bits so the ISO 646 value is used directly, not an index into the 74 characters (30.5.4 a).''',
           clauses=['30.5.2', '30.5.4'], tags=['charstring', 'printablestring'])
m.add('Text', CharString('PrintableString'),
      ['', 'A', 'Test User 1', PRINTABLE, "'()+,-./:=?", 'z', ' ', 'x' * 128])
m.add('Fixed5', CharString('PrintableString', 5, 5), ['Hello', 'A-1/2'])
m.add('Max20', CharString('PrintableString', 0, 20), ['', 'Paris', 'x' * 20])
m.add('From1To10Ext', CharString('PrintableString', 1, 10, ext=True), ['a', 'abcdefghij', '', 'abcdefghijk'],
      clauses=['30.4'], tags=['extensible'])
m.encode_reject('Text', 'a@b', '"@" is not a PrintableString character', tags=['alphabet'])
m.encode_reject('Text', 'a_b', '"_" is not a PrintableString character', tags=['alphabet'])

m = module('NumericStringBasic', '07-charstring-known', 'NumericString',
           doc='''11 characters (space and digits): four bits per character.  "9" (57) does not fit in
           four bits, so characters are re-indexed: space = 0, "0" = 1 ... "9" = 10 (30.5.4 b and NOTE).''',
           clauses=['30.5.2', '30.5.4'], tags=['charstring', 'numericstring'])
m.add('Digits', CharString('NumericString'),
      ['', ' ', '0', '9', '0123456789', '12 34', ' 0', '31415926535', '7' * 127, '8' * 128])
m.add('Fixed1', CharString('NumericString', 1, 1), ['0', '9', ' '])
m.add('Fixed4', CharString('NumericString', 4, 4), ['2024', '0000', '9999', '    '])
m.add('Fixed8', CharString('NumericString', 8, 8), ['19710917', '20231225'])
m.add('From1To15', CharString('NumericString', 1, 15), ['1', '0123456789', '123456789012345'])
m.add('Max3Ext', CharString('NumericString', 0, 3, ext=True), ['', '123', '1234', '12345678901234567890'],
      clauses=['30.4'], tags=['extensible'])
m.encode_reject('Digits', '12a', 'letter in a NumericString', tags=['alphabet'])
m.encode_reject('Digits', '1.5', 'full stop in a NumericString', tags=['alphabet'])

m = module('BMPStringBasic', '07-charstring-known', 'BMPString',
           doc='65536 characters: 16 bits per character.',
           clauses=['30.5.2', '30.5.3'], tags=['charstring', 'bmpstring'])
m.add('Text', CharString('BMPString'),
      ['', 'A', 'hello', V('caf\u00e9', 'Latin-1 character'), V('\u03a9\u03bc\u03ad\u03b3\u03b1', 'Greek'),
       V('\u4e2d\u6587', 'CJK'), V('\uffff', 'last BMP character', tags=['noncharacter']),
       V('\u20ac100', 'euro sign'), 'x' * 128], tags=['non-ascii'])
m.add('Fixed2', CharString('BMPString', 2, 2), ['AB', '\u00e9\u00e8'], tags=['non-ascii'])
m.add('Max10', CharString('BMPString', 0, 10), ['', 'abc', '\u0416' * 10], tags=['non-ascii'])
m.add('From1To4Ext', CharString('BMPString', 1, 4, ext=True), ['a', 'abcd', '', 'abcde'], tags=['extensible'])
m.add('Ascii', CharString('BMPString'), ['', 'plain ASCII text', '0123456789'],
      note='ASCII-only values for implementations with partial Unicode support')
m.add('ByteOrderMark', CharString('BMPString'),
      [V('\ufeffA', 'U+FEFF at the start is a character of the value, not a byte order mark to drop'), 'A\ufeff'],
      tags=['non-ascii', 'byte-order-mark'])

m = module('UniversalStringBasic', '07-charstring-known', 'UniversalString',
           doc='2^32 characters: 32 bits per character.',
           clauses=['30.5.2', '30.5.3'], tags=['charstring', 'universalstring'])
m.add('Text', CharString('UniversalString'),
      ['', 'A', 'hello', V('caf\u00e9', 'Latin-1 character'), V('\u4e2d\u6587', 'CJK'),
       V('\U0001F600', 'character outside the BMP (U+1F600)', tags=['astral']),
       V('a\U0001F600b\U00010348', tags=['astral']), V('\U0010FFFF', 'last Unicode code point', tags=['astral', 'noncharacter'])],
      tags=['non-ascii'])
m.add('Fixed1', CharString('UniversalString', 1, 1), ['A', V('\U0001F600', tags=['astral', 'non-ascii'])])
m.add('Max5', CharString('UniversalString', 0, 5), ['', 'abcde'])
m.add('Ascii', CharString('UniversalString'), ['', 'plain ASCII text'],
      note='ASCII-only values for implementations with partial Unicode support')
m.add('ByteOrderMark', CharString('UniversalString'),
      [V('\ufeffA', 'U+FEFF at the start is a character of the value, not a byte order mark to drop'), 'A\ufeff'],
      tags=['non-ascii', 'byte-order-mark'])

# -------------------------------------------------------- permitted alphabets
m = module('PermittedAlphabet', '07-charstring-known', 'Permitted-alphabet constraints on IA5String',
           doc='''N characters need b = ceil(log2 N) bits each.  When the largest character value does
           not fit in b bits the characters are re-indexed 0..N-1 in canonical order (30.5.4 b).''',
           clauses=['30.5.1', '30.5.2', '30.5.4', '10.3.11'], tags=['charstring', 'ia5string', 'permitted-alphabet'])
m.add('OneChar', CharString('IA5String', alphabet='A'), [V('', 'length only'), V('A', 'zero bits per character'),
                                                         'AAAAA', 'A' * 200],
      note='a single permitted character: zero bits per character, only the length is encoded',
      tags=['zero-bits'])
m.add('TwoChars', CharString('IA5String', alphabet='AB'), ['', 'A', 'B', 'ABBA', 'B' * 9])
m.add('ThreeChars', CharString('IA5String', alphabet='ABC'), ['', 'CAB', 'ABCABCABC'])
m.add('FourChars', CharString('IA5String', alphabet='ACGT'), ['', 'GATTACA', 'ACGT'])
m.add('FiveChars', CharString('IA5String', alphabet='AEIOU'), ['', 'AEIOU', 'UOIEA'])
m.add('Digits', CharString('IA5String', alphabet='0123456789'), ['', '0', '9', '0123456789', '31337'])
m.add('Hex', CharString('IA5String', alphabet='0123456789ABCDEF'), ['', 'DEADBEEF', '0F'],
      note='16 characters, four bits; "F" (70) does not fit so the characters are re-indexed')
m.add('Hex17', CharString('IA5String', alphabet='0123456789ABCDEFx'), ['', '0xFF', 'x'],
      note='17 characters: five bits')
m.add('Upper', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ['', 'A', 'Z', 'HELLO', 'QUICKBROWNFOX'])
m.add('UpperLower', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'),
      ['', 'Az', 'HelloWorld'], note='52 characters: six bits')
m.add('Alnum62', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'),
      ['', '0', 'z', 'Abc123'], note='62 characters: six bits')
m.add('Alnum63', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-'),
      ['', '-', 'a-b-c'], note='63 characters: six bits')
m.add('Alnum64', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'),
      ['', '_', 'a_b-c'], note='64 characters: six bits, still re-indexed because "z" (122) > 63')
m.add('Alnum65', CharString('IA5String', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.'),
      ['', '.', 'a_b-c.d'],
      note='65 characters: seven bits; now every value fits, so the IA5 value is used directly (30.5.4 a)')
m.add('Printable95', CharString('IA5String', alphabet=ASCII_PRINT), ['', ' ', '~', 'Hello, World!'],
      note='95 characters: seven bits, values used directly')
m.add('Space2Question', CharString('IA5String', alphabet=''.join(chr(c) for c in range(32, 64))),
      ['', ' ', '?', '1+2=3'], note='32 characters (32..63): five bits, re-indexed since 63 > 31')
m.add('Scattered', CharString('IA5String', alphabet='az09 .'), ['', 'a z', '0.9', 'az09 .'],
      note='canonical order is by character value: space, ".", "0", "9", "a", "z"')
m.encode_reject('Upper', 'Hello', 'lower-case letters are not in the permitted alphabet', tags=['alphabet'])
m.encode_reject('Digits', '12 3', 'space is not in the permitted alphabet', tags=['alphabet'])

m = module('PermittedAlphabetSized', '07-charstring-known', 'Permitted alphabet combined with a size constraint',
           clauses=['30.5.2', '30.5.4', '30.5.6', '30.5.7', '30.4'],
           tags=['charstring', 'permitted-alphabet', 'size'])
m.add('Digits8', CharString('IA5String', 8, 8, alphabet='0123456789'), ['19710917', '00000000', '99999999'])
m.add('Dna1To20', CharString('IA5String', 1, 20, alphabet='ACGT'), ['A', 'GATTACA', 'ACGTACGTACGTACGTACGT'])
m.add('Name', CharString('VisibleString', 1, 64, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-.',
                         asn1='VisibleString (FROM ("a".."z" | "A".."Z" | "-.") ^ SIZE (1..64))'),
      ['J', 'John', 'Smith-Jones', 'x' * 64], note='the NameString of X.691 A.2')
m.add('Bit1Fixed16', CharString('IA5String', 16, 16, alphabet='01'), ['0101010101010101', '1111111100000000'])
m.add('OneCharFixed', CharString('IA5String', 5, 5, alphabet='X'), [V('XXXXX', 'no length and no character bits -> 00')],
      tags=['zero-bits'])
m.add('UpperExt', CharString('IA5String', 1, 4, ext=True, alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
      ['A', 'ABCD', V('ABCDE', 'size outside the root: general length, same 5-bit alphabet'), V('', 'size 0')],
      tags=['extensible'])
m.add('DigitsSemi', CharString('IA5String', 1, None, alphabet='0123456789'), ['7', '1234567890', '5' * 130])

m = module('PermittedAlphabetOtherTypes', '07-charstring-known',
           'Permitted-alphabet constraints on NumericString, PrintableString, VisibleString, BMPString, UniversalString',
           clauses=['30.5.2', '30.5.4'], tags=['charstring', 'permitted-alphabet'])
m.add('NumDigits', CharString('NumericString', alphabet='0123456789'), ['', '0', '9', '0123456789'],
      note='ten characters, four bits, re-indexed: "0" = 0 (not 1 as in the unconstrained type)',
      tags=['numericstring'])
m.add('NumBinary', CharString('NumericString', alphabet='01'), ['', '0', '1', '0110'], tags=['numericstring'])
m.add('NumSpaceOnly', CharString('NumericString', alphabet=' '), ['', ' ', '   '], tags=['numericstring', 'zero-bits'])
m.add('NumOctal', CharString('NumericString', 1, 8, alphabet='01234567'), ['0', '755', '01234567'],
      tags=['numericstring'])
m.add('PrintUpper', CharString('PrintableString', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ['', 'ABC', 'XYZ'],
      tags=['printablestring'])
m.add('PrintPunct', CharString('PrintableString', alphabet="'()+,-./:=?"), ['', '(+)', "'-'"],
      tags=['printablestring'], note='eleven characters: four bits')
m.add('VisLower', CharString('VisibleString', alphabet='abcdefghijklmnopqrstuvwxyz'), ['', 'abc', 'xyz'],
      tags=['visiblestring'])
m.add('VisYesNo', CharString('VisibleString', 1, 1, alphabet='NY'), ['N', 'Y'], tags=['visiblestring'])
m.add('BmpUpper', CharString('BMPString', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ['', 'ABC', 'XYZ'],
      tags=['bmpstring'], note='26 characters: five bits instead of 16')
m.add('BmpDigits', CharString('BMPString', 0, 10, alphabet='0123456789'), ['', '2024', '0123456789'],
      tags=['bmpstring'])
m.add('BmpGreek', CharString('BMPString', alphabet=''.join(chr(c) for c in range(0x3B1, 0x3CA))),
      ['', '\u03b1\u03b2\u03b3', '\u03c9'], tags=['bmpstring', 'non-ascii'],
      note='25 Greek letters U+03B1..U+03C9: five bits, re-indexed')
m.add('UniUpper', CharString('UniversalString', alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ['', 'ABC', 'XYZ'],
      tags=['universalstring'], note='26 characters: five bits instead of 32')
m.add('UniBinary', CharString('UniversalString', 4, 4, alphabet='01'), ['0000', '1010'], tags=['universalstring'])
