#!/usr/bin/env python3
"""Merge the per-tool results into results/verification.json and write COMPATIBILITY.md.

    python tools/report.py            # after running the adapters in tools/oracles
    python tools/build.py             # then copy the verification into the vector files

A tool's outcome on one vector is one of

    pass          every direction that applies gives the expected result
    fail          wrong bytes, wrong value, a refusal of valid input, or acceptance of an invalid encoding
    lenient       accepts an encoding that only the strict rules forbid (not counted as a failure)
    unsupported   the tool cannot compile the schema, or its API cannot express the value
"""
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from refuper.dsl import load_cases          # noqa: E402
import issues as catalogue                  # noqa: E402

ORDER = ['asn1c', 'erlang', 'pycrate', 'asn1tools', 'rasn', 'asn1-per-ts']
LABEL = {'asn1c': 'asn1c', 'erlang': 'Erlang/OTP', 'pycrate': 'pycrate', 'asn1tools': 'asn1tools', 'rasn': 'rasn',
         'asn1-per-ts': 'asn1-per-ts'}
PASS, FAIL, LENIENT, UNSUP = 'pass', 'fail', 'lenient', 'unsupported'
ICON = {PASS: '✅', FAIL: '❌', UNSUP: '➖', LENIENT: '🟡'}


def load_results():
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'results', '*.json'))):
        if os.path.basename(f) == 'verification.json':
            continue
        d = json.load(open(f))
        out[d['tool']] = d
    return {t: out[t] for t in ORDER if t in out}


def direction_outcome(vec, rec, direction):
    """Outcome of one direction ('encode' / 'decode') or None if it does not apply."""
    applies = {'roundtrip': ('encode', 'decode'), 'decode-only': ('decode',), 'reject': ('decode',),
               'encode-reject': ('encode',)}[vec.kind]
    if direction not in applies:
        return None
    if rec is None or 'compile' in rec or 'adapter' in rec:
        return UNSUP
    o = rec.get(direction)
    if o is None or o['status'] == 'skip':
        return UNSUP
    st = o['status']
    if st == 'ok':
        return PASS
    if st == 'accepted' and vec.kind == 'reject' and 'lenient-accept' in vec.tags:
        return LENIENT
    return FAIL


def outcome(vec, rec):
    ds = [direction_outcome(vec, rec, d) for d in ('encode', 'decode')]
    ds = [d for d in ds if d is not None]
    if FAIL in ds:
        return FAIL
    if PASS in ds:
        return LENIENT if LENIENT in ds else PASS
    if LENIENT in ds:
        return LENIENT
    return UNSUP


def detail(rec, direction):
    o = (rec or {}).get(direction) or (rec or {}).get('compile') or (rec or {}).get('adapter') or {}
    return o.get('status', ''), o.get('got') or o.get('detail') or ''


def cell(counts):
    """Table cell for a group of vectors."""
    p, f, u, l = counts[PASS], counts[FAIL], counts[UNSUP], counts[LENIENT]
    n = p + f + u + l
    if n == 0:
        return ''
    if f == 0 and u == 0:
        return '✅ %d' % n if not l else '✅ %d (🟡 %d)' % (n, l)
    if f == 0 and p + l == 0:
        return '➖'
    parts = []
    if f:
        parts.append('❌ %d' % f)
    if u:
        parts.append('➖ %d' % u)
    return '%s / %d' % (' '.join(parts), n)


