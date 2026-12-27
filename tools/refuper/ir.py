"""Type model (IR) used to author test cases.

Every case is written once in this model. From it we derive, independently of
any third-party ASN.1 tool:

  * the ASN.1 module text (asn1text.py),
  * the reference UPER encoding and its bit-level breakdown (encoder.py),
  * the JSON / ASN.1 value-notation rendering of each value (values.py).

The attributes of a type always describe the *effective* PER-visible model
(X.691 10.3).  When the ASN.1 text that leads to that model is not the obvious
one (serial constraints, set arithmetic, non PER-visible constraints, type
references ...), the text is given verbatim through ``asn1=``.

Python representation of values
-------------------------------
BOOLEAN            bool
INTEGER            int
NULL               None
ENUMERATED         str (identifier)
BIT STRING         str made of '0' and '1'
OCTET STRING       bytes
character strings  str
OBJECT IDENTIFIER  str "1.2.840"  (RELATIVE-OID alike)
REAL               float | 'INF' | '-INF' | 'NaN' | '-0' | ('b10', mantissa, exponent)
                   | ('b2', mantissa, exponent)
SEQUENCE / SET     dict (absent OPTIONAL components omitted)
CHOICE             dict with exactly one key
SEQUENCE/SET OF    list
open type          bytes (the complete encoding carried in the open type)
"""

NODEFAULT = object()


class Type:
    kind = None
    asn1 = None
    #: explicit note about how the effective constraint was derived
    def clone(self, **kw):
        import copy
        c = copy.copy(self)
        for k, v in kw.items():
            setattr(c, k, v)
        return c


class Boolean(Type):
    kind = 'BOOLEAN'

    def __init__(self, asn1=None):
        self.asn1 = asn1


class Null(Type):
    kind = 'NULL'

    def __init__(self, asn1=None):
        self.asn1 = asn1


class Integer(Type):
    """lb/ub are the bounds of the extension root (None = unbounded)."""
    kind = 'INTEGER'

    def __init__(self, lb=None, ub=None, ext=False, named=None, asn1=None):
        self.lb, self.ub, self.ext = lb, ub, ext
        self.named = named or []
        self.asn1 = asn1


class Enumerated(Type):
    """root / ext: list of identifiers or (identifier, number)."""
    kind = 'ENUMERATED'

    def __init__(self, root, ext=None, asn1=None):
        self.root = [r if isinstance(r, tuple) else (r, None) for r in root]
        self.ext = None if ext is None else [r if isinstance(r, tuple) else (r, None) for r in ext]
        self.asn1 = asn1

    def root_values(self):
        used = {n for _, n in self.root if n is not None}
        out, nxt = [], 0
        for name, n in self.root:
            if n is None:
                while nxt in used:
                    nxt += 1
                n = nxt
                used.add(n)
            out.append((name, n))
        return out

    def root_sorted(self):
        """Identifiers of the root in enumeration-index order (X.691 14.1)."""
        return [n for n, _ in sorted(self.root_values(), key=lambda x: x[1])]

    def ext_names(self):
        return [] if self.ext is None else [n for n, _ in self.ext]


class Real(Type):
    kind = 'REAL'

    def __init__(self, asn1=None):
        self.asn1 = asn1


class BitString(Type):
    kind = 'BIT STRING'

    def __init__(self, lb=0, ub=None, ext=False, named=None, asn1=None):
        self.lb, self.ub, self.ext = lb, ub, ext
        self.named = named or []
        self.asn1 = asn1


class OctetString(Type):
    kind = 'OCTET STRING'

    def __init__(self, lb=0, ub=None, ext=False, asn1=None):
        self.lb, self.ub, self.ext = lb, ub, ext
        self.asn1 = asn1


KNOWN_MULTIPLIER = ('NumericString', 'PrintableString', 'VisibleString', 'ISO646String',
                    'IA5String', 'BMPString', 'UniversalString', 'UTCTime', 'GeneralizedTime')
OTHER_STRINGS = ('UTF8String', 'TeletexString', 'T61String', 'VideotexString',
                 'GraphicString', 'GeneralString', 'ObjectDescriptor')


class CharString(Type):
    """alphabet: effective permitted alphabet (str) or None for the whole type."""

    def __init__(self, kind, lb=0, ub=None, ext=False, alphabet=None, asn1=None):
        assert kind in KNOWN_MULTIPLIER or kind in OTHER_STRINGS, kind
        self.kind = kind
        self.lb, self.ub, self.ext = lb, ub, ext
        self.alphabet = None if alphabet is None else ''.join(sorted(set(alphabet)))
        self.asn1 = asn1

    @property
    def known_multiplier(self):
        return self.kind in KNOWN_MULTIPLIER


class ObjectIdentifier(Type):
    kind = 'OBJECT IDENTIFIER'

    def __init__(self, asn1=None):
        self.asn1 = asn1


class RelativeOid(Type):
    kind = 'RELATIVE-OID'

    def __init__(self, asn1=None):
        self.asn1 = asn1


class Field:
    """A component of SEQUENCE/SET or an alternative of CHOICE."""

    def __init__(self, name, type, optional=False, default=NODEFAULT, tag=None):
        self.name, self.type, self.optional, self.default, self.tag = name, type, optional, default, tag

    @property
    def has_default(self):
        return self.default is not NODEFAULT


