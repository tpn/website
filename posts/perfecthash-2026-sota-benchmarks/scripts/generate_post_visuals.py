#!/usr/bin/env python3
"""Generate publication-grade Dark & Light theme-adaptive SVG visualizations,
hero social preview PNG, and synthesized JSON summary tables for the
PerfectHash 2025-2026 SOTA multi-host benchmark post in tpn-website.
"""

import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch
import numpy as np

SCRATCH = Path("/home/trentn/.gemini/antigravity/brain/dc2ba713-345a-41bc-870a-3116187a92ce/scratch")
RESULTS_DIR = SCRATCH / "results"
FONTS_DIR = Path("/home/trentn/src/tpn-website/static/fonts")
POST_DIR = Path("/home/trentn/src/tpn-website/posts/perfecthash-2026-sota-benchmarks")
FIG_DIR = POST_DIR / "figures"
DATA_DIR = POST_DIR / "data"

ALL_HOSTS = ["nv1", "nv4", "bolt", "bolt-wsl2", "spark", "fuse", "n1x", "air", "dgx"]
# Use spark as the GB10 Linux representative in general fleet charts (fuse is vetted directly in Fig 9 & tables)
HOST_ORDER = ["nv1", "nv4", "bolt", "bolt-wsl2", "spark", "n1x", "air", "dgx"]

HOST_META = {
    "nv1": {
        "short": "nv1 (Zen 4 Linux)",
        "cpu": "TR PRO 7975WX (32C/64T Zen 4)",
        "arch": "x86-64 AVX-512",
        "os": "Ubuntu 24.04 (GCC 13.3)",
        "gpu": "RTX 5080 (16 GB)",
        "color_key": "sky",
    },
    "nv4": {
        "short": "nv4 (Zen 4 Win11)",
        "cpu": "TR PRO 7975WX (32C/64T Zen 4)",
        "arch": "x86-64 AVX-512",
        "os": "Windows 11 (MSVC 19.44)",
        "gpu": "RTX 5070 (12 GB)",
        "color_key": "amber",
    },
    "bolt": {
        "short": "bolt (Grace Win11)",
        "cpu": "NVIDIA Grace A02P (72C V2)",
        "arch": "ARM64 NEON/SVE2",
        "os": "Windows 11 (MSVC 19.52)",
        "gpu": "RTX PRO 6000 + GB300",
        "color_key": "lime",
    },
    "bolt-wsl2": {
        "short": "bolt-wsl2 (Grace Linux)",
        "cpu": "NVIDIA Grace A02P (72C V2)",
        "arch": "ARM64 NEON/SVE2",
        "os": "WSL2 Ubuntu 24.04 (GCC 13.3)",
        "gpu": "RTX PRO 6000 + GB300",
        "color_key": "teal",
    },
    "spark": {
        "short": "spark (GB10 Linux)",
        "cpu": "NVIDIA GB10 (10x X925 + 10x A725)",
        "arch": "ARM64 NEON/SVE2",
        "os": "Ubuntu 24.04 (GCC 13.3)",
        "gpu": "NVIDIA GB10 (128 GB, SM 12.1)",
        "color_key": "cyan",
    },
    "fuse": {
        "short": "fuse (GB10 Linux Twin)",
        "cpu": "NVIDIA GB10 (10x X925 + 10x A725)",
        "arch": "ARM64 NEON/SVE2",
        "os": "Ubuntu 24.04 (GCC 13.3)",
        "gpu": "NVIDIA GB10 (128 GB, SM 12.1)",
        "color_key": "coral",
    },
    "n1x": {
        "short": "n1x (Spark Win11)",
        "cpu": "NVIDIA Spark N1X (10x X925 + 10x A725)",
        "arch": "ARM64 NEON/SVE2",
        "os": "Windows 11 (MSVC 19.52)",
        "gpu": "RTX Spark N1X (64 GB, SM 12.1)",
        "color_key": "lavender",
    },
    "air": {
        "short": "air (M1 macOS)",
        "cpu": "Apple M1 (4P+4E ARM64)",
        "arch": "ARM64 NEON",
        "os": "macOS 15.7 (Apple Clang 17)",
        "gpu": "None (CPU-only)",
        "color_key": "rose",
    },
    "dgx": {
        "short": "dgx (Broadwell Linux)",
        "cpu": "Xeon E5-2698 v4 (20C/40T)",
        "arch": "x86-64 AVX2",
        "os": "Ubuntu 24.10 (GCC 14.2)",
        "gpu": "4x Tesla V100-32GB",
        "color_key": "gold",
    },
}

PALETTES = {
    "dark": {
        "fig_bg": "#181818",
        "ax_bg": "#1f2227",
        "card_bg": "#23272e",
        "grid": "#333842",
        "spine": "#454c59",
        "text": "#f8f8f2",
        "subtext": "#b0b8c4",
        "muted": "#7c8594",
        "sky": "#66d9ef",
        "cyan": "#38bdf8",
        "coral": "#fb7185",
        "lime": "#a6e22e",
        "amber": "#fd971f",
        "rose": "#f92672",
        "lavender": "#ae81ff",
        "gold": "#e6db74",
        "teal": "#20c997",
        "annot_bg": "#2b303a",
    },
    "light": {
        "fig_bg": "#ffffff",
        "ax_bg": "#f7f9fc",
        "card_bg": "#f1f4f9",
        "grid": "#dde2ea",
        "spine": "#adb5bd",
        "text": "#181c20",
        "subtext": "#495057",
        "muted": "#6c757d",
        "sky": "#0077b6",
        "cyan": "#0284c7",
        "coral": "#e11d48",
        "lime": "#2b8a3e",
        "amber": "#d9480f",
        "rose": "#c92a2a",
        "lavender": "#6741d9",
        "gold": "#b07d00",
        "teal": "#087f5b",
        "annot_bg": "#eef2f7",
    },
}


def register_fonts() -> str:
    loaded_names = set()
    if FONTS_DIR.exists():
        for ttf in sorted(FONTS_DIR.glob("*.ttf")):
            if "NVIDIASans" in ttf.name or "ComicMono" in ttf.name:
                try:
                    font_manager.fontManager.addfont(str(ttf))
                    prop = font_manager.FontProperties(fname=str(ttf))
                    loaded_names.add(prop.get_name())
                except Exception:
                    pass
    for candidate in ("NVIDIA Sans", "DejaVu Sans"):
        if candidate in loaded_names:
            return candidate
    return "DejaVu Sans"


PRIMARY_FONT = register_fonts()


def apply_theme(theme: str):
    p = PALETTES[theme]
    plt.rcParams.update({
        "figure.facecolor": p["fig_bg"],
        "axes.facecolor": p["ax_bg"],
        "savefig.facecolor": p["fig_bg"],
        "axes.edgecolor": p["spine"],
        "axes.labelcolor": p["text"],
        "axes.titlecolor": p["text"],
        "xtick.color": p["subtext"],
        "ytick.color": p["subtext"],
        "text.color": p["text"],
        "grid.color": p["grid"],
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
        "grid.alpha": 0.75,
        "font.family": "sans-serif",
        "font.sans-serif": [PRIMARY_FONT, "DejaVu Sans", "Arial"],
        "font.size": 10.0,
        "axes.titlesize": 12.0,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "legend.facecolor": p["card_bg"],
        "legend.edgecolor": p["spine"],
        "legend.fontsize": 9.0,
        "svg.fonttype": "path",
    })
    return p


