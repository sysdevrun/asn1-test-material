#!/usr/bin/env python3
"""Oracle adapter for asn1tools (https://github.com/eerimoq/asn1tools)."""
import datetime
import math

import asn1tools

from common import CompileError, main
from refuper.asn1text import Renderer
from refuper.ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                        ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, OpenType)


class Skip(Exception):
    pass


def bits_to_native(v):
    pad = (-len(v)) % 8
    data = int(v + '0' * pad, 2).to_bytes((len(v) + pad) // 8, 'big') if v else b''
    return (data, len(v))


def parse_time(kind, s):
    if kind == 'UTCTime':
        return datetime.datetime.strptime(s, '%y%m%d%H%M%SZ').replace(tzinfo=datetime.timezone.utc)
    body = s[:-1]
    if '.' in body:
        main_part, frac = body.split('.')
        dt = datetime.datetime.strptime(main_part, '%Y%m%d%H%M%S')
        dt = dt.replace(microsecond=int(frac.ljust(6, '0')))
    else:
        dt = datetime.datetime.strptime(body, '%Y%m%d%H%M%S')
    return dt.replace(tzinfo=datetime.timezone.utc)


def format_time(kind, dt):
    if not isinstance(dt, datetime.datetime):
        return dt
    if dt.tzinfo is not None:
        dt = dt.astimezone(datetime.timezone.utc)
    if kind == 'UTCTime':
        return dt.strftime('%y%m%d%H%M%SZ')
    s = '%04d' % dt.year + dt.strftime('%m%d%H%M%S')
    if dt.microsecond:
        s += '.' + ('%06d' % dt.microsecond).rstrip('0')
    return s + 'Z'


class Asn1Tools:
    name = 'asn1tools'
    version = asn1tools.version.__version__

    def to_native(self, m, t, v):
        t = m.resolve(t)
        if isinstance(t, Real):
            if isinstance(v, str):
                return {'INF': math.inf, '-INF': -math.inf, 'NaN': math.nan, '-0': -0.0}[v]
            if isinstance(v, tuple):
                if v[0] == 'b10':
                    raise Skip('base 10 REAL values cannot be expressed (float API)')
                try:
                    f = math.ldexp(float(v[1]), v[2])
                except OverflowError:
                    raise Skip('REAL value outside the range of a double (float API)')
                if f == 0 or math.isinf(f) or int(f) != f and False:
                    raise Skip('REAL value outside the range of a double (float API)')
                num, den = f.as_integer_ratio()
                from common import norm_real
                if norm_real(f) != norm_real(v):
                    raise Skip('REAL value not exactly representable as a double (float API)')
                return f
            return float(v)
        if isinstance(t, BitString):
            return bits_to_native(v)
        if isinstance(t, CharString) and t.kind in ('UTCTime', 'GeneralizedTime'):
            return parse_time(t.kind, v)
        if isinstance(t, Sequence):
            return {f.name: self.to_native(m, f.type, v[f.name]) for f in t.all_fields() if f.name in v}
        if isinstance(t, Choice):
            (name, val), = v.items()
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return (name, self.to_native(m, f.type, val))
        if isinstance(t, SequenceOf):
            return [self.to_native(m, t.elem, x) for x in v]
        return v

    def from_native(self, m, t, v):
        t = m.resolve(t)
        if isinstance(t, BitString):
            data, n = v
            return ''.join(format(b, '08b') for b in data)[:n]
        if isinstance(t, (OctetString, OpenType)):
            return bytes(v)
        if isinstance(t, CharString) and t.kind in ('UTCTime', 'GeneralizedTime'):
            return format_time(t.kind, v)
        if isinstance(t, Sequence):
            return {f.name: self.from_native(m, f.type, v[f.name]) for f in t.all_fields() if f.name in v}
        if isinstance(t, Choice):
            name, val = v
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: self.from_native(m, f.type, val)}
        if isinstance(t, SequenceOf):
            return [self.from_native(m, t.elem, x) for x in v]
        return v

    def process_module(self, m):
        text = Renderer(m).module()
        try:
            spec = asn1tools.compile_string(text, 'uper')
        except Exception as e:
            raise CompileError('%s: %s' % (type(e).__name__, e))
        out = {}
        for vec in m.vectors:
            t = m.types[vec.type_name]
            r = {}
            if vec.kind in ('roundtrip', 'encode-reject'):
                try:
                    native = self.to_native(m, t, vec.value)
                    r['encode'] = ('ok', bytes(spec.encode(vec.type_name, native, check_constraints=True)))
                except Skip as e:
                    r['encode'] = ('skip', str(e))
                except RecursionError as e:
                    r['encode'] = ('error', 'RecursionError')
                except Exception as e:
                    r['encode'] = ('error', '%s: %s' % (type(e).__name__, e))
            if vec.kind in ('roundtrip', 'decode-only', 'reject'):
                try:
                    native = spec.decode(vec.type_name, vec.data, check_constraints=True)
                    try:
                        r['decode'] = ('ok', self.from_native(m, t, native))
                    except Exception as e:
                        r['decode'] = ('ok', native)
                except Exception as e:
                    r['decode'] = ('error', '%s: %s' % (type(e).__name__, e))
            out[vec.id] = r
        return out


if __name__ == '__main__':
    main(Asn1Tools)
