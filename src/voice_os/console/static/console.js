/* Voice OS console: the shared script of the console and of every app page (studio, theater).
 *
 *   <link rel="stylesheet" href="/static/console.css">
 *   <script src="/static/console.js"></script>
 *   <header id="vc-top"></header>
 *   VoiceConsole.mountNav("studio");
 *   const data = await VoiceConsole.api("studio/projects", {path: "/home/me/project"});
 *
 * The token: the console's address carries it once (/?t=…); it is kept in this tab's sessionStorage and taken out of
 * the address bar. Every /api/ request sends it in the X-Console-Token header.
 *
 * Every text from the server is untrusted (records hold page text): it goes into the page with textContent through
 * h() and svg(), never as markup. Nothing here uses innerHTML.
 */
(function () {
  "use strict";

  const KEY = "voice-os-console-token";
  const HEADER = "X-Console-Token";
  const SVG_NS = "http://www.w3.org/2000/svg";

  function token() {
    const params = new URLSearchParams(window.location.search);
    const given = params.get("t");
    if (given) {
      try { window.sessionStorage.setItem(KEY, given); } catch (_e) { /* private mode: kept in memory */ }
      memoryToken = given;
      params.delete("t");
      const rest = params.toString();
      window.history.replaceState(null, "", window.location.pathname + (rest ? "?" + rest : "") + window.location.hash);
      return given;
    }
    if (memoryToken) return memoryToken;
    try { memoryToken = window.sessionStorage.getItem(KEY) || ""; } catch (_e) { memoryToken = ""; }
    return memoryToken;
  }
  let memoryToken = "";

  function apiUrl(path, params) {
    const url = new URL("/api/" + String(path).replace(/^\/+/, ""), window.location.origin);
    if (params) {
      for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
      }
    }
    return url;
  }

  class ApiError extends Error {
    constructor(status, message) { super(message); this.status = status; }
  }

  /* GET /api/<path> with the token; the parsed JSON, or an ApiError. */
  async function api(path, params, options) {
    const response = await fetch(apiUrl(path, params), {
      headers: { [HEADER]: token() },
      cache: "no-store",
      credentials: "same-origin",
      signal: options && options.signal,
    });
    const kind = response.headers.get("Content-Type") || "";
    const body = kind.includes("json") ? await response.json() : await response.text();
    if (!response.ok) {
      const message = body && typeof body === "object" && body.error ? body.error : String(body || response.statusText);
      throw new ApiError(response.status, message);
    }
    return body;
  }

  /* GET /api/<path> as raw text or bytes (an SVG, an HTML report): {type, text}. */
  async function apiText(path, params) {
    const response = await fetch(apiUrl(path, params), { headers: { [HEADER]: token() }, cache: "no-store" });
    const text = await response.text();
    if (!response.ok) throw new ApiError(response.status, text);
    return { type: response.headers.get("Content-Type") || "", text };
  }

  /* Server-Sent Events over fetch (EventSource cannot send the token header). handlers: {onEvent(kind, data),
     onState(state)}; state is connecting, live or offline. Reconnects with back-off; returns {close()}. */
  function stream(path, params, handlers) {
    let closed = false;
    let controller = null;
    let delay = 1000;
    let watchdog = null;
    const state = (value, detail) => handlers.onState && handlers.onState(value, detail);

    async function once() {
      controller = new AbortController();
      state("connecting");
      const current = typeof params === "function" ? params() : params;
      const response = await fetch(apiUrl(path, current), {
        headers: { [HEADER]: token(), Accept: "text/event-stream" },
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok || !response.body) {
        let message = response.statusText;
        try { const body = await response.json(); message = body.error || message; } catch (_e) { /* text */ }
        throw new ApiError(response.status, message);
      }
      state("live");
      delay = 1000;
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      const arm = () => {
        clearTimeout(watchdog);
        // The server sends a comment at least every 15 s; silence for 40 s means the connection is gone.
        watchdog = setTimeout(() => controller && controller.abort(), 40000);
      };
      arm();
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        arm();
        buffer += decoder.decode(value, { stream: true });
        let cut;
        while ((cut = buffer.indexOf("\n\n")) >= 0) {
          const block = buffer.slice(0, cut);
          buffer = buffer.slice(cut + 2);
          let kind = "message";
          const data = [];
          for (const line of block.split("\n")) {
            if (line.startsWith(":")) continue;
            if (line.startsWith("event:")) kind = line.slice(6).trim();
            else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
          }
          if (!data.length) continue;
          let parsed;
          try { parsed = JSON.parse(data.join("\n")); } catch (_e) { continue; }
          handlers.onEvent(kind, parsed);
        }
      }
      clearTimeout(watchdog);
    }

    (async function loop() {
      while (!closed) {
        try {
          await once();
        } catch (error) {
          if (closed) break;
          if (error && error.status === 401) { state("offline", "The token is missing or wrong."); break; }
          state("offline", error && error.message);
        }
        if (closed) break;
        state("connecting");
        await new Promise((resolve) => setTimeout(resolve, delay));
        delay = Math.min(delay * 2, 10000);
      }
    })();

    return {
      close() { closed = true; clearTimeout(watchdog); if (controller) controller.abort(); },
    };
  }

  /* An element: h("div", {class: "x", onclick: fn, dataset: {a: 1}, aria: {label: "…"}}, "text", child, [more]).
     Strings become text nodes; null and false are skipped. */
  function build(element, attrs, children) {
    if (attrs) {
      for (const [key, value] of Object.entries(attrs)) {
        if (value === undefined || value === null || value === false) continue;
        if (key === "class") element.setAttribute("class", value);
        else if (key === "dataset") for (const [name, item] of Object.entries(value)) element.dataset[name] = String(item);
        else if (key === "aria") for (const [name, item] of Object.entries(value)) element.setAttribute("aria-" + name, String(item));
        else if (key.startsWith("on") && typeof value === "function") element.addEventListener(key.slice(2), value);
        else if (key === "text") element.textContent = String(value);
        else element.setAttribute(key, value === true ? "" : String(value));
      }
    }
    append(element, children);
    return element;
  }
  function append(element, children) {
    for (const child of children) {
      if (child === null || child === undefined || child === false) continue;
      if (Array.isArray(child)) append(element, child);
      else if (child instanceof Node) element.appendChild(child);
      else element.appendChild(document.createTextNode(String(child)));
    }
  }
  function h(tag, attrs, ...children) { return build(document.createElement(tag), attrs, children); }
  function svg(tag, attrs, ...children) { return build(document.createElementNS(SVG_NS, tag), attrs, children); }
  function clear(element) { while (element.firstChild) element.removeChild(element.firstChild); return element; }

  /* Icons: small line drawings, built as SVG elements. */
  const ICONS = {
    mic: [["path", { d: "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z" }], ["path", { d: "M5 11a7 7 0 0 0 14 0M12 18v3" }]],
    bolt: [["path", { d: "M13 2 4 14h7l-1 8 9-12h-7z" }]],
    target: [["circle", { cx: 12, cy: 12, r: 8 }], ["circle", { cx: 12, cy: 12, r: 3 }]],
    check: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "m8 12.5 2.7 2.7L16 9.8" }]],
    cross: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "m9 9 6 6M15 9l-6 6" }]],
    question: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "M9.6 9.3a2.5 2.5 0 1 1 3.4 2.4c-.7.3-1 .8-1 1.5v.4M12 16.6v.2" }]],
    blocked: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "M5.7 5.7l12.6 12.6" }]],
    clock: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "M12 7v5l3 2" }]],
    stop: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "M9 9h6v6H9z" }]],
    lock: [["rect", { x: 5, y: 11, width: 14, height: 9, rx: 2 }], ["path", { d: "M8 11V8a4 4 0 0 1 8 0v3" }]],
    eye: [["path", { d: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" }], ["circle", { cx: 12, cy: 12, r: 3 }]],
    pause: [["path", { d: "M9 5v14M15 5v14" }]],
    play: [["path", { d: "M7 4.5v15l12-7.5z" }]],
    refresh: [["path", { d: "M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6" }]],
    terminal: [["rect", { x: 3, y: 4, width: 18, height: 16, rx: 2 }], ["path", { d: "m7 9 3 3-3 3M12 15h5" }]],
  };
  function icon(name) {
    const parts = ICONS[name] || ICONS.target;
    return svg("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 1.8,
      "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" },
      parts.map(([tag, attrs]) => svg(tag, attrs)));
  }

  /* The orb mark of the brand. */
  function mark() {
    const id = "vc-orb-" + Math.random().toString(36).slice(2, 8);
    return svg("svg", { viewBox: "0 0 32 32", "aria-hidden": "true" },
      svg("defs", null,
        svg("radialGradient", { id, cx: "38%", cy: "32%", r: "75%" },
          svg("stop", { offset: "0%", "stop-color": "#bcd7fb" }),
          svg("stop", { offset: "45%", "stop-color": "#3987e5" }),
          svg("stop", { offset: "100%", "stop-color": "#1b2f73" }))),
      svg("circle", { cx: 16, cy: 16, r: 15, fill: "none", stroke: "#3987e5", "stroke-opacity": 0.35, "stroke-width": 1.2 }),
      svg("circle", { cx: 16, cy: 16, r: 10.5, fill: "url(#" + id + ")" }),
      svg("path", { d: "M11 16h1.6M14 13v6M17 11v10M20 14v4", stroke: "#fff", "stroke-width": 1.6, "stroke-linecap": "round", "stroke-opacity": 0.9 }));
  }

  const STATUS = {
    succeeded: { label: "Verified", icon: "check" },
    failed: { label: "Failed", icon: "cross" },
    unknown: { label: "Unconfirmed", icon: "question" },
    blocked: { label: "Blocked", icon: "blocked" },
    waiting_approval: { label: "Waiting for approval", icon: "clock" },
    cancelled: { label: "Cancelled", icon: "stop" },
  };
  function statusPill(status) {
    const known = STATUS[status] || { label: String(status || "unknown"), icon: "question" };
    return h("span", { class: "vc-status", dataset: { status: status || "unknown" } }, icon(known.icon), known.label);
  }
  const TIERS = { 0: "read only", 1: "ordinary", 2: "approve", 3: "approve submit" };
  function tierBadge(tier, prefix) {
    if (tier === undefined || tier === null) return null;
    return h("span", { class: "vc-badge", dataset: { tier }, title: "Tier " + tier + ": " + (TIERS[tier] || "") },
      (prefix || "Tier ") + tier);
  }

  /* Formatting */
  const numberFormat = new Intl.NumberFormat();
  const compactFormat = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
  const fmt = {
    number(value) { return value === null || value === undefined ? "—" : (Math.abs(value) >= 10000 ? compactFormat.format(value) : numberFormat.format(value)); },
    percent(value, digits) { return value === null || value === undefined ? "—" : (value * 100).toFixed(digits === undefined ? 0 : digits) + "%"; },
    time(iso) {
      const date = new Date(iso);
      return isNaN(date) ? String(iso || "") : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    },
    dateTime(iso) {
      const date = typeof iso === "number" ? new Date(iso * 1000) : new Date(iso);
      return isNaN(date) ? String(iso || "") : date.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    },
    day(iso) {
      const date = new Date(String(iso).length === 10 ? iso + "T12:00:00" : iso);
      return isNaN(date) ? String(iso || "") : date.toLocaleDateString([], { month: "short", day: "numeric" });
    },
    ago(iso) {
      const date = new Date(iso);
      if (isNaN(date)) return "";
      const seconds = Math.round((Date.now() - date.getTime()) / 1000);
      if (seconds < 5) return "just now";
      if (seconds < 60) return seconds + " s ago";
      if (seconds < 3600) return Math.floor(seconds / 60) + " min ago";
      if (seconds < 86400) return Math.floor(seconds / 3600) + " h ago";
      return Math.floor(seconds / 86400) + " d ago";
    },
    mib(value) { return value === null || value === undefined ? "—" : (value >= 1024 ? (value / 1024).toFixed(2) + " GiB" : Math.round(value) + " MiB"); },
  };

  /* The top bar: brand, the console's pages, the apps, the connection state. */
  let connection = null;
  async function mountNav(active, target) {
    const host = target || document.getElementById("vc-top");
    if (!host) return;
    token();
    const pages = [["live", "Live", "/#live"], ["dashboard", "Dashboard", "/#dashboard"], ["capabilities", "Capabilities", "/#capabilities"]];
    const nav = h("nav", { class: "vc-nav", aria: { label: "Console" } },
      pages.map(([name, title, href]) => h("a", { href, dataset: { page: name }, "aria-current": name === active ? "page" : null }, title)));
    connection = h("span", { class: "vc-conn", dataset: { state: "idle" }, role: "status" }, h("i"), h("span", null, "Ready"));
    clear(host);
    host.setAttribute("class", "vc-top");
    host.appendChild(h("div", { class: "vc-top-inner" },
      h("a", { class: "vc-brand", href: "/#live", aria: { label: "Voice OS console" } }, mark(), h("b", null, "Voice OS"), h("span", null, "Console")),
      nav,
      h("div", { class: "vc-top-right" },
        connection,
        h("span", { class: "vc-readonly", title: "The console only reads. It never acts, approves or types." }, icon("eye"), h("span", null, "Read only")))));
    try {
      const { apps } = await api("apps");
      if (apps.length) nav.appendChild(h("span", { class: "vc-sep", "aria-hidden": "true" }));
      for (const app of apps) {
        const ok = app.available && app.has_page;
        nav.appendChild(h("a", {
          href: ok ? "/apps/" + encodeURIComponent(app.name) + "/" : "/#apps",
          class: ok ? null : "vc-off",
          dataset: { page: app.name },
          title: ok ? app.title : app.title + " is unavailable: " + app.error,
          "aria-current": app.name === active ? "page" : null,
        }, app.title, ok ? null : h("small", null, "off")));
      }
    } catch (_e) { /* the pages still work */ }
    return nav;
  }
  function setActive(name) {
    for (const link of document.querySelectorAll(".vc-nav a")) {
      if (link.dataset.page === name) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
  }
  function setConnection(state, text) {
    if (!connection) return;
    connection.dataset.state = state;
    connection.lastChild.textContent = text;
  }

  /* One tooltip for every chart. */
  let tip = null;
  function showTip(event, title, rows) {
    if (!tip) { tip = h("div", { class: "vc-tip", role: "tooltip" }); document.body.appendChild(tip); }
    clear(tip);
    tip.appendChild(h("strong", null, title));
    for (const row of rows || []) {
      const key = h("i");
      if (row.color) key.style.background = row.color;
      tip.appendChild(h("div", null, h("span", null, row.color ? key : null, row.label), h("b", null, row.value)));
    }
    tip.hidden = false;
    let x, y;
    if (event && "clientX" in event && event.clientX) { x = event.clientX; y = event.clientY; }
    else if (event && event.target && event.target.getBoundingClientRect) {
      const box = event.target.getBoundingClientRect(); x = box.left + box.width / 2; y = box.top;
    } else { x = 0; y = 0; }
    const width = tip.offsetWidth, height = tip.offsetHeight;
    let left = x + 14, top = y - height - 12;
    if (left + width > window.innerWidth - 8) left = x - width - 14;
    if (top < 8) top = y + 16;
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  }
  function hideTip() { if (tip) tip.hidden = true; }

  window.VoiceConsole = Object.freeze({
    token, api, apiText, stream, ApiError, h, svg, clear, icon, mark, statusPill, tierBadge, STATUS, TIERS, fmt,
    mountNav, setActive, setConnection, showTip, hideTip,
  });
})();
