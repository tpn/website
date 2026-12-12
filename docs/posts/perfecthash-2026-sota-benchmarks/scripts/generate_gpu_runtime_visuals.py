#!/usr/bin/env python3
"""Generate paired Light & Dark theme-adaptive SVG figures and archived JSON
datasets for the PerfectHash GPU Runtime Lookup Architecture & Optimization
study across 6 GPUs (dual GB10, RTX 5080, RTX 5090, RTX PRO 6000, and GB300).
"""

import json
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

FONTS_DIR = Path("/home/trentn/src/tpn-website/static/fonts")
PUBLIC_POST_DIR = Path("/home/trentn/src/tpn-website/posts/perfecthash-2026-sota-benchmarks")
PUBLIC_FIG_DIR = PUBLIC_POST_DIR / "figures"
PUBLIC_DATA_DIR = PUBLIC_POST_DIR / "data"

INTERNAL_POST_DIR = Path("/tmp/website-gpu-post/posts/perfecthash-gpu-runtime-architecture")
INTERNAL_FIG_DIR = INTERNAL_POST_DIR / "figures"
INTERNAL_DATA_DIR = INTERNAL_POST_DIR / "data"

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
        "axes.titlesize": 11.8,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.2,
        "legend.facecolor": p["card_bg"],
        "legend.edgecolor": p["spine"],
        "legend.fontsize": 8.8,
        "svg.fonttype": "path",
    })
    return p


def style_axes(ax, p):
    ax.grid(True, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(p["spine"])
    ax.spines["bottom"].set_color(p["spine"])


GPU_RUNTIME_DATA = {
    "gpus": [
        {
            "id": "gb10",
            "label": "GB10\n(spark/fuse)",
            "hosts": ["spark", "fuse"],
            "arch": "SM 12.1",
            "sms": 48,
            "max_smem_kb": 99,
            "l2_mb": 24.0,
            "l2_persist_max_mb": 18.0,
            "mem": "128 GB unified LPDDR5X",
        },
        {
            "id": "rtx5080",
            "label": "RTX 5080\n(nv1)",
            "hosts": ["nv1"],
            "arch": "SM 12.0",
            "sms": 84,
            "max_smem_kb": 99,
            "l2_mb": 64.0,
            "l2_persist_max_mb": 40.0,
            "mem": "16 GB GDDR7",
        },
        {
            "id": "rtx5090",
            "label": "RTX 5090\n(viper)",
            "hosts": ["viper"],
            "arch": "SM 12.0",
            "sms": 170,
            "max_smem_kb": 99,
            "l2_mb": 96.0,
            "l2_persist_max_mb": 60.0,
            "mem": "32 GB GDDR7",
        },
        {
            "id": "rtxpro6000",
            "label": "RTX PRO 6000\n(bolt-wsl2)",
            "hosts": ["bolt", "bolt-wsl2"],
            "arch": "SM 12.0",
            "sms": 188,
            "max_smem_kb": 99,
            "l2_mb": 128.0,
            "l2_persist_max_mb": 80.0,
            "mem": "98 GB GDDR7",
        },
        {
            "id": "gb300",
            "label": "GB300\n(bolt-wsl2)",
            "hosts": ["bolt", "bolt-wsl2"],
            "arch": "SM 10.3",
            "sms": 152,
            "max_smem_kb": 227,
            "l2_mb": 115.5,
            "l2_persist_max_mb": 72.19,
            "mem": "257 GB HBM3e",
        },
    ],
    "exp1_small_64kb_gkeys_s": {
        "constant_64kb": [4.71, 8.68, 16.30, 17.27, 1.80],
        "thread_strided_64b": [11.72, 52.83, 104.62, 129.78, 136.25],
        "warp_striped_mlp_64b": [20.99, 71.81, 141.48, 158.24, 275.75],
        "nvrtc_pilot_smem_64b": [27.51, 104.03, 177.29, 154.48, 274.34],
        "fused_inreg_ldg_32b": [189.76, 362.77, 650.64, 599.84, 323.53],
        "fused_inreg_smem_32b": [255.28, 478.45, 854.93, 888.02, 403.50],
    },
    "exp2_medium_256kb_gkeys_s": {
        "cluster_4cta_dsmem": [2.74, 7.79, 12.92, 14.17, 24.88],
        "direct_l2_ldg": [18.39, 39.89, 57.59, 84.67, 222.72],
        "pilot_1cta_smem": [27.51, 96.45, 177.29, 154.48, 224.71],
        "nvrtc_pilot_full64_smem": [18.90, 66.13, 123.81, 126.41, 224.71],
    },
    "exp3_l2_persist_32mb_gkeys_s": {
        "unpinned_after_128mb_flush": [2.24, 12.03, 26.31, 28.55, 64.97],
        "l2_pinned_stream_io": [2.41, 31.89, 47.67, 54.44, 63.05],
        "nvrtc_unpinned_32mb": [2.11, 13.37, 25.05, 26.12, 57.28],
        "nvrtc_auto_persist_32mb": [2.41, 30.79, 43.40, 46.55, 43.12],
    },
    "exp4_beyond_l2_24m_gkeys_s": {
        "monolithic_chm32_208mb": [1.42, 4.56, 10.87, 11.39, 30.78],
        "cacheline_chm8_115mb": [1.35, 5.91, 26.54, 51.97, 33.32],
        "twophase_smem_coalesced": [5.90, 18.06, 33.18, 35.13, 17.11],
        "pilot_mphf_direct": [21.24, 64.60, 95.82, 127.55, 203.13],
        "nvrtc_pilot_24m_full64": [19.51, 64.60, 89.49, 109.42, 203.13],
    },
    "exp5_downsize_and_sector_predicate": {
        "downsize_gb300_inreg": {
            "while_bitmap_32iter": 239.29,
            "log6_pext": 282.37,
            "bitrun_extract_2runs": 326.08,
            "raw_32b_ceiling": 323.53,
        },
        "downsize_rtxpro6000_gmem": {
            "while_bitmap_32iter": 129.78,
            "log6_pext": 140.37,
            "bitrun_extract_2runs": 158.24,
        },
        "hot_sector_predicate_200k": {
            "gb300_worst_sector": 87.98,
            "gb300_best_sector_split": 109.39,
            "gb300_best_sector_interleaved": 115.12,
            "rtxpro6000_worst_sector": 67.48,
            "rtxpro6000_best_sector": 75.56,
        },
    },
}


def save_dual_dirs(fig, stem: str, theme: str, copy_internal: bool = True):
    PUBLIC_FIG_DIR.mkdir(parents=True, exist_ok=True)
    out_pub = PUBLIC_FIG_DIR / f"{stem}-{theme}.svg"
    fig.savefig(out_pub, format="svg", bbox_inches="tight", pad_inches=0.22)
    print(f"  [svg] Wrote {out_pub} ({out_pub.stat().st_size // 1024} KiB)")
    if copy_internal and INTERNAL_POST_DIR.parent.exists():
        INTERNAL_FIG_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_pub, INTERNAL_FIG_DIR / f"{stem}-{theme}.svg")


