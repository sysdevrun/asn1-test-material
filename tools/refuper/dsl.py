"""Small authoring layer used by tools/cases/*.py."""
import importlib
import pkgutil

from .ir import Module, Ref
from .encoder import Encoder, EncodeError
from .decoder import Decoder, DecodeError
from .compare import same
from .asn1text import Renderer

REGISTRY = []


class Vector:
    def __init__(self, **kw):
        self.id = None
        self.type_name = None
        self.kind = 'roundtrip'      # roundtrip | decode-only | reject | encode-reject
        self.value = None            # authoring value (Python form, see ir.py)
        self.expected = None         # abstract value with DEFAULTs filled in
        self.data = None             # bytes of the complete encoding
        self.bits = None             # number of bits before final padding
        self.notes = None            # breakdown
        self.note = None
        self.clauses = []
        self.tags = []
        self.canonical_data = None   # for decode-only vectors: what an encoder produces
        self.canonical = False       # is `data` also the CANONICAL-PER encoding?
        self.alternatives = []       # other BASIC-PER encodings an encoder may produce (sender's options)
        self.reject_reason = None    # for reject vectors: why the reference decoder refuses
        self.lenient_reasons = None  # for decode-only vectors: what a strict decoder objects to
        self.__dict__.update(kw)

    @property
    def hex(self):
        return None if self.data is None else self.data.hex().upper()


