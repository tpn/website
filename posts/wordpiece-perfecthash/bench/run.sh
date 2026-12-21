#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"
top=$PWD
export LD_LIBRARY_PATH="$top/sdk/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export TOKENIZERS_PARALLELISM=false RAYON_NUM_THREADS=1
unset CHECK_ONLY
out=$(mktemp -d "$top/results-local.XXXXXXXX")
echo "Saving results in $out"
for release in hf022 hf1; do
    (
        cd "$release"
        sha256sum -c inputs.sha256
        dest=$out/$release
        mkdir "$dest"
        for n in 1 2; do
            taskset -c "${CPU:?Set CPU to one idle logical CPU}" \
                target/release/wordpiece-comparison "$n" > "$dest/trial$n.csv" 2> "$dest/trial$n.log"
        done
        python3 ../summarize.py "$dest"/trial*.csv | tee "$dest/summary.csv"
    )
done
