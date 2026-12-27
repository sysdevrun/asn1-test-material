"""Reference decoder for BASIC-PER UNALIGNED (ITU-T X.691 02/2021).

Used to check the reference encoder against itself and, above all, to make sure
that every `reject` vector really is invalid.  In strict mode the decoder also
refuses encodings that a conforming encoder cannot produce although their
meaning is clear (non-minimal lengths, non-zero padding, ...); with
``strict=False`` those are accepted and listed in ``warnings``.
"""
from decimal import Decimal

from .ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString,
                 CharString, ObjectIdentifier, RelativeOid, Sequence, Set, Choice,
                 SequenceOf, OpenType, Ref, Group)
from .encoder import (K16, K64, range_bits, min_octets_signed, NUMERIC, PRINTABLE, BUILTIN_ALPHABET, builtin_contains)


class DecodeError(Exception):
    pass


class Reader:
    def __init__(self, data, nbits=None):
        self.bits = ''.join(format(b, '08b') for b in data)
        if nbits is not None:
            self.bits = self.bits[:nbits]
        self.pos = 0

    def take(self, n):
        if self.pos + n > len(self.bits):
            raise DecodeError('truncated: need %d bits at offset %d, %d available'
                              % (n, self.pos, len(self.bits) - self.pos))
        s = self.bits[self.pos:self.pos + n]
        self.pos += n
        return s

    def uint(self, n):
        return int(self.take(n), 2) if n else 0

    def bit(self):
        return self.take(1) == '1'

    def octets(self, n):
        s = self.take(8 * n)
        return int(s, 2).to_bytes(n, 'big') if n else b''

    def rest(self):
        return self.bits[self.pos:]


