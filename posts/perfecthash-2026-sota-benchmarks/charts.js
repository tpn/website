/* Copyright (c) 2026 Trent Nelson. MIT / Apache-2.0. */
"use strict";

(() => {
  const B = window.PhBokeh;
  let DATA = null;

  function colorForKey(ck) {
    const map = {
      green: "green",
      lime: "lime",
      emerald: "emerald",
      teal: "teal",
      cyan: "cyan",
      sky: "blue",
      blue: "blue",
      lavender: "purple",
      purple: "purple",
      amber: "amber",
      gold: "gold",
      coral: "coral",
      rose: "red",
      red: "red",
      muted: "slate",
      slate: "slate",
    };
    return B.css(map[ck] || "blue") || "#38bdf8";
  }

  function addGroupedVbars(p, source, seriesList, baseTooltips = []) {
    const k = seriesList.length;
    const totalSpan = Math.min(0.84, 0.15 * k + 0.14);
    const barW = totalSpan / k;
    seriesList.forEach((s, idx) => {
      const offset = -totalSpan / 2 + barW * (idx + 0.5);
      const xCol = `_vx_${idx}`;
      const len = source.get_length();
      const xs = [];
      for (let i = 0; i < len; i++) xs.push(i + offset);
      source.data[xCol] = xs;

      const r = p.vbar({
        x: { field: xCol },
        top: { field: s.field },
        bottom: s.bottom ?? 0,
        width: barW * 0.88,
        source,
        fill_color: s.colorField ? { field: s.colorField } : s.color,
        fill_alpha: 0.9,
        line_color: s.colorField ? { field: s.colorField } : s.color,
        line_width: 1,
        selection_fill_alpha: 1.0,
        selection_line_color: B.css("fg"),
        selection_line_width: 2.2,
        nonselection_fill_alpha: 0.2,
        nonselection_line_alpha: 0.22,
        ...(s.label ? { legend_label: s.label } : {}),
      });
      B.addHover(p, [r], [
        ...baseTooltips,
        ...(s.label ? [["Series", s.label]] : []),
        [s.unitLabel || "Value", `@${s.field}{${s.hoverFmt || "0,0.00"}}`],
      ]);
    });
  }

  function addGroupedHbars(p, source, seriesList, baseTooltips = []) {
    const k = seriesList.length;
    const totalSpan = Math.min(0.82, 0.22 * k + 0.14);
    const barH = totalSpan / k;
    seriesList.forEach((s, idx) => {
      const offset = -totalSpan / 2 + barH * (idx + 0.5);
      const yCol = `_hy_${idx}`;
      const len = source.get_length();
      const ys = [];
      for (let i = 0; i < len; i++) ys.push(i + offset);
      source.data[yCol] = ys;

      const r = p.hbar({
        y: { field: yCol },
        right: { field: s.field },
        left: s.left ?? 0,
        height: barH * 0.88,
        source,
        fill_color: s.colorField ? { field: s.colorField } : s.color,
        fill_alpha: 0.9,
        line_color: s.colorField ? { field: s.colorField } : s.color,
        line_width: 1,
        selection_fill_alpha: 1.0,
        selection_line_color: B.css("fg"),
        selection_line_width: 2.2,
        nonselection_fill_alpha: 0.2,
        nonselection_line_alpha: 0.22,
        ...(s.label ? { legend_label: s.label } : {}),
      });
      B.addHover(p, [r], [
        ...baseTooltips,
        ...(s.label ? [["Series", s.label]] : []),
        [s.unitLabel || "Value", `@${s.field}{${s.hoverFmt || "0,0.00"}}`],
      ]);
    });
  }

  /* ------------------------------------------------------------------------
     1. 15-Host Edge-to-Datacenter Fleet Topology & Hardware Hierarchy
     ------------------------------------------------------------------------ */
  async function renderFleet14(id) {
    const metric = B.ctrlVal(id, "metric") || "peak_31k_mkeys_s";
    const rows = [...DATA.fleet_14]
      .sort((a, b) => (b[metric] || 0) - (a[metric] || 0))
      .map((r) => ({ ...r, bar_color: colorForKey(r.color_key) }));

    const source = B.colSource(rows);
    const columns = [
      { field: "host", title: "Host", width: 95, bold: true },
      { field: "cpu", title: "CPU / Microarchitecture", width: 280 },
      { field: "cores_threads", title: "Cores / Threads", width: 115 },
      { field: "l3_mib", title: "L3 / SLC (MiB)", type: "number", format: "0,0.0", width: 115 },
      { field: "peak_31k_mkeys_s", title: "1-Core 31K Peak (M/s)", type: "number", format: "0,0.0", width: 155 },
      { field: "isa_tier", title: "ISA Tier", width: 195 },
      { field: "gpu", title: "GPU(s) Tested", width: 295 },
      { field: "os_compiler", title: "OS & Compiler / Toolchain", width: 320 },
    ];

    const meta = {
      peak_31k_mkeys_s: ["Peak Single-Core 31K Lookup Throughput (Mkeys/s)", "0,0.0"],
      logical_threads: ["Logical CPU Threads Evaluated (1T Pi 5 Gateway → 224T Dual Xeon 8570)", "0,0"],
      l3_mib: ["Shared L3 / SLC Cache Capacity (MiB: 2 MiB Pi 5 → 600 MiB Dual Xeon)", "0,0.0"],
    };
    const [xLabel, fmt] = meta[metric] || meta.peak_31k_mkeys_s;
    const maxVal = Math.max(1, ...rows.map((r) => r[metric] || 0));

    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_range: new Bokeh.Range1d({ start: 0, end: maxVal * 1.15 }),
      x_axis_label: xLabel,
      min_border_left: 215,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.short_name));
    addGroupedHbars(
      p,
      source,
      [{ field: metric, colorField: "bar_color", unitLabel: "Value", hoverFmt: fmt }],
      [
        ["Host", "@short_name"],
        ["CPU", "@cpu"],
        ["Cache", "@cache_hierarchy"],
        ["GPU", "@gpu"],
      ]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "Click any column header in the Bokeh DataTable to sort the 15-host fleet, or click rows/bars to cross-highlight hardware configurations.",
    });
  }

  /* ------------------------------------------------------------------------
     2. Eliminating the 4x Power-of-Two Memory Cliff (Fig 1 + Table)
     ------------------------------------------------------------------------ */
  async function renderMemoryCliff(id) {
    const view = B.ctrlVal(id, "view") || "bpk";
    const rows = DATA.memory_cliff;
    const source = B.colSource(rows);

    const columns = [
      { field: "n", title: "Key Count (N)", type: "number", format: "0,0", width: 120, bold: true },
      { field: "dataset", title: "Dataset & Boundary", width: 205 },
      { field: "std_bpk", title: "Standard CHM (bpk)", type: "number", width: 145 },
      { field: "std_size_str", title: "CHM Size", width: 100 },
      { field: "fr_bpk", title: "Bipartite FastRange (bpk)", type: "number", width: 175 },
      { field: "fr_size_str", title: "FastRange Size", width: 115 },
      { field: "pilot_bpk", title: "8-Bit PilotMphf (bpk)", type: "number", width: 155 },
      { field: "pilot_size_str", title: "Pilot Size", width: 100 },
      { field: "fr_red_x", title: "FastRange Cut (×)", type: "number", width: 135 },
      { field: "pilot_red_x", title: "PilotMphf Cut (×)", type: "number", width: 135 },
    ];

    let p;
    if (view === "cache_mib") {
      p = B.makeFigure(id, {
        x_axis_type: "log",
        y_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 700, end: 14500000 }),
        y_range: new Bokeh.Range1d({ start: 0.0002, end: 260 }),
        x_axis_label: "Number of Keys (N · log scale)",
        y_axis_label: "Total Table Footprint (MiB · log scale)",
      });
      const series = [
        { field: "std_mib", label: "Standard CHM (Power-of-Two And)", color: B.css("red") },
        { field: "fr_mib", label: "Bipartite Lemire FastRange (~2.10N)", color: B.css("blue") },
        { field: "pilot_mib", label: "Compact Sharded 8-Bit PilotMphf (~2.6 bpk)", color: B.css("green") },
      ];
      for (const s of series) {
        p.line({ x: { field: "n" }, y: { field: s.field }, source, line_color: s.color, line_width: 2.5, legend_label: s.label });
        const sc = p.scatter({
          x: { field: "n" },
          y: { field: s.field },
          source,
          size: 8.5,
          fill_color: s.color,
          line_color: B.css("panel"),
          line_width: 1.2,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.4,
          nonselection_fill_alpha: 0.2,
          legend_label: s.label,
        });
        B.addHover(p, [sc], [
          ["Keys (N)", "@n{0,0}"],
          ["Dataset", "@dataset"],
          ["Mode", s.label],
          ["Footprint (MiB)", `@${s.field}{0,0.0000}`],
        ]);
      }
      B.addSpan(p, "width", 64 / 1024, B.css("gold"), "dashed");
      B.addSpan(p, "width", 1.0, B.css("amber"), "dashed");
      B.addSpan(p, "width", 32.0, B.css("purple"), "dashed");
      B.addSpan(p, "width", 128.0, B.css("teal"), "dashed");
    } else if (view === "reduction") {
      p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 58 }),
        y_axis_label: "Footprint Reduction over Standard CHM (× · higher is smaller)",
      });
      B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.n_label), 0.35);
      addGroupedVbars(
        p,
        source,
        [
          { field: "fr_red_x", label: "Bipartite FastRange Reduction (up to 3.81×)", color: B.css("blue"), unitLabel: "Reduction (×)" },
          { field: "pilot_red_x", label: "8-Bit PilotMphf Reduction (up to 50.3×)", color: B.css("green"), unitLabel: "Reduction (×)" },
        ],
        [["Keys (N)", "@n_label"], ["Dataset", "@dataset"]]
      );
      B.addSpan(p, "width", 1.0, B.css("muted"), "dashed");
    } else {
      p = B.makeFigure(id, {
        x_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 700, end: 14500000 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 146 }),
        x_axis_label: "Number of Keys (N · log scale)",
        y_axis_label: "Memory Footprint (bits / key)",
      });
      const series = [
        { field: "std_bpk", label: "Standard CHM (Power-of-Two And · 128.0 bpk Cliff!)", color: B.css("red") },
        { field: "fr_bpk", label: "Bipartite Lemire FastRange (#111 · 33.6 / 67.2 bpk)", color: B.css("blue") },
        { field: "pilot_bpk", label: "Compact 8-Bit PilotMphf (#112 · 2.55–2.62 bpk)", color: B.css("green") },
      ];
      for (const s of series) {
        p.line({ x: { field: "n" }, y: { field: s.field }, source, line_color: s.color, line_width: 2.6, legend_label: s.label });
        const sc = p.scatter({
          x: { field: "n" },
          y: { field: s.field },
          source,
          size: 8.5,
          fill_color: s.color,
          line_color: B.css("panel"),
          line_width: 1.2,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.4,
          nonselection_fill_alpha: 0.2,
          legend_label: s.label,
        });
        B.addHover(p, [sc], [
          ["Keys (N)", "@n{0,0}"],
          ["Boundary", "@dataset"],
          ["Mode", s.label],
          ["Footprint", `@${s.field}{0.00} bits/key`],
        ]);
      }
      B.addSpan(p, "height", 32769, B.css("red"), "dotted");
      B.addSpan(p, "height", 65537, B.css("amber"), "dotted");
    }

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note:
        view === "cache_mib"
          ? "Dashed horizontal lines mark 64 KiB L1d, 1 MiB L2, 32 MiB Workstation L3/SLC, and 128 MiB Server L3: at N = 10,000,000 keys, PilotMphf occupies just 3.13 MiB (100% L3-resident across workstations and servers)."
          : "Crossing N = 32,768 → 32,769 (+1 key!) jumps Standard CHM to 128.00 bits/key (512 KiB), whereas Bipartite FastRange stays 33.61 bits/key (3.81× smaller) and 8-bit PilotMphf uses 2.55 bits/key (10.2 KiB, 50.3× smaller).",
    });
  }

  /* ------------------------------------------------------------------------
     3.1 GraphImpl3 Solver Overhaul & Full SIMD HashKeys (Fig 2)
     ------------------------------------------------------------------------ */
  async function renderCpuSotaSimd(id) {
    const view = B.ctrlVal(id, "view") || "simd_hashkeys";

    if (view === "solver_delta") {
      const rows = [...DATA.cpu_sota_simd.solver_rows].sort((a, b) => b.mt_peak_x - a.mt_peak_x);
      const source = B.colSource(rows);
      const columns = [
        { field: "short_name", title: "Host", width: 215, bold: true },
        { field: "isa_tier", title: "ISA Tier", width: 195 },
        { field: "st_median_x", title: "1T Median Speedup (×)", type: "number", width: 165 },
        { field: "st_peak_x", title: "1T Peak Speedup (×)", type: "number", width: 155 },
        { field: "mt_median_x", title: "All-Core MT Median (×)", type: "number", width: 170 },
        { field: "mt_peak_x", title: "All-Core MT Peak (×)", type: "number", width: 160 },
      ];
      const maxX = Math.max(2.5, ...rows.map((r) => Math.max(r.st_peak_x, r.mt_peak_x)));
      const p = B.makeFigure(id, {
        y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
        x_range: new Bokeh.Range1d({ start: 0, end: maxX * 1.15 }),
        x_axis_label: "End-to-End Chm01 Solve Speedup over 1ed2404 Baseline (× · higher is faster)",
        min_border_left: 205,
      });
      B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.short_name));
      addGroupedHbars(
        p,
        source,
        [
          { field: "st_median_x", label: "1-Thread Chm01 Median Speedup (×)", color: B.css("blue"), unitLabel: "1T Median (×)" },
          { field: "mt_median_x", label: "All-Core MT Chm01 Median Speedup (×)", color: B.css("green"), unitLabel: "MT Median (×)" },
          { field: "mt_peak_x", label: "All-Core MT Peak Speedup (×)", color: B.css("teal"), unitLabel: "MT Peak (×)" },
        ],
        [["Host", "@short_name"], ["ISA", "@isa_tier"]]
      );
      B.addSpan(p, "height", 1.0, B.css("red"), "dashed");

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "GraphImpl3 (#108) packed 32-bit (Degree << 24) | EdgeXorSum peeling + dirty-reset skips accelerate all-core Chm01 solving up to 4.66× on 72-core bolt and 1T solving up to 3.19× on viper / 2.56× on nv1.",
      });
      return;
    }

    const rows = DATA.cpu_sota_simd.simd_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "full_host", title: "Host", width: 205, bold: true },
      { field: "isa", title: "Active SIMD", width: 105 },
      { field: "MultiplyShiftR", title: "MultiplyShiftR (×)", type: "number", width: 145 },
      { field: "MultiplyShiftRX", title: "MultiplyShiftRX (×)", type: "number", width: 150 },
      { field: "Mulshrolate1RX", title: "Mulshrolate1RX (×)", type: "number", width: 145 },
      { field: "Mulshrolate2RX", title: "Mulshrolate2RX (×)", type: "number", width: 145 },
      { field: "Mulshrolate3RX", title: "Mulshrolate3RX (×)", type: "number", width: 145 },
      { field: "Mulshrolate4RX", title: "Mulshrolate4RX (×)", type: "number", width: 145 },
    ];
    const maxV = Math.max(5, ...rows.map((r) => r.peak_simd_x));
    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_range: new Bokeh.Range1d({ start: 0, end: maxV * 1.16 }),
      y_axis_label: "Isolated SIMD HashKeys Speedup over Scalar on Uniform100K (×)",
    });
    B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.short_name), 0.3);
    addGroupedVbars(
      p,
      source,
      [
        { field: "MultiplyShiftR", label: "MultiplyShiftR", color: B.css("green"), unitLabel: "Speedup (×)" },
        { field: "Mulshrolate2RX", label: "Mulshrolate2RX", color: B.css("blue"), unitLabel: "Speedup (×)" },
        { field: "Mulshrolate3RX", label: "Mulshrolate3RX (vprord)", color: B.css("purple"), unitLabel: "Speedup (×)" },
        { field: "Mulshrolate4RX", label: "Mulshrolate4RX (5-seed)", color: B.css("amber"), unitLabel: "Speedup (×)" },
      ],
      [["Host", "@full_host"], ["Active SIMD", "@isa"]]
    );
    B.addSpan(p, "width", 1.0, B.css("red"), "dashed");

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "AVX-512 hardware vprord accelerates Mulshrolate3RX by up to 23.2× on Zen 4, AVX2 reaches 15.33× on Raptor Lake (viper), and quad-ASIMD NEON hits 6.74× (128 µs → 19 µs) on spark's Cortex-X925.",
    });
  }

  /* ------------------------------------------------------------------------
     3.2 Bipartite Seed Attempts, Key-0 Solvability & PreserveKeyOrder (Fig 3)
     ------------------------------------------------------------------------ */
  async function renderBipartiteOrder(id) {
    const view = B.ctrlVal(id, "view") || "attempts";

    if (view === "preserve_order") {
      const rows = DATA.bipartite_order.order_rows;
      const source = B.colSource(rows);
      const columns = [
        { field: "n", title: "Key Count (N)", type: "number", format: "0,0", width: 130, bold: true },
        { field: "order_free_ms", title: "Order-Free FastRange (ms)", type: "number", width: 190 },
        { field: "preserve_order_ms", title: "PreserveKeyOrder=ON (ms)", type: "number", width: 195 },
        { field: "overhead_pct", title: "Build Delta (%)", type: "number", format: "+0.0", width: 130 },
        { field: "bpk_free", title: "Order-Free (bpk)", type: "number", width: 135 },
        { field: "bpk_preserve", title: "PreserveOrder (bpk)", type: "number", width: 145 },
      ];
      const maxMs = Math.max(20, ...rows.map((r) => Math.max(r.order_free_ms, r.preserve_order_ms)));
      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_axis_type: "log",
        y_range: new Bokeh.Range1d({ start: 1.5, end: maxMs * 2.1 }),
        y_axis_label: "Construction Time on nv1 (ms · log scale)",
      });
      B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.n_label));
      addGroupedVbars(
        p,
        source,
        [
          { field: "order_free_ms", label: "FastRange (Sorted / Order-Free)", color: B.css("blue"), bottom: 1.5, unitLabel: "Solve Time (ms)" },
          { field: "preserve_order_ms", label: "FastRange (PreserveKeyOrder=ON, Unsorted Input)", color: B.css("purple"), bottom: 1.5, unitLabel: "Solve Time (ms)" },
        ],
        [["Keys (N)", "@n_label"], ["Footprint", "@bpk_preserve{0.00} bits/key"]]
      );

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "PH_ONLINE_JIT_CREATE_FLAG_PRESERVE_KEY_ORDER maps Assigned[v1] + Assigned[v2] = i directly to unsorted caller position i with 0.00 extra bits/key and identical RawDog lookup machine code.",
      });
      return;
    }

    const rows = DATA.bipartite_order.attempt_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "hash", title: "Curated Hash Function", width: 175, bold: true },
      { field: "std_med", title: "Standard And Med", type: "number", format: "0,0.0", width: 140 },
      { field: "std_p90", title: "Standard And P90", type: "number", format: "0,0.0", width: 135 },
      { field: "bip_med", title: "Bipartite And Med", type: "number", format: "0,0.0", width: 140 },
      { field: "fr_med", title: "Bipartite FastRange Med", type: "number", format: "0,0.0", width: 175 },
      { field: "fr_p90", title: "FastRange P90", type: "number", format: "0,0.0", width: 120 },
      { field: "std_key0_solved_pct", title: "Std Key-0 Solved (%)", type: "number", format: "0", width: 150 },
      { field: "bip_fr_key0_solved_pct", title: "Bipartite Key-0 (%)", type: "number", format: "0", width: 145 },
      { field: "attempt_reduction_x", title: "Attempt Cut (×)", type: "number", format: "0.0", width: 125 },
    ];

    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_axis_type: "log",
      y_range: new Bokeh.Range1d({ start: 0.8, end: 900 }),
      y_axis_label: "Median Seed Attempts at N = 32,768 (log scale · lower is faster)",
    });
    B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.hash));
    addGroupedVbars(
      p,
      source,
      [
        { field: "std_med", label: "Standard CHM (And) — 0% Solved When Key 0 Present!", color: B.css("red"), bottom: 0.8, unitLabel: "Median Attempts", hoverFmt: "0,0.0" },
        { field: "bip_med", label: "Bipartite CHM (And) — 100% Key-0 Solvable", color: B.css("amber"), bottom: 0.8, unitLabel: "Median Attempts", hoverFmt: "0,0.0" },
        { field: "fr_med", label: "Bipartite + FastRange (~2.10N) — 2–8 Median Attempts!", color: B.css("green"), bottom: 0.8, unitLabel: "Median Attempts", hoverFmt: "0,0.0" },
      ],
      [["Hash", "@hash"], ["Attempt Cut", "@attempt_reduction_x{0.0}×"]]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "With literal key 0 inserted, Standard CHM solves 0 / 180 trials (0 * Seed == 0 forces v1 == v2 == 0 self-loop). Bipartite partitioning maps key 0 to cross-partition edge (0, V/2) for 100% solvability and 2.0–8.0 median attempts with FastRange.",
    });
  }

  /* ------------------------------------------------------------------------
     3.3 Multi-Core PilotMphf Shard Scaling & Win11 Processor Group Catch (Fig 4)
     ------------------------------------------------------------------------ */
  async function renderPilotScaling(id) {
    const view = B.ctrlVal(id, "view") || "n10m";
    const is10m = view === "n10m";
    const rows = DATA.pilot_scaling.summary_rows.filter((r) => (is10m ? r.m10_peak !== null : r.m1_peak !== null));
    const tableSource = B.colSource(rows);

    const columns = [
      { field: "short_name", title: "Host", width: 210, bold: true },
      { field: "logical_threads", title: "Logical Threads", type: "number", format: "0,0", width: 120 },
      { field: "m1_1t", title: "1M 1T (M/s)", type: "number", width: 105 },
      { field: "m1_peak", title: "1M 4-Shard Peak (M/s)", type: "number", width: 165 },
      { field: "m10_1t", title: "10M 1T (M/s)", type: "number", width: 110 },
      { field: "m10_c0", title: "10M Auto c=0 (M/s)", type: "number", width: 150 },
      { field: "m10_peak", title: "10M Peak (M/s)", type: "number", width: 130 },
      { field: "best_10m_ms", title: "10M Best (ms)", type: "number", format: "0,0.0", width: 115 },
      { field: "best_50m_s", title: "50M Best (s)", type: "number", width: 105 },
    ];

    const curvePool = is10m ? DATA.pilot_scaling.curves_10m : DATA.pilot_scaling.curves_1m;
    const maxY = Math.max(25, ...curvePool.map((c) => c.mkeys_per_sec));
    const maxT = Math.max(64, ...curvePool.map((c) => c.threads));

    const p = B.makeFigure(id, {
      x_axis_type: "log",
      x_range: new Bokeh.Range1d({ start: 0.85, end: maxT * 1.2 }),
      y_range: new Bokeh.Range1d({ start: 0, end: maxY * 1.14 }),
      x_axis_label: "Worker Threads (log scale)",
      y_axis_label: `${is10m ? "10,000,000-Key (39 Shards)" : "1,000,000-Key (4 Shards)"} Build Throughput (Mkeys/s)`,
    });

    const secSources = [];
    for (const row of rows) {
      const pts = curvePool.filter((c) => c.host === row.host);
      if (!pts.length) continue;
      const col = colorForKey(row.color_key);
      const cSrc = B.colSource(pts);
      secSources.push(cSrc);
      p.line({
        x: { field: "threads" },
        y: { field: "mkeys_per_sec" },
        source: cSrc,
        line_color: col,
        line_width: 2.3,
        legend_label: row.short_name,
      });
      const sc = p.scatter({
        x: { field: "threads" },
        y: { field: "mkeys_per_sec" },
        source: cSrc,
        size: 8,
        fill_color: col,
        line_color: B.css("panel"),
        line_width: 1.1,
        selection_fill_alpha: 1.0,
        selection_line_color: B.css("fg"),
        selection_line_width: 2.3,
        nonselection_fill_alpha: 0.2,
        legend_label: row.short_name,
      });
      B.addHover(p, [sc], [
        ["Host", "@short_name"],
        ["Threads", "@threads{0,0}"],
        ["Throughput", "@mkeys_per_sec{0,0.00} Mkeys/s"],
        ["Build Time", "@solve_ms{0,0.0} ms"],
      ]);
    }

    if (is10m) {
      const boltRow = rows.find((r) => r.host === "bolt" && r.m10_c0);
      if (boltRow) {
        const catchSrc = B.colSource([
          {
            host: "bolt",
            short_name: "bolt pre-PR #129 threads=0 (Win11 Group 1 = 8 cores!)",
            threads: 72,
            mkeys_per_sec: boltRow.m10_c0,
            solve_ms: 309.2,
          },
        ]);
        secSources.push(catchSrc);
        const xSc = p.scatter({
          x: { field: "threads" },
          y: { field: "mkeys_per_sec" },
          source: catchSrc,
          marker: "x",
          size: 13,
          line_color: B.css("red"),
          line_width: 3,
          fill_color: B.css("red"),
          legend_label: "bolt pre-PR #129 c=0 (32.3 M/s Win11 Group 1 catch!)",
        });
        B.addHover(p, [xSc], [
          ["Anomaly", "@short_name"],
          ["Throughput", "@mkeys_per_sec{0.00} Mkeys/s (309.2 ms vs 144.4 ms @ 32T)"],
        ]);
      }
      B.addSpan(p, "height", 64, B.css("red"), "dashed");
    } else {
      B.addSpan(p, "height", 4, B.css("amber"), "dashed");
    }

    B.linkSourcesByKey(tableSource, secSources, "host");

    await B.mountLinkedView(id, {
      source: tableSource,
      extraSources: secSources,
      columns,
      plot: p,
      note: is10m
        ? "At 10M keys (39 shards), scaling reaches 130.2 Mkeys/s (76.8 ms) on 144C gb200-node and 107.9 Mkeys/s on 224T b200-node. Red X marks pre-PR #129 bolt threads=0 (32.34 Mkeys/s) when Win32 GetSystemInfo() returned Group 1's 8 cores."
        : "At 1M keys (4 shards), throughput scales linearly from 1 → 4 threads (up to 20.45 Mkeys/s on spark GB10) and plateaus cleanly at the 4-shard dispatch knee.",
    });
  }

  /* ------------------------------------------------------------------------
     4. Profile-Guided Optimization (PGO) vs. Standard Release (Fig 5)
     ------------------------------------------------------------------------ */
  async function renderPgo(id) {
    const rows = DATA.pgo_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "short_name", title: "Host", width: 195, bold: true },
      { field: "cli_ms4rx", title: "CLI 100K MS4RX (×)", type: "number", format: "0.000", width: 150 },
      { field: "cli_fastrange", title: "CLI 100K FastRange (×)", type: "number", format: "0.000", width: 170 },
      { field: "gb_bipartite", title: "GBench Bipartite (×)", type: "number", format: "0.000", width: 155 },
      { field: "gb_fastrange", title: "GBench FastRange (×)", type: "number", format: "0.000", width: 160 },
      { field: "gb_pilot_1m", title: "PilotMphf 1M MT (×)", type: "number", format: "0.000", width: 155 },
      { field: "gb_cruntime_scalar", title: "CRuntime Scalar (×)", type: "number", format: "0.000", width: 155 },
      { field: "peak_pgo_x", title: "Peak PGO Gain (×)", type: "number", format: "0.000", width: 145 },
      { field: "os_compiler", title: "OS & Toolchain", width: 295 },
    ];

    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_range: new Bokeh.Range1d({ start: 0.72, end: 2.02 }),
      y_axis_label: "Paired PGO Speedup (Release / PGO · >1.00× means PGO is faster)",
    });
    B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.host), 0.25);
    addGroupedVbars(
      p,
      source,
      [
        { field: "gb_bipartite", label: "GBench Bipartite 32,769 Solve", color: B.css("blue"), bottom: 0.72, unitLabel: "Speedup (×)", hoverFmt: "0.000" },
        { field: "gb_fastrange", label: "GBench FastRange 32,769 Solve (1.70× nv4!)", color: B.css("green"), bottom: 0.72, unitLabel: "Speedup (×)", hoverFmt: "0.000" },
        { field: "gb_pilot_1m", label: "PilotMphf 1M Multi-Core Build", color: B.css("amber"), bottom: 0.72, unitLabel: "Speedup (×)", hoverFmt: "0.000" },
        { field: "gb_cruntime_scalar", label: "CRuntime Scalar Lookup (1.82× spark!)", color: B.css("purple"), bottom: 0.72, unitLabel: "Speedup (×)", hoverFmt: "0.000" },
      ],
      [["Host", "@short_name"], ["Toolchain", "@os_compiler"]]
    );
    B.addSpan(p, "width", 1.0, B.css("red"), "dashed");

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "MSVC /GL /LTCG /USEPROFILE accelerates multi-TU FastRange solving by +70.2% (1.702×) on nv4, while Linux GCC -fprofile-use speculatively devirtualizes CRuntime Vtbl->Index() for +76% to +82% (1.823×) scalar lookup gains on spark & fuse.",
    });
  }

  /* ------------------------------------------------------------------------
     5. Parallel GPU Chm02 1M Phase Speedups & CPU vs. GPU Crossover (Fig 6)
     ------------------------------------------------------------------------ */
  async function renderChm02Crossover(id) {
    const view = B.ctrlVal(id, "view") || "phase_1m";

    if (view === "crossover") {
      const rows = DATA.chm02.crossover_summary;
      const tableSource = B.colSource(rows);
      const columns = [
        { field: "target_label", title: "Host CPU vs. Pure-GPU Target", width: 255, bold: true },
        { field: "cpu_mt_31k_ms", title: "CPU MT 31K (ms)", type: "number", width: 135 },
        { field: "gpu_31k_ms", title: "GPU 31K (ms)", type: "number", width: 120 },
        { field: "cpu_1t_1m_ms", title: "CPU 1T 1M (ms)", type: "number", width: 135 },
        { field: "cpu_mt_1m_ms", title: "CPU MT 1M (ms)", type: "number", width: 135 },
        { field: "gpu_1m_ms", title: "GPU Chm02 1M (ms)", type: "number", width: 150 },
        { field: "gpu_vs_mt_1m_x", title: "1M GPU vs MT (×)", type: "number", width: 140 },
        { field: "cpu_mt_25m_ms", title: "CPU MT 2.5M (ms)", type: "number", width: 145 },
        { field: "gpu_25m_ms", title: "GPU 2.5M (ms)", type: "number", width: 125 },
        { field: "gpu_vs_mt_25m_x", title: "2.5M GPU vs MT (×)", type: "number", width: 150 },
      ];

      const p = B.makeFigure(id, {
        x_axis_type: "log",
        y_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 24000, end: 3200000 }),
        y_range: new Bokeh.Range1d({ start: 1.2, end: 18000 }),
        x_axis_label: "Number of Keys (N: 31K → 2,500,000 · log scale)",
        y_axis_label: "Multi-Attempt Solve Time (ms · log scale · lower is faster)",
      });

      const secSources = [];
      for (const row of rows) {
        const col = colorForKey(row.color_key);
        for (const [kind, dash, lw] of [
          ["CPU All-Core MT Chm01", "dashed", 1.9],
          ["Pure-GPU Chm02", "solid", 2.7],
        ]) {
          const pts = DATA.chm02.crossover_curves.filter((c) => c.host === row.host && c.kind === kind);
          if (!pts.length) continue;
          const cSrc = B.colSource(pts);
          secSources.push(cSrc);
          p.line({
            x: { field: "n" },
            y: { field: "solve_ms" },
            source: cSrc,
            line_color: col,
            line_dash: dash,
            line_width: lw,
            legend_label: `${row.host} · ${kind}`,
          });
          const sc = p.scatter({
            x: { field: "n" },
            y: { field: "solve_ms" },
            source: cSrc,
            marker: kind === "Pure-GPU Chm02" ? "circle" : "triangle",
            size: kind === "Pure-GPU Chm02" ? 8.5 : 7.5,
            fill_color: col,
            line_color: B.css("panel"),
            line_width: 1.1,
            selection_fill_alpha: 1.0,
            selection_line_color: B.css("fg"),
            selection_line_width: 2.3,
            nonselection_fill_alpha: 0.2,
            legend_label: `${row.host} · ${kind}`,
          });
          B.addHover(p, [sc], [
            ["System", "@target_label"],
            ["Solver", "@kind"],
            ["Keys (N)", "@n{0,0}"],
            ["Solve Time", "@solve_ms{0,0.00} ms"],
          ]);
        }
      }
      B.linkSourcesByKey(tableSource, secSources, "host");

      await B.mountLinkedView(id, {
        source: tableSource,
        extraSources: secSources,
        columns,
        plot: p,
        note: "Once graph working sets spill CPU L2 cache (N >= 250K–2.5M), parallel GPU Chm02 frontier peeling overtakes all-core CPUs by 3.0×–12.7×.",
      });
      return;
    }

    const rows = DATA.chm02.phase_1m_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "gpu_label", title: "Host & NVIDIA GPU (N = 1,000,000 Known-Seed)", width: 325, bold: true },
      { field: "old_peel_ms", title: "1ed2404 Peel (ms)", type: "number", width: 145 },
      { field: "new_peel_ms", title: "SOTA Peel (ms)", type: "number", width: 130 },
      { field: "peel_speedup_x", title: "Peel Speedup (×)", type: "number", format: "0,0.0", width: 140 },
      { field: "old_assign_ms", title: "1ed2404 Assign (ms)", type: "number", width: 155 },
      { field: "new_assign_ms", title: "SOTA Assign (ms)", type: "number", width: 140 },
      { field: "assign_speedup_x", title: "Assign Speedup (×)", type: "number", format: "0,0.0", width: 150 },
      { field: "old_total_ms", title: "1ed2404 Total (ms)", type: "number", format: "0,0.0", width: 145 },
      { field: "new_total_ms", title: "SOTA Total (ms)", type: "number", format: "0,0.0", width: 130 },
      { field: "total_speedup_x", title: "Total Speedup (×)", type: "number", format: "0,0.0", width: 140 },
    ];

    const isMs = view === "phase_1m_ms";
    let p;
    if (isMs) {
      p = B.makeFigure(id, {
        y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
        x_range: new Bokeh.Range1d({ start: 0, end: 155 }),
        x_axis_label: "SOTA 1,000,000-Key Single-Graph GPU Kernel Latency (ms · lower is faster)",
        min_border_left: 285,
      });
      B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.gpu_label.split("(")[0].trim()));
      addGroupedHbars(
        p,
        source,
        [
          { field: "new_peel_ms", label: "SOTA CuIsAcyclic Frontier Peel (ms)", color: B.css("cyan"), unitLabel: "Peel (ms)" },
          { field: "new_assign_ms", label: "SOTA CuAssign Reverse Level-Order (ms)", color: B.css("green"), unitLabel: "Assign (ms)" },
        ],
        [["GPU", "@gpu_label"]]
      );
    } else {
      p = B.makeFigure(id, {
        y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
        x_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 1.0, end: 3600 }),
        x_axis_label: "Speedup Ratio over 1ed2404 Serial CUDA at N = 1,000,000 Keys (× · log scale)",
        min_border_left: 285,
      });
      B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.gpu_label.split("(")[0].trim()));
      addGroupedHbars(
        p,
        source,
        [
          { field: "peel_speedup_x", label: "CuIsAcyclic Parallel Frontier Peeling Speedup (×)", color: B.css("blue"), left: 1.0, unitLabel: "Peel Speedup (×)", hoverFmt: "0,0.0" },
          { field: "assign_speedup_x", label: "CuAssign (<<<1,1>>> → Parallel Level-Order) Speedup (×)", color: B.css("amber"), left: 1.0, unitLabel: "Assign Speedup (×)", hoverFmt: "0,0.0" },
          { field: "total_speedup_x", label: "Total Single-Graph Solve Speedup (×)", color: B.css("green"), left: 1.0, unitLabel: "Total Speedup (×)", hoverFmt: "0,0.0" },
        ],
        [["GPU", "@gpu_label"], ["SOTA Total", "@new_total_ms{0.0} ms"]]
      );
    }

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "Compare bolt GB300 pre-PR #133 (107.25 ms CuAssign due to CU_MEM_ATTACH_HOST cross-C2C Grace LPDDR5X reads) against gb200-node post-PR #133 (1.48 ms CuAssign in local HBM3e — 72.5× faster!).",
    });
  }

  /* ------------------------------------------------------------------------
     6. 15-System Lookup Throughput Matrix & JIT Compile-Latency Pareto (Fig 7)
     ------------------------------------------------------------------------ */
  async function renderLookupPareto(id) {
    const view = B.ctrlVal(id, "view") || "tiers_14";
    const rows = DATA.lookup_14;
    const tableSource = B.colSource(rows);

    const columns = [
      { field: "short_name", title: "Host (15-System Fleet)", width: 215, bold: true },
      { field: "native_mkeys", title: "Native C Index() (M/s)", type: "number", format: "0,0.0", width: 155 },
      { field: "rawdog_vec_mkeys", title: "RawDog Scalar/Vec (M/s)", type: "number", format: "0,0.0", width: 170 },
      { field: "llvm_vec_mkeys", title: "LLVM Vector x8/x16 (M/s)", type: "number", format: "0,0.0", width: 175 },
      { field: "rawdog_batch_mkeys", title: "RawDog Index32Batch (M/s)", type: "number", format: "0,0.0", width: 185 },
      { field: "aot_best_mkeys", title: "AOT C++17 / Rust -O3 (M/s)", type: "number", format: "0,0.0", width: 185 },
      { field: "best_ns", title: "Best (ns/key)", type: "number", format: "0.000", width: 110 },
      { field: "rawdog_compile_us", title: "RawDog JIT (µs)", type: "number", format: "0,0.0", width: 125 },
      { field: "llvm_compile_us", title: "LLVM OrcJIT (µs)", type: "number", format: "0,0.0", width: 135 },
      { field: "compile_speedup_x", title: "JIT Compile Speedup (×)", type: "number", format: "0,0.0", width: 165 },
    ];

    if (view === "pareto") {
      const p = B.makeFigure(id, {
        x_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 8, end: 32000 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 1850 }),
        x_axis_label: "In-Process JIT Compile Latency (µs · log scale — left is faster)",
        y_axis_label: "Steady-State Lookup Throughput (Mkeys/s · higher is faster)",
      });

      const groups = [
        ["RawDog Index32Batch (Loop-in-JIT)", "star", 13, "green"],
        ["RawDog Scalar/Vec (x1..x16)", "circle", 8, "blue"],
        ["LLVM OrcJIT (x1..x16)", "triangle", 9, "purple"],
      ];
      const secSources = [];
      for (const [gName, marker, sz, fallbackCk] of groups) {
        const pts = DATA.pareto_points
          .filter((pt) => pt.backend_group === gName)
          .map((pt) => ({ ...pt, pt_color: colorForKey(pt.color_key || fallbackCk) }));
        if (!pts.length) continue;
        const gSrc = B.colSource(pts);
        secSources.push(gSrc);
        const sc = p.scatter({
          x: { field: "compile_us" },
          y: { field: "mkeys_per_sec" },
          source: gSrc,
          marker,
          size: sz,
          fill_color: { field: "pt_color" },
          line_color: B.css("fg"),
          line_width: marker === "star" ? 1.2 : 0.7,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.4,
          nonselection_fill_alpha: 0.18,
          legend_label: gName,
        });
        B.addHover(p, [sc], [
          ["Host", "@short_name"],
          ["Tier", "@backend_group (width=@width)"],
          ["Compile Latency", "@compile_us{0,0.0} µs"],
          ["Throughput", "@mkeys_per_sec{0,0.0} Mkeys/s"],
        ]);
      }
      B.addSpan(p, "height", 100, B.css("green"), "dashed");
      B.linkSourcesByKey(tableSource, secSources, "host");

      await B.mountLinkedView(id, {
        source: tableSource,
        extraSources: secSources,
        columns,
        plot: p,
        note: "Stars in the upper-left Pareto corner are RawDog Index32Batch: compiling in 14–96 µs warm (79×–415× faster than LLVM OrcJIT's 3.5–18.9 ms) while reaching up to 1,673 Mkeys/s (0.598 ns/key).",
      });
      return;
    }

    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_range: new Bokeh.Range1d({ start: 0, end: 1920 }),
      x_axis_label: "Single-Core Lookup Throughput on HologramWorld-31016 (Mkeys/s · Assigned16)",
      min_border_left: 205,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.short_name));
    addGroupedHbars(
      p,
      tableSource,
      [
        { field: "native_mkeys", label: "Native C Vtbl->Index()", color: B.css("slate"), unitLabel: "Native C (M/s)", hoverFmt: "0,0.0" },
        { field: "llvm_vec_mkeys", label: "LLVM Best Vector (x8/x16)", color: B.css("purple"), unitLabel: "LLVM Vec (M/s)", hoverFmt: "0,0.0" },
        { field: "rawdog_batch_mkeys", label: "RawDog Loop-in-JIT Index32Batch", color: B.css("blue"), unitLabel: "RawDog Batch (M/s)", hoverFmt: "0,0.0" },
        { field: "aot_best_mkeys", label: "AOT C++17 / Rust (-O3)", color: B.css("green"), unitLabel: "AOT Best (M/s)", hoverFmt: "0,0.0" },
      ],
      [["Host", "@short_name"], ["Best Latency", "@best_ns{0.000} ns/key"]]
    );

    await B.mountLinkedView(id, {
      source: tableSource,
      columns,
      plot: p,
      tableHeight: 255,
      plotHeight: 505,
      note: "spark and fuse Cortex-X925 cores lead all 15 systems (1,666–1,673 Mkeys/s RawDog Batch, 1,699 Mkeys/s AOT C++17 = 0.59 ns/key), followed by Apple M1 Firestorm (1,522 Mkeys/s), Zen 4 (1,368 Mkeys/s), and Cascade Lake-W Xeon W-2275 (1,082 Mkeys/s).",
    });
  }

  /* ------------------------------------------------------------------------
     6.1 Paired-Silicon OS Twins & 2-Stage Ring Prefetch / PilotMphf (Fig 8)
     ------------------------------------------------------------------------ */
  async function renderTwinsPrefetch(id) {
    const view = B.ctrlVal(id, "view") || "twins";

    if (view === "streaming") {
      const rows = DATA.twins_stream.stream_rows;
      const source = B.colSource(rows);
      const columns = [
        { field: "n", title: "Table Size (N)", type: "number", format: "0,0", width: 135, bold: true },
        { field: "fr_unprefetched_mkeys", title: "FastRange Unprefetched (M/s)", type: "number", format: "0,0.0", width: 205 },
        { field: "fr_prefetch_mkeys", title: "FastRange 2-Stage Prefetch (M/s)", type: "number", format: "0,0.0", width: 220 },
        { field: "std_prefetch_mkeys", title: "Standard CHM Prefetch (M/s)", type: "number", format: "0,0.0", width: 195 },
        { field: "pilot_prefetch_mkeys", title: "8-Bit PilotMphf Prefetch (M/s)", type: "number", format: "0,0.0", width: 205 },
        { field: "prefetch_gain_pct", title: "2-Stage Prefetch Gain (%)", type: "number", format: "+0.0", width: 180 },
      ];

      const p = B.makeFigure(id, {
        x_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 75000, end: 13500000 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 920 }),
        x_axis_label: "Table Size N on nv1 Zen 4 (Shuffled Batch Streaming Queries · log scale)",
        y_axis_label: "Streaming Lookup Throughput (Mkeys/s · higher is faster)",
      });
      const series = [
        { field: "fr_unprefetched_mkeys", label: "FastRange Unprefetched Batch", color: B.css("red"), dash: "dashed" },
        { field: "fr_prefetch_mkeys", label: "FastRange 2-Stage Ring Prefetch (64 lines ahead)", color: B.css("blue"), dash: "solid" },
        { field: "std_prefetch_mkeys", label: "Standard CHM 2-Stage Ring Prefetch", color: B.css("amber"), dash: "solid" },
        { field: "pilot_prefetch_mkeys", label: "8-Bit PilotMphf (~2.62 bpk · L3 Cache-Resident!)", color: B.css("green"), dash: "solid" },
      ];
      for (const s of series) {
        p.line({ x: { field: "n" }, y: { field: s.field }, source, line_color: s.color, line_width: 2.5, line_dash: s.dash, legend_label: s.label });
        const sc = p.scatter({
          x: { field: "n" },
          y: { field: s.field },
          source,
          size: 8.5,
          fill_color: s.color,
          line_color: B.css("panel"),
          line_width: 1.2,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.4,
          nonselection_fill_alpha: 0.2,
          legend_label: s.label,
        });
        B.addHover(p, [sc], [
          ["Keys (N)", "@n_label"],
          ["Mode", s.label],
          ["Throughput", `@${s.field}{0,0.0} Mkeys/s`],
        ]);
      }

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "Crossing N = 1,000,000 (8.01 MiB FastRange), the 32-slot 2-stage software prefetch ring (+109% on nv1: 224 → 467 Mkeys/s) hides L3 latency by keeping 64 random cache lines in flight.",
      });
      return;
    }

    const rows = DATA.twins_stream.twin_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "pair_label", title: "Paired-Silicon OS Twin", width: 255, bold: true },
      { field: "rawdog_31k_mkeys", title: "RawDog Batch 31K (M/s)", type: "number", format: "0,0.0", width: 170 },
      { field: "llvm_31k_mkeys", title: "LLVM Vec 31K (M/s)", type: "number", format: "0,0.0", width: 150 },
      { field: "prefetch_1m_mkeys", title: "1M FastRange Prefetch (M/s)", type: "number", format: "0,0.0", width: 195 },
      { field: "chm_10m_dram_ns", title: "10M CHM 1GB DRAM (ns)", type: "number", width: 170 },
      { field: "pilot_10m_l3_ns", title: "10M Pilot 3.13MiB (ns)", type: "number", width: 165 },
      { field: "pilot_10m_l3_mkeys", title: "10M Pilot Lookup (M/s)", type: "number", format: "0,0.0", width: 170 },
      { field: "pilot_10m_build_mkeys", title: "10M Pilot Build (M/s)", type: "number", width: 160 },
    ];

    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_range: new Bokeh.Range1d({ start: 0, end: 1860 }),
      y_axis_label: "Throughput Across Identical-Silicon Windows vs. Linux Twins (Mkeys/s)",
    });
    B.applyDiscreteTicks(p.xaxis, rows.map((r) => r.pair_label), 0.25);
    addGroupedVbars(
      p,
      source,
      [
        { field: "rawdog_31k_mkeys", label: "RawDog Batch 31K (L1/L2)", color: B.css("blue"), unitLabel: "Throughput (M/s)", hoverFmt: "0,0.0" },
        { field: "llvm_31k_mkeys", label: "LLVM Vector 31K (L1/L2)", color: B.css("purple"), unitLabel: "Throughput (M/s)", hoverFmt: "0,0.0" },
        { field: "prefetch_1m_mkeys", label: "1M FastRange 2-Stage Prefetch", color: B.css("amber"), unitLabel: "Throughput (M/s)", hoverFmt: "0,0.0" },
        { field: "pilot_10m_l3_mkeys", label: "10M PilotMphf Lookup (3.13 MiB L3 — SLAT-Immune!)", color: B.css("green"), unitLabel: "Throughput (M/s)", hoverFmt: "0,0.0" },
      ],
      [
        ["Host & OS", "@pair_label"],
        ["10M 1GB CHM DRAM Latency", "@chm_10m_dram_ns{0.00} ns/key"],
        ["10M 3.13MiB Pilot Latency", "@pilot_10m_l3_ns{0.00} ns/key"],
      ]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "On 10M-key (~1 GB) DRAM CHM, WSL2 nested 2D SLAT page walks double bolt-wsl2 latency vs bare-metal bolt (45.08 vs 22.72 ns/key). Compressing 10M keys into 3.13 MiB PilotMphf eliminates TLB misses completely: both bolt and bolt-wsl2 run at an identical 4.40 ns/key (227.3 Mkeys/s, 10.2× WSL2 speedup)!",
    });
  }

  /* ------------------------------------------------------------------------
     6.2 GB10 Cortex-X925 vs Cortex-A725 & spark/fuse Parity (Fig 9 + Table)
     ------------------------------------------------------------------------ */
  async function renderGb10Hetero(id) {
    const view = B.ctrlVal(id, "view") || "parity";

    if (view === "cluster_20t") {
      const rows = DATA.gb10_hetero.cluster_table;
      const tableSource = B.colSource(rows);
      const columns = [
        { field: "cluster_label", title: "Pinned GB10 Core Cluster (spark & fuse Twins)", width: 315, bold: true },
        { field: "min_threads", title: "Min T", type: "number", format: "0", width: 70 },
        { field: "max_threads", title: "Max T", type: "number", format: "0", width: 70 },
        { field: "start_mkeys", title: "Start (Mkeys/s)", type: "number", width: 135 },
        { field: "peak_mkeys", title: "Peak 10M Build (Mkeys/s)", type: "number", width: 185 },
        { field: "best_ms", title: "Best 10M Time (ms)", type: "number", format: "0,0.0", width: 155 },
      ];

      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: 0.4, end: 21.0 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 80 }),
        x_axis_label: "Pinned Worker Threads on NVIDIA GB10 (10× X925 + 10× A725)",
        y_axis_label: "10M-Key PilotMphf Build Throughput (Mkeys/s)",
      });
      const secSources = [];
      for (const row of rows) {
        const pts = DATA.gb10_hetero.cluster_curves.filter((c) => c.cluster_id === row.cluster_id);
        if (!pts.length) continue;
        const col = colorForKey(row.color_key);
        const isFuse = row.cluster_id.startsWith("fuse_");
        const cSrc = B.colSource(pts);
        secSources.push(cSrc);
        p.line({
          x: { field: "threads" },
          y: { field: "mkeys_per_sec" },
          source: cSrc,
          line_color: col,
          line_width: isFuse ? 1.8 : 2.5,
          line_dash: isFuse ? "dashed" : "solid",
          legend_label: row.cluster_label,
        });
        const sc = p.scatter({
          x: { field: "threads" },
          y: { field: "mkeys_per_sec" },
          source: cSrc,
          size: 8,
          fill_color: col,
          line_color: B.css("panel"),
          line_width: 1.1,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.3,
          nonselection_fill_alpha: 0.2,
          legend_label: row.cluster_label,
        });
        B.addHover(p, [sc], [
          ["Cluster", "@cluster_label"],
          ["Pinned Threads", "@threads{0}"],
          ["Throughput", "@mkeys_per_sec{0.00} Mkeys/s"],
          ["Build Time", "@solve_ms{0,0.0} ms"],
        ]);
      }
      B.addSpan(p, "height", 12, B.css("red"), "dotted");
      B.linkSourcesByKey(tableSource, secSources, "cluster_id");

      await B.mountLinkedView(id, {
        source: tableSource,
        extraSources: secSources,
        columns,
        plot: p,
        note: "Notice the 10T → 12T hybrid straggler dip (55.8 → 51.1 Mkeys/s) when 2 slower A725 cores claim tail shards, before all 20 hybrid cores surge to 70.2–71.1 Mkeys/s (140.7 ms — matching 72-core server Grace!).",
      });
      return;
    }

    const rows = DATA.gb10_hetero.parity_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "workload", title: "Workload & Cache Residency Regime", width: 325, bold: true },
      { field: "spark_x925_mkeys", title: "spark X925 (M/s)", type: "number", format: "0,0.0", width: 140 },
      { field: "fuse_x925_mkeys", title: "fuse X925 (M/s)", type: "number", format: "0,0.0", width: 135 },
      { field: "spark_a725_mkeys", title: "spark A725 (M/s)", type: "number", format: "0,0.0", width: 140 },
      { field: "fuse_a725_mkeys", title: "fuse A725 (M/s)", type: "number", format: "0,0.0", width: 135 },
      { field: "box_delta_pct", title: "fuse vs spark (%)", type: "number", format: "+0.00", width: 135 },
      { field: "x925_vs_a725_x", title: "X925 / A725 (×)", type: "number", width: 130 },
    ];

    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_range: new Bokeh.Range1d({ start: 0, end: 1880 }),
      x_axis_label: "Pinned Single-Core Lookup Throughput on spark & fuse (Mkeys/s)",
      min_border_left: 295,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.workload));
    addGroupedHbars(
      p,
      source,
      [
        { field: "spark_x925_mkeys", label: "spark Cortex-X925 (3.90 GHz, 2 MiB L2)", color: B.css("cyan"), unitLabel: "spark X925 (M/s)", hoverFmt: "0,0.0" },
        { field: "fuse_x925_mkeys", label: "fuse Cortex-X925 (Twin Hardware Check)", color: B.css("blue"), unitLabel: "fuse X925 (M/s)", hoverFmt: "0,0.0" },
        { field: "spark_a725_mkeys", label: "spark Cortex-A725 (2.81 GHz, 512 KiB L2)", color: B.css("amber"), unitLabel: "spark A725 (M/s)", hoverFmt: "0,0.0" },
        { field: "fuse_a725_mkeys", label: "fuse Cortex-A725 (Twin Hardware Check)", color: B.css("coral"), unitLabel: "fuse A725 (M/s)", hoverFmt: "0,0.0" },
      ],
      [
        ["Workload", "@workload"],
        ["X925 / A725 Speedup", "@x925_vs_a725_x{0.00}×"],
        ["Box-to-Box Delta", "@box_delta_pct{+0.00}%"],
      ]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      tableHeight: 235,
      plotHeight: 455,
      note: "At 31K keys (62 KiB, fits both L2s), X925 leads A725 by 1.70×–2.12×. At 100K keys (800 KiB), the table stays inside X925's 2 MiB private L2 (>1.1 Gkeys/s) while spilling A725's 512 KiB L2 (3.09×–3.65× gap!).",
    });
  }

  /* ------------------------------------------------------------------------
     7.1 & 7.3 Seven-GPU Small (14K) & Medium (56K) Runtime + Downsize/Sector (Fig 10)
     ------------------------------------------------------------------------ */
  const GPU_SHORT = [
    "RTX A6000 (leopard · SM 8.6)",
    "Dual GB10 (spark/fuse · SM 12.1)",
    "RTX 5080 (nv1 · SM 12.0)",
    "RTX 5090 (viper · SM 12.0)",
    "RTX PRO 6000 (bolt-wsl2 · SM 12.0)",
    "GB300 (bolt-wsl2 · SM 10.3)",
  ];
  const GPU_AXIS = [
    "RTX A6000 (SM 8.6)",
    "Dual GB10 (SM 12.1)",
    "RTX 5080 (SM 12.0)",
    "RTX 5090 (SM 12.0)",
    "RTX PRO 6000 (SM 12.0)",
    "GB300 (SM 10.3)",
  ];

  async function renderGpuSmallMed(id) {
    const view = B.ctrlVal(id, "view") || "small_14k";
    const rt = DATA.gpu_runtime;

    if (view === "downsize_sector") {
      const e5 = rt.exp5_downsize_and_sector_predicate;
      const g = e5.downsize_gb300_inreg;
      const r = e5.downsize_rtxpro6000_gmem;
      const hs = e5.hot_sector_predicate_200k;
      const rows = [
        {
          experiment: "64b Downsize: Legacy 32-Iter while(bitmap)",
          pr: "Baseline",
          gb300_gkeys: g.while_bitmap_32iter,
          pro6000_gkeys: r.while_bitmap_32iter,
          gain_pct: 0.0,
        },
        {
          experiment: "64b Downsize: 6-Stage Parallel-Prefix PEXT",
          pr: "PR #135",
          gb300_gkeys: g.log6_pext,
          pro6000_gkeys: r.log6_pext,
          gain_pct: Number((((g.log6_pext / g.while_bitmap_32iter) - 1.0) * 100.0).toFixed(1)),
        },
        {
          experiment: "64b Downsize: Compile-Time Contiguous Bit-Run",
          pr: "PR #135",
          gb300_gkeys: g.bitrun_extract_2runs,
          pro6000_gkeys: r.bitrun_extract_2runs,
          gain_pct: Number((((g.bitrun_extract_2runs / g.while_bitmap_32iter) - 1.0) * 100.0).toFixed(1)),
        },
        {
          experiment: "200K Hot-2048: Worst 32B-Sector Graph",
          pr: "Unranked",
          gb300_gkeys: hs.gb300_worst_sector,
          pro6000_gkeys: hs.rtxpro6000_worst_sector,
          gain_pct: 0.0,
        },
        {
          experiment: "200K Hot-2048: Best 32B-Sector Graph (MaxAssignedPerGpuSectorScore)",
          pr: "PR #137",
          gb300_gkeys: hs.gb300_best_sector_interleaved,
          pro6000_gkeys: hs.rtxpro6000_best_sector,
          gain_pct: Number((((hs.gb300_best_sector_interleaved / hs.gb300_worst_sector) - 1.0) * 100.0).toFixed(1)),
        },
      ];
      const source = B.colSource(rows);
      const columns = [
        { field: "experiment", title: "Microarchitectural Experiment", width: 390, bold: true },
        { field: "pr", title: "PR", width: 95 },
        { field: "gb300_gkeys", title: "GB300 SM 10.3 (Gkeys/s)", type: "number", width: 180 },
        { field: "pro6000_gkeys", title: "RTX PRO 6000 SM 12.0 (Gkeys/s)", type: "number", width: 215 },
        { field: "gain_pct", title: "GB300 Gain (%)", type: "number", format: "+0.0", width: 130 },
      ];
      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 365 }),
        y_axis_label: "Device Lookup Throughput (Gkeys/s)",
      });
      B.applyDiscreteTicks(p.xaxis, [
        "while(bitmap)",
        "6-Stage Log6 (#135)",
        "Bit-Run (#135)",
        "Worst 32B Sector",
        "Best 32B Sector (#137)",
      ]);
      addGroupedVbars(
        p,
        source,
        [
          { field: "gb300_gkeys", label: "NVIDIA GB300 (SM 10.3)", color: B.css("green"), unitLabel: "GB300 (Gkeys/s)" },
          { field: "pro6000_gkeys", label: "RTX PRO 6000 Blackwell (SM 12.0)", color: B.css("blue"), unitLabel: "PRO 6000 (Gkeys/s)" },
        ],
        [["Experiment", "@experiment"], ["PR", "@pr"]]
      );

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "PR #135's compile-time contiguous bit-run downsizing hits 326.08 Gkeys/s (+36.3% on GB300, matching raw 32-bit keys!), and PR #137's 32-byte GPU sector locality predicate boosts skewed hot-subset lookups by +30.8% on GB300 and +12.0% on RTX PRO 6000.",
      });
      return;
    }

    if (view === "medium_56k") {
      const e2 = rt.exp2_medium_256kb_gkeys_s;
      const rows = rt.gpus.map((g, i) => ({
        gpu_name: GPU_SHORT[i],
        smem_kb: g.max_smem_kb,
        dsmem_4cta: e2.cluster_4cta_dsmem[i],
        direct_l2: e2.direct_l2_ldg[i],
        pilot_64b_nvrtc: e2.nvrtc_pilot_full64_smem[i],
        pilot_32b_smem: e2.pilot_1cta_smem[i],
        pilot_vs_l2_x: e2.pilot_1cta_smem[i] / e2.direct_l2_ldg[i],
        pilot_vs_dsmem_x: e2.cluster_4cta_dsmem[i] ? e2.pilot_1cta_smem[i] / e2.cluster_4cta_dsmem[i] : null,
      }));
      const source = B.colSource(rows);
      const columns = [
        { field: "gpu_name", title: "GPU Platform", width: 225, bold: true },
        { field: "smem_kb", title: "1-CTA smem (KiB)", type: "number", format: "0,0", width: 125 },
        { field: "dsmem_4cta", title: "4-CTA Cluster DSMEM (G/s)", type: "number", width: 185 },
        { field: "direct_l2", title: "Direct L2 __ldg CHM01 (G/s)", type: "number", width: 185 },
        { field: "pilot_64b_nvrtc", title: "PilotMphf Full-64b NVRTC (G/s)", type: "number", width: 205 },
        { field: "pilot_32b_smem", title: "PilotMphf 1-CTA smem (G/s)", type: "number", width: 185 },
        { field: "pilot_vs_l2_x", title: "Pilot vs L2 (×)", type: "number", width: 120 },
      ];
      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 258 }),
        y_axis_label: "Medium-Table (N = 56,000) Lookup Throughput (Gkeys/s)",
      });
      B.applyDiscreteTicks(p.xaxis, GPU_AXIS);
      addGroupedVbars(
        p,
        source,
        [
          { field: "dsmem_4cta", label: "4-CTA Cluster DSMEM (256 KiB sharded · 4.5x–6.7x slower!)", color: B.css("red"), unitLabel: "Throughput (Gkeys/s)" },
          { field: "direct_l2", label: "Direct L2 __ldg (230–256 KiB CHM01)", color: B.css("amber"), unitLabel: "Throughput (Gkeys/s)" },
          { field: "pilot_64b_nvrtc", label: "Full-64b NVRTC PilotMphf in 1-CTA smem (17.4 KiB, #136)", color: B.css("blue"), unitLabel: "Throughput (Gkeys/s)" },
          { field: "pilot_32b_smem", label: "32b PilotMphf in 1-CTA smem (#136)", color: B.css("green"), unitLabel: "Throughput (Gkeys/s)" },
        ],
        [["GPU", "@gpu_name"]]
      );

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "4-CTA Thread Block Cluster DSMEM loses 4.5×–6.7× under uniform random probes because 75% of loads cross remote CTA links. PR #136 compresses all 56,000 keys into 17.40 KiB PilotMphf inside 1-CTA __shared__ memory (up to 177.3 Gkeys/s on RTX 5090 & 224.7 Gkeys/s on GB300).",
      });
      return;
    }

    const e1 = rt.exp1_small_64kb_gkeys_s;
    const rows = rt.gpus.map((g, i) => ({
      gpu_name: GPU_SHORT[i],
      const_64kb: e1.constant_64kb[i],
      strided_64b: e1.thread_strided_64b[i],
      striped_mlp_64b: e1.warp_striped_mlp_64b[i],
      pilot_smem_64b: e1.nvrtc_pilot_smem_64b[i],
      inreg_ldg_32b: e1.fused_inreg_ldg_32b[i],
      inreg_smem_32b: e1.fused_inreg_smem_32b[i],
      const_slowdown_x: e1.warp_striped_mlp_64b[i] / e1.constant_64kb[i],
    }));
    const source = B.colSource(rows);
    const columns = [
      { field: "gpu_name", title: "GPU Platform", width: 220, bold: true },
      { field: "const_64kb", title: "__constant__ 64KB (G/s)", type: "number", width: 160 },
      { field: "strided_64b", title: "Thread-Strided 64b (G/s)", type: "number", width: 165 },
      { field: "striped_mlp_64b", title: "Warp-Striped MLP+BitRun (G/s)", type: "number", width: 195 },
      { field: "pilot_smem_64b", title: "PilotMphf 4.35KB smem (G/s)", type: "number", width: 185 },
      { field: "inreg_ldg_32b", title: "Fused In-Reg __ldg (G/s)", type: "number", width: 175 },
      { field: "inreg_smem_32b", title: "Fused CTA __shared__ (G/s)", type: "number", width: 185 },
      { field: "const_slowdown_x", title: "__constant__ Collapse (×)", type: "number", format: "0.0", width: 165 },
    ];

    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_axis_type: "log",
      y_range: new Bokeh.Range1d({ start: 0.8, end: 1650 }),
      y_axis_label: "Small-Table (N = 14,000, <= 64 KiB) Throughput (Gkeys/s · log scale)",
    });
    B.applyDiscreteTicks(p.xaxis, GPU_AXIS);
    addGroupedVbars(
      p,
      source,
      [
        { field: "const_64kb", label: "__constant__ 64 KiB (Serialized · 122.8× collapse on GB300!)", color: B.css("red"), bottom: 0.8, unitLabel: "Throughput (Gkeys/s)" },
        { field: "strided_64b", label: "Thread-Strided GMEM + while(bitmap) (64b I/O)", color: B.css("slate"), bottom: 0.8, unitLabel: "Throughput (Gkeys/s)" },
        { field: "striped_mlp_64b", label: "Warp-Striped + Hoisted MLP=8 + BitRun (#135, 64b I/O)", color: B.css("blue"), bottom: 0.8, unitLabel: "Throughput (Gkeys/s)" },
        { field: "pilot_smem_64b", label: "PilotMphf (4.35 KiB) in 1-CTA smem (#136, 64b I/O)", color: B.css("teal"), bottom: 0.8, unitLabel: "Throughput (Gkeys/s)" },
        { field: "inreg_smem_32b", label: "Fused In-Register 32-Bank CTA __shared__ (#135, up to 888 G/s)", color: B.css("green"), bottom: 0.8, unitLabel: "Throughput (Gkeys/s)" },
      ],
      [["GPU", "@gpu_name"]]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "Never place random-access lookup tables in __constant__ memory (collapses to 1.80 Gkeys/s = 122.8× slower on GB300). Persistent-wave 32-bank CTA __shared__ memory (#135) reaches 888.02 Gkeys/s on RTX PRO 6000 and 854.93 Gkeys/s on RTX 5090.",
    });
  }

  /* ------------------------------------------------------------------------
     7.2 Seven-GPU L2 Persistence (32 MiB) & Beyond-L2 (24M Keys) (Fig 11)
     ------------------------------------------------------------------------ */
  async function renderGpuBeyondL2(id) {
    const view = B.ctrlVal(id, "view") || "beyond_24m";
    const rt = DATA.gpu_runtime;

    if (view === "l2_persist") {
      const e3 = rt.exp3_l2_persist_32mb_gkeys_s;
      const rows = rt.gpus.map((g, i) => ({
        gpu_name: GPU_SHORT[i],
        l2_cap: `${g.l2_mb} / ${g.l2_persist_max_mb} MiB`,
        unpinned_gkeys: e3.unpinned_after_128mb_flush[i],
        pinned_gkeys: e3.l2_pinned_stream_io[i],
        nvrtc_off: e3.nvrtc_unpinned_32mb[i],
        nvrtc_auto: e3.nvrtc_auto_persist_32mb[i],
        speedup_x: e3.l2_pinned_stream_io[i] / e3.unpinned_after_128mb_flush[i],
      }));
      const source = B.colSource(rows);
      const columns = [
        { field: "gpu_name", title: "GPU Platform", width: 225, bold: true },
        { field: "l2_cap", title: "L2 / Max Persist", width: 140 },
        { field: "unpinned_gkeys", title: "Unpinned After 128MiB Flush (G/s)", type: "number", width: 215 },
        { field: "pinned_gkeys", title: "Guarded L2 Window + .cs (G/s)", type: "number", width: 205 },
        { field: "nvrtc_off", title: "NVRTC Unpinned (G/s)", type: "number", width: 155 },
        { field: "nvrtc_auto", title: "NVRTC --l2-persist auto (G/s)", type: "number", width: 195 },
        { field: "speedup_x", title: "Speedup (×)", type: "number", width: 110 },
      ];
      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 76 }),
        y_axis_label: "1.9M-Key (32 MiB Table) Throughput After 128 MiB Eviction Flush (Gkeys/s)",
      });
      B.applyDiscreteTicks(p.xaxis, GPU_AXIS);
      addGroupedVbars(
        p,
        source,
        [
          { field: "unpinned_gkeys", label: "Unpinned L2 (After 128 MiB Streaming Eviction Flush)", color: B.css("slate"), unitLabel: "Throughput (Gkeys/s)" },
          { field: "pinned_gkeys", label: "Guarded AccessPolicyWindow + .cs Stream I/O (#139)", color: B.css("cyan"), unitLabel: "Throughput (Gkeys/s)" },
          { field: "nvrtc_auto", label: "Production NVRTC --l2-persist auto (#139)", color: B.css("green"), unitLabel: "Throughput (Gkeys/s)" },
        ],
        [["GPU", "@gpu_name"], ["L2 / Persist", "@l2_cap"]]
      );

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "PR #139's --l2-persist auto --stream-io delivers 1.73×–2.65× higher multi-tenant throughput on discrete GDDR7 SM 12.0 GPUs while keeping RTX A6000 (6 MiB L2; active @ 4 MiB -> 28.5 G/s) and GB10 (24 MiB L2) safely unthrottled at 32 MiB.",
      });
      return;
    }

    const e4 = rt.exp4_beyond_l2_24m_gkeys_s;
    const rows = rt.gpus.map((g, i) => ({
      gpu_name: GPU_SHORT[i],
      l2_mb: g.l2_mb,
      mono_chm32: e4.monolithic_chm32_208mb[i],
      sharded_chm8: e4.cacheline_chm8_115mb[i],
      twophase_smem: e4.twophase_smem_coalesced[i],
      pilot_nvrtc_64b: e4.nvrtc_pilot_24m_full64[i],
      pilot_peak: e4.pilot_mphf_direct[i],
      twophase_x: e4.twophase_smem_coalesced[i] / e4.monolithic_chm32_208mb[i],
      pilot_x: e4.pilot_mphf_direct[i] / e4.monolithic_chm32_208mb[i],
    }));
    const source = B.colSource(rows);
    const columns = [
      { field: "gpu_name", title: "GPU Platform", width: 225, bold: true },
      { field: "l2_mb", title: "L2 (MiB)", type: "number", format: "0,0.0", width: 85 },
      { field: "mono_chm32", title: "208MiB Monolithic CHM32 (G/s)", type: "number", width: 205 },
      { field: "sharded_chm8", title: "128B Sharded Assigned8 (G/s)", type: "number", width: 195 },
      { field: "twophase_smem", title: "Two-Phase CTA smem (#139, G/s)", type: "number", width: 205 },
      { field: "pilot_nvrtc_64b", title: "PilotMphf Full-64b NVRTC (G/s)", type: "number", width: 205 },
      { field: "pilot_peak", title: "PilotMphf 7.49MiB L2 (#136, G/s)", type: "number", width: 210 },
      { field: "pilot_x", title: "Pilot Speedup (×)", type: "number", width: 130 },
    ];

    const isLog = view === "beyond_24m_log";
    const bot = isLog ? 0.6 : 0;
    const p = B.makeFigure(id, {
      x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
      y_axis_type: isLog ? "log" : "linear",
      y_range: new Bokeh.Range1d({ start: isLog ? 0.6 : 0, end: isLog ? 310 : 230 }),
      y_axis_label: `Beyond-L2 (N = 24,000,000) Lookup Throughput (Gkeys/s${isLog ? " · log" : ""})`,
    });
    B.applyDiscreteTicks(p.xaxis, GPU_AXIS);
    addGroupedVbars(
      p,
      source,
      [
        { field: "mono_chm32", label: "Monolithic CHM32 (208 MiB · Spills All L2s)", color: B.css("slate"), bottom: bot, unitLabel: "Throughput (Gkeys/s)" },
        { field: "sharded_chm8", label: "128B Cache-Line Sharded Assigned8 (115 MiB)", color: B.css("amber"), bottom: bot, unitLabel: "Throughput (Gkeys/s)" },
        { field: "twophase_smem", label: "Two-Phase CTA smem Coalesced Gather (#139 · 3.05x–4.15x)", color: B.css("purple"), bottom: bot, unitLabel: "Throughput (Gkeys/s)" },
        { field: "pilot_peak", label: "8-Bit PilotMphf on CUDA (7.49 MiB · 100% L2-Resident, #136)", color: B.css("green"), bottom: bot, unitLabel: "Throughput (Gkeys/s)" },
      ],
      [["GPU", "@gpu_name"], ["Pilot Speedup", "@pilot_x{0.00}×"]]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "Compressing 24,000,000 full-width 64-bit keys into 7.49 MiB PilotMphf (#136) fits 100% inside L2 on every GPU—sustaining 203.13 Gkeys/s (0.0049 ns/key!) on GB300 and 12.3×–14.9× speedups on GB10.",
    });
  }

  /* ------------------------------------------------------------------------
     8.1 Wave 2 Pure-Device Chm02 (10M in 899 ms) & 224T PilotMphf (Fig 12)
     ------------------------------------------------------------------------ */
  async function renderWave2Datacenter(id) {
    const view = B.ctrlVal(id, "view") || "chm02_10m";
    const rows = DATA.chm02.wave2_rows;
    const tableSource = B.colSource(rows);

    const columns = [
      { field: "system_label", title: "Wave 2 System Target", width: 295, bold: true },
      { field: "ms_31k", title: "31K Holo Chm02 (ms)", type: "number", width: 150 },
      { field: "ms_1m_and", title: "1M And Chm02 (ms)", type: "number", width: 145 },
      { field: "ms_1m_fr", title: "1M Key-0 FastRange (ms)", type: "number", width: 175 },
      { field: "ms_10m_fr", title: "10M Key-0 FastRange (ms)", type: "number", width: 185 },
      { field: "peel_1m_ms", title: "1M Peel (ms)", type: "number", width: 110 },
      { field: "assign_1m_ms", title: "1M Assign (ms)", type: "number", width: 120 },
      { field: "cpu_vs_gpu_1m_x", title: "1M CPU/GPU (×)", type: "number", width: 130 },
      { field: "pilot_10m_c0", title: "10M Pilot c=0 (M/s)", type: "number", format: "0,0.0", width: 150 },
      { field: "pilot_10m_peak", title: "10M Pilot Peak (M/s)", type: "number", format: "0,0.0", width: 155 },
      { field: "pilot_50m_s", title: "50M Pilot (s)", type: "number", width: 110 },
    ];

    if (view === "pilot_224t") {
      const pHosts = ["gb200-node", "b200-node", "nv1", "bolt-wsl2", "spark", "viper", "leopard"];
      const pRows = DATA.pilot_scaling.summary_rows.filter((r) => pHosts.includes(r.host));
      const pTableSrc = B.colSource(pRows);
      const pCols = [
        { field: "short_name", title: "System Target (20T → 224T)", width: 235, bold: true },
        { field: "logical_threads", title: "Logical Threads", type: "number", format: "0,0", width: 125 },
        { field: "m10_1t", title: "10M 1T (M/s)", type: "number", width: 115 },
        { field: "m10_c0", title: "10M Auto c=0 (M/s)", type: "number", width: 155 },
        { field: "m10_peak", title: "10M Peak (M/s)", type: "number", width: 135 },
        { field: "best_10m_ms", title: "10M Best (ms)", type: "number", format: "0,0.0", width: 120 },
        { field: "best_50m_s", title: "50M Build (s)", type: "number", width: 115 },
      ];
      const p = B.makeFigure(id, {
        x_axis_type: "log",
        x_range: new Bokeh.Range1d({ start: 0.85, end: 270 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 148 }),
        x_axis_label: "Worker Threads (log scale: 1 → 224 Threads)",
        y_axis_label: "10M-Key PilotMphf Build Throughput (Mkeys/s)",
      });
      const secSources = [];
      for (const row of pRows) {
        const pts = DATA.pilot_scaling.curves_10m.filter((c) => c.host === row.host);
        if (!pts.length) continue;
        const col = colorForKey(row.color_key);
        const cSrc = B.colSource(pts);
        secSources.push(cSrc);
        p.line({ x: { field: "threads" }, y: { field: "mkeys_per_sec" }, source: cSrc, line_color: col, line_width: 2.4, legend_label: row.short_name });
        const sc = p.scatter({
          x: { field: "threads" },
          y: { field: "mkeys_per_sec" },
          source: cSrc,
          size: 8.5,
          fill_color: col,
          line_color: B.css("panel"),
          line_width: 1.1,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.3,
          nonselection_fill_alpha: 0.2,
          legend_label: row.short_name,
        });
        B.addHover(p, [sc], [
          ["System", "@short_name"],
          ["Threads", "@threads{0,0}"],
          ["Throughput", "@mkeys_per_sec{0.00} Mkeys/s"],
          ["Build Time", "@solve_ms{0,0.0} ms"],
        ]);
      }
      B.addSpan(p, "height", 64, B.css("red"), "dashed");
      B.linkSourcesByKey(pTableSrc, secSources, "host");

      await B.mountLinkedView(id, {
        source: pTableSrc,
        extraSources: secSources,
        columns: pCols,
        plot: p,
        note: "PR #129's 64-worker auto-cap (dashed red line) captures 96.9% of peak on 144C gb200-node (126.1 / 130.2 Mkeys/s, 6.25 s @ 50M) and 99.0% of peak on 224T b200-node (106.8 / 107.9 Mkeys/s) out of the box.",
      });
      return;
    }

    const p = B.makeFigure(id, {
      x_axis_type: "log",
      y_axis_type: "log",
      x_range: new Bokeh.Range1d({ start: 24000, end: 13500000 }),
      y_range: new Bokeh.Range1d({ start: 1.0, end: 14000 }),
      x_axis_label: "Number of Keys (N: 31,016 → 10,000,000 · log scale)",
      y_axis_label: "Post-PR #133 Pure-Device CUDA Chm02 Solve Latency (ms · log scale)",
    });

    const secSources = [];
    for (const row of rows) {
      const col = colorForKey(row.color_key);
      for (const [mKey, dash, lw, suffix] of [
        ["Key0_FastRange", "solid", 2.6, "Key-0 FastRange"],
        ["Standard_And", "dashed", 1.9, "Standard And"],
      ]) {
        const pts = DATA.chm02.wave2_curves.filter((c) => c.host === row.host && c.mode === mKey);
        if (!pts.length) continue;
        const cSrc = B.colSource(pts);
        secSources.push(cSrc);
        p.line({ x: { field: "n" }, y: { field: "solve_ms" }, source: cSrc, line_color: col, line_dash: dash, line_width: lw, legend_label: `${row.host} [${suffix}]` });
        const sc = p.scatter({
          x: { field: "n" },
          y: { field: "solve_ms" },
          source: cSrc,
          marker: mKey === "Key0_FastRange" ? "circle" : "diamond",
          size: mKey === "Key0_FastRange" ? 8.5 : 7.5,
          fill_color: col,
          line_color: B.css("panel"),
          line_width: 1.1,
          selection_fill_alpha: 1.0,
          selection_line_color: B.css("fg"),
          selection_line_width: 2.3,
          nonselection_fill_alpha: 0.2,
          legend_label: `${row.host} [${suffix}]`,
        });
        B.addHover(p, [sc], [
          ["System", "@system_label"],
          ["Mode", suffix],
          ["Keys (N)", "@n{0,0}"],
          ["Solve Latency", "@solve_ms{0,0.00} ms"],
        ]);
      }
    }
    const orinCpuPts = DATA.chm02.wave2_curves.filter((c) => c.mode === "Orin_CPU_6T");
    if (orinCpuPts.length) {
      const ocSrc = B.colSource(orinCpuPts);
      secSources.push(ocSrc);
      p.line({ x: { field: "n" }, y: { field: "solve_ms" }, source: ocSrc, line_color: B.css("red"), line_dash: "dotted", line_width: 2.1, legend_label: "orin [All 6× Cortex-A78AE CPU Cores Chm01]" });
      const osc = p.scatter({
        x: { field: "n" },
        y: { field: "solve_ms" },
        source: ocSrc,
        marker: "triangle",
        size: 8,
        fill_color: B.css("red"),
        line_color: B.css("panel"),
        line_width: 1.1,
        selection_fill_alpha: 1.0,
        selection_line_color: B.css("fg"),
        selection_line_width: 2.3,
        nonselection_fill_alpha: 0.2,
        legend_label: "orin [All 6× Cortex-A78AE CPU Cores Chm01]",
      });
      B.addHover(p, [osc], [
        ["System", "@system_label"],
        ["Keys (N)", "@n{0,0}"],
        ["CPU 6T Solve", "@solve_ms{0,0.00} ms"],
      ]);
    }
    B.addSpan(p, "width", 1000.0, B.css("red"), "dotted");
    B.linkSourcesByKey(tableSource, secSources, "host");

    await B.mountLinkedView(id, {
      source: tableSource,
      extraSources: secSources,
      columns,
      plot: p,
      note: "PR #133 pure-device Chm02 + 900 GB/s NVLink-C2C solves 1,000,000 Key-0 FastRange keys in 18.53 ms (1.48 ms CuAssign!) and breaks the 1-second barrier at 10,000,000 keys (898.98 ms) on gb200-node—2.14×–2.51× faster than PCIe B200 / RTX 5090.",
    });
  }

  /* ------------------------------------------------------------------------
     8.2 & 8.3 ARMv9 SVE2 BEXT (#138) & Homelab Edge (Pi 5 & Orin 8GB) (Fig 13)
     ------------------------------------------------------------------------ */
  async function renderSve2Edge(id) {
    const view = B.ctrlVal(id, "view") || "sve2_bext";

    if (view === "edge_pi_orin") {
      const rows = DATA.sve2_edge.edge_rows;
      const source = B.colSource(rows);
      const columns = [
        { field: "tier", title: "Single-Core Lookup Execution Tier", width: 275, bold: true },
        { field: "pi_mkeys", title: "Pi 5 Gateway 1T (M/s)", type: "number", format: "0,0.0", width: 170 },
        { field: "pi_ns", title: "Pi 5 (ns/key)", type: "number", width: 120 },
        { field: "orin_mkeys", title: "Jetson Orin 8GB (M/s)", type: "number", format: "0,0.0", width: 175 },
        { field: "orin_ns", title: "Orin (ns/key)", type: "number", width: 120 },
        { field: "note", title: "Edge Memory & Compilation Profile", width: 280 },
      ];
      const p = B.makeFigure(id, {
        x_range: new Bokeh.Range1d({ start: -0.55, end: rows.length - 0.45 }),
        y_range: new Bokeh.Range1d({ start: 0, end: 495 }),
        y_axis_label: "Single-Core Edge Lookup Throughput (Mkeys/s)",
      });
      B.applyDiscreteTicks(p.xaxis, [
        "Native C (31K)",
        "RawDog x16",
        "LLVM x16",
        "RawDog Batch",
        "AOT C++17 -O3",
        "Large CHM DRAM",
        "PilotMphf (2.6 bpk!)",
      ], 0.25);
      addGroupedVbars(
        p,
        source,
        [
          { field: "pi_mkeys", label: "pi: Raspberry Pi 5 Live Gateway (1T Cortex-A76, 500K Large)", color: B.css("coral"), unitLabel: "Pi 5 (Mkeys/s)", hoverFmt: "0,0.0" },
          { field: "orin_mkeys", label: "orin: Jetson Orin Nano Super 8GB (Cortex-A78AE, 1M Large)", color: B.css("amber"), unitLabel: "Orin 8GB (Mkeys/s)", hoverFmt: "0,0.0" },
        ],
        [["Tier", "@tier"], ["Profile", "@note"]]
      );

      await B.mountLinkedView(id, {
        source,
        columns,
        plot: p,
        note: "On 8 GB Jetson Orin (>6.23 GiB MemAvailable free, 0 swap), 1M-key PilotMphf (327 KiB) stays L2/L3-resident and runs 2.95× faster than DRAM-spilling CHM (95.1 vs 32.3 Mkeys/s). On our live Pi 5 gateway (0 builds, /dev/shm), 1-core AOT/RawDog Batch hits 413–430 Mkeys/s.",
      });
      return;
    }

    const rows = DATA.sve2_edge.sve2_rows;
    const source = B.colSource(rows);
    const columns = [
      { field: "platform", title: "Host & Core Microarchitecture", width: 265, bold: true },
      { field: "isa", title: "ISA / 64-Bit Downsize Path", width: 245 },
      { field: "scalar_base_mkeys", title: "Portable Scalar (M/s)", type: "number", width: 155 },
      { field: "rawdog_batch_mkeys", title: "RawDog Index64Batch (M/s)", type: "number", width: 185 },
      { field: "prefetch_batch_mkeys", title: "2-Stage Prefetch64 (M/s)", type: "number", width: 175 },
      { field: "single_key_mkeys", title: "Single Index64 (M/s)", type: "number", width: 150 },
      { field: "aot_cpp_mkeys", title: "AOT C++17 -O3 (M/s)", type: "number", width: 155 },
      { field: "speedup_x", title: "SVE2 Speedup (×)", type: "number", width: 135 },
    ];

    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_range: new Bokeh.Range1d({ start: 0, end: 1080 }),
      x_axis_label: "Downsized64_100K 64-Bit Lookup Throughput (Mkeys/s · higher is faster)",
      min_border_left: 255,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.platform));
    addGroupedHbars(
      p,
      source,
      [
        { field: "scalar_base_mkeys", label: "Pre-#138 Portable ARM64 Scalar Bit-Extract", color: B.css("slate"), unitLabel: "Scalar (Mkeys/s)" },
        { field: "peak_mkeys", label: "PR #138 ARMv9 FEAT_SVE_BitPerm (BEXT) / x86-64 Hardware BMI2 PEXT", color: B.css("cyan"), unitLabel: "Accelerated (Mkeys/s)" },
      ],
      [["Platform", "@platform"], ["ISA", "@isa"]]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      note: "PR #138's dual-lane 128-bit SVE2 BEXT surges 21.60× on spark's Cortex-X925 (918.4 Mkeys/s RawDog JIT, 938.2 Mkeys/s AOT C++17 — overtaking Zen 4 & Core i9-14900K BMI2 PEXT by +31% to +55%!) and 17.91× (428.3 Mkeys/s) on 72-core Grace.",
    });
  }

  /* ------------------------------------------------------------------------
     9. Practical Decision Guide: Choosing the Right Mode in 2026
     ------------------------------------------------------------------------ */
  async function renderDecisionGuide(id) {
    const metric = B.ctrlVal(id, "metric") || "peak_gkeys_s";
    const rows = DATA.decision_guide.map((r) => ({
      ...r,
      bar_color:
        r.domain === "GPU Runtime"
          ? B.css("green")
          : r.domain === "GPU Solve"
          ? B.css("teal")
          : r.domain === "Toolchain"
          ? B.css("purple")
          : B.css("blue"),
    }));
    const source = B.colSource(rows);
    const columns = [
      { field: "profile", title: "Workload Profile", width: 275, bold: true },
      { field: "domain", title: "Domain", width: 95 },
      { field: "bpk", title: "Typ. bpk", type: "number", width: 85 },
      { field: "peak_gkeys_s", title: "Peak Lookup (Gkeys/s)", type: "number", width: 160 },
      { field: "mode", title: "Recommended 2026 PerfectHash Mode", width: 345 },
      { field: "footprint_str", title: "Expected Memory Footprint", width: 265 },
      { field: "perf_str", title: "Expected Solve & Lookup Profile", width: 375 },
    ];

    const isBpk = metric === "bpk";
    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_axis_type: isBpk ? "linear" : "log",
      x_range: isBpk
        ? new Bokeh.Range1d({ start: 0, end: 78 })
        : new Bokeh.Range1d({ start: 0.2, end: 1400 }),
      x_axis_label: isBpk
        ? "Typical Table Memory Footprint (bits / key · lower is smaller)"
        : "Peak Verified Lookup Throughput Across Fleet (Gkeys/s · log scale)",
      min_border_left: 265,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.profile));
    addGroupedHbars(
      p,
      source,
      [
        {
          field: isBpk ? "bpk" : "peak_gkeys_s",
          colorField: "bar_color",
          left: isBpk ? 0 : 0.2,
          unitLabel: isBpk ? "Footprint (bpk)" : "Peak Throughput (Gkeys/s)",
        },
      ],
      [
        ["Profile", "@profile"],
        ["Recommended Mode", "@mode"],
        ["Footprint", "@footprint_str"],
        ["Performance", "@perf_str"],
      ]
    );

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      tableHeight: 235,
      plotHeight: 375,
      note: "Select any workload row in the Decision Guide table (or pop out Table + Chart ⤢ at 95% viewport width) to inspect its recommended API flags, memory budget, and verified throughput.",
    });
  }

  /* ------------------------------------------------------------------------
     10. Closing the Loop: Wave 1 -> Wave 2 Landed PR Ledger (#129-#139)
     ------------------------------------------------------------------------ */
  async function renderPrLedger(id) {
    const rows = DATA.pr_ledger.map((r) => ({
      ...r,
      bar_color: r.peak_x >= 20 ? B.css("green") : r.peak_x >= 4 ? B.css("cyan") : B.css("blue"),
    }));
    const source = B.colSource(rows);
    const columns = [
      { field: "pr", title: "Pull Request & Merge SHA", width: 175, bold: true },
      { field: "area", title: "Subsystem", width: 255 },
      { field: "peak_x", title: "Peak Gain (×)", type: "number", width: 115 },
      { field: "headline", title: "Verified Hardware Headline", width: 325 },
      { field: "finding", title: "Wave 1 Finding Addressed", width: 390 },
      { field: "outcome", title: "Hardware Verification Outcome", width: 470 },
    ];

    const p = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({ start: rows.length - 0.4, end: -0.6 }),
      x_axis_type: "log",
      x_range: new Bokeh.Range1d({ start: 0.9, end: 320 }),
      x_axis_label: "Verified Peak Speedup / Architectural Acceleration Factor (× · log scale)",
      min_border_left: 175,
    });
    B.applyDiscreteTicks(p.yaxis, rows.map((r) => r.pr));
    addGroupedHbars(
      p,
      source,
      [{ field: "peak_x", colorField: "bar_color", left: 0.9, unitLabel: "Peak Gain (×)" }],
      [
        ["Pull Request", "@pr"],
        ["Subsystem", "@area"],
        ["Headline", "@headline"],
      ]
    );
    B.addSpan(p, "height", 1.0, B.css("red"), "dashed");

    await B.mountLinkedView(id, {
      source,
      columns,
      plot: p,
      tableHeight: 245,
      plotHeight: 395,
      note: "All eleven follow-up PRs (#129–#139, concluding with #139 at 60af418) are merged on tpn/perfecthash main and verified across our edge, workstation, and Blackwell datacenter systems.",
    });
  }

  /* ------------------------------------------------------------------------
     Card Registration
     ------------------------------------------------------------------------ */
  function registerCards() {
    B.createCard("mount-fleet-14", {
      id: "viz-fleet-14",
      title: "Table 1 & Linked Chart · Fifteen-System Edge-to-Datacenter Fleet Topology",
      subtitle: "Raspberry Pi 5 & 8 GB Jetson Orin to Xeon W-2275 + RTX A6000, Core i9-14900K + RTX 5090, Zen 4, dual GB10, Grace, B200 & GB200",
      tableHeight: 255,
      plotHeight: 445,
      controls: [
        {
          key: "metric",
          label: "Hardware / Performance Dimension",
          default: "peak_31k_mkeys_s",
          options: [
            ["peak_31k_mkeys_s", "Peak 1-Core 31K Lookup Throughput (Mkeys/s)"],
            ["logical_threads", "Logical CPU Threads Evaluated (1 → 224T)"],
            ["l3_mib", "Shared L3 / SLC Cache Capacity (2 → 600 MiB)"],
          ],
        },
      ],
      render: renderFleet14,
    });

    B.createCard("mount-memory-cliff", {
      id: "viz-memory-cliff",
      title: "Figure 1 & Linked Table · Eliminating the 4× Power-of-Two Memory Cliff (PRs #111 & #112)",
      subtitle: "Standard CHM (And) vs. Bipartite Lemire FastRange (~2.10N) vs. Sharded 8-Bit PilotMphf (~2.55–2.62 bits/key)",
      tableHeight: 230,
      plotHeight: 420,
      controls: [
        {
          key: "view",
          label: "Chart View",
          default: "bpk",
          options: [
            ["bpk", "Memory Footprint in bits/key Across Cliff Boundaries (Log N)"],
            ["cache_mib", "Total Table Size (MiB) vs. CPU L1 / L2 / L3 Cache Tiers (Log-Log)"],
            ["reduction", "Footprint Reduction Ratio over Standard CHM (Up to 50.3×)"],
          ],
        },
      ],
      render: renderMemoryCliff,
    });

    B.createCard("mount-cpu-sota-simd", {
      id: "viz-cpu-sota-simd",
      title: "Figure 2 & Linked Table · GraphImpl3 CPU Solver Overhaul & Vectorized SIMD HashKeys (PR #108)",
      subtitle: "Isolated AVX-512 / AVX2 / NEON HashKeys speedup (up to 23.2×) and end-to-end Chm01 solver speedup over 1ed2404",
      tableHeight: 220,
      plotHeight: 410,
      controls: [
        {
          key: "view",
          label: "Benchmark View",
          default: "simd_hashkeys",
          options: [
            ["simd_hashkeys", "Isolated Vectorized HashKeys Speedup Across All 6 Curated Hashes (100K Keys)"],
            ["solver_delta", "End-to-End GraphImpl3 Chm01 Solver Speedup vs. 1ed2404 (1T & All-Core MT)"],
          ],
        },
      ],
      render: renderCpuSotaSimd,
    });

    B.createCard("mount-bipartite-order", {
      id: "viz-bipartite-order",
      title: "Figure 3 & Linked Table · Bipartite Key-0 Solvability, 30-Seed Attempt Collapse & PreserveKeyOrder (PR #111)",
      subtitle: "Eliminating self-loops (v1 == v2 == 0 on literal key 0) and zero-extra-bit order-preserving construction",
      tableHeight: 200,
      plotHeight: 395,
      controls: [
        {
          key: "view",
          label: "Experiment",
          default: "attempts",
          options: [
            ["attempts", "30-Seed Attempt Distributions at N = 32,768 & Key-0 Solvability (All 6 Hashes)"],
            ["preserve_order", "Order-Preserving (PreserveKeyOrder=ON) vs. Order-Free FastRange Construction Cost"],
          ],
        },
      ],
      render: renderBipartiteOrder,
    });

    B.createCard("mount-pilot-scaling", {
      id: "viz-pilot-scaling",
      title: "Figure 4 & Linked Table · Multi-Core PilotMphf Shard Scaling & Windows 11 >64-Core Processor Group Catch",
      subtitle: "10M-key 39-shard scaling (up to 130.2 Mkeys/s) vs. 1M-key 4-shard knee and pre-PR #129 Win11 Group 1 auto-concurrency cliff",
      tableHeight: 230,
      plotHeight: 425,
      controls: [
        {
          key: "view",
          label: "Key Count & Shard Regime",
          default: "n10m",
          options: [
            ["n10m", "10,000,000 Keys (39 Shards · 3.13 MiB Table + bolt Win11 Group 1 Catch)"],
            ["n1m", "1,000,000 Keys (4 Shards → Linear 1→4 Thread Knee)"],
          ],
        },
      ],
      render: renderPilotScaling,
    });

    B.createCard("mount-pgo", {
      id: "viz-pgo",
      title: "Figure 5 & Linked Table · Profile-Guided Optimization (PGO) vs. Standard Release Across the Fleet (PR #132)",
      subtitle: "MSVC /GL /LTCG /USEPROFILE (+70.2% FastRange solve on nv4) and Linux GCC -fprofile-use (+82.3% CRuntime lookup on spark)",
      tableHeight: 225,
      plotHeight: 400,
      render: renderPgo,
    });

    B.createCard("mount-chm02-crossover", {
      id: "viz-chm02-crossover",
      title: "Figure 6 & Linked Table · Parallel GPU Chm02 Phase Speedups (PRs #109, #133) & CPU vs. GPU Crossover",
      subtitle: "N = 1,000,000 single-graph CuIsAcyclic / CuAssign breakdown (up to 1,022× peel speedup) and 31K → 2.5M multi-attempt crossover",
      tableHeight: 230,
      plotHeight: 430,
      controls: [
        {
          key: "view",
          label: "GPU Solver View",
          default: "phase_1m",
          options: [
            ["phase_1m", "1M Known-Seed Phase Speedups vs. 1ed2404 Serial CUDA (Log Scale)"],
            ["phase_1m_ms", "1M Known-Seed Absolute SOTA Kernel Latency (CuIsAcyclic + CuAssign ms)"],
            ["crossover", "Multi-Attempt CPU Chm01 vs. Pure-GPU Chm02 Crossover Curves (31K → 2.5M)"],
          ],
        },
      ],
      render: renderChm02Crossover,
    });

    B.createCard("mount-lookup-pareto", {
      id: "viz-lookup-pareto",
      title: "Figure 7 & Linked Table · 15-System Lookup Throughput Matrix & JIT Compile-Latency Pareto (HologramWorld-31016)",
      subtitle: "Native C Vtbl, RawDog Scalar/Vec, LLVM OrcJIT, RawDog Loop-in-JIT Index32Batch (up to 1,673 M/s), and AOT C++17 / Rust (-O3)",
      tableHeight: 255,
      plotHeight: 500,
      controls: [
        {
          key: "view",
          label: "Visualization",
          default: "tiers_14",
          options: [
            ["tiers_14", "15-System Single-Core Lookup Throughput by Execution Tier (Mkeys/s)"],
            ["pareto", "In-Process JIT Compile Latency (µs, log) vs. Lookup Throughput Pareto Frontier"],
          ],
        },
      ],
      render: renderLookupPareto,
    });

    B.createCard("mount-twins-prefetch", {
      id: "viz-twins-prefetch",
      title: "Figure 8 & Linked Table · Paired-Silicon OS Twins & 2-Stage Ring Prefetch / PilotMphf DRAM Streaming (PR #112)",
      subtitle: "Windows vs. Linux on identical Zen 4, 72C Grace (WSL2 2D SLAT TLB immunity!), and GB10/N1X + 64-line-ahead ring prefetch",
      tableHeight: 205,
      plotHeight: 410,
      controls: [
        {
          key: "view",
          label: "Experiment",
          default: "twins",
          options: [
            ["twins", "Paired-Silicon Windows vs. Linux Twins (Zen 4, 72C Grace, 20C GB10/N1X)"],
            ["streaming", "Large-Table Streaming (100K → 10M on nv1): Unprefetched vs. 2-Stage Ring Prefetch vs. PilotMphf"],
          ],
        },
      ],
      render: renderTwinsPrefetch,
    });

    B.createCard("mount-gb10-hetero", {
      id: "viz-gb10-hetero",
      title: "Figure 9 & Linked Table · Heterogeneous ARMv9.2 GB10 Cores (Cortex-X925 vs. Cortex-A725) & spark/fuse Parity",
      subtitle: "Sub-1% box-to-box reproducibility, the 2 MiB vs. 512 KiB private L2 split at 100K keys (3.65×), and 20T hybrid cluster scaling",
      tableHeight: 235,
      plotHeight: 450,
      controls: [
        {
          key: "view",
          label: "GB10 Study View",
          default: "parity",
          options: [
            ["parity", "Single-Core Cortex-X925 vs. Cortex-A725 & spark/fuse Hardware Parity Matrix"],
            ["cluster_20t", "10M-Key PilotMphf Cluster Scaling: 10× X925, 10× A725 & 12T Hybrid Straggler Dip"],
          ],
        },
      ],
      render: renderGb10Hetero,
    });

    B.createCard("mount-gpu-small-med", {
      id: "viz-gpu-small-med",
      title: "Figure 10 & Linked Table · Seven-GPU Small (N = 14K) & Medium (N = 56K) Runtime Lookups (PRs #135–#137)",
      subtitle: "SM 8.6 RTX A6000 → SM 12.x/10.3 Blackwell: __constant__ collapse vs. 888 G/s CTA __shared__, 4-CTA DSMEM vs. PilotMphf smem, & 32B sectors",
      tableHeight: 235,
      plotHeight: 420,
      controls: [
        {
          key: "view",
          label: "Table Regime & Microarchitecture",
          default: "small_14k",
          options: [
            ["small_14k", "Small Table (N = 14K, <= 64 KiB): Coalescing, __constant__ Collapse & 888 G/s CTA smem"],
            ["medium_56k", "Medium Table (N = 56K): 4-CTA Cluster DSMEM Trap vs. Direct L2 vs. 17.4 KiB PilotMphf smem"],
            ["downsize_sector", "64-to-32 Bit-Run Downsizing (#135) & 32-Byte GPU Sector Locality Predicate (#137)"],
          ],
        },
      ],
      render: renderGpuSmallMed,
    });

    B.createCard("mount-gpu-beyond-l2", {
      id: "viz-gpu-beyond-l2",
      title: "Figure 11 & Linked Table · Seven-GPU Guarded L2 Persistence (32 MiB) & Beyond-L2 (24M Keys) Strategies (PRs #136, #139)",
      subtitle: "203.13 Gkeys/s L2-resident 24M PilotMphf (7.49 MiB), 2.81×–4.15× Two-Phase CTA smem gather, and 1.73×–2.65× L2 pinning",
      tableHeight: 235,
      plotHeight: 420,
      controls: [
        {
          key: "view",
          label: "Runtime Regime",
          default: "beyond_24m",
          options: [
            ["beyond_24m", "Beyond-L2 (N = 24,000,000): 208 MiB CHM32 vs. Two-Phase CTA smem & 7.49 MiB PilotMphf (Linear)"],
            ["beyond_24m_log", "Beyond-L2 (N = 24,000,000): All 4 Strategies (Logarithmic Scale)"],
            ["l2_persist", "Multi-Tenant L2 Pinning (N = 1.9M, 32 MiB Table After 128 MiB Eviction Flush, #139)"],
          ],
        },
      ],
      render: renderGpuBeyondL2,
    });

    B.createCard("mount-wave2-datacenter", {
      id: "viz-wave2-datacenter",
      title: "Figure 12 & Linked Table · Wave 2 Pure-Device Chm02 (10M Keys in 899 ms, PR #133) & 224-Thread PilotMphf (PR #129)",
      subtitle: "Jetson Orin 8 GB, RTX A6000, RTX 5090, B200 PCIe, and GB200 NVLink-C2C (1.48 ms 1M CuAssign — 72.5× faster!)",
      tableHeight: 225,
      plotHeight: 430,
      controls: [
        {
          key: "view",
          label: "Wave 2 View",
          default: "chm02_10m",
          options: [
            ["chm02_10m", "Post-PR #133 Pure-Device CUDA Chm02 Scaling (31K → 10,000,000 Keys + Orin 6C CPU Crossover)"],
            ["pilot_224t", "10M-Key PilotMphf Multi-Core Scaling Across 20T–224T Nodes (PR #129 64-Worker Cap)"],
          ],
        },
      ],
      render: renderWave2Datacenter,
    });

    B.createCard("mount-sve2-edge", {
      id: "viz-sve2-edge",
      title: "Figure 13 & Linked Table · ARMv9 FEAT_SVE_BitPerm (BEXT, PR #138) vs. BMI2 PEXT & Homelab Edge (Pi 5 & Orin 8 GB)",
      subtitle: "21.60× Cortex-X925 SVE2 BEXT (938.2 Mkeys/s — overtaking Zen 4 & i9-14900K PEXT!) and edge cache-resident PilotMphf",
      tableHeight: 215,
      plotHeight: 410,
      controls: [
        {
          key: "view",
          label: "Study Panel",
          default: "sve2_bext",
          options: [
            ["sve2_bext", "PR #138 ARMv9 FEAT_SVE_BitPerm (BEXT) vs. Portable Scalar & x86-64 Hardware BMI2 PEXT"],
            ["edge_pi_orin", "Homelab Edge Single-Core Lookup Tiers: Raspberry Pi 5 Gateway (1T) & 8 GB Jetson Orin"],
          ],
        },
      ],
      render: renderSve2Edge,
    });

    B.createCard("mount-decision-guide", {
      id: "viz-decision-guide",
      title: "Section 9 · Practical 2026 PerfectHash Decision Guide & Footprint/Throughput Explorer",
      subtitle: "Recommended solver, JIT, and CUDA runtime flags across CPU AOT, online RawDog JIT, ARMv9 SVE2, and beyond-L2 GPUs",
      tableHeight: 235,
      plotHeight: 375,
      controls: [
        {
          key: "metric",
          label: "Comparison Metric",
          default: "peak_gkeys_s",
          options: [
            ["peak_gkeys_s", "Peak Verified Lookup Throughput (Gkeys/s, Log Scale)"],
            ["bpk", "Typical Table Memory Footprint (bits / key)"],
          ],
        },
      ],
      render: renderDecisionGuide,
    });

    B.createCard("mount-pr-ledger", {
      id: "viz-pr-ledger",
      title: "Section 10 · Wave 1 → Wave 2 Landed Pull Request Ledger (PRs #129–#139 on tpn/perfecthash)",
      subtitle: "Every bottleneck surfaced in Wave 1 turned into a merged upstream PR and verified across edge, workstation, and Blackwell nodes",
      tableHeight: 245,
      plotHeight: 395,
      render: renderPrLedger,
    });
  }

  async function init() {
    registerCards();
    const resp = await fetch("data/bokeh_dashboard.json");
    if (!resp.ok) throw new Error(`HTTP ${resp.status} loading data/bokeh_dashboard.json`);
    DATA = await resp.json();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      B.boot(init).catch((err) => console.error("PerfectHash 15-system Bokeh init failed:", err));
    });
  } else {
    B.boot(init).catch((err) => console.error("PerfectHash 15-system Bokeh init failed:", err));
  }
})();
