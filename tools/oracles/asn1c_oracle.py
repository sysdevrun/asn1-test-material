#!/usr/bin/env python3
"""Oracle adapter for asn1c (the maintained fork https://github.com/mouse07410/asn1c).

Install the compiler first with ``tools/oracles/setup_asn1c.sh``.

How a module is processed
-------------------------
1. The ASN.1 text of the module is compiled with ``asn1c -fcompound-names -fwide-types
   -pdu=all`` (UPER, XER and BER support only, see FLAVORS).  ``-fwide-types`` makes
   asn1c use INTEGER_t / REAL_t instead of ``long`` / ``double`` wherever the constraints
   do not guarantee that a ``long`` is enough: the configuration that can hold every
   value of the corpus.
2. The generated C files are compiled and linked with ``asn1c_driver.c`` and a library
   made once from asn1c's skeleton files.
3. All vectors of the module are run by ONE invocation of that program.  Values are
   exchanged as XER, asn1c's own textual value format:

     encode:  Python value -> XER text -> xer_decode() -> constraint check
              -> asn_encode_to_new_buffer(ATS_UNALIGNED_BASIC_PER)
     decode:  asn_decode(ATS_UNALIGNED_BASIC_PER) -> constraint check
              -> xer_encode() -> XER text -> Python value (DEFAULTs filled in from the IR)

   The driver replaces two XER details so that the exchange is exact (asn1c_driver.c):
   character strings travel as the hex dump of the octets in the C structure, and a
   REAL_t is dumped as its X.690 contents octets rather than through a C double.

What is reported as what
------------------------
* ``skip``: the value cannot be put into asn1c's C structures: the API has no way to
  express it (REAL in base 10 or beyond a double, OBJECT IDENTIFIER arcs above 32 bits),
  the XER decoder refuses it (e.g. a missing mandatory component), or the structure does
  not echo the same value back.  Not a statement about asn1c's PER codec.
* ``error``: asn1c refused: the constraint check failed, the UPER encoder/decoder
  failed, the decoded value cannot be read back (xer_encode fails), the program crashed,
  or fewer octets were consumed than supplied.
* asn1c's PER codec does not validate values by itself (it only enforces the bounds it
  needs for encoding); the documented practice is to call the constraint checker before
  encoding and after decoding.  The generated checks, however, do not let values outside
  the root of an extensible constraint through, which would hide the codec's behaviour on
  every extension value.  The adapter therefore runs the codec alone by default.  With
  ASN1C_CHECK=1 it calls asn_check_constraints_with_syntax(..., ATS_UNALIGNED_BASIC_PER)
  before encoding and asn_check_decoded_constraints() after decoding; when a check fails
  the message also tells what the codec alone produced.

Environment: ASN1C_FLAVOR=native|strict selects another configuration and ASN1C_CHECK=1
adds the constraint checker; the result name then gets a suffix (asn1c-native,
asn1c-strict, asn1c-check).  Build products are cached in .build/asn1c/ and rebuilt when
the ASN.1 text, the flags, the driver or the compiler change.
"""
import decimal
import hashlib
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from common import CompileError, ROOT, main, norm_real, normalize, short
from refuper.asn1text import Renderer
from refuper.ir import (Boolean, Null, Integer, Enumerated, Real, BitString, OctetString, CharString,
                        ObjectIdentifier, RelativeOid, Sequence, Choice, SequenceOf, OpenType)

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, '.build', 'asn1c')
ASN1C = os.environ.get('ASN1C') or os.path.join(BUILD, 'install', 'bin', 'asn1c')
DRIVER_C = os.path.join(HERE, 'asn1c_driver.c')
JOBS = os.cpu_count() or 4

COMMON_FLAGS = ['-fcompound-names', '-no-gen-OER', '-no-gen-APER', '-no-gen-CBOR', '-no-gen-JER',
                '-no-gen-random-fill', '-pdu=all']
