#!/usr/bin/env python3
"""Self-contained per-host PerfectHash SOTA benchmark worker.

Runs sequentially on a single quiescent host to avoid self-contention and writes:
  - pgo_vs_release.json
  - sota_delta_and_simd.json
  - cuda_chm02_and_crossover.json
  - gbench.json
  - campaign_sweeps.json
  - aot_and_isolated.json
"""

import argparse
import base64
import csv
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IS_WIN = os.name == "nt"
EXE = ".exe" if IS_WIN else ""

GOOD_HASHES = [
    "MultiplyShiftR",
    "MultiplyShiftRX",
    "Mulshrolate1RX",
    "Mulshrolate2RX",
    "Mulshrolate3RX",
    "Mulshrolate4RX",
]

# Known first-attempt seeds for HologramWorld-31016.keys (65,536 vertices, And mask)
HOLO_KNOWN_SEEDS = {
    "MultiplyShiftR": "0x41AD0EDF,0x5F8D672D,0xD09",
    "MultiplyShiftRX": "0xC2E3C0B7,0xE8D9CDF9,0x1B10",
    "Mulshrolate1RX": "0x39D252C1,0x6A37DC9E,0x0C041F10",
    "Mulshrolate2RX": "0x36B166E3,0x059700B5,0x1C080110",
    "Mulshrolate3RX": "0xF0192B55,0xD9C83970,0x0C1E0D10,0xD11A5847",
    "Mulshrolate4RX": "0xED1BAA28,0x5570F5A6,0x0E050810,0x76EA4FF2,0xBA628C02",
}


def compute_stats(vals):
    if not vals:
        return {"median": 0.0, "p10": 0.0, "p90": 0.0, "iqr": 0.0, "min": 0.0, "max": 0.0, "n": 0}
    s = sorted(float(v) for v in vals)
    n = len(s)

    def pct(p):
        if n == 1:
            return s[0]
        idx = p * (n - 1)
        lo = int(math.floor(idx))
        hi = int(math.ceil(idx))
        f = idx - lo
        return s[lo] * (1.0 - f) + s[hi] * f

    return {
        "median": round(pct(0.50), 4),
        "p10": round(pct(0.10), 4),
        "p90": round(pct(0.90), 4),
        "iqr": round(pct(0.75) - pct(0.25), 4),
        "min": round(s[0], 4),
        "max": round(s[-1], 4),
        "n": n,
    }


def read_ph_csv(directory: Path):
    csvs = list(directory.glob("PerfectHashTableCreate_*.csv"))
    if not csvs:
        return None
    with csvs[0].open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return rows[-1] if rows else None


def run_ph_create(exe_path: Path, keys_path: Path, algo: str, hash_fn: str, mask: str,
                  conc: int, extra_args: list, env=None, timeout=180):
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        cmd = [
            str(exe_path),
            str(keys_path),
            str(td_path),
            algo,
            hash_fn,
            mask,
            str(conc),
            "--GraphImpl=3",
            "--Silent",
            *extra_args,
        ]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, env=env, text=True, capture_output=True, timeout=timeout)
            wall_ms = (time.perf_counter() - t0) * 1000.0
        except subprocess.TimeoutExpired:
            return {"ok": False, "timeout": True, "wall_ms": timeout * 1000.0}
        row = read_ph_csv(td_path)
        if proc.returncode != 0 or not row or row.get("TableCreateResult") != "S_OK":
            return {
                "ok": False,
                "rc": proc.returncode,
                "wall_ms": wall_ms,
                "stderr": (proc.stderr or "")[-400:],
                "stdout": (proc.stdout or "")[-400:],
            }
        return {"ok": True, "wall_ms": wall_ms, "csv": row}


