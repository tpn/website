// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Trent Nelson
// Interactive LHS Vertical Timeline, Monthly Velocity Chart, and Release/PR Archive.

(function () {
  const ERA_META = {
    hand:    { label: "I · Hand-Written",   short: "Hand-Written", years: "2018–2021" },
    copilot: { label: "II · Vim + Copilot", short: "Vim + Copilot", years: "2022–2025" },
    codex:   { label: "III · Codex",        short: "Codex",         years: "Q1–Q2 2026" },
    carbon:  { label: "IV · Carbon",        short: "Carbon",        years: "Nov–Dec 2026" },
  };

  function fmtNum(n) {
    return Number(n).toLocaleString("en-US");
  }

  function fmtShortK(n) {
    if (n >= 1000) {
      const k = n / 1000;
      return (k >= 100 ? Math.round(k) : k.toFixed(1).replace(/\.0$/, "")) + "k";
    }
    return String(n);
  }

  function buildDiffBlocks(ins, dels) {
    const total = Math.max(1, ins + dels);
    const slots = 5;
    const insBlocks = ins === 0 ? 0 : Math.max(1, Math.round((ins / total) * slots));
    const delBlocks = dels === 0 ? 0 : Math.min(slots - insBlocks, Math.max(1, Math.round((dels / total) * slots)));
    let html = '<span class="ph-ms-blocks" aria-hidden="true">';
    for (let i = 0; i < slots; i++) {
      const cls = i < insBlocks ? "ins" : (i < insBlocks + delBlocks ? "del" : "");
      html += `<span class="ph-ms-blk ${cls}"></span>`;
    }
    html += "</span>";
    return html;
  }

  function renderEraCards(data, onSelectEra) {
    const mount = document.getElementById("ph-era-strip");
    if (!mount) return;
    const firstByEra = {};
    for (const ms of data.milestones) {
      if (!firstByEra[ms.era]) firstByEra[ms.era] = ms.id;
    }
    mount.innerHTML = data.eras.map((e, idx) => `
      <button type="button" class="ph-era-card" data-era="${e.id}" data-target="${firstByEra[e.id] || ""}">
        <div class="ph-era-eyebrow">Era 0${idx + 1} // ${e.window}</div>
        <div class="ph-era-title">${e.name}</div>
        <div class="ph-era-metric">${fmtNum(e.commits)} commits</div>
        <div class="ph-era-sub">${e.releases}<br>${fmtShortK(e.end_loc)} first-party LOC</div>
      </button>
    `).join("");

    mount.querySelectorAll(".ph-era-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        const era = btn.dataset.era;
        const targetId = btn.dataset.target;
        if (onSelectEra) onSelectEra(era);
        const el = targetId && document.getElementById(targetId);
        if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
  }

  function renderVelocityChart(data) {
    const wrap = document.getElementById("ph-velocity-svg-wrap");
    const readout = document.getElementById("ph-velocity-readout");
    if (!wrap) return;

    let scaleMode = "sqrt";
    const months = data.monthly;
    const maxCommits = Math.max(...months.map((m) => m.total_commits));

    // Interpolate approximate monthly LOC from milestone LOC anchors
    const locAnchors = [
      { ym: "2018-05", loc: 3900 },
      { ym: "2018-08", loc: 25496 },
      { ym: "2018-10", loc: 61400 },
      { ym: "2018-12", loc: 72226 },
      { ym: "2019-05", loc: 85124 },
      { ym: "2020-05", loc: 106741 },
      { ym: "2021-01", loc: 114811 },
      { ym: "2023-02", loc: 151252 },
      { ym: "2024-11", loc: 176475 },
      { ym: "2026-02", loc: 238841 },
      { ym: "2026-03", loc: 247388 },
      { ym: "2026-04", loc: 238455 },
      { ym: "2026-11", loc: 244293 },
      { ym: "2026-12", loc: 398653 },
    ];

    function locAt(ym) {
      let cur = locAnchors[0].loc;
      for (let i = 0; i < locAnchors.length; i++) {
        if (ym >= locAnchors[i].ym) cur = locAnchors[i].loc;
      }
      return cur;
    }

    const maxLoc = 400000;

    function draw() {
      const W = 1120;
      const H = 215;
      const padL = 44;
      const padR = 54;
      const padT = 18;
      const padB = 30;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;
      const step = plotW / months.length;
      const barW = Math.max(2.6, step - 2.0);

      const yGrid = [0.25, 0.5, 0.75, 1.0].map((f) => {
        const y = padT + plotH * (1 - f);
        const val = scaleMode === "sqrt"
          ? Math.round(Math.pow(f * Math.sqrt(maxCommits), 2))
          : Math.round(f * maxCommits);
        return `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--tpn-border)" stroke-dasharray="3,3" stroke-width="1"/>
                <text x="${padL - 7}" y="${(y + 4).toFixed(1)}" text-anchor="end" fill="var(--tpn-text-muted)" font-family="'Comic Mono NF', monospace" font-size="10.5">${val}</text>`;
      }).join("");

      const locTicks = [100000, 200000, 300000, 400000].map((lv) => {
        const y = padT + plotH * (1 - lv / maxLoc);
        return `<text x="${W - padR + 7}" y="${(y + 4).toFixed(1)}" text-anchor="start" fill="var(--tpn-text-muted)" font-family="'Comic Mono NF', monospace" font-size="10.5">${lv / 1000}k</text>`;
      }).join("");

      const locPts = months.map((m, i) => {
        const x = padL + i * step + barW / 2;
        const lv = locAt(m.ym);
        const y = padT + plotH * (1 - lv / maxLoc);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      }).join(" ");

      const bars = months.map((m, i) => {
        const x = padL + i * step;
        const v = m.total_commits;
        const ratio = v === 0 ? 0 : (
          scaleMode === "sqrt"
            ? Math.sqrt(v) / Math.sqrt(maxCommits)
            : v / maxCommits
        );
        const bh = v === 0 ? 1.5 : Math.max(3.5, ratio * plotH);
        const y = padT + plotH - bh;
        const colorVar = `var(--ph-${m.era})`;
        const op = v === 0 ? "0.22" : "0.92";
        const lv = locAt(m.ym);
        return `<g class="ph-mbar" data-ym="${m.ym}" data-c="${v}" data-tr="${m.tracer_commits}" data-ph="${m.repo_commits}" data-era="${m.era}" data-loc="${lv}">
          <rect x="${x.toFixed(1)}" y="${padT}" width="${step.toFixed(1)}" height="${plotH}" fill="transparent"/>
          <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="1.8" fill="${colorVar}" opacity="${op}"/>
        </g>`;
      }).join("");

      const xLabels = months.map((m, i) => {
        if (m.ym === "2018-05" || m.ym.endsWith("-01")) {
          const x = padL + i * step;
          return `<text x="${x.toFixed(1)}" y="${H - 9}" fill="var(--tpn-text-muted)" font-family="'Comic Mono NF', monospace" font-size="11">${m.ym.slice(0, 4)}</text>`;
        }
        return "";
      }).join("");

      wrap.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Monthly PerfectHash commits and first-party lines of code from May 2018 through December 2026">
          ${yGrid}
          ${locTicks}
          <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--tpn-border-strong)" stroke-width="1"/>
          ${bars}
          <polyline fill="none" stroke="var(--tpn-text-heading)" stroke-opacity="0.62" stroke-width="1.8" stroke-dasharray="4,3" points="${locPts}"/>
          ${xLabels}
        </svg>
      `;

      wrap.querySelectorAll(".ph-mbar").forEach((g) => {
        g.addEventListener("mouseenter", () => {
          if (!readout) return;
          const ym = g.dataset.ym;
          const c = Number(g.dataset.c);
          const tr = Number(g.dataset.tr);
          const ph = Number(g.dataset.ph);
          const era = ERA_META[g.dataset.era]?.short || g.dataset.era;
          const loc = Number(g.dataset.loc);
          const detail = tr > 0 ? ` (${tr} in tpn/tracer, ${ph} in tpn/perfecthash)` : "";
          readout.innerHTML = `<span><strong>${ym}</strong> · ${era} · <strong>${fmtNum(c)}</strong> commits${detail}</span><span>~${fmtNum(loc)} first-party LOC</span>`;
        });
      });
    }

    draw();

    document.querySelectorAll("[data-velocity-scale]").forEach((btn) => {
      btn.addEventListener("click", () => {
        scaleMode = btn.dataset.velocityScale;
        document.querySelectorAll("[data-velocity-scale]").forEach((b) => b.classList.toggle("active", b === btn));
        draw();
      });
    });
  }

  function hydrateMilestoneCards(data) {
    for (const ms of data.milestones) {
      const card = document.getElementById(ms.id);
      if (!card) continue;
      card.setAttribute("data-era", ms.era);
      const heading = card.querySelector("h2, h3, h4");
      const eraLabel = ERA_META[ms.era]?.short || ms.era;
      const diffBlocks = buildDiffBlocks(ms.ins, ms.dels);
      const delPart = ms.dels > 0 ? ` <span class="ph-ms-del">−${fmtNum(ms.dels)}</span>` : "";
      const bar = document.createElement("div");
      bar.className = "ph-ms-telemetry";
      bar.innerHTML = `
        <span class="ph-ms-date">${ms.date}</span>
        <a class="ph-ms-pill" href="${ms.url}" target="_blank" rel="noopener">${ms.badge} ↗</a>
        <span>${eraLabel}</span>
        <span class="ph-ms-diff">
          <strong>${fmtNum(ms.commits)}</strong> commits ·
          <span class="ph-ms-ins">+${fmtNum(ms.ins)}</span>${delPart}
          ${diffBlocks}
        </span>
        <span class="ph-ms-loc">${fmtShortK(ms.loc)} LOC</span>
      `;
      if (heading) {
        heading.before(bar);
      } else {
        card.prepend(bar);
      }
    }
  }

  function buildLhsTimeline(data) {
    const rail = document.getElementById("ph-lhs-rail");
    const list = document.getElementById("ph-rail-list");
    const progressTxt = document.getElementById("ph-rail-progress");
    const mobileBtn = document.getElementById("ph-rail-mobile-toggle");
    if (!rail || !list) return null;

    const maxChurn = Math.max(...data.milestones.map((m) => m.ins + m.dels));
    const eraCommits = Object.fromEntries(data.eras.map((e) => [e.id, e.commits]));

    let html = '<div class="ph-rail-beam" id="ph-rail-beam"></div>';
    let lastEra = null;

    for (const ms of data.milestones) {
      if (ms.era !== lastEra) {
        const meta = ERA_META[ms.era];
        html += `<div class="ph-rail-era-divider" data-era="${ms.era}">
          <span>${meta.label}</span>
          <span>${fmtNum(eraCommits[ms.era] || 0)}c</span>
        </div>`;
        lastEra = ms.era;
      }
      const churn = ms.ins + ms.dels;
      const totalPct = Math.max(10, Math.round((Math.sqrt(churn) / Math.sqrt(maxChurn)) * 100));
      const insShare = churn > 0 ? Math.round((ms.ins / churn) * totalPct) : totalPct;
      const delShare = Math.max(0, totalPct - insShare);
      const statStr = ms.dels > 0
        ? `${ms.commits}c · +${fmtShortK(ms.ins)}/−${fmtShortK(ms.dels)}`
        : `${ms.commits}c · +${fmtShortK(ms.ins)}`;

      html += `
        <a class="ph-rail-node" href="#${ms.id}" data-node-id="${ms.id}" data-era="${ms.era}">
          <div class="ph-rn-top">
            <span class="ph-rn-date">${ms.date}</span>
            <span class="ph-rn-badge">${ms.badge}</span>
          </div>
          <div class="ph-rn-title">${ms.short_title}</div>
          <div class="ph-rn-bar-row">
            <div class="ph-rn-bar-track" title="${fmtNum(ms.commits)} commits, +${fmtNum(ms.ins)} / -${fmtNum(ms.dels)} lines">
              <span class="ph-rn-bar-ins" style="width:${insShare}%"></span>
              <span class="ph-rn-bar-del" style="width:${delShare}%"></span>
            </div>
            <span class="ph-rn-stat">${statStr}</span>
          </div>
        </a>
      `;
    }
    list.innerHTML = html;

    const beam = document.getElementById("ph-rail-beam");
    const nodeEls = [...list.querySelectorAll(".ph-rail-node")];
    const scrollBox = rail.querySelector(".ph-rail-scroll");

    function setActive(id, scrollRail = true) {
      const idx = nodeEls.findIndex((n) => n.dataset.nodeId === id);
      if (idx < 0) return;
      nodeEls.forEach((n, i) => {
        n.classList.toggle("is-active", i === idx);
        n.classList.toggle("is-passed", i < idx);
      });
      document.querySelectorAll(".ph-ms").forEach((el) => {
        el.classList.toggle("is-active", el.id === id);
      });

      const activeNode = nodeEls[idx];
      if (beam && activeNode) {
        const y = activeNode.offsetTop + 14;
        beam.style.height = `${Math.max(8, y)}px`;
      }
      if (progressTxt) {
        progressTxt.textContent = `${idx + 1} / ${nodeEls.length}`;
      }
      if (mobileBtn) {
        const ms = data.milestones[idx];
        mobileBtn.textContent = `${ms.date} · ${ms.short_title} ▾`;
      }
      if (scrollRail && scrollBox && activeNode && window.innerWidth > 1080) {
        const targetScroll = activeNode.offsetTop - scrollBox.clientHeight / 2 + activeNode.offsetHeight / 2;
        scrollBox.scrollTo({ top: Math.max(0, targetScroll), behavior: "smooth" });
      }
    }

    nodeEls.forEach((a) => {
      a.addEventListener("click", (ev) => {
        const id = a.dataset.nodeId;
        const target = document.getElementById(id);
        if (target) {
          ev.preventDefault();
          history.replaceState(null, "", `#${id}`);
          target.scrollIntoView({ behavior: "smooth", block: "start" });
          setActive(id, false);
          rail.classList.remove("is-open");
        }
      });
    });

    if (mobileBtn) {
      mobileBtn.addEventListener("click", () => {
        rail.classList.toggle("is-open");
      });
    }

    function filterEra(era) {
      rail.querySelectorAll(".ph-rail-filter").forEach((b) => {
        b.classList.toggle("active", b.dataset.filterEra === era);
      });
      document.querySelectorAll(".ph-era-card").forEach((c) => {
        c.classList.toggle("is-selected", era !== "all" && c.dataset.era === era);
      });
      list.querySelectorAll(".ph-rail-node, .ph-rail-era-divider").forEach((el) => {
        const match = era === "all" || el.dataset.era === era;
        el.classList.toggle("is-filtered-out", !match);
      });
    }

    rail.querySelectorAll(".ph-rail-filter").forEach((btn) => {
      btn.addEventListener("click", () => {
        filterEra(btn.dataset.filterEra);
      });
    });

    // Scroll-spy across all 20 milestones
    const sectionEls = data.milestones
      .map((m) => document.getElementById(m.id))
      .filter(Boolean);

    let ticking = false;
    function onScroll() {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        ticking = false;
        const probeY = window.innerHeight * 0.28;
        let current = sectionEls[0]?.id;
        for (const sec of sectionEls) {
          const rect = sec.getBoundingClientRect();
          if (rect.top <= probeY) {
            current = sec.id;
          } else {
            break;
          }
        }
        if (current) setActive(current, true);
      });
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    return { filterEra, setActive };
  }

  function renderPerfExplorer(data) {
    const mount = document.getElementById("ph-perf-body");
    const subEl = document.getElementById("ph-perf-subtitle");
    const kpiEl = document.getElementById("ph-perf-kpis");
    const readout = document.getElementById("ph-perf-readout");
    if (!mount || !data.perf) return;

    let tab = "sys32";

    function draw() {
      if (tab === "sys32") {
        const rows = data.perf.sys32_sweep;
        const maxCpu = Math.max(...rows.map((r) => r.user_cpu_s));
        const maxWall = Math.max(...rows.map((r) => r.wall_s));
        if (subEl) {
          subEl.textContent = "Controlled 2026 replay across historical Windows binaries on identical hardware (tornado: AMD Ryzen 9 7950X3D 16C/32T, DDR5-6000, all 13,637 Windows System32 PE export tables, --NoFileIo). Colored bar = total solver User CPU-seconds across 32 threads; thin gray bar = end-to-end wall-clock seconds (including NTFS mmap of 13,637 .keys files).";
        }
        if (kpiEl) {
          kpiEl.innerHTML = `
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">Zero-Resize CPU Drop</div><div class="ph-perf-kpi-val">90.5×</div><div class="ph-perf-kpi-sub">436.2s (v0.42) → 4.82s (2026)</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">Wall-Clock Drop</div><div class="ph-perf-kpi-val">4.9×</div><div class="ph-perf-kpi-sub">34.04s → 6.94s (~6s NTFS floor)</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">Attempts Across 13,637</div><div class="ph-perf-kpi-val">13.1× fewer</div><div class="ph-perf-kpi-sub">744,723 → 56,665 (4.15/table)</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">WPA Fix (69f69dc4)</div><div class="ph-perf-kpi-val">1,435×</div><div class="ph-perf-kpi-sub">1,796% → 0.7% kernel CPU (tn11)</div></div>
          `;
        }
        mount.innerHTML = rows.map((r, idx) => {
          const cpuPct = Math.max(1.5, (r.user_cpu_s / maxCpu) * 100);
          const wallPct = Math.max(1.5, (r.wall_s / maxWall) * 100);
          return `
            <div class="ph-perf-row" data-era="${r.era}" data-idx="${idx}">
              <div class="ph-perf-row-lbl">
                <div class="ph-perf-row-name"><span class="ph-era-dot"></span>${r.label}</div>
                <div class="ph-perf-row-sub" title="${r.sub}">${r.sub}</div>
              </div>
              <div class="ph-perf-bar-wrap">
                <div class="ph-perf-track" title="User CPU: ${r.user_cpu_s.toFixed(2)}s"><div class="ph-perf-fill" style="width:${cpuPct.toFixed(1)}%"></div></div>
                <div class="ph-perf-track is-thin" title="Wall clock: ${r.wall_s.toFixed(2)}s"><div class="ph-perf-fill is-secondary" style="width:${wallPct.toFixed(1)}%"></div></div>
              </div>
              <div class="ph-perf-row-val">
                <strong>${r.user_cpu_s.toFixed(2)} CPU-s</strong> · ${r.wall_s.toFixed(2)}s
                <span>${r.speedup_cpu} · ${fmtNum(r.attempts)} att</span>
              </div>
            </div>
          `;
        }).join("");
        if (readout) {
          readout.textContent = "Hover any release row for architectural notes. Note v0.34-PGO only finished quickly because its 18-attempt threshold silently doubled 1,356 tables via TableResize.";
        }
        mount.querySelectorAll(".ph-perf-row").forEach((el) => {
          el.addEventListener("mouseenter", () => {
            const r = rows[Number(el.dataset.idx)];
            if (readout && r) {
              readout.innerHTML = `<strong>${r.label}</strong>: ${r.note} (Resizes: <strong>${fmtNum(r.resizes)}</strong> · Attempts: <strong>${fmtNum(r.attempts)}</strong>)`;
            }
          });
        });
      } else if (tab === "prob") {
        const rows = data.perf.hash_tradeoff;
        const maxLog = Math.log10(1000000);
        const maxCyc = 22.0;
        if (subEl) {
          subEl.textContent = "Zero-resize solve effort vs. scalar lookup speed across 12 hash configurations (including MultiplyShiftRX before and after PR #142 odd-seed bijections), combining the 322,307-row March 2020 cougar Parquet archive (N >= 25,000 keys) with a live 24-table hard corpus replay (set1: HologramWorld_31016 through msedge_283263) on tornado. Colored bar = log10 expected attempts at 0 resizes (shorter is better); thin gray bar = scalar lookup TSC cycles (shorter is faster).";
        }
        if (kpiEl) {
          kpiEl.innerHTML = `
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">HologramWorld_31016</div><div class="ph-perf-kpi-val">200,385 → 2</div><div class="ph-perf-kpi-sub">MultiplyShiftR vs MulXorShiftMulRX</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">msedge_283263 (283K)</div><div class="ph-perf-kpi-val">Timeout → 6 att</div><div class="ph-perf-kpi-sub">MSR (>12s) vs MulXorShiftMulRX</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">24-Table set1 CPU</div><div class="ph-perf-kpi-val">417× less CPU</div><div class="ph-perf-kpi-sub">229.3s (MSR) → 0.55s (MXSMRX)</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">Jenkins Lookup Tax</div><div class="ph-perf-kpi-val">4.3× slower</div><div class="ph-perf-kpi-sub">18.98 vs 4.37–4.45 TSC cycles</div></div>
          `;
        }
        mount.innerHTML = rows.map((r, idx) => {
          const attPct = Math.max(3.5, (Math.log10(Math.max(1.5, r.pred_25k)) / maxLog) * 100);
          const cycPct = Math.max(3.5, (r.tsc_cycles / maxCyc) * 100);
          return `
            <div class="ph-perf-row" data-era="${r.era}" data-idx="${idx}">
              <div class="ph-perf-row-lbl">
                <div class="ph-perf-row-name"><span class="ph-era-dot"></span>${r.hash}</div>
                <div class="ph-perf-row-sub" title="${r.pred_label} · set1: ${r.set1_cpu_s}">${r.pred_label} · set1: ${r.set1_cpu_s}</div>
              </div>
              <div class="ph-perf-bar-wrap">
                <div class="ph-perf-track" title="Expected attempts (log10 scale): ${r.pred_label}"><div class="ph-perf-fill" style="width:${attPct.toFixed(1)}%"></div></div>
                <div class="ph-perf-track is-thin" title="Scalar lookup: ${r.tsc_cycles} TSC cycles (${r.ns_tornado} ns)"><div class="ph-perf-fill is-secondary" style="width:${cycPct.toFixed(1)}%"></div></div>
              </div>
              <div class="ph-perf-row-val">
                <strong>${r.hw_attempts}</strong>
                <span>${r.tsc_cycles.toFixed(2)} TSC cyc (${r.ns_tornado.toFixed(2)} ns)</span>
              </div>
            </div>
          `;
        }).join("");
        if (readout) {
          readout.textContent = "Hover any hash family for its algebraic solve-probability vs. lookup-latency diagnosis.";
        }
        mount.querySelectorAll(".ph-perf-row").forEach((el) => {
          el.addEventListener("mouseenter", () => {
            const r = rows[Number(el.dataset.idx)];
            if (readout && r) {
              readout.innerHTML = `<strong>${r.hash}</strong>: ${r.note}`;
            }
          });
        });
      } else {
        const rows = data.perf.lookup_latency;
        const maxNs = Math.max(...rows.map((r) => r.ns));
        const maxMk = Math.max(...rows.map((r) => r.mkeys_s));
        if (subEl) {
          subEl.textContent = "Lowest observed single-core CPU lookup latency across L1/L2-resident 31,016-key tables (HologramWorld_31016): from 2018 compiled Jenkins C routines through seeded immediate rotates, MultiplyShiftR, maskless MultiplyShiftRX + Assigned16, and 2026 RawDog Loop-in-JIT / AOT C++20. Colored bar = latency in ns/key (shorter is faster); thin gray bar = single-core throughput (Mkeys/s).";
        }
        if (kpiEl) {
          kpiEl.innerHTML = `
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">1-Core CPU Latency</div><div class="ph-perf-kpi-val">4.52 → 0.541 ns</div><div class="ph-perf-kpi-sub">8.4× drop (15.5× vs 2018 Zen 2!)</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">1-Core Throughput</div><div class="ph-perf-kpi-val">1.85 Gkeys/s</div><div class="ph-perf-kpi-sub">Apple M1 AOT · 1.70G Cortex-X925</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">RawDog JIT Compile</div><div class="ph-perf-kpi-val">12–40 µs</div><div class="ph-perf-kpi-sub">83–91× faster than LLVM OrcJIT</div></div>
            <div class="ph-perf-kpi"><div class="ph-perf-kpi-lbl">GPU CTA __shared__</div><div class="ph-perf-kpi-val">888 Gkeys/s</div><div class="ph-perf-kpi-sub">203.1 Gkeys/s @ 24M L2 Pilot</div></div>
          `;
        }
        mount.innerHTML = rows.map((r, idx) => {
          const nsPct = Math.max(3.0, (r.ns / maxNs) * 100);
          const mkPct = Math.max(3.0, (r.mkeys_s / maxMk) * 100);
          return `
            <div class="ph-perf-row" data-era="${r.era}" data-idx="${idx}">
              <div class="ph-perf-row-lbl">
                <div class="ph-perf-row-name"><span class="ph-era-dot"></span>${r.stage}</div>
                <div class="ph-perf-row-sub" title="${r.sub}">${r.sub}</div>
              </div>
              <div class="ph-perf-bar-wrap">
                <div class="ph-perf-track" title="${r.ns} ns/key"><div class="ph-perf-fill" style="width:${nsPct.toFixed(1)}%"></div></div>
                <div class="ph-perf-track is-thin" title="${fmtNum(r.mkeys_s)} Mkeys/s"><div class="ph-perf-fill is-secondary" style="width:${mkPct.toFixed(1)}%"></div></div>
              </div>
              <div class="ph-perf-row-val">
                <strong>${r.ns.toFixed(3)} ns/key</strong>
                <span>${fmtNum(r.mkeys_s)} Mkeys/s</span>
              </div>
            </div>
          `;
        }).join("");
        if (readout) {
          readout.textContent = "Hover any lookup tier for cycle counts and cross-architecture details.";
        }
        mount.querySelectorAll(".ph-perf-row").forEach((el) => {
          el.addEventListener("mouseenter", () => {
            const r = rows[Number(el.dataset.idx)];
            if (readout && r) {
              readout.innerHTML = `<strong>${r.stage}</strong>: ${r.cycles_note} — ${r.sub}`;
            }
          });
        });
      }
    }

    document.querySelectorAll("[data-perf-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        tab = btn.dataset.perfTab;
        document.querySelectorAll("[data-perf-tab]").forEach((b) => b.classList.toggle("active", b === btn));
        draw();
      });
    });

    draw();
  }

  function renderSfrSuite(data) {
    const suite = document.getElementById("ph-sfr-suite");
    if (!suite || !data.perf || !data.perf.hash_tradeoff) return;

    const rows = data.perf.hash_tradeoff;
    const paretoWrap = document.getElementById("ph-pareto-svg-wrap");
    const inspectorEl = document.getElementById("ph-sfr-inspector");
    const bflyMount = document.getElementById("ph-bfly-rows");
    const hmBody = document.getElementById("ph-hm-tbody");

    let metric = "hologram"; // "hologram" | "msedge" | "sfr25k"
    let bflySort = "tradeoff"; // "tradeoff" | "chrono" | "lookup"
    let selectedId = "xsmrx";

    const ERA_COLOR_VAR = {
      hand: "var(--ph-hand)",
      copilot: "var(--ph-copilot)",
      codex: "var(--ph-codex)",
      carbon: "var(--ph-carbon)",
    };

    function getRow(id) {
      return rows.find((r) => r.id === id) || rows[rows.length - 1];
    }

    function metricVal(r) {
      if (metric === "hologram") return r.att_hologram; // null => unsolved ceiling
      if (metric === "msedge") return r.att_msedge;     // null => timeout/unsolved ceiling
      return r.pred_25k >= 999999 ? null : r.pred_25k;
    }

    function fmtAttShort(v, isTimeoutLabel) {
      if (v === null || v === undefined) return isTimeoutLabel || "TIMEOUT";
      if (v >= 100000) return `${Math.round(v / 1000)}K`;
      if (v >= 10000) return `${(v / 1000).toFixed(1).replace(/\.0$/, "")}K`;
      if (v >= 1000) return fmtNum(Math.round(v));
      if (!Number.isInteger(v)) return v.toFixed(2);
      return String(v);
    }

    function updateInspector() {
      if (!inspectorEl) return;
      const r = getRow(selectedId);
      const holStr = r.att_hologram == null ? "Unsolved @ 2N" : `${fmtNum(r.att_hologram)} att`;
      const mseStr = r.att_msedge == null ? "Timeout / Unsolved @ 2N" : `${fmtNum(r.att_msedge)} att`;
      inspectorEl.setAttribute("data-era", r.era);
      inspectorEl.innerHTML = `
        <div class="ph-sfr-insp-top">
          <span><span class="ph-era-dot"></span><strong>${r.hash}</strong> · <span style="color:var(--tpn-text-muted)">${r.ops}</span></span>
          <span>Lookup: <strong>${r.tsc_cycles.toFixed(2)} TSC cyc</strong> (${r.ns_tornado.toFixed(2)} ns) · HologramWorld: <strong>${holStr}</strong> · msedge: <strong>${mseStr}</strong></span>
        </div>
        <div class="ph-sfr-insp-formula">${r.formula}</div>
        <div class="ph-sfr-insp-note">${r.note}</div>
      `;

      suite.querySelectorAll("[data-hash-id]").forEach((el) => {
        el.classList.toggle("is-selected", el.dataset.hashId === selectedId);
      });
    }

    function drawPareto() {
      if (!paretoWrap) return;
      const W = 880;
      const H = 456;
      const padL = 74;
      const padR = 34;
      const padT = 62;
      const padB = 54;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;

      // X-axis: log2(tsc_cycles) from 3.95 to 22.8 so 4.37..6.80 RX/rotate cluster has breathing room
      const minXLog = Math.log2(3.95);
      const maxXLog = Math.log2(22.8);
      function xOf(cyc) {
        const t = (Math.log2(cyc) - minXLog) / (maxXLog - minXLog);
        return padL + Math.max(0, Math.min(1, t)) * plotW;
      }

      // Y-axis: log10(attempts) from -0.28 (~0.52 att, leaving clean room below 2.05 bound) up to 5.85 (ceiling above)
      const minYLog = -0.28;
      const maxYLog = 5.85;
      const ceilingY = padT - 4;
      function yOf(att) {
        if (att === null || att === undefined) return ceilingY;
        const clamped = Math.max(1.0, Math.min(650000, att));
        const t = (Math.log10(clamped) - minYLog) / (maxYLog - minYLog);
        return padT + plotH * (1 - t);
      }

      // Grid lines
      const yTicks = [
        { v: 1, lbl: "1" },
        { v: 10, lbl: "10" },
        { v: 100, lbl: "100" },
        { v: 1000, lbl: "1K" },
        { v: 10000, lbl: "10K" },
        { v: 100000, lbl: "100K" },
      ];
      const xTicks = [
        { c: 4.37, lbl: "4.4 cyc (1.04 ns)" },
        { c: 6.0,  lbl: "6 cyc (1.4 ns)" },
        { c: 9.0,  lbl: "9 cyc (2.1 ns)" },
        { c: 14.0, lbl: "14 cyc (3.3 ns)" },
        { c: 19.5, lbl: "19.5 cyc (4.6 ns)" },
      ];

      // Ideal bottom-left zone: <= 5.35 cycles & <= 18 attempts
      const idealX2 = xOf(5.35);
      const idealY1 = yOf(18);
      const idealY2 = padT + plotH;
      const limitY = yOf(2.05);

      const pts = rows.map((r) => {
        const val = metricVal(r);
        let px = xOf(r.tsc_cycles);
        // Slightly nudge identical-cycle MSRX ('23 vs '26) horizontally by ±4px when both sit on the ceiling
        if (val === null && r.id === "msrx_v062") px -= 5;
        if (val === null && r.id === "msrx_odd") px += 5;
        return {
          r,
          val,
          x: px,
          y: yOf(val),
          isRight: r.tsc_cycles >= 12.0,
        };
      });

      // Collision-free vertical relaxation per side; ceiling labels start cleanly below the banner box
      function relaxLabels(group) {
        const sorted = [...group].sort((a, b) => (a.y - b.y) || (a.r.year - b.r.year));
        const minGap = 17.5;
        const topBound = padT + 18;
        const botBound = padT + plotH - 24;
        sorted.forEach((p) => {
          const seedY = p.r.id === "ms4rx" ? (p.y - 10) : p.y;
          p.ly = Math.max(topBound, Math.min(botBound, seedY));
        });
        for (let pass = 0; pass < 6; pass++) {
          for (let i = 1; i < sorted.length; i++) {
            if (sorted[i].ly - sorted[i - 1].ly < minGap) {
              sorted[i].ly = sorted[i - 1].ly + minGap;
            }
          }
          if (sorted.length && sorted[sorted.length - 1].ly > botBound) {
            sorted[sorted.length - 1].ly = botBound;
            for (let i = sorted.length - 2; i >= 0; i--) {
              if (sorted[i + 1].ly - sorted[i].ly < minGap) {
                sorted[i].ly = Math.max(topBound, sorted[i + 1].ly - minGap);
              }
            }
          }
        }
        return sorted;
      }

      const leftPts = relaxLabels(pts.filter((p) => !p.isRight));
      const rightPts = relaxLabels(pts.filter((p) => p.isRight));
      const allPts = [...leftPts, ...rightPts];
      const byId = Object.fromEntries(allPts.map((p) => [p.r.id, p]));

      // Historical evolution trajectory curve
      const pathOrder = ["crc32xy", "jenkins", "rmxr2", "msr", "msrx_v062", "msrx_odd", "xsmrx", "mxsmrx"];
      const pathCoords = pathOrder.map((id) => byId[id]).filter(Boolean);
      const polyPoints = pathCoords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");

      const metricTitle = metric === "hologram"
        ? "Zero-Resize Attempts on HologramWorld_31016 (log10)"
        : (metric === "msedge"
          ? "Zero-Resize Attempts on 283K-Key msedge_283263 (log10)"
          : "Expected Attempts (1/SFR) on sys32 >= 25K Keys (log10)");

      let svg = `<svg class="ph-pareto-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="2D Pareto frontier of hash solve effort versus scalar lookup latency">`;

      // Timeout / Unsolved ceiling band at top (header caption placed above ceilingY dots)
      svg += `
        <rect x="${padL}" y="${padT - 34}" width="${plotW}" height="40" rx="6"
              fill="rgba(239, 68, 68, 0.10)" stroke="rgba(239, 68, 68, 0.38)" stroke-dasharray="4,3" />
        <text x="${padL + plotW / 2}" y="${padT - 19}" text-anchor="middle" fill="var(--ph-del)" font-family="'Comic Mono NF', monospace" font-size="10.2" font-weight="700">
          ▲ 12s (32-THREAD) TIMEOUT / 0% ZERO-RESIZE CEILING (FORCED TABLERESIZE)
        </text>
      `;

      // Ideal bottom-left Holy Grail target zone (caption tucked cleanly along bottom margin below 1-att tick)
      svg += `
        <rect x="${padL}" y="${idealY1.toFixed(1)}" width="${(idealX2 - padL).toFixed(1)}" height="${(idealY2 - idealY1).toFixed(1)}" rx="8"
              fill="rgba(74, 222, 128, 0.09)" stroke="var(--ph-hand-border)" stroke-width="1.2" />
        <text x="${padL + 8}" y="${(idealY2 - 6).toFixed(1)}" fill="var(--ph-hand)" font-family="'Comic Mono NF', monospace" font-size="9.5" font-weight="700">
          ★ IDEAL FRONTIER (≤15 ATT · ~1.05 ns)
        </text>
      `;

      // Horizontal & vertical grid lines
      for (const yt of yTicks) {
        const y = yOf(yt.v);
        svg += `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--tpn-border)" stroke-dasharray="3,3" stroke-width="1" />
          <text x="${padL - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="var(--tpn-text-muted)" font-family="'Comic Mono NF', monospace" font-size="10.5">${yt.lbl}</text>
        `;
      }
      for (const xt of xTicks) {
        const x = xOf(xt.c);
        svg += `
          <line x1="${x.toFixed(1)}" y1="${padT + 14}" x2="${x.toFixed(1)}" y2="${padT + plotH}" stroke="var(--tpn-border)" stroke-dasharray="3,3" stroke-width="1" />
          <text x="${x.toFixed(1)}" y="${padT + plotH + 18}" text-anchor="middle" fill="var(--tpn-text-muted)" font-family="'Comic Mono NF', monospace" font-size="10.5">${xt.lbl}</text>
        `;
      }

      // Theoretical random-hypergraph acyclicity bound (1 / 0.4886 = 2.05 attempts)
      svg += `
        <line x1="${padL}" y1="${limitY.toFixed(1)}" x2="${W - padR}" y2="${limitY.toFixed(1)}" stroke="var(--ph-hand)" stroke-dasharray="5,4" stroke-width="1.2" opacity="0.7" />
        <text x="${(padL + plotW * 0.56).toFixed(1)}" y="${(limitY + 12).toFixed(1)}" text-anchor="middle" fill="var(--ph-hand)" font-family="'Comic Mono NF', monospace" font-size="9.6" opacity="0.9">
          Random-Hypergraph Acyclicity Bound (~2.05 attempts)
        </text>
      `;

      // Axis titles
      svg += `
        <text x="${padL + plotW / 2}" y="${H - 8}" text-anchor="middle" fill="var(--tpn-text-heading)" font-family="'Comic Mono NF', monospace" font-size="11" font-weight="700">
          ← FASTER LOOKUP · Scalar Lookup Latency on tornado (log2 TSC cycles / ns per key) · SLOWER LOOKUP →
        </text>
        <text transform="translate(17, ${padT + plotH / 2}) rotate(-90)" text-anchor="middle" fill="var(--tpn-text-heading)" font-family="'Comic Mono NF', monospace" font-size="10.8" font-weight="700">
          ${metricTitle}
        </text>
      `;

      // Evolution trajectory polyline
      if (polyPoints) {
        svg += `<polyline points="${polyPoints}" fill="none" stroke="var(--tpn-text-muted)" stroke-width="1.5" stroke-dasharray="4,4" opacity="0.48" />`;
      }

      // Leader lines first, then nodes & labels
      for (const p of allPts) {
        const lx = p.isRight ? (p.x - 14) : (p.x + 16);
        if (Math.abs(p.ly - p.y) > 2.5 || Math.abs(lx - p.x) > 12) {
          svg += `<line x1="${p.x.toFixed(1)}" y1="${p.y.toFixed(1)}" x2="${(p.isRight ? lx + 3 : lx - 3).toFixed(1)}" y2="${p.ly.toFixed(1)}" stroke="var(--tpn-border-strong)" stroke-width="1" stroke-dasharray="2,2" />`;
        }
      }

      for (const p of allPts) {
        const col = ERA_COLOR_VAR[p.r.era] || "var(--tpn-accent)";
        const isSel = p.r.id === selectedId;
        const isFail = p.val === null || p.val === undefined;
        const lx = p.isRight ? (p.x - 15) : (p.x + 17);
        const anchor = p.isRight ? "end" : "start";
        const valBadge = fmtAttShort(p.val, metric === "msedge" ? "TIMEOUT" : "0% @ 2N");
        const rad = isSel ? 7.4 : 5.8;

        svg += `
          <g class="ph-pareto-node ${isSel ? "is-selected" : ""}" data-hash-id="${p.r.id}">
            <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="12" fill="transparent" />
            <circle class="ph-node-dot" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${rad}"
                    fill="${isFail ? "var(--ph-del)" : col}" stroke="var(--tpn-bg)" stroke-width="${isSel ? 2.8 : 1.8}" />
            <text x="${lx.toFixed(1)}" y="${(p.ly + 3.6).toFixed(1)}" text-anchor="${anchor}"
                  fill="var(--tpn-text-heading)" font-family="'Comic Mono NF', monospace" font-size="10.6" font-weight="${isSel ? "700" : "600"}">
              ${p.r.short} <tspan fill="${isFail ? "var(--ph-del)" : col}" font-weight="700">[${valBadge}]</tspan>
            </text>
          </g>
        `;
      }

      svg += `</svg>`;
      paretoWrap.innerHTML = svg;

      paretoWrap.querySelectorAll(".ph-pareto-node").forEach((g) => {
        const pick = () => {
          selectedId = g.dataset.hashId;
          drawPareto();
          updateInspector();
        };
        g.addEventListener("mouseenter", pick);
        g.addEventListener("click", pick);
      });
    }

    function drawButterfly() {
      if (!bflyMount) return;
      const ordered = [...rows];
      if (bflySort === "chrono") {
        ordered.sort((a, b) => (a.year - b.year) || (a.tsc_cycles - b.tsc_cycles));
      } else if (bflySort === "lookup") {
        ordered.sort((a, b) => a.tsc_cycles - b.tsc_cycles);
      } else {
        // Default: worst solver walls at top -> clean bottom-left winners at bottom
        const score = (r) => (r.set1_cpu_num == null ? 900 : r.set1_cpu_num) + (r.att_msedge == null ? 400 : 0);
        ordered.sort((a, b) => score(b) - score(a));
      }

      const maxLogCpu = Math.log10(320 / 0.4); // 0.4s -> 320s span
      const maxCyc = 21.5;

      bflyMount.innerHTML = ordered.map((r) => {
        const isTimeout = r.att_msedge == null;
        const rawCpu = r.set1_cpu_num == null ? 300 : r.set1_cpu_num;
        const leftPct = Math.max(4, Math.min(100, (Math.log10(Math.max(0.42, rawCpu) / 0.4) / maxLogCpu) * 100));
        const rightPct = Math.max(5, Math.min(100, (r.tsc_cycles / maxCyc) * 100));
        const leftTxt = r.set1_cpu_num != null
          ? `${r.set1_cpu_num.toFixed(2)}s (${r.set1_solved.split(" ")[0]})`
          : r.set1_solved;
        const fastLookup = r.tsc_cycles <= 5.25;

        return `
          <div class="ph-bfly-row ${r.id === selectedId ? "is-selected" : ""}" data-era="${r.era}" data-hash-id="${r.id}">
            <div class="ph-bfly-left">
              <span class="ph-bfly-val">${leftTxt}</span>
              <div class="ph-bfly-track-l" title="24-table set1 solver CPU: ${r.set1_cpu_s}">
                <div class="ph-bfly-fill-l ${isTimeout ? "is-timeout" : ""}" style="width:${leftPct.toFixed(1)}%"></div>
              </div>
            </div>
            <div class="ph-bfly-mid">
              <div class="ph-bfly-name"><span class="ph-era-dot"></span>${r.short}</div>
              <div class="ph-bfly-ops">${r.ops}</div>
            </div>
            <div class="ph-bfly-right">
              <div class="ph-bfly-track-r" title="Scalar lookup on tornado: ${r.tsc_cycles.toFixed(2)} TSC cycles (${r.ns_tornado.toFixed(2)} ns/key)">
                <div class="ph-bfly-fill-r ${fastLookup ? "is-fast" : ""}" style="width:${rightPct.toFixed(1)}%"></div>
              </div>
              <span class="ph-bfly-val">${r.tsc_cycles.toFixed(2)} cyc · ${r.ns_tornado.toFixed(2)} ns</span>
            </div>
          </div>
        `;
      }).join("");

      bflyMount.querySelectorAll(".ph-bfly-row").forEach((el) => {
        const pick = () => {
          selectedId = el.dataset.hashId;
          drawPareto();
          updateInspector();
        };
        el.addEventListener("mouseenter", pick);
        el.addEventListener("click", pick);
      });
    }

    function tierClass(v) {
      if (v === null || v === undefined) return "ph-hm-tier-fail";
      if (v <= 20) return "ph-hm-tier-ideal";
      if (v <= 250) return "ph-hm-tier-good";
      if (v <= 5000) return "ph-hm-tier-warn";
      return "ph-hm-tier-hard";
    }

    function drawHeatmap() {
      if (!hmBody) return;
      const cols = ["ipv4_65k", "mshtml_37k", "hydrogen_40k", "edgehtml_44k", "hologram_31k", "msedge_283k"];
      hmBody.innerHTML = rows.map((r) => {
        const t = r.tables || {};
        const cells = cols.map((ck) => {
          const v = t[ck];
          const cls = tierClass(v);
          const txt = v == null ? (r.id === "crc32xy" ? "0% @ 2N" : "TIMEOUT") : fmtNum(v);
          return `<td class="${cls}" title="${r.hash} on ${ck}: ${txt === "TIMEOUT" ? ">12s (32-thread timeout)" : txt + " attempts"}">${txt}</td>`;
        }).join("");
        const solvedCls = r.att_msedge == null ? "ph-hm-tier-fail" : "ph-hm-tier-ideal";
        const totTxt = r.set1_total_att != null ? `${r.set1_solved.split(" ")[0]} · ${fmtShortK(r.set1_total_att)}` : r.set1_solved;
        return `
          <tr data-era="${r.era}" data-hash-id="${r.id}" style="cursor:pointer">
            <td class="ph-hm-rowhead"><span class="ph-era-dot"></span>${r.short}<small>${r.tsc_cycles.toFixed(2)} cyc (${r.ns_tornado.toFixed(2)} ns)</small></td>
            ${cells}
            <td class="${solvedCls}">${totTxt}</td>
          </tr>
        `;
      }).join("");

      hmBody.querySelectorAll("tr[data-hash-id]").forEach((tr) => {
        const pick = () => {
          selectedId = tr.dataset.hashId;
          drawPareto();
          updateInspector();
        };
        tr.addEventListener("mouseenter", pick);
        tr.addEventListener("click", pick);
      });
    }

    suite.querySelectorAll("[data-sfr-metric]").forEach((btn) => {
      btn.addEventListener("click", () => {
        metric = btn.dataset.sfrMetric;
        suite.querySelectorAll("[data-sfr-metric]").forEach((b) => b.classList.toggle("active", b === btn));
        drawPareto();
      });
    });

    suite.querySelectorAll("[data-bfly-sort]").forEach((btn) => {
      btn.addEventListener("click", () => {
        bflySort = btn.dataset.bflySort;
        suite.querySelectorAll("[data-bfly-sort]").forEach((b) => b.classList.toggle("active", b === btn));
        drawButterfly();
      });
    });

    drawPareto();
    drawButterfly();
    drawHeatmap();
    updateInspector();
  }

  function renderReleaseExplorer(data) {
    const tbody = document.getElementById("ph-ledger-tbody");
    const thead = document.getElementById("ph-ledger-thead");
    const countEl = document.getElementById("ph-ledger-count");
    const searchEl = document.getElementById("ph-ledger-search");
    if (!tbody || !thead) return;

    let mode = "tags"; // "tags" | "prs"
    let era = "all";
    let query = "";

    function update() {
      const q = query.trim().toLowerCase();
      if (mode === "tags") {
        thead.innerHTML = `<tr>
          <th>Release</th>
          <th>Date</th>
          <th>Era</th>
          <th>Commits</th>
          <th>Anchor</th>
          <th>Summary</th>
        </tr>`;
        const rows = data.tags.filter((r) => {
          if (era !== "all" && r.era !== era) return false;
          if (!q) return true;
          return (
            r.tag.toLowerCase().includes(q) ||
            r.date.includes(q) ||
            r.commit.toLowerCase().includes(q) ||
            r.summary.toLowerCase().includes(q)
          );
        });
        if (countEl) countEl.textContent = `Showing ${rows.length} of ${data.tags.length} tagged releases (v0.1 → v0.74.0; note v0.20 was skipped in 2018).`;
        tbody.innerHTML = rows.map((r) => `
          <tr data-era="${r.era}">
            <td class="mono"><a href="https://github.com/tpn/perfecthash/releases/tag/${r.tag}" target="_blank" rel="noopener"><strong>${r.tag}</strong></a></td>
            <td class="mono">${r.date}</td>
            <td class="mono"><span class="ph-era-dot"></span>${ERA_META[r.era]?.short || r.era}</td>
            <td class="mono">${r.commits}</td>
            <td class="mono"><a href="https://github.com/tpn/perfecthash/commit/${r.commit}" target="_blank" rel="noopener"><code>${r.commit}</code></a></td>
            <td>${r.summary}</td>
          </tr>
        `).join("");
      } else if (mode === "hashes") {
        thead.innerHTML = `<tr>
          <th>Hash Function</th>
          <th>Added</th>
          <th>Seeds &amp; Seeded Offsets</th>
          <th>Status</th>
          <th>Algebra &amp; Post-Mortem</th>
        </tr>`;
        const rows = (data.hashes || []).filter((r) => {
          if (era !== "all" && r.era !== era) return false;
          if (!q) return true;
          return (
            r.name.toLowerCase().includes(q) ||
            r.added.toLowerCase().includes(q) ||
            r.ref.toLowerCase().includes(q) ||
            r.offsets.toLowerCase().includes(q) ||
            r.status.toLowerCase().includes(q) ||
            r.notes.toLowerCase().includes(q)
          );
        });
        const activeCnt = (data.hashes || []).filter((h) => h.status.startsWith("Active")).length;
        const retiredCnt = (data.hashes || []).length - activeCnt;
        if (countEl) countEl.textContent = `Showing ${rows.length} of ${(data.hashes || []).length} historical hash functions (${activeCnt} active curated · ${retiredCnt} retired in PR #141).`;
        tbody.innerHTML = rows.map((r) => {
          const isAct = r.status.startsWith("Active");
          const cls = isAct ? "is-active" : "is-retired";
          return `
            <tr data-era="${r.era}">
              <td class="mono"><strong>${r.name}</strong></td>
              <td class="mono">${r.added}<br><span style="color:var(--tpn-text-muted);font-size:0.74rem">${r.ref}</span></td>
              <td class="mono">${r.seeds} seeds<br><span style="color:var(--era-fg);font-size:0.75rem">${r.offsets}</span></td>
              <td class="mono"><span class="ph-hash-status ${cls}">${r.status}</span></td>
              <td>${r.notes}</td>
            </tr>
          `;
        }).join("");
      } else {
        thead.innerHTML = `<tr>
          <th>PR Wave</th>
          <th>Window</th>
          <th>Era</th>
          <th>Subsystem</th>
          <th>Highlights</th>
        </tr>`;
        const rows = data.pr_waves.filter((r) => {
          if (era !== "all" && r.era !== era) return false;
          if (!q) return true;
          return (
            r.range.toLowerCase().includes(q) ||
            r.date.toLowerCase().includes(q) ||
            r.area.toLowerCase().includes(q) ||
            r.summary.toLowerCase().includes(q)
          );
        });
        if (countEl) countEl.textContent = `Showing ${rows.length} of ${data.pr_waves.length} 2026 agentic pull-request waves (PRs #80 → #293).`;
        tbody.innerHTML = rows.map((r) => `
          <tr data-era="${r.era}">
            <td class="mono"><strong>${r.range}</strong></td>
            <td class="mono">${r.date}</td>
            <td class="mono"><span class="ph-era-dot"></span>${ERA_META[r.era]?.short || r.era}</td>
            <td class="mono">${r.area}</td>
            <td>${r.summary}</td>
          </tr>
        `).join("");
      }
    }

    document.querySelectorAll("[data-ledger-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        mode = btn.dataset.ledgerMode;
        document.querySelectorAll("[data-ledger-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        update();
      });
    });

    document.querySelectorAll("[data-ledger-era]").forEach((btn) => {
      btn.addEventListener("click", () => {
        era = btn.dataset.ledgerEra;
        document.querySelectorAll("[data-ledger-era]").forEach((b) => b.classList.toggle("active", b === btn));
        update();
      });
    });

    if (searchEl) {
      searchEl.addEventListener("input", () => {
        query = searchEl.value || "";
        update();
      });
    }

    update();
  }

  async function init() {
    // Preserve direct fragment navigation after async hydration (mirrors 5c52e1a).
    const initialId = location.hash ? location.hash.slice(1) : "";
    const initialTarget = initialId ? document.getElementById(initialId) : null;
    const abortInput = new AbortController();
    if (initialTarget) {
      for (const evt of ["wheel", "touchstart", "keydown", "mousedown"]) {
        window.addEventListener(evt, () => abortInput.abort(), { passive: true, signal: abortInput.signal });
      }
    }

    const resp = await fetch("data/history.json");
    const data = await resp.json();

    hydrateMilestoneCards(data);
    renderVelocityChart(data);
    const lhs = buildLhsTimeline(data);
    renderEraCards(data, (era) => {
      if (lhs) lhs.filterEra(era);
    });
    renderPerfExplorer(data);
    renderSfrSuite(data);
    renderReleaseExplorer(data);

    if (initialTarget && document.fonts?.ready) {
      await document.fonts.ready;
      for (let frame = 0; frame < 2; ++frame) {
        await new Promise(requestAnimationFrame);
        if (abortInput.signal.aborted || location.hash !== "#" + initialId) break;
        initialTarget.scrollIntoView({ behavior: "instant" });
      }
      abortInput.abort();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
