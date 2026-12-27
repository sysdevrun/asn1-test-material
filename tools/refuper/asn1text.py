"""Render the type model as ASN.1 text, and values as ASN.1 value notation / JSON."""
import math

from .ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                 ObjectIdentifier, RelativeOid, Sequence, Set, Choice, SequenceOf, SetOf,
                 OpenType, Ref, Group, NODEFAULT)

IND = '    '


def size_text(t):
    lb, ub = t.lb or 0, t.ub
    if ub is None and lb == 0 and not t.ext:
        return ''
    if ub is None:
        body = '%d..MAX' % lb
    elif lb == ub:
        body = '%d' % lb
    else:
        body = '%d..%d' % (lb, ub)
    return '(SIZE (%s%s))' % (body, ', ...' if t.ext else '')


def cstring(s):
    """ASN.1 cstring / CharacterStringList for a Python string."""
    parts, cur = [], ''
    for ch in s:
        c = ord(ch)
        if c < 32 or c == 127:
            if cur:
                parts.append('"%s"' % cur)
                cur = ''
            parts.append('{%d, %d}' % (c >> 4, c & 15))          # IA5 tuple {column, row}
        elif c > 126:
            if cur:
                parts.append('"%s"' % cur)
                cur = ''
            parts.append('{%d, %d, %d, %d}' % (c >> 24, (c >> 16) & 255, (c >> 8) & 255, c & 255))
        else:
            cur += '""' if ch == '"' else ch
    if cur or not parts:
        parts.append('"%s"' % cur)
    if len(parts) == 1:        # a cstring, or a single Tuple / Quadruple, is a value by itself
        return parts[0]
    return '{ ' + ', '.join(parts) + ' }'


def alphabet_text(alpha):
    """FROM (...) with consecutive runs collapsed into ranges."""
    runs, i = [], 0
    while i < len(alpha):
        j = i
        while j + 1 < len(alpha) and ord(alpha[j + 1]) == ord(alpha[j]) + 1:
            j += 1
        runs.append((alpha[i], alpha[j]))
        i = j + 1
    parts = []
    single = ''
    for a, b in runs:
        if ord(b) - ord(a) >= 2:
            if single:
                parts.append(cstring(single))
                single = ''
            parts.append('%s..%s' % (cstring(a), cstring(b)))
        else:
            single += a if a == b else a + b
    if single:
        parts.append(cstring(single))
    return '(FROM (%s))' % ' | '.join(parts)


def int_constraint(t):
    lb, ub = t.lb, t.ub
    if lb is None and ub is None:
        return ''
    if lb is not None and lb == ub:
        body = '%d' % lb
    else:
        body = '%s..%s' % ('MIN' if lb is None else lb, 'MAX' if ub is None else ub)
    return '(%s%s)' % (body, ', ...' if t.ext else '')