COMMON_CFLAGS = ['-O1', '-w', '-DASN_DISABLE_OER_SUPPORT', '-DASN_DISABLE_APER_SUPPORT',
                 '-DASN_DISABLE_RFILL_SUPPORT', '-DASN_DISABLE_JER_SUPPORT', '-DASN_DISABLE_CBOR_SUPPORT',
                 '-DASN_PDU_COLLECTION']
#: flavor -> (suffix of the result name, extra asn1c flags, extra C flags)
FLAVORS = {
    'wide': ('', ['-fwide-types'], []),
    'native': ('-native', [], []),
    'strict': ('-strict', ['-fwide-types', '--strict-mode'], ['-DASN_STRICT_MODE=1']),
}
SKIP_SKELETON = re.compile(r'(_jer|_oer|_aper|_cbor|_rfill)\.c$|^(jer|oer|aper|cbor)_|^converter-example|'
                           r'^asn_random_fill')


class Skip(Exception):
    pass


def run(cmd, cwd=None, timeout=600):
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                          errors='replace')


def sha(*parts):
    h = hashlib.sha1()
    for p in parts:
        h.update(p.encode() if isinstance(p, str) else p)
        h.update(b'\0')
    return h.hexdigest()


def compile_c(sources, cflags, cwd):
    """Compile C files to objects in cwd, JOBS compiler processes at a time."""
    if not sources:
        return
    chunks = [sources[i::JOBS] for i in range(JOBS)]
    with ThreadPoolExecutor(JOBS) as pool:
        procs = list(pool.map(lambda c: run(['gcc'] + cflags + ['-c'] + c, cwd=cwd) if c else None, chunks))
    for p in procs:
        if p is not None and p.returncode != 0:
            errs = [ln for ln in p.stdout.splitlines() if 'error' in ln] or p.stdout.splitlines()
            raise CompileError('C compiler: ' + ' | '.join(errs[:3]))


# ------------------------------------------------------------------ REAL contents
def real_from_contents(b):
    """X.690 8.5 contents octets (what REAL_t holds) -> exact value in the form of ir.py."""
    if not b:
        return 0.0
    first = b[0]
    if first & 0x80:
        sign = -1 if first & 0x40 else 1
        base_bits = {0: 1, 1: 3, 2: 4}.get((first >> 4) & 3)
        if base_bits is None:
            return ('raw', b.hex())
        scale = (first >> 2) & 3
        if first & 3 == 3:
            n = b[1]
            rest = b[2:]
        else:
            n = (first & 3) + 1
            rest = b[1:]
        if len(rest) < n:
            return ('raw', b.hex())
        exponent = int.from_bytes(rest[:n], 'big', signed=True)
        mantissa = int.from_bytes(rest[n:], 'big')
        return ('b2', sign * mantissa, scale + exponent * base_bits)
    if first & 0x40:
        return {0x40: 'INF', 0x41: '-INF', 0x42: 'NaN', 0x43: '-0'}.get(first, ('raw', b.hex()))
    try:
        d = decimal.Decimal(b[1:].decode('ascii').strip().replace(',', '.'))
        if not d.is_finite():
            return ('raw', b.hex())
        sign, digits, exp = d.as_tuple()
        mant = int(''.join(map(str, digits)) or '0')
        return ('b10', -mant if sign else mant, exp)
    except Exception:
        return ('raw', b.hex())


SINGLE_OCTET = 'latin-1'
OID_ARC_MAX = 2 ** 32 - 1      # asn_oid_arc_t is uint32_t


def string_octets(kind, s):
    """The octets asn1c keeps in the OCTET_STRING_t of a character string."""
    if not isinstance(s, str):
        raise Skip('not a character string value')
    if kind == 'BMPString':
        if any(ord(c) > 0xFFFF for c in s):
            raise Skip('a character above U+FFFF cannot be stored in the UCS-2 buffer of BMPString_t')
        return b''.join(ord(c).to_bytes(2, 'big') for c in s)
    if kind == 'UniversalString':
        return b''.join(ord(c).to_bytes(4, 'big') for c in s)
    if kind == 'UTF8String':
        return s.encode('utf-8', 'surrogatepass')
    if any(ord(c) > 0xFF for c in s):
        raise Skip('a character above U+00FF cannot be stored in a one-octet-per-character %s' % kind)
    return s.encode(SINGLE_OCTET)


