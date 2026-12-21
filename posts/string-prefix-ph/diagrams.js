// Copyright (c) 2026 Trent Nelson. SPDX-License-Identifier: Apache-2.0
"use strict";

// The examples replay measurements and probes from the article's two
// key sets. Only the fixed choices below can select a trace.
(() => {
  const fmt = (n) => n.toLocaleString("en-US");
  function bucket(str) {
    const code = [...str].reduce((n, c) => n * 256 + c.charCodeAt(0), 0);
    return Math.imul(code, 0x9e3779b9) >>> 24;
  }

  function diagram(id, anchor, choices, render) {
    const root = document.getElementById("ph-" + id);
    const buttons = [...root.querySelectorAll("button")];
    function select(index) {
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
      render(root, index, buttons[index].textContent);
    }
    const url = new URL(window.location.href);
    select(Math.max(0, choices.indexOf(url.searchParams.get(id))));
    root.hidden = false;
    buttons.forEach((b, i) =>
      b.addEventListener("click", () => {
        select(i);
        const current = new URL(window.location.href);
        if (i) current.searchParams.set(id, choices[i]);
        else current.searchParams.delete(id);
        current.hash = anchor;
        history.replaceState(history.state, "", current);
      }),
    );
  }

  // Slot order and discriminating positions from the original STRING_TABLE.
  const keys = [
    "$AttrDef",
    "$BadClus",
    "$Bitmap",
    "$Boot",
    "$Extend",
    "$LogFile",
    "$MftMirr",
    "$Mft",
    "$Secure",
    "$UpCase",
    "$Volume",
    "$Cairo",
    "$INDEX_ALLOCATION",
    "$DATA",
    "????",
    ".",
  ];
  const pos = [1, 2, 2, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 0];
  const chars = keys.map((key, i) => key[pos[i]]),
    ranks = [4, 5, 6, 7, 8, 17];
  const columns = [Array(256).fill(0), Array(256).fill(0)];
  for (const key of keys) {
    if (key.length < 3) continue;
    const flag = 1 << ranks.indexOf(key.length);
    columns[0][bucket(key.slice(0, 3))] |= flag;
    if (key.length < 5) columns[1] = columns[1].map((x) => x | flag);
    else columns[1][bucket(key.slice(3, 5))] |= flag;
  }
  const bitList = (n) => ranks.map((l, i) => (n >> i) & 1);
  const line = (label, values, flags, cls = "") =>
    '<span class="name">' +
    label +
    "</span>" +
    values
      .map((x, i) => '<span class="cell ' + cls + " " + (flags[i] ? "lit" : "") + '">' + x + "</span>")
      .join("");
  diagram("ntfs", "ntfs-prefixes", ["both", "compare", "pair", "root"], (root, index, q) => {
    const oldGrid = root.querySelector("#ph-old-grid"),
      newGrid = root.querySelector("#ph-new-grid");
    const lane = keys.map((k, i) => Number(q[pos[i]] === chars[i] && k.length <= q.length));
    const active = keys.map((k, i) => i).filter((i) => lane[i]);
    oldGrid.innerHTML =
      line(
        "Slot",
        keys.map((k, i) => i),
        lane,
        "top",
      ) +
      line("UniqueChars", chars, lane) +
      line("UniqueIndex", pos, lane) +
      line(
        "Lengths",
        keys.map((k) => k.length),
        lane,
      ) +
      line(
        "Shuffle(Q)",
        pos.map((p) => q[p]),
        lane,
      ) +
      line("Candidate", lane, [], "bits");
    oldGrid.querySelectorAll(".bits").forEach((x, i) => {
      if (lane[i]) x.classList.add("set");
    });
    oldGrid.setAttribute(
      "aria-label",
      "Slots passing the byte and length checks for " + q + " are " + (active.join(" and ") || "none"),
    );
    const first = active.find((i) => q.startsWith(keys[i]));
    const out = (label, i) =>
      '<span class="answer"><span class="tag">' +
      label +
      '</span><span class="entry">' +
      (i === undefined ? "Miss" : keys[i] + " · ID " + i) +
      "</span></span>";
    const detail = active
      .slice(0, first === undefined ? active.length : active.indexOf(first) + 1)
      .map((i) => "Slot " + i + " " + keys[i] + (first === i ? " ✓" : " ×"))
      .join(" → ");
    root.querySelector("#ph-old-result").innerHTML =
      out("First match", first) + '<span class="track">' + (detail || "No slots to verify") + "</span>";
    const a = q.slice(0, 3),
      b = q.slice(3, 5),
      u = bucket(a),
      v = bucket(b),
      m = columns[0][u],
      n = columns[1][v];
    const eligible = ranks.reduce((s, l, i) => (l <= q.length ? s | (1 << i) : s), 0);
    const final = m & n & eligible,
      keep = bitList(final);
    const ids = keys.map((_, i) => i);
    const candidates = ids.filter((i) => keys[i].length < 3 || keep[ranks.indexOf(keys[i].length)]);
    candidates.sort((a, b) => keys[a].length - keys[b].length);
    const matches = (i) => q.startsWith(keys[i]);
    const lo = candidates.find(matches),
      hi = candidates.reverse().find(matches);
    newGrid.innerHTML =
      line("Length in bytes", ranks, keep, "top") +
      line(
        "Stored names",
        ranks.map((l) => keys.filter((k) => k.length === l).length),
        keep,
      ) +
      line("Offset selected", [0, 4, 0, 1, 7, 0], keep) +
      line(a + " → [0][" + u + "]", bitList(m), bitList(m)) +
      (m
        ? line(b + " → [1][" + v + "]", bitList(n), bitList(n))
        : line(
            "Column 1 skipped",
            ranks.map((x) => "–"),
            [],
          )) +
      line("Surviving lengths", keep, [], "bits");
    newGrid.querySelectorAll(".bits").forEach((x, i) => {
      if (keep[i]) x.classList.add("chosen");
    });
    newGrid.setAttribute(
      "aria-label",
      "Length mask after filtering " +
        q +
        " keeps " +
        (ranks.filter((v, i) => keep[i]).join(" and ") || "no lengths"),
    );
    root.querySelector("#ph-new-result").innerHTML =
      out("Longest", hi) + out("Shortest", lo) + out("Exact", keys.includes(q) ? keys.indexOf(q) : undefined);
    root.querySelector("#ph-ntfs-footer").textContent = [
      "First probe by length · Longest 8 B · Shortest 4 B · Exact 10 B absent",
      "Byte 5 changed · Same “r” at offset 7 → 8-byte comparison fails → 4-byte match",
      "Byte 4 changed · Second mask eliminates length 8 → only length 4 survives",
      "Byte 1 changed · Empty first mask → no graph probes",
    ][index];
  });

  diagram("layout", "string-table-layout", ["numbered", "ntfs"], (root, index) => {
    const small = index === 1;
    const fields = [
      [
        0,
        "Roots",
        1,
        small ? "2 × 2 KiB masks, Short[257]" : "8 columns · 256 × 64 bits each",
        "Empty, Start, Eligible[256] in header",
        small ? 6152 : 16384,
        "columns",
      ],
      [
        336,
        "Index",
        2,
        small ? "Assigned[32]" : "Assigned[524,288]",
        "Two CHM vertex partitions",
        small ? 128 : 2097152,
        "graph",
      ],
      [
        392,
        "Arena",
        3,
        small ? "109 original bytes" : "6,481,292 original bytes",
        "Packed key bytes",
        small ? 109 : 6481292,
        "text",
      ],
      [
        416,
        "Rows",
        3,
        small ? "16 rows · 12 B each" : "250,000 rows · 12 B each",
        "Offset, Length, Original",
        small ? 192 : 3000000,
        "rows",
      ],
      [
        440,
        "Codes",
        2,
        small ? "16 codes" : "262,144 code slots",
        "32-bit projections",
        small ? 64 : 1048576,
        "code",
      ],
      [
        464,
        "Starts",
        2,
        small ? "17 row boundaries" : "249,117 row boundaries",
        "One range per distinct code",
        small ? 128 : 1048576,
        "start",
      ],
      [
        488,
        "Lengths",
        1,
        small ? "7 selections · 60 B each" : "35 selections · 60 B each",
        "Length, Count, Offset[8], Base, Shuffle[16]",
        small ? 480 : 3840,
        "select",
      ],
      [512, "ByLength", 1, "256 selection indices", "Inline · 1,024 B of the header", 0, "inline"],
    ];
    const bytes = fields.reduce((a, f) => a + f[5], 1536 + 8);
    root.querySelector("#ph-size").textContent = fmt(bytes) + " B resident estimate";
    root.querySelector("#ph-codes").textContent =
      (small ? "16" : "249,116") + " distinct codes · " + (small ? "7" : "35") + " lengths";
    let html = '<div class="head">Header · 1,536 B</div><div></div><div class="head">Storage by field</div>';
    const types = ["PrefixRoots", "Graph", "char[]", "Row[]", "Id[]", "Id[]", "Selection[]", "Id[256]"];
    fields.forEach(([pos, name, series, desc, note, size, kind], fieldIndex) => {
      const style = 'style="--c:var(--series-' + series + ')"';
      const el = (cls, content) => '<div class="' + cls + '" ' + style + ">" + content + "</div>";
      const marks = {graph: [1, 6], rows: [3, 4, 5], start: [3, 4], text: [5, 6, 7, 8, 9, 10]}[kind] || [3];
      const ticks = Array.from({length: kind === "rows" ? 9 : kind === "text" ? 16 : 8}, (_, k) =>
        marks.includes(k) ? '<i class="mark"></i>' : "<i></i>",
      ).join("");
      const mini =
        '<div class="tiny ' +
        kind +
        '" aria-hidden="true" ' +
        (kind === "columns" && small ? 'style="grid-template-columns:repeat(2,1fr)"' : "") +
        ">" +
        (kind === "columns" && small ? "<i></i><i></i>" : ticks) +
        "</div>";
      const wire =
        '<svg class="wire" aria-hidden="true" ' +
        style +
        '><line x1="12%" y1="7" x2="87%" y2="7" ' +
        (size ? "" : 'stroke-dasharray="2 2"') +
        " />" +
        (size ? '<path style="transform:translateX(calc(87% - 6px))" d="M0 3L6 7L0 11"/>' : "") +
        "</svg>";
      html +=
        el(
          "member",
          '<span class="off">' +
            pos +
            "</span>" +
            name +
            '<span class="kind">' +
            types[fieldIndex] +
            "</span>",
        ) +
        wire +
        el(
          "heap",
          mini +
            '<div class="label">' +
            desc +
            '<span class="hint">' +
            note +
            "</span></div>" +
            (size ? '<span class="bytes">' + fmt(size) + " B</span>" : ""),
        );
    });

    root.querySelector("#ph-memory").innerHTML = html;
  });

  // Captured masks, vertex assignments and rows for the numbered index.
  // Rows use the original input ID. Vertex assignments vary between solves.
  const lengths = [
    14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40,
    41, 42, 43, 44, 45, 48, 49, 51, 52,
  ];
  const alias = {
    masks: [0x7fffe, 0x17aa0, 0x7784484f8, 0x286, 0x8083, 0x87ff, 0x83fff, 0x3fff],
    offsets: [11, 17, 18, 3, 9, 20, 19, 4],
    length: 22,
    code: "9f235db9",
    x: 112682,
    y: 501650,
    a: 15313,
    b: 139437,
    slot: 154750,
    start: 155295,
    rows: [
      ["PySys_GetObject/054214", 4026496, 54214],
      ["PySys_SetObject/054219", 4026518, 54219],
    ],
  };
  const filter = {masks: [0x1ffff8, 0x1ffff0, 0x1ffff1, 0x405dfb3, 0x84803, 0x87ff]};
  const simd = {
    masks: [0x7fffe, 0x4467e, 0x80d3e, 0x2003, 0x1103, 0x3103f],
    offsets: [14, 15, 6, 4, 12, 11, 13, 10],
    length: 16,
    code: "ccdd6bbc",
    x: 105056,
    y: 380142,
    a: 199450,
    b: 0,
    slot: 199450,
    start: 200159,
    rows: [["PySet_Add/176584", 5189087, 176584]],
  };
  const examples = [
    ["PySys_SetObject/05421{", alias],
    ["PySys_GetObject/054214", alias],
    ["PySys_SetObject/054219", alias],
    ["PyObject_IsInstance/?24578", filter],
    ["PySet_Add/176584", simd],
  ];
  const arrow =
    '<svg class="arrow" aria-hidden="true"><line x1="8%" y1="8" x2="85%" y2="8"/><path d="M0 3 L6 8 L0 13" style="transform:translateX(calc(85% - 6px))"/></svg>';
  const txt = (text, cls = "") => '<span class="' + cls + '">' + text + "</span>";
  diagram("probe", "prefix-probe", ["miss", "get", "set", "filter", "shuffle"], (root, index) => {
    const el = (x) => root.querySelector("#ph-" + x);
    const [key, d] = examples[index],
      q = key + "/payload";
    const sampled = new Set();
    let grid =
      txt("Offset", "axis") +
      txt("Bytes", "axis") +
      txt('<span class="wide">Bucket</span><span class="tiny">Bin</span>', "axis") +
      '<div class="strip">' +
      lengths.map((l, i) => "<span>" + ([0, 7, 13, 20, 26, 34].includes(i) ? l : "") + "</span>").join("") +
      "</div>" +
      txt('<span class="wide">Left</span><span class="tiny">#</span>', "right axis");
    let bits = (1n << BigInt(lengths.length)) - 1n,
      remaining = lengths;
    const counts = [];
    for (let j = 0; j < 8; j++) {
      const start = j === 0 ? 0 : 4 * j - 1,
        end = j === 0 ? 2 : 4 * j;
      const skip = j >= d.masks.length;
      const sample = q.slice(start, end + 1);
      if (!skip) {
        for (let i = start; i <= end; i++) sampled.add(i);
        bits &= BigInt(d.masks[j]);
        remaining = lengths.filter((l, i) => Boolean(bits & (1n << BigInt(i))));
        counts.push(remaining.length);
      }
      grid +=
        txt(start + "–" + end, skip ? "small" : "") +
        txt(skip ? "–" : sample) +
        txt(skip ? "–" : bucket(sample)) +
        '<div class="strip">' +
        lengths
          .map(
            (l) =>
              '<i class="' +
              (skip ? "faint" : remaining.includes(l) ? (remaining.length === 1 ? "single" : "on") : "") +
              '"></i>',
          )
          .join("") +
        "</div>" +
        txt(skip ? "–" : remaining.length, "right " + (remaining.length <= 1 ? "focus" : ""));
    }
    el("input").innerHTML = [...q].map((b, i) => txt(b, sampled.has(i) ? "sample" : "")).join("");
    el("input").setAttribute("aria-label", "Query " + q);
    el("bits").innerHTML = grid;
    el("bits").setAttribute(
      "aria-label",
      "Length candidates left after each bitmap column for " + q + " are " + counts.join(", "),
    );
    el("left").innerHTML =
      txt("Filled squares · remaining lengths in bytes", "small") +
      txt(bits ? "1 length left · " + d.length + " bytes" : "0 lengths left · graph skipped", "focus");
    el("details").hidden = !bits;
    if (!bits) {
      el("verdict").innerHTML =
        txt("Miss · empty mask at offsets 19–20", "focus") +
        txt("0 graph probes · 0 row comparisons", "small");
      return;
    }
    const take = d.offsets;
    el("length").textContent = "Lengths[" + lengths.indexOf(d.length) + "] · " + d.length + " bytes";
    el("shuffle").textContent =
      d === simd ? "16-byte SIMD shuffle · Base 0" : "Individual loads · offsets 3 through 20";
    const tape = el("tape");
    tape.style.setProperty("--len", d.length);
    tape.innerHTML =
      [...key].map((x, i) => txt(i, "offset")).join("") +
      [...key].map((x, i) => txt(x, "b " + (take.includes(i) ? "take" : ""))).join("");
    tape.setAttribute("aria-label", key + " selected offsets " + take.join(", "));
    const tag = take.map((i) => key[i]).join("");
    el("extract").innerHTML =
      txt("Offset[] · " + take.join(" "), "mono") + txt("“" + tag + "” and length → 0x" + d.code, "mono");
    const vertex = (i, n) =>
      '<div class="port line">' + txt("Assigned[" + i + "]", "label") + txt(fmt(n), "value") + "</div>";
    el("slot").textContent = "Masked sum of assigned values → slot " + fmt(d.slot);
    el("under").textContent =
      d.rows.length > 1
        ? "Underlined bytes differ from the query prefix"
        : "One candidate · full prefix comparison";
    el("graph").innerHTML =
      '<div class="lane">' +
      vertex(d.x, d.a) +
      vertex(d.y, d.b) +
      "</div>" +
      arrow +
      '<div class="port">' +
      txt("Codes[" + d.slot + "]", "label") +
      '<div class="value">0x' +
      d.code +
      " ✓</div></div>" +
      arrow +
      '<div class="port">' +
      txt("Starts · row range", "label") +
      '<div class="value">[' +
      d.start +
      ", " +
      (d.start + d.rows.length) +
      ")</div></div>";
    const hit = d.rows.find((r) => r[0] === key);
    el("rows").innerHTML =
      txt("Row", "small") +
      txt("Offset", "small wide") +
      txt("Arena bytes", "small") +
      txt("ID", "small") +
      d.rows
        .map((r, i) => {
          const state = "cell" + (r === hit ? " hit" : "");
          return (
            txt(d.start + i, state) +
            txt(r[1], state + " wide") +
            txt([...r[0]].map((v, k) => (v === key[k] ? v : txt(v, "diff"))).join(""), state + " key") +
            txt(r[2], state)
          );
        })
        .join("");
    el("verdict").innerHTML =
      txt(hit ? "Match · original ID " + fmt(hit[2]) : "Miss · neither row matches", "focus") +
      txt(hit ? hit[0] : "Final byte “{” differs from “4” and “9”", "mono");
  });
})();
