# SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0

"""Recompute the article's medians and check each reported crossing."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parent / "data"
GROUP = ("host", "case", "mode", "miss", "arch", "method")


def read(file):
    with (DATA / file).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            yield tuple(row[key] for key in GROUP), row


def check_crossing(k, candidate, other):
    def difference(n):
        return (candidate["setup"] - other["setup"]) + n * (
            candidate["pass"] - other["pass"]
        )

    if k is None:
        assert candidate["pass"] > other["pass"] or (
            candidate["pass"] == other["pass"] and difference(1) >= 0
        )
    else:
        assert candidate["pass"] <= other["pass"]
        assert k >= 1 and difference(k) < 0
        assert k == 1 or difference(k - 1) >= 0


def verify(prefix):
    if not __debug__:
        raise RuntimeError("Run without Python's -O flag so assertions are active.")
    groups = defaultdict(list)
    checksums = defaultdict(set)
    for key, row in read(prefix + "passes.csv"):
        groups[key].append(row)
        checksums[key[1:4]].add(row["checksum"])
    assert all(len(values) == 1 for values in checksums.values())

    rows = json.loads((DATA / (prefix + "data.json")).read_text(encoding="utf-8"))["results"]
    results = {tuple(str(r[k]) for k in GROUP): r for r in rows}
    assert len(results) == len(rows) and results.keys() == groups.keys()
    comparisons = 0
    for key, row in results.items():
        passes = groups[key]
        assert sorted(int(p["rep"]) for p in passes) == list(range(7))
        assert {int(p["setup_ns"]) for p in passes} == {row["setup"]}
        assert {int(p["bytes"]) for p in passes} == {row["bytes"]}
        elapsed = median(int(p["pass_ns"]) for p in passes)
        assert row["pass"] == elapsed and row["ns"] == elapsed / row["queries"]
        cycles = [int(p["cycles"]) for p in passes if p["cycles"]]
        expected = median(cycles) / row["queries"] if len(cycles) == 7 else None
        assert row["cycles"] == expected
        if "k" not in row:
            continue
        controls = {
            other[-1]: ref
            for other, ref in results.items()
            if other[:4] == key[:4]
            and other[-2] in {key[-2], "rust"}
            and other != key
        }
        assert controls.keys() == row["k"].keys()
        for method, other in controls.items():
            check_crossing(row["k"][method], row, other)
            comparisons += 1
    print(f"Verified {len(groups)} medians and {comparisons} comparisons.")


if __name__ == "__main__":
    verify("")
    verify("repeat-")
    verify("root-")
    verify("root-repeat-")