def string_from_octets(kind, b):
    try:
        if kind == 'BMPString':
            if len(b) % 2:
                return b
            return ''.join(chr(int.from_bytes(b[i:i + 2], 'big')) for i in range(0, len(b), 2))
        if kind == 'UniversalString':
            if len(b) % 4:
                return b
            return ''.join(chr(int.from_bytes(b[i:i + 4], 'big')) for i in range(0, len(b), 4))
        if kind == 'UTF8String':
            return b.decode('utf-8', 'surrogatepass')
        return b.decode(SINGLE_OCTET)
    except (UnicodeDecodeError, ValueError, OverflowError):
        return b


def hexs(b):
    return bytes(b).hex().upper()


def unhex(s):
    return b'' if s == '-' else bytes.fromhex(s)


class Build:
    """A compiled module: the driver program and the description of its type descriptors."""

    def __init__(self, exe, desc_text, workdir):
        self.exe = exe
        self.dir = workdir
        self.nodes = {}       # pointer -> {'name', 'xml', 'members': [(name, pointer)]}
        self.pdus = {}        # type name -> pointer
        for line in desc_text.splitlines():
            f = line.split('\t')
            if f[0] == 'T':
                self.nodes[f[1]] = {'name': f[2], 'xml': f[3], 'members': []}
            elif f[0] == 'M':
                self.nodes[f[1]]['members'].append((f[3], f[4]))
            elif f[0] == 'P':
                self.pdus.setdefault(f[2], f[1])


