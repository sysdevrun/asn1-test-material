#!/usr/bin/env python3
"""Oracle adapter for the Erlang/OTP ASN.1 compiler (asn1ct, PER unaligned back end).

Install Erlang with tools/oracles/setup_erlang.sh, then

    python tools/oracles/erlang_oracle.py

How it works
------------
For each module the ASN.1 text is written to

    .build/erlang/<Module>/<hash of the text>/<Module>.asn1

and compiled there by erlang_driver.escript with ``asn1ct:compile(File, [uper, maps])``.
The hash makes the build directory specific to the (module, set of types) pair, because
the driver may ask for sub-modules that keep the module name; a directory that carries a
``compile.ok`` / ``compile.error`` stamp is reused, so unchanged modules are not
compiled again.  All vectors of a module run in ONE Erlang VM: values travel through
files in the Erlang external term format (erlang_etf.py), never through the command line.

asn1ct options
--------------
uper   PER unaligned.
maps   SEQUENCE and SET values are maps; an absent OPTIONAL component is a missing key
       and DEFAULT components are filled in by the decoder.  No records, hence no .hrl.
Nothing else: in particular no ``legacy_erlang_types`` / ``compact_bit_string`` /
``legacy_bit_string`` (BIT STRING is the native Erlang bitstring, OCTET STRING a binary),
no ``undec_rest`` (decode/2 ignores octets that follow the encoding, which is what a
plain caller of the generated code gets) and no ``no_ok_wrapper``.

Value mapping (Python form of ir.py  <->  Erlang term)
-----------------------------------------------------
BOOLEAN            bool                 true | false
NULL               None                 'NULL'
INTEGER            int                  integer; the decoder returns the atom of a named
                                        number, which is mapped back to its value
ENUMERATED         str                  atom; {asn1_enum, N} (unknown extension value) is
                                        reported as '$unknown-enumeration(N)'
REAL               see real_to_erl / real_from_erl
BIT STRING         '0101'               bitstring.  For a type with a NamedBitList the
                                        decoder returns a list of names and {bit, N}
                                        instead, see bits_from_erl for the convention
OCTET STRING       bytes                binary
open type          bytes                binary
UTF8String         str                  binary (UTF-8)
BMPString,         str                  list whose items are integers below 256 or
UniversalString                         {A, B, C, D} tuples (the four octets of UCS-4)
other strings      str                  list of character codes (Erlang string)
OBJECT IDENTIFIER  '1.2.840'            {1, 2, 840}   (RELATIVE-OID alike)
SEQUENCE / SET     dict                 map with atom keys
CHOICE             {alt: value}         {alt, Value}; {asn1_ExtAlt, Bin} (unknown extension
                                        alternative) is reported as
                                        {'$unknown-extension-alternative': bytes}
SEQUENCE/SET OF    list                 list
"""
import hashlib
import math
import os
import re
import shutil
import subprocess

from common import CompileError, ROOT, main, short
from refuper.asn1text import Renderer
from refuper.ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                        ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, OpenType)

import erlang_etf
from erlang_etf import Atom, Bits

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER = os.path.join(HERE, 'erlang_driver.escript')
BUILD = os.path.join(ROOT, '.build', 'erlang')

#: must describe ASN1_OPTIONS of erlang_driver.escript (part of the cache key)
ASN1_OPTIONS = '[uper, maps]'

#: seconds one Erlang VM may run (compilation of a module plus all its vectors)
VM_TIMEOUT = 3600


class Skip(Exception):
    """The value cannot be expressed through the Erlang API (or by this adapter)."""


class ConvError(Exception):
    """A decoded Erlang term has a shape the adapter does not know how to map."""


def erlang_version():
    try:
        out = subprocess.run(['escript', DRIVER, 'version'], capture_output=True, text=True, timeout=120)
        otp, erts, asn1 = out.stdout.split()
    except Exception as e:           # Erlang missing: every module will fail to compile
        return 'unavailable (%s)' % short(e, 80)
    full = otp
    try:
        root = subprocess.run(['erl', '-noshell', '-eval', 'io:format("~s", [code:root_dir()]), halt().'],
                              capture_output=True, text=True, timeout=120).stdout.strip()
        with open(os.path.join(root, 'releases', otp, 'OTP_VERSION')) as f:
            full = f.read().strip() or otp
    except Exception:
        pass
    return 'OTP %s (erts %s), asn1 %s' % (full, erts, asn1)


