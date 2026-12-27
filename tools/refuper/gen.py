"""Deterministic pseudo-random values for a type of the model (for bulk test vectors)."""
import random

from .ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                 ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, SetOf, OpenType, Ref)
from .encoder import Encoder, Writer, NUMERIC, PRINTABLE

REALS = [0.0, 1.0, -1.0, 0.5, 1.5, -2.25, 1024.0, 3.141592653589793, 1e10, -1e-3, 'INF', '-INF']
OIDS = ['1.2.3', '2.5.4.3', '1.3.6.1.4.1.311.21.20', '0.9.2342.19200300.100.1.25', '2.999.4294967296', '1.0.8571.2']
UTF8 = 'abcdefghijklmnopqrstuvwxyz ABCXYZ 0189 \u00e9\u00e8\u00fc\u00f1\u00df \u0142\u017c \u03b1\u03b2\u03b3 \u4e2d\u6587 \U0001f600'


def charset(t):
    if t.alphabet is not None:
        return t.alphabet
    k = t.kind
    if k == 'NumericString':
        return NUMERIC
    if k == 'PrintableString':
        return PRINTABLE
    if k in ('IA5String', 'VisibleString', 'ISO646String', 'GraphicString', 'GeneralString', 'ObjectDescriptor'):
        return 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,;:-_/()[]{}!?*+=<>@#%&'
    if k in ('TeletexString', 'T61String', 'VideotexString'):
        return 'abcdefghijklmnopqrstuvwxyz0123456789 '
    if k == 'BMPString':
        return UTF8.replace('\U0001f600', '')
    return UTF8


class Gen:
    def __init__(self, module, seed):
        self.m = module
        self.r = random.Random(seed)

    def size(self, t, cap=10):
        r = self.r
        lb = t.lb or 0
        ub = t.ub
        if ub is None:
            return lb + r.choice([0, 0, 1, 2, 3, 5, cap])
        if t.ext and r.random() < 0.15:
            return ub + r.choice([1, 2, 5]) if r.random() < 0.7 or lb == 0 else lb - 1
        if r.random() < 0.3:
            return r.choice([lb, ub]) if ub - lb <= 4 * cap else lb
        return r.randint(lb, min(ub, lb + cap))

    def value(self, t, depth=0):
        r = self.r
        t = self.m.resolve(t)
        if isinstance(t, Boolean):
            return r.random() < 0.5
        if isinstance(t, Null):
            return None
        if isinstance(t, Integer):
            lb, ub = t.lb, t.ub
            if lb is not None and ub is not None:
                if t.ext and r.random() < 0.15:
                    return r.choice([lb - 1, ub + 1, ub + 1000, lb - 70000])
                return r.choice([lb, ub, r.randint(lb, ub), r.randint(lb, ub), r.randint(lb, ub)])
            base = r.choice([0, 1, 127, 128, 255, 256, 32767, 65536, r.randint(0, 1 << 20), r.randint(0, 1 << 40)])
            if lb is not None:
                return lb + base
            if ub is not None:
                return ub - base
            return base * r.choice([1, -1])
        if isinstance(t, Enumerated):
            names = list(t.root_sorted()) + list(t.ext_names())
            return r.choice(names)
        if isinstance(t, Real):
            return r.choice(REALS)
        if isinstance(t, BitString):
            n = self.size(t, 12)
            bits = ''.join(r.choice('01') for _ in range(n))
            if t.named:      # trailing zero bits are not significant with named bits: avoid the question
                lb = t.lb or 0
                bits = bits.rstrip('0')
                bits = bits.ljust(lb, '0')
            return bits
        if isinstance(t, OctetString):
            return bytes(r.randrange(256) for _ in range(self.size(t, 12)))
        if isinstance(t, OpenType):
            return bytes(r.randrange(256) for _ in range(r.randint(1, 6)))
        if isinstance(t, CharString):
            if t.kind == 'UTCTime':
                return '%02d%02d%02d%02d%02d%02dZ' % (r.randint(0, 99), r.randint(1, 12), r.randint(1, 28),
                                                      r.randint(0, 23), r.randint(0, 59), r.randint(0, 59))
            if t.kind == 'GeneralizedTime':
                return '%04d%02d%02d%02d%02d%02dZ' % (r.randint(1970, 2099), r.randint(1, 12), r.randint(1, 28),
                                                      r.randint(0, 23), r.randint(0, 59), r.randint(0, 59))
            cs = charset(t)
            return ''.join(r.choice(cs) for _ in range(self.size(t, 14)))
        if isinstance(t, ObjectIdentifier):
            return r.choice(OIDS)
        if isinstance(t, RelativeOid):
            return '.'.join(str(r.choice([0, 1, 127, 128, 16384, 99999])) for _ in range(r.randint(1, 5)))
        if isinstance(t, Sequence):      # also Set
            out = {}
            for f in t.all_fields():
                if f.optional and r.random() < 0.45:
                    continue
                if f.has_default and r.random() < 0.5:
                    continue
                out[f.name] = self.value(f.type, depth + 1)
            return out
        if isinstance(t, Choice):
            f = r.choice(t.root + t.ext_fields())
            return {f.name: self.value(f.type, depth + 1)}
        if isinstance(t, SequenceOf):    # also SetOf
            n = self.size(t, 4 if depth else 6)
            items = [self.value(t.elem, depth + 1) for _ in range(n)]
            if isinstance(t, SetOf):
                items = canonical_order(self.m, t.elem, items)
            return items
        raise TypeError(t)


def canonical_order(m, elem, items):
    """Order of 22.1: ascending encodings, compared as zero-padded bit strings."""
    enc = Encoder(m)
    keyed = []
    for x in items:
        w = Writer()
        enc.enc(elem, x, w, '')
        b = w.bits()
        keyed.append((b + '0' * (-len(b) % 8), x))
    width = max([len(k) for k, _ in keyed] or [0])
    keyed.sort(key=lambda kx: kx[0].ljust(width, '0'))
    return [x for _, x in keyed]
