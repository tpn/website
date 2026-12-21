#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
: "${CPU:?Set CPU to an idle logical CPU}"
out=${1:-timings}
mkdir -p "$out"
sha256sum -c inputs.sha256
sha256sum build/Probe >"$out/binary.sha256"
stages=(map geo parse)
if [[ ${2:-all} == map ]]; then stages=(map); fi
for stage in "${stages[@]}"; do
  for order in forward reverse; do
    sets="shuffle sorted"
    if [[ $order == reverse ]]; then sets="sorted shuffle"; fi
    for dataset in $sets; do
      path="$out/$stage-$dataset-$order"
      echo "$(date -u +%T) $path"
      taskset -c "$CPU" build/Probe "nanp-$dataset.tsv" "$stage" "$order" \
        > "$path.csv" 2> "$path.err" || { tail "$path.err"; exit 1; }
      tail -4 "$path.csv"
    done
  done
done
sha256sum -c inputs.sha256
sha256sum -c "$out/binary.sha256"
python3 report.py "$out" "${2:-all}"