class Asn1c:
    def __init__(self):
        flavor = os.environ.get('ASN1C_FLAVOR', 'wide')
        suffix, flags, cflags = FLAVORS[flavor]
        self.flavor = flavor
        self.name = 'asn1c' + suffix
        # Default: the PER codec alone.  ASN1C_CHECK=1 adds the generated constraint checker
        # (results saved as asn1c-check).  The driver reads ASN1C_NO_CHECK from the environment.
        if os.environ.get('ASN1C_CHECK'):
            os.environ.pop('ASN1C_NO_CHECK', None)
            self.name += '-check'
        else:
            os.environ['ASN1C_NO_CHECK'] = '1'
        self.flags = COMMON_FLAGS + flags
        self.cflags = COMMON_CFLAGS + cflags
        if not os.path.exists(ASN1C):
            sys.exit('asn1c not found at %s: run tools/oracles/setup_asn1c.sh first' % ASN1C)
        out = run([ASN1C, '-h']).stdout
        mo = re.search(r'ASN\.1 Compiler, (\S+)', out)
        self.version = mo.group(1) if mo else 'unknown'
        mo = re.search(r'Default is "([^"]+)"', out)
        self.skeletons = mo.group(1) if mo else os.path.join(os.path.dirname(os.path.dirname(ASN1C)),
                                                             'share', 'asn1c')
        commit = os.path.join(BUILD, 'install', 'COMMIT')
        if os.path.exists(commit):
            self.version = 'mouse07410/asn1c vlm_master %s (%s)' % (open(commit).read().strip()[:12], self.version)
        with open(DRIVER_C, 'rb') as f:
            self.driver_src = f.read()
        self.key = sha(self.version, ' '.join(self.flags), ' '.join(self.cflags), self.driver_src)
        self.skel = None

    # ------------------------------------------------------------- building
    def skeleton_library(self):
        """libskel.a + driver.o, built once per (asn1c version, flags, driver source)."""
        if self.skel:
            return self.skel
        d = os.path.join(BUILD, 'skel-%s-%s' % (self.flavor, self.key[:10]))
        if not os.path.exists(os.path.join(d, 'ok')):
            for old in os.listdir(BUILD):       # libraries of earlier driver/compiler versions
                if old.startswith('skel-%s-' % self.flavor):
                    shutil.rmtree(os.path.join(BUILD, old), ignore_errors=True)
            os.makedirs(d)
            srcs = [os.path.join(self.skeletons, f) for f in sorted(os.listdir(self.skeletons))
                    if f.endswith('.c') and not SKIP_SKELETON.search(f)]
            try:
                compile_c(srcs + [DRIVER_C], self.cflags + ['-I', self.skeletons], d)
            except CompileError as e:
                sys.exit('cannot compile the asn1c skeletons: %s' % e)
            objs = sorted(f for f in os.listdir(d) if f.endswith('.o') and f != 'asn1c_driver.o')
            p = run(['ar', 'rcs', 'libskel.a'] + objs, cwd=d)
            if p.returncode:
                sys.exit('ar failed: ' + p.stdout)
            open(os.path.join(d, 'ok'), 'w').close()
        self.skel = d
        return d

    def build(self, m):
        try:
            text = Renderer(m).module()
        except Exception as e:      # e.g. an IR node this checkout cannot render
            raise CompileError('adapter: cannot render the module: %s: %s' % (type(e).__name__, e))
        skel = self.skeleton_library()
        types = sorted(m.types)
        d = os.path.join(BUILD, 'mods' if self.flavor == 'wide' else 'mods-' + self.flavor,
                         '%s.%s' % (m.name, sha(*types)[:8]))
        stamp = sha(self.key, text)
        stamp_file = os.path.join(d, 'stamp')
        if not (os.path.exists(stamp_file) and open(stamp_file).read() == stamp):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
            try:
                self.generate(m, text, d, skel)
            except CompileError as e:
                with open(os.path.join(d, 'error'), 'w') as f:
                    f.write(str(e))
            with open(stamp_file, 'w') as f:
                f.write(stamp)
        err = os.path.join(d, 'error')
        if os.path.exists(err):
            raise CompileError(open(err).read())
        with open(os.path.join(d, 'desc')) as f:
            return Build(os.path.join(d, 'driver'), f.read(), d)

    def generate(self, m, text, d, skel):
        asn = os.path.join(d, m.name + '.asn')
        with open(asn, 'w') as f:
            f.write(text)
        gen = os.path.join(d, 'gen')
        os.makedirs(gen)
        try:
            p = run([ASN1C] + self.flags + ['-D', gen, asn], timeout=300)
        except subprocess.TimeoutExpired:
            raise CompileError('asn1c: timeout')
        noise = re.compile(r'^(Copied|Compiled|Generated|Symlinked|NOTE:|\s+(To decode|See pdu_collection))')
        lines = [ln.replace(asn, m.name + '.asn') for ln in p.stdout.splitlines() if ln.strip() and not noise.match(ln)]
        if p.returncode != 0:
            if p.returncode < 0:
                lines.insert(0, 'asn1c crashed with signal %d' % -p.returncode)
            # the same diagnostic is often printed several times
            uniq = []
            for ln in lines:
                if ln not in uniq:
                    uniq.append(ln)
            raise CompileError('asn1c: ' + ' | '.join(uniq[:4]))
        srcs = sorted(f for f in os.listdir(gen) if f.endswith('.c')
                      and not os.path.exists(os.path.join(self.skeletons, f)))
        if 'pdu_collection.c' not in srcs:
            raise CompileError('asn1c: no pdu_collection.c generated: ' + ' | '.join(lines[:3]))
        compile_c(srcs, self.cflags + ['-I', '.', '-I', self.skeletons], gen)
        objs = [s[:-2] + '.o' for s in srcs]
        p = run(['gcc', '-o', os.path.join(d, 'driver')] + objs
                + [os.path.join(skel, 'asn1c_driver.o'), os.path.join(skel, 'libskel.a'), '-lm'], cwd=gen)
        if p.returncode:
            errs = [ln for ln in p.stdout.splitlines() if 'undefined' in ln or 'error' in ln]
            raise CompileError('C linker: ' + ' | '.join(errs[:3]))
        empty = os.path.join(d, 'empty')
        open(empty, 'w').close()
        p = run([os.path.join(d, 'driver'), empty, os.path.join(d, 'desc')], timeout=60)
        os.remove(empty)
        if p.returncode:
            raise CompileError('driver failed to start: %s %s' % (p.returncode, p.stdout[:200]))
        # keep the generated sources for inspection, drop the skeleton copies and objects
        for f in os.listdir(gen):
            if f.endswith('.o') or os.path.exists(os.path.join(self.skeletons, f)):
                os.remove(os.path.join(gen, f))
        if warnings := [ln for ln in lines if 'WARNING' in ln or 'FATAL' in ln]:
            with open(os.path.join(d, 'warnings'), 'w') as f:
                f.write('\n'.join(warnings) + '\n')

    # ------------------------------------------------------ Python -> XER
    def member(self, b, node, name):
        if node is None:
            return None
        for mname, ptr in node['members']:
            if mname == name:
                return b.nodes.get(ptr)
        return None

    def content(self, m, b, t, v, node):
        """The XML content of an element holding value v of type t."""
        t = m.resolve(t)
        if isinstance(t, Boolean):
            if not isinstance(v, bool):
                raise Skip('not a BOOLEAN value')
            return '<true/>' if v else '<false/>'
        if isinstance(t, Null):
            return ''
        if isinstance(t, Integer):
            if not isinstance(v, int) or isinstance(v, bool):
                raise Skip('not an INTEGER value')
            if -2 ** 63 <= v < 2 ** 63:
                return str(v)
            if self.flavor == 'native':
                raise Skip('INTEGER value beyond 64 bits cannot be held in a C long (no -fwide-types)')
            # asn1c's XER form for integers that do not fit a long: the octets of INTEGER_t
            n = (v.bit_length() + 8) // 8
            return ':'.join('%02X' % x for x in v.to_bytes(n, 'big', signed=True))
        if isinstance(t, Enumerated):
            if not isinstance(v, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9-]*', v):
                raise Skip('not an ENUMERATED identifier')
            return '<%s/>' % v
        if isinstance(t, Real):
            return self.real_text(v)
        if isinstance(t, BitString):
            if not isinstance(v, str) or v.strip('01'):
                raise Skip('not a BIT STRING value')
            return v
        if isinstance(t, OctetString):
            return hexs(v)
        if isinstance(t, CharString):
            return hexs(string_octets(t.kind, v))
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            if not isinstance(v, str) or not re.fullmatch(r'[0-9]+(\.[0-9]+)*', v):
                raise Skip('not an OBJECT IDENTIFIER value')
            if any(int(a) > OID_ARC_MAX for a in v.split('.')):
                raise Skip('asn1c passes OBJECT IDENTIFIER arcs as asn_oid_arc_t (32 bits): '
                           'a larger arc cannot be given to the encoder')
            return v
        if isinstance(t, Sequence):
            return self.sequence_content(m, b, t, v, node)
        if isinstance(t, Choice):
            (name, val), = v.items()
            alts = {f.name: f for f in t.root + t.ext_fields()}
            if name not in alts:
                raise Skip('unknown alternative %s' % name)
            return '<%s>%s</%s>' % (name, self.content(m, b, alts[name].type, val, self.member(b, node, name)),
                                    name)
        if isinstance(t, SequenceOf):
            te = m.resolve(t.elem)
            enode = b.nodes.get(node['members'][0][1]) if node and node['members'] else None
            if isinstance(te, (Boolean, Enumerated, Choice)):
                # XMLValueList / XMLDelimitedItemList of X.693: no element around each item
                return ''.join(self.content(m, b, te, x, enode) for x in v)
            if isinstance(te, Null):
                return '<NULL/>' * len(v)
            if node is None or not node['members']:
                raise Skip('no descriptor for the list element')
            tag = node['members'][0][0] or (enode or {}).get('xml')
            if not tag:
                raise Skip('unknown XML tag for the list element')
            return ''.join('<%s>%s</%s>' % (tag, self.content(m, b, te, x, enode), tag) for x in v)
        if isinstance(t, OpenType):
            if node is not None and node['members']:
                raise Skip('asn1c represents this open type as a typed union selected by the table '
                           'constraint; the corpus gives the raw encoding')
            return hexs(v)
        raise Skip('IR node %s is not supported by the asn1c adapter' % type(t).__name__)

    def real_text(self, v):
        if isinstance(v, str):
            if v == '-0':
                return '-0'
            try:
                return {'INF': '<PLUS-INFINITY/>', '-INF': '<MINUS-INFINITY/>', 'NaN': '<NOT-A-NUMBER/>'}[v]
            except KeyError:
                raise Skip('not a REAL value')
        if isinstance(v, tuple):
            if v[0] == 'b10':
                raise Skip('asn1c builds REAL values from a C double (asn_double2REAL): '
                           'base 10 values cannot be expressed')
            try:
                f = math.ldexp(v[1], v[2])
            except (OverflowError, ValueError, TypeError):
                raise Skip('asn1c builds REAL values from a C double: value out of range')
            if f == 0 or norm_real(f) != norm_real(v):
                raise Skip('asn1c builds REAL values from a C double: value not exactly representable')
            return repr(f)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise Skip('not a REAL value')
        f = float(v)
        if f != f:
            return '<NOT-A-NUMBER/>'
        if f in (float('inf'), float('-inf')):
            return '<PLUS-INFINITY/>' if f > 0 else '<MINUS-INFINITY/>'
        if f == 0:
            return '-0' if str(f).startswith('-') else '0'
        return repr(f)

    def sequence_content(self, m, b, t, v, node):
        fields = {f.name: f for f in t.all_fields()}
        if not isinstance(v, dict) or any(k not in fields for k in v):
            raise Skip('not a value of this SEQUENCE/SET')
        if node is None:
            raise Skip('no descriptor for the SEQUENCE/SET')
        done = set()

        def walk(nd):
            out = []
            for mname, ptr in nd['members']:
                child = b.nodes.get(ptr)
                if mname in fields:
                    if mname in v:
                        out.append('<%s>%s</%s>' % (mname, self.content(m, b, fields[mname].type, v[mname], child),
                                                    mname))
                        done.add(mname)
                elif child and child['members']:
                    # an extension addition group, which asn1c makes a nested structure
                    # (XER shows its components directly, without an element for the group)
                    out.append(walk(child))
            return ''.join(out)
        text = walk(node)
        missing = [k for k in v if k not in done]
        if missing:
            raise Skip('component %s not found in the generated structure' % missing[0])
        return text

    def to_xer(self, m, b, type_name, v):
        ptr = b.pdus.get(type_name)
        node = b.nodes.get(ptr)
        if node is None:
            raise Skip('type %s is not in asn_pdu_collection' % type_name)
        tag = node['xml']
        return '<%s>%s</%s>' % (tag, self.content(m, b, m.types[type_name], v, node), tag)

    # ------------------------------------------------------ XER -> Python
    def value(self, m, t, e):
        """Value of type t held by XML element e (the element around the value)."""
        t = m.resolve(t)
        text = (e.text or '').strip()
        if isinstance(t, Boolean):
            return {'true': True, 'false': False}[e[0].tag]
        if isinstance(t, Null):
            return None
        if isinstance(t, Integer):
            if len(e):
                return dict(t.named)[e[0].tag]
            if ':' in text:
                return int.from_bytes(bytes.fromhex(''.join(text.split()).replace(':', '')), 'big', signed=True)
            return int(text)
        if isinstance(t, Enumerated):
            return e[0].tag if len(e) else int(text)
        if isinstance(t, Real):
            if len(e):
                return {'PLUS-INFINITY': 'INF', 'MINUS-INFINITY': '-INF', 'NOT-A-NUMBER': 'NaN'}[e[0].tag]
            if text.startswith('#'):
                return real_from_contents(bytes.fromhex(text[1:]))
            return float(text)
        if isinstance(t, BitString):
            text = ''.join(text.split())        # BASIC-XER breaks long values into lines
            if text.strip('01'):
                raise ValueError('unexpected BIT STRING text %r' % text[:40])
            return text
        if isinstance(t, OctetString):
            return bytes.fromhex(text)
        if isinstance(t, CharString):
            return string_from_octets(t.kind, bytes.fromhex(text))
        if isinstance(t, (ObjectIdentifier, RelativeOid)):
            return text
        if isinstance(t, Sequence):
            fields = {f.name: f for f in t.all_fields()}
            out = {}

            def walk(el):
                for child in el:
                    if child.tag in fields:
                        out[child.tag] = self.value(m, fields[child.tag].type, child)
                    elif len(child):
                        walk(child)         # extension addition group structure
                    else:
                        raise ValueError('unexpected element <%s>' % child.tag)
            walk(e)
            return out
        if isinstance(t, Choice):
            alts = {f.name: f for f in t.root + t.ext_fields()}
            child = e[0]
            return {child.tag: self.value(m, alts[child.tag].type, child)}
        if isinstance(t, SequenceOf):
            te = m.resolve(t.elem)
            if isinstance(te, (Boolean, Enumerated, Choice)):
                out = []
                for child in e:
                    wrap = ET.Element('item')
                    wrap.append(child)
                    out.append(self.value(m, te, wrap))
                return out
            return [self.value(m, te, child) for child in e]
        if isinstance(t, OpenType):
            if len(e):
                raise Skip('asn1c represents this open type as a typed value selected by the table '
                           'constraint; the corpus gives the raw encoding')
            return bytes.fromhex(text)
        raise Skip('IR node %s is not supported by the asn1c adapter' % type(t).__name__)

    def from_xer(self, m, type_name, xer):
        root = ET.fromstring(xer)
        return self.value(m, m.types[type_name], root)

    # ---------------------------------------------------------------- running
    def run_jobs(self, b, jobs):
        """jobs: list of (op, type name, payload bytes) -> list of result field lists."""
        results = [None] * len(jobs)
        pending = list(range(len(jobs)))
        work = os.path.join(b.dir, 'work.%d' % os.getpid())
        outf = os.path.join(b.dir, 'out.%d' % os.getpid())
        rounds = 0
        while pending:
            rounds += 1
            with open(work, 'w') as f:
                for i in pending:
                    op, tn, payload = jobs[i]
                    f.write('%s %s %s\n' % (op, tn, hexs(payload) or '-'))
            if os.path.exists(outf):
                os.remove(outf)
            why = None
            try:
                p = subprocess.run([b.exe, work, outf], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   timeout=600, errors='replace')
                if p.returncode < 0:
                    try:
                        why = 'crashed with %s' % signal.Signals(-p.returncode).name
                    except ValueError:
                        why = 'crashed with signal %d' % -p.returncode
                elif p.returncode:
                    why = 'driver exit status %d: %s' % (p.returncode, short(p.stdout, 100))
            except subprocess.TimeoutExpired:
                why = 'no result after 600 s (endless loop?)'
            done = 0
            if os.path.exists(outf):
                with open(outf, errors='replace') as f:
                    for line in f:
                        if not line.startswith('R\t') or not line.endswith('\n'):
                            continue
                        fld = line[:-1].split('\t')
                        if len(fld) < 7 or int(fld[1]) != done:
                            break
                        results[pending[done]] = fld[3:]
                        done += 1
            if done >= len(pending):
                break
            # the job after the last complete result took the program down: report it, go on
            results[pending[done]] = ['CRASH', '-', '-', 'asn1c generated code ' + (why or 'stopped')]
            pending = pending[done + 1:]
        for f in (work, outf):
            if os.path.exists(f):
                os.remove(f)
        return results

    def process_module(self, m):
        b = self.build(m)
        jobs, plan = [], []
        out = {}
        for vec in m.vectors:
            r = out[vec.id] = {}
            if vec.kind in ('roundtrip', 'encode-reject'):
                try:
                    xer = self.to_xer(m, b, vec.type_name, vec.value)
                    plan.append((vec, 'encode', len(jobs)))
                    jobs.append(('E', vec.type_name, xer.encode('utf-8')))
                except Skip as e:
                    r['encode'] = ('skip', str(e))
                except Exception as e:      # malformed authoring value (encode-reject vectors)
                    r['encode'] = ('skip', 'value cannot be written as XER: %s: %s' % (type(e).__name__, e))
            if vec.kind in ('roundtrip', 'decode-only', 'reject'):
                if vec.type_name not in b.pdus:
                    r['decode'] = ('error', 'type %s is not in asn_pdu_collection' % vec.type_name)
                else:
                    plan.append((vec, 'decode', len(jobs)))
                    jobs.append(('D', vec.type_name, vec.data))
        results = self.run_jobs(b, jobs)
        fill = Renderer(m).fill_defaults
        for vec, phase, i in plan:
            res = results[i]
            if res is None:
                out[vec.id][phase] = ('error', 'no result from the driver')
                continue
            status, a1, a2, msg = res[0], res[1], res[2], res[3] if len(res) > 3 else ''
            t = m.types[vec.type_name]
            if phase == 'encode':
                out[vec.id][phase] = self.encode_outcome(m, vec, t, status, a1, a2, msg)
            else:
                out[vec.id][phase] = self.decode_outcome(m, vec, t, fill, status, a1, a2, msg)
        return out

    def encode_outcome(self, m, vec, t, status, uper, echo, msg):
        if status == 'CRASH':
            return ('error', msg)
        if status == 'XERFAIL':
            return ('skip', 'value cannot be loaded into the C structure through XER (%s)' % msg)
        if status == 'NOTYPE':
            return ('error', msg)
        # did the structure really hold the value we meant?
        try:
            held = self.from_xer(m, vec.type_name, unhex(echo).decode('utf-8'))
            # (compared as abstract values: asn1c's XER decoder may store DEFAULT values explicitly)
            fill = Renderer(m).fill_defaults
            same = normalize(m, t, fill(t, held)) == normalize(m, t, fill(t, vec.value))
        except Exception as e:
            return ('skip', 'cannot verify what the XER loader stored: %s: %s' % (type(e).__name__, e))
        if not same:
            return ('skip', 'the XER loader did not store the value faithfully: holds %s' % short(repr(held), 120))
        if status == 'CONSTRAINT':
            alone = unhex(uper)
            return ('error', '%s [the UPER encoder alone %s]' % (
                msg, 'gives ' + hexs(alone)[:64] + ('...' if len(alone) > 32 else '') if uper != '-'
                else 'fails too'))
        if status == 'ENCFAIL':
            return ('error', msg)
        return ('ok', unhex(uper))

    def decode_outcome(self, m, vec, t, fill, status, consumed, xer, msg):
        if status in ('CRASH', 'NOTYPE'):
            return ('error', msg)
        if status == 'DECFAIL':
            return ('error', '%s after %s of %d octets' % (msg, consumed, len(vec.data)))
        if status == 'XERFAIL':
            return ('error', msg)
        try:
            val = self.from_xer(m, vec.type_name, unhex(xer).decode('utf-8'))
        except Skip as e:
            return ('skip', str(e))
        except Exception as e:
            return ('skip', 'adapter cannot interpret the XER output of asn1c: %s: %s (%s)' % (
                type(e).__name__, e, short(unhex(xer).decode('utf-8', 'replace'), 100)))
        if status == 'CONSTRAINT':
            return ('error', 'decoded to %s, but %s' % (short(repr(val), 100), msg))
        if int(consumed) != len(vec.data):
            return ('error', 'asn_decode returned RC_OK with %s of %d octets consumed, value %s' % (
                consumed, len(vec.data), short(repr(val), 100)))
        try:
            # asn1c leaves absent DEFAULT components as NULL pointers: the abstract value has them
            val = fill(t, val)
        except Exception:
            pass
        return ('ok', val)


if __name__ == '__main__':
    main(Asn1c)
