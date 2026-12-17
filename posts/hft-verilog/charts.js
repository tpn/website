// SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
"use strict";

(() => {
  const B = window.PhBokeh;
  const colors = ["blue", "green", "amber", "purple", "coral", "teal", "slate"];
  const text = (field, title, width = 95) => ({ field, title, width });
  const number = (field, title, format = "0,0", width = 86) =>
    ({ field, title, format, width, type: "number" });
  const select = (key, label, options) => ({ key, label, options, default: options[0][0] });
  const cpu = select("cpu", "Processor", ["Threadripper PRO 7975WX", "Xeon W-2275",
    "DGX Spark GB10"].map(s => [s, s]));
  const directory = select("directory", "Directory", [
    ["options", "1.5M options"], ["equity", "10K equities"]]);
  const pressure = select("pressure_bytes", "Book updates", [
    ["67108864", "64 MiB"], ["0", "Off"]]);
  const seed = select("seed", "Trace", [
    ["7", "10M probes · seed 7"], ["10", "1M · seed 10"], ["13", "1M · seed 13"]]);
  let data;
  function match(id, rows) {
    return rows.filter(row => [cpu, directory, pressure, seed].every(({key}) =>
      row[key] === B.ctrlVal(id, key)));
  }

  async function tail(id) {
    const rows = match(id, data.stats);
    const ticks = rows[0].timer === "tsc" ? "TSC ticks" : "virtual timer ticks";
    const labels = ["50", "90", "99", "99.9", "99.99", "99.999", "99.9999"];
    const points = labels.map((label, x) => ({
      x, label: "p" + label,
      ...Object.fromEntries(rows.map(r => [r.router, +r["p" + label.replace(".", "")]]))
    }));
    const source = B.colSource(points);
    const plot = B.makeFigure(id, {
      y_axis_type: "log", y_axis_label: ticks + " (log)",
      x_axis_label: "Percentile", min_border_left: 70
    });
    B.applyDiscreteTicks(plot.xaxis, points.map(r => r.label), window.innerWidth < 600 ? 1.12 : 0.55);
    rows.forEach((row, i) => {
      const glyph = { source, x: {field: "x"}, y: {field: row.router},
        legend_label: row.router, color: B.css(colors[i]) };
      plot.line({...glyph, line_width: 2.5});
      const marks = plot.scatter({...glyph, size: 8, nonselection_alpha: 0.2});
      B.addHover(plot, [marks], [["Router", row.router], ["Rank", "@label"],
        [ticks, "@{" + row.router + "}{0,0}"]]);
    });
    await B.mountLinkedView(id, { source, plot,
      columns: [text("label", "Rank"), ...rows.map(r => number(r.router, r.router))],
      note: "Select a row to highlight that percentile. About " +
        (+rows[0].queries === 1000000 ? "one observation lies" : "ten observations lie") +
        " beyond the last percentile." });
  }

  async function setup(id) {
    const rows = match(id, data.stats).map((r, y) => ({
      y, router: r.router, mibs: +r.total_bytes / 1048576,
      build: (+r.setup_ns - +r.jit_ns) / 1e6,
      jit: +r.jit_ns / 1000, total: +r.setup_ns / 1e6,
      ns: +r.pass_ns / +r.queries
    }));
    const source = B.colSource(rows);
    const plot = B.makeFigure(id, {
      x_axis_label: "Setup time (ms)", y_range: new Bokeh.Range1d({start: rows.length - 0.4, end: -0.6})
    });
    B.applyDiscreteTicks(plot.yaxis, rows.map(r => r.router));
    for (const [left, right, label, color] of [
      [0, {field: "build"}, "Construction", "blue"],
      [{field: "build"}, {field: "total"}, "JIT", "amber"]
    ]) {
      const bar = plot.hbar({source, y: {field: "y"}, left, right, height: 0.57,
        color: B.css(color), legend_label: label, nonselection_alpha: 0.22});
      B.addHover(plot, [bar], [["Router", "@router"], ["Build (ms)", "@build{0.000}"],
        ["JIT (µs)", "@jit{0.00}"]]);
    }
    await B.mountLinkedView(id, {source, plot, columns: [
      text("router", "Router"), number("build", "Build ms", "0.000"),
      number("jit", "JIT µs", "0.00"), number("total", "Total ms", "0.000"),
      number("mibs", "MiB", "0.000"), number("ns", "Pass ns/key", "0.00", 110)],
      note: "Each method starts from packed keys. JIT can be narrower than a pixel. Pass time includes any selected book updates."});
  }

  async function reuse(id) {
    const candidate = B.ctrlVal(id, "candidate");
    const rows = match(id, data.pairs).filter(r => r.candidate === candidate).map((r, y) => ({
      y, baseline: r.baseline, gain: +r.gain_ns / +r.queries,
      startup: +r.delta_ns / 1e6, k: r.k_queries === "never" ? "never" : (+r.k_queries).toLocaleString("en-US"),
      color: B.css(+r.gain_ns > 0 ? "green" : "coral")
    }));
    const source = B.colSource(rows);
    const plot = B.makeFigure(id, {
      x_axis_label: "Saved ns/key", y_range: new Bokeh.Range1d({start: rows.length - 0.4, end: -0.6})
    });
    B.applyDiscreteTicks(plot.yaxis, rows.map(r => r.baseline));
    const bar = plot.hbar({source, y: {field: "y"}, right: {field: "gain"}, left: 0,
      height: 0.58, color: {field: "color"}, nonselection_alpha: 0.2});
    B.addHover(plot, [bar], [["Baseline", "@baseline"], ["K* queries", "@k"]]);
    await B.mountLinkedView(id, {source, plot, columns: [
      text("baseline", "Baseline"), number("startup", "Extra ms", "0.000"),
      number("gain", "Saved ns/key", "0.00", 115), text("k", "K* queries", 140)],
      note: "Positive bars favor " + candidate + ". Never means there is no sustained crossover at the measured rates."});
  }

  async function pipeline(id) {
    const depth = +B.ctrlVal(id, "depth");
    const width = Math.log2(depth);
    const burst = +B.ctrlVal(id, "burst");
    const mhz = +B.ctrlVal(id, "mhz");
    const stages = ["Extract", "Multiply", "Two reads", "Sum", "Tag read", "Compare"];
    const rows = stages.map((stage, offset) => {
      const banks = [0, 0, 2, 0, 1, 0][offset];
      const bits = offset === 2 ? width : offset === 4 ? 64 : 0;
      return {stage, offset, last: offset + burst - 1, banks, bits,
        kib: banks * depth * bits / 8192, ns: offset * 1000 / mhz};
    });
    const plot = B.makeFigure(id, {
      y_range: new Bokeh.Range1d({start: 5.6, end: -0.6}),
      x_range: new Bokeh.Range1d({start: -0.6, end: burst + 4.6}),
      x_axis_label: "Relative edge"
    });
    B.applyDiscreteTicks(plot.yaxis, stages);
    B.applyDiscreteTicks(plot.xaxis, Array.from({length:burst+5}, (_,i) => i));
    const source = B.colSource(rows);
    for (let i = 0; i < burst; ++i) {
      const field = "key_" + (i + 1);
      source.data[field] = rows.map(r => r.offset + i);
      const box = plot.rect({source, x:{field}, y:{field:"offset"}, width:0.88,
        height:0.65, color:B.css(colors[i % colors.length]), nonselection_alpha:0.25});
      B.addHover(plot, [box], [["Lookup", String(i + 1)], ["Stage", "@stage"], ["Edge", "@" + field]]);
    }
    const kib = rows.reduce((total,r) => total+r.kib,0);
    await B.mountLinkedView(id, {source, plot, columns:[
      text("stage", "Stage"), number("offset", "First edge"), number("last", "Last edge"),
      number("banks", "Banks"), number("bits", "Bits/word"), number("kib", "KiB", "0.0"),
      number("ns", "First ns", "0.00")], note: kib.toLocaleString("en-US") +
        " KiB of logical storage. At a hypothetical " + mhz + " MHz, the first output arrives after " +
        (5000 / mhz).toFixed(2) + " ns. Sustained rate is " + mhz + " million lookups/s if timing closes."});
  }

  B.boot(async () => {
    const response = await fetch("data/charts.json?v=2");
    if (!response.ok) throw new Error("Missing measurements");
    data = await response.json();
    const controls = [cpu, directory, pressure, seed];
    B.createCard("mount-tail", {id:"hft-tail", title:"How long does one checked lookup take?",
      subtitle:"HdrHistogram percentiles on the same trace. Each panel uses its processor’s timer.",
      controls, render:tail, tableHeight:270, plotHeight:375});
    window.mountPaired(data.paired, {cpu, pressure, select, text, number});
    B.createCard("mount-setup", {id:"hft-setup", title:"Where the startup time goes",
      subtitle:"Construction includes the checks and book IDs needed to serve a query.",
      controls, render:setup, tableHeight:270, plotHeight:320});
    B.createCard("mount-reuse", {id:"hft-reuse", title:"When does setup pay for itself?",
      subtitle:"Compare total cost from the first packed key through repeated independent passes.",
      controls:[...controls, select("candidate","Candidate",[["CompactPilot","CompactPilot"],["Chm01","Chm01"]])],
      render:reuse, tableHeight:240, plotHeight:300});
    B.createCard("mount-pipeline", {id:"hft-pipeline", title:"Follow a burst through the pipeline",
      subtitle:"Each color follows one key. Change bank depth to model a larger image.",
      controls:[select("depth","Words per bank",[["16384","16,384 · generated"],["32768","32,768"],["65536","65,536"]]),
        select("burst","Burst",[["4","Four keys"],["1","One key"],["7","Seven keys"]]),
        select("mhz","Assumed clock",[["200","200 MHz"],["100","100 MHz"],["300","300 MHz"]])],
      render:pipeline, tableHeight:240, plotHeight:295});
  }).catch(error => console.error(error));
})();
