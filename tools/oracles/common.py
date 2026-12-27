"""Shared driver for the oracle adapters.

An adapter is a class with:

    name, version
    process_module(module) -> {vector_id: {'encode': outcome, 'decode': outcome}}

where an outcome is one of

    ('ok', bytes)        for encode      ('ok', value)  for decode (Python form of ir.py)
    ('error', message)   the tool refused / crashed
    ('skip', reason)     the adapter cannot express the value in the tool's API

``process_module`` raises CompileError when the tool cannot compile the schema.
The driver compares outcomes with the reference and writes results/<tool>.json.
"""
import copy
import json
import math
import os
import re
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from refuper.dsl import load_cases                      # noqa: E402
from refuper.asn1text import Renderer                   # noqa: E402
from refuper.ir import (Ref, Sequence, Choice, SequenceOf, Real, Group, Type)   # noqa: E402


class CompileError(Exception):
    pass


def short(msg, n=300):
    msg = ' '.join(str(msg).split())
    return msg if len(msg) <= n else msg[:n] + '...'


# ---------------------------------------------------------------- comparison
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
    """Type-directed normalisation so that equal abstract values compare equal."""
    t = m.resolve(t)
    try:
        if isinstance(t, Real):
            return norm_real(v)
        if isinstance(t, Sequence):
            return {f.name: normalize(m, f.type, v[f.name]) for f in t.all_fields() if f.name in v}
        if isinstance(t, Choice):
            (name, val), = v.items()
            f = [f for f in t.root + t.ext_fields() if f.name == name][0]
            return {name: normalize(m, f.type, val)}
        if isinstance(t, SequenceOf):
            return [normalize(m, t.elem, x) for x in v]
        if isinstance(v, bytearray):
            return bytes(v)
    except Exception:
        return v
    return v


def brief(v, n=200):
    s = repr(v)
    return s if len(s) <= n else s[:n] + '...'


# ------------------------------------------------------------ module splitting
def _refs(m, t, acc):
    if isinstance(t, Ref):
        if t.name not in acc:
            acc.add(t.name)
            _refs(m, m.types[t.name], acc)
        return
    if t.asn1:
        for name in m.types:
            if name not in acc and re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(name), t.asn1):
                acc.add(name)
                _refs(m, m.types[name], acc)
    for attr in ('root', 'root2', 'ext'):
        items = getattr(t, attr, None)
        for f in items if isinstance(items, list) else []:
            for g in (f.fields if isinstance(f, Group) else [f]):
                if hasattr(g, 'type') and isinstance(g.type, Type):
                    _refs(m, g.type, acc)
    if getattr(t, 'elem', None) is not None:
        _refs(m, t.elem, acc)


def submodule(m, type_name):
    """A copy of module m reduced to one type and what it refers to."""
    acc = {type_name}
    _refs(m, m.types[type_name], acc)
    if m.extra:
        for name in m.types:
            if re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(name), m.extra):
                acc.add(name)
                _refs(m, m.types[name], acc)
    sub = copy.copy(m)
    sub.types = {k: v for k, v in m.types.items() if k in acc}
    sub.vectors = [v for v in m.vectors if v.type_name == type_name]
    return sub


# ------------------------------------------------------------------- driver
def classify(m, vec, out):
    """Turn raw adapter outcomes into the result record of one vector."""
    t = m.types[vec.type_name]
    res = {}
    enc = out.get('encode')
    dec = out.get('decode')
    if vec.kind in ('roundtrip', 'encode-reject') and enc is not None:
        st, val = enc
        if st == 'skip':
            res['encode'] = {'status': 'skip', 'detail': short(val)}
        elif vec.kind == 'encode-reject':
            if st == 'error':
                res['encode'] = {'status': 'ok', 'detail': short(val, 120)}
            else:
                res['encode'] = {'status': 'accepted', 'got': val.hex().upper()[:200]}
        elif st == 'error':
            res['encode'] = {'status': 'error', 'detail': short(val)}
        elif bytes(val) == vec.data:
            res['encode'] = {'status': 'ok'}
        else:
            h = bytes(val).hex().upper()
            res['encode'] = {'status': 'mismatch', 'got': h if len(h) <= 400 else h[:400] + '...'}
    if vec.kind in ('roundtrip', 'decode-only', 'reject') and dec is not None:
        st, val = dec
        if st == 'skip':
            res['decode'] = {'status': 'skip', 'detail': short(val)}
        elif vec.kind == 'reject':
            if st == 'error':
                res['decode'] = {'status': 'ok', 'detail': short(val, 120)}
            else:
                res['decode'] = {'status': 'accepted', 'got': brief(val)}
        elif st == 'error':
            res['decode'] = {'status': 'error', 'detail': short(val)}
        else:
            if normalize(m, t, val) == normalize(m, t, vec.expected):
                res['decode'] = {'status': 'ok'}
            else:
                res['decode'] = {'status': 'mismatch', 'got': brief(val)}
    return res


def run(adapter, only=None, quiet=False):
    mods = load_cases()
    results = {'tool': adapter.name, 'version': adapter.version, 'modules': {}, 'vectors': {}}
    t0 = time.time()
    for m in mods:
        if only and not re.search(only, m.name):
            continue
        try:
            out = adapter.process_module(m)
            results['modules'][m.name] = {'compile': 'ok'}
            for vec in m.vectors:
                results['vectors'][vec.id] = classify(m, vec, out.get(vec.id, {}))
        except CompileError as e:
            # the whole module is refused: retry type by type to find out what is at fault
            results['modules'][m.name] = {'compile': 'error', 'detail': short(e)}
            for tn in m.types:
                sub = submodule(m, tn)
                if not sub.vectors:
                    continue
                try:
                    out = adapter.process_module(sub)
                    for vec in sub.vectors:
                        results['vectors'][vec.id] = classify(m, vec, out.get(vec.id, {}))
                except CompileError as e2:
                    for vec in sub.vectors:
                        results['vectors'][vec.id] = {'compile': {'status': 'error', 'detail': short(e2)}}
                except Exception as e2:        # adapter bug: keep going, but make it visible
                    for vec in sub.vectors:
                        results['vectors'][vec.id] = {'adapter': {'status': 'crash', 'detail': short(e2)}}
        except Exception as e:
            traceback.print_exc()
            results['modules'][m.name] = {'compile': 'adapter-crash', 'detail': short(e)}
            for vec in m.vectors:
                results['vectors'][vec.id] = {'adapter': {'status': 'crash', 'detail': short(e)}}
        if not quiet:
            print('%-32s %s' % (m.name, results['modules'][m.name]['compile']), flush=True)
    results['seconds'] = round(time.time() - t0, 1)
    if not only:
        os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
        with open(os.path.join(ROOT, 'results', adapter.name + '.json'), 'w') as f:
            json.dump(results, f, indent=1, sort_keys=True)
            f.write('\n')
    summarize(results)
    return results


def summarize(results):
    count = {}
    for vid, r in results['vectors'].items():
        for phase, d in r.items():
            key = '%s:%s' % (phase, d['status'])
            count[key] = count.get(key, 0) + 1
    print('%s %s: %s' % (results['tool'], results['version'],
                         ', '.join('%s=%d' % kv for kv in sorted(count.items()))))


def main(adapter_cls):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', help='regular expression on module names (results are not saved)')
    ap.add_argument('--show', action='store_true', help='print every non-ok vector')
    a = ap.parse_args()
    res = run(adapter_cls(), only=a.only)
    if a.show:
        for vid, r in sorted(res['vectors'].items()):
            for phase, d in r.items():
                if d['status'] not in ('ok',):
                    print(' ', vid, phase, d)
