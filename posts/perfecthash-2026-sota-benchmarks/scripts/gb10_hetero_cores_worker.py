#!/usr/bin/env python3
"""Heterogeneous ARMv9.2 Core-Cluster Benchmark Worker for NVIDIA GB10 (spark / fuse).

Directly compares:
  - Power Core (Cortex-X925, 3.90 GHz, 2 MiB L2, 10-wide OoO): cpu19 (1T) & cpus 5-9,15-19 (10T cluster)
  - Efficiency Core (Cortex-A725, 2.808 GHz, 512 KiB L2):      cpu0  (1T) & cpus 0-4,10-14 (10T cluster)
  - Hybrid Full SoC (10x Cortex-X925 + 10x Cortex-A725):       cpus 0-19 (20T)

Outputs: <out_dir>/hetero_cores_x925_vs_a725.json
"""

import argparse
import csv
import json
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

GOOD_HASHES = [
    "MultiplyShiftR",
    "MultiplyShiftRX",
    "Mulshrolate1RX",
    "Mulshrolate2RX",
    "Mulshrolate3RX",
    "Mulshrolate4RX",
]

HOLO_KNOWN_SEEDS = {
    "MultiplyShiftR": "0x41AD0EDF,0x5F8D672D,0xD09",
    "MultiplyShiftRX": "0xC2E3C0B7,0xE8D9CDF9,0x1B10",
    "Mulshrolate1RX": "0x39D252C1,0x6A37DC9E,0x0C041F10",
    "Mulshrolate2RX": "0x36B166E3,0x059700B5,0x1C080110",
    "Mulshrolate3RX": "0xF0192B55,0xD9C83970,0x0C1E0D10,0xD11A5847",
    "Mulshrolate4RX": "0xED1BAA28,0x5570F5A6,0x0E050810,0x76EA4FF2,0xBA628C02",
}

X925_1T = "19"
A725_1T = "0"
X925_CLUSTER = "5-9,15-19"
A725_CLUSTER = "0-4,10-14"
HYBRID_ALL = "0-19"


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


