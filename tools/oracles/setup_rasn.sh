#!/usr/bin/env bash
# Setup of the rasn oracle adapter (tools/oracles/rasn_oracle.py).
#
# Needs a Rust toolchain (cargo, rustc; rustfmt is used when present) and access to
# crates.io.  Builds, in release mode and with the versions pinned in
# tools/oracles/rasn_driver/Cargo.lock:
#
#   rasn-oracle-gen   rasn-compiler =0.16.0 as a library, turns ASN.1 modules into Rust
#   rasn_oracle_rt    runtime of the per-module test binaries, with rasn =0.30.0
#
# and writes .build/rasn/deps.json, which tells rasn_oracle.py where the rlibs are so
# that it can compile the per-module test binaries with rustc directly (one shared set
# of dependencies, compiled once).
#
# Re-run after changing anything in tools/oracles/rasn_driver/ (rasn_oracle.py does it
# by itself when the sources are newer than deps.json).  `--clean` removes .build/rasn first.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SRC="$HERE/rasn_driver"
OUT="$ROOT/.build/rasn"

if [ "${1:-}" = "--clean" ]; then
    rm -rf "$OUT"
fi
mkdir -p "$OUT"

command -v cargo >/dev/null || { echo "cargo not found: install a Rust toolchain (https://rustup.rs)" >&2; exit 1; }

echo "rasn setup: $(cargo --version), $(rustc --version)"
echo "rasn setup: building rasn, rasn-compiler and the driver crates (about 1.5 min the first time)"
cargo build --release --locked --manifest-path "$SRC/Cargo.toml" --target-dir "$OUT/target" \
    --message-format=json >"$OUT/cargo-messages.json"

python3 - "$OUT" "$SRC" <<'EOF'
import hashlib, json, os, subprocess, sys
out, src = sys.argv[1], sys.argv[2]
dirs, extern, gen, versions = set(), {}, None, {}
for line in open(os.path.join(out, 'cargo-messages.json')):
    line = line.strip()
    if not line.startswith('{'):
        continue
    d = json.loads(line)
    if d.get('reason') != 'compiler-artifact':
        continue
    name = d['target']['name']
    for f in d['filenames']:
        if f.endswith(('.rlib', '.so', '.dylib', '.dll')):
            dirs.add(os.path.dirname(f))
            if name in ('rasn', 'rasn_oracle_rt') and f.endswith('.rlib'):
                extern[name] = f
    if d.get('executable') and name == 'rasn-oracle-gen':
        gen = d['executable']
    pid = d['package_id']                      # .../index#rasn@0.30.0
    for crate in ('rasn', 'rasn-compiler'):
        if pid.endswith('#%s@%s' % (crate, pid.rsplit('@', 1)[-1])):
            versions[crate] = pid.rsplit('@', 1)[-1]
assert gen and set(extern) == {'rasn', 'rasn_oracle_rt'} and set(versions) == {'rasn', 'rasn-compiler'}, \
    (gen, extern, versions)
# the stamp invalidates the per-module caches when the toolchain or the driver changes
h = hashlib.sha256()
h.update(subprocess.run(['rustc', '--version'], capture_output=True).stdout)
for base, _, files in sorted(os.walk(src)):
    for fn in sorted(files):
        h.update(fn.encode())
        h.update(open(os.path.join(base, fn), 'rb').read())
deps = {'versions': versions, 'gen': gen, 'extern': extern, 'L': sorted(dirs), 'stamp': h.hexdigest()[:16]}
tmp = os.path.join(out, 'deps.json.tmp')
json.dump(deps, open(tmp, 'w'), indent=1)
os.replace(tmp, os.path.join(out, 'deps.json'))
print('rasn setup: rasn %s, rasn-compiler %s -> %s' % (versions['rasn'], versions['rasn-compiler'],
                                                      os.path.join(out, 'deps.json')))
EOF