# ----------------------------------------------------------------------- REAL
def real_to_erl(v):
    """REAL -> Erlang.

    The asn1 application represents a REAL as {Mantissa, Base, Exponent} with base 2 or
    10, as a decimal string, or as 0 | 'PLUS-INFINITY' | 'MINUS-INFINITY' (the forms its
    decoders return).  Erlang floats are not accepted, so a Python float is passed as
    the exact {Mantissa, 2, Exponent} it stands for.  There is no term for NOT-A-NUMBER
    or minus zero."""
    if isinstance(v, str):
        if v == 'INF':
            return Atom('PLUS-INFINITY')
        if v == '-INF':
            return Atom('MINUS-INFINITY')
        if v == 'NaN':
            raise Skip('the Erlang mapping of REAL has no term for NOT-A-NUMBER')
        if v == '-0':
            raise Skip('the Erlang mapping of REAL has no term for minus zero')
        raise Skip('unknown REAL value %r' % (v,))
    if isinstance(v, tuple) and len(v) == 3 and v[0] in ('b2', 'b10'):
        if v[1] == 0:
            return 0
        return (v[1], 2 if v[0] == 'b2' else 10, v[2])
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Skip('unknown REAL value %r' % (v,))
    if isinstance(v, int):
        return (v, 2, 0) if v else 0
    if math.isnan(v):
        raise Skip('the Erlang mapping of REAL has no term for NOT-A-NUMBER')
    if math.isinf(v):
        return Atom('PLUS-INFINITY' if v > 0 else 'MINUS-INFINITY')
    if v == 0:
        if math.copysign(1.0, v) < 0:
            raise Skip('the Erlang mapping of REAL has no term for minus zero')
        return 0
    num, den = v.as_integer_ratio()                  # den is a power of two
    return (num, 2, -(den.bit_length() - 1))


NR = re.compile(r'^\s*([+-]?)(\d*)(?:[.,](\d*))?(?:[eE]([+-]?\d+))?\s*$')


def real_from_erl(x):
    if isinstance(x, Atom):
        if x == 'PLUS-INFINITY':
            return 'INF'
        if x == 'MINUS-INFINITY':
            return '-INF'
        if x == 'NOT-A-NUMBER':
            return 'NaN'
        raise ConvError('REAL: atom %s' % x)
    if isinstance(x, float):
        return x
    if isinstance(x, int):
        return ('b2', x, 0) if x else 0.0
    if isinstance(x, tuple) and len(x) == 3 and all(isinstance(i, int) for i in x):
        mant, base, exp = x
        if base == 2:
            return ('b2', mant, exp)
        if base == 10:
            return ('b10', mant, exp)
        if base in (8, 16):
            return ('b2', mant, exp * (3 if base == 8 else 4))
        raise ConvError('REAL: base %d' % base)
    if isinstance(x, (list, bytes)):
        # decimal encodings (ISO 6093 NR1/NR2/NR3) come back as the transmitted string
        try:
            s = bytes(x).decode('ascii')
        except (ValueError, TypeError, UnicodeDecodeError):
            raise ConvError('REAL: %r' % (x,))
        mo = NR.match(s)
        if not mo or not (mo.group(2) or mo.group(3)):
            raise ConvError('REAL: string %r' % s)
        sign, ip, frac, exp = mo.group(1), mo.group(2) or '', mo.group(3) or '', int(mo.group(4) or 0)
        mant = int(ip + frac)
        return ('b10', -mant if sign == '-' else mant, exp - len(frac))
    raise ConvError('REAL: %r' % (x,))


