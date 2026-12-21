# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check the archived results without downloading data or running benchmarks."""
from collections import Counter
import csv
import gzip
import hashlib
import json
from itertools import product
from pathlib import Path
import statistics as stats
import sys

base = Path(__file__).resolve().parent
root = Path(sys.argv[1]) if len(sys.argv) > 1 else base
def read(file):
    with (root / file).open() as handle:
        return list(csv.DictReader(handle))

sources = json.loads((base / "sources.json").read_text())
snapshot = (base / "exchanges.bin.gz").read_bytes()
assert hashlib.sha256(snapshot).hexdigest() == sources["membership_sha256"]
bits = gzip.decompress(snapshot)
assert len(bits) == 125000 and sum(b.bit_count() for b in bits) == 198011
with (base / "counts.csv").open() as fd:
    counts = list(csv.DictReader(fd))
assert sum(int(row["count"]) for row in counts) == 198011
assert sum(int(row["count"]) for row in counts if row["map_result"] == "hit") == 196657
assert sum(int(row["count"]) for row in counts if row["geocoder_result"] == "nonempty") == 197986
with (base / "sentinels.csv").open() as fd:
    sentinels = list(csv.DictReader(fd))
assert sorted(row["dataset"] for row in sentinels) == ["shuffle", "sorted"]
for row in sentinels:
    assert int(row["unique_tags"]) == 32498 and int(row["distinct_hit_keys"]) == 29673
    assert int(row["queries"]) == 198011 and int(row["hits"]) == 196657 and int(row["misses"]) == 1354
times, totals = {}, {}
stages = ["map"] if sys.argv[2:] == ["map"] else ["map", "geo", "parse"]
datasets = ["sorted", "shuffle"]
orders = ["forward", "reverse"]
methods = ["stock", "ph", "numeric", "control"]
matrix = list(product(stages, datasets, orders))
for r in read("results.csv"):
    key = (r["stage"], r["dataset"], r["order"], r["method"], int(r["pass"]))
    assert key not in times and int(r["count"]) == 198011 and int(r["ns"]) > 0
    assert int(r["nonempty"]) == (196657 if r["stage"] == "map" else 197986)
    kind = "map" if r["stage"] == "map" else "geo"
    assert int(r["bytes"]) > 0 and int(r["bytes"]) == totals.setdefault(kind, int(r["bytes"]))
    times[key] = int(r["ns"]) / int(r["count"])
assert set(times) == set(product(stages, datasets, orders, methods, range(-2,7)))
medians = {}
for r in read("summary.csv"):
    key = (r["stage"], r["dataset"], r["order"], r["method"])
    assert key not in medians
    values = [times[key + (i,)] for i in range(7)]
    stock = [times[key[:3] + ("stock", i)] for i in range(7)]
    mid = stats.median(values)
    medians[key] = mid
    for name, value in {"median_ns":mid, "min_ns":min(values), "max_ns":max(values),
                        "stock_over_method":stats.median(stock)/mid}.items():
        assert abs(value - float(r[name])) < 5.01e-7
assert set(medians) == set(product(stages, datasets, orders, methods))
setups = read("setup.csv")
assert Counter((r["stage"], r["dataset"], r["order"]) for r in setups) == Counter(matrix)
assert all(int(r["ph_index_bytes"]) > 0 and all(int(r[m]) > 0 for m in methods) for r in setups)
print("stage input order stock ph numeric control [ns per query]")
for key in matrix:
    print(*key, *(f"{medians[key+(m,)]:.3f}" for m in methods))
print("Median PhPrefix setup (ms)", stats.median(int(r["ph"]) for r in setups) / 1e6)
print("Checked", len(times), "passes and", len(medians), "medians.")