def load_json_safe(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_all_results():
    data = {}
    for h in ALL_HOSTS:
        hdir = RESULTS_DIR / h
        if not hdir.exists():
            continue
        entry = {
            "pgo": load_json_safe(hdir / "pgo_vs_release.json"),
            "sota": load_json_safe(hdir / "sota_delta_and_simd.json"),
            "cuda": load_json_safe(hdir / "cuda_chm02_and_crossover.json"),
            "gbench": load_json_safe(hdir / "gbench.json"),
            "sweeps": load_json_safe(hdir / "campaign_sweeps.json"),
            "aot": load_json_safe(hdir / "aot_and_isolated.json"),
            "hetero": load_json_safe(hdir / "hetero_cores_x925_vs_a725.json"),
        }
        if any(v is not None for v in entry.values()):
            data[h] = entry
    return data


def style_axes(ax, p):
    ax.grid(True, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(p["spine"])
    ax.spines["bottom"].set_color(p["spine"])


def save_svg_pair(builder_fn, stem: str):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    prev_dir = SCRATCH / "preview_pngs"
    want_prev = "--preview-png" in sys.argv
    if want_prev:
        prev_dir.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        p = apply_theme(theme)
        fig = builder_fn(theme, p)
        out = FIG_DIR / f"{stem}-{theme}.svg"
        fig.savefig(out, format="svg", bbox_inches="tight", pad_inches=0.18)
        if want_prev:
            fig.savefig(prev_dir / f"{stem}-{theme}.png", format="png", dpi=125, bbox_inches="tight", pad_inches=0.18)
        plt.close(fig)
        print(f"  [svg] Wrote {out.name} ({out.stat().st_size // 1024} KiB)")


# ---------------------------------------------------------------------------
# Figure 1: Eliminating the 4x Memory Cliff & Cache-Residency Bands
# ---------------------------------------------------------------------------
def build_fig01_memory_cliff(data: dict):
    ref_host = "nv1" if (data.get("nv1", {}).get("sweeps")) else next(
        (h for h in HOST_ORDER if data.get(h, {}).get("sweeps")), None
    )
    if not ref_host:
        return
    cliff = data[ref_host]["sweeps"]["cliff_sweep"]

    # Filter to N <= 2,500,000 for bits/key (plus 10M PilotMphf; note 10M CHM uses 3/11 pre-resizes)
    # Better yet: show exact bits/key across N = 1,000 .. 1,000,000 + theoretical/actual un-resized 10M PilotMphf
    # and in bottom panel show actual table bytes across 1,000 .. 10,000,000!
    modes_cfg = [
        ("Standard_And", "Standard CHM (Power-of-Two And)", "rose", "o-", 2.3),
        ("FastRange_Bipartite", "Bipartite Lemire FastRange (~2.10n)", "sky", "s-", 2.5),
        ("PilotMphf_8bit", "Compact Sharded 8-bit PilotMphf (~2.6 bits/key)", "lime", "^-", 2.6),
    ]

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.2, 8.2), gridspec_kw={"height_ratios": [1.15, 1.0]})
        fig.subplots_adjust(hspace=0.34)

        for mkey, mlabel, ckey, marker_ls, lw in modes_cfg:
            rows = sorted(
                [r for r in cliff if r["mode"] == mkey and (r["n"] <= 1000000 or mkey == "PilotMphf_8bit")],
                key=lambda x: x["n"],
            )
            if not rows:
                continue
            xs = [r["n"] for r in rows]
            ys = [r["bits_per_key"] for r in rows]
            ax1.plot(xs, ys, marker_ls, color=p[ckey], linewidth=lw, markersize=6.2, label=mlabel, zorder=4)

        ax1.set_xscale("log")
        ax1.set_ylim(0, 160)
        ax1.set_ylabel("Memory Footprint (bits / key)")
        ax1.set_title("Eliminating the 4x Power-of-Two Memory Cliff: bits/key Across Scale & Cliff Boundaries")
        style_axes(ax1, p)

        # Callout N = 32,769 (128.0 vs 33.61 vs 2.55 bits/key) and N = 65,537 without touching legend
        for b_n, xy_pt, txt_off, label_txt in [
            (32769, (32769, 128.0), (1450, 74), "N = 32,769 (+1 key past 2^15):\nCHM jumps to 128.0 bits/key\nFastRange stays 33.6 bits/key (3.81x smaller)\nPilotMphf: 2.55 bits/key (50.3x smaller)"),
            (65537, (65537, 128.0), (165000, 108), "N = 65,537 (+1 key past 2^16):\nAssigned16 -> Assigned32 boundary\nFastRange: 67.2 vs CHM: 128.0 bits/key"),
        ]:
            ax1.axvline(b_n, color=p["muted"], linestyle=":", linewidth=1.1, zorder=2)
            ax1.annotate(
                label_txt,
                xy=xy_pt,
                xytext=txt_off,
                fontsize=8.3,
                color=p["text"],
                bbox=dict(boxstyle="round,pad=0.35", facecolor=p["annot_bg"], edgecolor=p["spine"], alpha=0.95),
                arrowprops=dict(arrowstyle="->", color=p["subtext"], lw=1.1),
                zorder=6,
            )
        ax1.legend(loc="upper left", framealpha=0.95)

        # Bottom panel: Total Table Size (Bytes) vs Hardware Cache Tiers
        cache_bands = [
            (64 * 1024, "L1d Cache (64-128 KiB/core)", "gold"),
            (1024 * 1024, "L2 Cache (1 MiB/core Zen 4 & Grace)", "amber"),
            (32 * 1024 * 1024, "L3 / SLC (24-32 MiB Spark/M1)", "lavender"),
            (128 * 1024 * 1024, "Workstation L3 (114-128 MiB Grace/Zen 4)", "teal"),
        ]
        for cbytes, clabel, ccol in cache_bands:
            ax2.axhline(cbytes / (1024 * 1024), color=p[ccol], linestyle="--", linewidth=1.0, alpha=0.75, zorder=2)
            ax2.text(1050, (cbytes / (1024 * 1024)) * 1.16, clabel, fontsize=8.0, color=p[ccol], fontweight="bold")

        for mkey, mlabel, ckey, marker_ls, lw in modes_cfg:
            rows = sorted([r for r in cliff if r["mode"] == mkey and r["n"] <= 2500000] +
                          ([r for r in cliff if r["mode"] == mkey and r["n"] == 10000000] if mkey == "PilotMphf_8bit" else []),
                          key=lambda x: x["n"])
            if not rows:
                continue
            xs = [r["n"] for r in rows]
            ys_mib = [r["table_bytes"] / (1024.0 * 1024.0) for r in rows]
            # Add steady-state ~2.10n * 4B projection at 10M for un-resized FastRange / 64M for And
            if mkey == "Standard_And":
                xs.append(10000000)
                ys_mib.append((33554432 * 4) / (1024.0 * 1024.0))  # 2^25 * 4B = 128 MiB minimum
            elif mkey == "FastRange_Bipartite":
                xs.append(10000000)
                ys_mib.append((21000000 * 4) / (1024.0 * 1024.0))  # 2.10n * 4B = 80.1 MiB
            ax2.plot(xs, ys_mib, marker_ls, color=p[ckey], linewidth=lw, markersize=6.0, label=mlabel, zorder=4)

        ax2.set_xscale("log")
        ax2.set_yscale("log")
        ax2.set_xlabel("Number of Keys (N)")
        ax2.set_ylabel("Table Data Size (MiB, log scale)")
        ax2.set_title("Total Table Footprint vs. Fleet CPU Cache Hierarchy (10M PilotMphf = 3.13 MiB, 100% L3-Resident)")
        ax2.yaxis.set_major_formatter(ticker.FuncFormatter(lambda y, _: f"{y:g} MiB" if y >= 1 else f"{y*1024:g} KiB"))
        style_axes(ax2, p)
        return fig

    save_svg_pair(_draw, "fig-01-memory-cliff")