class Decoder:
    def __init__(self, module, strict=True):
        self.m = module
        self.strict = strict
        self.warnings = []

    def lenient(self, msg):
        if self.strict:
            raise DecodeError(msg)
        self.warnings.append(msg)

    # ----- public -----------------------------------------------------------
    def decode(self, typename, data):
        if len(data) == 0:
            raise DecodeError('empty input: a complete encoding has at least one octet (11.1.3.1)')
        r = Reader(data)
        v = self.dec(self.m.types[typename], r)
        rest = r.rest()
        if len(rest) >= 8 and not (r.pos == 0 and len(rest) == 8):
            self.lenient('trailing data: %d bits left after the value' % len(rest))
        elif '1' in rest:
            self.lenient('padding bits are not zero')
        return v

    # ----- length determinants ----------------------------------------------
    def general_length(self, r, take):
        """11.9.3.5 - 11.9.3.8; take(count) consumes that many items."""
        total = 0
        prev_m = None
        while True:
            if not r.bit():
                n = r.uint(7)
                break
            if not r.bit():
                n = r.uint(14)
                if n <= 127:
                    self.lenient('length %d encoded in the two-octet form (11.9.3.6)' % n)
                break
            m = r.uint(6)
            if not 1 <= m <= 4:
                raise DecodeError('invalid fragment multiplier %d (11.9.3.8)' % m)
            if prev_m is not None and prev_m < 4:
                self.lenient('fragment of %d x 16K followed by another fragment (11.9.3.8.1)' % prev_m)
            prev_m = m
            take(m * K16)
            total += m * K16
        take(n)
        return total + n

    def length(self, r, lb, ub, take):
        if ub is not None and ub < K64:
            n = lb + r.uint(range_bits(ub - lb + 1))
            if n > ub:
                raise DecodeError('length %d above the upper bound %d' % (n, ub))
            take(n)
            return n
        n = self.general_length(r, take)
        if n < lb:
            raise DecodeError('length %d below the lower bound %d' % (n, lb))
        return n

    def sized(self, r, t, take):
        lb, ub = t.lb or 0, t.ub
        if t.ext and r.bit():
            n = self.general_length(r, take)
            if n >= lb and (ub is None or n <= ub):
                self.lenient('size %d lies within the extension root but the extension bit is set' % n)
            return n
        return self.length(r, lb, ub, take)

    def octets_with_length(self, r):
        chunks = []
        self.general_length(r, lambda c: chunks.append(r.octets(c)))
        return b''.join(chunks)

    def normally_small(self, r):
        if not r.bit():
            return r.uint(6)
        o = self.octets_with_length(r)
        if not o:
            raise DecodeError('normally small number with zero octets')
        n = int.from_bytes(o, 'big')
        if len(o) > 1 and o[0] == 0:
            self.lenient('non-minimal octets in a semi-constrained whole number (11.3.6)')
        if n <= 63:
            self.lenient('normally small number %d encoded in the long form (11.6.1)' % n)
        return n

    def open_type(self, r, inner=None):
        data = self.octets_with_length(r)
        if not data:
            raise DecodeError('open type of zero octets: a complete encoding has at least one octet')
        if inner is None:
            return data
        sub = Reader(data)
        v = inner(sub)
        rest = sub.rest()
        if len(rest) >= 8 and not (sub.pos == 0 and len(rest) == 8):
            self.lenient('open type: %d unused bits after the value' % len(rest))
        elif '1' in rest:
            self.lenient('open type: padding bits are not zero')
        return v

    # ----- types --------------------------------------------------------------
    def dec(self, t, r):
        t = self.m.resolve(t)
        return getattr(self, 'dec_' + type(t).__name__)(t, r)

    def dec_Boolean(self, t, r):
        return r.bit()

    def dec_Null(self, t, r):
        return None

    def unconstrained_int(self, r):
        o = self.octets_with_length(r)
        if not o:
            raise DecodeError('INTEGER with zero contents octets')
        if len(o) > 1 and ((o[0] == 0 and o[1] < 0x80) or (o[0] == 0xFF and o[1] >= 0x80)):
            self.lenient("non-minimal 2's-complement encoding (11.4.6)")
        return int.from_bytes(o, 'big', signed=True)

    def dec_Integer(self, t, r):
        lb, ub = t.lb, t.ub
        if t.ext and r.bit():
            v = self.unconstrained_int(r)
            if (lb is None or v >= lb) and (ub is None or v <= ub):
                self.lenient('value %d lies within the extension root but the extension bit is set (13.1)' % v)
            return v
        if lb is not None and ub is not None:
            v = lb + r.uint(range_bits(ub - lb + 1))
            if v > ub:
                raise DecodeError('value %d above the upper bound %d' % (v, ub))
            return v
        if lb is not None:
            o = self.octets_with_length(r)
            if not o:
                raise DecodeError('INTEGER with zero contents octets')
            if len(o) > 1 and o[0] == 0:
                self.lenient('non-minimal octets in a semi-constrained whole number (11.3.6)')
            return lb + int.from_bytes(o, 'big')
        v = self.unconstrained_int(r)
        if ub is not None and v > ub:
            raise DecodeError('value %d above the upper bound %d' % (v, ub))
        return v

    def dec_Enumerated(self, t, r):
        root = t.root_sorted()
        if t.ext is not None and r.bit():
            i = self.normally_small(r)
            names = t.ext_names()
            if i >= len(names):
                raise DecodeError('unknown extension enumeration, index %d' % i)
            return names[i]
        i = r.uint(range_bits(len(root)))
        if i >= len(root):
            raise DecodeError('enumeration index %d out of range (%d enumerations)' % (i, len(root)))
        return root[i]

    def dec_Real(self, t, r):
        o = self.octets_with_length(r)
        if not o:
            return 0.0
        h = o[0]
        if h & 0x80:
            base = {0: 2, 1: 8, 2: 16}.get((h >> 4) & 3)
            if base is None:
                raise DecodeError('REAL: reserved base')
            scale = (h >> 2) & 3
            el = (h & 3) + 1
            p = 1
            if el == 4:
                if len(o) < 2:
                    raise DecodeError('REAL: truncated')
                el = o[1]
                p = 2
            if len(o) < p + el + 1 or el == 0:
                raise DecodeError('REAL: truncated')
            e = int.from_bytes(o[p:p + el], 'big', signed=True)
            mant = int.from_bytes(o[p + el:], 'big')
            if el != len(min_octets_signed(e)) or (p == 2 and el <= 3):
                self.lenient('REAL: exponent not in the fewest octets (X.690 11.3.1)')
            if o[p + el] == 0:
                self.lenient('REAL: mantissa not in the fewest octets (X.690 11.3.1)')
            if base != 2 or scale != 0:
                self.lenient('REAL: base %d / scaling factor %d not allowed by X.690 11.3.1' % (base, scale))
                e = e * {2: 1, 8: 3, 16: 4}[base]
                mant <<= scale
            if mant == 0:
                self.lenient('REAL: zero mantissa in binary form')
                return 0.0
            if mant % 2 == 0:
                self.lenient('REAL: even mantissa (X.690 11.3.1)')
                while mant % 2 == 0:
                    mant >>= 1
                    e += 1
            if h & 0x40:
                mant = -mant
            return ('b2', mant, e)
        if h & 0x40:
            if len(o) != 1 or h not in (0x40, 0x41, 0x42, 0x43):
                raise DecodeError('REAL: invalid special value')
            return {0x40: 'INF', 0x41: '-INF', 0x42: 'NaN', 0x43: '-0'}[h]
        if h not in (1, 2, 3):
            raise DecodeError('REAL: invalid decimal form')
        if h != 3:
            self.lenient('REAL: ISO 6093 NR%d form is not allowed by X.690 11.3.2' % h)
        try:
            txt = o[1:].decode('ascii')
            d = Decimal(txt.replace(',', '.').strip())
        except Exception:
            raise DecodeError('REAL: invalid decimal text')
        sign, digits, exp = d.as_tuple()
        m = int(''.join(str(x) for x in digits))
        if m == 0:
            return 0.0
        return ('b10', -m if sign else m, exp)

    def dec_BitString(self, t, r):
        chunks = []
        self.sized(r, t, lambda c: chunks.append(r.take(c)))
        return ''.join(chunks)

    def dec_OctetString(self, t, r):
        chunks = []
        self.sized(r, t, lambda c: chunks.append(r.octets(c)))
        return b''.join(chunks)

    def dec_CharString(self, t, r):
        if not t.known_multiplier:
            o = self.octets_with_length(r)
            try:
                return o.decode('utf-8') if t.kind == 'UTF8String' else o.decode('latin-1')
            except UnicodeDecodeError as e:
                raise DecodeError('invalid UTF-8: %s' % e)
        if t.alphabet is None:
            n, maxv = BUILTIN_ALPHABET[t.kind]
            alpha = None
        else:
            alpha = t.alphabet
            n, maxv = len(alpha), ord(alpha[-1])
        b = range_bits(n)
        direct = maxv <= (1 << b) - 1
        table = alpha if alpha is not None else {'NumericString': NUMERIC,
                                                 'PrintableString': ''.join(sorted(PRINTABLE))}.get(t.kind)
        out = []

        def take(c):
            for _ in range(c):
                x = r.uint(b)
                if direct:
                    if x > 0x10FFFF:
                        raise DecodeError('character value %d is not a Unicode code point' % x)
                    ch = chr(x)
                    if (alpha is not None and ch not in alpha) or not builtin_contains(t.kind, ch):
                        raise DecodeError('character value %d not in the permitted alphabet' % x)
                else:
                    if x >= len(table):
                        raise DecodeError('character index %d out of range (%d characters)' % (x, len(table)))
                    ch = table[x]
                out.append(ch)
        self.sized(r, t, take)
        return ''.join(out)

    def subids(self, o):
        out, cur, start = [], 0, True
        for x in o:
            if start and x == 0x80:
                self.lenient('object identifier: subidentifier with a leading 0x80 octet (X.690 8.19.2)')
            cur = (cur << 7) | (x & 0x7F)
            start = False
            if not x & 0x80:
                out.append(cur)
                cur, start = 0, True
        if not start:
            raise DecodeError('object identifier: truncated subidentifier')
        return out

    def dec_ObjectIdentifier(self, t, r):
        o = self.octets_with_length(r)
        if not o:
            raise DecodeError('OBJECT IDENTIFIER with zero contents octets')
        s = self.subids(o)
        first = s[0]
        a = 2 if first >= 80 else first // 40
        return '.'.join(str(x) for x in [a, first - 40 * a] + s[1:])

    def dec_RelativeOid(self, t, r):
        o = self.octets_with_length(r)
        if not o:
            raise DecodeError('RELATIVE-OID with zero contents octets')
        return '.'.join(str(x) for x in self.subids(o))

    def dec_OpenType(self, t, r):
        return self.open_type(r)

    # ----- constructed --------------------------------------------------------
    def components(self, fields, r, out):
        opt = [f for f in fields if f.optional or f.has_default]
        here = {f.name: r.bit() for f in opt}
        for f in fields:
            if f.optional or f.has_default:
                if not here[f.name]:
                    if f.has_default:
                        out[f.name] = f.default
                    continue
            out[f.name] = self.dec(f.type, r)

    def dec_Sequence(self, t, r):
        root = self.m.canonical_root(t) if isinstance(t, Set) else list(t.root) + list(t.root2)
        ext = t.ext is not None and r.bit()
        out = {}
        self.components(root, r, out)
        adds = t.ext or []
        present = []
        if ext:
            if not r.bit():
                n = r.uint(6) + 1
            else:
                chunks = []
                n = self.general_length(r, lambda c: chunks.append(r.take(c)))
                if n <= 64:
                    self.lenient('number of extension additions %d encoded in the long form (11.9.3.4)' % n)
                present = [c == '1' for c in ''.join(chunks)]
            if not present:
                present = [r.bit() for _ in range(n)]
            if not any(present):
                self.lenient('extension bit set but no extension addition is present (19.1)')
        for i, a in enumerate(adds):
            if i < len(present) and present[i]:
                if isinstance(a, Group):
                    self.open_type(r, lambda sub, a=a: self.components(a.fields, sub, out))
                else:
                    out[a.name] = self.open_type(r, lambda sub, a=a: self.dec(a.type, sub))
            else:
                for f in (a.fields if isinstance(a, Group) else [a]):
                    if f.has_default:
                        out[f.name] = f.default
        for i in range(len(adds), len(present)):
            if present[i]:
                self.open_type(r)            # unknown extension addition: skipped
        # keep the textual order of the type
        return {f.name: out[f.name] for f in t.all_fields() if f.name in out}

    dec_Set = dec_Sequence

    def dec_Choice(self, t, r):
        root = self.m.canonical_root(t)
        if t.ext is not None and r.bit():
            i = self.normally_small(r)
            exts = t.ext_fields()
            if i >= len(exts):
                self.open_type(r)
                raise DecodeError('unknown extension alternative, index %d' % i)
            return {exts[i].name: self.open_type(r, lambda sub: self.dec(exts[i].type, sub))}
        i = r.uint(range_bits(len(root)))
        if i >= len(root):
            raise DecodeError('choice index %d out of range (%d alternatives)' % (i, len(root)))
        return {root[i].name: self.dec(root[i].type, r)}

    def dec_SequenceOf(self, t, r):
        out = []

        def take(c):
            for _ in range(c):
                out.append(self.dec(t.elem, r))
        self.sized(r, t, take)
        return out

    dec_SetOf = dec_SequenceOf
