# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Audit pass CSVs and report per-trial medians."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
from statistics import median
import sys

def summarize(path):
    with path.open() as source:
        rows = list(csv.DictReader(source))
    assert len({row['trial'] for row in rows}) == 1
    trial = rows[0]['trial']
    assert len(rows) == len({(r['mode'], r['round'], r['position']) for r in rows})
    groups = defaultdict(list)
    for row in rows:
        n, ns = int(row['records']), int(row['elapsed_ns'])
        assert ns > 0 and n > 0
        assert abs(ns/n - float(row['ns_per_record'])) < 5.1e-7
        groups[(row['mode'], row['method'])].append(row)
    methods = list(dict.fromkeys(r['method'] for r in rows))
    assert 'hf' in methods
    for (mode,method),samples in groups.items():
        assert len(samples)==8 and {int(r['round']) for r in samples}==set(range(1,9))
        assert Counter(int(r['position']) for r in samples)==Counter({i+1:8//len(methods) for i in range(len(methods))})
        assert len({(r['records'],r['tokens']) for r in rows if r['mode']==mode}) == 1
        timings=[int(r['elapsed_ns'])/int(r['records']) for r in samples]
        base=median(int(r['elapsed_ns'])/int(r['records']) for r in groups[(mode,'hf')])
        print(f"{trial},{mode},{method},{median(timings):.4f},{min(timings):.4f},{max(timings):.4f},{base/median(timings):.6f}")

print("trial,mode,method,median_ns_per_record,min_ns_per_record,max_ns_per_record,hf_over_method")
for p in sys.argv[1:]:
    summarize(Path(p))