class Renderer:
    def __init__(self, module):
        self.m = module

    # ------------------------------------------------------------------ types
    def type(self, t, depth=0):
        prefix = t.tag + ' ' if getattr(t, 'tag', None) else ''
        if t.asn1 is not None:
            return prefix + t.asn1.replace('\n', '\n' + IND * depth)
        return prefix + getattr(self, 't_' + type(t).__name__)(t, depth)

    def t_Ref(self, t, d):
        return t.name

    def t_Boolean(self, t, d):
        return 'BOOLEAN'

    def t_Null(self, t, d):
        return 'NULL'

    def t_Real(self, t, d):
        return 'REAL'

    def t_ObjectIdentifier(self, t, d):
        return 'OBJECT IDENTIFIER'

    def t_RelativeOid(self, t, d):
        return 'RELATIVE-OID'

    def t_Integer(self, t, d):
        s = 'INTEGER'
        if t.named:
            s += ' { ' + ', '.join('%s(%d)' % nv for nv in t.named) + ' }'
        c = int_constraint(t)
        return s + (' ' + c if c else '')

    def t_Enumerated(self, t, d):
        def item(x):
            return x[0] if x[1] is None else '%s(%d)' % x
        s = ', '.join(item(x) for x in t.root)
        if t.ext is not None:
            s += ', ...'
            if t.ext:
                s += ', ' + ', '.join(item(x) for x in t.ext)
        return 'ENUMERATED { %s }' % s

    def t_BitString(self, t, d):
        s = 'BIT STRING'
        if t.named:
            s += ' { ' + ', '.join('%s(%d)' % nv for nv in t.named) + ' }'
        c = size_text(t)
        return s + (' ' + c if c else '')

    def t_OctetString(self, t, d):
        c = size_text(t)
        return 'OCTET STRING' + (' ' + c if c else '')

    def t_CharString(self, t, d):
        s = t.kind
        if t.alphabet is not None:
            s += ' ' + alphabet_text(t.alphabet)
        c = size_text(t)
        return s + (' ' + c if c else '')

    def t_OpenType(self, t, d):
        return t.asn1

    def field(self, f, d):
        s = f.name + ' '
        if f.tag:
            s += f.tag + ' '
        s += self.type(f.type, d)
        if f.optional:
            s += ' OPTIONAL'
        elif f.default is not NODEFAULT:
            s += ' DEFAULT ' + self.value(f.type, f.default)
        return s

    def _struct(self, kw, t, d):
        lines = [self.field(f, d + 1) for f in t.root]
        if t.ext is not None:
            lines.append('...')
            for a in t.ext:
                if isinstance(a, Group):
                    inner = (',\n' + IND * (d + 2)).join(self.field(f, d + 2) for f in a.fields)
                    ver = '%d: ' % a.version if a.version is not None else ''
                    lines.append('[[ %s\n%s%s\n%s]]' % (ver, IND * (d + 2), inner, IND * (d + 1))
                                 if True else '')
                else:
                    lines.append(self.field(a, d + 1))
            if getattr(t, 'root2', None):
                lines.append('...')
                lines.extend(self.field(f, d + 1) for f in t.root2)
        if not lines:
            return kw + ' { }'
        return '%s {\n%s%s\n%s}' % (kw, IND * (d + 1), (',\n' + IND * (d + 1)).join(lines), IND * d)

    def t_Sequence(self, t, d):
        return self._struct('SEQUENCE', t, d)

    def t_Set(self, t, d):
        return self._struct('SET', t, d)

    def t_Choice(self, t, d):
        return self._struct('CHOICE', t, d)

    def _of(self, kw, t, d):
        c = size_text(t)
        return '%s %sOF %s' % (kw, c + ' ' if c else '', self.type(t.elem, d))

    def t_SequenceOf(self, t, d):
        return self._of('SEQUENCE', t, d)

    def t_SetOf(self, t, d):
        return self._of('SET', t, d)

    def module(self):
        m = self.m
        out = []
        out.append('%s DEFINITIONS %s TAGS ::=\nBEGIN\n' % (m.name, m.tagging))
        if m.extra:
            out.append(m.extra.strip('\n') + '\n')
        for name, t in m.types.items():
            if name in m.hidden:
                continue
            out.append('%s ::= %s\n' % (name, self.type(t)))
        out.append('END\n')
        return '\n'.join(out)

    # ------------------------------------------------------- value notation
    def value(self, t, v):
        t = self.m.resolve(t)
        return getattr(self, 'v_' + type(t).__name__)(t, v)

    def v_Boolean(self, t, v):
        return 'TRUE' if v else 'FALSE'

    def v_Null(self, t, v):
        return 'NULL'

    def v_Integer(self, t, v):
        return str(v)

    def v_Enumerated(self, t, v):
        return v

    def v_Real(self, t, v):
        if isinstance(v, str):
            return {'INF': 'PLUS-INFINITY', '-INF': 'MINUS-INFINITY', 'NaN': 'NOT-A-NUMBER', '-0': '-0.0'}[v]
        if isinstance(v, tuple):
            return '{ mantissa %d, base %d, exponent %d }' % (v[1], 10 if v[0] == 'b10' else 2, v[2])
        if v == 0:
            return '0'
        num, den = float(v).as_integer_ratio()
        e = -(den.bit_length() - 1)
        while num % 2 == 0:
            num //= 2
            e += 1
        return '{ mantissa %d, base 2, exponent %d }' % (num, e)

    def v_BitString(self, t, v):
        if len(v) % 8 == 0 and len(v) > 32:
            return "'%s'H" % ('%0*X' % (len(v) // 4, int(v, 2)))
        return "'%s'B" % v

    def v_OctetString(self, t, v):
        return "'%s'H" % v.hex().upper()

    v_OpenType = v_OctetString

    def v_CharString(self, t, v):
        return cstring(v)

    def v_ObjectIdentifier(self, t, v):
        return '{ ' + ' '.join(v.split('.')) + ' }'

    v_RelativeOid = v_ObjectIdentifier

    def v_Sequence(self, t, v):
        parts = ['%s %s' % (f.name, self.value(f.type, v[f.name])) for f in t.all_fields() if f.name in v]
        return '{ ' + ', '.join(parts) + ' }' if parts else '{ }'

    v_Set = v_Sequence

    def v_Choice(self, t, v):
        (name, val), = v.items()
        f = [f for f in t.root + t.ext_fields() if f.name == name][0]
        return '%s : %s' % (name, self.value(f.type, val))

    def v_SequenceOf(self, t, v):
        return '{ ' + ', '.join(self.value(t.elem, x) for x in v) + ' }' if v else '{ }'

    v_SetOf = v_SequenceOf

    # ------------------------------------------------------------------ JSON
    def json(self, t, v):
        """JSON rendering, following X.697 (JER) with the deviations listed in FORMAT.md."""
        t = self.m.resolve(t)
        if isinstance(t, (Boolean,)):
            return bool(v)
        if isinstance(t, Null):
            return None
        if isinstance(t, Integer):
            return v if abs(v) <= 2 ** 53 - 1 else str(v)
        if isinstance(t, Real):
            if isinstance(v, str):
                return v
            if isinstance(v, tuple):
                if v[0] == 'b10':
                    return {'base10Value': {'mantissa': v[1], 'exponent': v[2]}}
                return {'base2Value': {'mantissa': v[1] if abs(v[1]) <= 2 ** 53 - 1 else str(v[1]),
                                       'exponent': v[2]}}
            return v
        if isinstance(t, BitString):
            pad = (-len(v)) % 8
            return {'value': '%0*X' % ((len(v) + pad) // 4, int(v + '0' * pad, 2)) if v else '',
                    'length': len(v)}
        if isinstance(t, (OctetString, OpenType)):
            return v.hex().upper()
        if isinstance(t, (Enumerated, CharString, ObjectIdentifier, RelativeOid)):
            return v
        if isinstance(t, Sequence):
            return {f.name: self.json(f.type, v[f.name]) for f in t.all_fields() if f.name in v}
        if isinstance(t, Choice):
            (name, val), = v.items()
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: self.json(f.type, val)}
        if isinstance(t, SequenceOf):
            return [self.json(t.elem, x) for x in v]
        raise TypeError(t)

    def fill_defaults(self, t, v):
        """The abstract value: DEFAULT components that are absent get their default value."""
        t = self.m.resolve(t)
        if isinstance(t, Sequence):
            out = {}
            for f in t.all_fields():
                if f.name in v:
                    out[f.name] = self.fill_defaults(f.type, v[f.name])
                elif f.has_default:
                    out[f.name] = self.fill_defaults(f.type, f.default)
            return out
        if isinstance(t, Choice):
            (name, val), = v.items()
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: self.fill_defaults(f.type, val)}
        if isinstance(t, SequenceOf):
            return [self.fill_defaults(t.elem, x) for x in v]
        return v