# ---------------------------------------------------------------------------
# Figure 2: CPU Solver Overhaul (1ed2404 vs eabf487) & Full SIMD HashKeys
# ---------------------------------------------------------------------------
def build_fig02_cpu_sota_delta(data: dict):
    sota_hosts = [h for h in HOST_ORDER if data.get(h, {}).get("sota")]
    if not sota_hosts:
        return

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.5))
        fig.subplots_adjust(wspace=0.28)

        # Left Panel: Median GraphImpl3 Solve Speedup (eabf487 vs 1ed2404) by Host
        # Group into Single-Thread (c=1) vs All-Core Multi-Thread (c=0)
        st_meds, mt_meds, labels = [], [], []
        for h in sota_hosts:
            rows = data[h]["sota"]["solver_delta"]
            st_vals = [r["speedup_eabf487_vs_1ed2404"] for r in rows if r["concurrency"] == 1 and r["speedup_eabf487_vs_1ed2404"] > 0]
            mt_vals = [r["speedup_eabf487_vs_1ed2404"] for r in rows if r["concurrency"] == 0 and r["speedup_eabf487_vs_1ed2404"] > 0]
            labels.append(HOST_META[h]["short"])
            st_meds.append(float(np.median(st_vals)) if st_vals else 1.0)
            mt_meds.append(float(np.median(mt_vals)) if mt_vals else 1.0)

        y_pos = np.arange(len(sota_hosts))
        bar_h = 0.36
        b1 = ax1.barh(y_pos - bar_h / 2, st_meds, height=bar_h, color=p["sky"], label="1-Thread Chm01 Solve")
        b2 = ax1.barh(y_pos + bar_h / 2, mt_meds, height=bar_h, color=p["lime"], label="All-Core MT Chm01 Solve")
        ax1.axvline(1.0, color=p["rose"], linestyle="--", linewidth=1.2, label="1ed2404 Baseline (1.0x)")
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(labels)
        ax1.set_ylim(-0.55, len(sota_hosts) + 0.65)
        ax1.invert_yaxis()
        ax1.set_xlabel("Solve Speedup (eabf487 / 1ed2404, higher is faster)")
        ax1.set_title("GraphImpl3 Solver Overhaul Speedup", fontsize=11.2)
        max_x1 = max(max(st_meds, default=1.5), max(mt_meds, default=1.5))
        ax1.set_xlim(0, max_x1 * 1.74)
        for bars in (b1, b2):
            for bar in bars:
                w = bar.get_width()
                ax1.text(w + 0.03, bar.get_y() + bar.get_height() / 2, f"{w:.2f}x",
                         va="center", ha="left", fontsize=8.4, fontweight="bold", color=p["text"])
        style_axes(ax1, p)
        ax1.legend(loc="lower right", fontsize=8.1)

        # Right Panel: SIMD HashKeys Speedup across All 6 Curated Good Hashes (Uniform100K_32bit)
        good_hashes = ["MultiplyShiftR", "MultiplyShiftRX", "Mulshrolate1RX", "Mulshrolate2RX", "Mulshrolate3RX", "Mulshrolate4RX"]
        short_h = ["MSR", "MSRX", "MS1RX", "MS2RX", "MS3RX", "MS4RX"]
        rep_hosts = [h for h in ["nv1", "nv4", "bolt", "spark", "dgx", "air"] if h in sota_hosts][:6]
        x = np.arange(len(good_hashes))
        width = 0.82 / max(1, len(rep_hosts))
        max_v2 = 2.0
        for idx, h in enumerate(rep_hosts):
            simd_rows = {
                r["hash"]: r for r in data[h]["sota"]["simd_hashkeys"]
                if r["dataset"] == "Uniform100K_32bit"
            }
            vals = [simd_rows.get(hf, {}).get("paired_hash_speedup", {}).get("median", 1.0) for hf in good_hashes]
            max_v2 = max(max_v2, max(vals, default=1.0))
            isa_tag = next((r["active_simd"] for r in simd_rows.values() if r.get("active_simd") != "none"), "SIMD")
            offset = (idx - (len(rep_hosts) - 1) / 2.0) * width
            ax2.bar(x + offset, vals, width=width * 0.92, color=p[HOST_META[h]["color_key"]],
                    label=f"{h} ({isa_tag})")

        ax2.axhline(1.0, color=p["rose"], linestyle="--", linewidth=1.1)
        ax2.set_xticks(x)
        ax2.set_xticklabels(short_h)
        ax2.set_ylim(0, max_v2 * 1.25)
        ax2.set_ylabel("HashKeys SIMD Speedup over Scalar (x)")
        ax2.set_title("Vectorized HashKeys Speedup (100K Keys)", fontsize=11.2)
        style_axes(ax2, p)
        ax2.legend(loc="upper center", ncol=2, fontsize=8.0)
        return fig

    save_svg_pair(_draw, "fig-02-cpu-sota-delta")


# ---------------------------------------------------------------------------
# Figure 3: Bipartite Attempt-Count Distributions, Key-0 Solvability & PreserveKeyOrder
# ---------------------------------------------------------------------------
def build_fig03_bipartite_and_order(data: dict):
    ref_host = "nv1" if (data.get("nv1", {}).get("sweeps")) else next(
        (h for h in HOST_ORDER if data.get(h, {}).get("sweeps")), None
    )
    if not ref_host:
        return
    sweeps = data[ref_host]["sweeps"]
    att_rows = sweeps.get("attempt_distributions", [])
    cliff_rows = sweeps.get("cliff_sweep", [])

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.4))
        fig.subplots_adjust(wspace=0.30)

        # Left Panel: Uniform32_32768 vs Uniform32_WithKey0_32768 Median Attempts across 6 Hashes
        good_hashes = ["MultiplyShiftR", "MultiplyShiftRX", "Mulshrolate1RX", "Mulshrolate2RX", "Mulshrolate3RX", "Mulshrolate4RX"]
        short_h = ["MSR", "MSRX", "MS1RX", "MS2RX", "MS3RX", "MS4RX"]
        x = np.arange(len(good_hashes))
        w = 0.25

        for m_idx, (mname, mlabel, ckey) in enumerate([
            ("Standard_And", "Standard CHM (And) — Fails 0% on Key 0!", "rose"),
            ("Bipartite_And", "Bipartite CHM (And) — 100% Key-0 Solvable", "amber"),
            ("Bipartite_FastRange", "Bipartite + FastRange (~2.10n) — 100% Key-0", "lime"),
        ]):
            meds, p90s = [], []
            for hf in good_hashes:
                match = next((r for r in att_rows if r["dataset"] == "Uniform32_32768" and r["hash"] == hf and r["mode"] == mname), None)
                med = match["attempts"]["median"] if match and match["solved"] > 0 else 0.0
                p90 = match["attempts"]["p90"] if match and match["solved"] > 0 else med
                meds.append(med)
                p90s.append(max(0.0, p90 - med))
            off = (m_idx - 1) * w
            ax1.bar(x + off, meds, width=w * 0.92, color=p[ckey], label=mlabel, zorder=3)
            ax1.errorbar(x + off, meds, yerr=[np.zeros(len(meds)), p90s], fmt="none", ecolor=p["subtext"], elinewidth=1.0, capsize=2.5, zorder=4)

        ax1.set_xticks(x)
        ax1.set_xticklabels(short_h)
        ax1.set_yscale("log")
        ax1.set_ylim(1.2, 1200.0)
        ax1.set_ylabel("Seed Attempts to Acyclic Graph (median + p90 whisker, log)")
        ax1.set_title("Seed Attempts at N = 32,768 & Key-0 Solvability", fontsize=11.0)
        ax1.annotate(
            "With literal key 0 inserted:\nStandard CHM: 0 / 180 solved (v1 == v2 == 0 self-loop)\nBipartite & FastRange: 100% solved across all 6 hashes!",
            xy=(2.2, 2.0),
            xytext=(0.75, 165.0),
            fontsize=8.2,
            color=p["text"],
            bbox=dict(boxstyle="round,pad=0.35", facecolor=p["annot_bg"], edgecolor=p["spine"], alpha=0.95),
        )
        style_axes(ax1, p)
        ax1.legend(loc="upper right", fontsize=8.0)

        # Right Panel: PreserveKeyOrder ON vs OFF Solve Time & Batch Lookup Latency (1K -> 1M)
        cmp_sizes = [1000, 31016, 32769, 65536, 100000, 1000000]
        fr_sorted = [next((r for r in cliff_rows if r["n"] == n and r["mode"] == "FastRange_Bipartite"), None) for n in cmp_sizes]
        fr_pres = [next((r for r in cliff_rows if r["n"] == n and r["mode"] == "FastRange_PreserveOrder"), None) for n in cmp_sizes]
        valid_idx = [i for i in range(len(cmp_sizes)) if fr_sorted[i] and fr_pres[i]]
        if valid_idx:
            vx = np.arange(len(valid_idx))
            xlabels = [f"{cmp_sizes[i]:,}" for i in valid_idx]
            s_off = [fr_sorted[i]["solve_ms"]["median"] for i in valid_idx]
            s_on = [fr_pres[i]["solve_ms"]["median"] for i in valid_idx]
            ax2.bar(vx - 0.18, s_off, width=0.34, color=p["sky"], label="FastRange (Sorted / Order-Free)")
            ax2.bar(vx + 0.18, s_on, width=0.34, color=p["lavender"], label="FastRange (PreserveKeyOrder=ON, Unsorted Input)")
            ax2.set_xticks(vx)
            ax2.set_xticklabels(xlabels, rotation=22, ha="right")
            ax2.set_yscale("log")
            ax2.set_ylim(3.0, max(s_on) * 3.0)
            ax2.set_ylabel(f"Construction Time on {ref_host} (ms, log scale)")
            ax2.set_xlabel("Number of Keys (N)")
            ax2.set_title("Order-Preserving vs. Order-Free Construction", fontsize=11.0)
            ax2.annotate(
                "Identical table footprint (33.6 / 67.2 bits/key)\nand identical RawDog lookup speed:\nAssigned[v1] + Assigned[v2] maps k_i -> i directly!",
                xy=(len(valid_idx) - 2, s_on[-2] if len(s_on) >= 2 else s_on[-1]),
                xytext=(0.05, max(s_on) * 0.35),
                fontsize=8.2,
                color=p["text"],
                bbox=dict(boxstyle="round,pad=0.35", facecolor=p["annot_bg"], edgecolor=p["spine"], alpha=0.95),
            )
        style_axes(ax2, p)
        ax2.legend(loc="upper left", fontsize=8.1)
        return fig

    save_svg_pair(_draw, "fig-03-bipartite-attempts-order")


