"""Reference encoder for BASIC-PER UNALIGNED (ITU-T X.691 02/2021).

Written directly from the text of the Recommendation, clause by clause, and
kept deliberately naive: bits are handled as text so that every field that is
appended to the field-list can be recorded with the clause that produced it.
The encoder always produces the canonical choice where BASIC-PER leaves an
option to the sender (X.691 19.5); ``encode_defaults`` overrides that.
"""
import math

from .ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString,
                 CharString, ObjectIdentifier, RelativeOid, Sequence, Set, Choice,
                 SequenceOf, OpenType, Ref, Group)

K16 = 16384
K64 = 65536


class EncodeError(Exception):
    pass


def ubits(v, n):
    """non-negative-binary-integer in an n-bit field (11.3)."""
    if n == 0:
        if v != 0:
            raise EncodeError('value %d does not fit in 0 bits' % v)
        return ''
    if v < 0 or v >> n:
        raise EncodeError('value %d does not fit in %d bits' % (v, n))
    return format(v, '0%db' % n)


def bytes_bits(b):
    return ''.join(format(x, '08b') for x in b)


def range_bits(rng):
    """minimum number of bits necessary to represent the range (11.5.6)."""
    return (rng - 1).bit_length()


def min_octets_unsigned(v):
    """minimum octet non-negative-binary-integer (11.3.6)."""
    n = max(1, (v.bit_length() + 7) // 8)
    return v.to_bytes(n, 'big')


def min_octets_signed(v):
    """minimum octet 2's-complement-binary-integer (11.4.6)."""
    bl = v.bit_length() if v >= 0 else (~v).bit_length()
    n = (bl + 1 + 7) // 8
    return (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'big')


# --- character string alphabets (X.680 clause 41/43, X.691 30.5.3) ----------
NUMERIC = ' 0123456789'
PRINTABLE = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
             " '()+,-./:=?")
BUILTIN_ALPHABET = {
    'NumericString': (len(NUMERIC), 57),
    'PrintableString': (len(PRINTABLE), 122),
    'VisibleString': (95, 126), 'ISO646String': (95, 126),
    'UTCTime': (95, 126), 'GeneralizedTime': (95, 126),
    'IA5String': (128, 127),
    'BMPString': (65536, 65535),
    'UniversalString': (1 << 32, (1 << 32) - 1),
}


def builtin_contains(kind, ch):
    c = ord(ch)
    if kind == 'NumericString':
        return ch in NUMERIC
    if kind == 'PrintableString':
        return ch in PRINTABLE
    if kind in ('VisibleString', 'ISO646String', 'UTCTime', 'GeneralizedTime'):
        return 32 <= c <= 126
    if kind == 'IA5String':
        return c <= 127
    if kind == 'BMPString':
        return c <= 0xFFFF
    return True


def char_coding(t):
    """-> (bits per character, mapping function, description)  (30.5.2-30.5.4)"""
    if t.alphabet is None:
        n, maxv = BUILTIN_ALPHABET[t.kind]
        alpha = None
    else:
        alpha = t.alphabet
        n, maxv = len(alpha), ord(alpha[-1])
    b = range_bits(n)
    if maxv <= (1 << b) - 1:
        def enc(ch):
            if alpha is not None and ch not in alpha or not builtin_contains(t.kind, ch):
                raise EncodeError('character %r not in permitted alphabet' % ch)
            return ord(ch)
        return b, enc, 'N=%d characters, b=%d, character values used directly (30.5.4 a)' % (n, b)
    table = alpha if alpha is not None else {'NumericString': NUMERIC,
                                             'PrintableString': ''.join(sorted(PRINTABLE))}[t.kind]

    def enc(ch):
        i = table.find(ch)
        if i < 0:
            raise EncodeError('character %r not in permitted alphabet' % ch)
        return i
    return b, enc, 'N=%d characters, b=%d, characters re-indexed in canonical order (30.5.4 b)' % (n, b)