class CaseModule(Module):
    def __init__(self, name, area, title, doc='', tagging='AUTOMATIC', extra='', clauses=(), tags=()):
        super().__init__(name, tagging=tagging, extra=extra, area=area, title=title, doc=doc)
        self.clauses = list(clauses)
        self.tags = list(tags)
        self.type_meta = {}
        self.counter = {}
        REGISTRY.append(self)

    # ---------------------------------------------------------------- types
    def add(self, name, t, values=(), clauses=(), tags=(), note=None, hidden=False):
        """Define a type and attach round-trip vectors for the given values."""
        assert name not in self.types, name
        self.types[name] = t
        if hidden:
            self.hidden.add(name)
        self.type_meta[name] = dict(clauses=list(clauses), tags=list(tags), note=note)
        for v in values:
            if isinstance(v, V):
                self.vec(name, v.value, note=v.note, tags=v.tags, clauses=v.clauses)
            else:
                self.vec(name, v)
        return Ref(name)

    def _new(self, type_name, kind, note, clauses, tags):
        meta = self.type_meta[type_name]
        n = self.counter.get(type_name, 0)
        self.counter[type_name] = n + 1
        vec = Vector(id='%s.%s.%03d' % (self.name, type_name, n), type_name=type_name, kind=kind, note=note,
                     clauses=_uniq(self.clauses + meta['clauses'] + list(clauses)),
                     tags=_uniq(self.tags + meta['tags'] + list(tags)))
        self.vectors.append(vec)
        return vec

    # -------------------------------------------------------------- vectors
    def vec(self, type_name, value, note=None, clauses=(), tags=()):
        vec = self._new(type_name, 'roundtrip', note, clauses, tags)
        vec.value = value
        vec.expected = Renderer(self).fill_defaults(self.types[type_name], value)
        enc = Encoder(self)
        vec.data, vec.bits, vec.notes = enc.encode(type_name, value)
        vec.canonical = enc.canonical
        self._check_decode(vec, strict=True)
        # Where BASIC-PER leaves a choice to the sender (order of SET OF components, 22.2; DEFAULT
        # values of composite types, 19.5), list the other encodings an encoder may produce.
        t = self.types[type_name]
        for sort, comp in ((True, False), (False, True), (True, True)):
            alt = Encoder(self, sort_set_of=sort, composite_defaults=comp).encode(type_name, vec.expected)[0]
            if alt != vec.data and alt not in vec.alternatives:
                got = Decoder(self, strict=False).decode(type_name, alt)
                assert same(self, t, got, vec.expected), '%s: alternative encoding' % vec.id
                vec.alternatives.append(alt)
        return vec

    def _check_decode(self, vec, strict):
        """Self-check: the reference decoder must give the value back."""
        t = self.types[vec.type_name]
        try:
            got = Decoder(self, strict=True).decode(vec.type_name, vec.data)
        except DecodeError as e:
            if strict:
                raise AssertionError('%s: reference decoder refuses its own encoding: %s' % (vec.id, e))
            dec = Decoder(self, strict=False)
            got = dec.decode(vec.type_name, vec.data)
            vec.lenient_reasons = dec.warnings
            if 'lenient' not in vec.tags:
                vec.tags.append('lenient')
        assert same(self, t, got, vec.expected), \
            '%s: reference decoder returns %r, expected %r' % (vec.id, got, vec.expected)

    def decode_only(self, type_name, value, note, hex=None, bits=None, via=None, via_value=None,
                    encode_defaults=False, clauses=(), tags=()):
        """A valid encoding that a canonical encoder would not produce, or one sent by another version.

        The encoding is either given (hex/bits), produced with DEFAULT values
        encoded explicitly, or produced by encoding ``via_value`` as type ``via``
        (e.g. a newer version of the same type)."""
        vec = self._new(type_name, 'decode-only', note, clauses, tags)
        vec.value = value
        vec.expected = Renderer(self).fill_defaults(self.types[type_name], value)
        if hex is not None:
            vec.data = bytes.fromhex(hex.replace(' ', ''))
            vec.bits = bits if bits is not None else len(vec.data) * 8
        elif via is not None:
            vec.data, vec.bits, vec.notes = Encoder(self).encode(via, via_value)
        else:
            vec.data, vec.bits, vec.notes = Encoder(self, encode_defaults=encode_defaults).encode(type_name, value)
        try:
            vec.canonical_data = Encoder(self).encode(type_name, value)[0]
        except EncodeError:
            vec.canonical_data = None
        # an encoding sent by another version can be the one that this version would produce
        if vec.canonical_data == vec.data:
            enc = Encoder(self)
            enc.encode(type_name, value)
            vec.canonical = enc.canonical
        assert vec.canonical_data != vec.data or vec.bits != len(vec.data) * 8 or via is not None, \
            '%s: decode-only vector is identical to the canonical encoding' % vec.id
        self._check_decode(vec, strict=False)
        return vec

    def reject(self, type_name, hex, note, clauses=(), tags=()):
        """An encoding that a decoder must refuse."""
        vec = self._new(type_name, 'reject', note, clauses, tags)
        vec.data = bytes.fromhex(hex.replace(' ', ''))
        vec.bits = len(vec.data) * 8
        try:
            got = Decoder(self, strict=True).decode(type_name, vec.data)
        except DecodeError as e:
            vec.reject_reason = str(e)
        else:
            raise AssertionError('%s: reference decoder accepts a reject vector as %r' % (vec.id, got))
        # an encoding refused only by the strict rules is one that lenient decoders may accept
        try:
            Decoder(self, strict=False).decode(type_name, vec.data)
            if 'lenient-accept' not in vec.tags:
                vec.tags.append('lenient-accept')
        except DecodeError:
            if 'invalid' not in vec.tags:
                vec.tags.append('invalid')
        return vec

    def encode_reject(self, type_name, value, note, clauses=(), tags=()):
        """A value outside the type that an encoder must refuse."""
        vec = self._new(type_name, 'encode-reject', note, clauses, tags)
        vec.value = value
        vec.expected = value
        try:
            Encoder(self).encode(type_name, value)
        except EncodeError:
            return vec
        raise AssertionError('%s: reference encoder accepted an encode-reject value' % vec.id)


class V:
    """A value with a note / extra tags."""

    def __init__(self, value, note=None, tags=(), clauses=()):
        self.value, self.note, self.tags, self.clauses = value, note, list(tags), list(clauses)


def _uniq(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def module(name, area, title, **kw):
    return CaseModule(name, area, title, **kw)


def load_cases():
    """Import every tools/cases/*.py and return the registered modules."""
    if not REGISTRY:
        import cases
        for info in sorted(pkgutil.iter_modules(cases.__path__), key=lambda i: i.name):
            importlib.import_module('cases.' + info.name)
        names = [m.name for m in REGISTRY]
        dup = {n for n in names if names.count(n) > 1}
        assert not dup, 'duplicate module names: %s' % dup
    return REGISTRY