# ---------------------------------------------------------------------------
# Figure 4: Multi-Core PilotMphf Shard Scaling (1M vs 10M Keys + Processor Groups)
# ---------------------------------------------------------------------------
def build_fig04_pilot_scaling(data: dict):
    hosts_with_pilot = [h for h in HOST_ORDER if (data.get(h, {}).get("sweeps") or {}).get("pilot_scaling")]
    if not hosts_with_pilot:
        return

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.7))
        fig.subplots_adjust(wspace=0.28, top=0.82)

        legend_handles = {}
        for ax, target_n, title_str in [
            (ax1, 1000000, "1,000,000 Keys (4 Shards -> 4-Thread Knee)"),
            (ax2, 10000000, "10,000,000 Keys (39 Shards -> up to 78 Mkeys/s)"),
        ]:
            for h in hosts_with_pilot:
                rows = [
                    r for r in data[h]["sweeps"]["pilot_scaling"]
                    if r["n"] == target_n and r["threads"] > 0
                ]
                rows.sort(key=lambda r: r["threads"])
                if not rows:
                    continue
                xs = [r["threads"] for r in rows]
                ys = [r["mkeys_per_sec"] for r in rows]
                col = p[HOST_META[h]["color_key"]]
                (ln,) = ax.plot(xs, ys, "o-", color=col, linewidth=2.2, markersize=5.8, label=HOST_META[h]["short"])
                if h not in legend_handles:
                    legend_handles[h] = ln

                # Plot auto-concurrency (threads == 0) star if bolt shows Windows Processor Group cap!
                auto_r = next((r for r in data[h]["sweeps"]["pilot_scaling"] if r["n"] == target_n and r["threads"] == 0), None)
                if h == "bolt" and auto_r and target_n == 10000000:
                    ax.scatter([72], [auto_r["mkeys_per_sec"]], marker="X", s=95, color=p["rose"], zorder=6)
                    ax.annotate(
                        f"bolt threads=0 (Group 1 = 8 cores):\n{auto_r['mkeys_per_sec']:.1f} Mkeys/s ({auto_r['solve_ms']['median']:.0f} ms) vs 69.2 Mkeys/s explicit!",
                        xy=(72, auto_r["mkeys_per_sec"]),
                        xytext=(10.5, -5.0),
                        fontsize=7.9,
                        color=p["text"],
                        bbox=dict(boxstyle="round,pad=0.32", facecolor=p["annot_bg"], edgecolor=p["rose"], alpha=0.95),
                        arrowprops=dict(arrowstyle="->", color=p["rose"], lw=1.1),
                    )

            ax.set_xscale("log", base=2)
            ax.xaxis.set_major_formatter(ticker.ScalarFormatter())
            ax.set_xticks([1, 2, 4, 8, 16, 32, 64])
            ax.set_xlabel("Worker Threads")
            ax.set_ylabel("Build Throughput (Mkeys / sec, ~2.62 bits/key)")
            ax.set_title(title_str, fontsize=11.1)
            style_axes(ax, p)

        ax2.set_ylim(-8.5, 83.0)
        ax2.set_yticks([0, 10, 20, 30, 40, 50, 60, 70, 80])
        if legend_handles:
            fig.legend(
                [legend_handles[h] for h in HOST_ORDER if h in legend_handles],
                [HOST_META[h]["short"] for h in HOST_ORDER if h in legend_handles],
                loc="upper center",
                bbox_to_anchor=(0.5, 0.99),
                ncol=4,
                fontsize=8.3,
                framealpha=0.95,
            )

        return fig

    save_svg_pair(_draw, "fig-04-pilot-scaling")


# ---------------------------------------------------------------------------
# Figure 5: Profile-Guided Optimization (PGO) vs. Standard Release Across Fleet
# ---------------------------------------------------------------------------
def build_fig05_pgo_vs_release(data: dict):
    pgo_hosts = [h for h in HOST_ORDER if data.get(h, {}).get("pgo")]
    if not pgo_hosts:
        return

    metrics_spec = [
        ("CLI Solve 100K (MS4RX)", "cli", "Solve_U100K_MS4RX_1T"),
        ("CLI Solve 100K (FastRange)", "cli", "Solve_U100K_FastRange_1T"),
        ("GBench Bipartite 32,769", "gb", "BM_Solve_Bipartite_ST/MSR/Uniform32/32769/32769/real_time"),
        ("GBench FastRange 32,769", "gb", "BM_Solve_FastRange_ST/MSR/Uniform32/32769/32769/real_time"),
        ("GBench PilotMphf 1M (MT)", "gb", "BM_Solve_PilotMphf_MT/Uniform32/1000000/1000000/real_time"),
        ("CRuntime Scalar Lookup", "gb", "BM_Lookup_CRuntime_Scalar/MSR/31016/31016"),
    ]

    def get_speedup(h, kind, key):
        d = data[h]["pgo"]
        if kind == "cli":
            row = next((c for c in d.get("cli_paired", []) if c["case"] == key), None)
            return row["paired_speedup"]["median"] if row else 1.0
        rel_m = {b["name"]: b["real_time"] for b in d.get("gbench_comparison", {}).get("release", []) if b.get("aggregate") == "median"}
        pgo_m = {b["name"]: b["real_time"] for b in d.get("gbench_comparison", {}).get("pgo", []) if b.get("aggregate") == "median"}
        if key in rel_m and key in pgo_m and pgo_m[key] > 0:
            return rel_m[key] / pgo_m[key]
        return 1.0

    def _draw(theme, p):
        fig, ax = plt.subplots(figsize=(12.2, 5.6))
        x = np.arange(len(metrics_spec))
        w = 0.82 / max(1, len(pgo_hosts))

        for idx, h in enumerate(pgo_hosts):
            vals = [get_speedup(h, kind, key) for (_lbl, kind, key) in metrics_spec]
            off = (idx - (len(pgo_hosts) - 1) / 2.0) * w
            bars = ax.bar(x + off, vals, width=w * 0.92, color=p[HOST_META[h]["color_key"]], label=HOST_META[h]["short"], zorder=3)
            for b in bars:
                bv = b.get_height()
                if bv >= 1.18:
                    ax.text(b.get_x() + b.get_width() / 2, bv + 0.02, f"{bv:.2f}x",
                            ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=p["text"], rotation=90)

        ax.axhline(1.0, color=p["rose"], linestyle="--", linewidth=1.3, label="Standard Release Baseline (1.00x)", zorder=4)
        ax.set_xticks(x)
        ax.set_xticklabels([m[0] for m in metrics_spec], rotation=14, ha="right")
        ax.set_ylabel("PGO Speedup Over Standard Release (Release / PGO)")
        ax.set_ylim(0.70, 2.04)
        ax.set_title("Profile-Guided Optimization (PGO) vs. Standard Release: MSVC & GCC Win up to 1.82x")
        style_axes(ax, p)
        ax.legend(loc="upper left", ncol=2, fontsize=8.4)
        return fig

    save_svg_pair(_draw, "fig-05-pgo-vs-release")