def build_fig10_small_and_medium():
    labels = [g["label"] for g in GPU_RUNTIME_DATA["gpus"]]
    x = np.arange(len(labels))

    for theme in ("light", "dark"):
        p = apply_theme(theme)
        fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.8))
        fig.subplots_adjust(wspace=0.22)

        # Panel A: Small 64 KB table progression (log scale covers 1.8 -> 888 Gkeys/s cleanly)
        e1 = GPU_RUNTIME_DATA["exp1_small_64kb_gkeys_s"]
        w = 0.19
        b0 = ax_l.bar(x - 1.5 * w, e1["constant_64kb"], width=w, color=p["rose"],
                      label="__constant__ 64 KB (serialized)")
        b1 = ax_l.bar(x - 0.5 * w, e1["thread_strided_64b"], width=w, color=p["muted"],
                      label="Thread-Strided GMEM + loop downsize")
        b2 = ax_l.bar(x + 0.5 * w, e1["warp_striped_mlp_64b"], width=w, color=p["sky"],
                      label="Warp-Striped + Hoisted MLP + BitRun (64b I/O)")
        b3 = ax_l.bar(x + 1.5 * w, e1["fused_inreg_smem_32b"], width=w, color=p["lime"],
                      label="Fused In-Register CTA __shared__ (32b)")

        ax_l.set_yscale("log")
        ax_l.set_ylim(1.0, 1800.0)
        ax_l.set_xticks(x)
        ax_l.set_xticklabels(labels, fontsize=9.2)
        ax_l.set_ylabel("Lookup Throughput (Gkeys/s, log scale)")
        ax_l.set_title("A. Small Table (N = 14K, <= 64 KB): Coalescing, __constant__ & CTA smem")
        style_axes(ax_l, p)
        ax_l.legend(loc="upper left", fontsize=8.3)

        for bar in b3:
            val = bar.get_height()
            ax_l.text(bar.get_x() + bar.get_width() / 2, val * 1.09, f"{val:.0f}",
                      ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=p["lime"])
        for bar in b2:
            val = bar.get_height()
            ax_l.text(bar.get_x() + bar.get_width() / 2, val * 1.08, f"{val:.0f}",
                      ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=p["sky"])
        for bar in b0:
            val = bar.get_height()
            ax_l.text(bar.get_x() + bar.get_width() / 2, val * 1.08, f"{val:.1f}",
                      ha="center", va="bottom", fontsize=7.2, color=p["rose"])

        # Panel B: Medium 56K table (256 KB CHM01 > 1-CTA smem on SM 12.x vs 17.4 KB PilotMphf)
        e2 = GPU_RUNTIME_DATA["exp2_medium_256kb_gkeys_s"]
        w2 = 0.25
        m0 = ax_r.bar(x - w2, e2["cluster_4cta_dsmem"], width=w2, color=p["coral"],
                      label="4-CTA Cluster DSMEM (256 KB sharded)")
        m1 = ax_r.bar(x, e2["direct_l2_ldg"], width=w2, color=p["amber"],
                      label="Direct L2 __ldg (230–256 KB CHM01)")
        m2 = ax_r.bar(x + w2, e2["pilot_1cta_smem"], width=w2, color=p["teal"],
                      label="8-bit PilotMphf in 1-CTA smem (~17.4–21 KB)")

        ax_r.set_ylim(0, 265)
        ax_r.set_xticks(x)
        ax_r.set_xticklabels(labels, fontsize=9.2)
        ax_r.set_ylabel("Lookup Throughput (Gkeys/s)")
        ax_r.set_title("B. Medium Table (N = 56K): 4-CTA DSMEM vs. L2 __ldg vs. PilotMphf smem")
        style_axes(ax_r, p)
        ax_r.legend(loc="upper left", fontsize=8.5)

        for bars, col in [(m0, p["coral"]), (m1, p["amber"]), (m2, p["teal"])]:
            for bar in bars:
                val = bar.get_height()
                ax_r.text(bar.get_x() + bar.get_width() / 2, val + 3.5, f"{val:.1f}",
                          ha="center", va="bottom", fontsize=7.7, fontweight="bold", color=col)

        save_dual_dirs(fig, "fig-10-gpu-runtime-small-table", theme, copy_internal=True)
        plt.close(fig)


