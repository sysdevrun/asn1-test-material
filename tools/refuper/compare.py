"""Comparison of abstract values (used by the self-checks and by the oracle driver)."""
import math

from .ir import Sequence, Choice, SequenceOf, SetOf, Real, BitString


def norm_real(v):
    """Canonical exact form of a REAL value."""
    if isinstance(v, str):
        return v
    if isinstance(v, tuple):
        kind, m, e = v
        if m == 0:
            return 0
        base = 10 if kind == 'b10' else 2
        while m % base == 0:
            m //= base
            e += 1
        return (kind, m, e)
    v = float(v)
    if math.isnan(v):
        return 'NaN'
    if math.isinf(v):
        return 'INF' if v > 0 else '-INF'
    if v == 0:
        return '-0' if math.copysign(1.0, v) < 0 else 0
    num, den = v.as_integer_ratio()
    return norm_real(('b2', num, -(den.bit_length() - 1)))


def normalize(m, t, v):
    """Type-directed normal form: DEFAULT components filled in, REAL values exact, SET OF sorted."""
    t = m.resolve(t)
    try:
        if isinstance(t, Real):
            return norm_real(v)
        if isinstance(t, BitString) and t.named and isinstance(v, str):
            return v.rstrip('0')        # X.680 22.7: with named bits, trailing 0 bits are not significant
        if isinstance(t, Sequence):
            out = {}
            for f in t.all_fields():
                if f.name in v:
                    out[f.name] = normalize(m, f.type, v[f.name])
                elif f.has_default:
                    out[f.name] = normalize(m, f.type, f.default)
            return out
        if isinstance(t, Choice):
            (name, val), = v.items()
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: normalize(m, f.type, val)}
        if isinstance(t, SequenceOf):
            items = [normalize(m, t.elem, x) for x in v]
            if isinstance(t, SetOf):        # a SET OF value has no order
                items.sort(key=repr)
            return items
        if isinstance(v, bytearray):
            return bytes(v)
    except Exception:
        return v
    return v


def same(m, t, a, b):
    return normalize(m, t, a) == normalize(m, t, b)