# ---------------------------------------------------------------------------
# Figure 6: GPU Chm02 Parallel Peeling (1ed2404 vs eabf487) & CPU vs GPU Crossover
# ---------------------------------------------------------------------------
def build_fig06_cuda_chm02(data: dict):
    cuda_hosts = [h for h in HOST_ORDER if data.get(h, {}).get("cuda")]
    if not cuda_hosts:
        return

    # Deduplicate physical GPU models across fleet (RTX 5080, RTX 5070, RTX PRO 6000, GB300, GB10, RTX Spark N1X, Tesla V100)
    gpu_records = []
    seen_gpu_names = set()
    for h in ["nv1", "nv4", "bolt", "bolt-wsl2", "spark", "n1x", "dgx"]:
        if h not in cuda_hosts:
            continue
        cdata = data[h]["cuda"]
        known = cdata.get("gpu_chm02_known_seed_delta", [])
        devs = sorted(set((r["device_index"], r["device_name"]) for r in known))
        for didx, dname in devs:
            key = dname
            if key in seen_gpu_names:
                continue
            seen_gpu_names.add(key)
            gpu_records.append((h, didx, dname, cdata))

    def short_gpu(dname: str) -> str:
        return (
            dname.replace("NVIDIA GeForce ", "")
                 .replace("NVIDIA ", "")
                 .replace(" Workstation Edition", "")
                 .replace("-DGXS-32GB", " 32GB")
        )

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.7))
        fig.subplots_adjust(wspace=0.28)

        # Left Panel: 500K-Key (or 1M-Key) Known-Seed Single-Graph Solve Speedup (1ed2404 serial vs eabf487 parallel)
        g_labels, tot_sp, acyc_sp, ass_sp = [], [], [], []
        for h, didx, dname, cdata in gpu_records:
            known = cdata.get("gpu_chm02_known_seed_delta", [])
            # Prefer Uniform500K (present on all GPUs without timeout) or Uniform1M
            target_ds = "Uniform500K"
            r_old = next((r for r in known if r["device_index"] == didx and r["version"] == "1ed2404_serial" and r["dataset"] == target_ds and not r.get("timed_out")), None)
            r_new = next((r for r in known if r["device_index"] == didx and r["version"] == "eabf487_parallel_skipcov" and r["dataset"] == target_ds), None)
            if not r_old or not r_new:
                target_ds = "Uniform100K"
                r_old = next((r for r in known if r["device_index"] == didx and r["version"] == "1ed2404_serial" and r["dataset"] == target_ds and not r.get("timed_out")), None)
                r_new = next((r for r in known if r["device_index"] == didx and r["version"] == "eabf487_parallel_skipcov" and r["dataset"] == target_ds), None)
            if r_old and r_new:
                g_labels.append(f"{short_gpu(dname)}\n({h}, {target_ds.replace('Uniform','')})")
                s_o, s_n = r_old["solve_ms"]["median"], max(0.01, r_new["solve_ms"]["median"])
                ac_o, ac_n = r_old["cu_is_acyclic_us"]["median"], max(1.0, r_new["cu_is_acyclic_us"]["median"])
                as_o, as_n = r_old["cu_assign_us"]["median"], max(1.0, r_new["cu_assign_us"]["median"])
                tot_sp.append(s_o / s_n)
                acyc_sp.append(ac_o / ac_n)
                ass_sp.append(as_o / as_n)

        if g_labels:
            yg = np.arange(len(g_labels))
            bh = 0.26
            ax1.barh(yg - bh, acyc_sp, height=bh, color=p["sky"], label="CuIsAcyclic (Parallel Frontier Peeling)")
            ax1.barh(yg, ass_sp, height=bh, color=p["amber"], label="CuAssign (<<<1,1>>> -> Reverse Level-Order)")
            b_tot = ax1.barh(yg + bh, tot_sp, height=bh, color=p["lime"], label="Total Solve Latency Speedup")
            ax1.set_xscale("log")
            ax1.set_yticks(yg)
            ax1.set_yticklabels(g_labels, fontsize=8.6)
            ax1.set_ylim(-0.6, len(g_labels) + 0.45)
            ax1.invert_yaxis()
            ax1.set_xlabel("Speedup Ratio (1ed2404 / eabf487, log scale)")
            ax1.set_title("PR #109 CUDA Chm02 Phase Speedups", fontsize=11.1)
            for idx_b, bar in enumerate(b_tot):
                ax1.text(bar.get_width() * 1.08, bar.get_y() + bar.get_height() / 2,
                         f"{tot_sp[idx_b]:.0f}x total ({acyc_sp[idx_b]:.0f}x peel)",
                         va="center", fontsize=7.9, fontweight="bold", color=p["text"])
            ax1.set_xlim(1.0, max(acyc_sp + tot_sp + [100.0]) * 18.0)
        style_axes(ax1, p)
        ax1.legend(loc="lower right", fontsize=7.9)

        # Right Panel: CPU Chm01 (1T & MT) vs Pure-GPU Chm02 Multi-Attempt Crossover (nv1 RTX 5080 & dgx V100)
        plot_hosts = [h for h in ["nv1", "dgx", "bolt", "n1x"] if h in cuda_hosts][:2]
        styles_map = {
            ("nv1", "cpu_1t"): ("sky", "--", "o", "nv1 Zen 4 CPU (1-Thread)"),
            ("nv1", "cpu_mt"): ("sky", ":", "^", "nv1 Zen 4 CPU (64-Thread)"),
            ("nv1", "gpu"): ("lime", "-", "s", "nv1 RTX 5080 Pure-GPU Chm02"),
            ("dgx", "cpu_1t"): ("amber", "--", "o", "dgx Broadwell CPU (1-Thread)"),
            ("dgx", "cpu_mt"): ("amber", ":", "^", "dgx Broadwell CPU (40-Thread)"),
            ("dgx", "gpu"): ("rose", "-", "D", "dgx Tesla V100 Pure-GPU Chm02"),
        }
        for h in plot_hosts:
            cd = data[h]["cuda"]
            for mode_k in ("cpu_1t", "cpu_mt"):
                crows = sorted([r for r in cd.get("cpu_chm01", []) if r["mode"] == mode_k], key=lambda x: x["n"])
                if crows and (h, mode_k) in styles_map:
                    ck, ls, mk, lbl = styles_map[(h, mode_k)]
                    ax2.plot([r["n"] for r in crows], [r["solve_ms"]["median"] for r in crows],
                             linestyle=ls, marker=mk, color=p[ck], linewidth=1.8, markersize=5.2, label=lbl)
            grows = sorted([r for r in cd.get("gpu_chm02_multi_attempt", []) if r["device_index"] == 0], key=lambda x: x["n"])
            if grows and (h, "gpu") in styles_map:
                ck, ls, mk, lbl = styles_map[(h, "gpu")]
                ax2.plot([r["n"] for r in grows], [r["solve_ms"]["median"] for r in grows],
                         linestyle=ls, marker=mk, color=p[ck], linewidth=2.5, markersize=6.2, label=lbl)

        ax2.set_xscale("log")
        ax2.set_yscale("log")
        ax2.set_xlabel("Number of Keys (N)")
        ax2.set_ylabel("Multi-Attempt Solve Time (ms, log scale)")
        ax2.set_title("CPU Chm01 vs. Pure-GPU Chm02 Crossover", fontsize=11.1)
        style_axes(ax2, p)
        ax2.legend(loc="upper left", fontsize=8.0)
        return fig

    save_svg_pair(_draw, "fig-06-cuda-chm02-crossover")