def build_fig11_l2_and_beyond_l2():
    labels = [g["label"] for g in GPU_RUNTIME_DATA["gpus"]]
    x = np.arange(len(labels))

    for theme in ("light", "dark"):
        p = apply_theme(theme)
        fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.8))
        fig.subplots_adjust(wspace=0.22)

        # Panel A: L2-Scale 32-33.6 MB table after 128 MB streaming flush
        e3 = GPU_RUNTIME_DATA["exp3_l2_persist_32mb_gkeys_s"]
        w = 0.34
        l0 = ax_l.bar(x - w / 2, e3["unpinned_after_128mb_flush"], width=w, color=p["muted"],
                      label="Default Unpinned L2 (after 128 MB stream flush)")
        l1 = ax_l.bar(x + w / 2, e3["l2_pinned_stream_io"], width=w, color=p["cyan"],
                      label="Guarded L2 AccessPolicyWindow + .cs Stream I/O")

        ax_l.set_ylim(0, 78)
        ax_l.set_xticks(x)
        ax_l.set_xticklabels(labels, fontsize=9.2)
        ax_l.set_ylabel("Lookup Throughput (Gkeys/s)")
        ax_l.set_title("A. Multi-Tenant L2 Pinning (32–33.6 MB Table + 128 MB Eviction Flush)")
        style_axes(ax_l, p)
        ax_l.legend(loc="upper left", fontsize=8.6)

        for idx in range(len(labels)):
            v0 = e3["unpinned_after_128mb_flush"][idx]
            v1 = e3["l2_pinned_stream_io"][idx]
            ax_l.text(x[idx] - w / 2, v0 + 1.1, f"{v0:.1f}", ha="center", va="bottom",
                      fontsize=7.9, color=p["subtext"])
            ratio = v1 / v0 if v0 > 0 else 1.0
            tag = f"{v1:.1f}\n({ratio:.2f}x)" if idx in (1, 2, 3) else (f"{v1:.1f}\n(auto=off)" if idx == 0 else f"{v1:.1f}")
            ax_l.text(x[idx] + w / 2, v1 + 1.1, tag, ha="center", va="bottom",
                      fontsize=7.8, fontweight="bold", color=p["cyan"])

        # Panel B: Beyond-L2 24M-key table (208 MB CHM32 vs 115 MB CacheLineCHM8 vs TwoPhase vs PilotMphf)
        e4 = GPU_RUNTIME_DATA["exp4_beyond_l2_24m_gkeys_s"]
        w4 = 0.20
        d0 = ax_r.bar(x - 1.5 * w4, e4["monolithic_chm32_208mb"], width=w4, color=p["muted"],
                      label="Monolithic CHM32 (208 MB, DRAM-bound)")
        d1 = ax_r.bar(x - 0.5 * w4, e4["cacheline_chm8_115mb"], width=w4, color=p["amber"],
                      label="128B Cache-Line Sharded CHM8 (115 MB)")
        d2 = ax_r.bar(x + 0.5 * w4, e4["twophase_smem_coalesced"], width=w4, color=p["lavender"],
                      label="Two-Phase CTA smem (Coalesced Gather)")
        d3 = ax_r.bar(x + 1.5 * w4, e4["pilot_mphf_direct"], width=w4, color=p["lime"],
                      label="8-bit PilotMphf on GPU (7.5–19 MB, L2-resident!)")

        ax_r.set_ylim(0, 238)
        ax_r.set_xticks(x)
        ax_r.set_xticklabels(labels, fontsize=9.2)
        ax_r.set_ylabel("Lookup Throughput (Gkeys/s)")
        ax_r.set_title("B. Beyond-L2 Scale (N = 24M Keys): Sharding, Two-Phase smem & PilotMphf")
        style_axes(ax_r, p)
        ax_r.legend(loc="upper left", fontsize=8.3)

        for idx in range(len(labels)):
            base = e4["monolithic_chm32_208mb"][idx]
            pv = e4["pilot_mphf_direct"][idx]
            ax_r.text(x[idx] - 1.5 * w4, base + 2.5, f"{base:.1f}",
                      ha="center", va="bottom", fontsize=7.3, color=p["subtext"])
            ax_r.text(x[idx] + 1.5 * w4, pv + 3.0, f"{pv:.1f}\n({pv/base:.1f}x)",
                      ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=p["lime"])

        save_dual_dirs(fig, "fig-11-gpu-runtime-beyond-l2", theme, copy_internal=True)
        plt.close(fig)