# --- REAL (X.690 8.5 and 11.3) ----------------------------------------------
def real_contents(v):
    if isinstance(v, str):
        return {'INF': b'\x40', '-INF': b'\x41', 'NaN': b'\x42', '-0': b'\x43'}[v]
    if isinstance(v, tuple) and v[0] == 'b10':
        _, m, e = v
        if m == 0:
            return b''
        while m % 10 == 0:
            m //= 10
            e += 1
        txt = '%d.E%s' % (m, '+0' if e == 0 else str(e))
        return b'\x03' + txt.encode('ascii')
    if isinstance(v, tuple) and v[0] == 'b2':
        _, m, e = v
    else:
        if v == 0:
            if math.copysign(1.0, v) < 0:
                return b'\x43'
            return b''
        if math.isinf(v):
            return b'\x40' if v > 0 else b'\x41'
        if math.isnan(v):
            return b'\x42'
        num, den = float(v).as_integer_ratio()
        m, e = num, -(den.bit_length() - 1)
    if m == 0:
        return b''
    sign = 0x40 if m < 0 else 0
    m = abs(m)
    while m % 2 == 0:          # 11.3.1: mantissa shall be odd
        m //= 2
        e += 1
    eo = min_octets_signed(e)
    mo = min_octets_unsigned(m)
    if len(eo) <= 3:
        head = bytes([0x80 | sign | (len(eo) - 1)])
    else:
        head = bytes([0x80 | sign | 3, len(eo)])
    return head + eo + mo


