#!/usr/bin/env python3
"""Oracle adapter for pycrate (https://github.com/pycrate-org/pycrate)."""
import contextlib
import hashlib
import importlib.metadata
import importlib.util
import io
import os

from pycrate_asn1c.asnproc import compile_text, generate_modules, GLOBAL
from pycrate_asn1c.generator import PycrateGenerator

from common import CompileError, main, ROOT, norm_real
from refuper.asn1text import Renderer
from refuper.ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                        ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, OpenType)

BUILD = os.path.join(ROOT, '.build', 'pycrate')


class Skip(Exception):
    pass


class Pycrate:
    name = 'pycrate'
    version = importlib.metadata.version('pycrate')

    # -------------------------------------------------------------- values
    def to_native(self, m, t, v):
        t = m.resolve(t)
        if isinstance(t, Null):
            return 0
        if isinstance(t, Real):
            r = norm_real(v)
            if r == 'INF':
                return (1, None, None)
            if r == '-INF':
                return (-1, None, None)
            if r == 'NaN':
                return (0, None, None)
            if r == '-0':
                raise Skip('minus zero cannot be expressed in the value model of the tool')
            if r == 0:
                return (0, 10, 0)
            return (r[1], 10 if r[0] == 'b10' else 2, r[2])
        if isinstance(t, BitString):
            return (int(v, 2) if v else 0, len(v))
        if isinstance(t, OpenType):
            return ('_unk_004', v)
        if isinstance(t, CharString) and t.kind == 'UTCTime':
            return (v[0:2], v[2:4], v[4:6], v[6:8], v[8:10], v[10:12], 'Z')
        if isinstance(t, CharString) and t.kind == 'GeneralizedTime':
            body = v[:-1]
            frac = None
            if '.' in body:
                body, frac = body.split('.')
            return (body[0:4], body[4:6], body[6:8], body[8:10], body[10:12], body[12:14], frac, 'Z')
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            return tuple(int(x) for x in v.split('.'))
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
        if isinstance(t, Null):
            return None
        if isinstance(t, Real):
            if v[1] is None:
                return {1: 'INF', -1: '-INF', 0: 'NaN'}[v[0]]
            if v[0] == 0:
                return 0.0
            return ('b10' if v[1] == 10 else 'b2', v[0], v[2])
        if isinstance(t, BitString):
            if not (isinstance(v, tuple) and isinstance(v[0], int)):
                raise Skip('tool returns the contained value decoded instead of the bit string')
            return format(v[0], '0%db' % v[1]) if v[1] else ''
        if isinstance(t, OctetString):
            if not isinstance(v, (bytes, bytearray)):
                raise Skip('tool returns the contained value decoded instead of the octets')
            return bytes(v)
        if isinstance(t, OpenType):
            if isinstance(v, tuple) and isinstance(v[1], (bytes, bytearray)):
                return bytes(v[1])
            raise Skip('tool returns the open type value decoded')
        if isinstance(t, CharString) and t.kind == 'UTCTime':
            return ''.join(x for x in v[:6] if x is not None) + (v[6] or '')
        if isinstance(t, CharString) and t.kind == 'GeneralizedTime':
            s = ''.join(x for x in v[:6] if x is not None)
            if v[6] is not None:
                s += '.' + v[6]
            return s + (v[7] or '')
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            return '.'.join(str(x) for x in v)
        if isinstance(t, Sequence):
            return {f.name: self.from_native(m, f.type, v[f.name]) for f in t.all_fields() if f.name in v}
        if isinstance(t, Choice):
            name, val = v
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: self.from_native(m, f.type, val)}
        if isinstance(t, SequenceOf):
            return [self.from_native(m, t.elem, x) for x in v]
        return v

    # ------------------------------------------------------------- compile
    def compile(self, m):
        text = Renderer(m).module()
        key = hashlib.sha1(text.encode()).hexdigest()[:16]
        os.makedirs(BUILD, exist_ok=True)
        dest = os.path.join(BUILD, '%s_%s.py' % (m.name, key))
        if not os.path.exists(dest):
            GLOBAL.clear()
            log = io.StringIO()
            try:
                with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                    compile_text(text)
                    generate_modules(PycrateGenerator, dest)
            except BaseException as e:
                if isinstance(e, KeyboardInterrupt):
                    raise
                if os.path.exists(dest):
                    os.remove(dest)
                raise CompileError('%s: %s' % (type(e).__name__, e))
            finally:
                GLOBAL.clear()
        try:
            spec = importlib.util.spec_from_file_location('pycrate_gen_%s_%s' % (m.name, key), dest)
            mod = importlib.util.module_from_spec(spec)
            with contextlib.redirect_stdout(io.StringIO()):
                spec.loader.exec_module(mod)
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            raise CompileError('generated module does not load: %s: %s' % (type(e).__name__, e))
        return getattr(mod, m.name.replace('-', '_'))

    def process_module(self, m):
        cls = self.compile(m)
        out = {}
        for vec in m.vectors:
            t = m.types[vec.type_name]
            obj = getattr(cls, vec.type_name.replace('-', '_'))
            r = {}
            if vec.kind in ('roundtrip', 'encode-reject'):
                try:
                    native = self.to_native(m, t, vec.value)
                    with contextlib.redirect_stdout(io.StringIO()):
                        obj.set_val(native)
                        r['encode'] = ('ok', bytes(obj.to_uper()))
                except Skip as e:
                    r['encode'] = ('skip', str(e))
                except RecursionError:
                    r['encode'] = ('error', 'RecursionError')
                except Exception as e:
                    r['encode'] = ('error', '%s: %s' % (type(e).__name__, e))
            if vec.kind in ('roundtrip', 'decode-only', 'reject'):
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        obj.from_uper(vec.data)
                        native = obj.get_val()
                    try:
                        r['decode'] = ('ok', self.from_native(m, t, native))
                    except Skip as e:
                        r['decode'] = ('skip', str(e))
                except Exception as e:
                    r['decode'] = ('error', '%s: %s' % (type(e).__name__, e))
            out[vec.id] = r
        return out


if __name__ == '__main__':
    main(Pycrate)
