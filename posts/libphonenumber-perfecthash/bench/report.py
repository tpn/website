# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Check the expected matrix and preserve warmups alongside timed passes."""
import csv
import statistics
import sys
from pathlib import Path

root = Path(sys.argv[1])
methods = ["stock", "ph", "numeric", "control"]
raw, setup, summary = [], [], []
map_only = sys.argv[2:] == ["map"]
for stage in (["map"] if map_only else ["map", "geo", "parse"]):
    for dataset in ("shuffle", "sorted"):
        for order in ("forward", "reverse"):
            stem = root / f"{stage}-{dataset}-{order}"
            with stem.with_suffix(".csv").open() as fd:
                records = list(csv.DictReader(fd))
            assert len(records) == 36
            times = {m: [] for m in methods}
            sequence = methods if order == "forward" else methods[::-1]
            for i, row in enumerate(records):
                assert row["stage"] == stage and row["order"] == order
                assert row["method"] == sequence[i % 4] and int(row["pass"]) == i // 4 - 2
                assert int(row["count"]) == 198011 and int(row["ns"]) > 0
                assert int(row["nonempty"]) > 0 and int(row["bytes"]) > 0
                if int(row["pass"]) >= 0:
                    times[row["method"]].append(int(row["ns"]) / int(row["count"]))
                raw.append(dict(stage=stage, dataset=dataset, **{k:v for k,v in row.items() if k != "stage"}))
            line, = (s for s in stem.with_suffix(".err").read_text().splitlines()
                     if s.startswith("setup_ns "))
            numbers = {k:int(v) for k,v in (f.split("=") for f in line.split()[1:])}
            assert set(numbers) == set(methods) | {"ph_index_bytes"}
            setup.append(dict(stage=stage, dataset=dataset, order=order, **numbers))
            stock = statistics.median(times["stock"])
            for method, values in times.items():
                ns = statistics.median(values)
                summary.append(dict(stage=stage, dataset=dataset, order=order, method=method,
                                    median_ns=f"{ns:.6f}", min_ns=f"{min(values):.6f}",
                                    max_ns=f"{max(values):.6f}", stock_over_method=f"{stock/ns:.6f}"))
for subset in ([["map"]] if map_only else [["map"], ["geo", "parse"]]):
    totals = {(r["nonempty"], r["bytes"]) for r in raw if r["stage"] in subset}
    assert len(totals) == 1, totals
for name, rows in [("setup", setup), ("results", raw), ("summary", summary)]:
    with (root / f"{name}.csv").open("w", newline="") as fd:
        out = csv.DictWriter(fd, list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
print((root / "summary.csv").read_text())