def base128(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def oid_contents(text, relative=False):
    arcs = [int(x) for x in text.split('.')]
    if not relative:
        if len(arcs) < 2:
            raise EncodeError('OBJECT IDENTIFIER needs two arcs')
        arcs = [arcs[0] * 40 + arcs[1]] + arcs[2:]
    return b''.join(base128(a) for a in arcs)


def other_string_octets(kind, s):
    if kind == 'UTF8String':
        return s.encode('utf-8')
    return s.encode('latin-1')


class Writer:
    def __init__(self):
        self.parts = []
        self.n = 0
        self.notes = []      # (offset, length, path, description, bits)

    def put(self, bits, path, desc, clause=None):
        self.notes.append((self.n, len(bits), path, desc, clause, bits if len(bits) <= 64 else None))
        self.parts.append(bits)
        self.n += len(bits)

    def bits(self):
        return ''.join(self.parts)


def complete(bits):
    """11.1.3.1: empty -> one zero octet, else pad to a multiple of eight."""
    if not bits:
        return '00000000', 8
    pad = (-len(bits)) % 8
    return bits + '0' * pad, pad


class Encoder:
    def __init__(self, module, encode_defaults=False, composite_defaults=False, sort_set_of=False):
        self.m = module
        self.encode_defaults = encode_defaults          # encode every DEFAULT value given
        self.composite_defaults = composite_defaults    # encode those of composite type (19.5: sender's option)
        self.sort_set_of = sort_set_of                  # SET OF components in the order of 22.1
        self.canonical = not encode_defaults     # is the result also CANONICAL-PER?

    # ----- public -----------------------------------------------------------
    def encode(self, typename, value):
        w = Writer()
        self.enc(self.m.types[typename] if isinstance(typename, str) else typename, value, w, '')
        raw = w.bits()
        full, pad = complete(raw)
        if not raw:
            w.notes.append((0, 8, '', 'empty encoding replaced by a single zero octet', '11.1.3.1', '00000000'))
        elif pad:
            w.notes.append((len(raw), pad, '', 'padding to an octet boundary', '11.1.3.1', '0' * pad))
        data = int(full, 2).to_bytes(len(full) // 8, 'big')
        return data, len(raw), w.notes

    # ----- length determinants ----------------------------------------------
    def general_length(self, w, n, emit, path, unit):
        """11.9.3.5 - 11.9.3.8 (unconstrained length, with fragmentation)."""
        done = 0
        while n - done >= K16:
            m = min((n - done) // K16, 4)
            w.put('11' + ubits(m, 6), path,
                  'length determinant: fragment of %d x 16K = %d %s' % (m, m * K16, unit), '11.9.3.8')
            emit(done, m * K16)
            done += m * K16
        r = n - done
        last = ' (last fragment)' if done else ''
        if r <= 127:
            w.put('0' + ubits(r, 7), path, 'length determinant: %d %s%s' % (r, unit, last), '11.9.3.6')
        else:
            w.put('10' + ubits(r, 14), path, 'length determinant: %d %s%s' % (r, unit, last), '11.9.3.7')
        if r:
            emit(done, r)

    def length(self, w, n, lb, ub, emit, path, unit):
        """11.9.4: constrained length when ub < 64K, general form otherwise."""
        if ub is not None and ub < K64:
            if not lb <= n <= ub:
                raise EncodeError('%s: size %d outside %d..%d' % (path, n, lb, ub))
            nb = range_bits(ub - lb + 1)
            if nb:
                w.put(ubits(n - lb, nb), path,
                      'length determinant: %d %s, as %d-%d=%d in %d bits (range %d..%d)'
                      % (n, unit, n, lb, n - lb, nb, lb, ub), '11.9.4.1')
            if n:
                emit(0, n)
        else:
            if n < lb:
                raise EncodeError('%s: size %d below lower bound %d' % (path, n, lb))
            self.general_length(w, n, emit, path, unit)

    def sized(self, w, t, n, emit, path, unit, clause):
        """Common handling of an extensible size constraint (16.6, 17.3, 20.4, 30.4)."""
        lb, ub = t.lb or 0, t.ub
        if t.ext:
            inroot = n >= lb and (ub is None or n <= ub)
            w.put('0' if inroot else '1', path,
                  'extension bit: size %d is %s the extension root' % (n, 'within' if inroot else 'outside'),
                  clause)
            if not inroot:
                self.general_length(w, n, emit, path, unit)
                return
        self.length(w, n, lb, ub, emit, path, unit)

    def normally_small(self, w, n, path, what):
        """11.6 normally small non-negative whole number."""
        if n <= 63:
            w.put('0' + ubits(n, 6), path, '%s %d as a normally small non-negative whole number' % (what, n),
                  '11.6.1')
        else:
            w.put('1', path, '%s %d >= 64: normally small number, long form' % (what, n), '11.6.2')
            o = min_octets_unsigned(n)
            self.general_length(w, len(o),
                                lambda s, c: w.put(bytes_bits(o[s:s + c]), path, '%s %d' % (what, n), '11.7.4'),
                                path, 'octets')

    def open_type(self, w, encode_inner, path, what):
        """11.2: complete encoding of the inner value preceded by an octet count."""
        sub = Writer()
        encode_inner(sub)
        raw = sub.bits()
        full, pad = complete(raw)
        n = len(full) // 8
        if n < K16:
            self.general_length(w, n, lambda s, c: None, path, 'octets of open type (%s)' % what)
            base = w.n
            for (off, ln, p, d, cl, b) in sub.notes:
                w.notes.append((base + off, ln, p, d, cl, b))
            w.parts.append(raw)
            w.n += len(raw)
            if not raw:
                w.put('00000000', path, 'open type: empty encoding replaced by a single zero octet', '11.1.3.1')
            elif pad:
                w.put('0' * pad, path, 'open type: padding to an octet boundary', '11.1.3.1')
        else:
            self.general_length(w, n, lambda s, c: w.put(full[8 * s:8 * (s + c)], path,
                                                          'open type contents', '11.2.2'),
                                path, 'octets of open type (%s)' % what)

    # ----- types --------------------------------------------------------------
    def enc(self, t, v, w, path):
        t = self.m.resolve(t)
        getattr(self, 'enc_' + type(t).__name__)(t, v, w, path)

    def enc_Boolean(self, t, v, w, path):
        if not isinstance(v, bool):
            raise EncodeError('%s: BOOLEAN expected' % path)
        w.put('1' if v else '0', path, 'BOOLEAN %s' % ('TRUE' if v else 'FALSE'), '12.2')

    def enc_Null(self, t, v, w, path):
        w.put('', path, 'NULL: no bits', '18')

    def unconstrained_int(self, w, v, path):
        o = min_octets_signed(v)
        self.general_length(w, len(o),
                            lambda s, c: w.put(bytes_bits(o[s:s + c]), path,
                                               "unconstrained whole number %d, 2's complement" % v, '11.8.3'),
                            path, 'octets')

    def enc_Integer(self, t, v, w, path):
        if isinstance(v, bool) or not isinstance(v, int):
            raise EncodeError('%s: INTEGER expected' % path)
        lb, ub = t.lb, t.ub
        inroot = (lb is None or v >= lb) and (ub is None or v <= ub)
        if t.ext:
            w.put('0' if inroot else '1', path,
                  'extension bit: %d is %s the extension root' % (v, 'within' if inroot else 'outside'), '13.1')
            if not inroot:
                self.unconstrained_int(w, v, path)
                return
        elif not inroot:
            raise EncodeError('%s: %d outside constraint' % (path, v))
        if lb is not None and ub is not None:
            rng = ub - lb + 1
            nb = range_bits(rng)
            if nb == 0:
                w.put('', path, 'single value %d: no bits' % v, '13.2.1')
            else:
                w.put(ubits(v - lb, nb), path,
                      'constrained whole number %d, as %d-(%d)=%d in %d bits' % (v, v, lb, v - lb, nb),
                      '13.2.2, 11.5.6')
        elif lb is not None:
            o = min_octets_unsigned(v - lb)
            self.general_length(w, len(o),
                                lambda s, c: w.put(bytes_bits(o[s:s + c]), path,
                                                   'semi-constrained whole number %d, as %d-(%d)=%d'
                                                   % (v, v, lb, v - lb), '13.2.3, 11.7.4'),
                                path, 'octets')
        else:
            self.unconstrained_int(w, v, path)

    def enc_Enumerated(self, t, v, w, path):
        root = t.root_sorted()
        if t.ext is not None:
            inroot = v in root
            w.put('0' if inroot else '1', path,
                  'extension bit: %s is %s the extension root' % (v, 'in' if inroot else 'not in'), '14.3')
            if not inroot:
                names = t.ext_names()
                if v not in names:
                    raise EncodeError('%s: unknown enumeration %r' % (path, v))
                self.normally_small(w, names.index(v), path, 'index of extension addition %s =' % v)
                return
        if v not in root:
            raise EncodeError('%s: unknown enumeration %r' % (path, v))
        nb = range_bits(len(root))
        w.put(ubits(root.index(v), nb), path,
              'enumeration index of %s = %d in %d bits (%d root enumerations)' % (v, root.index(v), nb, len(root)),
              '14.2')

    def enc_Real(self, t, v, w, path):
        o = real_contents(v)
        self.general_length(w, len(o),
                            lambda s, c: w.put(bytes_bits(o[s:s + c]), path,
                                               'REAL contents octets (CER/DER form)', '15.2'),
                            path, 'octets')

    def enc_BitString(self, t, v, w, path):
        if not isinstance(v, str) or v.strip('01'):
            raise EncodeError('%s: BIT STRING expected' % path)
        if t.named:
            # 16.2 / 16.3: smallest size that carries the value and satisfies the constraint
            v = v.rstrip('0')
            if len(v) < (t.lb or 0):
                v = v + '0' * (t.lb - len(v))
        n = len(v)
        self.sized(w, t, n, lambda s, c: w.put(v[s:s + c], path, 'bit string value (%d bits)' % c, '16'),
                   path, 'bits', '16.6')

    def enc_OctetString(self, t, v, w, path):
        if not isinstance(v, (bytes, bytearray)):
            raise EncodeError('%s: OCTET STRING expected' % path)
        self.sized(w, t, len(v), lambda s, c: w.put(bytes_bits(v[s:s + c]), path,
                                                    'octet string value (%d octets)' % c, '17'),
                   path, 'octets', '17.3')

    def enc_CharString(self, t, v, w, path):
        if not isinstance(v, str):
            raise EncodeError('%s: character string expected' % path)
        if not t.known_multiplier:
            o = other_string_octets(t.kind, v)
            self.general_length(w, len(o),
                                lambda s, c: w.put(bytes_bits(o[s:s + c]), path,
                                                   '%s contents octets' % t.kind, '30.6'),
                                path, 'octets')
            return
        b, code, how = char_coding(t)
        vals = [code(ch) for ch in v]

        def emit(s, c):
            w.put(''.join(ubits(x, b) for x in vals[s:s + c]), path,
                  '%d characters x %d bits; %s' % (c, b, how), '30.5')
        self.sized(w, t, len(v), emit, path, 'characters', '30.4')

    def enc_ObjectIdentifier(self, t, v, w, path, relative=False):
        o = oid_contents(v, relative)
        self.general_length(w, len(o),
                            lambda s, c: w.put(bytes_bits(o[s:s + c]), path,
                                               'BER contents octets of %s' % v, '25' if relative else '24'),
                            path, 'octets')

    def enc_RelativeOid(self, t, v, w, path):
        self.enc_ObjectIdentifier(t, v, w, path, relative=True)

    def enc_OpenType(self, t, v, w, path):
        self.general_length(w, len(v),
                            lambda s, c: w.put(bytes_bits(v[s:s + c]), path,
                                               'open type contents (a complete encoding)', '11.2'),
                            path, 'octets of open type')

    # ----- constructed --------------------------------------------------------
    def present(self, f, v):
        if f.name not in v:
            return False
        if f.has_default and not self.encode_defaults and v[f.name] == f.default:
            # 19.5: absent for a simple type; for a composite type (3.7.5) it is the sender's option
            if self.composite_defaults and isinstance(self.m.resolve(f.type), (Sequence, Choice, SequenceOf)):
                self.canonical = False
                return True
            return False
        return True

    def components(self, fields, v, w, path, what='preamble'):
        """19.2 - 19.5: optional bitmap followed by the components present."""
        opt = [f for f in fields if f.optional or f.has_default]
        if len(opt) >= K64:
            raise EncodeError('preamble of 64K bits or more is not supported')
        if opt:
            w.put(''.join('1' if self.present(f, v) else '0' for f in opt), path,
                  '%s: presence of %s' % (what, ', '.join(f.name for f in opt)), '19.2')
        for f in fields:
            if f.optional or f.has_default:
                if not self.present(f, v):
                    continue
            elif f.name not in v:
                raise EncodeError('%s: missing component %s' % (path, f.name))
            self.enc(f.type, v[f.name], w, (path + '.' if path else '') + f.name)

    def enc_Sequence(self, t, v, w, path):
        if not isinstance(v, dict):
            raise EncodeError('%s: SEQUENCE/SET value must be a dict' % path)
        known = {f.name for f in t.all_fields()}
        for k in v:
            if k not in known:
                raise EncodeError('%s: unknown component %s' % (path, k))
        root = self.m.canonical_root(t) if isinstance(t, Set) else list(t.root) + list(t.root2)
        adds = []
        if t.ext is not None:
            for a in t.ext:
                if isinstance(a, Group):
                    adds.append(any(self.present(f, v) for f in a.fields))
                else:
                    adds.append(self.present(a, v))
            w.put('1' if any(adds) else '0', path,
                  'extension bit: extension additions %s' % ('present' if any(adds) else 'absent'), '19.1')
        self.components(root, v, w, path)
        if not any(adds):
            return
        n = len(adds)
        if n <= 64:
            w.put('0' + ubits(n - 1, 6), path,
                  'number of extension additions %d, as normally small length (n-1=%d)' % (n, n - 1), '19.8, 11.9.3.4')
            w.put(''.join('1' if a else '0' for a in adds), path, 'extension addition presence bitmap', '19.7')
        else:
            w.put('1', path, 'number of extension additions %d > 64: long form' % n, '11.9.3.4')
            bm = ''.join('1' if a else '0' for a in adds)
            self.general_length(w, n, lambda s, c: w.put(bm[s:s + c], path,
                                                         'extension addition presence bitmap', '19.7'),
                                path, 'bits')
        for a, here in zip(t.ext, adds):
            if not here:
                continue
            if isinstance(a, Group):
                names = '[[' + ', '.join(f.name for f in a.fields) + ']]'
                self.open_type(w, lambda sub, a=a: self.components(a.fields, v, sub, path,
                                                                    'extension addition group preamble'),
                               path, 'extension addition group ' + names)
            else:
                p = (path + '.' if path else '') + a.name
                self.open_type(w, lambda sub, a=a, p=p: self.enc(a.type, v[a.name], sub, p), p,
                               'extension addition ' + a.name)

    enc_Set = enc_Sequence

    def enc_Choice(self, t, v, w, path):
        if not isinstance(v, dict) or len(v) != 1:
            raise EncodeError('%s: CHOICE value must be a dict with one key' % path)
        (name, val), = v.items()
        root = self.m.canonical_root(t)
        names = [f.name for f in root]
        p = (path + '.' if path else '') + name
        if t.ext is not None:
            w.put('0' if name in names else '1', path,
                  'extension bit: alternative %s is %s the extension root' % (name, 'in' if name in names else 'not in'),
                  '23.5')
        if name in names:
            i = names.index(name)
            nb = range_bits(len(root))
            if nb:
                w.put(ubits(i, nb), path,
                      'choice index of %s = %d in %d bits (%d root alternatives)' % (name, i, nb, len(root)), '23.6')
            else:
                w.put('', path, 'single root alternative: no index', '23.4')
            self.enc(root[i].type, val, w, p)
            return
        exts = t.ext_fields() if t.ext is not None else []
        enames = [f.name for f in exts]
        if name not in enames:
            raise EncodeError('%s: unknown alternative %s' % (path, name))
        i = enames.index(name)
        self.normally_small(w, i, path, 'index of extension alternative %s =' % name)
        self.open_type(w, lambda sub: self.enc(exts[i].type, val, sub, p), p, 'extension alternative ' + name)

    def enc_SequenceOf(self, t, v, w, path):
        if not isinstance(v, list):
            raise EncodeError('%s: SEQUENCE OF / SET OF value must be a list' % path)

        def emit(s, c):
            for i in range(s, s + c):
                self.enc(t.elem, v[i], w, '%s[%d]' % (path, i))
        self.sized(w, t, len(v), emit, path, 'components', '20.4')

    def enc_SetOf(self, t, v, w, path):
        # 22.2: BASIC-PER encodes as sequence-of; record whether the order is also the
        # CANONICAL-PER order of 22.1 (ascending component encodings, zero padded).
        if isinstance(v, list) and len(v) <= 4096:
            keys = []
            for x in v:
                sub = Writer()
                self.enc(t.elem, x, sub, '')
                b = sub.bits()
                keys.append(b + '0' * ((-len(b)) % 8))
            width = max([len(k) for k in keys] or [0])
            keys = [k.ljust(width, '0') for k in keys]
            if keys != sorted(keys):
                if self.sort_set_of:
                    order = sorted(range(len(v)), key=lambda i: keys[i])
                    v = [v[i] for i in order]
                else:
                    self.canonical = False
        self.enc_SequenceOf(t, v, w, path)