# ----------------------------------------------------------------- BIT STRING
def bits_from_erl(t, x):
    if isinstance(x, Bits):
        return str(x)
    if isinstance(x, bytes):
        return ''.join(format(b, '08b') for b in x)
    if isinstance(x, list):
        # Type with a NamedBitList: the decoder returns the list of the bits that are set,
        # by name, or as {bit, Position} when the position has no name.  The length of the
        # received bit string is lost.  Convention: report the shortest bit string that has
        # exactly these bits set, i.e. everything after the last 1 bit is dropped and no bit
        # set gives ''.  (X.680 22.7: trailing 0 bits carry no information for such types.)
        named = dict(getattr(t, 'named', None) or [])
        pos = set()
        for item in x:
            if isinstance(item, Atom) and item in named:
                pos.add(named[item])
            elif isinstance(item, tuple) and len(item) == 2 and item[0] == 'bit' and isinstance(item[1], int):
                pos.add(item[1])
            elif isinstance(item, int) and item in (0, 1) and all(i in (0, 1) for i in x):
                return ''.join(str(i) for i in x)        # legacy list of 0/1
            else:
                raise ConvError('BIT STRING: unknown list item %r' % (item,))
        if not pos:
            return ''
        return ''.join('1' if i in pos else '0' for i in range(max(pos) + 1))
    raise ConvError('BIT STRING: %r' % (x,))


# ---------------------------------------------------------- character strings
def chars_to_erl(t, v):
    if not isinstance(v, str):
        raise Skip('character string value of Python type %s' % type(v).__name__)
    if t.kind == 'UTF8String':
        try:
            return v.encode('utf-8')
        except UnicodeEncodeError:
            raise Skip('string is not encodable as UTF-8')
    if t.kind in ('BMPString', 'UniversalString'):
        return [c if c < 256 else (c >> 24, (c >> 16) & 255, (c >> 8) & 255, c & 255) for c in map(ord, v)]
    return [ord(c) for c in v]


def chars_from_erl(t, x):
    if t.kind == 'UTF8String':
        if isinstance(x, bytes):
            # invalid UTF-8 accepted by the decoder stays visible as lone surrogates
            return x.decode('utf-8', 'surrogateescape')
        if isinstance(x, list) and all(isinstance(c, int) for c in x):
            return ''.join(chr(c) for c in x)
        raise ConvError('UTF8String: %r' % (x,))
    if isinstance(x, list):
        out = []
        for c in x:
            if isinstance(c, int) and 0 <= c <= 0x10FFFF:
                out.append(chr(c))
            elif isinstance(c, tuple) and len(c) == 4 and all(isinstance(i, int) and 0 <= i < 256 for i in c) \
                    and (c[0] << 24 | c[1] << 16 | c[2] << 8 | c[3]) <= 0x10FFFF:
                out.append(chr(c[0] << 24 | c[1] << 16 | c[2] << 8 | c[3]))
            else:
                raise ConvError('%s: item %r' % (t.kind, c))
        return ''.join(out)
    if isinstance(x, bytes):
        return x.decode('latin-1')
    raise ConvError('%s: %r' % (t.kind, x))


def raw(x):
    """Type-less rendering of an Erlang term, for what the adapter cannot map."""
    if isinstance(x, (Atom, Bits)):
        return str(x)
    if isinstance(x, tuple):
        return tuple(raw(i) for i in x)
    if isinstance(x, list):
        return [raw(i) for i in x]
    if isinstance(x, dict):
        return {raw(k) if isinstance(k, (Atom, Bits, int, bytes)) else repr(k): raw(v) for k, v in x.items()}
    return x


