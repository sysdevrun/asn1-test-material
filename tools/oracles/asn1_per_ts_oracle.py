#!/usr/bin/env python3
"""Oracle adapter for asn1-per-ts (https://github.com/sysdevrun/asn1-per-ts).

Install the library first (pinned version, into .build/asn1-per-ts/):

    sh tools/oracles/setup_asn1_per_ts.sh
    python tools/oracles/asn1_per_ts_oracle.py [--only REGEX --show]

How it works, per module (or per type when the driver retries type by type):

1. the ASN.1 text of the module is written to .build/asn1-per-ts/work/<Module>.asn;
2. one Node process (asn1_per_ts_driver.mjs) feeds it to the library's own ASN.1
   front-end, parseAsn1Module() + convertModuleToSchemaNodes(), which is what
   `npx asn1-per-ts schema` runs, and builds the codecs with createCodecs().  A failure
   of any of the three steps is a CompileError.  The SchemaNode registry the library
   derived is kept next to the .asn file (<Module>.schema.json) for inspection;
3. the same process encodes (codec.encodeToHex) and decodes (codec.decodeFromHex) every
   vector of the module and reports one result per vector.

Value representation of the library (dist/**/*.d.ts) versus the Python form of ir.py:

    BOOLEAN            boolean                         bool
    INTEGER            number (safe integers only)     int
    NULL               null                            None
    ENUMERATED         string                          str
    BIT STRING         {data: Uint8Array, bitLength}   str of '0'/'1'
    OCTET STRING       Uint8Array                      bytes
    character strings  string                          str
    OBJECT IDENTIFIER  string "1.2.840"                str
    SEQUENCE           object, absent = no property    dict
    CHOICE             {key, value}                    dict with one key
    SEQUENCE OF        array                           list

Python and Node exchange values as JSON files with a few tagged forms
({"$bytes": hex}, {"$bigint": decimal}, {"$number": "NaN"}, {"$undefined": true}).

Decisions worth knowing when reading the results:

* INTEGER values outside the safe-integer range of a JS number are handed over as
  BigInt.  The library refuses them itself ("INTEGER must be a whole number within
  2^53"), which is recorded as an encode error: its documented limitation, in its own
  words, rather than a 'skip' that would look like an adapter gap.
* Nothing is repaired: the bytes of encodeToHex are reported as they are (the complete
  encoding rule of X.691 11.1.3 is the library's business), and a decoded value that
  does not have the shape expected for the type is reported in its raw form.
* Some modules carry extra ASN.1 text (value assignments, information object classes)
  that the parser of the library does not accept, which makes it refuse every type of
  the module, including those that have nothing to do with that text.  When a module
  (in practice: one type, during the type-by-type retry) is refused, the adapter tries
  once more without the extra text, provided that no name defined there is used by
  the types at hand.  If that works the vectors are run, and the fact is recorded in
  .build/asn1-per-ts/work/without-extra.json; if not, the first refusal is reported.
* The driver compares decoded values after filling in DEFAULT components on both
  sides, so a decoder that leaves them out passes.  The README of the library says
  "DEFAULT fields are always present after decoding"; where a decoded value lacks one,
  the adapter notes it in .build/asn1-per-ts/work/observations.json (the outcome that
  goes to the driver is not changed).
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys

from common import CompileError, ROOT, HERE, main
from refuper.asn1text import Renderer
from refuper.ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                        ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, OpenType)

BUILD = os.path.join(ROOT, '.build', 'asn1-per-ts')
WORK = os.path.join(BUILD, 'work')
DRIVER = os.path.join(HERE, 'asn1_per_ts_driver.mjs')
PACKAGE_JSON = os.path.join(BUILD, 'node_modules', 'asn1-per-ts', 'package.json')
NODE = os.environ.get('NODE', 'node')

MAX_SAFE = 2 ** 53 - 1
#: seconds allowed for one Node process: start-up plus a budget per item
TIMEOUT_BASE = 60
TIMEOUT_PER_ITEM = 0.25

UNDEFINED = '<undefined>'


class Skip(Exception):
    pass


def installed_version():
    if not shutil.which(NODE):
        sys.exit('node is not available (set NODE to its path); asn1-per-ts needs Node >= 18')
    try:
        with open(PACKAGE_JSON) as f:
            return json.load(f)['version']
    except OSError:
        sys.exit('asn1-per-ts is not installed: run  sh tools/oracles/setup_asn1_per_ts.sh')


# --------------------------------------------------------- Python -> library
def bits_to_bytes(bits):
    pad = (-len(bits)) % 8
    return int(bits + '0' * pad, 2).to_bytes((len(bits) + pad) // 8, 'big') if bits else b''


def js_int(v):
    return v if -MAX_SAFE <= v <= MAX_SAFE else {'$bigint': str(v)}


def js_float(v):
    if v != v:
        return {'$number': 'NaN'}
    if v in (float('inf'), float('-inf')):
        return {'$number': 'Infinity' if v > 0 else '-Infinity'}
    if v == 0 and str(v).startswith('-'):
        return {'$number': '-0'}
    return v


def untyped(v):
    """Transport form of a value whose type is unknown (values outside the type)."""
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, int):
        return js_int(v)
    if isinstance(v, float):
        return js_float(v)
    if isinstance(v, (bytes, bytearray)):
        return {'$bytes': bytes(v).hex()}
    if isinstance(v, (list, tuple)):
        return [untyped(x) for x in v]
    if isinstance(v, dict):
        return {str(k): untyped(x) for k, x in v.items()}
    raise Skip('value of Python type %s cannot be expressed' % type(v).__name__)


def to_native(m, t, v):
    """Python form (ir.py) -> transport form of the value the library expects.

    Directed by the type, but tolerant of values that do not belong to the type
    (encode-reject vectors): those are passed on as faithfully as possible so that the
    library gets the chance to refuse them."""
    t = m.resolve(t)
    if isinstance(t, (Boolean, Null, Enumerated, ObjectIdentifier, RelativeOid, CharString)):
        return untyped(v)
    if isinstance(t, Integer):
        if isinstance(v, bool) or not isinstance(v, int):
            return untyped(v)
        return js_int(v)
    if isinstance(t, Real):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise Skip('REAL value %r cannot be expressed (no REAL in the library API)' % (v,))
        return js_float(float(v))
    if isinstance(t, BitString):
        if not isinstance(v, str) or v.strip('01'):
            return untyped(v)
        return {'data': {'$bytes': bits_to_bytes(v).hex()}, 'bitLength': len(v)}
    if isinstance(t, (OctetString, OpenType)):
        return untyped(v)
    if isinstance(t, Sequence):
        if not isinstance(v, dict):
            return untyped(v)
        types = {f.name: f.type for f in t.all_fields()}
        return {k: (to_native(m, types[k], x) if k in types else untyped(x)) for k, x in v.items()}
    if isinstance(t, Choice):
        if not isinstance(v, dict) or len(v) != 1:
            return untyped(v)
        (name, val), = v.items()
        types = {f.name: f.type for f in t.root + t.ext_fields()}
        return {'key': name, 'value': to_native(m, types[name], val) if name in types else untyped(val)}
    if isinstance(t, SequenceOf):
        if not isinstance(v, (list, tuple)):
            return untyped(v)
        return [to_native(m, t.elem, x) for x in v]
    raise Skip('IR kind %s is not known to the adapter' % (getattr(t, 'kind', None) or type(t).__name__))


# --------------------------------------------------------- library -> Python
def plain(v):
    """Transport form -> Python, without knowledge of the type."""
    if isinstance(v, list):
        return [plain(x) for x in v]
    if isinstance(v, dict):
        if len(v) == 1:
            (k, x), = v.items()
            if k == '$bytes' and isinstance(x, str):
                return bytes.fromhex(x)
            if k == '$bigint' and isinstance(x, str):
                return int(x)
            if k == '$number' and isinstance(x, str):
                return float(x.replace('Infinity', 'inf'))
            if k == '$undefined':
                return UNDEFINED
            if k == '$other':
                return '<%s>' % x
        return {k: plain(x) for k, x in v.items()}
    return v


class Shape(Exception):
    """The decoded value does not have the shape the library documents for the type."""


def typed(m, t, v, notes=None, path=''):
    """Library value (already through plain()) -> Python form of ir.py.

    `notes` collects observations that the comparison of the driver does not show: it
    treats an absent DEFAULT component as equal to its default value."""
    t = m.resolve(t)
    if isinstance(t, BitString):
        # {data: Uint8Array, bitLength: number}
        if not (isinstance(v, dict) and set(v) == {'data', 'bitLength'} and isinstance(v['data'], bytes)
                and isinstance(v['bitLength'], int) and not isinstance(v['bitLength'], bool)
                and 0 <= v['bitLength'] <= 8 * len(v['data'])):
            raise Shape()
        return ''.join(format(b, '08b') for b in v['data'])[:v['bitLength']]
    if isinstance(t, Sequence):
        if not isinstance(v, dict):
            raise Shape()
        types = {f.name: f.type for f in t.all_fields()}
        if notes is not None:
            root = {f.name for f in list(t.root) + list(t.root2)}
            for f in t.all_fields():
                if f.has_default and f.name not in v:
                    notes.append('%s%s: DEFAULT component (%s) absent from the decoded value'
                                 % (path, f.name, 'root' if f.name in root else 'extension addition'))
        return {k: (typed(m, types[k], x, notes, '%s%s.' % (path, k)) if k in types else x)
                for k, x in v.items()}
    if isinstance(t, Choice):
        # {key: string, value: unknown}
        if not (isinstance(v, dict) and set(v) == {'key', 'value'} and isinstance(v['key'], str)):
            raise Shape()
        types = {f.name: f.type for f in t.root + t.ext_fields()}
        if v['key'] not in types:
            raise Shape()
        return {v['key']: typed(m, types[v['key']], v['value'], notes, '%s%s.' % (path, v['key']))}
    if isinstance(t, SequenceOf):
        if not isinstance(v, list):
            raise Shape()
        return [typed(m, t.elem, x, notes, '%s%d.' % (path, i)) for i, x in enumerate(v)]
    # BOOLEAN, INTEGER, NULL, ENUMERATED, strings, OID, OCTET STRING, open type and any
    # kind this adapter does not know: the plain value is already the Python form
    return v


def from_native(m, t, v, notes=None):
    v = plain(v)
    found = []
    try:
        out = typed(m, t, v, found)
    except Exception:
        return v            # unexpected shape: report what the library returned
    if notes is not None:
        notes.extend(found)
    return out


# ------------------------------------------------- modules with extra text
def without_extra(m):
    """A copy of module m without its extra ASN.1 text, or None when that text matters.

    The extra text is a list of assignments ("name Type ::= value", "NAME ::= CLASS ...").
    It can be left out when none of the names it defines occurs in the types of m."""
    if not m.extra or any(name in m.hidden for name in m.types):
        return None
    defined = set()
    for line in m.extra.split('\n'):
        if '::=' not in line:
            continue
        head = re.match(r'\s*([A-Za-z][A-Za-z0-9-]*)(?![A-Za-z0-9-])', line)
        if not head or '::=' in line[:head.end()]:
            return None             # an assignment this simple scan does not understand
        defined.add(head.group(1))
    reduced = copy.copy(m)
    reduced.extra = ''
    try:
        text = Renderer(reduced).module()
    except Exception:
        return None
    body = text.split('BEGIN', 1)[1]
    for name in defined:
        if re.search(r'(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])' % re.escape(name), body):
            return None
    return reduced


# ------------------------------------------------------------------ adapter
class Asn1PerTs:
    name = 'asn1-per-ts'

    def __init__(self):
        self.version = installed_version()
        self.seen = set()
        self.without_extra = {}     # file stem -> the refusal that the extra text caused
        self.observations = {}      # vector id -> notes on the decoded value (see typed())
        os.makedirs(WORK, exist_ok=True)

    def _stem(self, m):
        """File stem of the build products: <Module>, or <Module>.<Type> for a retry."""
        names = sorted({v.type_name for v in m.vectors})
        if m.name in self.seen and len(names) == 1:
            return '%s.%s' % (m.name, names[0])
        self.seen.add(m.name)
        return m.name

    def _node(self, stem, items):
        """Run the Node driver over the items.  Returns (compile record, {i: result})."""
        work_path = os.path.join(WORK, stem + '.work.json')
        res_path = os.path.join(WORK, stem + '.results.jsonl')
        work = {'lib': BUILD, 'asn': os.path.join(WORK, stem + '.asn'),
                'schema': os.path.join(WORK, stem + '.schema.json'), 'items': items}
        with open(work_path, 'w') as f:
            json.dump(work, f)
        for stale in (res_path, work['schema']):
            if os.path.exists(stale):
                os.remove(stale)
        timeout = TIMEOUT_BASE + TIMEOUT_PER_ITEM * len(items)
        try:
            p = subprocess.run([NODE, DRIVER, work_path, res_path], capture_output=True, text=True,
                               errors='replace', timeout=timeout)
            failure = None if p.returncode == 0 else \
                'node exited with status %s: %s' % (p.returncode, ' '.join((p.stderr or '').split())[-300:])
        except subprocess.TimeoutExpired:
            failure = 'no answer after %d s (endless loop?)' % timeout
        compile_rec, results, done = None, {}, False
        if os.path.exists(res_path):
            with open(res_path, encoding='utf-8') as f:
                for line in f:
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        break               # truncated last line of a process that died
                    if 'compile' in rec:
                        compile_rec = rec
                    elif 'done' in rec:
                        done = True
                    else:
                        results[rec['i']] = rec
        if done:
            failure = None
        return compile_rec, results, failure

    def _run(self, stem, items):
        """All items through Node; a crash or hang is pinned on the item being processed
        and the remaining items are run in a fresh process."""
        results = {}
        pending = list(items)
        while True:
            compile_rec, got, failure = self._node(stem, pending)
            if compile_rec is None:
                raise RuntimeError('asn1-per-ts driver did not start: %s' % failure)
            if compile_rec.get('stage') == 'load':      # the library itself could not be imported
                raise RuntimeError('asn1-per-ts cannot be loaded: %s' % compile_rec.get('message'))
            if compile_rec['compile'] != 'ok':
                raise CompileError('%s: %s' % (compile_rec.get('stage'), compile_rec.get('message')))
            results.update(got)
            pending = [it for it in pending if it['i'] not in got]
            if failure is None or not pending:
                break
            culprit = pending.pop(0)
            results[culprit['i']] = {'i': culprit['i'], 'ok': False,
                                     'error': 'adapter: the node process died or hung on this item: ' + failure}
        return results

    def process_module(self, m):
        try:
            text = Renderer(m).module()
        except Exception as e:      # e.g. an IR node kind the renderer does not know yet
            reason = 'adapter: the module cannot be written as ASN.1 text (%s: %s)' % (type(e).__name__, e)
            phases = {'roundtrip': ('encode', 'decode'), 'encode-reject': ('encode',)}
            return {vec.id: {ph: ('skip', reason) for ph in phases.get(vec.kind, ('decode',))}
                    for vec in m.vectors}
        stem = self._stem(m)
        try:
            return self._process(m, stem, text)
        except CompileError as first:
            reduced = without_extra(m)
            if reduced is None:
                raise
            try:
                out = self._process(m, stem + '.without-extra', Renderer(reduced).module())
            except CompileError:
                raise first
            self.without_extra[stem] = str(first)
            with open(os.path.join(WORK, 'without-extra.json'), 'w') as f:
                json.dump(self.without_extra, f, indent=1, sort_keys=True)
            return out

    def _process(self, m, stem, text):
        with open(os.path.join(WORK, stem + '.asn'), 'w') as f:
            f.write(text)
        out, items, slots = {}, [], []
        for vec in m.vectors:
            t = m.types[vec.type_name]
            r = out[vec.id] = {}
            if vec.kind in ('roundtrip', 'encode-reject'):
                try:
                    native = to_native(m, t, vec.value)
                    json.dumps(native)
                    items.append({'i': len(items), 'type': vec.type_name, 'op': 'encode', 'value': native})
                    slots.append((vec, 'encode'))
                except Skip as e:
                    r['encode'] = ('skip', str(e))
                except Exception as e:
                    r['encode'] = ('skip', 'adapter cannot convert the value: %s: %s' % (type(e).__name__, e))
            if vec.kind in ('roundtrip', 'decode-only', 'reject'):
                items.append({'i': len(items), 'type': vec.type_name, 'op': 'decode', 'hex': vec.data.hex()})
                slots.append((vec, 'decode'))
        results = self._run(stem, items)
        for i, (vec, phase) in enumerate(slots):
            rec = results.get(i)
            if rec is None:
                outcome = ('error', 'adapter: no result returned by the driver')
            elif not rec['ok']:
                outcome = ('error', rec['error'])
            elif phase == 'encode':
                try:
                    outcome = ('ok', bytes.fromhex(rec['hex']))
                except ValueError:
                    outcome = ('error', 'encodeToHex returned something that is not hex: %r' % rec['hex'][:60])
            else:
                notes = []
                outcome = ('ok', from_native(m, m.types[vec.type_name], rec['value'], notes))
                if notes and vec.kind != 'reject':
                    self.observations[vec.id] = notes
            out[vec.id][phase] = outcome
        if self.observations:
            with open(os.path.join(WORK, 'observations.json'), 'w') as f:
                json.dump(self.observations, f, indent=1, sort_keys=True)
        return out


if __name__ == '__main__':
    main(Asn1PerTs)