def run_ph_create_pinned(cpuset: str, exe_path: Path, keys_path: Path, hash_fn: str,
                         conc: int, extra_args: list, timeout=180):
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        cmd = [
            "taskset", "-c", cpuset,
            str(exe_path),
            str(keys_path),
            str(td_path),
            "Chm01",
            hash_fn,
            "And",
            str(conc),
            "--GraphImpl=3",
            "--Silent",
            *extra_args,
        ]
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        row = read_ph_csv(td_path)
        if proc.returncode != 0 or not row or row.get("TableCreateResult") != "S_OK":
            return {"ok": False, "rc": proc.returncode, "wall_ms": wall_ms}
        return {"ok": True, "wall_ms": wall_ms, "csv": row}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=Path("/tmp/ph_campaign"))
    ap.add_argument("--out", type=Path, default=Path("/tmp/ph_campaign/results"))
    args = ap.parse_args()

    work = args.work
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    ph_create = work / "build_main_rel" / "bin" / "PerfectHashCreate"
    ph_gbench = work / "build_main_rel" / "bin" / "perfecthash_benchmarks"
    cbench = work / "build_cbench_rel" / "ph_campaign_bench"
    keys_dir = work / "keys_cache"

    t0 = time.time()
    result = {
        "topology": {
            "x925_1t_cpu": X925_1T,
            "a725_1t_cpu": A725_1T,
            "x925_cluster_cpus": X925_CLUSTER,
            "a725_cluster_cpus": A725_CLUSTER,
            "hybrid_all_cpus": HYBRID_ALL,
            "x925_spec": "ARM Cortex-X925 (3.90 GHz, 64K L1d, 2 MiB private L2, shared L3)",
            "a725_spec": "ARM Cortex-A725 (2.808 GHz, 64K L1d, 512 KiB private L2, shared L3)",
        }
    }

    # 1. Single-Core JIT & Native Lookup Matrix (X925 cpu19 vs A725 cpu0)
    print("[hetero 1/5] Running full JIT/Native lookup matrix on Cortex-X925 (cpu19) vs Cortex-A725 (cpu0)...", flush=True)
    jit_by_core = {}
    for core_tag, cpuset in [("cortex_x925", X925_1T), ("cortex_a725", A725_1T)]:
        tmp_json = out_dir / f"_jit_{core_tag}.json"
        subprocess.run(
            ["taskset", "-c", cpuset, str(cbench), f"--keys-root={keys_dir}", "--suite=jit", f"--out={tmp_json}"],
            check=True,
            timeout=600,
        )
        jit_by_core[core_tag] = json.loads(tmp_json.read_text(encoding="utf-8")).get("jit_matrix", [])
        tmp_json.unlink(missing_ok=True)
    result["jit_matrix_by_core"] = jit_by_core

    # 2. Single-Core & Cluster Chm01 Solver + SIMD HashKeys (X925 vs A725)
    print("[hetero 2/5] Running Chm01 solver & NEON HashKeys comparison (X925 vs A725)...", flush=True)
    solve_cases = [
        ("Holo31K_MSR_1T", keys_dir / "HologramWorld-31016.keys", "MultiplyShiftR",
         ["--NoFileIo", "--AttemptsBeforeTableResize=4096", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("Holo31K_FastRange_1T", keys_dir / "HologramWorld-31016.keys", "Mulshrolate4RX",
         ["--NoFileIo", "--Bipartite", "--UseFastRange", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("U100K_MS3RX_1T", keys_dir / "Uniform32-100000.keys", "Mulshrolate3RX",
         ["--NoFileIo", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("U100K_FastRange_1T", keys_dir / "Uniform32-100000.keys", "Mulshrolate3RX",
         ["--NoFileIo", "--Bipartite", "--UseFastRange", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
        ("U1M_MS3RX_1T", keys_dir / "Uniform32-1000000.keys", "Mulshrolate3RX",
         ["--NoFileIo", "--Rng=Philox43210", "--RngSeed=0x2021050819811025"]),
    ]
    solver_1t = []
    for label, kpath, hfn, xflags in solve_cases:
        reps = 5 if "U1M" in label else 9
        x_us, a_us, ratios = [], [], []
        for r in range(reps):
            order = [("x925", X925_1T), ("a725", A725_1T)]
            if r % 2 == 1:
                order.reverse()
            pair = {}
            for tag, cpus in order:
                res = run_ph_create_pinned(cpus, ph_create, kpath, hfn, 1, xflags)
                if res["ok"]:
                    v = float(res["csv"]["SolveMicroseconds"])
                    pair[tag] = v
                    if tag == "x925":
                        x_us.append(v)
                    else:
                        a_us.append(v)
            if "x925" in pair and "a725" in pair and pair["x925"] > 0:
                ratios.append(pair["a725"] / pair["x925"])
        row_s = {
            "case": label,
            "x925_solve_ms": round(compute_stats(x_us)["median"] / 1000.0, 3),
            "a725_solve_ms": round(compute_stats(a_us)["median"] / 1000.0, 3),
            "x925_speedup_over_a725": compute_stats(ratios),
        }
        solver_1t.append(row_s)
        print(f"  [solve-1t] {row_s}", flush=True)
    result["solver_1t_x925_vs_a725"] = solver_1t

    # NEON HashKeys SIMD speedup on X925 vs A725 (Uniform32-100000, 800 KiB / 1 MiB)
    u100k_seeds = {
        "MultiplyShiftR": "0xB56E66D1,0x67CA500A,0x0E0E",
        "MultiplyShiftRX": "0x241B40D5,0x2C74BC9B,0x0E0E",
        "Mulshrolate1RX": "0x7F3D19A3,0x3D4C6E19,0x09000E0E",
        "Mulshrolate2RX": "0x4B91C735,0x91D6A24F,0x11070E0E",
        "Mulshrolate3RX": "0x5A3F9E1D,0x8E21B4C7,0x130B0E0E,0xC3A75129",
        "Mulshrolate4RX": "0x6D82A4F1,0xB71E59C3,0x0D150E0E,0x9F2C38B7,0x4E1A7D65",
    }
    neon_rows = []
    for core_tag, cpus in [("cortex_x925", X925_1T), ("cortex_a725", A725_1T)]:
        for hfn in GOOD_HASHES:
            seed_arg = f"--Seeds={HOLO_KNOWN_SEEDS[hfn]}"
            sc_us, ne_us, sp = [], [], []
            for r in range(11):
                pair = {}
                for mode, flag in ([("scalar", "--DisableSimdHashKeys"), ("neon", None)] if r % 2 == 0 else [("neon", None), ("scalar", "--DisableSimdHashKeys")]):
                    xf = ["--NoFileIo", "--FixedAttempts=1", seed_arg] + ([flag] if flag else [])
                    res = run_ph_create_pinned(cpus, ph_create, keys_dir / "HologramWorld-31016.keys", hfn, 1, xf)
                    if res["ok"]:
                        hus = float(res["csv"].get("HashKeysMicroseconds") or res["csv"].get("AddKeysMicroseconds") or 0.0)
                        if hus > 0:
                            pair[mode] = hus
                            (sc_us if mode == "scalar" else ne_us).append(hus)
                if "scalar" in pair and "neon" in pair and pair["neon"] > 0:
                    sp.append(pair["scalar"] / pair["neon"])
            neon_rows.append({
                "core": core_tag,
                "hash": hfn,
                "scalar_us": compute_stats(sc_us)["median"],
                "neon_us": compute_stats(ne_us)["median"],
                "neon_speedup": compute_stats(sp)["median"],
            })
    result["neon_hashkeys_by_core"] = neon_rows

    # 3. Multi-Core Cluster Scaling on PilotMphf 10M Keys (39 Shards):
    #    Cortex-X925 cluster (1..10T), Cortex-A725 cluster (1..10T), Hybrid All-20 (12, 16, 20T)
    print("[hetero 3/5] Running PilotMphf 10M-key cluster scaling (10x X925 vs 10x A725 vs 20x Hybrid)...", flush=True)
    pilot_cluster_rows = []
    with tempfile.TemporaryDirectory() as td_p10:
        td_p = Path(td_p10)
        p_cpp = td_p / "bench_pilot10m.cpp"
        p_exe = td_p / "bench_pilot10m"
        p_cpp.write_text(r'''
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <PerfectHash/PerfectHashOnlineJit.h>

static inline uint32_t Permute32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352du;
    x ^= x >> 15; x *= 0x846ca68bu;
    x ^= x >> 16; return x;
}

int main(int argc, char** argv) {
    const uint32_t threads = (argc > 1) ? static_cast<uint32_t>(std::atoi(argv[1])) : 1u;
    const size_t n = 10000000;
    std::vector<uint32_t> keys(n);
    const uint32_t fb = Permute32(static_cast<uint32_t>(n + 1) ^ 0x9e3779b9u);
    for (size_t i = 0; i < n; ++i) {
        uint32_t v = Permute32(static_cast<uint32_t>(i + 1) ^ 0x9e3779b9u);
        keys[i] = (v == 0) ? fb : v;
    }
    std::sort(keys.begin(), keys.end());
    keys.erase(std::unique(keys.begin(), keys.end()), keys.end());

    std::vector<double> ms_vals;
    for (int rep = 0; rep < 3; ++rep) {
        PH_ONLINE_JIT_CONTEXT* ctx = nullptr;
        if (PhOnlineJitOpen(&ctx) < 0 || !ctx) return 1;
        PhOnlineJitSetMaxConcurrency(ctx, threads);
        PhOnlineJitSetDeterministicRngSeed(ctx, 0x2021050819811025ULL, 1u);
        PH_ONLINE_JIT_TABLE* tbl = nullptr;
        auto t0 = std::chrono::steady_clock::now();
        int32_t hr = PhOnlineJitCreateTable32Ex(
            ctx, PhOnlineJitHashMulshrolate3RX, keys.data(), keys.size(),
            PH_ONLINE_JIT_CREATE_FLAG_KEYS_ARE_SORTED | PH_ONLINE_JIT_CREATE_FLAG_COMPACT_PILOT,
            &tbl);
        auto t1 = std::chrono::steady_clock::now();
        if (hr >= 0 && tbl) {
            ms_vals.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
            PhOnlineJitReleaseTable(tbl);
        }
        PhOnlineJitClose(ctx);
    }
    if (ms_vals.empty()) return 2;
    std::sort(ms_vals.begin(), ms_vals.end());
    double med = ms_vals[ms_vals.size() / 2];
    std::printf("SOLVE_MS=%.3f MKEYS_S=%.2f\n", med, double(keys.size()) / (med * 1000.0));
    return 0;
}
''', encoding="utf-8")
        inc_dir = work / "install_main_rel" / "include"
        lib_dir = work / "install_main_rel" / "lib"
        subprocess.run(
            ["g++", "-O3", "-std=c++17", f"-I{inc_dir}", str(p_cpp), f"-L{lib_dir}", f"-Wl,-rpath,{lib_dir}", "-lPerfectHash", "-o", str(p_exe)],
            check=True,
        )
        cluster_plan = (
            [("cortex_x925_cluster", X925_CLUSTER, t) for t in [1, 2, 4, 6, 8, 10]] +
            [("cortex_a725_cluster", A725_CLUSTER, t) for t in [1, 2, 4, 6, 8, 10]] +
            [("hybrid_all_20", HYBRID_ALL, t) for t in [12, 16, 20]]
        )
        for cluster_name, cpuset, threads in cluster_plan:
            pr = subprocess.run(
                ["taskset", "-c", cpuset, str(p_exe), str(threads)],
                text=True, capture_output=True, check=True, timeout=180
            )
            m = re.search(r"SOLVE_MS=([0-9.]+)\s+MKEYS_S=([0-9.]+)", pr.stdout)
            if m:
                prow = {
                    "cluster": cluster_name,
                    "cpuset": cpuset,
                    "threads": threads,
                    "solve_ms": float(m.group(1)),
                    "mkeys_per_sec": float(m.group(2)),
                }
                pilot_cluster_rows.append(prow)
                print(f"  [pilot-10M] {prow}", flush=True)
    result["pilot_10m_cluster_scaling"] = pilot_cluster_rows

    # 4. Cache-Cliff & Streaming Lookup Sweep (31K -> 100K [A725 512K L2 spill vs X925 2M L2 hit!] -> 1M -> 10M)
    #    Solve each table ONCE across all cores, then pin sched_setaffinity to cpu19 (X925) vs cpu0 (A725) on the exact same table!
    print("[hetero 4/5] Running L2/L3/DRAM streaming lookup comparison (X925 2 MiB L2 vs A725 512 KiB L2)...", flush=True)
    cliff_by_core = {"cortex_x925": [], "cortex_a725": []}
    with tempfile.TemporaryDirectory() as td_s:
        td_sp = Path(td_s)
        s_cpp = td_sp / "bench_stream_cores.cpp"
        s_exe = td_sp / "bench_stream_cores"
        s_cpp.write_text(r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <sched.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <random>
#include <string>
#include <vector>
#include <PerfectHash/PerfectHashOnlineJit.h>

static inline uint32_t Permute32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352du;
    x ^= x >> 15; x *= 0x846ca68bu;
    x ^= x >> 16; return x;
}

static void PinToCpu(int cpu) {
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    sched_setaffinity(0, sizeof(set), &set);
}

static void PinToAll() {
    cpu_set_t set;
    CPU_ZERO(&set);
    for (int c = 0; c < 20; ++c) CPU_SET(c, &set);
    sched_setaffinity(0, sizeof(set), &set);
}

int main(int argc, char** argv) {
    std::string keys_root = (argc > 1) ? argv[1] : "/tmp/ph_campaign/keys_cache";
    constexpr uint32_t kKnown10MFastRangeSeeds[5] = {
        0x274cc8b1u, 0x149216a1u, 0x00160700u, 0x0fe27785u, 0xf5c5eb27u};

    struct Case { size_t n; bool holo; const char* mode; uint32_t flags; bool pilot; };
    const Case cases[] = {
        {31016, true, "FastRange_Bipartite", PH_ONLINE_JIT_CREATE_FLAG_BIPARTITE | PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE, false},
        {100000, false, "FastRange_Bipartite", PH_ONLINE_JIT_CREATE_FLAG_BIPARTITE | PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE, false},
        {1000000, false, "FastRange_Bipartite", PH_ONLINE_JIT_CREATE_FLAG_BIPARTITE | PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE, false},
        {10000000, false, "FastRange_Bipartite", PH_ONLINE_JIT_CREATE_FLAG_BIPARTITE | PH_ONLINE_JIT_CREATE_FLAG_FASTRANGE, false},
        {100000, false, "PilotMphf_8bit", PH_ONLINE_JIT_CREATE_FLAG_COMPACT_PILOT, true},
        {1000000, false, "PilotMphf_8bit", PH_ONLINE_JIT_CREATE_FLAG_COMPACT_PILOT, true},
        {10000000, false, "PilotMphf_8bit", PH_ONLINE_JIT_CREATE_FLAG_COMPACT_PILOT, true},
    };

    for (const auto& c : cases) {
        PinToAll();
        std::vector<uint32_t> keys;
        if (c.holo) {
            std::ifstream f(keys_root + "/HologramWorld-31016.keys", std::ios::binary | std::ios::ate);
            auto sz = f.tellg();
            keys.resize(sz / 4);
            f.seekg(0);
            f.read(reinterpret_cast<char*>(keys.data()), sz);
        } else {
            keys.resize(c.n);
            const uint32_t fb = Permute32(static_cast<uint32_t>(c.n + 1) ^ 0x9e3779b9u);
            for (size_t i = 0; i < c.n; ++i) {
                uint32_t v = Permute32(static_cast<uint32_t>(i + 1) ^ 0x9e3779b9u);
                keys[i] = (v == 0) ? fb : v;
            }
        }
        std::sort(keys.begin(), keys.end());
        keys.erase(std::unique(keys.begin(), keys.end()), keys.end());

        std::vector<uint32_t> queries(32768);
        std::mt19937_64 qrng(0x123456789ABCDEF0ULL ^ c.n);
        for (size_t i = 0; i < queries.size(); ++i) {
            queries[i] = keys[qrng() % keys.size()];
        }
        std::vector<uint32_t> out_idx(queries.size());

        PH_ONLINE_JIT_CONTEXT* ctx = nullptr;
        if (PhOnlineJitOpen(&ctx) < 0 || !ctx) continue;
        PhOnlineJitSetMaxConcurrency(ctx, 0u);
        PhOnlineJitSetDeterministicRngSeed(ctx, 0x2021050819811025ULL, 1u);
        auto hfn = c.pilot ? PhOnlineJitHashMulshrolate3RX : PhOnlineJitHashMulshrolate4RX;
        if (c.n >= 10000000 && !c.pilot) {
            PhOnlineJitSetMaxConcurrency(ctx, 1u);
            PhOnlineJitSetCreateSeeds(ctx, 11u, kKnown10MFastRangeSeeds, 5u);
        }
        PH_ONLINE_JIT_TABLE* tbl = nullptr;
        if (PhOnlineJitCreateTable32Ex(ctx, hfn, keys.data(), keys.size(),
                                       PH_ONLINE_JIT_CREATE_FLAG_KEYS_ARE_SORTED | c.flags, &tbl) < 0 || !tbl) {
            PhOnlineJitClose(ctx);
            continue;
        }
        if (!c.pilot) {
            PH_ONLINE_JIT_BACKEND eb = PhOnlineJitBackendAuto;
            uint32_t ew = 0;
            PhOnlineJitCompileTableEx(ctx, tbl, PhOnlineJitBackendRawDogJit, 8u, PhOnlineJitMaxIsaAuto, 0u, &eb, &ew);
        }

        const int passes = (c.n >= 10000000) ? 12 : 40;
        for (int cpu : {19, 0}) {
            PinToCpu(cpu);
            PhOnlineJitIndex32Batch(tbl, queries.data(), queries.size(), out_idx.data());
            PhOnlineJitIndex32BatchPrefetch(tbl, queries.data(), queries.size(), out_idx.data());

            std::vector<double> b_ns, p_ns;
            for (int rep = 0; rep < 5; ++rep) {
                auto t0 = std::chrono::steady_clock::now();
                for (int p = 0; p < passes; ++p) {
                    PhOnlineJitIndex32Batch(tbl, queries.data(), queries.size(), out_idx.data());
                }
                auto t1 = std::chrono::steady_clock::now();
                b_ns.push_back(std::chrono::duration<double, std::nano>(t1 - t0).count() / (double(passes) * queries.size()));

                auto t2 = std::chrono::steady_clock::now();
                for (int p = 0; p < passes; ++p) {
                    PhOnlineJitIndex32BatchPrefetch(tbl, queries.data(), queries.size(), out_idx.data());
                }
                auto t3 = std::chrono::steady_clock::now();
                p_ns.push_back(std::chrono::duration<double, std::nano>(t3 - t2).count() / (double(passes) * queries.size()));
            }
            std::sort(b_ns.begin(), b_ns.end());
            std::sort(p_ns.begin(), p_ns.end());
            std::printf("ROW|%s|%zu|%s|%.4f|%.4f\n",
                        (cpu == 19 ? "cortex_x925" : "cortex_a725"),
                        c.n, c.mode, b_ns[2], p_ns[2]);
            std::fflush(stdout);
        }
        PhOnlineJitReleaseTable(tbl);
        PhOnlineJitClose(ctx);
    }
    return 0;
}
''', encoding="utf-8")
        inc_dir = work / "install_main_rel" / "include"
        lib_dir = work / "install_main_rel" / "lib"
        subprocess.run(
            ["g++", "-O3", "-std=c++17", f"-I{inc_dir}", str(s_cpp), f"-L{lib_dir}", f"-Wl,-rpath,{lib_dir}", "-lPerfectHash", "-o", str(s_exe)],
            check=True,
        )
        sr = subprocess.run([str(s_exe), str(keys_dir)], text=True, capture_output=True, check=True, timeout=300)
        for ln in sr.stdout.strip().splitlines():
            if ln.startswith("ROW|"):
                _, ctag, n_str, mname, b_str, p_str = ln.split("|")
                row_c = {
                    "n": int(n_str),
                    "mode": mname,
                    "lookup_batch_ns": {"median": float(b_str)},
                    "lookup_prefetch_ns": {"median": float(p_str)},
                }
                cliff_by_core[ctag].append(row_c)
                print(f"  [stream-{ctag}] {row_c}", flush=True)
    result["cliff_and_streaming_by_core"] = cliff_by_core

    # 5. AOT C++17 Header-Only (-O3 vs -O3 -mcpu=native) on X925 vs A725 across 31K (62 KiB) & 100K (800 KiB L2 boundary!)
    print("[hetero 5/5] Running AOT C++17 (-O3 vs -mcpu=cortex-x925/-mcpu=cortex-a725) lookup comparison...", flush=True)
    aot_cases = [
        ("Hologram31016_MSR_16bit", keys_dir / "HologramWorld-31016.keys", "MultiplyShiftR", []),
        ("Hologram31016_MS4RX_FastRange", keys_dir / "HologramWorld-31016.keys", "Mulshrolate4RX", ["--Bipartite", "--UseFastRange"]),
        ("Uniform100K_MS4RX_32bit", keys_dir / "Uniform32-100000.keys", "Mulshrolate4RX", []),
    ]
    aot_core_rows = []
    for cname, kpath, hfn, xflags in aot_cases:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            subprocess.run(
                [str(ph_create), str(kpath), str(td_p), "Chm01", hfn, "And", "4", "--GraphImpl=3", "--Silent", *xflags],
                check=True, timeout=180
            )
            hpps = list(td_p.rglob("*_CppHeaderOnly.hpp"))
            if not hpps:
                continue
            hpp = hpps[0]
            hpp_txt = hpp.read_text(encoding="utf-8", errors="ignore")
            m_ns = re.search(r"namespace\s+(perfecthash::generated::[A-Za-z0-9_]+)", hpp_txt)
            ns_name = m_ns.group(1) if m_ns else "perfecthash::generated"
            drv = td_p / "bench_aot.cpp"
            drv.write_text(f'''
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <vector>
#include "{hpp.name}"

int main(int argc, char** argv) {{
    std::ifstream f(argv[1], std::ios::binary | std::ios::ate);
    auto sz = f.tellg();
    std::vector<uint32_t> keys(sz / 4);
    f.seekg(0);
    f.read(reinterpret_cast<char*>(keys.data()), sz);
    const size_t n = keys.size();
    const size_t loops = (n <= 40000) ? 400 : 150;
    volatile uint64_t sink = 0;
    for (size_t w = 0; w < 5; ++w) {{
        uint64_t acc = 0;
        for (size_t i = 0; i < n; ++i) acc += {ns_name}::index(keys[i]);
        sink ^= acc;
    }}
    double best_ns = 1e18;
    for (int rep = 0; rep < 7; ++rep) {{
        uint64_t acc = 0;
        auto t0 = std::chrono::steady_clock::now();
        for (size_t l = 0; l < loops; ++l) {{
            for (size_t i = 0; i < n; ++i) {{
                acc += {ns_name}::index(keys[i]);
            }}
        }}
        auto t1 = std::chrono::steady_clock::now();
        sink ^= acc;
        double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / (double(loops) * double(n));
        if (ns < best_ns) best_ns = ns;
    }}
    std::printf("NS_PER_KEY=%.4f SINK=%llu\\n", best_ns, (unsigned long long)sink);
    return 0;
}}
''', encoding="utf-8")
            exe_gen = td_p / "bench_gen"
            exe_nat = td_p / "bench_nat"
            subprocess.run(["g++", "-O3", "-std=c++17", f"-I{hpp.parent}", str(drv), "-o", str(exe_gen)], check=True)
            nat_flag = "-mcpu=native"
            r_nat = subprocess.run(["g++", "-O3", nat_flag, "-std=c++17", f"-I{hpp.parent}", str(drv), "-o", str(exe_nat)], capture_output=True)
            if r_nat.returncode != 0:
                nat_flag = "-march=armv9-a+sve2"
                r_nat = subprocess.run(["g++", "-O3", nat_flag, "-std=c++17", f"-I{hpp.parent}", str(drv), "-o", str(exe_nat)], capture_output=True)

            entry = {"case": cname, "native_flag_used": nat_flag if r_nat.returncode == 0 else None}
            b_list = [("generic_o3", exe_gen)] + ([("mcpu_native_o3", exe_nat)] if r_nat.returncode == 0 else [])
            for core_tag, cpus in [("x925", X925_1T), ("a725", A725_1T)]:
                for btag, bexe in b_list:
                    p = subprocess.run(["taskset", "-c", cpus, str(bexe), str(kpath)], text=True, capture_output=True, check=True)
                    m = re.search(r"NS_PER_KEY=([0-9.]+)", p.stdout)
                    if m:
                        ns = float(m.group(1))
                        entry[f"{core_tag}_{btag}_ns"] = ns
                        entry[f"{core_tag}_{btag}_mkeys_s"] = round(1000.0 / ns, 1)
            aot_core_rows.append(entry)
            print(f"  [aot-core] {entry}", flush=True)
    result["aot_by_core"] = aot_core_rows

    result["elapsed_sec"] = round(time.time() - t0, 2)
    out_file = out_dir / "hetero_cores_x925_vs_a725.json"
    out_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"=== HETERO CORE STUDY COMPLETED IN {result['elapsed_sec']}s -> {out_file} ===", flush=True)


if __name__ == "__main__":
    main()
