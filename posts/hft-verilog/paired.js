// SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
"use strict";

window.mountPaired = function (data, {cpu, pressure, select, text, number}) {
  const B = window.PhBokeh;
  const trace = select("seed", "Trace", ["7", "10", "13"].map(seed => [seed, "Seed " + seed]));
  const mode = select("mode", "Input", [
    ["independent", "Independent keys"], ["dependent", "Dependent keys"],
    ["packet8", "Eight-key packets"]
  ]);
  const filters = [cpu, pressure, trace, mode];
  const metrics = [["p99", "p99"], ["p50", "p50"], ["p999", "p99.9"],
    ["p9999", "p99.99"], ["ns", "Pass ns/query"]];
  const reference = select("reference", "Compare with", [
    ["robin", "Robin Hood"], ["CompactPilot", "CompactPilot"],
    ["InlineSplit", "InlineSplit"], ["InlinePacked", "InlinePacked"]
  ]);
  const order = ["CompactPilot", "InlineSplit", "InlinePacked", "Prefetch8",
    "robin", "Chm01", "PEXT"];

  async function render(id) {
    const packet = B.ctrlVal(id, "mode") === "packet8";
    const metric = B.ctrlVal(id, "metric");
    const ref = B.ctrlVal(id, "reference");
    const rows = data.filter(r => filters.every(({key}) => r[key] === B.ctrlVal(id, key)))
      .sort((a, b) => order.indexOf(a.router) - order.indexOf(b.router))
      .map((r, y) => ({
        y, router: r.router, name: r.router === "robin" ? "Robin Hood" : r.router,
        p50: +r.p50, p99: +r.p99, p999: +r.p999, p9999: +r.p9999,
        ns: +r.pass_ns / +r.queries, mib: +r.total_bytes / 1048576,
        setup: +r.setup_ns / 1e6, cpu: r.cpu, seed: r.seed, mode: r.mode,
        book: +r.pressure_bytes / 1048576, queries: +r.queries, timer: r.timer
      }));
    const baseline = rows.find(r => r.router === ref);
    const ticks = packet ? "ticks/packet" : "ticks/key";
    const units = metric === "ns" ? "ns/query" : ticks;
    const label = key => key === "ns" ? "Pass ns/query" :
      metrics.find(([k]) => k === key)[1] + " " + ticks;
    const format = metric === "ns" ? "0,0.00" : "0,0";
    for (const row of rows) {
      row.delta = row[metric] - baseline[metric];
      row.color = B.css(row.router === ref ? "purple" : row.delta < 0 ? "green" : "blue");
    }
    const source = B.colSource(rows);
    const plot = B.makeFigure(id, {
      x_axis_label: label(metric),
      x_range: new Bokeh.Range1d({start: 0, end: 1.08 * Math.max(1, ...rows.map(r => r[metric]))}),
      y_range: new Bokeh.Range1d({start: rows.length - 0.4, end: -0.6})
    });
    B.applyDiscreteTicks(plot.yaxis, rows.map(r => r.name));
    const bar = plot.hbar({source, y: {field: "y"}, left: 0, right: {field: metric},
      height: 0.6, color: {field: "color"}, nonselection_alpha: 0.18});
    B.addSpan(plot, "height", baseline[metric], B.css("purple"));
    B.addHover(plot, [bar], [["Router", "@name"], [label(metric), "@" + metric + "{" + format + "}"],
      ["Δ vs " + baseline.name, "@delta{" + format + "}"], ["Array MiB", "@mib{0.00}"]]);

    // Put the selected measurement and its paired difference first on narrow screens.
    const field = key => number(key, label(key), key === "ns" ? "0,0.00" : "0,0", 121);
    const timer = baseline.timer === "tsc" ? "TSC ticks" : "virtual timer ticks";
    await B.mountLinkedView(id, {source, plot, columns: [
      text("name", "Router", 106), field(metric),
      number("delta", "Δ vs " + baseline.name + " (" + units + ")", format, 188),
      number("mib", "Array MiB", "0.00"), ...metrics.filter(([key]) => key !== metric).map(([key]) => field(key)),
      number("setup", "Setup ms", "0.000"), text("cpu", "CPU", 185), text("mode", "Input"),
      text("seed", "Seed"), number("book", "Book MiB"), number("queries", "Queries"), text("timer", "Timer", 159)
    ], note: baseline.queries.toLocaleString("en-US") + " queries. Percentiles measure " + timer +
      (packet ? " for a whole eight-key packet." : " for one lookup.") +
      " The dashed line marks " + baseline.name + ". Negative differences mean less time. " +
      "Pass ns/query includes any book updates."});
  }

  B.createCard("mount-paired", {id: "hft-paired", title: "What changes when keys and book IDs share a slot?",
    subtitle: "1.5 million options. Compare routers on the same trace. Shorter bars mean less time.",
    controls: [...filters, select("metric", "Measure", metrics), reference],
    render, tableHeight: 260, plotHeight: 310});
};