# ---------------------------------------------------------------------------
# 1. PGO vs. Standard Release Head-to-Head
# ---------------------------------------------------------------------------
def run_pgo_vs_release(work: Path, out_dir: Path, base_env: dict):
    if (out_dir / "pgo_vs_release.json").exists() and (out_dir / "pgo_vs_release.json").stat().st_size > 1000:
        print("[1/6] pgo_vs_release.json already exists, preserving completed run.", flush=True)
        return
    rel_cbench = work / "build_cbench_rel" / f"ph_campaign_bench{EXE}"
    pgo_cbench = work / "build_cbench_pgo" / f"ph_campaign_bench{EXE}"
    rel_create = work / "build_main_rel" / "bin" / f"PerfectHashCreate{EXE}"
    pgo_create = work / "build_main_pgo" / "bin" / f"PerfectHashCreate{EXE}"
    rel_bench = work / "build_main_rel" / "bin" / f"perfecthash_benchmarks{EXE}"
    pgo_bench = work / "build_main_pgo" / "bin" / f"perfecthash_benchmarks{EXE}"
    keys_dir = work / "keys_cache"

    if not pgo_create.exists() or not pgo_bench.exists():
        print("[pgo] PGO binaries not present, skipping pgo_vs_release", flush=True)
        return

    print("[1/6] Running PGO vs. Standard Release head-to-head...", flush=True)

    def env_for(is_pgo: bool):
        e = dict(base_env)
        if IS_WIN:
            bdir = str(work / ("install_main_pgo" if is_pgo else "install_main_rel") / "bin")
            bdir2 = str(work / ("build_main_pgo" if is_pgo else "build_main_rel") / "bin")
            e["PATH"] = f"{bdir};{bdir2};{e.get('PATH', '')}"
        return e

    # A) Alternating PerfectHashCreate CLI runs (7 pairs each)
    cli_cases = [
        ("Solve_Holo31K_MSR_1T", keys_dir / "HologramWorld-31016.keys", "MultiplyShiftR", 1, ["--NoFileIo", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("Solve_U100K_MS4RX_1T", keys_dir / "Uniform32-100000.keys", "Mulshrolate4RX", 1, ["--NoFileIo", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("Solve_U100K_FastRange_1T", keys_dir / "Uniform32-100000.keys", "Mulshrolate4RX", 1, ["--NoFileIo", "--UseFastRange", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("Solve_U1M_MS4RX_MT", keys_dir / "Uniform32-1000000.keys", "Mulshrolate4RX", 0, ["--NoFileIo", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
    ]

    cli_results = []
    for label, kpath, hfn, conc, xflags in cli_cases:
        rel_solve_us, pgo_solve_us = [], []
        rel_wall_ms, pgo_wall_ms = [], []
        pair_ratios = []
        reps = 5 if "1M" in label else 9
        for r in range(reps):
            order = [("rel", rel_create, False), ("pgo", pgo_create, True)]
            if r % 2 == 1:
                order.reverse()
            pair = {}
            for tag, exe, isp in order:
                res = run_ph_create(exe, kpath, "Chm01", hfn, "And", conc, xflags, env=env_for(isp))
                if res["ok"]:
                    sus = float(res["csv"]["SolveMicroseconds"])
                    pair[tag] = sus
                    if tag == "rel":
                        rel_solve_us.append(sus)
                        rel_wall_ms.append(res["wall_ms"])
                    else:
                        pgo_solve_us.append(sus)
                        pgo_wall_ms.append(res["wall_ms"])
            if "rel" in pair and "pgo" in pair and pair["pgo"] > 0:
                pair_ratios.append(pair["rel"] / pair["pgo"])
        cli_results.append({
            "case": label,
            "release_solve_us": compute_stats(rel_solve_us),
            "pgo_solve_us": compute_stats(pgo_solve_us),
            "release_wall_ms": compute_stats(rel_wall_ms),
            "pgo_wall_ms": compute_stats(pgo_wall_ms),
            "paired_speedup": compute_stats(pair_ratios),
        })
        print(f"  [pgo-cli] {label}: rel={compute_stats(rel_solve_us)['median']}us pgo={compute_stats(pgo_solve_us)['median']}us speedup={compute_stats(pair_ratios)['median']}x", flush=True)

    # B) Google Benchmark subset on Release vs PGO (5 repetitions each)
    gb_filter = (
        "BM_Solve_ST/MSR/Uniform32/31016/31016|"
        "BM_Solve_ST/MS2RX/Uniform32/100000/100000|"
        "BM_Solve_Bipartite_ST/MSR/Uniform32/32769/32769|"
        "BM_Solve_FastRange_ST/MSR/Uniform32/32769/32769|"
        "BM_Solve_PilotMphf_ST/Uniform32/100000/100000|"
        "BM_Solve_PilotMphf_MT/Uniform32/1000000/1000000|"
        "BM_Lookup_CRuntime_Scalar/MSR/31016/31016|"
        "BM_Lookup_CRuntime_Scalar/MSR/100000/100000|"
        "BM_Lookup_RawDog_Scalar/MSR/31016/31016|"
        "BM_Lookup_PilotMphf_Scalar/100000/100000|"
        "BM_Lookup_PilotMphf_Prefetch_Batch/1000000/1000000|"
        "BM_Lookup_CHM_Prefetch_Batch/MS4RX/1000000/1000000"
    )
    gbench_cmp = {}
    for tag, exe, isp in [("release", rel_bench, False), ("pgo", pgo_bench, True)]:
        out_f = out_dir / f"_gbench_{tag}_sub.json"
        cmd = [
            str(exe),
            "--gbench",
            f"--benchmark_filter={gb_filter}",
            "--benchmark_repetitions=5",
            "--benchmark_report_aggregates_only=true",
            "--benchmark_min_time=0.05s",
            f"--benchmark_out={out_f}",
            "--benchmark_out_format=json",
        ]
        subprocess.run(cmd, env=env_for(isp), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
        data = json.loads(out_f.read_text(encoding="utf-8"))
        out_f.unlink(missing_ok=True)
        gbench_cmp[tag] = [
            {
                "name": b["run_name"],
                "aggregate": b.get("aggregate_name"),
                "real_time": b["real_time"],
                "time_unit": b["time_unit"],
                "items_per_second": b.get("items_per_second", 0.0),
            }
            for b in data.get("benchmarks", [])
            if b.get("aggregate_name") in ("median", "cv")
        ]

    payload = {
        "cli_paired": cli_results,
        "gbench_comparison": gbench_cmp,
    }
    (out_dir / "pgo_vs_release.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Pre-SOTA (1ed2404) vs. Post-SOTA (eabf487) CPU Solver, SIMD HashKeys, & RawDog Delta
# ---------------------------------------------------------------------------
def run_sota_delta_and_simd(work: Path, out_dir: Path, base_env: dict, arch: str):
    print("[2/6] Running Pre-SOTA (1ed2404) vs Post-SOTA (eabf487) + SIMD HashKeys...", flush=True)
    base_create = work / "build_base_rel" / "bin" / f"PerfectHashCreate{EXE}"
    main_create = work / "build_main_rel" / "bin" / f"PerfectHashCreate{EXE}"
    pgo_create = work / "build_main_pgo" / "bin" / f"PerfectHashCreate{EXE}"
    base_bench = work / "build_base_rel" / "bin" / f"perfecthash_benchmarks{EXE}"
    main_bench = work / "build_main_rel" / "bin" / f"perfecthash_benchmarks{EXE}"
    keys_dir = work / "keys_cache"

    # A) 1ed2404 vs eabf487 Release vs eabf487 PGO across all 6 curated hashes
    solver_delta = []
    for ds_name, kfile, conc_list, reps in [
        ("Hologram31016_KnownSeed", keys_dir / "HologramWorld-31016.keys", [1], 9),
        ("Uniform31016_MultiAttempt", keys_dir / "Uniform32-31016.keys", [1, 0], 5),
        ("Hologram31016_MultiAttempt", keys_dir / "HologramWorld-31016.keys", [1, 0], 5),
        ("Uniform100K_MultiAttempt", keys_dir / "Uniform32-100000.keys", [1, 0], 5),
        ("Uniform1M_MultiAttempt", keys_dir / "Uniform32-1000000.keys", [1, 0], 3),
    ]:
        hashes_to_run = GOOD_HASHES if "1M" not in ds_name else ["Mulshrolate3RX", "Mulshrolate4RX"]
        for hfn in hashes_to_run:
            for conc in conc_list:
                # Match PerfectHashGoogleBenchmarks.cpp: avoid 25s single-thread unresized Hologram spins
                # on MSR/MSRX/MS1RX/MS2RX while still measuring all 6 hashes at MT (c=0) and on Uniform31016!
                if ds_name == "Hologram31016_MultiAttempt" and conc == 1 and hfn not in ("Mulshrolate3RX", "Mulshrolate4RX"):
                    continue
                if "KnownSeed" in ds_name:
                    xargs = ["--NoFileIo", "--SkipTestAfterCreate", "--HashAllKeysFirst", "--FixedAttempts=1", f"--Seeds={HOLO_KNOWN_SEEDS[hfn]}"]
                else:
                    xargs = [
                        "--NoFileIo",
                        "--SkipTestAfterCreate",
                        "--HashAllKeysFirst",
                        "--AttemptsBeforeTableResize=4096",
                        "--Rng=Philox43210",
                        "--RngSeed=0x2021050819811025",
                    ]

                variants = [("1ed2404_release", base_create), ("eabf487_release", main_create)]
                if pgo_create.exists():
                    variants.append(("eabf487_pgo", pgo_create))

                samples = {v[0]: {"solve_us": [], "hash_us": [], "wall_ms": [], "attempts": None, "resizes": None} for v in variants}
                for r in range(reps):
                    order = list(variants)
                    if r % 2 == 1:
                        order.reverse()
                    for vtag, vexe in order:
                        e = dict(base_env)
                        if IS_WIN:
                            e["PATH"] = f"{vexe.parent};{e.get('PATH', '')}"
                        res = run_ph_create(vexe, kfile, "Chm01", hfn, "And", conc, xargs, env=e)
                        if res["ok"]:
                            c = res["csv"]
                            samples[vtag]["solve_us"].append(float(c.get("SolveMicroseconds", 0)))
                            samples[vtag]["hash_us"].append(float(c.get("HashKeysElapsedMicroseconds", 0)))
                            samples[vtag]["wall_ms"].append(res["wall_ms"])
                            samples[vtag]["attempts"] = int(c.get("Attempts", 0))
                            samples[vtag]["resizes"] = int(c.get("NumberOfTableResizeEvents", 0))

                entry = {"dataset": ds_name, "hash": hfn, "concurrency": conc, "variants": {}}
                for vtag, d in samples.items():
                    entry["variants"][vtag] = {
                        "solve_us": compute_stats(d["solve_us"]),
                        "hash_us": compute_stats(d["hash_us"]),
                        "wall_ms": compute_stats(d["wall_ms"]),
                        "attempts": d["attempts"],
                        "resizes": d["resizes"],
                    }
                b_med = entry["variants"]["1ed2404_release"]["solve_us"]["median"]
                m_med = entry["variants"]["eabf487_release"]["solve_us"]["median"]
                sp = round(b_med / m_med, 3) if m_med > 0 else 0.0
                entry["speedup_eabf487_vs_1ed2404"] = sp
                solver_delta.append(entry)
                print(f"  [sota-solve] {ds_name} {hfn} c={conc}: 1ed2404={b_med}us -> eabf487={m_med}us ({sp}x)", flush=True)

    # B) SIMD HashKeys speedup across all 6 curated hashes (16-bit Hologram31K & 32-bit Uniform100K)
    simd_results = []
    if arch == "arm64":
        disable_flags = ["--DoNotTryUseNeonHashFunction"]
        csv_simd_cols = ["UsedNeonHashFunction"]
    else:
        disable_flags = ["--DoNotTryUseAvx2HashFunction", "--DoNotTryUseAvx512HashFunction"]
        csv_simd_cols = ["UsedAvx512HashFunction", "UsedAvx2HashFunction"]

    for ds_label, kfile, bits_flag, known in [
        ("Hologram31016_16bit", keys_dir / "HologramWorld-31016.keys", [], True),
        ("Hologram31016_32bit", keys_dir / "HologramWorld-31016.keys", ["--DoNotTryUseHash16Impl"], True),
        ("Uniform100K_32bit", keys_dir / "Uniform32-100000.keys", ["--DoNotTryUseHash16Impl"], False),
    ]:
        for hfn in GOOD_HASHES:
            base_x = ["--NoFileIo", "--SkipTestAfterCreate", "--HashAllKeysFirst", *bits_flag]
            if known:
                base_x += ["--FixedAttempts=1", f"--Seeds={HOLO_KNOWN_SEEDS[hfn]}"]
            else:
                base_x += ["--AttemptsBeforeTableResize=4096", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]

            scalar_hash_us, simd_hash_us = [], []
            scalar_solve_us, simd_solve_us = [], []
            hash_ratios, solve_ratios = [], []
            active_simd_kind = "none"

            e = dict(base_env)
            if IS_WIN:
                e["PATH"] = f"{main_create.parent};{e.get('PATH', '')}"

            reps = 11 if known else 7
            for r in range(reps):
                order = [("scalar", base_x + disable_flags), ("simd", base_x)]
                if r % 2 == 1:
                    order.reverse()
                pair_h, pair_s = {}, {}
                for tag, xf in order:
                    res = run_ph_create(main_create, kfile, "Chm01", hfn, "And", 1, xf, env=e)
                    if res["ok"]:
                        c = res["csv"]
                        hus = float(c.get("HashKeysElapsedMicroseconds", 0))
                        sus = float(c.get("SolveMicroseconds", 0))
                        if tag == "scalar":
                            scalar_hash_us.append(hus)
                            scalar_solve_us.append(sus)
                        else:
                            simd_hash_us.append(hus)
                            simd_solve_us.append(sus)
                            for col in csv_simd_cols:
                                if c.get(col) == "Y":
                                    active_simd_kind = col.replace("Used", "").replace("HashFunction", "")
                                    break
                        pair_h[tag] = hus
                        pair_s[tag] = sus
                if pair_h.get("simd", 0) > 0 and pair_h.get("scalar", 0) > 0:
                    hash_ratios.append(pair_h["scalar"] / pair_h["simd"])
                if pair_s.get("simd", 0) > 0 and pair_s.get("scalar", 0) > 0:
                    solve_ratios.append(pair_s["scalar"] / pair_s["simd"])

            simd_results.append({
                "dataset": ds_label,
                "hash": hfn,
                "active_simd": active_simd_kind,
                "scalar_hash_us": compute_stats(scalar_hash_us),
                "simd_hash_us": compute_stats(simd_hash_us),
                "paired_hash_speedup": compute_stats(hash_ratios),
                "scalar_solve_us": compute_stats(scalar_solve_us),
                "simd_solve_us": compute_stats(simd_solve_us),
                "paired_solve_speedup": compute_stats(solve_ratios),
            })

    # C) Pre-SOTA 1ed2404 vs Post-SOTA eabf487 RawDog/LLVM lookup delta via --compare-isa
    compare_isa_outputs = {}
    for vtag, bexe in [("1ed2404", base_bench), ("eabf487", main_bench)]:
        compare_isa_outputs[vtag] = {}
        e = dict(base_env)
        if IS_WIN:
            e["PATH"] = f"{bexe.parent};{e.get('PATH', '')}"
        for hfn in ["MultiplyShiftR", "Mulshrolate4RX"]:
            cmd = [
                str(bexe),
                f"--keys-file={keys_dir / 'HologramWorld-31016.keys'}",
                f"--hash={hfn}",
                "--allow-assigned16",
                "--no-std-map-baselines",
                "--iterations=5",
                "--loops=50",
                "--compare-isa",
            ]
            p = subprocess.run(cmd, env=e, text=True, capture_output=True, timeout=180)
            compare_isa_outputs[vtag][hfn] = {"rc": p.returncode, "stdout": p.stdout}

    payload = {
        "solver_delta": solver_delta,
        "simd_hashkeys": simd_results,
        "compare_isa_delta": compare_isa_outputs,
    }
    (out_dir / "sota_delta_and_simd.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# 3. GPU CUDA Chm02 (1ed2404 Serial vs eabf487 Parallel) & CPU vs GPU Crossover
# ---------------------------------------------------------------------------
def run_cuda_chm02_and_crossover(work: Path, out_dir: Path, base_env: dict, cuda_devices: list, hw_threads: int):
    if not cuda_devices:
        print("[3/6] No CUDA GPU configured for this host, skipping Chm02.", flush=True)
        return

    print(f"[3/6] Running CUDA Chm02 (1ed2404 serial vs eabf487 parallel) & CPU crossover across devices {cuda_devices}...", flush=True)
    base_create = work / "build_base_rel" / "bin" / f"PerfectHashCreate{EXE}"
    main_create = work / "build_main_rel" / "bin" / f"PerfectHashCreate{EXE}"
    keys_dir = work / "keys_cache"

    # Exact winning seeds for InitialResizes=0 across 31K -> 2.5M keys
    crossover_cases = [
        ("Hologram31016", 31016, keys_dir / "HologramWorld-31016.keys", "Mulshrolate3RX", "0x2acdc8bc,0xc6e1b35d,0xd1a1110,0xf70fcd0f"),
        ("Uniform100K", 100000, keys_dir / "Uniform32-100000.keys", "Mulshrolate3RX", "0x6a3e5da7,0x93eb3d81,0xc19050e,0xfd14dcbf"),
        ("Uniform250K", 250000, keys_dir / "Uniform32-250000.keys", "Mulshrolate3RX", "0x6ccc5802,0x6971cf23,0x3010f0d,0x36dac485"),
        ("Uniform500K", 500000, keys_dir / "Uniform32-500000.keys", "Mulshrolate3RX", "0xb248e163,0xb8c4d553,0x1b1a0c,0xaa610177"),
        ("Uniform1M", 1000000, keys_dir / "Uniform32-1000000.keys", "Mulshrolate3RX", "0x55f495d9,0xba2460f7,0x319080b,0xe9abf933"),
        ("Uniform2_5M", 2500000, keys_dir / "Uniform32-2500000.keys", "Mulshrolate4RX", "0x9197d243,0xad947587,0x5161909,0x182f92f,0x7c333712"),
    ]

    e_main = dict(base_env)
    e_base = dict(base_env)
    if IS_WIN:
        e_main["PATH"] = f"{main_create.parent};{e_main.get('PATH', '')}"
        e_base["PATH"] = f"{base_create.parent};{e_base.get('PATH', '')}"

    # Part A: End-to-end Multi-Attempt CPU Chm01 (1-thread and all-core) across crossover_cases
    cpu_curve = []
    for label, n, kfile, hfn, _seeds in crossover_cases:
        reps = 3 if n >= 1000000 else 5
        for ctag, conc in [("cpu_1t", 1), ("cpu_mt", hw_threads)]:
            reps_c = 2 if (n >= 2500000 and conc == 1) else reps
            solve_ms, wall_ms = [], []
            attempts = None
            for _ in range(reps_c):
                res = run_ph_create(
                    main_create, kfile, "Chm01", hfn, "And", conc,
                    ["--NoFileIo", "--SkipTestAfterCreate", "--SkipMemoryCoverageInFirstGraphWinsMode",
                     "--Rng=Philox43210", "--RngSeed=0x2021050819811025"],
                    env=e_main, timeout=180,
                )
                if res["ok"]:
                    solve_ms.append(float(res["csv"]["SolveMicroseconds"]) / 1000.0)
                    wall_ms.append(res["wall_ms"])
                    attempts = int(res["csv"].get("Attempts", 0))
            cpu_curve.append({
                "dataset": label,
                "n": n,
                "hash": hfn,
                "mode": ctag,
                "threads": conc,
                "attempts": attempts,
                "solve_ms": compute_stats(solve_ms),
                "wall_ms": compute_stats(wall_ms),
            })
            print(f"  [crossover-cpu] {label} ({hfn}) {ctag}: solve={compute_stats(solve_ms)['median']}ms att={attempts}", flush=True)

    # Part B: Pure-GPU Chm02 (Concurrency=1, --CuConcurrency=1 -> zero CPU solver threads!)
    #   1) Known-seed single-graph phase delta: 1ed2404_serial vs eabf487_parallel vs eabf487_parallel_skipcov
    #      (Note: 1ed2404 had a bug skipping MemcpyHtoDAsync when --SkipMemoryCoverageInFirstGraphWinsMode was passed,
    #       so comparing 1ed2404_serial vs eabf487_parallel without that flag isolates the pure GPU peeling/assign speedup,
    #       and eabf487_parallel_skipcov isolates the additional dirty-reset speedup!)
    #   2) Multi-attempt end-to-end pure-GPU Chm02 crossover curve (eabf487_multi_attempt)
    gpu_known_seed_delta = []
    gpu_multi_attempt_curve = []

    for dev_info in cuda_devices:
        dev_idx = dev_info["index"]
        dev_name = dev_info["name"]

        for vtag, cexe, venv, skip_cov in [
            ("eabf487_parallel", main_create, e_main, False),
            ("eabf487_parallel_skipcov", main_create, e_main, True),
            ("1ed2404_serial", base_create, e_base, False),
        ]:
            hit_timeout = False
            for label, n, kfile, hfn, seeds in crossover_cases:
                if vtag == "1ed2404_serial" and (hit_timeout or n > 1000000):
                    continue
                if vtag == "1ed2404_serial":
                    reps = 1 if n >= 500000 else 3
                    t_limit = 60
                else:
                    reps = 3 if n >= 500000 else 5
                    t_limit = 90
                xargs = [
                    "--NoFileIo",
                    "--SkipTestAfterCreate",
                    "--CuConcurrency=1",
                    f"--CuDevices={dev_idx}",
                    "--FixedAttempts=2",
                    f"--Seeds={seeds}",
                ]
                if skip_cov:
                    xargs.append("--SkipMemoryCoverageInFirstGraphWinsMode")
                solve_ms, wall_ms = [], []
                cu_add_us, cu_acyc_us, cu_ass_us, cu_ver_us = [], [], [], []
                for _ in range(reps):
                    res = run_ph_create(cexe, kfile, "Chm02", hfn, "And", 1, xargs, env=venv, timeout=t_limit)
                    if res.get("timeout"):
                        hit_timeout = True
                        break
                    if res["ok"]:
                        c = res["csv"]
                        solve_ms.append(float(c.get("SolveMicroseconds", 0)) / 1000.0)
                        wall_ms.append(res["wall_ms"])
                        cu_add_us.append(float(c.get("CuAddKeysMicroseconds", 0)))
                        cu_acyc_us.append(float(c.get("CuIsAcyclicMicroseconds", 0)))
                        cu_ass_us.append(float(c.get("CuAssignMicroseconds", 0)))
                        cu_ver_us.append(float(c.get("CuVerifyMicroseconds", 0)))
                if solve_ms or hit_timeout:
                    gpu_known_seed_delta.append({
                        "device_index": dev_idx,
                        "device_name": dev_name,
                        "version": vtag,
                        "dataset": label,
                        "n": n,
                        "hash": hfn,
                        "timed_out": hit_timeout and not solve_ms,
                        "solve_ms": compute_stats(solve_ms),
                        "wall_ms": compute_stats(wall_ms),
                        "cu_add_keys_us": compute_stats(cu_add_us),
                        "cu_is_acyclic_us": compute_stats(cu_acyc_us),
                        "cu_assign_us": compute_stats(cu_ass_us),
                        "cu_verify_us": compute_stats(cu_ver_us),
                    })
                    print(
                        f"  [chm02-known] GPU{dev_idx} ({dev_name}) {vtag} {label}: "
                        f"solve={compute_stats(solve_ms)['median']}ms "
                        f"acyc={compute_stats(cu_acyc_us)['median']}us "
                        f"assign={compute_stats(cu_ass_us)['median']}us",
                        flush=True,
                    )

        # Multi-attempt end-to-end pure GPU Chm02 curve
        for label, n, kfile, hfn, _seeds in crossover_cases:
            reps = 2 if n >= 2500000 else (3 if n >= 500000 else 5)
            solve_ms, wall_ms = [], []
            cu_add_us, cu_acyc_us, cu_ass_us, cu_ver_us = [], [], [], []
            attempts = None
            for _ in range(reps):
                res = run_ph_create(
                    main_create, kfile, "Chm02", hfn, "And", 1,
                    [
                        "--NoFileIo",
                        "--SkipTestAfterCreate",
                        "--SkipMemoryCoverageInFirstGraphWinsMode",
                        "--CuConcurrency=1",
                        f"--CuDevices={dev_idx}",
                        "--Rng=Philox43210",
                        "--RngSeed=0x2021050819811025",
                        "--CuRngSeed=0x2021050819811025",
                    ],
                    env=e_main,
                    timeout=120,
                )
                if res["ok"]:
                    c = res["csv"]
                    solve_ms.append(float(c.get("SolveMicroseconds", 0)) / 1000.0)
                    wall_ms.append(res["wall_ms"])
                    cu_add_us.append(float(c.get("CuAddKeysMicroseconds", 0)))
                    cu_acyc_us.append(float(c.get("CuIsAcyclicMicroseconds", 0)))
                    cu_ass_us.append(float(c.get("CuAssignMicroseconds", 0)))
                    cu_ver_us.append(float(c.get("CuVerifyMicroseconds", 0)))
                    attempts = int(c.get("Attempts", 0))
            if solve_ms:
                gpu_multi_attempt_curve.append({
                    "device_index": dev_idx,
                    "device_name": dev_name,
                    "dataset": label,
                    "n": n,
                    "hash": hfn,
                    "attempts": attempts,
                    "solve_ms": compute_stats(solve_ms),
                    "wall_ms": compute_stats(wall_ms),
                    "cu_add_keys_us": compute_stats(cu_add_us),
                    "cu_is_acyclic_us": compute_stats(cu_acyc_us),
                    "cu_assign_us": compute_stats(cu_ass_us),
                    "cu_verify_us": compute_stats(cu_ver_us),
                })
                print(
                    f"  [chm02-multi] GPU{dev_idx} ({dev_name}) {label}: "
                    f"solve={compute_stats(solve_ms)['median']}ms att={attempts} "
                    f"acyc={compute_stats(cu_acyc_us)['median']}us assign={compute_stats(cu_ass_us)['median']}us",
                    flush=True,
                )

    (out_dir / "cuda_chm02_and_crossover.json").write_text(
        json.dumps(
            {
                "cpu_chm01": cpu_curve,
                "gpu_chm02_known_seed_delta": gpu_known_seed_delta,
                "gpu_chm02_multi_attempt": gpu_multi_attempt_curve,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 4. Official Google Benchmark Suite (5 repetitions, JSON output)
# ---------------------------------------------------------------------------
def run_gbench_full(work: Path, out_dir: Path, base_env: dict):
    print("[4/6] Running Google Benchmark suite (5 repetitions)...", flush=True)
    bench_exe = work / "build_main_rel" / "bin" / f"perfecthash_benchmarks{EXE}"
    e = dict(base_env)
    if IS_WIN:
        e["PATH"] = f"{bench_exe.parent};{e.get('PATH', '')}"
    out_json = out_dir / "gbench.json"
    cmd = [
        str(bench_exe),
        "--gbench",
        "--benchmark_repetitions=5",
        "--benchmark_min_time=0.03s",
        f"--benchmark_out={out_json}",
        "--benchmark_out_format=json",
    ]
    subprocess.run(cmd, env=e, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
    print(f"  [gbench] Saved {out_json} ({out_json.stat().st_size} bytes)", flush=True)


# ---------------------------------------------------------------------------
# 5. Precision Parameter Sweeps (ph_campaign_bench)
# ---------------------------------------------------------------------------
def run_campaign_sweeps(work: Path, out_dir: Path, base_env: dict):
    print("[5/6] Running ph_campaign_bench parameter sweeps (cliff, attempts, pilot scaling, JIT matrix)...", flush=True)
    cbench = work / "build_cbench_rel" / f"ph_campaign_bench{EXE}"
    e = dict(base_env)
    if IS_WIN:
        e["PATH"] = f"{work / 'install_main_rel' / 'bin'};{work / 'build_main_rel' / 'bin'};{e.get('PATH', '')}"
    out_json = out_dir / "campaign_sweeps.json"
    subprocess.run(
        [str(cbench), f"--keys-root={work / 'keys_cache'}", "--suite=all", f"--out={out_json}"],
        env=e,
        check=True,
        timeout=1800,
    )
    print(f"  [sweeps] Saved {out_json} ({out_json.stat().st_size} bytes)", flush=True)


# ---------------------------------------------------------------------------
# 6. Isolated-Process Backend/Compile Latency & AOT C / Rust Codegen
# ---------------------------------------------------------------------------
AOT_C_DRIVER = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#ifdef _WIN32
#include <windows.h>
static double now_ns(void) {
    LARGE_INTEGER f, c;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&c);
    return ((double)c.QuadPart * 1e9) / (double)f.QuadPart;
}
#else
static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}
#endif

#include "__HEADER__"

int main(void) {
    const size_t n = (size_t)__NKEYS__;
    const uint32_t *keys = (const uint32_t *)__KEYS_SYM__;
    const size_t qlen = n < 65536 ? 65536 : n;
    uint32_t *queries = (uint32_t *)malloc(qlen * sizeof(uint32_t));
    uint32_t *out = (uint32_t *)malloc(qlen * sizeof(uint32_t));
    uint64_t state = 0xC0FFEE123456789ULL ^ n;
    for (size_t i = 0; i < qlen; ++i) {
        queries[i] = keys[i % n];
    }
    for (size_t i = qlen - 1; i > 0; --i) {
        state ^= state >> 12;
        state ^= state << 25;
        state ^= state >> 27;
        size_t j = (size_t)((state * 2685821657736338717ULL) % (i + 1));
        uint32_t tmp = queries[i];
        queries[i] = queries[j];
        queries[j] = tmp;
    }

    volatile uint32_t sink = 0;
    // Scalar loop (data-dependent accumulator prevents vectorization, pure scalar AOT)
    for (size_t i = 0; i < qlen; ++i) {
        sink ^= __INDEX_FN__(queries[i]);
    }
    double best_scalar = 1e18;
    const size_t passes = 40;
    for (int rep = 0; rep < 7; ++rep) {
        double t0 = now_ns();
        uint32_t acc = 0;
        for (size_t p = 0; p < passes; ++p) {
            for (size_t i = 0; i < qlen; ++i) {
                acc ^= __INDEX_FN__(queries[i]);
            }
        }
        double t1 = now_ns();
        sink ^= acc;
        double ns = (t1 - t0) / (double)(passes * qlen);
        if (ns < best_scalar) best_scalar = ns;
    }

    // Batch array loop (allows compiler auto-vectorization / unrolling)
    for (size_t i = 0; i < qlen; ++i) {
        out[i] = __INDEX_FN__(queries[i]);
    }
    sink ^= out[0];
    double best_batch = 1e18;
    for (int rep = 0; rep < 7; ++rep) {
        double t0 = now_ns();
        for (size_t p = 0; p < passes; ++p) {
            for (size_t i = 0; i < qlen; ++i) {
                out[i] = __INDEX_FN__(queries[i]);
            }
            sink ^= out[p % qlen];
        }
        double t1 = now_ns();
        double ns = (t1 - t0) / (double)(passes * qlen);
        if (ns < best_batch) best_batch = ns;
    }

    printf("{\"aot_c_scalar_ns\":%.4f,\"aot_c_batch_ns\":%.4f,\"sink\":%u}\n",
           best_scalar, best_batch, (unsigned)sink);
    free(queries);
    free(out);
    return 0;
}
'''


def run_aot_and_isolated(work: Path, out_dir: Path, base_env: dict, arch: str):
    print("[6/6] Running isolated-process JIT benchmarks & AOT C / Rust codegen...", flush=True)
    bench_exe = work / "build_main_rel" / "bin" / f"perfecthash_benchmarks{EXE}"
    create_exe = work / "build_main_rel" / "bin" / f"PerfectHashCreate{EXE}"
    keys_dir = work / "keys_cache"

    e = dict(base_env)
    if IS_WIN:
        e["PATH"] = f"{bench_exe.parent};{e.get('PATH', '')}"

    # A) Fresh isolated processes (3 repeats each) measuring cold CompileTable ms & lookup ns/key
    isolated_rows = []
    for bits in (16, 32):
        for backend in ("native", "rawdog", "llvm"):
            lanes_list = (1,) if backend == "native" else (1, 4, 8, 16)
            for lanes in lanes_list:
                if arch == "x86_64" and lanes == 16 and backend in ("rawdog", "llvm"):
                    # Will auto-skip if host has no AVX-512 (e.g. dgx)
                    pass
                args = [
                    str(bench_exe),
                    f"--keys-file={keys_dir / 'HologramWorld-31016.keys'}",
                    "--iterations=5",
                    "--loops=50",
                    "--no-std-map-baselines",
                ]
                if bits == 16:
                    args += [
                        "--hash=MultiplyShiftR",
                        "--allow-assigned16",
                    ]
                else:
                    args += ["--preset=hologramworld-msr", "--fixed-attempts=1"]
                if backend == "native":
                    args.append("--no-jit")
                else:
                    args.append(f"--jit-backend={backend}")
                    if arch == "arm64" and backend == "llvm":
                        args.append("--jit-max-isa=neon")
                    if lanes > 1:
                        args.append(f"--index32x{lanes}")
                        if backend == "llvm" and lanes in (4, 8):
                            args.append(f"--jit-vector-index32x{lanes}")

                comp_ms_list, look_ns_list = [], []
                vec_flag = False
                valid = True
                for _ in range(3):
                    p = subprocess.run(args, env=e, text=True, capture_output=True, timeout=120)
                    out_s = p.stdout
                    if p.returncode != 0 or "falling back" in out_s or "skipped" in out_s:
                        valid = False
                        break
                    m_look = re.search(r"Lookup avg \(PerfectHash\):\s+([\d.]+) ms \(([\d.]+) ns/op\)", out_s)
                    if not m_look:
                        valid = False
                        break
                    look_ns_list.append(float(m_look.group(2)))
                    if backend != "native":
                        m_jit = re.search(r"^JIT compile time:\s+([\d.]+) ms", out_s, re.M)
                        m_comp = re.search(r"JIT compiled widths:([^\n]*)", out_s)
                        m_vec = re.search(r"JIT vector widths:([^\n]*)", out_s)
                        if (not m_jit or f"Active JIT backend: {backend}" not in out_s or
                                not m_comp or str(lanes) not in m_comp.group(1).split()):
                            valid = False
                            break
                        comp_ms_list.append(float(m_jit.group(1)))
                        if m_vec and str(lanes) in m_vec.group(1).split():
                            vec_flag = True
                if valid and look_ns_list:
                    isolated_rows.append({
                        "bits": bits,
                        "backend": backend,
                        "lanes": lanes,
                        "is_vector": vec_flag,
                        "fresh_compile_ms": compute_stats(comp_ms_list),
                        "lookup_ns": compute_stats(look_ns_list),
                        "mkeys_per_sec": round(1000.0 / compute_stats(look_ns_list)["median"], 2),
                    })

    # Also run --compare-backends-process on Unix hosts
    compare_proc_txt = ""
    if not IS_WIN:
        p = subprocess.run(
            [
                str(bench_exe),
                "--hash=MultiplyShiftR",
                f"--keys-file={keys_dir / 'HologramWorld-31016.keys'}",
                "--allow-assigned16",
                "--no-std-map-baselines",
                "--iterations=3",
                "--loops=50",
                "--compare-backends-process",
                "--process-iterations=3",
            ],
            env=e,
            text=True,
            capture_output=True,
            timeout=180,
        )
        compare_proc_txt = p.stdout

    # B) AOT C++ Header-Only / C and AOT Rust Codegen from PerfectHashCreate
    aot_rows = []
    cargo_exe = shutil.which("cargo", path=e.get("PATH"))
    c_comp = shutil.which("cl" if IS_WIN else ("clang" if sys.platform == "darwin" else "gcc"), path=e.get("PATH"))

    aot_cases = [
        ("Hologram31016_MSR_16bit", keys_dir / "HologramWorld-31016.keys", "MultiplyShiftR", "1", [f"--Seeds={HOLO_KNOWN_SEEDS['MultiplyShiftR']}", "--FixedAttempts=1"]),
        ("Hologram31016_MS4RX_FastRange", keys_dir / "HologramWorld-31016.keys", "Mulshrolate4RX", "0", ["--Bipartite", "--UseFastRange", "--AttemptsBeforeTableResize=4096", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("Uniform100K_MS4RX_32bit", keys_dir / "Uniform32-100000.keys", "Mulshrolate4RX", "0", ["--AttemptsBeforeTableResize=4096", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
    ]

    for label, kfile, hfn, conc_str, xflags in aot_cases:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            cmd = [
                str(create_exe),
                str(kfile),
                str(td_p),
                "Chm01",
                hfn,
                "And",
                conc_str,
                "--GraphImpl=3",
                "--Silent",
                *xflags,
            ]
            pr = subprocess.run(cmd, env=e, text=True, capture_output=True, timeout=120)
            if pr.returncode != 0:
                continue

            row_out = {"case": label, "hash": hfn}

            # 1) Compile generated CppHeaderOnly (_CppHeaderOnly.hpp) with native C++ compiler (-O3 or /O2 /GL /LTCG)
            hpps = list(td_p.rglob("*_CppHeaderOnly.hpp"))
            if hpps and c_comp:
                hpp = hpps[0]
                hpp_txt = hpp.read_text(encoding="utf-8", errors="ignore")
                m_ns = re.search(r"namespace\s+([A-Za-z0-9_:]+)\s*\{", hpp_txt)
                ns_prefix = f"{m_ns.group(1)}::" if m_ns else ""
                m_nkeys = re.search(r"number_of_keys\s*=\s*(\d+)", hpp_txt, re.I)
                nkeys_val = m_nkeys.group(1) if m_nkeys else str(kfile.stat().st_size // 4)

                cpp_driver = td_p / "aot_bench.cpp"
                bin_driver = td_p / f"aot_bench{EXE}"
                src_code = (
                    AOT_C_DRIVER
                    .replace("__HEADER__", hpp.name)
                    .replace("__NKEYS__", nkeys_val)
                    .replace("__KEYS_SYM__", "nullptr")
                    .replace("__INDEX_FN__", f"{ns_prefix}index")
                )
                kfile_fwd = str(kfile).replace("\\", "/")
                loader_patch = f'''
                FILE *kf = fopen("{kfile_fwd}", "rb");
                uint32_t *loaded_keys = (uint32_t *)malloc(n * sizeof(uint32_t));
                if (kf) {{ size_t nr = fread(loaded_keys, sizeof(uint32_t), n, kf); (void)nr; fclose(kf); }}
                const uint32_t *keys = loaded_keys;
                '''
                src_code = src_code.replace("const uint32_t *keys = (const uint32_t *)nullptr;", loader_patch)
                cpp_driver.write_text(src_code, encoding="utf-8")

                for opt_tag, extra_cxx in ([("portable", []), ("native_cpu", ["-mcpu=native"] if arch == "arm64" else ["-march=native"])] if not IS_WIN else [("portable", [])]):
                    bin_opt = td_p / f"aot_bench_{opt_tag}{EXE}"
                    if IS_WIN:
                        cxx = shutil.which("cl", path=e.get("PATH"))
                        bcmd = [cxx, "/nologo", "/O2", "/Ob2", "/GL", "/std:c++17", "/EHsc", f"/I{hpp.parent}", str(cpp_driver), f"/Fe:{bin_opt}", "/link", "/LTCG"]
                    else:
                        cxx = shutil.which("clang++" if sys.platform == "darwin" else "g++", path=e.get("PATH"))
                        bcmd = [cxx, "-O3", *extra_cxx, "-std=c++17", f"-I{hpp.parent}", str(cpp_driver), "-o", str(bin_opt)]
                    bp = subprocess.run(bcmd, cwd=td_p, env=e, text=True, capture_output=True, timeout=120)
                    if bp.returncode == 0 and bin_opt.exists():
                        rp = subprocess.run([str(bin_opt)], env=e, text=True, capture_output=True, timeout=120)
                        if rp.returncode == 0:
                            try:
                                parsed = json.loads(rp.stdout.strip().splitlines()[-1])
                                if opt_tag == "portable":
                                    row_out.update(parsed)
                                else:
                                    row_out["aot_c_native_scalar_ns"] = parsed["aot_c_scalar_ns"]
                                    row_out["aot_c_native_batch_ns"] = parsed["aot_c_batch_ns"]
                            except Exception:
                                pass

            # 2) Compile & run generated Rust project (Cargo.toml --bin rust_bench) if cargo is available
            cargos = list(td_p.rglob("Cargo.toml"))
            if cargos and cargo_exe:
                cargo_dir = cargos[0].parent
                cp = subprocess.run(
                    [cargo_exe, "run", "--release", "--quiet", "--bin", "rust_bench"],
                    cwd=cargo_dir,
                    env=e,
                    text=True,
                    capture_output=True,
                    timeout=240,
                )
                if cp.returncode == 0:
                    m_ns_r = re.search(r"ns/lookup:\s*([\d.]+)", cp.stdout)
                    if m_ns_r:
                        row_out["aot_rust_ns"] = float(m_ns_r.group(1))

            aot_rows.append(row_out)
            print(f"  [aot] {row_out}", flush=True)

    (out_dir / "aot_and_isolated.json").write_text(
        json.dumps(
            {
                "isolated_lookup_and_compile": isolated_rows,
                "compare_backends_process_stdout": compare_proc_txt,
                "aot_codegen": aot_rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arch", choices=["x86_64", "arm64"], required=True)
    ap.add_argument("--hw-threads", type=int, required=True)
    ap.add_argument("--cuda-devices-json", type=str, default="[]")
    ap.add_argument("--cuda-devices-b64", type=str, default="")
    ap.add_argument("--only", type=str, default="all")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    if args.cuda_devices_b64:
        cuda_devs = json.loads(base64.b64decode(args.cuda_devices_b64).decode("utf-8"))
    else:
        cuda_devs = json.loads(args.cuda_devices_json)
    base_env = dict(os.environ)

    t_start = time.time()
    only = args.only
    if only in ("all", "pgo"):
        run_pgo_vs_release(args.work, args.out, base_env)
    if only in ("all", "sota"):
        run_sota_delta_and_simd(args.work, args.out, base_env, args.arch)
    if only in ("all", "cuda"):
        run_cuda_chm02_and_crossover(args.work, args.out, base_env, cuda_devs, args.hw_threads)
    if only in ("all", "gbench"):
        run_gbench_full(args.work, args.out, base_env)
    if only in ("all", "sweeps"):
        run_campaign_sweeps(args.work, args.out, base_env)
    if only in ("all", "aot"):
        run_aot_and_isolated(args.work, args.out, base_env, args.arch)

    elapsed = time.time() - t_start
    (args.out / "run_summary.json").write_text(
        json.dumps({"status": "COMPLETED", "elapsed_sec": round(elapsed, 2), "platform": platform.platform()}, indent=2),
        encoding="utf-8",
    )
    print(f"=== HOST BENCHMARK WORKER COMPLETED IN {elapsed:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
