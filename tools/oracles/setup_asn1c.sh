#!/bin/sh
# Install the asn1c compiler used by tools/oracles/asn1c_oracle.py.
#
#   tools/oracles/setup_asn1c.sh            build the pinned commit (skipped if already there)
#   tools/oracles/setup_asn1c.sh --force    rebuild from scratch
#
# What is built: the maintained fork https://github.com/mouse07410/asn1c (branch
# vlm_master), at the commit pinned below, under .build/asn1c/ (ignored by git):
#
#   .build/asn1c/src/       the checkout
#   .build/asn1c/install/   bin/asn1c, share/asn1c/ (skeletons), COMMIT (what was built)
#
# Environment:
#   ASN1C_REF    commit, tag or branch to build (default: the pinned commit)
#   ASN1C_REPO   repository URL
#   ASN1C_BUILD  build directory (default: <repo>/.build/asn1c)
#
# If the fork cannot be built, the distribution package (asn1c 0.9.28) is installed as a
# last resort.  Note that asn1c_driver.c is written against the API of the fork
# (asn_encode_to_new_buffer, asn_check_constraints_with_syntax, ...), which 0.9.28 lacks:
# the adapter would have to be ported before it can use that package.
set -eu

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
BUILD=${ASN1C_BUILD:-$ROOT/.build/asn1c}
REPO=${ASN1C_REPO:-https://github.com/mouse07410/asn1c}
REF=${ASN1C_REF:-2483a0168f2c6854f7cd59f39fd18fd9f19a8487}     # vlm_master, 2026-12-17
FORCE=no
[ "${1:-}" = "--force" ] && FORCE=yes

if [ "$FORCE" = no ] && [ -x "$BUILD/install/bin/asn1c" ] && [ -f "$BUILD/install/COMMIT" ] \
   && [ "$(cat "$BUILD/install/COMMIT")" = "$REF" ]; then
    echo "asn1c $REF is already installed in $BUILD/install"
    exit 0
fi

SUDO=
[ "$(id -u)" = 0 ] || SUDO=sudo

apt_install() {
    # other jobs may hold the dpkg lock for a while: retry
    n=0
    until $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@"; do
        n=$((n + 1))
        [ $n -lt 30 ] || return 1
        sleep 5
    done
}

missing=
for tool in git gcc make autoreconf automake libtoolize bison flex; do
    command -v $tool >/dev/null 2>&1 || missing="$missing $tool"
done
if [ -n "$missing" ]; then
    echo "installing build tools (missing:$missing)"
    apt_install git build-essential autoconf automake libtool bison flex
fi

build_fork() {
    rm -rf "$BUILD/src" "$BUILD/install"
    mkdir -p "$BUILD/src"
    cd "$BUILD/src"
    git init -q .
    git remote add origin "$REPO"
    git fetch -q --depth 1 origin "$REF"
    git checkout -q FETCH_HEAD
    autoreconf -iv >"$BUILD/autoreconf.log" 2>&1
    ./configure --prefix="$BUILD/install" >"$BUILD/configure.log" 2>&1
    make -j"$(nproc 2>/dev/null || echo 2)" >"$BUILD/make.log" 2>&1
    make install >"$BUILD/install.log" 2>&1
    git rev-parse HEAD >"$BUILD/install/COMMIT"
    "$BUILD/install/bin/asn1c" -h 2>&1 | head -1
}

mkdir -p "$BUILD"
if (build_fork); then
    echo "installed asn1c $(cat "$BUILD/install/COMMIT") in $BUILD/install"
    echo "modules compiled by an earlier asn1c are rebuilt automatically (cache key includes the version)"
else
    echo "could not build $REPO at $REF (see the logs in $BUILD)" >&2
    echo "falling back to the distribution package; asn1c_oracle.py needs porting to use it" >&2
    apt_install asn1c
    asn1c -h 2>&1 | head -1
    exit 1
fi
