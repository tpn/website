# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Generate the two comparison streams from the public exchange membership bitmap."""
import gzip
import hashlib
import io
from pathlib import Path
import random
import re
import sys
import zipfile

bitmap = Path("exchanges.bin.gz")
if len(sys.argv) == 2:
    raw = Path(sys.argv[1]).read_bytes()
    bits = bytearray(125000)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.read("CoCodeAssignment_Utilized_AllStates_Public.txt").splitlines()
    for row in rows[1:]:
        cols = [v.strip() for v in row.split(b"\t")]
        if not row:
            continue
        if cols[6] == b"AS" and cols[10] == b"Yes":
            assert re.fullmatch(rb"[0-9]{3}-[0-9]{3}", cols[1])
            code = int(cols[1].replace(b"-", b""))
            bits[code // 8] |= 1 << (code % 8)
    if bitmap.exists():
        assert bits == gzip.decompress(bitmap.read_bytes()), "different report date"
    else:
        bitmap.write_bytes(gzip.compress(bits, mtime=0))
bits = gzip.decompress(bitmap.read_bytes())
assert len(bits) == 125000
keys = [row.strip().split("|", 1)[0] for row in
        Path("google/resources/geocoding/en/1.txt").read_text(encoding="utf-8").splitlines()
        if row.strip() and not row.strip().startswith("#")]
ids = {k:i for i,k in enumerate(sorted(keys))}
assert len(ids) == len(keys) == 32498
assert {len(k) for k in keys} == {4, 5, 6, 7}
rows = []
for code in range(1000000):
    if not bits[code // 8] & (1 << (code % 8)):
        continue
    query = f"1{code:06d}"
    key = next((query[:i] for i in range(7,3,-1) if query[:i] in ids), None)
    rows.append(f"{ids.get(key, 4294967295)}\t{query}\n")
assert len(rows) == 198011
for name in ("sorted", "shuffle"):
    if name == "shuffle":
        random.Random(20261221).shuffle(rows)
    path = Path(f"nanp-{name}.tsv")
    data = "".join(rows).encode("ascii")
    path.write_bytes(data)
    print(hashlib.sha256(data).hexdigest(), path)
