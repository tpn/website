#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
sdk=bd1e52d1237eb69709997641b830953a6a067a8d
ph=ca03b8ccd5edf35497c3cecf240fe3545202e1de
for sha in "$sdk" "$ph"; do
    if [[ ! -e "$sha.tar.gz" ]]; then
        curl -fLsS "https://codeload.github.com/tpn/perfecthash/tar.gz/$sha" -o "$sha.tar.gz"
    fi
done
echo "03efd22d2fa971bb128e67ecb6ed7f9606cff1ca6b2f5f729205dbb9c4e1a26e  $sdk.tar.gz" | sha256sum -c -
echo "0f14eff6128dfb0c9916c47baed957d12c454aa05e8deb170909e2fd412445e0  $ph.tar.gz" | sha256sum -c -
mkdir -p sdk-src ph-src
tar -C sdk-src -xzf "$sdk.tar.gz" --strip-components=1
tar -C ph-src -xzf "$ph.tar.gz" --strip-components=1 "perfecthash-$ph/examples/string-prefix-perfecthash"
cmake -S sdk-src -B sdk-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DPERFECTHASH_BUILD_PROFILE=online-rawdog-jit -DBUILD_TESTING=OFF \
    -DPERFECTHASH_VERSION_OVERRIDE=0.74.0
cmake --build sdk-build --parallel "${JOBS:-4}"
cmake --install sdk-build --prefix "$PWD/sdk"
