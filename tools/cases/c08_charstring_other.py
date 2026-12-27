"""Character strings that are not known-multiplier (30.6) and the useful types (10.6.5)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('UTF8StringBasic', '08-charstring-other', 'UTF8String',
           doc='''Not a known-multiplier type: the UTF-8 octets are preceded by a general length
           determinant counting octets (30.6).''',
           clauses=['30.6'], tags=['charstring', 'utf8string'])
m.add('Text', CharString('UTF8String'),
      ['', 'A', 'hello', V('caf\u00e9', 'two-octet sequence', tags=['non-ascii']),
       V('\u20ac', 'three-octet sequence', tags=['non-ascii']),
       V('\U0001F600', 'four-octet sequence', tags=['non-ascii', 'astral']),
       V('\u4e2d\u6587\u5b57\u7b26', tags=['non-ascii']), V('na\u00efve \u2603 \U0001F680', tags=['non-ascii', 'astral']),
       'x' * 127, V('x' * 128, 'two-octet length determinant'),
       V('\u00e9' * 64, '64 characters but 128 octets: the length counts octets', tags=['non-ascii']),
       'line1\nline2\ttab', V('nul\x00inside', tags=['control-characters'])])
m.add('InSequence', Sequence([F('flag', Boolean()), F('text', CharString('UTF8String')), F('n', Integer(0, 7))]),
      [{'flag': True, 'text': 'abc', 'n': 5}, {'flag': False, 'text': '', 'n': 0},
       V({'flag': True, 'text': '\u00fc', 'n': 7}, tags=['non-ascii'])])

for text, note in [('\ufeffA', 'U+FEFF at the start is a character of the value, not a byte order mark to drop'),
                   ('\ufeff', 'U+FEFF alone'), ('A\ufeffB', 'U+FEFF inside the text')]:
    m.vec('Text', text, note, tags=['non-ascii', 'byte-order-mark'])

m = module('UTF8StringConstrained', '08-charstring-other', 'UTF8String with (PER-invisible) constraints',
           doc='''Constraints on character strings that are not known-multiplier types are not PER-visible
           (10.3.7, 30.6): no constrained length, no extension bit, no compact alphabet.''',
           clauses=['10.3.7', '30.6'], tags=['charstring', 'utf8string', 'per-invisible'])
m.add('Sized', CharString('UTF8String', asn1='UTF8String (SIZE (1..5))'), ['a', 'abc', 'abcde'])
m.add('Fixed', CharString('UTF8String', asn1='UTF8String (SIZE (3))'), ['abc', V('\u00e9\u00e8\u00ea', tags=['non-ascii'])])
m.add('SizedExt', CharString('UTF8String', asn1='UTF8String (SIZE (1..5, ...))'), ['a', 'abcde', 'abcdefgh'],
      note='extension marker on a non known-multiplier string: no extension bit (30.4 NOTE 1)')
m.add('Alphabet', CharString('UTF8String', asn1='UTF8String (FROM ("A".."Z"))'), ['', 'ABC'])
m.add('Both', CharString('UTF8String', asn1='UTF8String (FROM ("0".."9")) (SIZE (4))'), ['2024'])

m = module('LegacyStrings', '08-charstring-other',
           'TeletexString, VideotexString, GraphicString, GeneralString, ObjectDescriptor',
           doc='''None of these is a known-multiplier type: octets with a general length determinant (30.6).
           Only values made of ISO 646 graphic characters are used, so that the octets are unambiguous.''',
           clauses=['30.6', '10.6.5'], tags=['charstring', 'legacy-string'])
for kind in ['TeletexString', 'T61String', 'VideotexString', 'GraphicString', 'GeneralString', 'ObjectDescriptor']:
    m.add(kind.replace('String', 'Str').replace('ObjectDescriptor', 'ObjectDesc'), CharString(kind), ['', 'A', 'Hello World', 'x' * 128], tags=[kind.lower()])
m.add('GeneralSized', CharString('GeneralString', asn1='GeneralString (SIZE (1..10))'), ['a', 'abcdefghij'],
      tags=['per-invisible', 'generalstring'], clauses=['10.3.7'])
m.add('GraphicSized', CharString('GraphicString', asn1='GraphicString (SIZE (4))'), ['abcd'],
      tags=['per-invisible', 'graphicstring'], clauses=['10.3.7'])
m.add('TeletexSizedExt', CharString('TeletexString', asn1='TeletexString (SIZE (1..10, ...))'), ['a', 'x' * 20],
      tags=['per-invisible', 'teletexstring'], clauses=['10.3.7'])

m = module('UsefulTimeTypes', '17-useful-types', 'UTCTime and GeneralizedTime',
           doc='''Encoded as the VisibleString they are defined as (10.6.5): seven bits per character with
           a general length determinant counting characters.  Only the forms allowed by X.690 11.7
           and 11.8 (UTC, "Z", seconds present, no trailing zeros in fractions) are used.''',
           clauses=['10.6.5'], tags=['useful-types'])
m.add('Utc', CharString('UTCTime'), ['991231235959Z', '000101000000Z', '850106210627Z', '240229120000Z'],
      tags=['utctime'])
m.add('Gen', CharString('GeneralizedTime'),
      ['19851106210627Z', '20231225120000Z', '19851106210627.3Z', '20000229000000.123Z', '99991231235959Z'],
      tags=['generalizedtime'])
m.add('InSequence', Sequence([F('created', CharString('UTCTime')), F('expires', CharString('GeneralizedTime')),
                              F('valid', Boolean())]),
      [{'created': '230101000000Z', 'expires': '20330101000000Z', 'valid': True}],
      tags=['utctime', 'generalizedtime'])
m.add('UtcSized', CharString('UTCTime', asn1='UTCTime (SIZE (13))'), ['991231235959Z'],
      note='constraints on the useful types are not PER-visible (10.3.16)', clauses=['10.3.16'],
      tags=['utctime', 'per-invisible'])