def build_internal_fig03_microarch():
    if not INTERNAL_POST_DIR.parent.exists():
        return
    INTERNAL_FIG_DIR.mkdir(parents=True, exist_ok=True)
    e5 = GPU_RUNTIME_DATA["exp5_downsize_and_sector_predicate"]

    for theme in ("light", "dark"):
        p = apply_theme(theme)
        fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.8, 5.2))
        fig.subplots_adjust(wspace=0.25)

        # Panel A: 64-bit Downsizing PTX Progression
        cats = [
            "Data-Dependent\nwhile(bitmap)\n(~160 PTX ops)",
            "6-Stage Parallel\nLog6-PEXT\n(~45 LOP3/SHF ops)",
            "Contiguous\nBitRun-Extract\n(4-7 shift/mask ops)",
            "Native 32-bit\nCeiling\n(0 downsize ops)",
        ]
        gb300_vals = [
            e5["downsize_gb300_inreg"]["while_bitmap_32iter"],
            e5["downsize_gb300_inreg"]["log6_pext"],
            e5["downsize_gb300_inreg"]["bitrun_extract_2runs"],
            e5["downsize_gb300_inreg"]["raw_32b_ceiling"],
        ]
        xp = np.arange(len(cats))
        colors_a = [p["coral"], p["sky"], p["lime"], p["teal"]]
        bars_a = ax_l.bar(xp, gb300_vals, width=0.52, color=colors_a)
        ax_l.set_ylim(0, 380)
        ax_l.set_xticks(xp)
        ax_l.set_xticklabels(cats, fontsize=8.8)
        ax_l.set_ylabel("Fused In-Register Throughput on GB300 (Gkeys/s)")
        ax_l.set_title("A. Constant-Time 64-to-32 Downsizing on SM 10.3 (GB300)")
        style_axes(ax_l, p)
        for idx, bar in enumerate(bars_a):
            v = bar.get_height()
            pct = (v / gb300_vals[0] - 1.0) * 100.0
            lbl = f"{v:.1f} G/s" if idx == 0 else f"{v:.1f} G/s\n({pct:+.1f}%)"
            ax_l.text(bar.get_x() + bar.get_width() / 2, v + 6.0, lbl,
                      ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=colors_a[idx])

        # Panel B: GPU 32-Byte Sector FindBestGraph Predicate (N=200K, Hot=2,048)
        hs = e5["hot_sector_predicate_200k"]
        pred_cats = ["GB300\n(SM 10.3)", "RTX PRO 6000\n(SM 12.0)"]
        x2 = np.arange(2)
        w2 = 0.25
        worst_vals = [hs["gb300_worst_sector"], hs["rtxpro6000_worst_sector"]]
        best_split = [hs["gb300_best_sector_split"], hs["rtxpro6000_best_sector"]]
        best_inter = [hs["gb300_best_sector_interleaved"], hs["rtxpro6000_best_sector"]]

        b_w = ax_r.bar(x2 - w2, worst_vals, width=w2, color=p["muted"], label="Worst Hot-32B-Sector Graph")
        b_s = ax_r.bar(x2, best_split, width=w2, color=p["cyan"], label="Best Hot-32B-Sector (Split Bipartite)")
        b_i = ax_r.bar(x2 + w2, best_inter, width=w2, color=p["lime"], label="Best Hot-32B-Sector + Interleaved Pair")

        ax_r.set_ylim(0, 138)
        ax_r.set_xticks(x2)
        ax_r.set_xticklabels(pred_cats, fontsize=9.8)
        ax_r.set_ylabel("Skewed Probe Throughput (Gkeys/s)")
        ax_r.set_title("B. GPU 32B-Sector FindBestGraph Predicate (N = 200K, Hot = 2,048)")
        style_axes(ax_r, p)
        ax_r.legend(loc="upper right", fontsize=8.4)
        for bars, col in [(b_w, p["subtext"]), (b_s, p["cyan"]), (b_i, p["lime"])]:
            for idx, bar in enumerate(bars):
                v = bar.get_height()
                gain = (v / worst_vals[idx] - 1.0) * 100.0
                lbl = f"{v:.1f}" if abs(gain) < 0.1 else f"{v:.1f}\n(+{gain:.1f}%)"
                ax_r.text(bar.get_x() + bar.get_width() / 2, v + 2.2, lbl,
                          ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=col)

        out_int = INTERNAL_FIG_DIR / f"fig-03-gpu-microarch-deepdive-{theme}.svg"
        fig.savefig(out_int, format="svg", bbox_inches="tight", pad_inches=0.22)
        print(f"  [svg] Wrote {out_int} ({out_int.stat().st_size // 1024} KiB)")
        plt.close(fig)


def export_json_archives():
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    pub_json = PUBLIC_DATA_DIR / "gpu_runtime_benchmark_results.json"
    pub_json.write_text(json.dumps(GPU_RUNTIME_DATA, indent=2), encoding="utf-8")
    print(f"  [json] Wrote {pub_json} ({pub_json.stat().st_size // 1024} KiB)")

    if INTERNAL_POST_DIR.parent.exists():
        INTERNAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
        int_json = INTERNAL_DATA_DIR / "gpu_runtime_benchmark_results.json"
        int_json.write_text(json.dumps(GPU_RUNTIME_DATA, indent=2), encoding="utf-8")
        print(f"  [json] Wrote {int_json}")


if __name__ == "__main__":
    print(f"Loaded primary font: {PRIMARY_FONT}")
    build_fig10_small_and_medium()
    build_fig11_l2_and_beyond_l2()
    build_internal_fig03_microarch()
    export_json_archives()
