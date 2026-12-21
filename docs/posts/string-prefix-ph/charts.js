// Copyright (c) 2026 Trent Nelson. SPDX-License-Identifier: Apache-2.0
"use strict";

(() => {
  const B = window.PhBokeh;
  const dataUrl = new URL("data/data.json", document.currentScript.src);
  const num = (field, title, format = "0,0.00", width = 105) =>
    ({field, title, type: "number", format, width});
  const text = (field, title, width = 140) => ({field, title, width});
  const choice = (key, label, options) => ({key, label, options, default: options[0][0]});
  const traffic = choice("mix", "Traffic", [["95", "95% misses"], ["0", "All hits"]]);
  const cpu = choice("arch", "Build", [
    ["native", "Threadripper · AVX-512"], ["avx2", "Threadripper · AVX2"],
    ["sve2", "GB10 · SVE2"], ["neon", "GB10 · NEON"]
  ]);
  const mode = choice("mode", "Lookup", [["exact", "Exact"], ["longest", "Longest prefix"]]);
  const corpus = {
    llvm: "LLVM", "torch-cpu": "PyTorch CPU", "torch-cuda": "PyTorch CUDA",
    docs: "Documentation URLs", routes: "HTTP routes", urls: "URL parser cases",
    tracer: "Tracer names", json: "JSON schema", ntfs: "NTFS"
  };
  const name = {
    PhString: "PhString", PhPrefix: "PhPrefix", absl: "Abseil", ptrhash_gxhash: "PtrHash + GxHash",
    scalar: "Scalar lengths", radix: "Radix", zerotrie_ascii: "ZeroTrie", aho_corasick: "Aho-Corasick",
    frozen: "Frozen", gperf: "gperf"
  };
  const tones = ["blue", "coral", "green", "purple", "amber", "cyan"];
  const run = choice("run", "Run", [["first","First"],["repeat","Repeat"]]);
  let data, repeat, roots, rootsRepeat;

  function select(id, op) {
    const arch = B.ctrlVal(id, "arch");
    const host = ["native", "avx2"].includes(arch) ? "x86" : "arm";
    const mix = Number(B.ctrlVal(id, "mix"));
    const again = B.ctrlVal(id, "run") === "repeat";
    const observations = id === "root" ? (again ? rootsRepeat : roots) : (again ? repeat : data);
    return observations.results.filter(r => r.host === host && r.mode === op && r.miss === mix &&
      (r.arch === arch || r.arch === "rust"));
  }

  async function heat(id) {
    const key = B.ctrlVal(id, "case");
    const cap = Number(B.ctrlVal(id, "cap"));
    const rows = data.positions.filter(r => r.case === key && (!cap || r.length <= cap))
      .map(r => ({...r, tail: r.length - 1 - r.offset,
        shade: Math.min(1, 0.35 + Math.log10(r.keys) * 0.23)}));
    const source = B.colSource(rows);
    const p = B.makeFigure(id, {x_axis_label: "Byte offset from start", y_axis_label: "Key length (bytes)"});
    const cells = p.rect({
      source, x: {field: "offset"}, y: {field: "length"}, width: 1, height: 1,
      fill_alpha: {field: "shade"}, fill_color: B.css("blue"), line_color: B.css("blue"),
      line_width: 0.55, selection_fill_color: B.css("coral"), nonselection_alpha: 0.13
    });
    B.addHover(p, [cells], [["Length", "@length"], ["Keys", "@keys"], ["From start", "@offset"], ["From end", "@tail"]]);
    await B.mountLinkedView(id, {source, columns: [
      num("length", "Length", "0,0"), num("keys", "Keys", "0,0"),
      num("offset", "From start", "0,0"), num("tail", "From end", "0,0")
    ], plot: p, note: "One cell per selected byte. More opaque cells represent more keys of that length. Both offsets are zero-based."});
  }

  async function trend(id) {
    const length = id === "length";
    const op = length ? "exact" : B.ctrlVal(id, "mode");
    const input = select(id, op).filter(r => r.case.startsWith(length ? "len" : "size"));
    const cycle = B.ctrlVal(id, "unit") === "cycles" && input.every(r => r.cycles != null);
    const y = cycle ? "cycles" : "ns";
    const methods = op === "exact" ? ["PhString", "absl", "ptrhash_gxhash"] :
      ["PhPrefix", "scalar", "radix", "aho_corasick", "zerotrie_ascii"];
    const points = new Map();
    for (const r of input) {
      const x = length ? Number(r.case.slice(3)) : r.n;
      if (!points.has(x)) points.set(x, {x});
      points.get(x)[r.method] = r[y];
    }
    const rows = [...points.values()].sort((a,b) => a.x - b.x);
    const source = B.colSource(rows);
    const p = B.makeFigure(id, {
      x_axis_label: length ? "Bytes per key" : "Stored keys",
      x_axis_type: length ? "linear" : "log", y_axis_label: (cycle ? "User cycles" : "ns") + " per query"
    });
    const columns = [num("x", length ? "Bytes" : "Keys", "0,0")];
    methods.forEach((m,i) => {
      const color = B.css(tones[i]);
      const pair = {source, x: {field: "x"}, y: {field: m}, legend_label: name[m]};
      p.line({...pair, line_color: color, line_width: 2.5});
      const dots = p.scatter({...pair, marker: "circle", size: 10, fill_color: color,
        line_color: B.css("panel"), nonselection_alpha: 0.2});
      B.addHover(p, [dots], [[length ? "Bytes" : "Keys", "@x{0,0}"], [name[m], "@"+m+"{0,0.00} "+y]]);
      columns.push(num(m, name[m]+" ("+y+")", "0,0.00", 137));
    });
    await B.mountLinkedView(id, {source, columns, plot: p,
      note: cycle ? "Linux user-mode hardware cycles. Each point is a median over seven checked passes." :
        "Median nanoseconds per query. This view uses wall time when cycle counters are unavailable."});
  }

  async function cost(id) {
    const [op, key] = B.ctrlVal(id, "case").split(":");
    const root = id === "root";
    const passes = root ? 1 : Number(B.ctrlVal(id, "passes"));
    const labels = root ? {...name, PhPrefix:"Filtered", original:"Original",
      scalar:"Filtered scalar", scalar_old:"Original scalar", radix_old:"Radix (old driver)",
      radix:"Radix (new driver)"} : name;
    const metric = root ? "ns" : "total";
    const input = select(id, op).filter(r => r.case === key);
    const ph = input.find(r => r.method.startsWith("Ph"));
    const rows = input.map(r => ({
      method: labels[r.method], setup: r.setup / 1e6, ns: r.ns, pass: r.pass / 1e6,
      kib: r.bytes / 1024, total: (r.setup + passes*r.pass) / 1e6,
      threshold: r === ph ? "—" : String(ph.k[r.method] ?? "Never"),
      color: B.css(r === ph ? "blue" : "teal")
    })).sort((a,b) => a[metric]-b[metric]);
    const source = B.colSource(rows);
    const p = B.makeFigure(id, {y_range: rows.map(r => r.method).reverse(),
      x_axis_label: root ? "ns/query" : "Setup + "+passes.toLocaleString()+(passes === 1 ? " pass" : " passes")+" (ms)", min_border_left: root ? 126 : 155});
    p.x_range.start = 0;
    if (root) p.below[0].ticker.desired_num_ticks = 3;
    const bars = p.hbar({source, y: {field: "method"}, right: {field: metric}, left: 0,
      height: 0.6, fill_color: {field: "color"}, line_color: null, nonselection_alpha: 0.2});
    B.addHover(p, [bars], [["Method", "@method"], root ? ["ns/query", "@ns{0,0.00}"] : ["Total ms", "@total{0,0.000}"], ["KiB", "@kib{0,0.0}"]]);
    await B.mountLinkedView(id, {source, columns: [
      text("method", "Method", root ? 116 : 140),
      ...(root ? [num("ns", "ns/query", "0,0.00", 74)] : []),
      num("setup", "Setup ms", "0,0.0000"), num("pass", "Pass ms", "0,0.000"),
      ...(root ? [] : [num("ns", "ns/query")]), num("kib", "KiB"),
      ...(root ? [] : [num("total", "Total ms", "0,0.000")]), text("threshold", "K* vs row", 100)
    ], plot: p, note: "Each pass has 40,000 queries. K* is the first whole pass after which the blue method stays strictly cheaper than that comparison. Never means no sustained win."});
  }

  async function init() {
    const response = await fetch(dataUrl);
    if (!response.ok) throw new Error("Missing benchmark data");
    data = await response.json();
    const second = await fetch(new URL("repeat-data.json", dataUrl));
    if (!second.ok) throw new Error("Missing repeat observations");
    repeat = await second.json();
    [roots, rootsRepeat] = await Promise.all(["root-data.json", "root-repeat-data.json"].map(async file => {
      const res = await fetch(new URL(file, dataUrl));
      if (!res.ok) throw new Error("Missing root-filter observations");
      return res.json();
    }));
    const sets = keys => keys.map(k => [k, corpus[k]]);
    const unit = choice("unit", "Metric", [["cycles", "Cycles if available"], ["ns", "Nanoseconds"]]);
    const inputs = [...[16,256,4096,65536,250000,1000000].map(n => ["size"+n, n.toLocaleString()+" numbered"]),
      ...sets(["tracer","ntfs","routes","docs"])];
    B.createCard("mount-root", {id:"root", title:"How much work can the filter skip?",
      subtitle:"The same queries on the original and filtered builds. Shorter bars mean faster lookup.",
      controls:[{...choice("case", "Prefixes", inputs.map(([k,label]) => ["longest:"+k, label])), default:"longest:size250000"},
        traffic, {...cpu,options:cpu.options.filter(([k]) => k === "native" || k === "sve2")}, run],
      render:cost,plotHeight:365,tableHeight:338});
    B.createCard("mount-heat", {id:"heat", title:"Where the discriminating bytes live",
      subtitle:"Diagonal bands pick out tails. Vertical bands pick out heads.",
      controls:[choice("case","Input",sets(["llvm","torch-cpu","torch-cuda","docs","routes","urls"])),
        choice("cap","Show lengths", [["150","Up to 150 B"],["64","Up to 64 B"],["0","All"]])], render:heat});
    B.createCard("mount-size", {id:"size", title:"From 16 keys to one million",
      subtitle:"Exact queries use 16-byte numbered keys. Prefix queries use numbered tracer names.",
      controls:[{...mode,default:"longest"},traffic,cpu,unit,run], render:trend});
    B.createCard("mount-length", {id:"length", title:"What does another cache line cost?",
      subtitle:"16,384 keys at each length. The last six bytes are decimal digits.",
      controls:[traffic,cpu,unit,run],render:trend});
    const workloads = [];
    for (const [op, label] of mode.options) {
      const cases = new Set(data.results.filter(r => r.mode === op).map(r => r.case));
      const inputs = [
        ...sets(["routes", "tracer", "docs", "ntfs", "llvm", "torch-cpu", "torch-cuda", "json", "urls"]),
        ...[16,256,4096,65536,250000,1000000].map(n => ["size"+n,n.toLocaleString()+" keys"]),
        ...[8,12,16,32,64,96,120,160,200].map(n => ["len"+n,n+" B keys"])
      ];
      for (const [key, text] of inputs) {
        if (cases.has(key)) workloads.push([op+":"+key, label+" · "+text]);
      }
    }
    B.createCard("mount-cost", {id:"cost", title:"When does the build pay for itself?",
      subtitle:"Compare total time at a chosen reuse count. Each row includes the resident index and verification storage.",
      controls:[{...choice("case", "Workload", workloads), default:"longest:size250000"},
        {...traffic, default:"0"}, cpu, run,
        {...choice("passes", "Passes", [1,5,10,12,13,18,19,20,21,50,100,561,562,1000,10000].map(n=>[String(n),n.toLocaleString()])), default:"10"}],
      render:cost,plotHeight:320,tableHeight:185});
  }
  // The browser can follow a fragment before the charts above it
  // have any height. Revisit that section once, unless the reader moved on.
  const target = document.getElementById(location.hash.slice(1));
  const ready = B.boot(init).catch(e => {
    document.getElementById("mount-heat").textContent = "Interactive charts could not load. Use the downloadable CSV tables below.";
    console.error(e);
  });
  if (target?.querySelector(":scope > .lookup-diagram")) {
    const input = new AbortController();
    for (const event of ["wheel", "touchstart", "pointerdown", "keydown"]) {
      window.addEventListener(event, () => input.abort(), {passive: true, signal: input.signal});
    }
    ready.then(async () => {
      await document.fonts.ready;
      if (!input.signal.aborted && location.hash === "#" + target.id) {
        target.scrollIntoView({behavior: "instant"});
      }
      input.abort();
    });
  }
})();