class Erlang:
    name = 'erlang'

    def __init__(self):
        self.version = erlang_version()

    # ------------------------------------------------------ Python -> Erlang
    def to_erl(self, m, t, v):
        t = m.resolve(t)
        if isinstance(t, Boolean):
            if not isinstance(v, bool):
                raise Skip('BOOLEAN value of Python type %s' % type(v).__name__)
            return Atom('true' if v else 'false')
        if isinstance(t, Null):
            return Atom('NULL')
        if isinstance(t, Integer):
            if isinstance(v, bool) or not isinstance(v, int):
                raise Skip('INTEGER value of Python type %s' % type(v).__name__)
            return v
        if isinstance(t, Enumerated):
            if not isinstance(v, str):
                raise Skip('ENUMERATED value of Python type %s' % type(v).__name__)
            return Atom(v)
        if isinstance(t, Real):
            return real_to_erl(v)
        if isinstance(t, BitString):
            if not isinstance(v, str) or v.strip('01'):
                raise Skip('BIT STRING value %r' % (v,))
            return Bits(v)
        if isinstance(t, (OctetString, OpenType)):
            if not isinstance(v, (bytes, bytearray)):
                raise Skip('%s value of Python type %s' % (t.kind, type(v).__name__))
            return bytes(v)
        if isinstance(t, CharString):
            return chars_to_erl(t, v)
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            try:
                return tuple(int(arc) for arc in v.split('.')) if v else ()
            except (ValueError, AttributeError):
                raise Skip('%s value %r' % (t.kind, v))
        if isinstance(t, Sequence):
            if not isinstance(v, dict):
                raise Skip('%s value of Python type %s' % (t.kind, type(v).__name__))
            fields = {f.name: f for f in t.all_fields()}
            out = {}
            for name, val in v.items():
                if name not in fields:
                    raise Skip('component %r is not part of the type' % (name,))
                out[Atom(name)] = self.to_erl(m, fields[name].type, val)
            return out
        if isinstance(t, Choice):
            if not isinstance(v, dict) or len(v) != 1:
                raise Skip('CHOICE value %r' % (v,))
            (name, val), = v.items()
            fields = {f.name: f for f in t.root + t.ext_fields()}
            if name not in fields:
                raise Skip('alternative %r is not part of the type' % (name,))
            return (Atom(name), self.to_erl(m, fields[name].type, val))
        if isinstance(t, SequenceOf):
            if not isinstance(v, (list, tuple)):
                raise Skip('%s value of Python type %s' % (t.kind, type(v).__name__))
            return [self.to_erl(m, t.elem, x) for x in v]
        raise Skip('IR node %s is not supported by the Erlang adapter' % type(t).__name__)

    # ------------------------------------------------------ Erlang -> Python
    def from_erl(self, m, t, x):
        t = m.resolve(t)
        if isinstance(t, Boolean):
            if x == 'true' or x == 'false':
                return x == 'true'
            raise ConvError('BOOLEAN: %r' % (x,))
        if isinstance(t, Null):
            if x == 'NULL':
                return None
            raise ConvError('NULL: %r' % (x,))
        if isinstance(t, Integer):
            if isinstance(x, Atom):
                named = dict(getattr(t, 'named', None) or [])
                if x in named:
                    return named[x]
                raise ConvError('INTEGER: atom %s is not a named number known to the adapter' % x)
            if isinstance(x, int):
                return x
            raise ConvError('INTEGER: %r' % (x,))
        if isinstance(t, Enumerated):
            if isinstance(x, Atom):
                return str(x)
            if isinstance(x, tuple) and len(x) == 2 and x[0] == 'asn1_enum':
                return '$unknown-enumeration(%s)' % (x[1],)
            raise ConvError('ENUMERATED: %r' % (x,))
        if isinstance(t, Real):
            return real_from_erl(x)
        if isinstance(t, BitString):
            return bits_from_erl(t, x)
        if isinstance(t, (OctetString, OpenType)):
            if isinstance(x, bytes):
                return x
            raise ConvError('%s: %r' % (t.kind, x))
        if isinstance(t, CharString):
            return chars_from_erl(t, x)
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            if isinstance(x, tuple) and all(isinstance(i, int) for i in x):
                return '.'.join(str(i) for i in x)
            raise ConvError('%s: %r' % (t.kind, x))
        if isinstance(t, Sequence):
            if not isinstance(x, dict):
                raise ConvError('%s: %r' % (t.kind, x))
            fields = {f.name: f for f in t.all_fields()}
            out = {}
            for key, val in x.items():
                f = fields.get(key)
                if val == 'asn1_NOVALUE' and isinstance(val, Atom):
                    continue                                   # absent OPTIONAL component
                if f is None:
                    out[str(key)] = raw(val)                   # not hidden: shows as a mismatch
                elif val == 'asn1_DEFAULT' and isinstance(val, Atom) and f.has_default:
                    out[f.name] = Renderer(m).fill_defaults(f.type, f.default)
                else:
                    out[f.name] = self.from_erl(m, f.type, val)
            return out
        if isinstance(t, Choice):
            if not (isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], Atom)):
                raise ConvError('CHOICE: %r' % (x,))
            name, val = x
            if name == 'asn1_ExtAlt':
                return {'$unknown-extension-alternative': val}
            fields = {f.name: f for f in t.root + t.ext_fields()}
            if name not in fields:
                raise ConvError('CHOICE: alternative %s' % name)
            return {str(name): self.from_erl(m, fields[name].type, val)}
        if isinstance(t, SequenceOf):
            if not isinstance(x, list):
                raise ConvError('%s: %r' % (t.kind, x))
            return [self.from_erl(m, t.elem, i) for i in x]
        raise ConvError('IR node %s is not supported by the Erlang adapter' % type(t).__name__)

    # ----------------------------------------------------------------- build
    def prepare(self, m):
        """Write the module text to its build directory; returns (dir, compile needed)."""
        try:
            text = Renderer(m).module()
        except Exception as e:
            raise CompileError('adapter: cannot render the module: %s: %s' % (type(e).__name__, e))
        if not re.match(r'^[A-Za-z][A-Za-z0-9-]*$', m.name):
            raise CompileError('adapter: module name %r' % (m.name,))
        key = hashlib.sha1(('%s\n%s\n%s' % (self.version, ASN1_OPTIONS, text)).encode('utf-8')).hexdigest()[:16]
        d = os.path.join(BUILD, m.name, key)
        if os.path.exists(os.path.join(d, 'compile.error')):
            with open(os.path.join(d, 'compile.error'), encoding='utf-8') as f:
                raise CompileError(f.read())
        if os.path.exists(os.path.join(d, 'compile.ok')):
            return d, False
        if os.path.isdir(d):
            shutil.rmtree(d)                      # left over from an interrupted run
        os.makedirs(d)
        with open(os.path.join(d, m.name + '.asn1'), 'w', encoding='utf-8') as f:
            f.write(text)
        return d, True

    def run_vm(self, m, d, compile_needed, jobs):
        """One Erlang VM: compile if needed, then run the jobs.  Returns the result list,
        raises CompileError, or returns None when the VM did not deliver a result."""
        tag = '%d' % os.getpid()
        work = os.path.join(d, 'work-%s.etf' % tag)
        result = os.path.join(d, 'result-%s.etf' % tag)
        with open(work, 'wb') as f:
            f.write(erlang_etf.dumps(jobs))
        if os.path.exists(result):
            os.remove(result)
        cmd = ['escript', DRIVER, 'process', os.path.join(d, m.name + '.asn1'), d, m.name,
               'compile' if compile_needed else 'nocompile', work, result]
        failure = None
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=VM_TIMEOUT,
                                  cwd=d)
            output = proc.stdout.decode('utf-8', 'replace')
            if proc.returncode != 0:
                failure = 'exit status %d: %s' % (proc.returncode, short(output, 200))
        except subprocess.TimeoutExpired:
            failure, output = 'no result after %d s' % VM_TIMEOUT, ''
        except OSError as e:
            raise CompileError('cannot run escript (is Erlang installed? see setup_erlang.sh): %s' % e)
        res = None
        try:
            if os.path.exists(result):
                with open(result, 'rb') as f:
                    res = erlang_etf.loads(f.read())
        except Exception as e:
            failure = failure or 'unreadable result file: %s' % e
        finally:
            for p in (work, result):
                if os.path.exists(p):
                    os.remove(p)
        if isinstance(res, tuple) and len(res) == 2 and res[0] == 'compile_error':
            # what asn1ct printed is the readable part; the returned term follows
            msg = ' '.join(output.split())
            term = res[1].decode('utf-8', 'replace')
            msg = short('%s | %s' % (msg, term) if msg else term, 1500)
            with open(os.path.join(d, 'compile.error'), 'w', encoding='utf-8') as f:
                f.write(msg)
            raise CompileError(msg)
        if isinstance(res, tuple) and len(res) == 2 and res[0] == 'ok':
            if compile_needed:
                with open(os.path.join(d, 'compile.ok'), 'w', encoding='utf-8') as f:
                    f.write(output)
            return res[1]
        self.vm_failure = failure or 'no result file; output: %s' % short(output, 200)
        if compile_needed and os.path.exists(os.path.join(d, m.name + '.beam')):
            # compilation went through, the failure happened while running vectors
            with open(os.path.join(d, 'compile.ok'), 'w', encoding='utf-8') as f:
                f.write(output)
        return None

    def run_jobs(self, m, d, compile_needed, jobs):
        """Run jobs in one VM; if the VM dies, bisect to isolate the vectors at fault."""
        res = self.run_vm(m, d, compile_needed, jobs)
        if res is not None:
            return {r[0]: r for r in res}
        if compile_needed and not os.path.exists(os.path.join(d, 'compile.ok')):
            raise CompileError('asn1ct did not finish: %s' % self.vm_failure)
        if len(jobs) <= 1:
            msg = 'Erlang VM failed: %s' % self.vm_failure
            return {j[0]: (j[0], 'none' if j[2] == 'none' else (Atom('error'), msg.encode()),
                           'none' if j[3] == 'none' else (Atom('error'), msg.encode())) for j in jobs}
        half = len(jobs) // 2
        out = self.run_jobs(m, d, False, jobs[:half])
        out.update(self.run_jobs(m, d, False, jobs[half:]))
        return out

    # ------------------------------------------------------------- interface
    def process_module(self, m):
        d, compile_needed = self.prepare(m)
        out = {}
        jobs = []
        for vec in m.vectors:
            t = m.types[vec.type_name]
            r = out[vec.id] = {}
            enc = dec = Atom('none')
            if vec.kind in ('roundtrip', 'encode-reject'):
                try:
                    enc = (Atom('value'), self.to_erl(m, t, vec.value))
                    erlang_etf.dumps(enc)
                except Skip as e:
                    enc = Atom('none')
                    r['encode'] = ('skip', str(e))
                except Exception as e:      # value of an unexpected shape: not expressible
                    enc = Atom('none')
                    r['encode'] = ('skip', 'adapter: cannot convert the value: %s: %s' % (type(e).__name__, e))
            if vec.kind in ('roundtrip', 'decode-only', 'reject'):
                dec = (Atom('bytes'), bytes(vec.data))
            jobs.append((vec.id.encode('utf-8'), Atom(vec.type_name), enc, dec))
        results = self.run_jobs(m, d, compile_needed, jobs)
        for vec in m.vectors:
            t = m.types[vec.type_name]
            r = out[vec.id]
            res = results.get(vec.id.encode('utf-8'))
            if res is None:
                continue
            _, enc, dec = res
            if isinstance(enc, tuple):
                if enc[0] == 'ok':
                    r['encode'] = ('ok', bytes(enc[1]))
                else:
                    r['encode'] = ('error', enc[1].decode('utf-8', 'replace'))
            if isinstance(dec, tuple):
                if dec[0] == 'ok':
                    try:
                        r['decode'] = ('ok', self.from_erl(m, t, dec[1]))
                    except Exception as e:
                        if vec.kind == 'reject':
                            # the decoder accepted the data, whatever the shape of the term
                            r['decode'] = ('ok', raw(dec[1]))
                        else:
                            r['decode'] = ('skip', 'adapter: cannot map the decoded term: %s: %s; term %s'
                                           % (type(e).__name__, e, short(repr(raw(dec[1])), 150)))
                else:
                    r['decode'] = ('error', dec[1].decode('utf-8', 'replace'))
        return out


if __name__ == '__main__':
    main(Erlang)
