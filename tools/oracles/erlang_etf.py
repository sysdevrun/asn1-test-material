"""Minimal codec for the Erlang external term format (term_to_binary / binary_to_term).

Used by erlang_oracle.py to exchange values with erlang_driver.escript through files.
Only the term kinds that ASN.1 values need are supported.

    Erlang              Python
    ------              ------
    atom                Atom (a str subclass)
    integer             int (arbitrary precision)
    float               float
    binary              bytes
    bitstring           Bits (a str subclass made of '0' and '1')
    tuple               tuple
    list, string        list
    map                 dict
"""
import struct


class Atom(str):
    __slots__ = ()

    def __repr__(self):
        return 'Atom(%s)' % str.__repr__(self)


class Bits(str):
    """A bitstring whose size need not be a multiple of 8, written as '0'/'1' characters."""
    __slots__ = ()

    def __repr__(self):
        return 'Bits(%s)' % str.__repr__(self)


class EtfError(Exception):
    pass


# ------------------------------------------------------------------ encoding
def _enc(v, out):
    if isinstance(v, Atom):
        b = v.encode('utf-8')
        if len(b) < 256:
            out.append(b'w' + bytes([len(b)]) + b)                      # SMALL_ATOM_UTF8_EXT
        else:
            out.append(b'v' + struct.pack('>H', len(b)) + b)            # ATOM_UTF8_EXT
    elif isinstance(v, Bits):
        n = len(v)
        if n % 8 == 0:
            data = int(v, 2).to_bytes(n // 8, 'big') if n else b''
            out.append(b'm' + struct.pack('>I', len(data)) + data)      # BINARY_EXT
        else:
            pad = 8 - n % 8
            data = int(v + '0' * pad, 2).to_bytes((n + pad) // 8, 'big')
            out.append(b'M' + struct.pack('>IB', len(data), n % 8) + data)   # BIT_BINARY_EXT
    elif isinstance(v, bool):
        raise EtfError('bool must be converted to an Atom')
    elif isinstance(v, int):
        if 0 <= v < 256:
            out.append(b'a' + bytes([v]))                               # SMALL_INTEGER_EXT
        elif -2 ** 31 <= v < 2 ** 31:
            out.append(b'b' + struct.pack('>i', v))                     # INTEGER_EXT
        else:
            a = abs(v)
            digits = a.to_bytes((a.bit_length() + 7) // 8, 'little')
            sign = 1 if v < 0 else 0
            if len(digits) < 256:
                out.append(b'n' + bytes([len(digits), sign]) + digits)  # SMALL_BIG_EXT
            else:
                out.append(b'o' + struct.pack('>IB', len(digits), sign) + digits)   # LARGE_BIG_EXT
    elif isinstance(v, float):
        out.append(b'F' + struct.pack('>d', v))                         # NEW_FLOAT_EXT
    elif isinstance(v, (bytes, bytearray)):
        out.append(b'm' + struct.pack('>I', len(v)) + bytes(v))         # BINARY_EXT
    elif isinstance(v, tuple):
        if len(v) < 256:
            out.append(b'h' + bytes([len(v)]))                          # SMALL_TUPLE_EXT
        else:
            out.append(b'i' + struct.pack('>I', len(v)))                # LARGE_TUPLE_EXT
        for x in v:
            _enc(x, out)
    elif isinstance(v, list):
        if not v:
            out.append(b'j')                                            # NIL_EXT
        else:
            out.append(b'l' + struct.pack('>I', len(v)))                # LIST_EXT
            for x in v:
                _enc(x, out)
            out.append(b'j')
    elif isinstance(v, dict):
        out.append(b't' + struct.pack('>I', len(v)))                    # MAP_EXT
        for k, x in v.items():
            _enc(k, out)
            _enc(x, out)
    else:
        raise EtfError('cannot encode %s as an Erlang term' % type(v).__name__)


def dumps(term):
    out = [b'\x83']
    _enc(term, out)
    return b''.join(out)


# ------------------------------------------------------------------ decoding
def _dec(b, p):
    tag = b[p]
    p += 1
    if tag == 97:                                   # SMALL_INTEGER_EXT
        return b[p], p + 1
    if tag == 98:                                   # INTEGER_EXT
        return struct.unpack_from('>i', b, p)[0], p + 4
    if tag in (110, 111):                           # SMALL_BIG_EXT, LARGE_BIG_EXT
        if tag == 110:
            n, sign = b[p], b[p + 1]
            p += 2
        else:
            n, sign = struct.unpack_from('>IB', b, p)
            p += 5
        v = int.from_bytes(b[p:p + n], 'little')
        return (-v if sign else v), p + n
    if tag == 70:                                   # NEW_FLOAT_EXT
        return struct.unpack_from('>d', b, p)[0], p + 8
    if tag in (100, 118):                           # ATOM_EXT, ATOM_UTF8_EXT
        n = struct.unpack_from('>H', b, p)[0]
        p += 2
        return Atom(b[p:p + n].decode('latin-1' if tag == 100 else 'utf-8')), p + n
    if tag in (115, 119):                           # SMALL_ATOM_EXT, SMALL_ATOM_UTF8_EXT
        n = b[p]
        p += 1
        return Atom(b[p:p + n].decode('latin-1' if tag == 115 else 'utf-8')), p + n
    if tag in (104, 105):                           # SMALL_TUPLE_EXT, LARGE_TUPLE_EXT
        if tag == 104:
            n = b[p]
            p += 1
        else:
            n = struct.unpack_from('>I', b, p)[0]
            p += 4
        items = []
        for _ in range(n):
            x, p = _dec(b, p)
            items.append(x)
        return tuple(items), p
    if tag == 106:                                  # NIL_EXT
        return [], p
    if tag == 107:                                  # STRING_EXT: a list of bytes
        n = struct.unpack_from('>H', b, p)[0]
        p += 2
        return list(b[p:p + n]), p + n
    if tag == 108:                                  # LIST_EXT
        n = struct.unpack_from('>I', b, p)[0]
        p += 4
        items = []
        for _ in range(n):
            x, p = _dec(b, p)
            items.append(x)
        tail, p = _dec(b, p)
        if tail != []:
            raise EtfError('improper list')
        return items, p
    if tag == 109:                                  # BINARY_EXT
        n = struct.unpack_from('>I', b, p)[0]
        p += 4
        return bytes(b[p:p + n]), p + n
    if tag == 77:                                   # BIT_BINARY_EXT
        n, bits = struct.unpack_from('>IB', b, p)
        p += 5
        s = bin(int.from_bytes(b[p:p + n], 'big'))[2:].zfill(n * 8) if n else ''
        return Bits(s[:(n - 1) * 8 + bits] if n else ''), p + n
    if tag == 116:                                  # MAP_EXT
        n = struct.unpack_from('>I', b, p)[0]
        p += 4
        d = {}
        for _ in range(n):
            k, p = _dec(b, p)
            x, p = _dec(b, p)
            d[k] = x
        return d, p
    raise EtfError('unsupported external term tag %d' % tag)


def loads(data):
    if not data or data[0] != 131:
        raise EtfError('not an external term')
    term, p = _dec(data, 1)
    if p != len(data):
        raise EtfError('trailing data after the term')
    return term