def main():
    mods = load_cases()
    results = load_results()
    tools = list(results)
    vectors = [(m, v) for m in mods for v in m.vectors]
    by_id = {v.id: (m, v) for m, v in vectors}

    # ------------------------------------------------------------ outcomes
    oc = {t: {} for t in tools}
    for t in tools:
        recs = results[t]['vectors']
        for m, v in vectors:
            oc[t][v.id] = outcome(v, recs.get(v.id))

    # --------------------------------------------------------- verification
    verification = {}
    levels = collections.Counter()
    for m, v in vectors:
        agree = [t for t in tools if oc[t][v.id] in (PASS, LENIENT)]
        disagree = [t for t in tools if oc[t][v.id] == FAIL]
        unsup = [t for t in tools if oc[t][v.id] == UNSUP]
        if 'spec-example' in v.tags:
            level = 'spec'
        elif len(agree) >= 2:
            level = 'confirmed'
        elif len(agree) == 1:
            level = 'single'
        else:
            level = 'reference-only'
        levels[level] += 1
        e = {'level': level, 'agree': agree}
        if disagree:
            e['disagree'] = disagree
        if unsup:
            e['unsupported'] = unsup
        verification[v.id] = e

    # ------------------------------------------------- feature rows
    rows = []                      # [id, title, clause, area, [vectors]]
    row_of = {}
    compiled = [(fid, title, clause, re.compile(sel) if isinstance(sel, str) else sel)
                for fid, title, clause, sel in catalogue.FEATURES]
    explicit = {fid: [fid, title, clause, None, []] for fid, title, clause, sel in compiled}
    auto = {}
    for m, v in vectors:
        for fid, title, clause, sel in compiled:
            if (sel.search(v.id) if hasattr(sel, 'search') else sel(v)):
                explicit[fid][4].append(v)
                if explicit[fid][3] is None:
                    explicit[fid][3] = m.area
                row_of[v.id] = fid
                break
        else:
            if m.name not in auto:
                auto[m.name] = [m.name, m.title, ', '.join(m.clauses[:3]), m.area, []]
            auto[m.name][4].append(v)
            row_of[v.id] = m.name
    seen_area = []
    for m in sorted(mods, key=lambda m: (m.area, m.name)):
        if m.area not in seen_area:
            seen_area.append(m.area)
    for area in seen_area:
        for m in sorted(mods, key=lambda m: m.name):
            if m.area == area and m.name in auto:
                rows.append(auto[m.name])
        for fid, title, clause, sel in compiled:
            if explicit[fid][3] == area:
                rows.append(explicit[fid])

    for vid, e in verification.items():
        if 'disagree' in e:
            e['issues'] = [row_of[vid]]
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    with open(os.path.join(ROOT, 'results', 'verification.json'), 'w') as f:
        json.dump(verification, f, indent=0, sort_keys=True)

    # ------------------------------------------------------------- markdown
    L = []
    w = L.append
    n = len(vectors)
    w('# Tool compatibility')
    w('')
    w('This file is generated by `tools/report.py` from the tool runs stored in `results/`. Do not edit it by hand.')
    w('')
    w('Every vector of the corpus was given to %d independent UPER implementations, in both directions. The '
      'expected encodings come from the reference encoder of this repository (`tools/refuper`), which reproduces '
      'the four worked examples of X.691 Annex A bit for bit. Where tools and reference differ, the difference '
      'was checked against the text of ITU-T X.691 (02/2021); see [Findings](#findings). A vector stays in the '
      'corpus whether or not the tools agree with it.' % len(tools))
    w('')
    w('Legend:')
    w('')
    w('- ✅ every vector of the row passes')
    w('- ❌ *n* vectors fail: wrong bytes, wrong value, refusal of valid input, or acceptance of invalid input')
    w('- ➖ *n* vectors could not be tested: the tool does not compile the schema, or its API cannot hold the value')
    w('- 🟡 the tool accepts encodings that only the strict rules forbid; this is not counted as a failure')
    w('')
    w('## Tools')
    w('')
    w('| Tool | Version | Passed | Failed | Not testable | Modules compiled whole |')
    w('|---|---|---:|---:|---:|---:|')
    for t in tools:
        c = collections.Counter(oc[t].values())
        mods_ok = sum(1 for x in results[t]['modules'].values() if x.get('compile') == 'ok')
        w('| %s | %s | %d (%.1f%%) | %d (%.1f%%) | %d (%.1f%%) | %d / %d |' % (
            LABEL[t], results[t]['version'], c[PASS] + c[LENIENT], 100.0 * (c[PASS] + c[LENIENT]) / n,
            c[FAIL], 100.0 * c[FAIL] / n, c[UNSUP], 100.0 * c[UNSUP] / n, mods_ok, len(mods)))
    w('')
    w('The corpus has %d vectors in %d modules. Their expected results are confirmed as follows: %s.' % (
        n, len(mods),
        ', '.join('%d %s' % (levels[k], txt) for k, txt in [
            ('spec', 'are printed in X.691 Annex A'), ('confirmed', 'by two or more tools'),
            ('single', 'by one tool'), ('reference-only', 'by the reference implementation only')])))
    w('')
    w('A module that a tool cannot compile as a whole is given to it again type by type, so one unsupported '
      'construct does not hide the rest of the module.')
    w('')

    w('## Results by feature')
    w('')
    w('Each vector belongs to exactly one row. Rows with a failure link to the details below.')
    w('')
    head = '| Feature | X.691 | Vectors | ' + ' | '.join(LABEL[t] for t in tools) + ' |'
    sep = '|---|---|---:|' + '---|' * len(tools)
    area = None
    failing_rows = []
    for fid, title, clause, a, vs in rows:
        if a != area:
            area = a
            w('')
            w('### %s' % area)
            w('')
            w(head)
            w(sep)
        cells = [cell(collections.Counter(oc[t][v.id] for v in vs)) for t in tools]
        has_fail = any(oc[t][v.id] == FAIL for t in tools for v in vs)
        name = title
        if has_fail:
            failing_rows.append((fid, title, clause, a, vs))
            name = '[%s](#%s)' % (title, fid.lower())
        w('| %s | %s | %d | %s |' % (name, clause, len(vs), ' | '.join(cells)))
    w('')

    w('## Findings')
    w('')
    for line in catalogue.FINDINGS.strip('\n').splitlines():
        w(line)
    w('')

    w('## Details of the failures')
    w('')
    w('For every row with a failure: the tools that fail, how, and one example each. '
      '"expected" is the encoding in the vector file.')
    w('')
    for fid, title, clause, a, vs in failing_rows:
        w('<a id="%s"></a>' % fid.lower())
        w('')
        w('### %s' % title)
        w('')
        w('`%s` · X.691 %s · %d vectors' % (fid, clause, len(vs)) if clause else '`%s` · %d vectors' % (fid, len(vs)))
        w('')
        if fid in catalogue.NOTES:
            w(' '.join(catalogue.NOTES[fid].split()))
            w('')
        for t in tools:
            recs = results[t]['vectors']
            clusters = collections.OrderedDict()
            nfail = 0
            for v in vs:
                if oc[t][v.id] != FAIL:
                    continue
                nfail += 1
                rec = recs.get(v.id, {})
                for d in ('encode', 'decode'):
                    if direction_outcome(v, rec, d) != FAIL:
                        continue
                    o = rec[d]
                    txt = o.get('detail', '') if o['status'] == 'error' else ''
                    key = (d, o['status'], re.sub(r'[0-9]+', 'N', txt)[:60])
                    clusters.setdefault(key, []).append((v, o))
            if not nfail:
                continue
            w('- **%s**: %d of %d vectors fail.%s' % (
                LABEL[t], nfail, len(vs),
                ' ' + ' '.join(catalogue.TOOL_NOTES[(t, fid)].split()) if (t, fid) in catalogue.TOOL_NOTES else ''))
            shown = sorted(clusters.items(), key=lambda kv: -len(kv[1]))[:3]
            for (d, st, _), items in shown:
                v, o = items[0]
                what = {('encode', 'mismatch'): 'encodes to other bytes',
                        ('encode', 'error'): 'refuses to encode',
                        ('encode', 'accepted'): 'encodes a value that is outside the type',
                        ('decode', 'mismatch'): 'decodes to another value',
                        ('decode', 'error'): 'refuses to decode',
                        ('decode', 'accepted'): 'decodes an invalid encoding'}.get((d, st), '%s %s' % (d, st))
                got = str(o.get('got') or o.get('detail') or '')
                got = got if len(got) <= 100 else got[:100] + '…'
                exp = ''
                if v.data is not None:
                    exp = v.hex if len(v.hex) <= 48 else v.hex[:48] + '…'
                line = '  - %s (%d): `%s`' % (what, len(items), v.id)
                if exp:
                    line += ', expected `%s`' % exp
                if got:
                    line += ', got `%s`' % got.replace('`', "'")
                w(line)
        w('')

    with open(os.path.join(ROOT, 'COMPATIBILITY.md'), 'w') as f:
        f.write('\n'.join(L) + '\n')
    print('levels:', dict(levels))
    for t in tools:
        print('%-12s %s' % (t, dict(collections.Counter(oc[t].values()))))


if __name__ == '__main__':
    main()