def F(name, type, optional=False, default=NODEFAULT, tag=None):
    return Field(name, type, optional, default, tag)


def OPT(name, type, tag=None):
    return Field(name, type, optional=True, tag=tag)


def DEF(name, type, default, tag=None):
    return Field(name, type, default=default, tag=tag)


class Group:
    """Extension addition group  [[ ... ]]  (optionally with a version number)."""

    def __init__(self, fields, version=None):
        self.fields, self.version = fields, version


class Sequence(Type):
    """root: components before the extension marker; ext: None (not extensible)
    or a list of Field/Group; root2: root components after the second marker."""
    kind = 'SEQUENCE'

    def __init__(self, root, ext=None, root2=None, asn1=None):
        self.root, self.ext, self.root2 = root, ext, root2 or []
        self.asn1 = asn1

    def all_fields(self):
        out = list(self.root) + list(self.root2)
        for a in self.ext or []:
            out.extend(a.fields if isinstance(a, Group) else [a])
        return out


class Set(Sequence):
    kind = 'SET'


class Choice(Type):
    """ext: None or a list of Field/Group (groups have no effect on encoding)."""
    kind = 'CHOICE'

    def __init__(self, root, ext=None, asn1=None):
        self.root, self.ext = root, ext
        self.asn1 = asn1

    def ext_fields(self):
        out = []
        for a in self.ext or []:
            out.extend(a.fields if isinstance(a, Group) else [a])
        return out


class SequenceOf(Type):
    kind = 'SEQUENCE OF'

    def __init__(self, elem, lb=0, ub=None, ext=False, asn1=None):
        self.elem, self.lb, self.ub, self.ext = elem, lb, ub, ext
        self.asn1 = asn1


class SetOf(SequenceOf):
    kind = 'SET OF'


class OpenType(Type):
    """An open type field; the value is the complete encoding it carries."""
    kind = 'OPEN TYPE'

    def __init__(self, asn1):
        self.asn1 = asn1


class Ref(Type):
    kind = 'REF'

    def __init__(self, name):
        self.name = name
        self.asn1 = None


UNIVERSAL_TAG = {
    'BOOLEAN': 1, 'INTEGER': 2, 'BIT STRING': 3, 'OCTET STRING': 4, 'NULL': 5,
    'OBJECT IDENTIFIER': 6, 'ObjectDescriptor': 7, 'REAL': 9, 'ENUMERATED': 10,
    'UTF8String': 12, 'RELATIVE-OID': 13, 'SEQUENCE': 16, 'SEQUENCE OF': 16,
    'SET': 17, 'SET OF': 17, 'NumericString': 18, 'PrintableString': 19,
    'TeletexString': 20, 'T61String': 20, 'VideotexString': 21, 'IA5String': 22,
    'UTCTime': 23, 'GeneralizedTime': 24, 'GraphicString': 25, 'VisibleString': 26,
    'ISO646String': 26, 'GeneralString': 27, 'UniversalString': 28, 'BMPString': 30,
}

TAG_CLASS = {'UNIVERSAL': 0, 'APPLICATION': 1, '': 2, 'CONTEXT': 2, 'PRIVATE': 3}


def parse_tag(text):
    """'[3]', '[APPLICATION 2] IMPLICIT' -> (class, number)."""
    inner = text[text.index('[') + 1:text.index(']')].split()
    if len(inner) == 1:
        return (2, int(inner[0]))
    return (TAG_CLASS[inner[0]], int(inner[1]))


def Tagged(tag, t):
    """A type definition prefixed with a tag, e.g. Tagged('[APPLICATION 1] IMPLICIT', Sequence(...))."""
    t.tag = tag
    return t


class Module:
    def __init__(self, name, tagging='AUTOMATIC', extra='', area='', title='', doc=''):
        self.name, self.tagging, self.extra = name, tagging, extra
        self.area, self.title, self.doc = area, title, doc
        self.types = {}        # name -> Type, in definition order
        self.hidden = set()    # types defined in `extra` text only (not rendered)
        self.vectors = []

    def resolve(self, t):
        seen = 0
        while isinstance(t, Ref):
            t = self.types[t.name]
            seen += 1
            assert seen < 50
        return t

    # -- tags and canonical order (X.680 8.6, X.691 10.2, 21, 23.3) ---------
    def auto_tagged(self, t):
        """True when automatic tagging applies to constructed type t."""
        if self.tagging != 'AUTOMATIC':
            return False
        fields = t.all_fields() if isinstance(t, Sequence) else t.root + t.ext_fields()
        return not any(f.tag for f in fields)

    def natural_tag(self, t):
        while True:
            if getattr(t, 'tag', None):
                return parse_tag(t.tag)
            if not isinstance(t, Ref):
                break
            t = self.types[t.name]
        if isinstance(t, Choice):
            if self.auto_tagged(t):
                return (2, 0)
            return min(self.field_tag(f) for f in t.root)
        if isinstance(t, OpenType):
            raise ValueError('open type has no tag')
        return (0, UNIVERSAL_TAG[t.kind])

    def field_tag(self, f):
        return parse_tag(f.tag) if f.tag else self.natural_tag(f.type)

    def canonical_root(self, t):
        """Root components/alternatives of SET or CHOICE in canonical order."""
        root = list(t.root) + list(getattr(t, 'root2', []))
        if self.auto_tagged(t):
            return root
        return sorted(root, key=self.field_tag)
