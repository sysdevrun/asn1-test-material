# Writing an oracle adapter

An oracle adapter runs one third-party ASN.1 tool over every test vector and reports,
per vector, whether the tool encodes to the expected bytes and decodes to the expected
value.  The corpus is authored in `tools/cases/*.py` with the type model of
`tools/refuper/ir.py`; expected encodings come from the reference encoder
`tools/refuper/encoder.py`.

    . .venv/bin/activate
    python tools/oracles/<tool>_oracle.py            # whole corpus, writes results/<tool>.json
    python tools/oracles/<tool>_oracle.py --only 'Integer' --show   # subset, nothing saved

## Interface (see `common.py`, and `asn1tools_oracle.py` for a complete example)

    class MyTool:
        name = 'mytool'          # results/<name>.json
        version = '1.2.3'
        def process_module(self, m): ...

`m` is a `refuper.dsl.CaseModule`:

* `m.name`, `m.tagging`, `m.types` (name -> IR type, in definition order), `m.vectors`
* `Renderer(m).module()` (from `refuper.asn1text`) is the ASN.1 text of the module
* `m.resolve(t)` follows `Ref` nodes

Each vector `vec` has `id`, `type_name`, `kind`, `value` (authoring value), `expected`
(abstract value with DEFAULTs filled in, what a decoder should return), `data` (bytes).

`process_module` returns `{vec.id: {'encode': outcome, 'decode': outcome}}` with outcomes

    ('ok', bytes)       encode result          ('ok', value)  decoded value, in the Python
                                                              form documented in ir.py
    ('error', message)  the tool refused or crashed
    ('skip', reason)    the value cannot be expressed through the tool's API

and raises `common.CompileError(message)` when the tool rejects the schema.  The driver
then retries type by type (`common.submodule`), so the adapter must accept modules that
contain only some of the types.

Which phases to run, by vector kind:

| kind            | encode `vec.value`            | decode `vec.data`              |
|-----------------|-------------------------------|--------------------------------|
| `roundtrip`     | yes, compared with `vec.data` | yes, compared with `vec.expected` |
| `decode-only`   | no                            | yes, compared with `vec.expected` |
| `reject`        | no                            | yes; the tool is expected to fail |
| `encode-reject` | yes; expected to fail         | no                             |

The driver does all comparisons.  The adapter never looks at the expected result when
producing an outcome, and never "repairs" what the tool returned beyond converting
between the tool's value representation and the Python form of `ir.py`.

## Rules

* A mismatch is a finding, not something to fix.  Before reporting one, make sure it is
  the tool's behaviour and not the adapter's value conversion.
* Unsupported constructs must surface as `CompileError`, `('error', ...)` or
  `('skip', ...)`, never as a crash of the adapter.
* Batch work per module (one tool invocation per module, not per vector); some vectors
  are 150 kB long and the corpus has thousands of vectors.
* Generated code and build products go to `.build/<tool>/` (ignored by git).
