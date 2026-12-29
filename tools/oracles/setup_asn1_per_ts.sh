#!/bin/sh
# Reproducible install of the asn1-per-ts oracle (https://github.com/sysdevrun/asn1-per-ts)
# into .build/asn1-per-ts/ (ignored by git).  Needs Node >= 18 and npm.
#
#     sh tools/oracles/setup_asn1_per_ts.sh            # pinned version
#     ASN1_PER_TS_VERSION=2.2.0 sh tools/oracles/setup_asn1_per_ts.sh
set -eu

VERSION="${ASN1_PER_TS_VERSION:-2.3.0}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$ROOT/.build/asn1-per-ts"

mkdir -p "$DEST"
cd "$DEST"
if [ ! -f package.json ]; then
    printf '{\n  "name": "asn1-per-ts-oracle",\n  "private": true,\n  "type": "module"\n}\n' > package.json
fi
npm install --no-audit --no-fund --save-exact "asn1-per-ts@$VERSION"
node -e '
const v = JSON.parse(require("fs").readFileSync("node_modules/asn1-per-ts/package.json", "utf8")).version;
console.log("asn1-per-ts " + v + " installed in " + process.cwd() + " (node " + process.version + ")");
'
