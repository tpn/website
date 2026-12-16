# SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0

"""Rebuild the six text dictionaries from local source trees."""

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path


def save(output, name, strings):
    keys = sorted(s for s in set(strings) if s and s.isascii() and s.isprintable())
    if not keys:
        raise ValueError(f"No {name} entries found. Check the input paths.")
    payload = "".join(s + "\n" for s in keys).encode("ascii")
    target = output / (name + ".txt")
    with target.open("xb") as file:
        file.write(payload)
    print(hashlib.sha256(payload).hexdigest(), target.name, sep="  ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory")
    parser.add_argument("tracer", type=Path, help="tracer repository root")
    parser.add_argument("urlparse", type=Path, help="CPython test_urlparse.py")
    parser.add_argument("services", type=Path, help="botocore/data")
    parser.add_argument("schemas", type=Path, help="ajv/lib/refs")
    args = parser.parse_args()

    names = (args.tracer / "Python/Python27-Exports.txt").read_text().splitlines()
    for file in (args.tracer / "StringTable2Test").glob("*.cpp"):
        names.extend(re.findall(r"TEST_METHOD\((\w+)\)", file.read_text()))
    kernels = (args.tracer / "Cu/TraceStoreKernels.cu").read_text()
    for name in ["SinglePrecisionAlphaXPlusY", "DeltaTimestamp"]:
        if name not in kernels:
            raise ValueError(f"Missing kernel name {name}")
        names.append(name)

    definitions = (args.tracer / "StringTable2/StringTableTestGlue.c").read_text()
    table = definitions.split("STRING_ARRAY16 NtfsStringArray16 =")[1].split(");")[0]
    ntfs = re.findall(r'RTL_CONSTANT_STRING\("([^"]+)"\)', table)
    sites = [
        node.value
        for node in ast.walk(ast.parse(args.urlparse.read_bytes()))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.startswith(("http://", "https://"))
    ]

    routes, docs, properties = set(), set(), set()
    for file in args.services.glob("*/*/service-2.json"):
        text = file.read_text()
        for op in json.loads(text)["operations"].values():
            routes.add(op["http"]["requestUri"])
        docs.update(re.findall(r"https?://docs\.aws\.amazon\.com/[A-Za-z0-9_./#-]+", text))
    for file in args.schemas.rglob("*.json"):
        json.loads(file.read_text(), object_hook=lambda obj: properties.update(obj))

    args.output.mkdir()
    save(args.output, "tracer", names)
    save(args.output, "ntfs", ntfs)
    save(args.output, "urls", sites)
    save(args.output, "routes", routes - {"/"})
    save(args.output, "docs", docs)
    save(args.output, "json", properties)


if __name__ == "__main__":
    main()
