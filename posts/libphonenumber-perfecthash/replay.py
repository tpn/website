# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Replay the length decisions on the +1 table after running fixtures.py."""
from collections import Counter
from pathlib import Path

source = Path("google/resources/geocoding/en/1.txt")
table = dict(line.split("|", 1) for line in source.read_text(encoding="utf-8").splitlines()
             if line and not line.startswith("#"))
keys = sorted(table)
lengths = sorted({len(k) for k in keys}, reverse=True)
assert lengths == [7, 6, 5, 4]
print("Stored prefixes by length", Counter(map(len, keys)))


def bucket(sample):
    return (int.from_bytes(sample.encode("ascii"), "big") * 0x9e3779b9 >> 24) & 255


first = [set() for _ in range(256)]
# No sample of byte 4 can exclude a four-byte prefix.
second = [{4} for _ in range(256)]
for key in keys:
    first[bucket(key[:3])].add(len(key))
    if len(key) >= 5:
        second[bucket(key[3:5])].add(len(key))

min_key = min(map(int, keys))
matches = Counter()
remaining = Counter()
probes = searches = 0
for row in Path("nanp-sorted.tsv").read_text(encoding="ascii").splitlines():
    expected, digits = row.split()
    keep = first[bucket(digits[:3])] & second[bucket(digits[3:5])]
    remaining[len(keep)] += 1
    hit = next((n for n in lengths if digits[:n] in table), 0)
    assert (not hit and int(expected) == 0xffffffff) or (
        hit in keep and keys[int(expected)] == digits[:hit]
    )
    # All four-digit candidates are >= the smallest table key. The stock
    # search cannot stop below its first element at any longer length.
    assert int(digits[:4]) >= min_key
    matches[hit] += 1
    searches += sum(n >= hit for n in lengths)
    probes += sum(n >= hit for n in keep)
    if digits in ("1201200", "1201201", "1203200", "1203400", "1670233"):
        print(digits, sorted(keep, reverse=True), hit, table.get(digits[:hit]))
print("Match lengths (0 for miss)", matches)
print("Length count after filter", remaining)
print("Stock searches", searches, "PhPrefix probes", probes)
assert sum(matches.values()) == 198011 and matches[0] == 1354
assert probes == 520581
