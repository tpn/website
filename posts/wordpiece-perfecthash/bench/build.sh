#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
# Run once in a fresh unpacked directory on Linux x86-64.
set -euo pipefail
cd "$(dirname "$0")"
top=$PWD
export TOKENIZERS_PARALLELISM=false RAYON_NUM_THREADS=1
export RUSTFLAGS='-C target-cpu=native' CFLAGS=-march=native CXXFLAGS=-march=native
export PH_SDK="$top/sdk" PH_EXAMPLE="$top/examples/string-prefix-perfecthash"
jobs=${JOBS:-4}

curl -fsSL --retry 3 -o vocab.txt https://huggingface.co/google-bert/bert-base-uncased/resolve/86b5e0934494bd15c9632b12f734a8a67f723594/vocab.txt
curl -fsSL --retry 3 -o dev-v2.0.json https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json
sha256sum -c hf022/inputs.sha256
mkdir sdk-src
base=https://codeload.github.com/tpn/perfecthash/tar.gz
curl -fsSL --retry 3 "$base/bd1e52d1237eb69709997641b830953a6a067a8d" | tar -xz --strip-components=1 -C sdk-src
curl -fsSL --retry 3 "$base/ca03b8ccd5edf35497c3cecf240fe3545202e1de" | tar -xz --strip-components=1 --wildcards '*/examples/string-prefix-perfecthash/*'
sha256sum -c source.sha256
cmake -S sdk-src -B sdk-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DPERFECTHASH_VERSION_OVERRIDE=0.74.0 \
    -DPERFECTHASH_BUILD_PROFILE=online-rawdog-jit -DBUILD_TESTING=OFF
cmake --build sdk-build -j "$jobs"
cmake --install sdk-build --prefix "$PH_SDK"
export LD_LIBRARY_PATH="$PH_SDK/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for release in hf1 hf022; do
    (
        cd "$release"
        cp ../vocab.txt ../dev-v2.0.json .
        if [[ "$release" == hf1 ]]; then
            python3 inputs.py
            python3 prepare.py
        fi
        sha256sum -c inputs.sha256
        cargo build --release --locked -j "$jobs"
        CHECK_ONLY=1 target/release/wordpiece-comparison 1
    )
done