# ---------------------------------------------------------------------------
# Figure 7: Lookup Throughput Matrix (Native vs RawDog vs LLVM vs AOT) & Pareto Frontier
# ---------------------------------------------------------------------------
def build_fig07_lookup_pareto(data: dict):
    jit_hosts = [h for h in HOST_ORDER if (data.get(h, {}).get("sweeps") or {}).get("jit_matrix")]
    if not jit_hosts:
        return

    def best_jit_mkeys(h, ds, backend, pred=lambda r: True):
        rows = [
            r for r in data[h]["sweeps"]["jit_matrix"]
            if r["dataset"] == ds and r["backend"] == backend and pred(r)
        ]
        return max((r["mkeys_per_sec"] for r in rows), default=0.0)

    def aot_mkeys(h, case_name, field):
        best = 0.0
        ad = data.get(h, {}).get("aot")
        if ad:
            row = next((r for r in ad.get("aot_codegen", []) if r["case"] == case_name), None)
            if row:
                ns = row.get(field, 0.0)
                if ns and ns > 0:
                    best = max(best, 1000.0 / ns)
        hd = data.get(h, {}).get("hetero")
        if hd:
            hrow = next((r for r in hd.get("aot_by_core", []) if r["case"] == case_name), None)
            if hrow:
                best = max(best, hrow.get("x925_generic_o3_mkeys_s", 0.0), hrow.get("x925_mcpu_native_o3_mkeys_s", 0.0))
        return best

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.7))
        fig.subplots_adjust(wspace=0.28)

        # Left Panel: Host-by-Host Peak Lookup Throughput (Mkeys/s) on Hologram31016_16bit (MultiplyShiftR)
        tiers = [
            ("Native C Vtbl", "muted", lambda h: best_jit_mkeys(h, "Hologram31016_16bit", "native")),
            ("RawDog Scalar (x1)", "amber", lambda h: best_jit_mkeys(h, "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1)),
            ("LLVM Best Vector", "lavender", lambda h: best_jit_mkeys(h, "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1)),
            ("RawDog Loop-in-JIT Batch", "sky", lambda h: best_jit_mkeys(h, "Hologram31016_16bit", "rawdog_batch")),
            ("AOT C++17 / Rust (-O3)", "lime", lambda h: max(
                aot_mkeys(h, "Hologram31016_MSR_16bit", "aot_c_native_scalar_ns"),
                aot_mkeys(h, "Hologram31016_MSR_16bit", "aot_c_scalar_ns"),
                aot_mkeys(h, "Hologram31016_MSR_16bit", "aot_rust_ns"),
            )),
        ]
        y = np.arange(len(jit_hosts))
        bh = 0.80 / len(tiers)
        max_bar_val = 500.0
        for tidx, (tlbl, ckey, fn) in enumerate(tiers):
            vals = [fn(h) for h in jit_hosts]
            max_bar_val = max(max_bar_val, max(vals, default=0.0))
            off = (tidx - (len(tiers) - 1) / 2.0) * bh
            ax1.barh(y + off, vals, height=bh * 0.92, color=p[ckey], label=tlbl, zorder=3)

        ax1.set_yticks(y)
        ax1.set_yticklabels([HOST_META[h]["short"] for h in jit_hosts], fontsize=8.6)
        ax1.set_ylim(-0.55, len(jit_hosts) + 0.78)
        ax1.invert_yaxis()
        ax1.set_xlim(0, max_bar_val * 1.12)
        ax1.set_xlabel("Lookup Throughput (Mkeys/s, HologramWorld 31K Assigned16)")
        ax1.set_title("Lookup Throughput by Backend & Codegen Tier", fontsize=11.0)
        style_axes(ax1, p)
        ax1.legend(loc="lower right", fontsize=7.8, framealpha=0.95)

        # Right Panel: Compile Time (us, log) vs. Lookup Throughput (Mkeys/s) Pareto Scatter
        for h in jit_hosts:
            col = p[HOST_META[h]["color_key"]]
            jrows = [
                r for r in data[h]["sweeps"]["jit_matrix"]
                if r["dataset"] == "Hologram31016_16bit" and r["hash"] == "MultiplyShiftR" and r["backend"] != "native"
            ]
            for r in jrows:
                cus = max(1.0, r["compile_us"]["median"])
                tput = r["mkeys_per_sec"]
                if r["backend"] == "rawdog_batch" and r["width"] >= 4:
                    ax2.scatter([cus], [tput], color=col, marker="*", s=135, zorder=6)
                elif r["backend"].startswith("rawdog"):
                    ax2.scatter([cus], [tput], color=col, marker="o", s=46, alpha=0.88, zorder=5)
                elif r["backend"] == "llvm":
                    ax2.scatter([cus], [tput], color=col, marker="^", s=52, alpha=0.88, zorder=4)

        # Legend proxies for backend markers + hosts
        ax2.scatter([], [], color=p["text"], marker="*", s=120, label="RawDog Index32Batch (SIMD loop-in-JIT)")
        ax2.scatter([], [], color=p["text"], marker="o", s=46, label="RawDog Index32 / x4 / x8 / x16")
        ax2.scatter([], [], color=p["text"], marker="^", s=52, label="LLVM OrcJIT Index32 / x4 / x8 / x16")
        for h in jit_hosts:
            ax2.plot([], [], "-", color=p[HOST_META[h]["color_key"]], linewidth=3, label=h)

        ax2.set_xscale("log")
        ax2.set_ylim(-430, 1760)
        ax2.set_yticks([0, 200, 400, 600, 800, 1000, 1200, 1400, 1600])
        ax2.axhline(0, color=p["spine"], linewidth=0.8, alpha=0.55, zorder=1)
        ax2.set_xlabel("In-Process JIT Compile Latency (us, log scale — left is faster)")
        ax2.set_ylabel("Steady-State Lookup Throughput (Mkeys / sec)")
        ax2.set_title("JIT Compile Latency vs. Lookup Speed Pareto", fontsize=11.0)
        ax2.annotate(
            "RawDog Pareto Region:\nSub-100 us compile (80x-320x faster than LLVM)\n+ highest batch throughput (up to 1.67 Gkeys/s)!",
            xy=(45.0, 1030.0),
            xytext=(240.0, 1080.0),
            fontsize=8.2,
            color=p["text"],
            bbox=dict(boxstyle="round,pad=0.35", facecolor=p["annot_bg"], edgecolor=p["lime"], alpha=0.94),
            arrowprops=dict(arrowstyle="->", color=p["lime"], lw=1.1),
        )
        style_axes(ax2, p)
        ax2.legend(loc="lower left", fontsize=7.5, ncol=2, framealpha=0.95)
        return fig

    save_svg_pair(_draw, "fig-07-lookup-matrix-pareto")


# ---------------------------------------------------------------------------
# Figure 8: Paired-Silicon OS Twins (bolt vs bolt-wsl2, nv4 vs nv1) & DRAM Streaming Prefetch
# ---------------------------------------------------------------------------
def build_fig08_twins_and_prefetch(data: dict):
    sweeps_hosts = [h for h in HOST_ORDER if data.get(h, {}).get("sweeps")]
    if not sweeps_hosts:
        return

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.5))
        fig.subplots_adjust(wspace=0.28)

        # Left Panel: Paired Silicon Twins (nv1/nv4 Zen 4; bolt/bolt-wsl2 Grace; spark/n1x GB10 & N1X)
        twin_hosts = [h for h in ["nv1", "nv4", "bolt", "bolt-wsl2", "spark", "n1x"] if h in sweeps_hosts]
        twin_metrics = []
        for h in twin_hosts:
            sw = data[h]["sweeps"]
            jm = sw.get("jit_matrix", [])
            cl = sw.get("cliff_sweep", [])
            ps = sw.get("pilot_scaling", [])
            rd_batch = max((r["mkeys_per_sec"] for r in jm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "rawdog_batch"), default=0.0)
            llvm_vec = max((r["mkeys_per_sec"] for r in jm if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "llvm" and r["width"] > 1), default=0.0)
            pilot_10m = max((r["mkeys_per_sec"] for r in ps if r["n"] == 10000000 and r["threads"] > 0), default=0.0)
            pref_1m_r = next((r for r in cl if r["n"] == 1000000 and r["mode"] == "FastRange_Bipartite"), None)
            pref_1m = (1000.0 / pref_1m_r["lookup_prefetch_ns"]["median"]) if pref_1m_r and pref_1m_r["lookup_prefetch_ns"]["median"] > 0 else 0.0
            twin_metrics.append((h, [rd_batch, llvm_vec, pref_1m, pilot_10m * 10.0]))

        cat_labels = ["RawDog Batch\n31K (M/s)", "LLVM Vector\n31K (M/s)", "Prefetch 1M\nFastRange (M/s)", "PilotMphf 10M\nBuild (x10 M/s)"]
        x = np.arange(len(cat_labels))
        w = 0.80 / max(1, len(twin_metrics))
        for idx, (h, vals) in enumerate(twin_metrics):
            off = (idx - (len(twin_metrics) - 1) / 2.0) * w
            ax1.bar(x + off, vals, width=w * 0.92, color=p[HOST_META[h]["color_key"]], label=HOST_META[h]["short"], zorder=3)

        ax1.set_xticks(x)
        ax1.set_xticklabels(cat_labels, fontsize=8.5)
        ax1.set_ylabel("Throughput (Mkeys/s; PilotMphf Build scaled 10x)")
        ax1.set_title("Paired-Silicon OS Twins (Zen 4, Grace, & GB10/N1X)", fontsize=11.0)
        style_axes(ax1, p)
        ax1.legend(loc="upper right", fontsize=8.0)

        # Right Panel: LLC & DRAM Streaming Throughput (100K, 1M, 2.5M, 10M) — Unprefetched vs 2-Stage Prefetch vs PilotMphf
        ref_h = "nv1" if "nv1" in sweeps_hosts else sweeps_hosts[0]
        cl = data[ref_h]["sweeps"]["cliff_sweep"]
        stream_sizes = [100000, 1000000, 2500000, 10000000]
        series = [
            ("FastRange_Bipartite", "lookup_batch_ns", "FastRange Unprefetched Batch", "rose", "o--"),
            ("FastRange_Bipartite", "lookup_prefetch_ns", "FastRange 2-Stage Prefetch (64 lines ahead)", "sky", "s-"),
            ("Standard_And", "lookup_prefetch_ns", "Standard CHM 2-Stage Prefetch", "amber", "d-"),
            ("PilotMphf_8bit", "lookup_prefetch_ns", "PilotMphf 8-bit (~2.62 bits/key, Cache-Resident)", "lime", "^-"),
        ]
        for mname, fkey, slbl, ckey, mls in series:
            pts = [(n, next((r for r in cl if r["n"] == n and r["mode"] == mname), None)) for n in stream_sizes]
            pts = [(n, r) for (n, r) in pts if r and r[fkey]["median"] > 0]
            if pts:
                ax2.plot([n for n, _ in pts], [1000.0 / r[fkey]["median"] for _, r in pts],
                         mls, color=p[ckey], linewidth=2.3, markersize=6.2, label=slbl)

        ax2.set_xscale("log")
        ax2.set_xlabel("Table Size N (Shuffled Streaming Batch Queries)")
        ax2.set_ylabel(f"Streaming Lookup Throughput on {ref_h} (Mkeys / sec)")
        ax2.set_title("2-Stage Ring Prefetch & L3-Resident PilotMphf", fontsize=11.0)
        style_axes(ax2, p)
        ax2.legend(loc="upper right", fontsize=7.9)
        return fig

    save_svg_pair(_draw, "fig-08-dram-prefetch-twins")


# ---------------------------------------------------------------------------
# Figure 9: GB10 Heterogeneous ARMv9.2 Cores (Cortex-X925 vs Cortex-A725) & spark vs fuse Parity
# ---------------------------------------------------------------------------
def build_fig09_gb10_hetero_cores(data: dict):
    hetero_hosts = [h for h in ["spark", "fuse"] if data.get(h, {}).get("hetero")]
    if not hetero_hosts:
        return

    primary = "spark" if "spark" in hetero_hosts else hetero_hosts[0]
    hd = data[primary]["hetero"]

    def best_core_jit(hdata, core_tag, ds, backend, pred=lambda r: True):
        rows = [
            r for r in hdata.get("jit_matrix_by_core", {}).get(core_tag, [])
            if r["dataset"] == ds and r["backend"] == backend and pred(r)
        ]
        return max((r["mkeys_per_sec"] for r in rows), default=0.0)

    def aot_core_val(hdata, core_prefix, case_name):
        row = next((r for r in hdata.get("aot_by_core", []) if r["case"] == case_name), {})
        return max(row.get(f"{core_prefix}_mcpu_native_o3_mkeys_s", 0.0), row.get(f"{core_prefix}_generic_o3_mkeys_s", 0.0))

    def cliff_core_mkeys(hdata, core_tag, n_val, mode_name, field):
        row = next((r for r in hdata.get("cliff_and_streaming_by_core", {}).get(core_tag, [])
                    if r["n"] == n_val and r["mode"] == mode_name), None)
        if not row or row[field]["median"] <= 0:
            return 0.0
        return 1000.0 / row[field]["median"]

    def _draw(theme, p):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.8))
        fig.subplots_adjust(wspace=0.28)

        # Left Panel: Single-Core Cortex-X925 (3.90 GHz, 2 MiB L2) vs Cortex-A725 (2.81 GHz, 512 KiB L2)
        workloads = [
            ("Native C Vtbl\n(31K, 62 KiB)",
             best_core_jit(hd, "cortex_x925", "Hologram31016_16bit", "native"),
             best_core_jit(hd, "cortex_a725", "Hologram31016_16bit", "native")),
            ("RawDog Scalar x1\n(31K, 62 KiB)",
             best_core_jit(hd, "cortex_x925", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1),
             best_core_jit(hd, "cortex_a725", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1)),
            ("LLVM Best Vector\n(31K, 62 KiB)",
             best_core_jit(hd, "cortex_x925", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1),
             best_core_jit(hd, "cortex_a725", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1)),
            ("RawDog Batch\n(31K, 62 KiB L2)",
             best_core_jit(hd, "cortex_x925", "Hologram31016_16bit", "rawdog_batch"),
             best_core_jit(hd, "cortex_a725", "Hologram31016_16bit", "rawdog_batch")),
            ("RawDog Batch\n(100K, 800K L2 Split!)",
             best_core_jit(hd, "cortex_x925", "Uniform100K_32bit", "rawdog_batch"),
             best_core_jit(hd, "cortex_a725", "Uniform100K_32bit", "rawdog_batch")),
            ("AOT C++17 -O3\n(31K, 62 KiB)",
             aot_core_val(hd, "x925", "Hologram31016_MSR_16bit"),
             aot_core_val(hd, "a725", "Hologram31016_MSR_16bit")),
            ("Prefetch 1M\n(8 MiB Shared L3)",
             cliff_core_mkeys(hd, "cortex_x925", 1000000, "FastRange_Bipartite", "lookup_prefetch_ns"),
             cliff_core_mkeys(hd, "cortex_a725", 1000000, "FastRange_Bipartite", "lookup_prefetch_ns")),
            ("PilotMphf 10M\n(3.13 MiB Shared L3)",
             cliff_core_mkeys(hd, "cortex_x925", 10000000, "PilotMphf_8bit", "lookup_prefetch_ns"),
             cliff_core_mkeys(hd, "cortex_a725", 10000000, "PilotMphf_8bit", "lookup_prefetch_ns")),
        ]
        y = np.arange(len(workloads))
        x_vals = [w[1] for w in workloads]
        a_vals = [w[2] for w in workloads]
        bh = 0.36
        b_x = ax1.barh(y - bh / 2, x_vals, height=bh, color=p["cyan"], label=f"{primary} Cortex-X925 (3.90 GHz, 2 MiB L2)", zorder=3)
        b_a = ax1.barh(y + bh / 2, a_vals, height=bh, color=p["amber"], label=f"{primary} Cortex-A725 (2.81 GHz, 512 KiB L2)", zorder=3)

        # Overlay fuse markers if both spark & fuse ran, proving box-to-box parity!
        fx = list(x_vals)
        if "fuse" in hetero_hosts and primary != "fuse":
            fd = data["fuse"]["hetero"]
            fx = [
                best_core_jit(fd, "cortex_x925", "Hologram31016_16bit", "native"),
                best_core_jit(fd, "cortex_x925", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1),
                best_core_jit(fd, "cortex_x925", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1),
                best_core_jit(fd, "cortex_x925", "Hologram31016_16bit", "rawdog_batch"),
                best_core_jit(fd, "cortex_x925", "Uniform100K_32bit", "rawdog_batch"),
                aot_core_val(fd, "x925", "Hologram31016_MSR_16bit"),
                cliff_core_mkeys(fd, "cortex_x925", 1000000, "FastRange_Bipartite", "lookup_prefetch_ns"),
                cliff_core_mkeys(fd, "cortex_x925", 10000000, "PilotMphf_8bit", "lookup_prefetch_ns"),
            ]
            fa = [
                best_core_jit(fd, "cortex_a725", "Hologram31016_16bit", "native"),
                best_core_jit(fd, "cortex_a725", "Hologram31016_16bit", "rawdog", lambda r: r["width"] == 1),
                best_core_jit(fd, "cortex_a725", "Hologram31016_16bit", "llvm", lambda r: r["width"] > 1),
                best_core_jit(fd, "cortex_a725", "Hologram31016_16bit", "rawdog_batch"),
                best_core_jit(fd, "cortex_a725", "Uniform100K_32bit", "rawdog_batch"),
                aot_core_val(fd, "a725", "Hologram31016_MSR_16bit"),
                cliff_core_mkeys(fd, "cortex_a725", 1000000, "FastRange_Bipartite", "lookup_prefetch_ns"),
                cliff_core_mkeys(fd, "cortex_a725", 10000000, "PilotMphf_8bit", "lookup_prefetch_ns"),
            ]
            ax1.scatter(fx, y - bh / 2, marker="D", s=26, color=p["text"], zorder=5, label="fuse twin markers (X925 & A725)")
            ax1.scatter(fa, y + bh / 2, marker="D", s=26, color=p["text"], zorder=5)

        max_w = max(x_vals + fx + [500.0])
        for idx_row, (xv, av) in enumerate(zip(x_vals, a_vals)):
            ratio = (xv / av) if av > 0 else 0.0
            right_edge = max(xv, fx[idx_row])
            if xv > 0 and ratio > 0:
                ax1.text(right_edge + max_w * 0.026, y[idx_row] - bh / 2, f"{xv:,.0f} ({ratio:.2f}x)",
                         va="center", fontsize=7.8, fontweight="bold", color=p["text"])

        ax1.set_yticks(y)
        ax1.set_yticklabels([w[0] for w in workloads], fontsize=8.3)
        ax1.set_ylim(-0.6, len(workloads) + 0.85)
        ax1.invert_yaxis()
        ax1.set_xlim(0, max_w * 1.32)
        ax1.set_xlabel("Single-Core Lookup Throughput (Mkeys / sec)")
        ax1.set_title("GB10 Power (Cortex-X925) vs. Efficiency (Cortex-A725)", fontsize=11.0)
        style_axes(ax1, p)
        ax1.legend(loc="lower right", fontsize=7.8, framealpha=0.95)

        # Right Panel: Multi-Core Cluster Scaling on 10M-Key PilotMphf (spark & fuse: 10x X925 vs 10x A725 vs 20x Hybrid)
        cluster_styles = {
            ("spark", "cortex_x925_cluster"): ("cyan", "o-", 2.4, "spark 10x Cortex-X925 (cpus 5-9,15-19)"),
            ("spark", "cortex_a725_cluster"): ("amber", "s-", 2.2, "spark 10x Cortex-A725 (cpus 0-4,10-14)"),
            ("spark", "hybrid_all_20"): ("lime", "^-", 2.4, "spark All 20 Hybrid Cores (cpus 0-19)"),
            ("fuse", "cortex_x925_cluster"): ("sky", "o--", 1.7, "fuse 10x Cortex-X925 (twin check)"),
            ("fuse", "cortex_a725_cluster"): ("coral", "s--", 1.7, "fuse 10x Cortex-A725 (twin check)"),
            ("fuse", "hybrid_all_20"): ("teal", "^--", 1.7, "fuse All 20 Hybrid Cores (twin check)"),
        }
        for h in hetero_hosts:
            prows = data[h]["hetero"].get("pilot_10m_cluster_scaling", [])
            for cname in ("cortex_x925_cluster", "cortex_a725_cluster", "hybrid_all_20"):
                sub = sorted([r for r in prows if r["cluster"] == cname], key=lambda r: r["threads"])
                if not sub or (h, cname) not in cluster_styles:
                    continue
                ck, mls, lw, lbl = cluster_styles[(h, cname)]
                xs = [r["threads"] for r in sub]
                ys = [r["mkeys_per_sec"] for r in sub]
                # Connect 10T X925 -> 12T/16T/20T Hybrid seamlessly for visual clarity
                if cname == "hybrid_all_20":
                    x10 = next((r for r in prows if r["cluster"] == "cortex_x925_cluster" and r["threads"] == 10), None)
                    if x10:
                        xs = [10] + xs
                        ys = [x10["mkeys_per_sec"]] + ys
                ax2.plot(xs, ys, mls, color=p[ck], linewidth=lw, markersize=5.8, label=lbl)

        ax2.set_xticks([1, 2, 4, 6, 8, 10, 12, 16, 20])
        ax2.set_xlabel("Pinned Worker Threads")
        ax2.set_ylabel("10M-Key PilotMphf Build Throughput (Mkeys / sec)")
        ax2.set_title("Cluster Scaling: 10x X925 vs. 10x A725 vs. 20T Hybrid", fontsize=11.0)
        style_axes(ax2, p)
        ax2.legend(loc="upper left", fontsize=7.7, framealpha=0.95)
        return fig

    save_svg_pair(_draw, "fig-09-gb10-hetero-cores")


