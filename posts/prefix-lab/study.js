/* Copyright (c) 2026 Trent Nelson
 * SPDX-License-Identifier: Apache-2.0 */
(function () {
  "use strict";
  const root = document.querySelector(".prefix-study.trace");
  const phone = root.dataset.study === "phone";

  // Update only the requested part of the page. Keep keyboard focus on its button.
  function panel(host, groups, render) {
    const params = new URL(location.href).searchParams;
    const state = {};
    const output = document.createElement("div");
    output.className = "result";
    output.setAttribute("aria-live", "polite");
    for (const [key, label, options] of groups) {
      const selected = params.get(key);
      state[key] = options.find(([id]) => id === selected)?.[0] ?? options[0][0];
      const controls = document.createElement("div");
      controls.className = "choices";
      controls.setAttribute("role", "group");
      controls.setAttribute("aria-label", label);
      for (const [id, title] of options) {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = title;
        b.setAttribute("aria-pressed", String(id === state[key]));
        b.onclick = () => {
          state[key] = id;
          for (const other of controls.children) {
            other.setAttribute("aria-pressed", String(other === b));
          }
          const url = new URL(location.href);
          url.searchParams.set(key, id);
          url.hash = host.closest("section").id;
          history.replaceState(history.state, "", url);
          render(output, state);
        };
        controls.append(b);
      }
      host.append(controls);
    }
    host.append(output);
    render(output, state);
    host.hidden = false;
  }

  // The four examples are ASCII. One shorter candidate drops one character.
  const words = {
    disobedience: [["di", 4487], ["so", 6499], ["bed", 8270], ["ience", 13684]],
    civil: [["civil", 2942]],
    primes: [["prime", 3539], ["s", 2015]],
    thermochronologic: [["the", 1996], ["rm", 10867], ["och", 11663],
      ["ron", 4948], ["olo", 12898], ["gic", 12863]],
  };
  function wordTrace(el, {word}) {
    const pieces = words[word];
    let position = 0, tries = 0, rows = "", tiles = "";
    for (const [part, id] of pieces) {
      const end = position + part.length;
      const misses = word.length - end;
      const token = (position ? "##" : "") + part;
      tiles += `<div class="piece"><strong>${token}</strong>ID ${id}
        <div class="muted">[${position}, ${end})</div></div>`;
      rows += `<div class="calls"><span class="mono">${token}</span>
        <div class="marks" aria-hidden="true">${"<i></i>".repeat(misses)}<i class="hit"></i></div>
        <span>${misses + 1} ${misses ? "tries" : "try"}</span></div>`;
      position = end;
      tries += misses + 1;
    }
    el.innerHTML = `<div class="line"><strong>Output tokens</strong>
      <span class="muted">Byte offsets in the normalized word</span></div>
      <div class="tokens">${tiles}</div>
      <div class="line"><strong>Hugging Face 0.22.2 · Trying shorter strings</strong>
        <span class="muted">Each row ends on a match</span></div>
      ${rows}<div class="summary">${tries} ${tries === 1 ? "candidate" : "candidates"} in the shortening loop</div>
      <div>PhString makes one exact lookup${pieces.length === 1 ? "." :
        `, then ${pieces.length} longest-prefix calls, including ${pieces.length - 1} for continuations.`}</div>`;
  }

  // Lengths retained by the two sample columns, and the longest verified key.
  const numbers = [
    ["1201200", [7, 6, 4], 7, "Jersey City, NJ"],
    ["1201201", [7, 6, 4], 4, "New Jersey"],
    ["1203200", [7, 6, 5, 4], 6, "Connecticut"],
    ["1203400", [7, 6, 5, 4], 5, "Connecticut"],
    ["1670233", [7, 4], 0, "No map entry"],
  ];
  function phoneTrace(el, {exchange}) {
    const [, keep, hit, place] = numbers.find(([id]) => id === exchange);
    const lengths = [7, 6, 5, 4];
    const row = (title, cells) =>
      `<div class="digits"><strong>${title}</strong>${lengths.map(cells).join("")}</div>`;
    function test(n, filter) {
      if (n < hit) return '<span class="skip">Stop</span>';
      if (filter && !keep.includes(n)) return '<span class="skip">Skip</span>';
      return n === hit ? '<span class="match">Hit</span>' : '<span class="check">Miss</span>';
    }
    el.innerHTML = `<div class="line"><strong>Longest matching prefix</strong>
      <span class="muted">Country code + area code + exchange</span></div>
      ${row("Digits", n => `<span>${n}</span>`)}
      ${row("Key", n => `<span class="mono head">${exchange.slice(0, n)}</span>`)}
      ${row("Google", n => test(n, false))}
      ${row("PhPrefix", n => test(n, true))}
      <div class="summary">${hit ? `<span class="mono">${exchange.slice(0, hit)}</span> → ` : ""}${place}</div>
      <div class="muted">Samples ${exchange.slice(0, 3)} and ${exchange.slice(3, 5)} leave lengths ${keep.join(", ")}. Stop means an earlier hit ended the search.</div>`;
  }
  if (phone) {
    panel(root, [["exchange", "Exchange", numbers.map(([id]) => [id, id])]], phoneTrace);
  } else {
    panel(root, [["word", "Normalized word", Object.keys(words).map(id => [id, id])]], wordTrace);
  }

  const colors = ["blue", "emerald", "amber", "slate"];
  const names = phone ? [["stock", "libphonenumber"], ["ph", "PhPrefix"],
    ["numeric", "Integer search"], ["control", "Repeat of stock code"]] :
    [["hf", "Hugging Face"], ["ph", "PhString + PhPrefix"],
      ["map", "Rust AHashMap"], ["hf_copy", "Second stock model"]];
  const stages = {
    phone: [["map", "Map lookup"], ["geo", "Geocode"], ["parse", "Parse + geocode"]],
    current: [["encode_fresh", "Encode · fresh"], ["encode_warm", "Encode · warm"],
      ["model_fresh", "Model · fresh"], ["model_warm", "Model · warm"],
      ["unique", "Distinct"], ["unique_whole", "Distinct · whole"],
      ["unique_split", "Distinct · split"], ["setup", "Build tokenizer"]],
    earlier: [["split", "Split words"], ["whole", "Whole hits"], ["model", "All words"],
      ["encode", "Encode question"], ["setup", "Build model"]],
  };

  function plot(el, rows, stage, version) {
    const unit = stage === "setup" ? "ms/build" : stage.startsWith("encode") ? "µs/question" :
      phone ? stage === "map" ? "ns/number" : "µs/number" : "ns/pretoken";
    const divisor = unit.startsWith("ms") ? 1e6 : unit.startsWith("µs") ? 1e3 : 1;
    const data = names.map(([method, name]) => {
      const values = rows.filter(r => r.method === method).map(r => r.ns / divisor);
      const sorted = values.slice().sort((a, b) => a - b);
      const n = sorted.length;
      if (n !== (phone ? 7 : 8) || !values.every(v => v > 0)) throw Error("Missing pass timings");
      const median = (sorted[Math.floor(n / 2)] + sorted[Math.floor((n - 1) / 2)]) / 2;
      const label = method === "hf_copy" && version === "current" ? "Trie control" : name;
      return {name:label, values, median};
    });
    const max = Math.max(...data.flatMap(d => d.values));
    const tick = Math.pow(10, Math.floor(Math.log10(max)) - 1);
    const limit = 4 * Math.ceil(max / (4 * tick)) * tick;
    const pct = v => 100 * v / limit;
    const num = v => v.toFixed(divisor === 1e3 ? 3 : 2);
    const item = ({name, values, median}, i) => {
      const samples = values.map((v, j) => `<i class="sample" title="Pass ${j + 1} · ${num(v)} ${unit}"
        style="left:${pct(v)}%;top:${[50, 24, 76][j % 3]}%"></i>`).join("");
      return `<div class="series" style="--series:var(--ph-${colors[i]})">
        <div class="line"><strong>${name}</strong><span>${num(median)} ${unit}</span></div>
        <div class="track" aria-hidden="true"><div class="bar" style="width:${pct(median)}%"></div>${samples}</div></div>`;
    };
    const open = el.querySelector("details")?.open;
    const points = data.map(d => `<div class="raw"><b>${d.name}</b> · ${d.values.map(num).join(" · ")}</div>`).join("");
    el.innerHTML = `<div class="line"><strong>${Number(rows[0].count).toLocaleString("en-US")} ${unit.split("/")[1]}${+rows[0].count === 1 ? "" : "s"} per pass</strong>
      <span class="muted">Bar = median · Dots = passes · Lower is faster</span></div>
      ${data.map(item).join("")}<div class="axis muted"><span>0</span><span>${limit / 2}</span><span>${limit} ${unit}</span></div>
      <details ${open ? "open" : ""}><summary>Show each pass in ${unit}</summary>${points}</details>`;
  }

  // The measurements contain only numeric fields and unquoted identifiers.
  async function csv(file) {
    const response = await fetch(file);
    if (!response.ok) throw Error(file);
    const [header, ...body] = (await response.text()).trim().split(/\r?\n/);
    const keys = header.split(",");
    return body.map(line => {
      const cols = line.split(",");
      return Object.fromEntries(keys.map((k, i) => [k, cols[i]]));
    });
  }
  async function read(file) {
    return (await csv(file)).map(r => {
      return phone ? {stage:r.stage, stream:r.dataset, run:r.order === "forward" ? "1" : "2",
        method:r.method, count:r.count, ns:r.ns / r.count, warmup:+r.pass < 0} :
        {stage:r.mode, run:r.trial, method:r.method, count:r.records, ns:r.elapsed_ns / r.records};
    }).filter(r => !r.warmup);
  }
  const first = read("results.csv");
  const charts = document.querySelectorAll(".prefix-study.compare");
  const ready = Array.from(charts, chart => {
    const version = chart.dataset.study;
    const suffix = version === "earlier" ? "0" : "";
    const controls = [["stage" + suffix, "Work timed", stages[version]]];
    if (phone) controls.push(["stream", "Input order", [["shuffle", "Shuffled"], ["sorted", "Sorted"]]]);
    controls.push(["run" + suffix, "Measurement run", [["1", "First run"], ["2", "Repeat"]]]);
    return (suffix ? read("results-0.22.2.csv") : first).then(data => {
      panel(chart, controls, (el, state) => {
        const stage = state["stage" + suffix];
        const run = state["run" + suffix];
        const rows = data.filter(r => r.stage === stage && r.run === run && r.stream === state.stream);
        plot(el, rows, stage, version);
      });
    }).catch(() => {
      chart.hidden = false;
      chart.textContent = "The pass data could not be loaded. See the tables and linked CSV files.";
    });
  });

  const estimate = document.querySelector(".prefix-study.estimate");
  if (estimate) {
    const volumes = [["198011", "198,011"], ["10000", "10,000"], ["1000000", "1 million"], ["2000000", "2 million"]];
    ready.push(Promise.all([first, csv("setup.csv")]).then(([passes, setup]) => {
      const cost = ["forward", "reverse"].map((order, i) => {
        const build = setup.find(r => r.stage === "map" && r.dataset === "shuffle" && r.order === order);
        return names.slice(0, 3).map(([id, label]) => {
          const values = passes.filter(r => r.stage === "map" && r.stream === "shuffle" &&
            r.run === String(i + 1) && r.method === id).map(r => r.ns).sort((a, b) => a - b);
          return {label, setup:+build[id], median:values[3]};
        });
      });
      panel(estimate, [["queries", "Shuffled map lookups", volumes]], (el, {queries}) => {
        const columns = cost.map((run, i) => {
          const totals = run.map(m => (m.setup + (+queries) * m.median) / 1e6);
          const best = Math.min(...totals);
          const lines = run.map((m, j) => `<div class="line${totals[j] === best ? " best" : ""}">
            <span>${m.label}</span><span>${totals[j].toFixed(2)} ms</span></div>`);
          return `<div><div class="muted">${i ? "Repeat" : "First run"}</div>${lines.join("")}</div>`;
        });
        el.innerHTML = `<strong>Estimated time for ${(+queries).toLocaleString("en-US")} shuffled lookups</strong>
          <div class="totals">${columns.join("")}</div>
          <div class="muted">Includes one map build. Lowest total in bold.</div>`;
      });
    }).catch(() => {
      estimate.hidden = false;
      estimate.textContent = "Couldn't load the setup or timing data. See the CSV links below.";
    }));
  }

  // A late CSV can move the section a reader linked to. Chrome may still
  // apply a pending frame of its smooth fragment scroll after the jump.
  const initial = document.getElementById(location.hash.slice(1));
  if (initial?.closest("main")) {
    const input = new AbortController();
    for (const event of ["wheel", "touchstart", "pointerdown", "keydown"]) {
      window.addEventListener(event, () => input.abort(), {passive:true, signal:input.signal});
    }
    Promise.all(ready).then(async () => {
      await document.fonts.ready;
      for (let frame = 0; frame < 2; ++frame) {
        await new Promise(requestAnimationFrame);
        if (input.signal.aborted || location.hash !== "#" + initial.id) break;
        initial.scrollIntoView({behavior:"instant"});
      }
      input.abort();
    });
  }
})();
