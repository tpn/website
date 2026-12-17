// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
"use strict";
(() => {
  const B = window.PhBokeh;
  const $ = B.$;
  const palette = ["#0c2036", "#124362", "#195e7b", "#197a97", "#309eae",
                   "#52c4bb", "#64d6bc", "#c4e79f", "#ffdf85"];

  function drawScene() {
    const ctx = $("shell").getContext("2d");
    const slice = Number($("slice").value);
    $("plane").textContent = slice;
    ctx.clearRect(0, 0, 1200, 450);
    const z = (x, y, sign) => 128 + sign *
      (42 - Math.floor(((x - 128) ** 2 + (y - 128) ** 2) / 768));
    for (let i = 0; i <= 8; i++) {
      ctx.fillStyle = "#1d384f";
      ctx.fillRect(30 + 64 * i, 60, 1, 330);
      ctx.fillRect(30, 60 + 41.25 * i, 512, 1);
    }
    ctx.fillStyle = "#ccdfef";
    ctx.font = "22px system-ui";
    ctx.fillText("Cross section", 30, 32);
    ctx.fillText("Oblique projection", 660, 32);
    for (const sign of [1, -1]) {
      for (let y = 16; y < 240; ++y) {
        ctx.fillStyle = sign > 0 ? "#25849f" : "#6bdbbc";
        for (let x = 16; x < 240; ++x) {
          const height = z(x, y, sign);
          if (y === slice) ctx.fillRect(30 + 2 * x, 60 + 1.29 * height, 2, 6);
          ctx.fillRect(900 + (x - y) * 1.16, 34 + (x + y) * .43 + height * .7, 2, 2);
        }
      }
    }
    if (slice >= 16 && slice < 240) {
      ctx.fillStyle = "#ffdf85";
      for (let x = 16; x < 240; ++x) {
        ctx.fillRect(900 + (x - slice) * 1.16,
          34 + (x + slice) * .43 + z(x, slice, -1) * .7, 4, 4);
      }
    }
  }

  function sectorMaps(data) {
    const start = $("sector-start"), count = $("sector-count");
    const size = $("first").width * $("first").height;
    const number = n => n.toLocaleString("en-US");
    const graphs = ["first", "sector"].map(id => {
      const {texture, score} = data[id];
      const values = Uint8Array.from(texture, Number);
      const totals = Array(9).fill(0);
      for (const n of values) totals[n]++;
      const ctx = $(id).getContext("2d");
      return {id, score, values, totals, ctx,
        image: ctx.createImageData(ctx.canvas.width, ctx.canvas.height)};
    });
    const colors = palette.map(hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).concat(255));
    start.max = graphs[0].values.length - size;
    for (let i = 0; i <= 8; ++i) count.add(new Option(i, i));

    function render() {
      const offset = Number(start.value);
      const all = count.value === "all", chosen = Number(count.value);
      $("sector-span").textContent = number(offset) + "–" + number(offset + size - 1);
      $("density-key").hidden = !all;
      for (const {id, score, values, totals, ctx, image} of graphs) {
        let visible = 0;
        for (let i = 0; i < size; ++i) {
          const n = values[i + offset];
          if (n === chosen) ++visible;
          image.data.set(colors[all ? n : n === chosen ? 8 : 0], i * 4);
        }
        ctx.putImageData(image, 0, 0);
        $(id + "-label").textContent = all ? "Score " + number(score) :
          number(visible) + " in view · " + number(totals[chosen]) + " overall";
      }
      const [first, best] = graphs;
      const delta = all ? best.score - first.score :
        best.totals[chosen] - first.totals[chosen];
      const signed = n => (n > 0 ? "+" : "") + number(n);
      $("sector-summary").textContent = all ?
        "Whole table · " + number(first.values.length) + " sectors · " + signed(delta) + " points" :
        "Whole table at " + chosen + " of 8 · " + signed(delta) + " sectors · " +
        signed(delta * chosen * chosen) + " points";
    }
    start.addEventListener("input", render);
    count.addEventListener("change", render);
    render();
  }

  const control = (key, label, choices) => ({
    key, label, default: choices[0][0], options: choices
  });
  const direction = control("dir", "Rays", [["camera","Camera"], ["diffuse","Diffuse"]]);
  const size = control("size", "Grid", [["1024","1024³"],["256","256³"],["4096","4096³"]]);
  const filter = control("filter", "Occupancy", [["","Off"],["-mask","8³ cells"]]);
  const count = control("count", "Original keys",
    [["50000","50,000"],["10000","10,000"],["250000","250,000"]]);
  const cpu = control("area", "Domain", [["shader128","Shader · 128 bit"],
    ["shader64","Shader · 64 bit"],["asset64","Pak"],
    ["ecs","ECS"],["ecs-rebuild","ECS rebuild"]]);
  const builds = (id, name) => [1,2,3].map(i => [id+i, name+" · "+i]);
  const gpuRun = control("run", "GPU and build",
    [["local","RTX 5080 · initial"],...builds("repeat","RTX 5080"),...builds("a6000","RTX A6000")]);
  const cpuRun = control("run", "CPU and build", [["local","7975WX · initial"],...builds("repeat","7975WX"),
    ...builds("xeon","Xeon"),...builds("gb10","DGX Spark GB10")]);
  const val = B.ctrlVal;
  const num = (field, title, width = 98, format = "0,0.000") =>
    ({field, title, width, type: "number", format});
  const method = {field: "method", title: "Method", width: 140};
  const series = (rows, id) => rows.filter(r => r.exact && r.trial === val(id,"run") &&
    r.workload === val(id, "dir") + "-" + val(id, "size") &&
    r.method.endsWith("-mask") === !!val(id, "filter"));

  function firstWin(row, baseline, pass = "pass_ns") {
    if (row === baseline) return "baseline";
    const saved = baseline[pass] - row[pass];
    const extra = row.setup_ns - baseline.setup_ns;
    if (saved > 0) return String(Math.max(1, Math.floor(extra / saved) + 1));
    return saved === 0 && extra < 0 ? "1" : "never";
  }

  function card(id, title, subtitle, controls, build) {
    B.createCard(id, {id: "plot-" + id, title, subtitle, controls,
      tableHeight: 200, plotHeight: 330, async render(key) {
        const {rows, columns, field, label, note} = build(key);
        const max = Math.max(...rows.map(r => r[field]));
        const source = B.colSource(rows.map((r, i) => ({...r, pos: i,
          color: B.css(r.method.startsWith("chm") ? "teal" : "blue") || "#2499b6"})));
        const plot = B.makeFigure(key, {x_range: [0, max * 1.1 || 1],
          y_range: [rows.length - .45, -.55], x_axis_label: label});
        B.applyDiscreteTicks(plot.yaxis, rows.map(r => r.method));
        const bars = plot.hbar({source, y: {field: "pos"}, left: 0,
          right: {field}, height: .68, fill_color: {field: "color"},
          line_alpha: 0, nonselection_fill_alpha: .23});
        B.addHover(plot, [bars], [["Method","@method"], [label,"@" + field + "{0,0.0000}"]]);
        await B.mountLinkedView(key, {source, columns, plot, note});
      }});
  }

  B.boot(async () => {
    const response = await fetch("measurements.json");
    if (!response.ok) throw new Error("Missing measurements");
    const data = await response.json();
    drawScene();
    $("slice").addEventListener("input", drawScene);
    sectorMaps(data);
    card("counters", "Requests and sectors", "RTX 5080 · 1024³ · 16,384 rays",
      [direction, filter], id => ({
        rows: data.counters.filter(r => r.workload === val(id,"dir") + "-1024" &&
          r.method.endsWith("-mask") === !!val(id,"filter")),
        field: "l1", label: "Global load sectors per sample",
        columns: [method,num("l1","L1 / sample"),num("l2","L2 / sample"),num("ratio","L1 / request")],
        note: "Whole-kernel Nsight Compute counters. The grid permits collisions."
      }));
    card("spatial", "Ray throughput", "65,536 rays · 64 samples each",
      [gpuRun, size, direction, filter, control("unit","Show",[["rate","Grays/s"],["ms","ms"]])],
      id => ({
        rows: series(data.spatial,id).map(r => ({...r,rate:r.rays/r.pass_ns,ms:r.pass_ns/1e6,
          mib:r.bytes/1048576,miss:100*r.misses/r.queries})),
        field: val(id,"unit"), label: val(id,"unit")==="rate" ? "Billion rays/s" : "Pass time (ms)",
        columns:[method,num("rate","Grays/s",85,"0.0000"),num("ms","ms"),num("mib","MiB"),num("miss","Miss %")],
        note: "The pass includes address generation and output writes. All exact rows passed verification."
      }));
    card("shaders","GPU shader permutations","200,000 checked queries · same PSO IDs",
      [gpuRun,count,control("unit","Show",[["us","Pass time"],["rate","Throughput"],["mib","Storage"]])],
      id => {
        const field = val(id,"unit");
        const labels = {us:"Pass time (µs)",rate:"Billion lookups/s",mib:"Resident MiB"};
        return {
          rows: data.shader.filter(r => r.trial === val(id,"run") && r.keys === +val(id,"count"))
            .map(r => ({...r,method:r.workload === "shader128" ? "128-bit mask" : "64-bit mask",
              us:r.pass_ns/1e3,rate:r.queries/r.pass_ns,setup:r.setup_ns/1e6,
              mib:r.bytes/1048576,miss:100*r.misses/r.queries})),
          field, label:labels[field],
          columns:[method,num("us","Pass µs"),num("rate","Glookup/s"),num("setup","Setup ms"),
            num("mib","MiB"),num("miss","Miss %")],
          note:"Both CUDA views verify the original mask before reading the 32-bit PSO ID."
        };
      });
    card("cpu","Lookup cost", "200,000 queries per pass",
      [cpuRun,cpu,count,control("kind","Probe stream",[["ns","Independent"],["dep","Dependent"]])], id => {
        const rows = data.cpu.filter(r => r.trial === val(id,"run") &&
          r.workload === val(id,"area") && r.original === +val(id,"count"));
        const base = rows.find(r => r.method === "unordered");
        const pass = val(id,"kind") === "ns" ? "pass_ns" : "chain_ns";
        return {
          rows: rows.map(r => ({...r,ns:r.pass_ns/r.queries,dep:r.chain_ns/r.queries,
            ms:r.setup_ns/1e6,mib:r.bytes/1048576,miss:100*r.misses/r.queries,first:firstWin(r,base,pass)})),
          field:val(id,"kind"),label:"Nanoseconds per lookup",
          columns:[method,num("ns","ns / probe"),num("dep","Chain ns"),num("ms","Setup ms"),
            num("mib","MiB"),num("miss","Miss %"),{field:"first",title:"First K",width:104}],
          note:"First K compares setup and complete passes with std::unordered_map for the selected probe stream."
        };
      });
    card("reuse","Amortizing spatial setup","Total cost includes construction and repeated passes",
      [gpuRun,size,direction,filter,control("base","Baseline",[["tree","Tree"],["cuco5","cuco 0.5"],["chm-first","First solution"],["tagged","Tagged pilot"],["unfiltered","Unfiltered first solution"]]),
       control("k","Passes",[["100","100"],["1","1"],["10000","10,000"],["1000000","1,000,000"]])],
      id => {
        const rows = series(data.spatial,id);
        const base = val(id,"base") === "unfiltered" ? data.spatial.find(r => r.trial === val(id,"run") && r.workload === rows[0].workload && r.method === "chm-first") : rows.find(r => r.method === val(id,"base") + val(id,"filter"));
        const k = Number(val(id,"k"));
        return { rows: rows.map(r => {
          return {...r, first:firstWin(r,base),
            build:r.setup_ns/1e6,total:(r.setup_ns + k * r.pass_ns)/1e6};
        }), field:"total",label:"Total time (ms)",
        columns:[method,num("build","Setup ms"),num("total","Total ms",125),{field:"first",title:"First K",width:104}],
        note:"The first K is a strict, lasting win against the selected baseline."};
      });
  }).catch(error => {
    $("counters").textContent = "Could not load the study. " + error.message;
    console.error(error);
  });
})();
