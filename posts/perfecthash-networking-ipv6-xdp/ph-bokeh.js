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

  function escHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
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
  let activeModalDoc = null;
  let renderingModal = false;

  function makeDataTableStylesheet(isModal = false) {
    const panel = css("panel") || "#192027";
    const panelAlt = css("panel-alt") || "#141a20";
    const rowOdd = css("row-odd") || "#1d262f";
    const fg = css("fg") || "#eaf1f7";
    const muted = css("muted") || "#a9bac8";
    const border = css("border") || "#2b3946";
    const accent = css("accent") || "#8fd129";
    const selectBg = css("select-bg") || "rgba(82, 180, 242, 0.24)";

    const cellFont = isModal ? "16.5px" : "15px";
    const hdrFont = isModal ? "15.5px" : "14.5px";
    const sortFont = isModal ? "12.5px" : "11.5px";
    const hdrHeight = isModal ? "32px" : "30px";
    const cellLineH = isModal ? "24px" : "23px";

    return `
      :host {
        --data-table-font-size: ${cellFont};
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
        font-size: ${cellFont};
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
        color: ${fg} !important;
        font-weight: 700 !important;
        font-size: ${hdrFont} !important;
        height: ${hdrHeight} !important;
        line-height: ${hdrHeight} !important;
        padding: 5px 12px !important;
        border-right: 1px solid ${border} !important;
      }
      .slick-header-column.ui-state-default:hover,
      .slick-header-column-sorted {
        color: ${accent} !important;
        font-style: normal !important;
      }
      .slick-sort-indicator {
        background: none !important;
        width: auto !important;
        height: auto !important;
        margin-top: 0 !important;
        margin-left: 5px !important;
        float: none !important;
        color: ${accent} !important;
        font-size: ${sortFont} !important;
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
        font-size: ${cellFont} !important;
        padding: 7px 12px !important;
        line-height: ${cellLineH} !important;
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
    const isModal = Boolean(opts.isModal);
    const widthMult = isModal ? 1.38 : 1.26;
    const targetW = Math.max(360, (opts.targetWidth || 1100) - 52);
    const baseWidths = columnSpecs.map((c) => Math.round((c.width || 155) * widthMult));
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
        width: Math.max(82, Math.floor(baseWidths[idx] * scale)),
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
      row_height: opts.row_height || (isModal ? 40 : 38),
      stylesheets: [makeDataTableStylesheet(isModal)],
    });
  }

  function makeFigure(id, opts = {}) {
    const isModal = renderingModal;
    const {
      min_border_left = isModal ? 92 : 78,
      min_border_right = isModal ? 34 : 28,
      min_border_top = 16,
      min_border_bottom = isModal ? 74 : 64,
      tools = "tap,box_select,pan,box_zoom,wheel_zoom,crosshair,reset,save",
      ...rest
    } = opts;

    const scaledLeft = isModal ? Math.round(min_border_left * 1.18) : min_border_left;
    const scaledBottom = isModal ? Math.round(min_border_bottom * 1.15) : min_border_bottom;

    const p = Bokeh.Plotting.figure({
      name: id,
      sizing_mode: "stretch_both",
      tools,
      active_drag: "pan",
      active_tap: "auto",
      active_scroll: isModal ? "wheel_zoom" : null,
      toolbar_location: "above",
      toolbar_sticky: false,
      outline_line_color: null,
      min_border_left: scaledLeft,
      min_border_right,
      min_border_top,
      min_border_bottom: scaledBottom,
      background_fill_color: css("panel"),
      border_fill_color: css("panel"),
      ...rest,
    });
    p.toolbar.logo = null;

    if (p.title) {
      p.title.text_color = css("fg");
      p.title.text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      p.title.text_font_size = isModal ? "20px" : "17px";
      p.title.text_font_style = "bold";
    }
    for (const axis of p.xaxis) {
      axis._phPlot = p;
      axis._phDim = "x";
    }
    for (const axis of p.yaxis) {
      axis._phPlot = p;
      axis._phDim = "y";
    }
    for (const axis of [...p.xaxis, ...p.yaxis]) {
      const lblLen = String(axis.axis_label || "").length;
      const isLongY = axis._phDim === "y" && lblLen > 38;
      axis.axis_label_text_color = css("fg");
      axis.major_label_text_color = css("fg");
      axis.axis_label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      axis.major_label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      axis.axis_label_text_font_style = "bold";
      axis.axis_label_text_font_size = isModal
        ? isLongY ? "15.5px" : "18.5px"
        : isLongY ? "14px" : "16px";
      axis.major_label_text_font_size = isModal ? "17px" : "14.5px";
      axis.axis_label_standoff = isModal ? 14 : 12;
      axis.major_label_standoff = isModal ? 9 : 7;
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
    const strLabels = labels.map((lbl) => String(lbl));
    target.ticker = new Bokeh.FixedTicker({ ticks: strLabels.map((_, i) => i) });
    target.major_label_overrides = new Map(strLabels.map((lbl, i) => [i, lbl]));
    if (rotateRad) target.major_label_orientation = rotateRad;

    const plot = target._phPlot;
    if (plot && strLabels.length) {
      const maxLen = Math.max(0, ...strLabels.map((s) => s.length));
      const isModal = renderingModal;
      const charPx = isModal ? 9.9 : 8.6;
      if (target._phDim === "y") {
        plot.min_border_left = Math.min(
          isModal ? 580 : 490,
          Math.max(plot.min_border_left || 78, Math.round(maxLen * charPx + 34))
        );
      } else if (target._phDim === "x" && rotateRad) {
        plot.min_border_bottom = Math.min(
          isModal ? 210 : 175,
          Math.max(plot.min_border_bottom || 64, Math.round(maxLen * Math.sin(rotateRad) * (charPx + 0.4) + 48))
        );
      }
    }
  }

  function addSpan(p, dimension, location, color = null, dash = "dashed", width = 1.9) {
    p.add_layout(
      new Bokeh.Span({
        location,
        dimension,
        line_color: color || css("muted"),
        line_dash: dash,
        line_width: width,
        line_alpha: 0.88,
      })
    );
  }

  function addHover(p, renderers, tooltips) {
    const isModal = renderingModal;
    let tooltipSpec = tooltips;
    if (Array.isArray(tooltips)) {
      const rowsHtml = tooltips
        .map(
          ([lbl, val]) =>
            `<div style="display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:2px 0;">` +
            `<span style="font-weight:700;opacity:0.82;">${escHtml(lbl)}:</span>` +
            `<span style="font-weight:650;font-variant-numeric:tabular-nums;">${escHtml(val)}</span>` +
            `</div>`
        )
        .join("");
      tooltipSpec =
        `<div style="font-family:'NVIDIA Sans','Helvetica Neue',Arial,sans-serif;font-size:${isModal ? "16px" : "14.5px"};line-height:1.48;padding:6px 9px;">` +
        rowsHtml +
        `</div>`;
    }
    p.add_tools(
      new Bokeh.HoverTool({
        renderers,
        tooltips: tooltipSpec,
        point_policy: "follow_mouse",
      })
    );
  }

  function desiredLegendCols(width, count, isModal = false) {
    const cap = isModal
      ? width < 800 ? 1 : width < 1300 ? 2 : width < 1850 ? 3 : width < 2400 ? 4 : 5
      : width < 640 ? 1 : width < 1020 ? 2 : width < 1420 ? 3 : 4;
    return Math.max(1, Math.min(count || 1, cap));
  }

  function styleLegends(p, targetWidth, isModal = false) {
    for (const legend of [...p.center, ...p.above].filter((x) => x instanceof Bokeh.Legend)) {
      legend.click_policy = "hide";
      legend.label_text_color = css("fg");
      legend.label_text_font = "NVIDIA Sans, Helvetica Neue, Arial, sans-serif";
      legend.label_text_font_size = isModal ? "16px" : "14px";
      legend.label_height = isModal ? 26 : 22;
      legend.glyph_width = isModal ? 28 : 24;
      legend.glyph_height = isModal ? 18 : 16;
      legend.background_fill_color = css("panel");
      legend.background_fill_alpha = 0.96;
      legend.border_line_color = null;
      legend.orientation = "horizontal";
      legend.location = "top_left";
      legend.ncols = desiredLegendCols(targetWidth, legend.items?.length || 1, isModal);
      legend.spacing = isModal ? 20 : 16;
      legend.padding = isModal ? 8 : 6;
      legend.margin = 5;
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
    const inlineEntry = activeDocs.get(id);
    const inlineCount = inlineEntry?.source?.selected?.indices?.length || 0;
    const cardClear = $(id + "-clear-sel");
    if (cardClear) {
      cardClear.hidden = inlineCount === 0;
      cardClear.textContent = `Selected: ${inlineCount} · Clear ×`;
    }
    if (activeModalId === id) {
      const modalCount = activeModalDoc?.source?.selected?.indices?.length ?? inlineCount;
      const dlgClear = $("ph-dialog-clear-sel");
      if (dlgClear) {
        dlgClear.hidden = modalCount === 0;
        dlgClear.textContent = `Selected: ${modalCount} · Clear ×`;
      }
    }
  }

  function clearSelection(id) {
    const entry = activeDocs.get(id);
    if (entry) {
      if (entry.source) entry.source.selected.indices = [];
      for (const s of entry.extraSources || []) {
        s.selected.indices = [];
      }
    }
    if (activeModalId === id && activeModalDoc) {
      if (activeModalDoc.source) activeModalDoc.source.selected.indices = [];
      for (const s of activeModalDoc.extraSources || []) {
        s.selected.indices = [];
      }
    }
    updateSelectionButtons(id);
  }

  function disposeDocEntry(entry, tblEl, pltEl) {
    if (entry) {
      for (const v of entry.views || []) {
        try {
          v.remove();
        } catch (_) {}
      }
      try {
        entry.doc?.clear();
      } catch (_) {}
    }
    if (tblEl) tblEl.replaceChildren();
    if (pltEl) pltEl.replaceChildren();
  }

  function disposeCardDoc(id) {
    const old = activeDocs.get(id);
    disposeDocEntry(old, $(id + "-table-inner"), $(id + "-plot-inner"));
    activeDocs.delete(id);
  }

  function disposeModalDoc() {
    disposeDocEntry(activeModalDoc, $("ph-dialog-table-host"), $("ph-dialog-plot-host"));
    activeModalDoc = null;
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

    const isModal = renderingModal;

    if (isModal) {
      disposeModalDoc();
      const dlgTblEl = $("ph-dialog-table-host");
      const dlgPltEl = $("ph-dialog-plot-host");
      const dlgEl = $("ph-viz-dialog");
      if (!dlgTblEl || !dlgPltEl || !dlgEl) return;

      const targetWidth =
        dlgTblEl.getBoundingClientRect().width ||
        dlgPltEl.getBoundingClientRect().width ||
        Math.floor(window.innerWidth * 0.92);

      let plotRoot = plot;
      let subPlots = [];
      if (plots && Array.isArray(plots)) {
        subPlots = plots;
        for (const sub of plots) styleLegends(sub, targetWidth / plots.length, true);
        plotRoot = Bokeh.Plotting.gridplot([plots], {
          sizing_mode: "stretch_both",
          toolbar_location: "above",
          merge_tools: true,
        });
      } else if (plotRoot) {
        subPlots = [plotRoot];
        styleLegends(plotRoot, targetWidth, true);
      }

      const dataTable = makeDataTable(source, columns, {
        ...tableOpts,
        targetWidth,
        isModal: true,
        row_height: 40,
      });
      const doc = new Bokeh.Document();
      doc.add_root(dataTable);
      doc.add_root(plotRoot);

      const viewManager = await Bokeh.embed.add_document_standalone(doc, dlgEl, [dlgTblEl, dlgPltEl]);
      const views = [...viewManager];
      activeModalDoc = { id, doc, views, source, extraSources, plotRoot, subPlots, dataTable };

      // Synchronize selection two-way with the inline card source
      const inlineEntry = activeDocs.get(id);
      if (inlineEntry?.source) {
        const initSel = [...(inlineEntry.source.selected.indices || [])];
        if (initSel.length) source.selected.indices = initSel;
        let syncingModal = false;
        source.selected.properties.indices.change.connect(() => {
          updateSelectionButtons(id);
          if (syncingModal) return;
          syncingModal = true;
          try {
            if (inlineEntry.source.get_length() === source.get_length()) {
              inlineEntry.source.selected.indices = [...source.selected.indices];
            }
          } finally {
            syncingModal = false;
          }
        });
      } else {
        source.selected.properties.indices.change.connect(() => updateSelectionButtons(id));
      }

      if ($("ph-dialog-note")) {
        $("ph-dialog-note").textContent = note || "";
      }
      updateSelectionButtons(id);
      reflowEntry(activeModalDoc, dlgPltEl.getBoundingClientRect().width || targetWidth, true);
      return;
    }

    disposeCardDoc(id);

    const tblEl = $(id + "-table-inner");
    const pltEl = $(id + "-plot-inner");
    const cardEl = $(id + "-card");
    if (!tblEl || !pltEl || !cardEl) return;

    const targetWidth = pltEl.getBoundingClientRect().width || cardEl.getBoundingClientRect().width || 1100;
    let plotRoot = plot;
    let subPlots = [];
    if (plots && Array.isArray(plots)) {
      subPlots = plots;
      for (const sub of plots) styleLegends(sub, targetWidth / plots.length, false);
      plotRoot = Bokeh.Plotting.gridplot([plots], {
        sizing_mode: "stretch_both",
        toolbar_location: "above",
        merge_tools: true,
      });
    } else if (plotRoot) {
      subPlots = [plotRoot];
      styleLegends(plotRoot, targetWidth, false);
    }

    const dataTable = makeDataTable(source, columns, { ...tableOpts, targetWidth, isModal: false });
    const doc = new Bokeh.Document();
    doc.add_root(dataTable);
    doc.add_root(plotRoot);

    const viewManager = await Bokeh.embed.add_document_standalone(doc, cardEl, [tblEl, pltEl]);
    const views = [...viewManager];

    const entry = { id, doc, views, source, extraSources, plotRoot, subPlots, dataTable };
    activeDocs.set(id, entry);

    const headers = columns.map((c) => c.title || c.field);
    const len = source.get_length() || 0;
    const rows = [];
    for (let i = 0; i < len; i++) {
      rows.push(columns.map((c) => (source.data[c.field] ? source.data[c.field][i] : "")));
    }
    csvPayloads.set(id, { headers, rows });

    const noteEl = $(id + "-note");
    if (noteEl) noteEl.textContent = note || "";

    source.selected.properties.indices.change.connect(() => updateSelectionButtons(id));
    updateSelectionButtons(id);

    for (const btnId of [id + "-pop-chart", id + "-pop-both"]) {
      const b = $(btnId);
      if (b) b.disabled = false;
    }

    reflowEntry(entry, targetWidth, false);
  }

  function reflowEntry(entry, width, isModal = false) {
    if (!entry) return;
    for (const p of entry.subPlots || []) {
      if (p.above) {
        for (const legend of p.above.filter((x) => x instanceof Bokeh.Legend)) {
          legend.ncols = desiredLegendCols(
            width / Math.max(1, (entry.subPlots || []).length),
            legend.items?.length || 1,
            isModal
          );
        }
      }
    }
    for (const v of entry.views || []) {
      try {
        v.after_resize?.();
        v.update_layout?.();
        v.invalidate_layout?.();
      } catch (_) {}
    }
    window.dispatchEvent(new Event("resize"));
    requestAnimationFrame(() => {
      window.dispatchEvent(new Event("resize"));
      for (const v of entry.views || []) {
        try {
          v.after_resize?.();
          v.update_layout?.();
          v.invalidate_layout?.();
        } catch (_) {}
      }
    });
  }

  function triggerReflow(id = null) {
    const ids = id ? [id] : [...activeDocs.keys()];
    for (const cid of ids) {
      const entry = activeDocs.get(cid);
      if (!entry) continue;
      const pltEl = $(cid + "-plot-inner");
      const w = pltEl?.getBoundingClientRect().width || window.innerWidth;
      reflowEntry(entry, w, false);
    }
    if (activeModalDoc && (!id || activeModalDoc.id === id)) {
      const dlgPlt = $("ph-dialog-plot-host");
      const mw = dlgPlt?.getBoundingClientRect().width || Math.floor(window.innerWidth * 0.92);
      reflowEntry(activeModalDoc, mw, true);
    }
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
      tableHeight = 235,
      plotHeight = 450,
      tableOnlyHeight = 450,
      render,
    } = spec;

    const scaledTableH = Math.round(tableHeight * 1.28);
    const scaledPlotH = Math.round(plotHeight * 1.22);
    const scaledTableOnlyH = Math.round(tableOnlyHeight * 1.26);

    host.classList.add("ph-viz-mount");
    const card = el("article", null, "ph-viz-card");
    card.id = id + "-card";
    card.dataset.chartId = id;
    card.dataset.viewMode = defaultView;
    card.style.setProperty("--ph-table-h", `${scaledTableH}px`);
    card.style.setProperty("--ph-plot-h", `${scaledPlotH}px`);
    card.style.setProperty("--ph-table-only-h", `${scaledTableOnlyH}px`);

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
      sel.addEventListener("change", async () => {
        await renderCard(id);
        if (activeModalId === id) {
          await renderModalCard(id);
        }
      });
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
    const prev = renderingModal;
    renderingModal = false;
    try {
      await fn(id);
    } finally {
      renderingModal = prev;
    }
  }

  async function renderModalCard(id) {
    const fn = cardRenderers.get(id);
    if (!fn) return;
    const prev = renderingModal;
    renderingModal = true;
    try {
      await fn(id);
    } finally {
      renderingModal = prev;
    }
  }

  async function renderAllCards() {
    for (const item of cardRegistry) {
      await renderCard(item.id);
    }
    if (activeModalId) {
      await renderModalCard(activeModalId);
    }
  }

  /* ------------------------------------------------------------------------
     95vw x 95dvh Fullscreen Native <dialog> Modal (Dedicated Bokeh Document)
     ------------------------------------------------------------------------ */
  async function setModalMode(mode, rerender = true) {
    activeModalMode = mode;
    const stage = $("ph-dialog-stage");
    if (stage) stage.dataset.modalMode = mode;
    document.querySelectorAll("#ph-viz-dialog .ph-mode-btn[data-modal-mode]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.modalMode === mode);
    });
    if (rerender && activeModalId) {
      await renderModalCard(activeModalId);
    }
  }

  function returnModalControls() {
    if (!activeModalId) return;
    const id = activeModalId;
    const ctrlEl = $(id + "-controls");
    const tblSlot = $(id + "-table-slot");
    if (ctrlEl && tblSlot) tblSlot.before(ctrlEl);
  }

  function closeModalCleanup() {
    returnModalControls();
    disposeModalDoc();
    activeModalId = null;
  }

  async function mountIntoModal(id, mode = null) {
    const meta = cardRegistry.find((c) => c.id === id);
    if (!meta) return;
    if (activeModalId && activeModalId !== id) {
      returnModalControls();
    }
    activeModalId = id;
    if (mode) {
      await setModalMode(mode, false);
    }

    $("ph-dialog-title").textContent = meta.title;
    $("ph-dialog-subtitle").textContent = meta.subtitle;
    $("ph-dialog-note").textContent = $(id + "-note")?.textContent || "";

    const idx = cardRegistry.findIndex((c) => c.id === id);
    $("ph-dialog-counter").textContent = `${idx + 1} / ${cardRegistry.length}`;

    const ctrlHost = $("ph-dialog-controls");
    ctrlHost.replaceChildren();
    const ctrlEl = $(id + "-controls");
    if (ctrlEl) ctrlHost.append(ctrlEl);

    await renderModalCard(id);
  }

  async function openModal(id, mode = "both") {
    const dialog = $("ph-viz-dialog");
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();
    await mountIntoModal(id, mode);
  }

  async function stepModal(delta) {
    if (!activeModalId || !cardRegistry.length) return;
    const idx = cardRegistry.findIndex((c) => c.id === activeModalId);
    const nextIdx = (idx + delta + cardRegistry.length) % cardRegistry.length;
    await mountIntoModal(cardRegistry[nextIdx].id, activeModalMode);
  }

  function setupModalListeners() {
    const dialog = $("ph-viz-dialog");
    if (!dialog) return;

    dialog.addEventListener("close", () => {
      const lastId = activeModalId;
      closeModalCleanup();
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
      btn.addEventListener("click", () => setModalMode(btn.dataset.modalMode, true));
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
    window.addEventListener("resize", (event) => {
      // reflowEntry already dispatches resize events to notify Bokeh.
      if (!event.isTrusted) return;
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
    renderModalCard,
    renderAllCards,
    openModal,
    boot,
  };
})();
