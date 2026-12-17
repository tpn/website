# SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0

"""Replay the numbered 250,000-prefix stream without timing a hash table."""

import sys
from bisect import bisect_right
from pathlib import Path


def buckets(key):
    # Only this workload is modeled. All keys and queries have 3+ bytes.
    codes = [int.from_bytes(key[:3], "big")]
    codes.extend(
        int.from_bytes(key[end - 1 : end + 1], "big")
        for end in range(4, min(29, len(key)), 4)
    )
    return [(code * 0x9E3779B9 >> 24) & 255 for code in codes]


def replay(folder):
    keys = (folder / "keys.txt").read_bytes().splitlines()
    lengths = sorted(set(map(len, keys)))
    if len(keys) != 250_000 or len(lengths) != 35 or lengths[0] < 3:
        raise ValueError("Use the 250,000 numbered tracer prefixes.")
    roots = {key[:3] for key in keys}
    columns = [[0] * 256 for _ in range(8)]
    bits = {length: 1 << i for i, length in enumerate(lengths)}
    for key in keys:
        for column, bucket in zip(columns, buckets(key)):
            column[bucket] |= bits[len(key)]
    for length, bit in bits.items():
        for column in columns[len(buckets(bytes(length))) :]:
            for i in range(256):
                column[i] |= bit

    misses = exact = first = empty = before = after = single = 0
    for line in (folder / "queries.tsv").read_bytes().splitlines():
        expected, query = line.split(b"\t", 1)
        if int(expected) != 0xFFFFFFFF:
            continue
        misses += 1
        exact += query[:3] not in roots
        indices = buckets(query)
        first += columns[0][indices[0]] == 0
        mask = (1 << len(lengths)) - 1
        for column, index in zip(columns, indices):
            mask &= column[index]
        empty += mask == 0
        count = bisect_right(lengths, len(query))
        before += count
        remaining = (mask & ((1 << count) - 1)).bit_count()
        single += remaining == 1
        after += remaining
    print(f"{len(roots)} roots, {misses} misses")
    print(f"Rejected by exact root {exact}, first column {first}, all columns {empty}")
    print(f"Eligible length probes {before} -> {after}, one remaining on {single} misses")


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
