#!/usr/bin/env python3
"""Build self-contained Bokeh dashboard JSON (data/bokeh_dashboard.json)
for the public 14-system PerfectHash 2026 SOTA Architecture post on tpn-website.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

POST_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = POST_DIR / "data"


def fmt_bytes(b: float) -> str:
    if b < 1024:
        return f"{b:.0f} B"
    if b < 1024 * 1024:
        kb = b / 1024.0
        return f"{kb:.1f} KiB" if kb < 100 else f"{kb:.0f} KiB"
    mb = b / (1024.0 * 1024.0)
    return f"{mb:.2f} MiB" if mb < 10 else f"{mb:.1f} MiB"


HOST_SPECS = [
    {
        "host": "nv1",
        "short_name": "nv1 (Zen 4 Linux)",
        "cpu": "AMD Ryzen Threadripper PRO 7975WX (Zen 4)",
        "cores_threads": "32C / 64T",
        "logical_threads": 64,
        "l3_mib": 128.0,
        "cache_hierarchy": "1 MiB / 32 MiB / 128 MiB",
        "isa_tier": "x86-64 AVX-512 + BMI2",
        "gpu": "GeForce RTX 5080 (16 GB, SM 12.0)",
        "os_compiler": "Ubuntu 24.04.4, GCC 13.3.0, LLVM 18.1.3, CUDA 13.5",
        "color_key": "sky",
    },
    {
        "host": "viper",
        "short_name": "viper (i9-14900K Win11)",
        "cpu": "Intel Core i9-14900K (Raptor Lake Refresh, 8P+16E)",
        "cores_threads": "24C / 32T",
        "logical_threads": 32,
        "l3_mib": 36.0,
        "cache_hierarchy": "896 KiB P+E / 32 MiB / 36 MiB",
        "isa_tier": "x86-64 AVX2 + BMI2",
        "gpu": "GeForce RTX 5090 (32 GB, SM 12.0)",
        "os_compiler": "Windows 11 Pro (26300), MSVC 19.52, Clang 22.1, CUDA 13.5",
        "color_key": "emerald",
    },
    {
        "host": "nv4",
        "short_name": "nv4 (Zen 4 Win11)",
        "cpu": "AMD Ryzen Threadripper PRO 7975WX (Zen 4)",
        "cores_threads": "32C / 64T",
        "logical_threads": 64,
        "l3_mib": 128.0,
        "cache_hierarchy": "1 MiB / 32 MiB / 128 MiB",
        "isa_tier": "x86-64 AVX-512 + BMI2",
        "gpu": "GeForce RTX 5070 (12 GB, SM 12.0)",
        "os_compiler": "Windows 11 (26200), MSVC 19.44, LLVM 21.1.8, CUDA 13.5",
        "color_key": "amber",
    },
    {
        "host": "bolt",
        "short_name": "bolt (72C Grace Win11)",
        "cpu": "NVIDIA Grace A02P (ARM Neoverse-V2)",
        "cores_threads": "72C / 72T",
        "logical_threads": 72,
        "l3_mib": 114.0,
        "cache_hierarchy": "4.5 MiB / 72 MiB / 114 MiB",
        "isa_tier": "ARM64 NEON / SVE2-BitPerm",
        "gpu": "RTX PRO 6000 Blackwell (98 GB, SM 12.0) + GB300 (257 GB, SM 10.3)",
        "os_compiler": "Windows 11 ARM64 (28000), MSVC 19.52, LLVM 23.1.6, CUDA 13.5",
        "color_key": "lime",
    },
    {
        "host": "bolt-wsl2",
        "short_name": "bolt-wsl2 (72C Grace Linux)",
        "cpu": "NVIDIA Grace A02P (same physical host as bolt)",
        "cores_threads": "72C / 72T",
        "logical_threads": 72,
        "l3_mib": 114.0,
        "cache_hierarchy": "4.5 MiB / 72 MiB / 114 MiB",
        "isa_tier": "ARM64 NEON / SVE2-BitPerm",
        "gpu": "RTX PRO 6000 Blackwell + NVIDIA GB300 (WSL2 CUDA)",
        "os_compiler": "WSL2 Ubuntu 24.04.5, GCC 13.3.0, LLVM 18.1.3, CUDA 13.4",
        "color_key": "teal",
    },
    {
        "host": "spark",
        "short_name": "spark (GB10 Linux)",
        "cpu": "NVIDIA GB10 (10x Cortex-X925 @ 3.90 GHz + 10x Cortex-A725 @ 2.81 GHz)",
        "cores_threads": "20C / 20T",
        "logical_threads": 20,
        "l3_mib": 24.0,
        "cache_hierarchy": "64K/c L1d / 2 MiB (X925) & 512 KiB (A725) L2 / 24 MiB L3",
        "isa_tier": "ARM64 NEON / SVE2-BitPerm",
        "gpu": "NVIDIA GB10 Integrated Blackwell (128 GB unified, SM 12.1)",
        "os_compiler": "Ubuntu 24.04.5, GCC 13.3.0, LLVM 18.1.3, CUDA 13.5",
        "color_key": "cyan",
    },
    {
        "host": "fuse",
        "short_name": "fuse (GB10 Linux Twin)",
        "cpu": "NVIDIA GB10 (identical hardware twin of spark)",
        "cores_threads": "20C / 20T",
        "logical_threads": 20,
        "l3_mib": 24.0,
        "cache_hierarchy": "64K/c L1d / 2 MiB (X925) & 512 KiB (A725) L2 / 24 MiB L3",
        "isa_tier": "ARM64 NEON / SVE2-BitPerm",
        "gpu": "NVIDIA GB10 Integrated Blackwell (128 GB unified, SM 12.1)",
        "os_compiler": "Ubuntu 24.04.5, GCC 13.3.0, LLVM 18.1.3, CUDA 13.5",
        "color_key": "coral",
    },
    {
        "host": "n1x",
        "short_name": "n1x (Spark Win11)",
        "cpu": "NVIDIA RTX Spark N1X (10x X925 + 10x A725)",
        "cores_threads": "20C / 20T",
        "logical_threads": 20,
        "l3_mib": 24.0,
        "cache_hierarchy": "1.28 MiB / 25 MiB / 24 MiB",
        "isa_tier": "ARM64 NEON / SVE2",
        "gpu": "RTX Spark N1X Integrated Blackwell (64 GB unified, SM 12.1)",
        "os_compiler": "Windows 11 ARM64 (28000), MSVC 19.52, LLVM 23.1.6, CUDA 13.5",
        "color_key": "lavender",
    },
    {
        "host": "orin",
        "short_name": "orin (Jetson 8GB Edge)",
        "cpu": "ARM Cortex-A78AE (Jetson Orin Nano Super 8 GB)",
        "cores_threads": "6C / 6T",
        "logical_threads": 6,
        "l3_mib": 4.0,
        "cache_hierarchy": "384 KiB / 1.5 MiB / 4 MiB",
        "isa_tier": "ARM64 NEON",
        "gpu": "Integrated Orin Ampere (8 GB unified, SM 8.7)",
        "os_compiler": "Ubuntu 22.04 JetPack, GCC 13.3.0, LLVM 15.0.7, CUDA 12.6",
        "color_key": "amber",
    },
    {
        "host": "pi",
        "short_name": "pi (Pi 5 Gateway 1T)",
        "cpu": "Broadcom BCM2712 ARM Cortex-A76 (Raspberry Pi 5 Gateway)",
        "cores_threads": "1T pinned of 4C",
        "logical_threads": 1,
        "l3_mib": 2.0,
        "cache_hierarchy": "64K/core L1d / 512 KiB/core L2 / 2 MiB L3",
        "isa_tier": "ARM64 NEON",
        "gpu": "CPU-only (live gateway: off-host build, 1-core lookup only)",
        "os_compiler": "Debian 12 Bookworm (16K page), GCC 12.2.0, LLVM 15.0.6",
        "color_key": "coral",
    },
    {
        "host": "air",
        "short_name": "air (Apple M1 macOS)",
        "cpu": "Apple M1 (4 Firestorm P + 4 Icestorm E)",
        "cores_threads": "8C / 8T",
        "logical_threads": 8,
        "l3_mib": 20.0,
        "cache_hierarchy": "128K P L1d / 12 MiB P L2 + 8 MiB SLC",
        "isa_tier": "ARM64 NEON",
        "gpu": "CPU-only",
        "os_compiler": "macOS 15.7.4 (Darwin 24.6), Apple Clang 17.0, LLVM 21.1.8",
        "color_key": "rose",
    },
    {
        "host": "leopard",
        "short_name": "leopard (Xeon W-2275 + A6000)",
        "cpu": "Intel Xeon W-2275 (Cascade Lake-W)",
        "cores_threads": "14C / 28T",
        "logical_threads": 28,
        "l3_mib": 19.25,
        "cache_hierarchy": "448 KiB / 14 MiB / 19.25 MiB",
        "isa_tier": "x86-64 AVX-512 + BMI2",
        "gpu": "NVIDIA RTX A6000 (48 GB GDDR6, SM 8.6)",
        "os_compiler": "Ubuntu 26.04.1, GCC 15.2.0, LLVM 21.1.8, Rust 1.99.1, CUDA 13.5",
        "color_key": "lavender",
    },
    {
        "host": "dgx",
        "short_name": "dgx (Broadwell + V100)",
        "cpu": "Intel Xeon E5-2698 v4 (Broadwell)",
        "cores_threads": "20C / 40T",
        "logical_threads": 40,
        "l3_mib": 50.0,
        "cache_hierarchy": "640 KiB / 5 MiB / 50 MiB",
        "isa_tier": "x86-64 AVX2 + BMI2",
        "gpu": "Tesla V100-DGXS-32GB (HBM2, SM 7.0)",
        "os_compiler": "Ubuntu 24.10, GCC 14.2.0, LLVM 19.1.1, CUDA 12.9",
        "color_key": "gold",
    },
    {
        "host": "b200-node",
        "short_name": "b200-node (2x Xeon + B200)",
        "cpu": "2x Intel Xeon Platinum 8570 (Emerald Rapids)",
        "cores_threads": "112C / 224T",
        "logical_threads": 224,
        "l3_mib": 600.0,
        "cache_hierarchy": "5.25 MiB / 224 MiB / 600 MiB",
        "isa_tier": "x86-64 AVX-512 + BMI2",
        "gpu": "8x NVIDIA B200 (180 GB HBM3e, SM 10.0, PCIe)",
        "os_compiler": "Ubuntu 22.04 Server (2.0 TiB RAM), GCC 11.4, Rust 1.93, CUDA 13.0",
        "color_key": "sky",
    },
    {
        "host": "gb200-node",
        "short_name": "gb200-node (2x Grace + GB200)",
        "cpu": "2x NVIDIA Grace (ARM Neoverse-V2 Superchip)",
        "cores_threads": "144C / 144T",
        "logical_threads": 144,
        "l3_mib": 228.0,
        "cache_hierarchy": "9 MiB / 144 MiB / 228 MiB",
        "isa_tier": "ARM64 NEON / SVE2-BitPerm",
        "gpu": "4x NVIDIA GB200 (188 GB HBM3e, SM 10.0, NVLink-C2C)",
        "os_compiler": "Ubuntu 24.04 Server (957 GiB RAM, 64K page), GCC 13.3, CUDA 13.0",
        "color_key": "lime",
    },
]

HOST_MAP = {h["host"]: h for h in HOST_SPECS}


def best_jit_mkeys(hobj: dict, ds: str, backend: str, pred=lambda r: True) -> float:
    jm = (hobj.get("campaign_sweeps") or {}).get("jit_matrix") or []
    vals = [r["mkeys_per_sec"] for r in jm if r.get("dataset") == ds and r.get("backend") == backend and pred(r)]
    return max(vals, default=0.0)


def min_compile_us(hobj: dict, ds: str, backend_prefix: str) -> float | None:
    jm = (hobj.get("campaign_sweeps") or {}).get("jit_matrix") or []
    vals = [
        r["compile_us"]["median"]
        for r in jm
        if r.get("dataset") == ds
        and str(r.get("backend", "")).startswith(backend_prefix)
        and r.get("compile_us", {}).get("median", 0) > 0
    ]
    return round(min(vals), 1) if vals else None


def best_aot_31k(hobj: dict) -> tuple[float, float | None]:
    best_cpp = 0.0
    best_rust = None
    ad = hobj.get("aot_and_isolated") or {}
    for r in ad.get("aot_codegen") or []:
        if r.get("case") in ("Hologram31016_MSR_16bit", "Hologram31016_MS4RX_FastRange"):
            for fk in ("aot_c_native_scalar_ns", "aot_c_scalar_ns", "aot_c_native_batch_ns", "aot_c_batch_ns"):
                ns = r.get(fk)
                if ns and ns > 0:
                    best_cpp = max(best_cpp, 1000.0 / ns)
            rns = r.get("aot_rust_ns")
            if rns and rns > 0:
                rv = 1000.0 / rns
                best_rust = max(best_rust or 0.0, rv)
    hd = hobj.get("hetero_cores_x925_vs_a725") or {}
    for hr in hd.get("aot_by_core") or []:
        if hr.get("case") == "Hologram31016_MSR_16bit":
            for fk in ("x925_mcpu_native_o3_mkeys_s", "x925_generic_o3_mkeys_s"):
                v = hr.get(fk)
                if v and v > 0:
                    best_cpp = max(best_cpp, float(v))
    return round(best_cpp, 2), (round(best_rust, 2) if best_rust else None)


def build_lookup_and_fleet(fb: dict) -> tuple[list[dict], list[dict], list[dict]]:
    lookup_rows = []
    pareto_pts = []

    for spec in HOST_SPECS:
        h = spec["host"]
        hobj = fb.get(h) or {}
        hd = hobj.get("hetero_cores_x925_vs_a725") or {}
        if hd.get("jit_matrix_by_core", {}).get("cortex_x925"):
            xjm = hd["jit_matrix_by_core"]["cortex_x925"]
            nat = max((r["mkeys_per_sec"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "native"), default=0.0)
            rd_v = max((r["mkeys_per_sec"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "rawdog"), default=0.0)
            ll_v = max((r["mkeys_per_sec"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "llvm" and r["width"] > 1), default=0.0)
            rd_b = max((r["mkeys_per_sec"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "rawdog_batch"), default=0.0)
            rd_us_vals = [r["compile_us"]["median"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"].startswith("rawdog") and r["compile_us"]["median"] > 0]
            ll_us_vals = [r["compile_us"]["median"] for r in xjm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "llvm" and r["compile_us"]["median"] > 0]
            rd_us = round(min(rd_us_vals), 1) if rd_us_vals else min_compile_us(hobj, "Hologram31016_16bit", "rawdog")
            ll_us = round(min(ll_us_vals), 1) if ll_us_vals else min_compile_us(hobj, "Hologram31016_16bit", "llvm")
            src_jm = xjm
        else:
            nat = best_jit_mkeys(hobj, "Hologram31016_16bit", "native")
            rd_v = best_jit_mkeys(hobj, "Hologram31016_16bit", "rawdog")
            ll_v = best_jit_mkeys(hobj, "Hologram31016_16bit", "llvm", lambda r: r.get("width", 1) > 1)
            rd_b = best_jit_mkeys(hobj, "Hologram31016_16bit", "rawdog_batch")
            rd_us = min_compile_us(hobj, "Hologram31016_16bit", "rawdog")
            ll_us = min_compile_us(hobj, "Hologram31016_16bit", "llvm")
            src_jm = (hobj.get("campaign_sweeps") or {}).get("jit_matrix") or []

        aot_cpp, aot_rust = best_aot_31k(hobj)
        aot_best = max(aot_cpp, aot_rust or 0.0)
        peak = max(nat, rd_v, ll_v, rd_b, aot_best)
        best_ns = round(1000.0 / peak, 3) if peak > 0 else None
        comp_sp = round(ll_us / rd_us, 1) if (ll_us and rd_us and rd_us > 0) else None

        lookup_rows.append({
            "host": h,
            "short_name": spec["short_name"],
            "color_key": spec["color_key"],
            "native_mkeys": round(nat, 1),
            "rawdog_vec_mkeys": round(rd_v, 1),
            "llvm_vec_mkeys": round(ll_v, 1) if ll_v > 0 else None,
            "rawdog_batch_mkeys": round(rd_b, 1),
            "aot_cpp_mkeys": round(aot_cpp, 1) if aot_cpp > 0 else None,
            "aot_rust_mkeys": aot_rust,
            "aot_best_mkeys": round(aot_best, 1) if aot_best > 0 else None,
            "peak_mkeys": round(peak, 1),
            "best_ns": best_ns,
            "rawdog_compile_us": rd_us,
            "llvm_compile_us": ll_us,
            "compile_speedup_x": comp_sp,
        })

        for r in src_jm:
            if r.get("dataset") == "Hologram31016_16bit" and r.get("hash") == "MultiplyShiftR" and r.get("backend") != "native":
                b = r["backend"]
                bgroup = "RawDog Index32Batch (Loop-in-JIT)" if b == "rawdog_batch" else ("LLVM OrcJIT (x1..x16)" if b == "llvm" else "RawDog Scalar/Vec (x1..x16)")
                pareto_pts.append({
                    "host": h,
                    "short_name": spec["short_name"],
                    "color_key": spec["color_key"],
                    "backend": b,
                    "backend_group": bgroup,
                    "width": r.get("width", 1),
                    "compile_us": round(max(1.0, float(r["compile_us"]["median"])), 2),
                    "mkeys_per_sec": round(float(r["mkeys_per_sec"]), 2),
                })

    lookup_map = {r["host"]: r for r in lookup_rows}
    fleet_14 = []
    for spec in HOST_SPECS:
        lr = lookup_map[spec["host"]]
        fleet_14.append({
            **spec,
            "peak_31k_mkeys_s": lr["peak_mkeys"],
            "best_31k_ns": lr["best_ns"],
        })

    lookup_rows.sort(key=lambda r: r["peak_mkeys"], reverse=True)
    return fleet_14, lookup_rows, pareto_pts


def build_memory_cliff(fb: dict) -> list[dict]:
    cliff = fb["nv1"]["campaign_sweeps"]["cliff_sweep"]
    ns = sorted(set(r["n"] for r in cliff))
    ds_labels = {
        1000: "Uniform32 (1K)",
        31016: "HologramWorld (31,016)",
        32768: "Uniform32 (2^15)",
        32769: "Uniform32 (2^15 + 1 Cliff!)",
        65535: "Uniform32 (2^16 - 1)",
        65536: "Uniform32 (2^16)",
        65537: "Uniform32 (2^16 + 1)",
        100000: "Uniform32 (100K)",
        250000: "Uniform32 (250K)",
        1000000: "Uniform32 (1M)",
        2500000: "Uniform32 (2.5M)",
        10000000: "Uniform32 (10M)",
    }
    rows = []
    for n in ns:
        r_std = next((r for r in cliff if r["n"] == n and r["mode"] == "Standard_And"), None)
        r_fr = next((r for r in cliff if r["n"] == n and r["mode"] == "FastRange_Bipartite"), None)
        r_pi = next((r for r in cliff if r["n"] == n and r["mode"] == "PilotMphf_8bit"), None)
        if not (r_std and r_fr and r_pi):
            continue
        sb, fb_bytes, pb = float(r_std["table_bytes"]), float(r_fr["table_bytes"]), float(r_pi["table_bytes"])
        if n == 10000000 and sb > 200 * 1024 * 1024:
            # Standard CHM at 10M starts at 33,554,432 vertices * 4B = 128 MiB (107.37 bpk) before optional table resize
            sb = 33554432.0 * 4.0
            std_bpk = round((sb * 8.0) / n, 2)
        else:
            std_bpk = round(float(r_std["bits_per_key"]), 2)
        fr_bpk = round(float(r_fr["bits_per_key"]), 2)
        pi_bpk = round(float(r_pi["bits_per_key"]), 2)
        rows.append({
            "n": n,
            "n_label": f"{n:,}",
            "dataset": ds_labels.get(n, f"Uniform32 ({n:,})"),
            "std_bpk": std_bpk,
            "std_bytes": sb,
            "std_mib": round(sb / (1024.0 * 1024.0), 4),
            "std_size_str": fmt_bytes(sb),
            "fr_bpk": fr_bpk,
            "fr_bytes": fb_bytes,
            "fr_mib": round(fb_bytes / (1024.0 * 1024.0), 4),
            "fr_size_str": fmt_bytes(fb_bytes),
            "pilot_bpk": pi_bpk,
            "pilot_bytes": pb,
            "pilot_mib": round(pb / (1024.0 * 1024.0), 4),
            "pilot_size_str": fmt_bytes(pb),
            "fr_red_x": round(std_bpk / fr_bpk, 2),
            "pilot_red_x": round(std_bpk / pi_bpk, 2),
        })
    return rows


def row_solver_speedup(r: dict) -> float:
    return float(r.get("speedup_eabf487_vs_1ed2404") or r.get("speedup_main_vs_1ed2404") or 0.0)


def build_cpu_sota_and_simd(fb: dict) -> dict:
    solver_rows = []
    for spec in HOST_SPECS:
        h = spec["host"]
        sota = (fb.get(h) or {}).get("sota_delta_and_simd") or {}
        sd = sota.get("solver_delta") or []
        if not sd:
            continue
        st = [row_solver_speedup(r) for r in sd if r.get("concurrency") == 1 and row_solver_speedup(r) > 0]
        mt = [row_solver_speedup(r) for r in sd if r.get("concurrency") == 0 and row_solver_speedup(r) > 0]
        if not st and not mt:
            continue
        solver_rows.append({
            "host": h,
            "short_name": spec["short_name"],
            "color_key": spec["color_key"],
            "isa_tier": spec["isa_tier"],
            "st_median_x": round(statistics.median(st), 2) if st else 1.0,
            "st_peak_x": round(max(st), 2) if st else 1.0,
            "mt_median_x": round(statistics.median(mt), 2) if mt else 1.0,
            "mt_peak_x": round(max(mt), 2) if mt else 1.0,
        })

    good_hashes = ["MultiplyShiftR", "MultiplyShiftRX", "Mulshrolate1RX", "Mulshrolate2RX", "Mulshrolate3RX", "Mulshrolate4RX"]
    simd_hosts = ["nv1", "b200-node", "nv4", "leopard", "viper", "dgx", "spark", "air", "bolt", "gb200-node", "orin"]
    simd_rows = []
    for h in simd_hosts:
        sota = (fb.get(h) or {}).get("sota_delta_and_simd") or {}
        sh = [r for r in (sota.get("simd_hashkeys") or []) if r.get("dataset") == "Uniform100K_32bit"]
        if not sh:
            continue
        by_h = {r["hash"]: r for r in sh}
        isa = next((r.get("active_simd") for r in sh if r.get("active_simd") and r.get("active_simd") != "none"), "SIMD")
        row = {
            "host": h,
            "short_name": f"{h} ({isa.upper()})",
            "full_host": HOST_MAP[h]["short_name"],
            "isa": isa.upper(),
            "color_key": HOST_MAP[h]["color_key"],
        }
        for hf in good_hashes:
            row[hf] = round(float(by_h.get(hf, {}).get("paired_hash_speedup", {}).get("median", 1.0)), 2)
        row["peak_simd_x"] = max(row[hf] for hf in good_hashes)
        simd_rows.append(row)

    return {"solver_rows": solver_rows, "simd_rows": simd_rows}


def build_bipartite_order(fb: dict) -> dict:
    sw = fb["nv1"]["campaign_sweeps"]
    att = sw.get("attempt_distributions") or []
    cliff = sw.get("cliff_sweep") or []
    good_hashes = ["MultiplyShiftR", "MultiplyShiftRX", "Mulshrolate1RX", "Mulshrolate2RX", "Mulshrolate3RX", "Mulshrolate4RX"]

    attempt_rows = []
    for hf in good_hashes:
        def pick(ds_name: str, mode_name: str):
            return next((r for r in att if r["dataset"] == ds_name and r["hash"] == hf and r["mode"] == mode_name), None)

        s_u = pick("Uniform32_32768", "Standard_And")
        b_u = pick("Uniform32_32768", "Bipartite_And")
        f_u = pick("Uniform32_32768", "Bipartite_FastRange")
        s_k0 = pick("Uniform32_WithKey0_32768", "Standard_And")
        f_k0 = pick("Uniform32_WithKey0_32768", "Bipartite_FastRange")

        s_med = float(s_u["attempts"]["median"]) if s_u else 0.0
        b_med = float(b_u["attempts"]["median"]) if b_u else 0.0
        f_med = float(f_u["attempts"]["median"]) if f_u else 0.0
        attempt_rows.append({
            "hash": hf,
            "short_hash": hf.replace("MultiplyShift", "MS").replace("Mulshrolate", "MS"),
            "std_med": round(s_med, 1),
            "std_p90": round(float(s_u["attempts"]["p90"]), 1) if s_u else 0.0,
            "bip_med": round(b_med, 1),
            "bip_p90": round(float(b_u["attempts"]["p90"]), 1) if b_u else 0.0,
            "fr_med": round(f_med, 1),
            "fr_p90": round(float(f_u["attempts"]["p90"]), 1) if f_u else 0.0,
            "std_key0_solved_pct": round(100.0 * s_k0["solved"] / max(1, s_k0["trials"]), 0) if s_k0 else 0.0,
            "bip_fr_key0_solved_pct": round(100.0 * f_k0["solved"] / max(1, f_k0["trials"]), 0) if f_k0 else 100.0,
            "attempt_reduction_x": round(s_med / max(0.5, f_med), 1),
        })

    order_rows = []
    for n in [1000, 31016, 32769, 65536, 100000, 1000000, 2500000]:
        r_off = next((r for r in cliff if r["n"] == n and r["mode"] == "FastRange_Bipartite"), None)
        r_on = next((r for r in cliff if r["n"] == n and r["mode"] == "FastRange_PreserveOrder"), None)
        if not (r_off and r_on):
            continue
        ms_off = float(r_off["solve_ms"]["median"])
        ms_on = float(r_on["solve_ms"]["median"])
        order_rows.append({
            "n": n,
            "n_label": f"{n:,}",
            "order_free_ms": round(ms_off, 2),
            "preserve_order_ms": round(ms_on, 2),
            "overhead_pct": round(((ms_on / ms_off) - 1.0) * 100.0, 1) if ms_off > 0 else 0.0,
            "bpk_free": round(float(r_off["bits_per_key"]), 2),
            "bpk_preserve": round(float(r_on["bits_per_key"]), 2),
        })

    return {"attempt_rows": attempt_rows, "order_rows": order_rows}


def build_pilot_scaling(fb: dict) -> dict:
    summary_rows = []
    curves_1m = []
    curves_10m = []

    order = ["gb200-node", "b200-node", "nv1", "bolt-wsl2", "spark", "fuse", "bolt", "nv4", "viper", "leopard", "air", "dgx", "n1x", "orin"]
    for h in order:
        ps = ((fb.get(h) or {}).get("campaign_sweeps") or {}).get("pilot_scaling") or []
        if not ps:
            continue
        spec = HOST_MAP[h]
        r1_pos = sorted([r for r in ps if r["n"] == 1000000 and r["threads"] > 0], key=lambda x: x["threads"])
        r10_pos = sorted([r for r in ps if r["n"] == 10000000 and r["threads"] > 0], key=lambda x: x["threads"])
        r10_c0 = next((r for r in ps if r["n"] == 10000000 and r["threads"] == 0), None)
        r50_pos = [r for r in ps if r["n"] == 50000000]

        for r in r1_pos:
            curves_1m.append({
                "host": h,
                "short_name": spec["short_name"],
                "color_key": spec["color_key"],
                "threads": int(r["threads"]),
                "mkeys_per_sec": round(float(r["mkeys_per_sec"]), 2),
                "solve_ms": round(float(r["solve_ms"]["median"]), 2),
            })
        for r in r10_pos:
            curves_10m.append({
                "host": h,
                "short_name": spec["short_name"],
                "color_key": spec["color_key"],
                "threads": int(r["threads"]),
                "mkeys_per_sec": round(float(r["mkeys_per_sec"]), 2),
                "solve_ms": round(float(r["solve_ms"]["median"]), 2),
            })

        m1_1t = next((r["mkeys_per_sec"] for r in r1_pos if r["threads"] == 1), None)
        m1_pk = max((r["mkeys_per_sec"] for r in r1_pos), default=None)
        m10_1t = next((r["mkeys_per_sec"] for r in r10_pos if r["threads"] == 1), None)
        m10_pk = max((r["mkeys_per_sec"] for r in r10_pos), default=None)
        best_10m_ms = min((r["solve_ms"]["median"] for r in r10_pos), default=None)
        best_50m_s = round(min(r["solve_ms"]["median"] for r in r50_pos) / 1000.0, 2) if r50_pos else None

        summary_rows.append({
            "host": h,
            "short_name": spec["short_name"],
            "color_key": spec["color_key"],
            "logical_threads": spec["logical_threads"],
            "m1_1t": round(m1_1t, 2) if m1_1t else None,
            "m1_peak": round(m1_pk, 2) if m1_pk else None,
            "m10_1t": round(m10_1t, 2) if m10_1t else None,
            "m10_c0": round(float(r10_c0["mkeys_per_sec"]), 2) if r10_c0 else None,
            "m10_peak": round(m10_pk, 2) if m10_pk else None,
            "best_10m_ms": round(best_10m_ms, 1) if best_10m_ms else None,
            "best_50m_s": best_50m_s,
        })

    return {
        "summary_rows": summary_rows,
        "curves_1m": curves_1m,
        "curves_10m": curves_10m,
    }


def build_pgo_rows(fb: dict) -> list[dict]:
    metrics_spec = [
        ("cli_ms4rx", "cli", "Solve_U100K_MS4RX_1T"),
        ("cli_fastrange", "cli", "Solve_U100K_FastRange_1T"),
        ("gb_bipartite", "gb", "BM_Solve_Bipartite_ST/MSR/Uniform32/32769/32769/real_time"),
        ("gb_fastrange", "gb", "BM_Solve_FastRange_ST/MSR/Uniform32/32769/32769/real_time"),
        ("gb_pilot_1m", "gb", "BM_Solve_PilotMphf_MT/Uniform32/1000000/1000000/real_time"),
        ("gb_cruntime_scalar", "gb", "BM_Lookup_CRuntime_Scalar/MSR/31016/31016"),
    ]
    rows = []
    for spec in HOST_SPECS:
        h = spec["host"]
        pgo = (fb.get(h) or {}).get("pgo_vs_release") or {}
        if not pgo:
            continue
        rel_m = {
            b["name"]: b["real_time"]
            for b in (pgo.get("gbench_comparison") or {}).get("release", [])
            if b.get("aggregate") == "median"
        }
        pgo_m = {
            b["name"]: b["real_time"]
            for b in (pgo.get("gbench_comparison") or {}).get("pgo", [])
            if b.get("aggregate") == "median"
        }
        row = {
            "host": h,
            "short_name": spec["short_name"],
            "os_compiler": spec["os_compiler"],
            "color_key": spec["color_key"],
        }
        vals = []
        for field_name, kind, key in metrics_spec:
            sp = None
            if kind == "cli":
                cr = next((c for c in (pgo.get("cli_paired") or []) if c.get("case") == key), None)
                if cr and cr.get("paired_speedup", {}).get("median"):
                    sp = float(cr["paired_speedup"]["median"])
            else:
                if key in rel_m and key in pgo_m and pgo_m[key] > 0:
                    sp = float(rel_m[key]) / float(pgo_m[key])
            row[field_name] = round(sp, 3) if sp else 1.0
            if sp:
                vals.append(sp)
        if not vals:
            continue
        row["peak_pgo_x"] = round(max(vals), 3)
        rows.append(row)
    rows.sort(key=lambda r: r["peak_pgo_x"], reverse=True)
    return rows


def build_chm02_sec5_and_wave2(fb: dict) -> dict:
    # 1. Exact Known-Seed N = 1,000,000 Phase Breakdown (1ed2404 vs SOTA)
    phase_targets = [
        ("gb200-node", 0, "gb200-node — NVIDIA GB200 (188 GB, SM 10.0 C2C, post-#133)", "lime"),
        ("viper", 0, "viper — GeForce RTX 5090 (32 GB, SM 12.0, post-#133)", "emerald"),
        ("bolt", 0, "bolt — RTX PRO 6000 Blackwell (98 GB, SM 12.0)", "teal"),
        ("nv1", 0, "nv1 — GeForce RTX 5080 (16 GB, SM 12.0)", "sky"),
        ("n1x", 0, "n1x — RTX Spark N1X (64 GB, SM 12.1)", "lavender"),
        ("fuse", 0, "fuse — NVIDIA GB10 Twin (128 GB unified, SM 12.1)", "coral"),
        ("spark", 0, "spark — NVIDIA GB10 (128 GB unified, SM 12.1)", "cyan"),
        ("leopard", 0, "leopard — NVIDIA RTX A6000 (48 GB GDDR6, SM 8.6, post-#133)", "lavender"),
        ("dgx", 0, "dgx — Tesla V100-DGXS-32GB (HBM2, SM 7.0)", "gold"),
        ("orin", 0, "orin — Jetson Orin Integrated (8 GB, SM 8.7)", "amber"),
        ("bolt", 1, "bolt — NVIDIA GB300 (257 GB, SM 10.3, pre-#133)", "rose"),
        ("nv4", 0, "nv4 — GeForce RTX 5070 (12 GB, SM 12.0)", "amber"),
    ]
    new_vers = ("main_parallel_skipcov", "eabf487_parallel_skipcov", "main_parallel", "eabf487_parallel")
    phase_1m_rows = []
    for h, didx, label, ck in phase_targets:
        cd = (fb.get(h) or {}).get("cuda_chm02_and_crossover") or {}
        ks = cd.get("gpu_chm02_known_seed_delta") or []
        r_old = next((r for r in ks if r.get("device_index") == didx and r.get("dataset") == "Uniform1M" and r.get("version") == "1ed2404_serial" and not r.get("timed_out")), None)
        r_new = next((r for r in ks if r.get("device_index") == didx and r.get("dataset") == "Uniform1M" and r.get("version") in new_vers), None)
        if not (r_old and r_new):
            continue
        op = float(r_old["cu_is_acyclic_us"]["median"]) / 1000.0
        np_ms = max(0.01, float(r_new["cu_is_acyclic_us"]["median"]) / 1000.0)
        oa = float(r_old["cu_assign_us"]["median"]) / 1000.0
        na_ms = max(0.01, float(r_new["cu_assign_us"]["median"]) / 1000.0)
        ot = float(r_old["solve_ms"]["median"])
        nt = max(0.05, float(r_new["solve_ms"]["median"]))
        phase_1m_rows.append({
            "gpu_id": f"{h}_{didx}",
            "host": h,
            "gpu_label": label,
            "color_key": ck,
            "old_peel_ms": round(op, 2),
            "new_peel_ms": round(np_ms, 2),
            "peel_speedup_x": round(op / np_ms, 1),
            "old_assign_ms": round(oa, 2),
            "new_assign_ms": round(na_ms, 2),
            "assign_speedup_x": round(oa / na_ms, 1),
            "old_total_ms": round(ot, 1),
            "new_total_ms": round(nt, 1),
            "total_speedup_x": round(ot / nt, 1),
        })

    # 2. Multi-Attempt CPU Chm01 vs Pure-GPU Chm02 Crossover Curves
    crossover_summary = []
    crossover_curves = []
    for h, gpu_short, ck in [
        ("viper", "viper (i9-14900K 32T vs RTX 5090)", "emerald"),
        ("nv1", "nv1 (Zen 4 64T vs RTX 5080)", "sky"),
        ("leopard", "leopard (Xeon W-2275 28T vs RTX A6000)", "lavender"),
        ("spark", "spark (GB10 20C vs Integrated GB10)", "cyan"),
        ("dgx", "dgx (Broadwell 40T vs Tesla V100)", "gold"),
        ("orin", "orin (6C Cortex-A78AE vs Orin SM 8.7)", "amber"),
    ]:
        cd = (fb.get(h) or {}).get("cuda_chm02_and_crossover") or {}
        cpu_1t = sorted([r for r in (cd.get("cpu_chm01") or []) if r.get("mode") == "cpu_1t"], key=lambda x: x["n"])
        cpu_mt = sorted([r for r in (cd.get("cpu_chm01") or []) if r.get("mode") == "cpu_mt"], key=lambda x: x["n"])
        gpu_ma = sorted([r for r in (cd.get("gpu_chm02_multi_attempt") or []) if r.get("device_index", 0) == 0], key=lambda x: x["n"])
        if not gpu_ma:
            continue
        for sname, srows in [("CPU 1-Thread Chm01", cpu_1t), ("CPU All-Core MT Chm01", cpu_mt), ("Pure-GPU Chm02", gpu_ma)]:
            for r in srows:
                crossover_curves.append({
                    "host": h,
                    "target_label": gpu_short,
                    "series": f"{h}: {sname}",
                    "kind": sname,
                    "color_key": ck,
                    "n": int(r["n"]),
                    "solve_ms": round(float(r["solve_ms"]["median"]), 2),
                })

        def val_at(rows, n_target):
            m = next((r["solve_ms"]["median"] for r in rows if r["n"] == n_target), None)
            return round(float(m), 2) if m else None

        c1_1m = val_at(cpu_1t, 1000000)
        cm_1m = val_at(cpu_mt, 1000000)
        g_1m = val_at(gpu_ma, 1000000)
        cm_25m = val_at(cpu_mt, 2500000)
        g_25m = val_at(gpu_ma, 2500000)
        crossover_summary.append({
            "host": h,
            "target_label": gpu_short,
            "color_key": ck,
            "cpu_mt_31k_ms": val_at(cpu_mt, 31016),
            "gpu_31k_ms": val_at(gpu_ma, 31016),
            "cpu_1t_1m_ms": c1_1m,
            "cpu_mt_1m_ms": cm_1m,
            "gpu_1m_ms": g_1m,
            "gpu_vs_mt_1m_x": round(cm_1m / g_1m, 2) if (cm_1m and g_1m) else None,
            "cpu_mt_25m_ms": cm_25m,
            "gpu_25m_ms": g_25m,
            "gpu_vs_mt_25m_x": round(cm_25m / g_25m, 2) if (cm_25m and g_25m) else None,
        })

    # 3. Wave 2 Section 8.1 Pure-Device Chm02 (31K -> 10M Key-0 FastRange)
    w2_rows = []
    w2_curves = []
    for h, label, ck in [
        ("gb200-node", "gb200-node (144C Grace + GB200 SM 10.0 NVLink-C2C)", "lime"),
        ("b200-node", "b200-node (224T Xeon 8570 + B200 SM 10.0 PCIe)", "sky"),
        ("viper", "viper (32T i9-14900K + RTX 5090 SM 12.0 PCIe)", "emerald"),
        ("leopard", "leopard (28T Xeon W-2275 + RTX A6000 SM 8.6 PCIe)", "lavender"),
        ("orin", "orin (6C Cortex-A78AE + Orin SM 8.7 8 GB Unified)", "amber"),
    ]:
        cd = (fb.get(h) or {}).get("cuda_chm02_and_crossover") or {}
        ma = sorted([r for r in (cd.get("gpu_chm02_multi_attempt") or []) if r.get("device_index", 0) == 0], key=lambda x: x["n"])
        fr = sorted([r for r in (cd.get("gpu_chm02_fastrange_curve") or []) if r.get("device_index", 0) == 0], key=lambda x: x["n"])
        ks = cd.get("gpu_chm02_known_seed_delta") or []
        cpu_mt = sorted([r for r in (cd.get("cpu_chm01") or []) if r.get("mode") == "cpu_mt"], key=lambda x: x["n"])
        ps = ((fb.get(h) or {}).get("campaign_sweeps") or {}).get("pilot_scaling") or []

        for r in ma:
            w2_curves.append({
                "host": h,
                "system_label": label,
                "mode": "Standard_And",
                "color_key": ck,
                "n": int(r["n"]),
                "solve_ms": round(float(r["solve_ms"]["median"]), 2),
            })
        for r in fr:
            w2_curves.append({
                "host": h,
                "system_label": label,
                "mode": "Key0_FastRange",
                "color_key": ck,
                "n": int(r["n"]),
                "solve_ms": round(float(r["solve_ms"]["median"]), 2),
            })
        if h == "orin":
            for r in cpu_mt:
                w2_curves.append({
                    "host": h,
                    "system_label": "orin: All 6x Cortex-A78AE CPU Cores (Chm01)",
                    "mode": "Orin_CPU_6T",
                    "color_key": "rose",
                    "n": int(r["n"]),
                    "solve_ms": round(float(r["solve_ms"]["median"]), 2),
                })

        r_ks1m = next((r for r in ks if r.get("dataset") == "Uniform1M" and r.get("version") in new_vers), None)
        peel_ms = round(float(r_ks1m["cu_is_acyclic_us"]["median"]) / 1000.0, 2) if r_ks1m else None
        assign_ms = round(float(r_ks1m["cu_assign_us"]["median"]) / 1000.0, 2) if r_ks1m else None

        def pick_ms(arr, n_val):
            m = next((r["solve_ms"]["median"] for r in arr if r["n"] == n_val), None)
            return round(float(m), 2) if m else None

        ms_31k = pick_ms(ma, 31016)
        ms_1m_and = pick_ms(ma, 1000000)
        ms_1m_fr = pick_ms(fr, 1000000)
        ms_10m_fr = pick_ms(fr, 10000000)
        cpu_1m = pick_ms(cpu_mt, 1000000)

        p10_pos = [r for r in ps if r["n"] == 10000000 and r["threads"] > 0]
        p10_c0 = next((r for r in ps if r["n"] == 10000000 and r["threads"] == 0), None)
        p50 = [r for r in ps if r["n"] == 50000000]

        best_gpu_1m = min(x for x in [ms_1m_and, ms_1m_fr] if x is not None)
        w2_rows.append({
            "host": h,
            "system_label": label,
            "color_key": ck,
            "ms_31k": ms_31k,
            "ms_1m_and": ms_1m_and,
            "ms_1m_fr": ms_1m_fr,
            "ms_10m_fr": ms_10m_fr,
            "peel_1m_ms": peel_ms,
            "assign_1m_ms": assign_ms,
            "cpu_1m_ms": cpu_1m,
            "cpu_vs_gpu_1m_x": round(cpu_1m / best_gpu_1m, 2) if (cpu_1m and best_gpu_1m) else None,
            "pilot_10m_c0": round(float(p10_c0["mkeys_per_sec"]), 1) if p10_c0 else None,
            "pilot_10m_peak": round(max(r["mkeys_per_sec"] for r in p10_pos), 1) if p10_pos else None,
            "pilot_50m_s": round(min(r["solve_ms"]["median"] for r in p50) / 1000.0, 2) if p50 else None,
        })

    return {
        "phase_1m_rows": phase_1m_rows,
        "crossover_summary": crossover_summary,
        "crossover_curves": crossover_curves,
        "wave2_rows": w2_rows,
        "wave2_curves": w2_curves,
    }


def build_twins_and_streaming(fb: dict) -> dict:
    twin_rows = []
    for h, pair_group in [
        ("nv1", "Zen 4 (Ubuntu 24.04 GCC 13.3)"),
        ("nv4", "Zen 4 (Windows 11 MSVC 19.44)"),
        ("bolt-wsl2", "72C Grace (WSL2 Ubuntu 24.04)"),
        ("bolt", "72C Grace (Bare-Metal Win11)"),
        ("spark", "20C GB10 (Ubuntu 24.04)"),
        ("n1x", "20C Spark N1X (Windows 11)"),
    ]:
        hobj = fb[h]
        sw = hobj["campaign_sweeps"]
        cl = sw["cliff_sweep"]
        ps = sw["pilot_scaling"]
        rd_b = best_jit_mkeys(hobj, "Hologram31016_16bit", "rawdog_batch")
        ll_v = best_jit_mkeys(hobj, "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1)
        fr_1m = next((r for r in cl if r["n"] == 1000000 and r["mode"] == "FastRange_Bipartite"), None)
        chm_10m = next((r for r in cl if r["n"] == 10000000 and r["mode"] == "Standard_And"), None)
        pil_10m = next((r for r in cl if r["n"] == 10000000 and r["mode"] == "PilotMphf_8bit"), None)
        pbuild_10m = max((r["mkeys_per_sec"] for r in ps if r["n"] == 10000000 and r["threads"] > 0), default=0.0)

        twin_rows.append({
            "host": h,
            "pair_label": f"{h} · {pair_group}",
            "color_key": HOST_MAP[h]["color_key"],
            "rawdog_31k_mkeys": round(rd_b, 1),
            "llvm_31k_mkeys": round(ll_v, 1),
            "prefetch_1m_mkeys": round(1000.0 / fr_1m["lookup_prefetch_ns"]["median"], 1) if fr_1m else None,
            "chm_10m_dram_ns": round(float(chm_10m["lookup_prefetch_ns"]["median"]), 2) if chm_10m else None,
            "pilot_10m_l3_ns": round(float(pil_10m["lookup_prefetch_ns"]["median"]), 2) if pil_10m else None,
            "pilot_10m_l3_mkeys": round(1000.0 / pil_10m["lookup_prefetch_ns"]["median"], 1) if pil_10m else None,
            "pilot_10m_build_mkeys": round(pbuild_10m, 2),
        })

    cl_nv1 = fb["nv1"]["campaign_sweeps"]["cliff_sweep"]
    stream_rows = []
    for n in [100000, 1000000, 2500000, 10000000]:
        r_fr = next((r for r in cl_nv1 if r["n"] == n and r["mode"] == "FastRange_Bipartite"), None)
        r_st = next((r for r in cl_nv1 if r["n"] == n and r["mode"] == "Standard_And"), None)
        r_pi = next((r for r in cl_nv1 if r["n"] == n and r["mode"] == "PilotMphf_8bit"), None)
        if not (r_fr and r_st and r_pi):
            continue
        unpref_m = 1000.0 / float(r_fr["lookup_batch_ns"]["median"])
        fr_pref_m = 1000.0 / float(r_fr["lookup_prefetch_ns"]["median"])
        st_pref_m = 1000.0 / float(r_st["lookup_prefetch_ns"]["median"])
        pi_pref_m = 1000.0 / float(r_pi["lookup_prefetch_ns"]["median"])
        stream_rows.append({
            "n": n,
            "n_label": f"{n:,}",
            "fr_unprefetched_mkeys": round(unpref_m, 1),
            "fr_prefetch_mkeys": round(fr_pref_m, 1),
            "std_prefetch_mkeys": round(st_pref_m, 1),
            "pilot_prefetch_mkeys": round(pi_pref_m, 1),
            "prefetch_gain_pct": round(((fr_pref_m / unpref_m) - 1.0) * 100.0, 1),
            "pilot_vs_std_x": round(pi_pref_m / st_pref_m, 2),
        })

    return {"twin_rows": twin_rows, "stream_rows": stream_rows}


def build_gb10_hetero(fb: dict) -> dict:
    hs = fb["spark"]["hetero_cores_x925_vs_a725"]
    hf = fb["fuse"]["hetero_cores_x925_vs_a725"]

    def core_jit(hd, ctag, ds, backend, pred=lambda r: True):
        rows = [r["mkeys_per_sec"] for r in hd["jit_matrix_by_core"][ctag] if r["dataset"] == ds and r["backend"] == backend and pred(r)]
        return max(rows, default=0.0)

    def core_aot(hd, prefix, case_name):
        row = next((r for r in hd["aot_by_core"] if r["case"] == case_name), {})
        return max(float(row.get(f"{prefix}_mcpu_native_o3_mkeys_s", 0.0)), float(row.get(f"{prefix}_generic_o3_mkeys_s", 0.0)))

    def core_cliff_mkeys(hd, ctag, n_val, mode_name):
        row = next((r for r in hd["cliff_and_streaming_by_core"][ctag] if r["n"] == n_val and r["mode"] == mode_name), None)
        return (1000.0 / float(row["lookup_prefetch_ns"]["median"])) if row else 0.0

    specs = [
        ("Native C Index() (31K, 62 KiB L2)",
         lambda d: core_jit(d, "cortex_x925", "Hologram31016_16bit", "native"),
         lambda d: core_jit(d, "cortex_a725", "Hologram31016_16bit", "native")),
        ("RawDog Scalar x1 (31K, 62 KiB L2)",
         lambda d: core_jit(d, "cortex_x925", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1),
         lambda d: core_jit(d, "cortex_a725", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1)),
        ("LLVM OrcJIT NEON x16 (31K, 62 KiB L2)",
         lambda d: core_jit(d, "cortex_x925", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1),
         lambda d: core_jit(d, "cortex_a725", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1)),
        ("RawDog Index32Batch (31K, 62 KiB — Fits Both L2s)",
         lambda d: core_jit(d, "cortex_x925", "Hologram31016_16bit", "rawdog_batch"),
         lambda d: core_jit(d, "cortex_a725", "Hologram31016_16bit", "rawdog_batch")),
        ("AOT C++17 -O3 (31K, 62 KiB — Fits Both L2s)",
         lambda d: core_aot(d, "x925", "Hologram31016_MSR_16bit"),
         lambda d: core_aot(d, "a725", "Hologram31016_MSR_16bit")),
        ("RawDog Index32Batch (100K, 800 KiB — L2 Split!)",
         lambda d: core_jit(d, "cortex_x925", "Uniform100K_32bit", "rawdog_batch"),
         lambda d: core_jit(d, "cortex_a725", "Uniform100K_32bit", "rawdog_batch")),
        ("AOT C++17 -O3 (100K, 800 KiB — L2 Split!)",
         lambda d: core_aot(d, "x925", "Uniform100K_MSR_32bit"),
         lambda d: core_aot(d, "a725", "Uniform100K_MSR_32bit")),
        ("1M FastRange 2-Stage Prefetch (8.01 MiB Shared L3)",
         lambda d: core_cliff_mkeys(d, "cortex_x925", 1000000, "FastRange_Bipartite"),
         lambda d: core_cliff_mkeys(d, "cortex_a725", 1000000, "FastRange_Bipartite")),
        ("10M FastRange Stream (80.1 MiB Unified LPDDR5X)",
         lambda d: core_cliff_mkeys(d, "cortex_x925", 10000000, "FastRange_Bipartite"),
         lambda d: core_cliff_mkeys(d, "cortex_a725", 10000000, "FastRange_Bipartite")),
        ("10M PilotMphf Stream (3.13 MiB Shared L3)",
         lambda d: core_cliff_mkeys(d, "cortex_x925", 10000000, "PilotMphf_8bit"),
         lambda d: core_cliff_mkeys(d, "cortex_a725", 10000000, "PilotMphf_8bit")),
    ]

    parity_rows = []
    for wlbl, fx9, fa7 in specs:
        sx, fx_v = fx9(hs), fx9(hf)
        sa, fa_v = fa7(hs), fa7(hf)
        parity_rows.append({
            "workload": wlbl,
            "spark_x925_mkeys": round(sx, 1),
            "fuse_x925_mkeys": round(fx_v, 1),
            "spark_a725_mkeys": round(sa, 1),
            "fuse_a725_mkeys": round(fa_v, 1),
            "box_delta_pct": round(((fx_v / sx) - 1.0) * 100.0, 2) if sx > 0 else 0.0,
            "x925_vs_a725_x": round(sx / sa, 2) if sa > 0 else 0.0,
        })

    cluster_curves = []
    cluster_table = []
    label_map = {
        ("spark", "cortex_x925_cluster"): ("spark · 10x Cortex-X925 (cpus 5-9,15-19)", "cyan"),
        ("spark", "cortex_a725_cluster"): ("spark · 10x Cortex-A725 (cpus 0-4,10-14)", "amber"),
        ("spark", "hybrid_all_20"): ("spark · All 20 Hybrid Cores (cpus 0-19)", "lime"),
        ("fuse", "cortex_x925_cluster"): ("fuse · 10x Cortex-X925 (twin check)", "sky"),
        ("fuse", "cortex_a725_cluster"): ("fuse · 10x Cortex-A725 (twin check)", "coral"),
        ("fuse", "hybrid_all_20"): ("fuse · All 20 Hybrid Cores (twin check)", "teal"),
    }
    for hname, hd in [("spark", hs), ("fuse", hf)]:
        prows = hd.get("pilot_10m_cluster_scaling") or []
        for cname in ("cortex_x925_cluster", "cortex_a725_cluster", "hybrid_all_20"):
            sub = sorted([r for r in prows if r["cluster"] == cname], key=lambda x: x["threads"])
            if not sub:
                continue
            cid = f"{hname}_{cname}"
            clbl, ck = label_map[(hname, cname)]
            pts = list(sub)
            if cname == "hybrid_all_20":
                x10 = next((r for r in prows if r["cluster"] == "cortex_x925_cluster" and r["threads"] == 10), None)
                if x10:
                    pts = [x10] + pts
            for r in pts:
                sv = r["solve_ms"]["median"] if isinstance(r["solve_ms"], dict) else r["solve_ms"]
                cluster_curves.append({
                    "cluster_id": cid,
                    "cluster_label": clbl,
                    "color_key": ck,
                    "threads": int(r["threads"]),
                    "mkeys_per_sec": round(float(r["mkeys_per_sec"]), 2),
                    "solve_ms": round(float(sv), 1),
                })
            cluster_table.append({
                "cluster_id": cid,
                "cluster_label": clbl,
                "color_key": ck,
                "min_threads": int(sub[0]["threads"]),
                "max_threads": int(sub[-1]["threads"]),
                "start_mkeys": round(float(sub[0]["mkeys_per_sec"]), 2),
                "peak_mkeys": round(max(float(r["mkeys_per_sec"]) for r in sub), 2),
                "best_ms": round(min(float(r["solve_ms"]["median"] if isinstance(r["solve_ms"], dict) else r["solve_ms"]) for r in sub), 1),
            })

    return {
        "parity_rows": parity_rows,
        "cluster_table": cluster_table,
        "cluster_curves": cluster_curves,
    }


def build_sve2_and_edge(fb: dict) -> dict:
    sv = fb["_sve2_bitperm_validation"]
    sp = sv["gb10_x925_a725"]
    gr = sv["grace_neoverse_v2"]

    def d64_pext(h: str) -> float:
        jm = fb[h]["campaign_sweeps"]["jit_matrix"]
        return round(max(r["mkeys_per_sec"] for r in jm if "Downsized64" in r.get("dataset", "")), 2)

    sve2_rows = [
        {
            "platform": "spark — GB10 Cortex-X925 (3.90 GHz)",
            "isa": "ARMv9.2 FEAT_SVE_BitPerm (BEXT, PR #138)",
            "scalar_base_mkeys": round(float(sp["scalar_fallback"]["rawdog_batch_mkeys_s"]), 2),
            "rawdog_batch_mkeys": round(float(sp["sve2_bitperm"]["rawdog_batch_mkeys_s"]), 2),
            "prefetch_batch_mkeys": round(float(sp["sve2_bitperm"]["prefetch_batch_mkeys_s"]), 2),
            "single_key_mkeys": round(float(sp["sve2_bitperm"]["single_mkeys_s"]), 2),
            "aot_cpp_mkeys": round(float(sp["aot_cpp_sve2_bitperm"]["mkeys_s"]), 2),
            "peak_mkeys": round(float(sp["aot_cpp_sve2_bitperm"]["mkeys_s"]), 2),
            "speedup_x": round(float(sp["speedups"]["x925_rawdog_batch_x"]), 2),
            "color_key": "cyan",
        },
        {
            "platform": "viper — Core i9-14900K (Raptor Lake)",
            "isa": "x86-64 Hardware BMI2 PEXT",
            "scalar_base_mkeys": None,
            "rawdog_batch_mkeys": d64_pext("viper"),
            "prefetch_batch_mkeys": None,
            "single_key_mkeys": None,
            "aot_cpp_mkeys": None,
            "peak_mkeys": d64_pext("viper"),
            "speedup_x": None,
            "color_key": "emerald",
        },
        {
            "platform": "nv1 — Threadripper PRO 7975WX (Zen 4)",
            "isa": "x86-64 Hardware BMI2 PEXT",
            "scalar_base_mkeys": None,
            "rawdog_batch_mkeys": d64_pext("nv1"),
            "prefetch_batch_mkeys": None,
            "single_key_mkeys": None,
            "aot_cpp_mkeys": None,
            "peak_mkeys": d64_pext("nv1"),
            "speedup_x": None,
            "color_key": "sky",
        },
        {
            "platform": "b200-node — Xeon Platinum 8570 (EMR)",
            "isa": "x86-64 Hardware BMI2 PEXT",
            "scalar_base_mkeys": None,
            "rawdog_batch_mkeys": d64_pext("b200-node"),
            "prefetch_batch_mkeys": None,
            "single_key_mkeys": None,
            "aot_cpp_mkeys": None,
            "peak_mkeys": d64_pext("b200-node"),
            "speedup_x": None,
            "color_key": "amber",
        },
        {
            "platform": "bolt-wsl2 — 72C NVIDIA Grace (Neoverse-V2)",
            "isa": "ARMv9.0 FEAT_SVE_BitPerm (BEXT, PR #138)",
            "scalar_base_mkeys": round(float(gr["scalar_fallback"]["prefetch_batch_mkeys_s"]), 2),
            "rawdog_batch_mkeys": round(float(gr["sve2_bitperm"]["rawdog_batch_mkeys_s"]), 2),
            "prefetch_batch_mkeys": round(float(gr["sve2_bitperm"]["prefetch_batch_mkeys_s"]), 2),
            "single_key_mkeys": round(float(gr["sve2_bitperm"]["single_mkeys_s"]), 2),
            "aot_cpp_mkeys": round(float(gr["aot_cpp_sve2_bitperm"]["mkeys_s"]), 2),
            "peak_mkeys": round(float(gr["sve2_bitperm"]["prefetch_batch_mkeys_s"]), 2),
            "speedup_x": round(float(gr["speedups"]["prefetch_batch_x"]), 2),
            "color_key": "lime",
        },
        {
            "platform": "leopard — Xeon W-2275 (Cascade Lake-W)",
            "isa": "x86-64 Hardware BMI2 PEXT",
            "scalar_base_mkeys": None,
            "rawdog_batch_mkeys": d64_pext("leopard"),
            "prefetch_batch_mkeys": None,
            "single_key_mkeys": None,
            "aot_cpp_mkeys": None,
            "peak_mkeys": d64_pext("leopard"),
            "speedup_x": None,
            "color_key": "lavender",
        },
        {
            "platform": "spark — GB10 Cortex-A725 (2.81 GHz)",
            "isa": "ARMv9.2 FEAT_SVE_BitPerm (BEXT, PR #138)",
            "scalar_base_mkeys": round(float(sp["a725_scalar_fallback"]["prefetch_batch_mkeys_s"]), 2),
            "rawdog_batch_mkeys": round(float(sp["a725_sve2_bitperm"]["rawdog_batch_mkeys_s"]), 2),
            "prefetch_batch_mkeys": round(float(sp["a725_sve2_bitperm"]["prefetch_batch_mkeys_s"]), 2),
            "single_key_mkeys": round(float(sp["a725_sve2_bitperm"]["single_mkeys_s"]), 2),
            "aot_cpp_mkeys": None,
            "peak_mkeys": round(float(sp["a725_sve2_bitperm"]["prefetch_batch_mkeys_s"]), 2),
            "speedup_x": round(float(sp["speedups"]["a725_rawdog_batch_x"]), 2),
            "color_key": "gold",
        },
    ]

    def edge_vec(h: str, large_n: int) -> list[float]:
        hobj = fb[h]
        cl = hobj["campaign_sweeps"]["cliff_sweep"]
        nat = best_jit_mkeys(hobj, "Hologram31016_16bit", "native")
        rdv = best_jit_mkeys(hobj, "Hologram31016_16bit", "rawdog")
        llv = best_jit_mkeys(hobj, "Hologram31016_16bit", "llvm")
        rdb = best_jit_mkeys(hobj, "Hologram31016_16bit", "rawdog_batch")
        aot_cpp, _ = best_aot_31k(hobj)
        chm_r = next((r for r in cl if r["n"] == large_n and r["mode"] in ("Standard_And", "FastRange_Bipartite")), None)
        pil_r = next((r for r in cl if r["n"] == large_n and r["mode"] == "PilotMphf_8bit"), None)
        chm_m = 1000.0 / float(chm_r["lookup_prefetch_ns"]["median"]) if chm_r else 0.0
        pil_m = 1000.0 / float(pil_r["lookup_prefetch_ns"]["median"]) if pil_r else 0.0
        return [nat, rdv, llv, rdb, aot_cpp, chm_m, pil_m]

    pi_v = edge_vec("pi", 500000)
    or_v = edge_vec("orin", 1000000)
    tier_names = [
        ("Native C Vtbl (31K 16b)", "Generic compiled C dispatch"),
        ("RawDog NEON x16 (31K 16b)", "60–96 µs in-process JIT compile"),
        ("LLVM OrcJIT NEON x16 (31K 16b)", "12.2–18.9 ms LLVM pass compile"),
        ("RawDog Index32Batch (31K 16b)", "Loop-in-JIT zero-call-overhead batch"),
        ("AOT C++17 -O3 (31K 16b)", "Static constexpr header-only inline"),
        ("Large CHM Prefetch (500K Pi / 1M Orin)", "Spills edge L2/L3 cache into DRAM"),
        ("8-Bit PilotMphf (163 KiB Pi / 327 KiB Orin)", "100% L2/L3 cache-resident (~2.62 bpk)"),
    ]
    edge_rows = []
    for idx, (tname, tnote) in enumerate(tier_names):
        edge_rows.append({
            "tier": tname,
            "note": tnote,
            "pi_mkeys": round(pi_v[idx], 1),
            "pi_ns": round(1000.0 / pi_v[idx], 2) if pi_v[idx] > 0 else None,
            "orin_mkeys": round(or_v[idx], 1),
            "orin_ns": round(1000.0 / or_v[idx], 2) if or_v[idx] > 0 else None,
        })

    return {"sve2_rows": sve2_rows, "edge_rows": edge_rows}


def build_decision_guide_and_pr_ledger() -> tuple[list[dict], list[dict]]:
    decision_guide = [
        {
            "profile": "CPU: N <= 65,536, static AOT binary",
            "mode": "PerfectHashCreate --Bipartite --UseFastRange (_CppHeaderOnly.hpp / Rust #130)",
            "bpk": 33.6,
            "peak_gkeys_s": 1.70,
            "footprint_str": "33.6 bits/key (Assigned16 to 65,536; 0 cliff)",
            "perf_str": "Sub-15 ms solve; 0.59–0.99 ns/key (1.01–1.70 Gkeys/s) AOT; key-0 native",
            "domain": "CPU",
        },
        {
            "profile": "CPU: N <= 250,000, dynamic runtime key set",
            "mode": "PhOnlineJitCreateTable32Ex (BIPARTITE + FASTRANGE) + RawDog Index32Batch",
            "bpk": 42.0,
            "peak_gkeys_s": 1.67,
            "footprint_str": "33.6–67.2 bits/key",
            "perf_str": "14–96 µs JIT compile (79x–319x faster than LLVM); 0.60–1.20 ns/key (830–1,673 M/s)",
            "domain": "CPU",
        },
        {
            "profile": "CPU: 64-bit keys downsized to 32 bits (<= 32 active bits)",
            "mode": "PhOnlineJitCreateTable64Ex + RawDog Index64Batch / tbl::isa_sve2_bitperm (#138)",
            "bpk": 67.2,
            "peak_gkeys_s": 0.94,
            "footprint_str": "33.6–67.2 bits/key",
            "perf_str": "428–938 Mkeys/s on ARMv9 SVE2 BEXT (Grace/GB10) & 474–700 Mkeys/s on x86 BMI2 PEXT",
            "domain": "CPU",
        },
        {
            "profile": "GPU Solve: 250,000 <= N <= 10,000,000",
            "mode": "Pure-Device Chm02 CUDA (--Bipartite --UseFastRange, #133) + 2-Stage Prefetch",
            "bpk": 67.2,
            "peak_gkeys_s": 0.47,
            "footprint_str": "67.2 bits/key",
            "perf_str": "18.5–121.8 ms @ 1M (6.2x–13.7x vs CPU); 899 ms @ 10M on NVLink-C2C GB200",
            "domain": "GPU Solve",
        },
        {
            "profile": "CPU: N >= 1M -> 50M+ or 64-bit keys on ARMv8 / Edge / VMs",
            "mode": "Compact 8-Bit PilotMphf (COMPACT_PILOT + Prefetch, #112 / #129)",
            "bpk": 2.62,
            "peak_gkeys_s": 0.36,
            "footprint_str": "2.55–2.62 bits/key (327 KiB @ 1M, 3.13 MiB @ 10M; 41x–50x smaller)",
            "perf_str": "76.8–142 ms @ 10M (70–130 M/s, 6.25 s @ 50M); 2.77–4.40 ns/key (10.5 ns Orin 8GB)",
            "domain": "CPU",
        },
        {
            "profile": "GPU Runtime: Fits in 1-CTA smem (<= 23K CHM16 or <= 250K PilotMphf)",
            "mode": "index_smem_kernel (load_table_to_smem, persistent CTA wave, #135 / #136)",
            "bpk": 2.55,
            "peak_gkeys_s": 888.02,
            "footprint_str": "2.55 bpk PilotMphf (17.4 KiB @ 56K) or 33.6 bpk CHM16",
            "perf_str": "66–276 Gkeys/s global 64b I/O; 255–888 Gkeys/s fused in-register CTA __shared__",
            "domain": "GPU Runtime",
        },
        {
            "profile": "GPU Runtime: L2-resident (1–60 MiB) in multi-tenant streams",
            "mode": "index_from_key_global (__ldg) + --l2-persist auto --stream-io (#137, #139)",
            "bpk": 67.2,
            "peak_gkeys_s": 63.05,
            "footprint_str": "33.6–67.2 bits/key",
            "perf_str": "1.73x–2.65x L2 eviction protection (31–63 Gkeys/s); +12% to +30.8% 32B sector locality",
            "domain": "GPU Runtime",
        },
        {
            "profile": "GPU Runtime: Beyond-L2 (N >= 10M -> 24M+)",
            "mode": "8-Bit PilotMphf on CUDA (#136) or twophase-smem-coalesced (#139, order-preserving)",
            "bpk": 2.62,
            "peak_gkeys_s": 203.13,
            "footprint_str": "2.62 bpk (7.49 MiB @ 24M in L2!) or 67.2 bpk CHM32",
            "perf_str": "19.5–203.1 Gkeys/s (8.8x–14.9x faster) PilotMphf; 3.05x–4.15x Two-Phase CTA smem",
            "domain": "GPU Runtime",
        },
        {
            "profile": "Shipping Windows / Linux C binaries & PerfectHash.dll",
            "mode": "CMake PGO (scripts/build-pgo.py, #132: MSVC /LTCG /USEPROFILE, GCC -fprofile-use)",
            "bpk": 33.6,
            "peak_gkeys_s": 1.67,
            "footprint_str": "Zero binary table overhead",
            "perf_str": "1.39x–1.70x faster MSVC Bipartite/FastRange solve; 1.21x–1.82x faster GCC CRuntime",
            "domain": "Toolchain",
        },
    ]

    pr_ledger = [
        {
            "pr": "PR #129 (c84e518)",
            "area": "Multi-Core PilotMphf & Win11 Processor Groups",
            "peak_x": 2.14,
            "headline": "2.14x Win11 >64C fix + 130.2 Mkeys/s @ 10M (144C Grace)",
            "finding": "PilotMphf.c queried single-group GetSystemInfo() (8 cores in Group 1 on 72C bolt) and capped workers at 32",
            "outcome": "Uses GetActiveProcessorCount(ALL_PROCESSOR_GROUPS), round-robins processor groups, and caps c=0 at 64 (96.9%–99.0% of peak on 144C–224T nodes)",
        },
        {
            "pr": "PR #130 (2761666)",
            "area": "Rust #[inline] & Order-Preserving PilotMphf",
            "peak_x": 1.85,
            "headline": "0.97 ns/key (1,031 Mkeys/s) AOT Rust + --PilotOrderPreserving",
            "finding": "Generated Rust pub fn index() lacked cross-crate #[inline] and PilotMphf lacked order preservation",
            "outcome": "Sub-nanosecond AOT Rust lookups (1,031 Mkeys/s on b200-node, 1,124 Mkeys/s on bolt) plus --PilotOrderPreserving",
        },
        {
            "pr": "PR #131 (a10f2ef)",
            "area": "16-Bit Preset Seeds & SOTA CLI Flags",
            "peak_x": 1.90,
            "headline": "1.90x compact Assigned16 preset & SOTA CLI flags",
            "finding": "--preset=hologramworld-msr hardcoded 32-bit seeds when --allow-assigned16 was requested",
            "outcome": "Deferred 16-bit vs 32-bit preset seed selection and standardized 2026 SOTA CLI flags",
        },
        {
            "pr": "PR #132 (5df42b0)",
            "area": "Cross-Platform CMake PGO Automation",
            "peak_x": 1.82,
            "headline": "1.70x MSVC FastRange solve & 1.82x GCC CRuntime lookup",
            "finding": "Manual per-platform PGO setup and /NODEFAULTLIB pgort.lib atexit shim",
            "outcome": "Added PERFECTHASH_ENABLE_PGO_GENERATE/USE and scripts/build-pgo.py across MSVC, GCC, and Clang",
        },
        {
            "pr": "PR #133 (f712a91)",
            "area": "Pure-Device CUDA Chm02 + Bipartite FastRange",
            "peak_x": 72.5,
            "headline": "72.5x faster CuAssign (1.48 ms) & 899 ms 10M solve on GB200",
            "finding": "CU_MEM_ATTACH_HOST kept Chm02 scratch arrays in Grace LPDDR5X (107.25 ms CuAssign) and capped And at 2.5M keys",
            "outcome": "Pure-device Cu->MemAlloc + device frontier peeling + Bipartite FastRange + GPU auto-resize solved 10M keys in 899.0 ms",
        },
        {
            "pr": "PR #134 (95b56ac)",
            "area": "Pure-C RawDog JIT on GCC-Only ARM64",
            "peak_x": 204.0,
            "headline": "32–96 µs RawDog JIT on GCC-only ARM64 (204x vs LLVM)",
            "finding": "Pure-C ChmOnline01RawDogEmit.c was gated behind clang + llvm-objcopy blob regeneration on Linux ARM64",
            "outcome": "Decoupled pure-C RawDog emitter discovery on GCC-only ARM64 hosts (spark, fuse, orin, pi, gb200-node)",
        },
        {
            "pr": "PR #135 (db9c9af)",
            "area": "CUDA Bit-Run Downsize, Hoisted MLP & CTA smem",
            "peak_x": 122.8,
            "headline": "888 Gkeys/s CTA smem, +36.3% BitRun 64b, 122.8x vs __constant__",
            "finding": "32-iteration while(bitmap) GPU downsize loop, thread-strided uncoalesced loads, and __constant__ replay trap",
            "outcome": "Compile-time bit-run & 6-stage parallel-prefix downsizing, warp-striped MLP=8, __ldg, and guarded CTA __shared__ helpers",
        },
        {
            "pr": "PR #136 (2258190)",
            "area": "CUDA / NVRTC Full-64b 8-Bit PilotMphf",
            "peak_x": 14.9,
            "headline": "203.1 Gkeys/s @ 24M keys (7.49 MiB in L2, up to 14.9x)",
            "finding": "Medium (230 KiB > 1-CTA smem) and large (208 MiB > L2) CHM tables spilled on-chip GPU SRAM/L2",
            "outcome": "Self-contained CUDA/NVRTC 32b & full-64b PilotMphf fits 56K in 17.4 KiB 1-CTA smem and 24M in 7.49 MiB L2",
        },
        {
            "pr": "PR #137 (4322f4c)",
            "area": "24 GPU 32B-Sector & 128B-Line FindBestGraph Predicates",
            "peak_x": 1.31,
            "headline": "+30.8% GB300 & +12.0% RTX PRO 6000 hot-subset throughput",
            "finding": "FindBestGraph ranked tables by 64-byte CPU cache lines instead of NVIDIA's 32-byte memory sector granularity",
            "outcome": "Added 24 GPU-aware --BestCoverageType predicates (MaxAssignedPerGpuSectorScore, MinEmptyGpuSectorCount, KeysSubset)",
        },
        {
            "pr": "PR #138 (5b8a80a)",
            "area": "ARMv9 FEAT_SVE_BitPerm (BEXT) 64-Bit Downsizing",
            "peak_x": 21.6,
            "headline": "21.60x Cortex-X925 (938.2 M/s) & 17.91x Grace (428.3 M/s)",
            "finding": "23x–60x ARM64 software 64-bit downsizing gap vs x86-64 hardware BMI2 PEXT",
            "outcome": "Runtime AT_HWCAP2 + 128-bit SVE2 BEXT across RawDog ARM64 JIT, Downsize64.h, and ODR-safe _CppHeaderOnly.hpp",
        },
        {
            "pr": "PR #139 (60af418)",
            "area": "NVRTC Two-Phase CTA smem & Guarded L2 Persistence",
            "peak_x": 4.15,
            "headline": "4.15x 24M Two-Phase CTA smem & 2.65x guarded L2 persistence",
            "finding": "Multi-tenant L2 eviction flushes and DRAM-bound 208 MiB order-preserving CHM01 lookups",
            "outcome": "Added persistent-wave smem, twophase-smem-coalesced gather, and guarded --l2-persist auto + .cs streaming I/O",
        },
    ]
    return decision_guide, pr_ledger


def main() -> None:
    fb = json.loads((DATA_DIR / "fleet_benchmark_results.json").read_text(encoding="utf-8"))
    gpu_rt = json.loads((DATA_DIR / "gpu_runtime_benchmark_results.json").read_text(encoding="utf-8"))

    fleet_14, lookup_14, pareto_pts = build_lookup_and_fleet(fb)
    memory_cliff = build_memory_cliff(fb)
    cpu_sota_simd = build_cpu_sota_and_simd(fb)
    bip_order = build_bipartite_order(fb)
    pilot_scaling = build_pilot_scaling(fb)
    pgo_rows = build_pgo_rows(fb)
    chm02_all = build_chm02_sec5_and_wave2(fb)
    twins_stream = build_twins_and_streaming(fb)
    gb10_hetero = build_gb10_hetero(fb)
    sve2_edge = build_sve2_and_edge(fb)
    decision_guide, pr_ledger = build_decision_guide_and_pr_ledger()

    payload = {
        "fleet_14": fleet_14,
        "memory_cliff": memory_cliff,
        "cpu_sota_simd": cpu_sota_simd,
        "bipartite_order": bip_order,
        "pilot_scaling": pilot_scaling,
        "pgo_rows": pgo_rows,
        "chm02": chm02_all,
        "lookup_14": lookup_14,
        "pareto_points": pareto_pts,
        "twins_stream": twins_stream,
        "gb10_hetero": gb10_hetero,
        "gpu_runtime": gpu_rt,
        "sve2_edge": sve2_edge,
        "decision_guide": decision_guide,
        "pr_ledger": pr_ledger,
    }

    out_path = DATA_DIR / "bokeh_dashboard.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KiB)")
    for k, v in payload.items():
        if isinstance(v, list):
            print(f"  {k}: {len(v)} rows")
        elif isinstance(v, dict):
            print(f"  {k}: " + ", ".join(f"{sk}={len(sv) if isinstance(sv, list) else 'obj'}" for sk, sv in v.items()))


if __name__ == "__main__":
    main()