# ---------------------------------------------------------------------------
# Social / Listing Card Hero Preview PNG (1600x900)
# ---------------------------------------------------------------------------
def build_hero_png(data: dict):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    p = apply_theme("dark")
    fig = plt.figure(figsize=(13.2, 7.3), dpi=150)
    gs = fig.add_gridspec(2, 2, height_ratios=[0.30, 0.70], hspace=0.28, wspace=0.34)

    ax_hdr = fig.add_subplot(gs[0, :])
    ax_hdr.set_axis_off()
    ax_hdr.text(0.0, 0.76, "PerfectHash 2026 SOTA Architecture & 9-Host Homelab Benchmark Study",
                fontsize=18.5, fontweight="bold", color=p["text"], transform=ax_hdr.transAxes)
    ax_hdr.text(0.0, 0.36,
                "GraphImpl3  •  Bipartite Lemire FastRange  •  2.6 bits/key Sharded PilotMphf  •  RawDog Batch JIT  •  Parallel CUDA Chm02  •  PGO",
                fontsize=11.0, color=p["sky"], fontweight="bold", transform=ax_hdr.transAxes)
    ax_hdr.text(0.0, 0.04,
                f"Measured across {len(data)} fleet systems: Zen 4 (Linux & Win11) • 72C Grace (Win11 & WSL2) • GB10 spark/fuse & N1X • Apple M1 • Xeon • 7 GPUs",
                fontsize=9.5, color=p["subtext"], transform=ax_hdr.transAxes)

    ref_h = "nv1" if "nv1" in data else next(iter(data.keys()))
    ax_l = fig.add_subplot(gs[1, 0])
    if data[ref_h].get("sweeps"):
        cliff = data[ref_h]["sweeps"]["cliff_sweep"]
        for mkey, mlbl, ck, mk in [
            ("Standard_And", "Standard CHM (And)", "rose", "o-"),
            ("FastRange_Bipartite", "Bipartite FastRange", "sky", "s-"),
            ("PilotMphf_8bit", "8-bit PilotMphf (2.6 bpk)", "lime", "^-"),
        ]:
            rows = sorted([r for r in cliff if r["mode"] == mkey and r["n"] <= 1000000], key=lambda x: x["n"])
            if rows:
                ax_l.plot([r["n"] for r in rows], [r["bits_per_key"] for r in rows], mk, color=p[ck], linewidth=2.4, label=mlbl)
    ax_l.set_xscale("log")
    ax_l.set_ylim(0, 148)
    ax_l.set_title("4x Memory Cliff Eliminated (bits/key)")
    ax_l.set_xlabel("Keys (N)")
    ax_l.set_ylabel("bits / key")
    style_axes(ax_l, p)
    ax_l.legend(loc="upper left", fontsize=8.3)

    ax_r = fig.add_subplot(gs[1, 1])
    jit_hosts = [h for h in HOST_ORDER if (data.get(h, {}).get("sweeps") or {}).get("jit_matrix")]
    if jit_hosts:
        yh = np.arange(len(jit_hosts))
        rd_vals = [
            max((r["mkeys_per_sec"] for r in data[h]["sweeps"]["jit_matrix"]
                 if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "rawdog_batch"), default=0.0)
            for h in jit_hosts
        ]
        nat_vals = [
            max((r["mkeys_per_sec"] for r in data[h]["sweeps"]["jit_matrix"]
                 if r["dataset"] == "Hologram31016_16bit" and r["backend"] == "native"), default=0.0)
            for h in jit_hosts
        ]
        ax_r.barh(yh - 0.18, nat_vals, height=0.34, color=p["muted"], label="Native C Index()")
        bars = ax_r.barh(yh + 0.18, rd_vals, height=0.34, color=p["lime"], label="RawDog Loop-in-JIT Batch")
        ax_r.set_yticks(yh)
        ax_r.set_yticklabels([HOST_META[h]["short"] for h in jit_hosts], fontsize=8.6)
        ax_r.invert_yaxis()
        max_v = max(rd_vals + [500.0])
        ax_r.set_xlim(0, max_v * 1.24)
        for b in bars:
            w = b.get_width()
            ax_r.text(w + max_v * 0.02, b.get_y() + b.get_height() / 2, f"{w:,.0f} M/s",
                      va="center", fontsize=8.2, fontweight="bold", color=p["text"])
    ax_r.set_title("Peak Lookup Throughput Across Fleet (Mkeys/s)")
    ax_r.set_xlabel("Million Lookups / sec")
    style_axes(ax_r, p)
    ax_r.legend(loc="lower right", fontsize=8.4)

    out_png = FIG_DIR / "hero-preview.png"
    fig.savefig(out_png, format="png", dpi=160, bbox_inches="tight", pad_inches=0.24)
    plt.close(fig)
    print(f"  [png] Wrote {out_png.name} ({out_png.stat().st_size // 1024} KiB)")


