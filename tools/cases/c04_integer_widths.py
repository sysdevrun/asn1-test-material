"""A sweep over every field width from 1 to 64 bits (and a few beyond)."""
from refuper.ir import *
from refuper.dsl import module, V

m = module('IntegerBitWidths', '02-integer', 'Constrained INTEGER: every field width from 1 to 72 bits',
           doc='''Type W<n> is INTEGER (0..2^n - 1) and takes exactly n bits; type P<n> is
           INTEGER (0..2^n), one value more, and takes n + 1 bits.  The values look for arithmetic
           that breaks at 31, 32, 53 or 64 bits.''',
           clauses=['11.5', '11.5.6', '13.2.2'], tags=['integer', 'constrained', 'bit-width'])
for n in list(range(1, 65)) + [65, 72]:
    top = (1 << n) - 1
    pattern = int(('10' * n)[:n], 2)
    vals = [0, top]
    for x in (1, top - 1, pattern, top >> 1, (top >> 1) + 1):
        if x not in vals and 0 <= x <= top:
            vals.append(x)
    big = ['bigint'] if n > 53 else []
    m.add('W%d' % n, Integer(0, top), vals, tags=big)
    m.add('P%d' % n, Integer(0, top + 1), [0, top, V(top + 1, 'the single value that needs bit %d' % (n + 1))],
          tags=['bigint'] if n >= 53 else [])

m = module('IntegerSignedWidths', '02-integer', 'Constrained INTEGER: signed ranges of every width up to 64 bits',
           doc='Type S<n> is INTEGER (-2^(n-1)..2^(n-1) - 1): n bits holding value - lower bound, not a '
               "2's-complement number.",
           clauses=['11.5', '13.2.2'], tags=['integer', 'constrained', 'bit-width', 'negative-values'])
for n in range(1, 65):
    lo, hi = -(1 << (n - 1)), (1 << (n - 1)) - 1
    vals = []
    for x in (lo, hi, 0, -1, 1, lo + 1, hi - 1):
        if lo <= x <= hi and x not in vals:
            vals.append(x)
    m.add('S%d' % n, Integer(lo, hi), vals, tags=['bigint'] if n > 54 else [])
