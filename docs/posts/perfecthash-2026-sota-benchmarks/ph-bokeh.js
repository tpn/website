/* Copyright (c) 2026 Trent Nelson. MIT / Apache-2.0. */
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);

  function css(name) {
    return getComputedStyle(document.body || document.documentElement)
      .getPropertyValue("--ph-" + name)
      .trim();
  }

  function isDarkTheme() {
    return document.body.classList.contains("quarto-dark");
  }

  function el(tag, text = null, className = null) {
    const node = document.createElement(tag);
    if (text !== null && text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function fmtNum(v, digits = 2) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
    return Number(v).toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  const cardRegistry = [];
  const cardRenderers = new Map();
  const activeDocs = new Map();
  const csvPayloads = new Map();
  let activeModalId = null;
  let activeModalMode = "both";

  function makeDataTableStylesheet() {
    const panel = css("panel") || "#192027";
    const panelAlt = css("panel-alt") || "#141a20";
    const rowOdd = css("row-odd") || "#1d262f";
    const fg = css("fg") || "#e8eff5";
    const muted = css("muted") || "#9eb0be";
    const border = css("border") || "#2b3946";
    const accent = css("accent") || "#8fd129";
    const selectBg = css("select-bg") || "rgba(82, 180, 242, 0.24)";

    return `
      :host {
        --data-table-font-size: 12px;
        --special: ${panelAlt};
        --odd: ${rowOdd};
        --muted-text: ${muted};
        --selected: ${selectBg};
        font-family: "NVIDIA Sans", "Helvetica Neue", Arial, sans-serif;
        color: ${fg};
        background: ${panel};
      }
      .bk-data-table {
        font-family: "NVIDIA Sans", "Helvetica Neue", Arial, sans-serif;
        font-size: 12px;
        font-variant-numeric: tabular-nums;
        color: ${fg};
        background: ${panel};
      }
      .slick-header.ui-state-default,
      .slick-header-columns {
        background: ${panelAlt} !important;
        border-bottom: 1px solid ${border} !important;
      }
      .slick-header-column.ui-state-default {
        background: ${panelAlt} !important;
        color: ${muted} !important;
        font-weight: 700 !important;
        font-size: 11.5px !important;
        height: 20px !important;
        line-height: 20px !important;
        padding: 4px 7px !important;
        border-right: 1px solid ${border} !important;
      }
      .slick-header-column.ui-state-default:hover,
      .slick-header-column-sorted {
        color: ${fg} !important;
        font-style: normal !important;
      }
      .slick-sort-indicator {
        background: none !important;
        width: auto !important;
        height: auto !important;
        margin-top: 0 !important;
        margin-left: 4px !important;
        float: none !important;
        color: ${accent} !important;
        font-size: 10px !important;
      }
      .slick-sort-indicator-asc::after { content: "▲"; }
      .slick-sort-indicator-desc::after { content: "▼"; }
      .grid-canvas {
        background: ${panel} !important;
        color: ${fg} !important;
      }
      .slick-row.ui-widget-content {
        background: ${panel};
        color: ${fg};
      }
      .slick-row.odd {
        background: ${rowOdd};
      }
      .slick-row:hover {
        background: color-mix(in srgb, ${accent} 10%, ${panel});
      }
      .slick-cell {
        color: ${fg};
        padding: 4px 7px !important;
        line-height: 19px !important;
        border-bottom: 1px solid ${border} !important;
        border-right: 1px solid ${border} !important;
        cursor: pointer !important;
      }
      .slick-cell.selected,
      .slick-row.selected .slick-cell {
        background-color: ${selectBg} !important;
        border-bottom-color: ${accent} !important;
        font-weight: 600;
      }
    `;
  }

  function colSource(rows) {
    if (!rows || !rows.length) {
      return new Bokeh.ColumnDataSource({ data: {} });
    }
    const keySet = new Set();
    for (const r of rows) {
      Object.keys(r).forEach((k) => keySet.add(k));
    }
    const data = {};
    for (const k of keySet) {
      data[k] = rows.map((r) => (r[k] === undefined ? null : r[k]));
    }
    return new Bokeh.ColumnDataSource({ data });
  }

  function makeDataTable(source, columnSpecs, opts = {}) {
    const targetW = Math.max(320, (opts.targetWidth || 860) - 18);
    const baseWidths = columnSpecs.map((c) => c.width || 145);
    const sumBase = baseWidths.reduce((a, b) => a + b, 0);
    const scale = sumBase < targetW ? targetW / sumBase : 1.0;

    const columns = columnSpecs.map((c, idx) => {
      let formatter;
      if (c.type === "number") {
        formatter = new Bokeh.Tables.NumberFormatter({
          format: c.format || "0,0.00",
          text_align: c.align || "right",
          nan_format: "—",
          null_format: "—",
          font_style: c.bold ? "bold" : "normal",
        });
      } else {
        formatter = new Bokeh.Tables.StringFormatter({
          text_align: c.align || "left",
          null_format: "—",
          nan_format: "—",
          font_style: c.bold ? "bold" : "normal",
        });
      }
      return new Bokeh.Tables.TableColumn({
        field: c.field,
        title: c.title,
        width: Math.max(60, Math.floor(baseWidths[idx] * scale)),
        formatter,
        sortable: c.sortable !== false,
      });
    });

    return new Bokeh.Tables.DataTable({
      source,
      columns,
      sizing_mode: "stretch_both",
      autosize_mode: "none",
      fit_columns: false,
      selectable: true,
      multi_selectable: true,
      editable: false,
      sortable: true,
      reorderable: false,
      scroll_to_selection: true,
      index_position: null,
      row_height: opts.row_height || 28,
      stylesheets: [makeDataTableStylesheet()],
    });
  }

  function makeFigure(id, opts = {}) {
    const {
      min_border_left = 58,
      min_border_right = 20,
      min_border_top = 12,
      min_border_bottom = 46,
      tools = "tap,box_select,pan,box_zoom,wheel_zoom,crosshair,reset,save",
      ...rest
    } = opts;

    const p = Bokeh.Plotting.figure({
      name: id,
      sizing_mode: "stretch_both",
      tools,
      active_drag: "pan",
      active_tap: "auto",
      active_scroll: activeModalId === id ? "wheel_zoom" : null,
      toolbar_location: "above",
      toolbar_sticky: false,
      outline_line_color: null,
      min_border_left,
      min_border_right,
      min_border_top,
      min_border_bottom,
      background_fill_color: css("panel"),
      border_fill_color: css("panel"),
      ...rest,
    });
    p.toolbar.logo = null;
    if (p.title) {
      p.title.text_color = css("fg");
      p.title.text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      p.title.text_font_size = "12px";
      p.title.text_font_style = "bold";
    }
    for (const axis of [...p.xaxis, ...p.yaxis]) {
      axis.axis_label_text_color = css("muted");
      axis.major_label_text_color = css("fg");
      axis.axis_label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      axis.major_label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      axis.axis_label_text_font_style = "bold";
      axis.axis_label_text_font_size = "11px";
      axis.major_label_text_font_size = "10.5px";
      axis.axis_line_color = css("border");
      axis.major_tick_line_color = css("border");
      axis.minor_tick_line_color = null;
    }
    for (const grid of [...p.xgrid, ...p.ygrid]) {
      grid.grid_line_color = css("grid");
      grid.grid_line_alpha = 0.85;
      grid.grid_line_dash = [4, 3];
    }
    return p;
  }

  function applyDiscreteTicks(axis, labels, rotateRad = 0) {
    if (!axis) return;
    const target = Array.isArray(axis) ? axis[0] : axis;
    if (!target) return;
    target.ticker = new Bokeh.FixedTicker({ ticks: labels.map((_, i) => i) });
    target.major_label_overrides = new Map(labels.map((lbl, i) => [i, String(lbl)]));
    if (rotateRad) target.major_label_orientation = rotateRad;
  }

  function addSpan(p, dimension, location, color = null, dash = "dashed", width = 1.6) {
    p.add_layout(
      new Bokeh.Span({
        location,
        dimension,
        line_color: color || css("muted"),
        line_dash: dash,
        line_width: width,
        line_alpha: 0.85,
      })
    );
  }

  function addHover(p, renderers, tooltips) {
    p.add_tools(
      new Bokeh.HoverTool({
        renderers,
        tooltips,
        point_policy: "follow_mouse",
      })
    );
  }

  function desiredLegendCols(width, count) {
    const cap = width < 480 ? 2 : width < 760 ? 3 : width < 1080 ? 4 : 6;
    return Math.max(1, Math.min(count || 1, cap));
  }

  function styleLegends(p, targetWidth) {
    for (const legend of [...p.center, ...p.above].filter((x) => x instanceof Bokeh.Legend)) {
      legend.click_policy = "hide";
      legend.label_text_color = css("fg");
      legend.label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      legend.label_text_font_size = "10.5px";
      legend.background_fill_color = css("panel");
      legend.background_fill_alpha = 0.94;
      legend.border_line_color = null;
      legend.orientation = "horizontal";
      legend.ncols = desiredLegendCols(targetWidth, legend.items?.length || 1);
      legend.spacing = 10;
      legend.padding = 3;
      legend.margin = 4;
      if (p.center.includes(legend)) {
        p.center = p.center.filter((x) => x !== legend);
        p.add_layout(legend, "above");
      }
    }
  }

  function linkSourcesByKey(primarySource, secondarySources, keyField) {
    let syncing = false;
    const allSecondary = Array.isArray(secondarySources) ? secondarySources : [secondarySources];

    primarySource.selected.properties.indices.change.connect(() => {
      if (syncing) return;
      syncing = true;
      try {
        const pKeys = primarySource.data[keyField] || [];
        const chosen = new Set(primarySource.selected.indices.map((idx) => pKeys[idx]));
        for (const sec of allSecondary) {
          const sKeys = sec.data[keyField] || [];
          const nextIdx = [];
          if (chosen.size > 0) {
            for (let i = 0; i < sKeys.length; i++) {
              if (chosen.has(sKeys[i])) nextIdx.push(i);
            }
          }
          sec.selected.indices = nextIdx;
        }
      } finally {
        syncing = false;
      }
    });

    for (const sec of allSecondary) {
      sec.selected.properties.indices.change.connect(() => {
        if (syncing) return;
        syncing = true;
        try {
          const sKeys = sec.data[keyField] || [];
          const chosen = new Set(sec.selected.indices.map((idx) => sKeys[idx]));
          const pKeys = primarySource.data[keyField] || [];
          const pNext = [];
          if (chosen.size > 0) {
            for (let i = 0; i < pKeys.length; i++) {
              if (chosen.has(pKeys[i])) pNext.push(i);
            }
          }
          primarySource.selected.indices = pNext;
          for (const other of allSecondary) {
            if (other === sec) continue;
            const oKeys = other.data[keyField] || [];
            const oNext = [];
            if (chosen.size > 0) {
              for (let i = 0; i < oKeys.length; i++) {
                if (chosen.has(oKeys[i])) oNext.push(i);
              }
            }
            other.selected.indices = oNext;
          }
        } finally {
          syncing = false;
        }
      });
    }
  }

  function updateSelectionButtons(id) {
    const entry = activeDocs.get(id);
    const count = entry?.source?.selected?.indices?.length || 0;
    const cardClear = $(id + "-clear-sel");
    if (cardClear) {
      cardClear.hidden = count === 0;
      cardClear.textContent = `Selected: ${count} · Clear ×`;
    }
    if (activeModalId === id) {
      const dlgClear = $("ph-dialog-clear-sel");
      if (dlgClear) {
        dlgClear.hidden = count === 0;
        dlgClear.textContent = `Selected: ${count} · Clear ×`;
      }
    }
  }

  function clearSelection(id) {
    const entry = activeDocs.get(id);
    if (!entry) return;
    if (entry.source) entry.source.selected.indices = [];
    for (const s of entry.extraSources || []) {
      s.selected.indices = [];
    }
    updateSelectionButtons(id);
  }

  function disposeCardDoc(id) {
    const old = activeDocs.get(id);
    if (old) {
      for (const v of old.views || []) {
        try {
          v.remove();
        } catch (_) {}
      }
      try {
        old.doc?.clear();
      } catch (_) {}
      activeDocs.delete(id);
    }
    const tblEl = $(id + "-table-inner");
    const pltEl = $(id + "-plot-inner");
    if (tblEl) tblEl.replaceChildren();
    if (pltEl) pltEl.replaceChildren();
  }

  async function mountLinkedView(id, payload) {
    const {
      source,
      extraSources = [],
      columns = [],
      plot,
      plots = null,
      note = "",
      tableOpts = {},
    } = payload;

    disposeCardDoc(id);

    const tblEl = $(id + "-table-inner");
    const pltEl = $(id + "-plot-inner");
    const cardEl = $(id + "-card");
    if (!tblEl || !pltEl || !cardEl) return;

    const targetWidth = pltEl.getBoundingClientRect().width || cardEl.getBoundingClientRect().width || 860;
    let plotRoot = plot;
    if (plots && Array.isArray(plots)) {
      for (const sub of plots) styleLegends(sub, targetWidth / plots.length);
      plotRoot = Bokeh.Plotting.gridplot([plots], {
        sizing_mode: "stretch_both",
        toolbar_location: "above",
        merge_tools: true,
      });
    } else if (plotRoot) {
      styleLegends(plotRoot, targetWidth);
    }

    const dataTable = makeDataTable(source, columns, { ...tableOpts, targetWidth });
    const doc = new Bokeh.Document();
    doc.add_root(dataTable);
    doc.add_root(plotRoot);

    const viewManager = await Bokeh.embed.add_document_standalone(doc, cardEl, [tblEl, pltEl]);
    const views = [...viewManager];

    activeDocs.set(id, { doc, views, source, extraSources, plotRoot, dataTable });

    // Cache CSV export columns & rows directly from source + columnSpecs
    const headers = columns.map((c) => c.title || c.field);
    const len = source.get_length() || 0;
    const rows = [];
    for (let i = 0; i < len; i++) {
      rows.push(columns.map((c) => (source.data[c.field] ? source.data[c.field][i] : "")));
    }
    csvPayloads.set(id, { headers, rows });

    const noteEl = $(id + "-note");
    if (noteEl) noteEl.textContent = note || "";
    if (activeModalId === id && $("ph-dialog-note")) {
      $("ph-dialog-note").textContent = note || "";
    }

    source.selected.properties.indices.change.connect(() => updateSelectionButtons(id));
    updateSelectionButtons(id);

    for (const btnId of [id + "-pop-chart", id + "-pop-both"]) {
      const b = $(btnId);
      if (b) b.disabled = false;
    }

    triggerReflow(id);
  }

  function triggerReflow(id = null) {
    const ids = id ? [id] : [...activeDocs.keys()];
    for (const cid of ids) {
      const entry = activeDocs.get(cid);
      if (!entry) continue;
      const pltEl = $(cid + "-plot-inner");
      const w = pltEl?.getBoundingClientRect().width || window.innerWidth;
      if (entry.plotRoot && entry.plotRoot.above) {
        for (const legend of entry.plotRoot.above.filter((x) => x instanceof Bokeh.Legend)) {
          legend.ncols = desiredLegendCols(w, legend.items?.length || 1);
        }
      }
      for (const v of entry.views || []) {
        try {
          v.after_resize?.();
          v.update_layout?.();
          v.invalidate_layout?.();
        } catch (_) {}
      }
    }
    window.dispatchEvent(new Event("resize"));
    requestAnimationFrame(() => {
      window.dispatchEvent(new Event("resize"));
      for (const cid of ids) {
        const entry = activeDocs.get(cid);
        if (!entry) continue;
        for (const v of entry.views || []) {
          try {
            v.after_resize?.();
            v.update_layout?.();
            v.invalidate_layout?.();
          } catch (_) {}
        }
      }
    });
  }

  function downloadCsv(id) {
    const payload = csvPayloads.get(id);
    if (!payload) return;
    const esc = (v) => {
      if (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v))) return "";
      const s = String(v);
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [
      payload.headers.map(esc).join(","),
      ...payload.rows.map((r) => r.map(esc).join(",")),
    ];
    const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = el("a");
    a.href = url;
    a.download = `${id}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function setCardViewMode(id, mode) {
    const card = $(id + "-card");
    if (!card) return;
    card.dataset.viewMode = mode;
    card.querySelectorAll(".ph-mode-btn[data-card-mode]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.cardMode === mode);
    });
    triggerReflow(id);
  }

  function createCard(mountId, spec) {
    const host = $(mountId);
    if (!host) return;
    const {
      id,
      title,
      subtitle,
      controls = [],
      defaultView = "both",
      tableHeight = 225,
      plotHeight = 430,
      tableOnlyHeight = 410,
      render,
    } = spec;

    host.classList.add("ph-viz-mount");
    const card = el("article", null, "ph-viz-card");
    card.id = id + "-card";
    card.dataset.chartId = id;
    card.dataset.viewMode = defaultView;
    card.style.setProperty("--ph-table-h", `${tableHeight}px`);
    card.style.setProperty("--ph-plot-h", `${plotHeight}px`);
    card.style.setProperty("--ph-table-only-h", `${tableOnlyHeight}px`);

    const header = el("div", null, "ph-card-header");
    const tgroup = el("div", null, "ph-card-title-group");
    const h4 = el("h4", title);
    h4.id = id + "-title";
    const sub = el("p", subtitle, "ph-card-subtitle");
    sub.id = id + "-subtitle";
    tgroup.append(h4, sub);

    const actions = el("div", null, "ph-card-actions");

    const modeGroup = el("div", null, "ph-mode-group");
    modeGroup.setAttribute("role", "group");
    modeGroup.setAttribute("aria-label", "Inline display layout");
    for (const [mVal, mLbl] of [
      ["both", "Table + Chart"],
      ["chart", "Chart"],
      ["table", "Table"],
    ]) {
      const mBtn = el("button", mLbl, "ph-btn ph-mode-btn" + (mVal === defaultView ? " is-active" : ""));
      mBtn.type = "button";
      mBtn.dataset.cardMode = mVal;
      mBtn.addEventListener("click", () => setCardViewMode(id, mVal));
      modeGroup.append(mBtn);
    }

    const clearBtn = el("button", "Clear Selection ×", "ph-btn ph-btn-warn");
    clearBtn.id = id + "-clear-sel";
    clearBtn.type = "button";
    clearBtn.hidden = true;
    clearBtn.addEventListener("click", () => clearSelection(id));

    const csvBtn = el("button", "CSV ↓", "ph-btn");
    csvBtn.type = "button";
    csvBtn.title = "Download table data as CSV";
    csvBtn.addEventListener("click", () => downloadCsv(id));

    const popChartBtn = el("button", "Chart ⤢", "ph-btn");
    popChartBtn.id = id + "-pop-chart";
    popChartBtn.type = "button";
    popChartBtn.disabled = true;
    popChartBtn.title = "Pop out fullscreen chart (95% viewport modal)";
    popChartBtn.addEventListener("click", () => openModal(id, "chart"));

    const popBothBtn = el("button", "Table + Chart ⤢", "ph-btn ph-btn-accent");
    popBothBtn.id = id + "-pop-both";
    popBothBtn.type = "button";
    popBothBtn.disabled = true;
    popBothBtn.title = "Pop out fullscreen linked table + chart (95% viewport modal)";
    popBothBtn.addEventListener("click", () => openModal(id, "both"));

    actions.append(modeGroup, clearBtn, csvBtn, popChartBtn, popBothBtn);
    header.append(tgroup, actions);

    const ctrlWrap = el("div", null, "ph-controls");
    ctrlWrap.id = id + "-controls";
    for (const c of controls) {
      const lbl = el("label", c.label);
      const sel = el("select");
      sel.id = `${id}-ctrl-${c.key}`;
      sel.dataset.key = c.key;
      for (const [val, text] of c.options) {
        const opt = el("option", text);
        opt.value = val;
        if (val === c.default) opt.selected = true;
        sel.append(opt);
      }
      sel.addEventListener("change", () => renderCard(id));
      lbl.append(sel);
      ctrlWrap.append(lbl);
    }
    const hint = el("span", "Click table rows or tap/box-select chart bars to cross-highlight", "ph-link-hint");
    ctrlWrap.append(hint);

    const tableSlot = el("div", null, "ph-table-slot");
    tableSlot.id = id + "-table-slot";
    const tableInner = el("div", null, "ph-table-inner");
    tableInner.id = id + "-table-inner";
    tableSlot.append(tableInner);

    const plotSlot = el("div", null, "ph-plot-slot");
    plotSlot.id = id + "-plot-slot";
    const plotInner = el("div", null, "ph-plot-inner");
    plotInner.id = id + "-plot-inner";
    plotInner.setAttribute("role", "img");
    plotInner.setAttribute("aria-label", title + ": " + subtitle);
    plotSlot.append(plotInner);

    const note = el("p", "", "ph-chart-note");
    note.id = id + "-note";

    card.append(header, ctrlWrap, tableSlot, plotSlot, note);
    host.append(card);

    cardRegistry.push({ id, title, subtitle });
    cardRenderers.set(id, render);
  }

  function ctrlVal(id, key) {
    const node = $(`${id}-ctrl-${key}`);
    return node ? node.value : null;
  }

  async function renderCard(id) {
    const fn = cardRenderers.get(id);
    if (!fn) return;
    await fn(id);
  }

  async function renderAllCards() {
    for (const item of cardRegistry) {
      await renderCard(item.id);
    }
  }

  /* ------------------------------------------------------------------------
     95vw x 95dvh Fullscreen Native <dialog> Modal (Chart or Table + Chart)
     ------------------------------------------------------------------------ */
  function setModalMode(mode) {
    activeModalMode = mode;
    const stage = $("ph-dialog-stage");
    if (stage) stage.dataset.modalMode = mode;
    document.querySelectorAll("#ph-viz-dialog .ph-mode-btn[data-modal-mode]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.modalMode === mode);
    });
    if (activeModalId) triggerReflow(activeModalId);
  }

  function returnModalNodes() {
    if (!activeModalId) return;
    const id = activeModalId;
    const ctrlEl = $(id + "-controls");
    const tblInner = $(id + "-table-inner");
    const pltInner = $(id + "-plot-inner");
    const tblSlot = $(id + "-table-slot");
    const pltSlot = $(id + "-plot-slot");
    if (ctrlEl && tblSlot) tblSlot.before(ctrlEl);
    if (tblInner && tblSlot) tblSlot.append(tblInner);
    if (pltInner && pltSlot) pltSlot.append(pltInner);
    activeModalId = null;
    triggerReflow(id);
  }

  function mountIntoModal(id, mode = null) {
    const meta = cardRegistry.find((c) => c.id === id);
    if (!meta) return;
    if (activeModalId && activeModalId !== id) {
      returnModalNodes();
    }
    activeModalId = id;
    if (mode) setModalMode(mode);

    $("ph-dialog-title").textContent = meta.title;
    $("ph-dialog-subtitle").textContent = meta.subtitle;
    $("ph-dialog-note").textContent = $(id + "-note")?.textContent || "";

    const idx = cardRegistry.findIndex((c) => c.id === id);
    $("ph-dialog-counter").textContent = `${idx + 1} / ${cardRegistry.length}`;

    const ctrlHost = $("ph-dialog-controls");
    ctrlHost.replaceChildren();
    const ctrlEl = $(id + "-controls");
    if (ctrlEl) ctrlHost.append(ctrlEl);

    const tblHost = $("ph-dialog-table-host");
    const pltHost = $("ph-dialog-plot-host");
    const tblInner = $(id + "-table-inner");
    const pltInner = $(id + "-plot-inner");
    if (tblHost && tblInner) tblHost.append(tblInner);
    if (pltHost && pltInner) pltHost.append(pltInner);

    updateSelectionButtons(id);
    triggerReflow(id);
  }

  function openModal(id, mode = "both") {
    const dialog = $("ph-viz-dialog");
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();
    mountIntoModal(id, mode);
  }

  function stepModal(delta) {
    if (!activeModalId || !cardRegistry.length) return;
    const idx = cardRegistry.findIndex((c) => c.id === activeModalId);
    const nextIdx = (idx + delta + cardRegistry.length) % cardRegistry.length;
    mountIntoModal(cardRegistry[nextIdx].id, activeModalMode);
  }

  function setupModalListeners() {
    const dialog = $("ph-viz-dialog");
    if (!dialog) return;

    dialog.addEventListener("close", () => {
      const lastId = activeModalId;
      returnModalNodes();
      const focusTarget = lastId ? $(lastId + "-pop-both") : null;
      if (focusTarget) focusTarget.focus({ preventScroll: true });
    });

    dialog.addEventListener("click", (e) => {
      if (e.target !== dialog) return;
      const r = dialog.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) {
        dialog.close();
      }
    });

    document.querySelectorAll("#ph-viz-dialog .ph-mode-btn[data-modal-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setModalMode(btn.dataset.modalMode));
    });

    $("ph-dialog-clear-sel")?.addEventListener("click", () => {
      if (activeModalId) clearSelection(activeModalId);
    });
    $("ph-dialog-csv")?.addEventListener("click", () => {
      if (activeModalId) downloadCsv(activeModalId);
    });
    $("ph-dialog-prev")?.addEventListener("click", () => stepModal(-1));
    $("ph-dialog-next")?.addEventListener("click", () => stepModal(1));

    window.addEventListener("keydown", (e) => {
      if (!dialog.open) return;
      if (e.target && ["SELECT", "INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        stepModal(-1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        stepModal(1);
      }
    });
  }

  async function boot(initFn) {
    setupModalListeners();
    await initFn();
    await renderAllCards();
    document.body.dataset.phBokehReady = "true";

    let lastDark = isDarkTheme();
    const obs = new MutationObserver(() => {
      const nowDark = isDarkTheme();
      if (nowDark !== lastDark) {
        lastDark = nowDark;
        renderAllCards();
      }
    });
    obs.observe(document.body, { attributes: true, attributeFilter: ["class"] });

    let resizeTimer = null;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => triggerReflow(), 120);
    });
  }

  window.PhBokeh = {
    $,
    css,
    isDarkTheme,
    el,
    fmtNum,
    colSource,
    makeFigure,
    makeDataTable,
    applyDiscreteTicks,
    addSpan,
    addHover,
    linkSourcesByKey,
    mountLinkedView,
    createCard,
    ctrlVal,
    renderCard,
    renderAllCards,
    openModal,
    boot,
  };
})();