def export_summary_bundle(data: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    inv_src = SCRATCH / "fleet_inventory.json"
    if inv_src.exists():
        (DATA_DIR / "fleet_inventory.json").write_text(inv_src.read_text(encoding="utf-8"), encoding="utf-8")

    # Export compact per-host benchmark archive (excluding raw 1.1 MB gbench repetition dumps while keeping gbench medians!)
    compact = {}
    for h, d in data.items():
        gb_meds = []
        if d.get("gbench"):
            for b in d["gbench"].get("benchmarks", []):
                if b.get("aggregate_name") in ("median", "cv"):
                    gb_meds.append({
                        "name": b["run_name"],
                        "agg": b["aggregate_name"],
                        "real_time": round(b["real_time"], 5),
                        "unit": b["time_unit"],
                        "items_per_sec": round(b.get("items_per_second", 0.0), 2),
                        "bits_per_key": round(b.get("bits_per_key", 0.0), 4),
                        "attempts": b.get("attempts", 0.0),
                    })
        compact[h] = {
            "meta": HOST_META[h],
            "pgo_vs_release": d.get("pgo"),
            "sota_delta_and_simd": d.get("sota"),
            "cuda_chm02_and_crossover": d.get("cuda"),
            "campaign_sweeps": d.get("sweeps"),
            "aot_and_isolated": d.get("aot"),
            "hetero_cores_x925_vs_a725": d.get("hetero"),
            "gbench_aggregates": gb_meds,
        }
    out_f = DATA_DIR / "fleet_benchmark_results.json"
    out_f.write_text(json.dumps(compact, indent=2), encoding="utf-8")
    print(f"  [json] Wrote {out_f} ({out_f.stat().st_size // 1024} KiB, {len(compact)} hosts)")


def main():
    print(f"Loaded primary font: {PRIMARY_FONT}")
    data = load_all_results()
    print(f"Loaded benchmark data for hosts: {list(data.keys())}")
    if not data:
        sys.exit(1)
    build_fig01_memory_cliff(data)
    build_fig02_cpu_sota_delta(data)
    build_fig03_bipartite_and_order(data)
    build_fig04_pilot_scaling(data)
    build_fig05_pgo_vs_release(data)
    build_fig06_cuda_chm02(data)
    build_fig07_lookup_pareto(data)
    build_fig08_twins_and_prefetch(data)
    build_fig09_gb10_hetero_cores(data)
    build_hero_png(data)
    export_summary_bundle(data)


if __name__ == "__main__":
    main()
