/* Charts in inline SVG for the console, drawn from data with no library.
 *
 * Marks follow the dataviz reference: columns at most 24 px wide with a 4 px rounded data end and a square baseline,
 * a 2 px surface gap between stacked segments, 2 px lines, hairline solid grid lines, clean y ticks, a legend for two
 * or more series, a tooltip on every mark (hover and keyboard focus) and a table view below each chart. Each chart
 * redraws at its container's width (ResizeObserver). Labels go in as text, never as markup.
 */
(function () {
  "use strict";
  const { h, svg, clear, fmt, showTip, hideTip } = window.VoiceConsole;
  const SURFACE = "#1a1a19";

  /* Clean ticks: 1, 2 or 5 times a power of ten, about `count` of them. */
  function ticks(max, count, whole) {
    if (!(max > 0)) return [0, 1];
    const raw = whole ? Math.max(1, max / count) : max / count;
    const power = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw) || power * 10;
    const top = Math.ceil(max / step) * step;
    const out = [];
    for (let v = 0; v <= top + step / 2; v += step) out.push(Math.round(v * 1e6) / 1e6);
    return out;
  }

  function observe(container, draw) {
    let width = 0;
    const redraw = () => {
      const next = Math.floor(container.clientWidth);
      if (next && next !== width) { width = next; draw(width); }
    };
    if ("ResizeObserver" in window) new ResizeObserver(redraw).observe(container);
    else window.addEventListener("resize", redraw);
    redraw();
  }

  function legend(series) {
    if (series.length < 2) return null;
    return h("div", { class: "vc-legend" }, series.map((s) => {
      const key = h("i"); key.style.background = s.color;
      return h("span", null, key, s.label);
    }));
  }

  function tableView(columns, rows) {
    return h("details", { class: "vc-table-toggle" }, h("summary", null, "Show as a table"),
      h("div", { class: "vc-table-wrap" }, h("table", { class: "vc-table" },
        h("thead", null, h("tr", null, columns.map((c, i) => h("th", { class: i ? "vc-num" : null }, c)))),
        h("tbody", null, rows.map((row) => h("tr", null, row.map((cell, i) => h("td", { class: i ? "vc-num" : null }, cell))))))));
  }

  /* A column for each item, its series stacked: items [{label, tip, values: {key: n}}], series [{key, label, color}]. */
  function columns(container, items, series, options) {
    const opts = Object.assign({ height: 200, labelEvery: 0 }, options || {});
    clear(container);
    if (!items.some((item) => series.some((s) => item.values[s.key]))) {
      container.appendChild(h("p", { class: "vc-dim" }, opts.empty || "Nothing in this period."));
      return;
    }
    container.appendChild(legend(series) || h("span"));
    const chart = h("div", { class: "vc-chart" });
    container.appendChild(chart);
    container.appendChild(tableView([opts.itemName || "When", ...series.map((s) => s.label), "Total"],
      items.map((item) => [item.tip || item.label, ...series.map((s) => fmt.number(item.values[s.key] || 0)),
        fmt.number(series.reduce((sum, s) => sum + (item.values[s.key] || 0), 0))])));
    observe(chart, (width) => {
      clear(chart);
      const left = 34, right = 6, top = 8, bottom = 24;
      const plotW = Math.max(40, width - left - right), plotH = opts.height;
      const totals = items.map((item) => series.reduce((sum, s) => sum + (item.values[s.key] || 0), 0));
      const scale = ticks(Math.max(1, ...totals), 4, true);
      const max = scale[scale.length - 1];
      const y = (v) => top + plotH - (v / max) * plotH;
      const band = plotW / Math.max(1, items.length);
      const barW = Math.max(2, Math.min(24, band * 0.62));
      const every = opts.labelEvery || Math.max(1, Math.ceil(items.length / Math.max(2, Math.floor(plotW / 56))));
      const root = svg("svg", { width, height: top + plotH + bottom, role: "img", "aria-label": opts.title || "column chart" });
      for (const value of scale) {
        root.appendChild(svg("line", { class: value ? "vc-gridline" : "vc-baseline", x1: left, x2: left + plotW, y1: y(value), y2: y(value) }));
        root.appendChild(svg("text", { x: left - 8, y: y(value) + 4, "text-anchor": "end" }, fmt.number(value)));
      }
      items.forEach((item, index) => {
        const x = left + index * band + (band - barW) / 2;
        let base = 0;
        const parts = series.map((s) => ({ s, v: item.values[s.key] || 0 })).filter((p) => p.v > 0);
        parts.forEach((part, at) => {
          const y0 = y(base), y1 = y(base + part.v);
          // A 2 px surface gap above each segment that has another on top of it.
          const gap = at < parts.length - 1 ? 2 : 0;
          const heightPx = Math.max(1, y0 - y1 - gap);
          const yTop = y0 - heightPx;
          const r = at === parts.length - 1 ? Math.min(4, barW / 2, heightPx) : 0;
          const d = r
            ? `M${x},${y0}V${yTop + r}Q${x},${yTop} ${x + r},${yTop}H${x + barW - r}Q${x + barW},${yTop} ${x + barW},${yTop + r}V${y0}Z`
            : `M${x},${y0}V${yTop}H${x + barW}V${y0}Z`;
          root.appendChild(svg("path", { d, fill: part.s.color }));
          base += part.v;
        });
        if (index % every === 0 || index === items.length - 1) {
          root.appendChild(svg("text", { x: x + barW / 2, y: top + plotH + 16, "text-anchor": "middle" }, item.label));
        }
        const hit = svg("rect", { class: "vc-hit", x: left + index * band, y: top, width: band, height: plotH, tabindex: 0,
          "aria-label": (item.tip || item.label) + ": " + series.map((s) => s.label + " " + (item.values[s.key] || 0)).join(", ") });
        const show = (event) => showTip(event, item.tip || item.label,
          series.map((s) => ({ label: s.label, value: fmt.number(item.values[s.key] || 0), color: s.color })));
        hit.addEventListener("pointermove", show);
        hit.addEventListener("focus", show);
        hit.addEventListener("pointerleave", hideTip);
        hit.addEventListener("blur", hideTip);
        root.appendChild(hit);
      });
      chart.appendChild(root);
    });
  }

  /* Horizontal bars, one colour: rows [{label, value, note, mono}]; the value at the bar's end. */
  function bars(container, rows, options) {
    const opts = Object.assign({ color: "var(--vc-series-1)" }, options || {});
    clear(container);
    const max = Math.max(1, ...rows.map((r) => r.value));
    const list = h("div", { class: "vc-bars" });
    for (const row of rows) {
      const fill = h("div", { class: "vc-bar-fill" });
      fill.style.width = (row.value / max) * 100 + "%";
      fill.style.background = row.color || opts.color;
      const track = h("div", { class: "vc-bar-track", tabindex: 0, aria: { label: row.label + ": " + row.value } }, fill);
      const show = (event) => showTip(event, row.label, [{ label: opts.valueName || "Count", value: fmt.number(row.value) },
        ...(row.extra || [])]);
      track.addEventListener("pointermove", show);
      track.addEventListener("focus", show);
      track.addEventListener("pointerleave", hideTip);
      track.addEventListener("blur", hideTip);
      list.appendChild(h("div", { class: "vc-bar-row" },
        h("span", { class: row.mono ? "vc-mono" : null, title: row.label }, row.labelNode || row.label),
        track,
        h("span", null, row.note || fmt.number(row.value))));
    }
    container.appendChild(list);
  }

  /* One whole split into parts (at most six): parts [{label, value, color, ink}]; shares printed where they fit. */
  function segmented(container, parts, options) {
    clear(container);
    const total = parts.reduce((sum, p) => sum + p.value, 0);
    if (!total) { container.appendChild(h("p", { class: "vc-dim" }, (options && options.empty) || "Nothing to show yet.")); return; }
    const bar = h("div", { class: "vc-seg-bar", role: "img",
      aria: { label: parts.map((p) => p.label + " " + p.value).join(", ") } });
    for (const part of parts) {
      if (!part.value) continue;
      const share = part.value / total;
      const block = h("div", { tabindex: 0, dataset: { ink: part.ink || "light" } }, share >= 0.09 ? Math.round(share * 100) + "%" : "");
      block.style.flex = String(part.value);
      block.style.background = part.color;
      const show = (event) => showTip(event, part.label, [{ label: "Steps", value: fmt.number(part.value) },
        { label: "Share", value: fmt.percent(share, 1) }]);
      block.addEventListener("pointermove", show);
      block.addEventListener("focus", show);
      block.addEventListener("pointerleave", hideTip);
      block.addEventListener("blur", hideTip);
      bar.appendChild(block);
    }
    container.appendChild(bar);
    container.appendChild(h("div", { class: "vc-legend" }, parts.filter((p) => p.value).map((p) => {
      const key = h("i"); key.style.background = p.color;
      return h("span", null, key, p.label + " · " + fmt.number(p.value));
    })));
  }

  /* A line over time, one series: points [{t: Date, v: number}]; crosshair and tooltip at the nearest point. */
  function line(container, points, options) {
    const opts = Object.assign({ height: 180, color: "#3987e5", unit: "", name: "Value" }, options || {});
    clear(container);
    if (points.length < 2) { container.appendChild(h("p", { class: "vc-dim" }, opts.empty || "Not enough samples yet.")); return; }
    const chart = h("div", { class: "vc-chart" });
    container.appendChild(chart);
    container.appendChild(tableView(["Time", opts.name], points.slice().reverse().slice(0, 200)
      .map((p) => [fmt.dateTime(p.t.toISOString()), fmt.number(p.v) + (opts.unit ? " " + opts.unit : "")])));
    observe(chart, (width) => {
      clear(chart);
      const left = 40, right = 10, top = 10, bottom = 24;
      const plotW = Math.max(40, width - left - right), plotH = opts.height;
      const t0 = points[0].t.getTime(), t1 = points[points.length - 1].t.getTime();
      const scale = ticks(Math.max(...points.map((p) => p.v)) * 1.08, 4);
      const max = scale[scale.length - 1];
      const x = (t) => left + ((t - t0) / Math.max(1, t1 - t0)) * plotW;
      const y = (v) => top + plotH - (v / max) * plotH;
      const root = svg("svg", { width, height: top + plotH + bottom, role: "img", "aria-label": opts.title || opts.name });
      for (const value of scale) {
        root.appendChild(svg("line", { class: value ? "vc-gridline" : "vc-baseline", x1: left, x2: left + plotW, y1: y(value), y2: y(value) }));
        root.appendChild(svg("text", { x: left - 8, y: y(value) + 4, "text-anchor": "end" }, fmt.number(value)));
      }
      const labels = Math.max(2, Math.min(6, Math.floor(plotW / 110)));
      for (let i = 0; i <= labels; i++) {
        const t = t0 + ((t1 - t0) * i) / labels;
        root.appendChild(svg("text", { x: x(t), y: top + plotH + 16, "text-anchor": i === 0 ? "start" : i === labels ? "end" : "middle" },
          new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })));
      }
      // A gap in the samples (Voice OS was not running) is left as a gap, not drawn as a straight line across it.
      const steps = points.slice(1).map((p, i) => p.t.getTime() - points[i].t.getTime()).sort((m, n) => m - n);
      const limit = Math.max(3 * (steps[Math.floor(steps.length / 2)] || 0), 10 * 60 * 1000);
      const runs = [[points[0]]];
      for (let i = 1; i < points.length; i++) {
        if (points[i].t.getTime() - points[i - 1].t.getTime() > limit) runs.push([]);
        runs[runs.length - 1].push(points[i]);
      }
      for (const run of runs) {
        const path = run.map((p, i) => (i ? "L" : "M") + x(p.t.getTime()).toFixed(1) + "," + y(p.v).toFixed(1)).join("");
        const a = x(run[0].t.getTime()), b = x(run[run.length - 1].t.getTime());
        root.appendChild(svg("path", { d: path + `L${b},${y(0)}L${a},${y(0)}Z`, fill: opts.color, "fill-opacity": 0.1 }));
        root.appendChild(svg("path", { d: path, fill: "none", stroke: opts.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
      }
      const end = points[points.length - 1];
      root.appendChild(svg("circle", { cx: x(t1), cy: y(end.v), r: 4, fill: opts.color, stroke: SURFACE, "stroke-width": 2 }));
      const cross = svg("line", { class: "vc-cross", y1: top, y2: top + plotH, x1: -10, x2: -10, visibility: "hidden" });
      const dot = svg("circle", { r: 4, fill: opts.color, stroke: SURFACE, "stroke-width": 2, visibility: "hidden" });
      root.appendChild(cross);
      root.appendChild(dot);
      const hit = svg("rect", { class: "vc-hit", x: left, y: top, width: plotW, height: plotH, tabindex: 0, "aria-label": opts.title || opts.name });
      const nearest = (px) => {
        const t = t0 + ((px - left) / plotW) * (t1 - t0);
        let best = points[0];
        for (const p of points) if (Math.abs(p.t.getTime() - t) < Math.abs(best.t.getTime() - t)) best = p;
        return best;
      };
      const show = (event, point) => {
        const px = x(point.t.getTime());
        cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
        dot.setAttribute("cx", px); dot.setAttribute("cy", y(point.v)); dot.setAttribute("visibility", "visible");
        showTip(event, fmt.dateTime(point.t.toISOString()), [{ label: opts.name, value: fmt.number(point.v) + (opts.unit ? " " + opts.unit : ""), color: opts.color }]);
      };
      hit.addEventListener("pointermove", (event) => {
        const box = root.getBoundingClientRect();
        show(event, nearest(event.clientX - box.left));
      });
      hit.addEventListener("focus", (event) => show(event, end));
      const hide = () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); };
      hit.addEventListener("pointerleave", hide);
      hit.addEventListener("blur", hide);
      root.appendChild(hit);
      chart.appendChild(root);
    });
  }

  window.VoiceCharts = Object.freeze({ columns, bars, segmented, line, ticks });
})();
