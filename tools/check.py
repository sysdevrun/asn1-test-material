#!/usr/bin/env python3
"""Checks run by CI: the committed corpus is what the generator produces, and it is well formed.

    python tools/check.py

1. regenerates schemas/ and vectors/ and fails if that changes a committed file;
2. validates every vector file against docs/vector.schema.json;
3. checks the invariants of the format (unique ids, hex length against the bit count,
   breakdown entries that tile the encoding).
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    errors = []
    subprocess.check_call([sys.executable, os.path.join(HERE, 'build.py')])
    diff = subprocess.run(['git', '-C', ROOT, 'status', '--porcelain', '--', 'schemas', 'vectors'],
                          capture_output=True, text=True).stdout.strip()
    if diff:
        errors.append('generated files differ from the committed ones:\n' + diff)

    schema = json.load(open(os.path.join(ROOT, 'docs', 'vector.schema.json')))
    try:
        import jsonschema
        validator = jsonschema.Draft202012Validator(schema)
    except ImportError:
        validator = None
        print('jsonschema is not installed: schema validation skipped')

    seen = set()
    count = 0
    for path in sorted(glob.glob(os.path.join(ROOT, 'vectors', '*', '*.json'))):
        doc = json.load(open(path))
        rel = os.path.relpath(path, ROOT)
        if validator:
            for e in validator.iter_errors(doc):
                errors.append('%s: %s at %s' % (rel, e.message[:200], '/'.join(str(x) for x in e.path)))
        if not os.path.exists(os.path.join(ROOT, doc['schema'])):
            errors.append('%s: missing schema %s' % (rel, doc['schema']))
        for v in doc['vectors']:
            count += 1
            if v['id'] in seen:
                errors.append('duplicate id %s' % v['id'])
            seen.add(v['id'])
            if not v['id'].startswith(doc['module'] + '.' + v['type'] + '.'):
                errors.append('%s: id does not match module and type' % v['id'])
            if 'hex' in v:
                octets = len(v['hex']) // 2
                bits = v.get('bits', octets * 8)
                if v['kind'] != 'reject' and octets != max(1, (bits + 7) // 8):
                    errors.append('%s: %d octets for %d bits' % (v['id'], octets, bits))
            if 'breakdown' in v:
                pos = 0
                for b in v['breakdown']:
                    if b['offset'] != pos:
                        errors.append('%s: breakdown has a gap at bit %d' % (v['id'], pos))
                        break
                    if 'bits' in b and len(b['bits']) != b['length']:
                        errors.append('%s: breakdown entry at bit %d has the wrong length' % (v['id'], pos))
                    pos += b['length']
                else:
                    if pos != len(v['hex']) * 4:
                        errors.append('%s: breakdown covers %d bits of %d' % (v['id'], pos, len(v['hex']) * 4))
                    full = ''.join(b.get('bits', '?' * b['length']) for b in v['breakdown'])
                    want = bin(int(v['hex'], 16))[2:].zfill(len(v['hex']) * 4)
                    if any(a != '?' and a != w for a, w in zip(full, want)):
                        errors.append('%s: breakdown bits differ from hex' % v['id'])
    index = json.load(open(os.path.join(ROOT, 'vectors', 'index.json')))
    if sum(m['count'] for m in index['modules']) != count:
        errors.append('index.json does not match the vector files')
    for e in errors[:50]:
        print('ERROR', e)
    print('%d vectors checked, %d errors' % (count, len(errors)))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
