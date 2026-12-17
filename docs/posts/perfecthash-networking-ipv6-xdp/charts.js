// SPDX-FileCopyrightText: Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
"use strict";

// A strict win requires A + K*p < A_ref + K*p_ref, with integer K >= 1.
// A faster build with slower lookups can win only for a finite interval.
function winningPasses(row, ref, counts) {
  const setup = BigInt(row.build_ns) - BigInt(ref.build_ns);
  const gain = BigInt(ref.pass_ns) - BigInt(row.pass_ns);
  if (gain > 0n) {
    const first = setup < 0n ? 1n : setup / gain + 1n;
    if (first > 1n) counts?.add(Number(first - 1n)).add(Number(first));
    return String(first) + "+";
  }
  if (gain === 0n) return setup < 0n ? "1+" : "never";
  if (setup >= gain) return "never";
  const last = (-setup - 1n) / (-gain);
  counts?.add(Number(last)).add(Number(last + 1n));
  return last === 1n ? "1 only" : "1–" + last;
}

(() => {
  const B = window.PhBokeh;
  const D = window.NetworkData;
  const fmt = (n, digits = 0) => B.fmtNum(n, digits);
  const count = (rows) => rows.reduce((a, b) => a + b.networks, 0);
  const text = (field, title, width, bold = false) => ({field, title, width, bold});
  const num = (field, title, width = 100, format = "0,0") =>
    ({field, title, width, format, type: "number"});
  const choice = (key, label, options, selected) =>
    ({key, label, options, default: selected});
  const numericOptions = (values) => values.map(v => [String(v), fmt(v)]);
  const passes = [1,2,4,8,16,32,64,128,256,512,1000,10000,100000];
  const distinct = (rows, field) => [...new Set(rows.map(r => r[field]))];
  const family = {ipv4:"IPv4 LPM", ipv6:"IPv6 LPM", host128:"IPv6 hosts",
                  flow104:"104-bit flows", flow128:"128-bit flows"};
  const mixes = {uniform:"Uniform", zipf:"Zipf", miss:"Miss flood", "default-only":"Default route only (/0)"};
  const fields = {
    method: text("method", "Method", 134, true),
    memory: num("mib", "MiB", 82, "0,0.000"),
    ns: num("ns", "ns/lookup", 105, "0,0.000"),
    rate: num("rate", "Mpps", 85, "0,0.00"),
    miss: num("missPct", "Miss %", 95, "0.000"),
    pass: num("pass", "Pass ms", 95, "0,0.0000"),
    setup: num("build", "Build ms", 104, "0,0.000"),
  };
  const context = [
    text("platform", "Platform", 176), text("family", "Family", 104),
    text("workload", "Workload", 104), num("keys", "Keys"), num("queries", "Queries"),
    num("misses", "Misses"), num("build_ns", "Build ns", 130),
    num("pass_ns", "Pass ns", 125), num("bytes", "Resident B", 124),
    text("checksum", "Checksum", 180),
  ];
  const preferred = D.rows.find(r => r.family === "host128" && r.workload === "miss")
                 || D.rows.find(r => r.family === "ipv6" && r.workload === "miss")
                 || D.rows[0];
  const platformControls = () => [
    choice("platform", "Platform", distinct(D.rows, "platform").map(x => [x, x]), preferred.platform),
    choice("family", "Lookup", Object.entries(family), preferred.family),
    choice("workload", "Workload", Object.entries(mixes), preferred.workload),
  ];

  function options(id, key, values, labels = {}) {
    const menu = B.$(id + "-ctrl-" + key);
    const old = menu.value;
    if (values.join("\n") !== [...menu.options].map(o => o.value).join("\n")) {
      menu.replaceChildren(...values.map(v => new Option(labels[v] || v, v)));
      if (values.includes(old)) menu.value = old;
    }
    return menu.value;
  }

  function group(id) {
    let rows = D.rows.filter(r => r.platform === B.ctrlVal(id, "platform"));
    const f = options(id, "family", distinct(rows, "family"), family);
    rows = rows.filter(r => r.family === f);
    const w = options(id, "workload", distinct(rows, "workload"), mixes);
    rows = rows.filter(r => r.workload === w);
    const height = 68 + 38 * Math.min(6, rows.length);
    B.$(id + "-card").style.setProperty("--ph-table-h", height + "px");
    return rows.map(r => ({
      ...r, ns: r.pass_ns / r.queries, rate: r.queries * 1000 / r.pass_ns,
      pass: r.pass_ns / 1e6, build: r.build_ns / 1e6, mib: r.bytes / 1048576,
      missPct: 100 * r.misses / r.queries,
    }));
  }

  function bars(id, rows, metric, label, tips, wire = false) {
    const source = B.colSource(rows.map((r, x) => ({...r, x})));
    const targets = [10, 100, 400].map(g => [g, g * 1000 / (84 * 8)]);
    const values = rows.map(r => r[metric]);
    if (wire) values.push(...targets.map(t => t[1]));
    const top = Math.max(...values) || 1;
    const bottom = wire ? Math.min(...values) / 1.8 : 0;
    const edge = rows.length - 0.5 + (wire ? Math.max(0.9, rows.length * 0.28) : 0);
    const plot = B.makeFigure(id, {
      x_range: [-0.5, edge], y_axis_type: wire ? "log" : "linear",
      y_range: [bottom, top * (wire ? 2 : 1.13)], y_axis_label: label,
      min_border_left: 64, min_border_right: 12, min_border_bottom: 42,
    });
    const renderer = plot.vbar({
      source, x: {field:"x"}, top:{field:metric}, width:0.62, bottom,
      fill_color: {field:"color"}, line_color:null, nonselection_fill_alpha:0.25,
    });
    B.addHover(plot, [renderer], [["Method", "@method"], ...tips]);
    const labels = rows.map(r => r.method);
    const narrow = window.innerWidth < 620;
    if (narrow) [...plot.xaxis][0].major_label_text_font_size = "12px";
    // Use short plot labels while retaining complete names in tooltips and tables.
    B.applyDiscreteTicks([...plot.xaxis][0], labels.map(name =>
      name.length > 20 ? name.slice(0, 12) + "…" + name.slice(-5) : name),
      rows.length > 3 || narrow || Math.max(...labels.map(s => s.length)) > 13 ? Math.PI / 3 : 0);
    [...plot.xgrid][0].grid_line_color = null;
    if (wire) {
      for (const [gbps, mpps] of targets) {
        B.addSpan(plot, "width", mpps, B.css("amber"), "dashed", 1.5);
        plot.add_layout(new Bokeh.Label({
          x:edge - 0.025, y:mpps, text:gbps + "G", text_align:"right",
          text_baseline:"middle", text_color:B.css("fg"), text_font_size:"12px",
          text_font_style:"bold", background_fill_color:B.css("panel"), padding:3,
        }));
      }
    }
    return {source, plot};
  }

  function registerPrefix() {
    const max = Math.min(32, D.prefix.filter(r => r.rank !== null).length);
    B.createCard("mount-prefix", {
      id:"prefix", title:"Which lengths fit in the first lookup?",
      subtitle:"Rank populated lengths through /64 by network count. Teal marks selected lengths. Orange marks all others.",
      tableHeight:190, plotHeight:325,
      controls:[choice("lanes", "Length slots", numericOptions(
        Array.from({length:max}, (_, i) => i + 1)), "16")],
      async render(id) {
        const limit = Number(B.ctrlVal(id, "lanes"));
        const inLane = r => r.rank !== null && r.rank < limit;
        const total = count(D.prefix);
        const covered = count(D.prefix.filter(inLane));
        const longer = count(D.prefix.filter(r => r.bits > 64));
        const data = D.prefix.map(r => ({
          ...r, prefix:"/" + r.bits, lane: inLane(r) ? String(r.rank) : "Other",
          pct:100 * r.networks / total, color:B.css(inLane(r) ? "teal" : "amber"),
        })).sort((a, b) => b.networks - a.networks || a.bits - b.bits);
        const source = B.colSource(data);
        const plot = B.makeFigure(id, {
          x_range:[-2, 130], y_range:[0.5, 2 * Math.max(...data.map(r => r.networks))],
          y_axis_type:"log", x_axis_label:"IPv6 prefix length (bits)", y_axis_label:"Networks",
          min_border_left:65, min_border_right:20,
        });
        const ticks = window.innerWidth < 620 ? [0,32,64,96,128] : [0,16,32,48,64,80,96,112,128];
        [...plot.xaxis][0].ticker = new Bokeh.FixedTicker({ticks});
        const renderer = plot.vbar({
          source, x:{field:"bits"}, top:{field:"networks"}, bottom:0.5, width:0.88,
          fill_color:{field:"color"}, line_color:null, nonselection_fill_alpha:0.24,
        });
        B.addHover(plot, [renderer], [["Prefix","@prefix"], ["Networks","@networks{0,0}"],
          ["Share","@pct{0.0000}%"], ["Slot","@lane"]]);
        await B.mountLinkedView(id, {
          source, plot, columns:[text("prefix","Length",77,true), text("lane","Slot",67),
            num("networks","Networks",110), num("pct","Share %",95,"0.0000")],
          note:fmt(covered) + " of " + fmt(total) + " networks (" + fmt(100 * covered / total, 2) +
            "%) fit in " + limit + " slots. The remaining " + fmt(total - covered) +
            " include " + fmt(longer) + " longer than /64. Network counts do not measure traffic share.",
        });
      },
    });
  }

  function registerRate() {
    B.createCard("mount-rate", {
      id:"rate", title:"Lookup throughput and Ethernet packet budgets",
      subtitle:"One lookup per packet. Dashed lines assume 84 bytes on the wire. Bars show offline lookup rates.",
      tableHeight:145, plotHeight:340, controls:platformControls(),
      async render(id) {
        const rows = group(id).sort((a,b) => b.rate - a.rate);
        rows.forEach((r,i) => r.color = B.css(i ? "blue" : "teal"));
        const chart = bars(id, rows, "rate", "Mpps", [
          ["Mpps","@rate{0,0.00}"], ["ns/lookup","@ns{0,0.000}"], ["Misses","@missPct{0.000}%"],
        ], true);
        await B.mountLinkedView(id, {
          ...chart, columns:[fields.method, fields.rate, fields.ns, fields.miss,
            fields.memory, fields.pass, fields.setup, ...context],
          note:(rows[0].workload === "default-only" ? "Every lookup hits /0. " : "") +
            fmt(rows[0].queries) + " lookups per pass on " + fmt(rows[0].keys) +
            " keys. At 10, 100 and 400 Gb/s the budgets are 14.88, 148.81 and 595.24 Mpps. " +
            "The timings exclude packet I/O.",
        });
      },
    });
  }

  function registerReuse() {
    B.createCard("mount-reuse", {
      id:"reuse", title:"When does a faster lookup repay the build?",
      subtitle:"Total time includes one build and K query passes. The menu includes both sides of each break-even point.",
      tableHeight:145, plotHeight:320,
      controls:[...platformControls(), choice("base", "Reference", [], ""),
        choice("k","Passes (K)",numericOptions(passes),"16"),
        choice("metric","Measure",[["total","Total ms"],["build","Build ms"],
          ["pass","Pass ms"],["mib","Resident MiB"]],"total")],
      async render(id) {
        const rows = group(id);
        const methods = distinct(rows, "method");
        const baseIndex = methods.findIndex(x => /^(radix|chain|chaining)$/i.test(x));
        if (baseIndex > 0) methods.unshift(methods.splice(baseIndex,1)[0]);
        const base = options(id, "base", methods);
        const ref = rows.find(r => r.method === base);
        // Offer both sides of every observed crossing, even between presets.
        const counts = new Set([...passes, Number(B.ctrlVal(id, "k"))]);
        for (const r of rows) {
          r.win = r === ref ? "reference" : winningPasses(r, ref, counts);
        }
        const menu = numericOptions([...counts].sort((a, b) => a - b));
        const k = Number(options(id, "k", menu.map(item => item[0]), Object.fromEntries(menu)));
        const metric = B.ctrlVal(id, "metric");
        const label = {total:"Total ms",build:"Build ms",pass:"Pass ms",mib:"Resident MiB"}[metric];
        const time = r => BigInt(r.build_ns) + BigInt(k) * BigInt(r.pass_ns);
        for (const r of rows) {
          r.base = base;
          r.k = k;
          r.total = Number(time(r)) / 1e6;
          r.color = B.css(r === ref ? "slate" : time(r) < time(ref) ? "teal" : "blue");
        }
        const chart = bars(id, rows, metric, label, [
          ["Wins at K","@win"], ["Total ms","@total{0,0.000}"],
          ["Build ms","@build{0,0.000}"], ["Pass ms","@pass{0,0.0000}"], ["Resident MiB","@mib{0,0.000}"],
        ]);
        await B.mountLinkedView(id, {
          ...chart, columns:[fields.method, text("win","Wins at K",111,true), num("total","Total ms",115,"0,0.000"),
            fields.setup, fields.pass, fields.memory, fields.ns, fields.miss, num("k","Passes",96),
            text("base","Reference",150), ...context],
          note:(rows.some(r => time(r) < time(ref)) ? "Teal marks lower total time than " : "No method beats ") +
            base + " at K = " + fmt(k) + ". Wins require strictly lower time. " +
            "A trailing + includes every larger K. A range gives all winning passes. " +
            "The model repeats the measured median pass of " + fmt(ref.queries) + " queries.",
        });
      },
    });
  }

  function registerXdp() {
    B.createCard("mount-xdp", {
      id:"xdp", title:"Generated eBPF programs and array values",
      subtitle:"Five million IPv4 rules. Compare decoded instructions, encoded slots and storage.",
      tableHeight:118, plotHeight:260,
      controls:[choice("metric", "Measure", [
        ["instructions","Instructions"],["slots","64-bit slots"],
        ["mapMiB","Map value MiB"],["indexMiB","Index MiB"],
      ],"instructions")],
      async render(id) {
        const key = B.ctrlVal(id,"metric");
        const labels = {instructions:"Instructions", slots:"64-bit slots", mapMiB:"Map value MiB",indexMiB:"Index MiB"};
        const rows = D.xdp.map((r,i) => ({...r, color:B.css(i ? "teal" : "blue"),
          mapMiB:r.map_value_bytes / 1048576, indexMiB:r.index_bytes / 1048576}));
        const chart = bars(id, rows, key, labels[key], [
          ["Instructions","@instructions"], ["Slots","@slots"],
          ["Index B","@index_bytes{0,0}"], ["Map value B","@map_value_bytes{0,0}"],
        ]);
        await B.mountLinkedView(id, {
          ...chart, columns:[fields.method,num("instructions","Instructions",112),num("slots","Slots",76),
            num("index_bytes","Index B",110), num("map_value_bytes","Map value B",124),
            num("mapMiB","Map MiB",106,"0.000"), num("rules","Rules")],
          note:"The array value includes the index and keys for exact verification. " +
            "It excludes kernel allocation overhead. Offline replay does not establish kernel verifier acceptance.",
        });
      },
    });
  }

  B.boot(() => {
    registerPrefix();
    registerRate();
    registerReuse();
    registerXdp();
    for (const host of document.querySelectorAll(".ph-card-actions")) {
      const button = B.el("button","Light / dark","ph-btn");
      button.type = "button";
      button.addEventListener("click", () => {
        if (typeof window.quartoToggleColorScheme === "function") {
          window.quartoToggleColorScheme();
        } else {
          document.body.classList.toggle("quarto-dark");
        }
      });
      host.append(button);
    }
  }).catch(error => {
    document.body.dataset.phBokehError = error.message;
    console.error(error);
  });
})();
