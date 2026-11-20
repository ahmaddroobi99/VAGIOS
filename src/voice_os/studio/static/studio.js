/* System Design Studio, the console app (voice_os.studio.web).
 *
 * The console's address carries the token once (?t=…); the console keeps it in this tab's sessionStorage under
 * "voice-os-console-token", and every /api/ request sends it in the X-Console-Token header. This page reads it the
 * same way and passes it on in the link to the Theater.
 *
 * Nothing from an analysed project is ever put into the page as HTML: lists are built with textContent, and the
 * diagrams are SVG documents the server escaped, parsed with DOMParser and imported as nodes (they hold no script).
 */
(function () {
  "use strict";

  const KEY = "voice-os-console-token";
  const HEADER = "X-Console-Token";
  const API = "/api/studio/";
  const params = new URLSearchParams(window.location.search);
  let memoryToken = "";

  function token() {
    const given = params.get("t");
    if (given) {
      memoryToken = given;
      try { window.sessionStorage.setItem(KEY, given); } catch (_e) { /* kept in memory */ }
      // Out of the address bar and the history, as the console does: the tab keeps it (review of fb898c3).
      params.delete("t");
      const rest = params.toString();
      window.history.replaceState(null, "", window.location.pathname + (rest ? "?" + rest : "") + window.location.hash);
      return given;
    }
    if (!memoryToken) {
      try { memoryToken = window.sessionStorage.getItem(KEY) || ""; } catch (_e) { memoryToken = ""; }
    }
    return memoryToken;
  }

  const $ = (id) => document.getElementById(id);
  const state = {
    projects: [], project: "", index: null, versionAt: -1, design: null, tab: "architecture",
    view: null, svg: null,
  };

  function url(route, query) {
    const search = new URLSearchParams();
    Object.entries(query || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
    });
    const text = search.toString();
    return API + route + (text ? "?" + text : "");
  }

  async function call(route, query, as) {
    let response;
    try {
      response = await fetch(url(route, query), { headers: { [HEADER]: token() }, cache: "no-store" });
    } catch (_e) {
      throw new Error("The studio's server cannot be reached. Open this page from the Voice OS console (voice-os console).");
    }
    if (!response.ok) {
      let message = response.status + " " + response.statusText;
      try { const body = await response.json(); if (body && body.error) message = body.error; } catch (_e) { /* not JSON */ }
      throw new Error(message);
    }
    return as === "text" ? response.text() : response.json();
  }

  function say(message, kind) {
    const status = $("status");
    status.textContent = message || "";
    status.dataset.kind = kind || "";
  }

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  }

  function option(value, text) {
    const node = document.createElement("option");
    node.value = value;
    node.textContent = text;
    return node;
  }

  function number(value) { return Number(value || 0).toLocaleString("en-US"); }

  /* ------------------------------------------------------------------------------------------------ projects */

  async function loadProjects(select) {
    const found = await call("projects");
    state.projects = found.projects || [];
    const picker = $("project");
    picker.replaceChildren(option("", state.projects.length ? "Choose a project…" : "No project yet"));
    state.projects.forEach((item) => {
      const label = item.name + (item.analysed ? "  ·  " + item.versions + " versions" : "  ·  not analysed");
      picker.appendChild(option(item.slug, label));
    });
    if (select) picker.value = select;
  }

  async function chooseProject(slug, version) {
    const item = state.projects.find((entry) => entry.slug === slug);
    if (!item) return;
    $("path").value = item.root;
    if (!item.analysed) {
      say("Not analysed yet: press Analyse to read " + item.root + ".", "");
      return;
    }
    state.project = slug;
    state.index = await call("versions", { project: slug });
    renderTimeline();
    const versions = state.index.versions;
    let at = versions.length - 1;
    if (version) {
      const wanted = versions.findIndex((entry) => entry.commit === version || entry.short === version);
      if (wanted >= 0) at = wanted;
    }
    await chooseVersion(at);
  }

  async function analyse(event) {
    event.preventDefault();
    const path = $("path").value.trim();
    const history = $("history").value || "8";
    if (!path) { say("Type the path of a folder, or choose a project.", "warning"); return; }
    $("analyze").disabled = true;
    say("Analysing " + path + " … a few seconds per version.", "");
    const started = performance.now();
    try {
      const index = await call("analyze", { path, history });
      await loadProjects(index.project.slug);
      await chooseProject(index.project.slug);
      const seconds = ((performance.now() - started) / 1000).toFixed(1);
      say(index.versions.length + " versions of " + index.project.name + " analysed in " + seconds + " s.", "good");
    } catch (error) {
      say(error.message, "critical");
    } finally {
      $("analyze").disabled = false;
    }
  }

  /* ------------------------------------------------------------------------------------------------ timeline */

  function renderTimeline() {
    const versions = state.index.versions;
    $("timeline").hidden = false;
    $("workspace").hidden = false;
    $("empty").hidden = true;
    $("project-name").textContent = state.index.project.name;
    $("project-root").textContent = state.index.project.root;
    const scrub = $("scrub");
    scrub.max = String(Math.max(versions.length - 1, 0));
    const spark = $("spark");
    spark.replaceChildren();
    const ns = "http://www.w3.org/2000/svg";
    const top = Math.max(1, ...versions.map((entry) => entry.lines || 0));
    const x = (index) => versions.length > 1 ? 10 + index * (980 / (versions.length - 1)) : 500;
    const y = (value) => 54 - (value / top) * 48;
    const line = document.createElementNS(ns, "polyline");
    line.setAttribute("points", versions.map((entry, index) => x(index) + "," + y(entry.lines || 0)).join(" "));
    line.setAttribute("class", "studio-spark-line");
    spark.appendChild(line);
    versions.forEach((entry, index) => {
      const dot = document.createElementNS(ns, "circle");
      dot.setAttribute("cx", String(x(index)));
      dot.setAttribute("cy", String(y(entry.lines || 0)));
      dot.setAttribute("r", "4");
      dot.setAttribute("class", "studio-spark-dot");
      dot.dataset.index = String(index);
      const title = document.createElementNS(ns, "title");
      title.textContent = entry.short + " · " + number(entry.lines) + " lines · " + entry.modules + " modules";
      dot.appendChild(title);
      spark.appendChild(dot);
    });
    const ticks = $("ticks");
    ticks.replaceChildren();
    versions.forEach((entry, index) => {
      const item = element("li");
      const button = element("button", "", "studio-tick");
      button.type = "button";
      button.dataset.index = String(index);
      button.appendChild(element("span", (entry.date || "").slice(0, 10), "studio-tick-date"));
      button.appendChild(element("code", entry.short));
      button.appendChild(element("span", entry.subject, "studio-tick-subject"));
      button.title = entry.subject + "\n" + number(entry.lines) + " lines, " + entry.modules + " modules, "
        + entry.components + " components";
      item.appendChild(button);
      ticks.appendChild(item);
    });
    fillVersionSelects();
  }

  function fillVersionSelects() {
    const versions = state.index.versions;
    ["diff-a", "diff-b"].forEach((id) => {
      const select = $(id);
      select.replaceChildren(...versions.map((entry) => option(entry.commit, entry.short + " · " + (entry.date || "").slice(0, 10))));
    });
  }

  async function chooseVersion(at) {
    const versions = state.index.versions;
    if (at < 0 || at >= versions.length) return;
    state.versionAt = at;
    const entry = versions[at];
    $("scrub").value = String(at);
    document.querySelectorAll(".studio-tick").forEach((node) => {
      node.setAttribute("aria-current", node.dataset.index === String(at) ? "true" : "false");
    });
    document.querySelectorAll(".studio-spark-dot").forEach((node) => {
      node.classList.toggle("studio-current", node.dataset.index === String(at));
    });
    $("v-short").textContent = entry.short;
    $("v-date").textContent = entry.date;
    $("v-subject").textContent = entry.subject;
    $("v-author").textContent = entry.author ? "· " + entry.author : "";
    // No token in the link: the Theater reads it from this tab's sessionStorage (review of fb898c3).
    const watch = new URLSearchParams({ project: state.project, version: entry.commit });
    $("watch").href = "/apps/theater/?" + watch.toString();
    $("diff-b").value = entry.commit;
    $("diff-a").value = versions[Math.max(at - 1, 0)].commit;
    say("Loading " + entry.short + " …", "");
    try {
      state.design = await call("design", { project: state.project, version: entry.commit });
      fillDesignSelects();
      await renderTab();
      say("", "");
    } catch (error) {
      say(error.message, "critical");
    }
  }

  function fillDesignSelects() {
    const design = state.design;
    const component = $("component");
    const previous = component.value;
    const code = design.components.filter((item) => item.modules > 0);
    component.replaceChildren(...code.map((item) => option(item.id, item.name + " (" + item.modules + ")")));
    const largest = code.filter((item) => item.kind !== "tests").sort((a, b) => b.lines - a.lines)[0] || code[0];
    component.value = code.some((item) => item.id === previous) ? previous : (largest ? largest.id : "");
    fillModules();
    const sequence = $("sequence");
    const before = sequence.value;
    sequence.replaceChildren(...design.sequences.map((item) => option(item.id, item.title + " (" + item.steps.length + " calls)")));
    if (design.sequences.some((item) => item.id === before)) sequence.value = before;
  }

  function fillModules() {
    const component = state.design.components.find((item) => item.id === $("component").value);
    const select = $("module");
    select.replaceChildren(option("", "all modules"));
    (component ? component.members : []).forEach((member) => select.appendChild(option(member, member)));
  }

  /* ---------------------------------------------------------------------------------------------- diagrams */

  function query() {
    const versions = state.index.versions;
    const base = { project: state.project, version: versions[state.versionAt].commit, kind: state.tab };
    if (state.tab === "dependencies") base.component = $("component").value;
    if (state.tab === "classes") { base.component = $("component").value; base.module = $("module").value; }
    if (state.tab === "sequence") base.sequence = $("sequence").value;
    if (state.tab === "architecture" && $("all-deps").checked) base.reduce = "0";
    if (state.tab === "diff") { base.a = $("diff-a").value; base.b = $("diff-b").value; delete base.version; }
    return base;
  }

  async function renderTab() {
    document.querySelectorAll(".studio-tabs [role=tab]").forEach((tab) => {
      tab.setAttribute("aria-selected", tab.dataset.tab === state.tab ? "true" : "false");
    });
    document.querySelectorAll(".studio-controls [data-for]").forEach((control) => {
      control.hidden = !control.dataset.for.split(" ").includes(state.tab);
    });
    const parameters = query();
    if ((state.tab === "dependencies" || state.tab === "classes") && !parameters.component) {
      showMessage("This version has no code component."); return;
    }
    if (state.tab === "sequence" && !parameters.sequence) {
      showMessage("No entry point of this version reaches another module."); return;
    }
    $("mermaid").hidden = state.tab === "diff";
    try {
      const text = await call("svg", parameters, "text");
      showSvg(text);
    } catch (error) {
      showMessage(error.message);
    }
    await renderSide();
  }

  function showMessage(text) {
    $("stage").replaceChildren(element("p", text, "studio-muted studio-pad"));
    state.svg = null;
  }

  function showSvg(text) {
    const parsed = new DOMParser().parseFromString(text, "image/svg+xml");
    const root = parsed.documentElement;
    if (!root || root.nodeName !== "svg" || parsed.getElementsByTagName("parsererror").length) {
      showMessage("The drawing could not be read.");
      return;
    }
    const svg = document.importNode(root, true);
    const box = (svg.getAttribute("viewBox") || "0 0 800 600").split(/\s+/).map(Number);
    state.view = { x: box[0], y: box[1], w: box[2], h: box[3], full: box.slice() };
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.setAttribute("preserveAspectRatio", "xMidYMin meet");
    $("stage").replaceChildren(svg);
    state.svg = svg;
    fit();
    svg.querySelectorAll("g.node[data-id]").forEach((node) => {
      node.addEventListener("click", (event) => {
        if (state.dragged) return;
        event.stopPropagation();
        openComponent(node.dataset.id);
      });
    });
  }

  function openComponent(id) {
    if (!state.design) return;
    const component = state.design.components.find((item) => item.id === id);
    if (component && component.modules > 0 && (state.tab === "architecture" || state.tab === "diff" || state.tab === "dependencies")) {
      $("component").value = id;
      fillModules();
      state.tab = "dependencies";
      renderTab();
    }
  }

  function applyView() {
    if (!state.svg || !state.view) return;
    const v = state.view;
    state.svg.setAttribute("viewBox", [v.x, v.y, v.w, v.h].map((n) => n.toFixed(1)).join(" "));
  }

  function fit() {
    if (!state.view) return;
    const [x, y, w, h] = state.view.full;
    const stage = $("stage");
    const ratio = stage.clientWidth / Math.max(stage.clientHeight, 1);
    let width = w;
    let height = h;
    if (width / height < ratio) width = height * ratio; else height = width / ratio;
    state.view = { ...state.view, x: x - (width - w) / 2, y, w: width, h: height };
    applyView();
  }

  function zoom(factor, cx, cy) {
    if (!state.view) return;
    const v = state.view;
    const px = cx === undefined ? v.x + v.w / 2 : cx;
    const py = cy === undefined ? v.y + v.h / 2 : cy;
    const w = Math.min(Math.max(v.w * factor, 40), v.full[2] * 8 + 2000);
    const h = w * (v.h / v.w);
    state.view = { ...v, x: px - (px - v.x) * (w / v.w), y: py - (py - v.y) * (h / v.h), w, h };
    applyView();
  }

  function stagePoint(event) {
    const rect = $("stage").getBoundingClientRect();
    const v = state.view;
    return [v.x + ((event.clientX - rect.left) / rect.width) * v.w, v.y + ((event.clientY - rect.top) / rect.height) * v.h];
  }

  function wirePanZoom() {
    const stage = $("stage");
    stage.addEventListener("wheel", (event) => {
      if (!state.view) return;
      event.preventDefault();
      const [px, py] = stagePoint(event);
      zoom(event.deltaY > 0 ? 1.15 : 1 / 1.15, px, py);
    }, { passive: false });
    let drag = null;
    stage.addEventListener("pointerdown", (event) => {
      if (!state.view || event.button !== 0) return;
      drag = { x: event.clientX, y: event.clientY, view: { ...state.view }, moved: false };
      state.dragged = false;
      stage.setPointerCapture(event.pointerId);
    });
    stage.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const rect = stage.getBoundingClientRect();
      const dx = ((event.clientX - drag.x) / rect.width) * drag.view.w;
      const dy = ((event.clientY - drag.y) / rect.height) * drag.view.h;
      if (Math.abs(event.clientX - drag.x) + Math.abs(event.clientY - drag.y) > 4) { drag.moved = true; state.dragged = true; }
      state.view = { ...state.view, x: drag.view.x - dx, y: drag.view.y - dy };
      applyView();
    });
    const end = () => { drag = null; window.setTimeout(() => { state.dragged = false; }, 0); };
    stage.addEventListener("pointerup", end);
    stage.addEventListener("pointercancel", end);
    stage.addEventListener("keydown", (event) => {
      const step = state.view ? state.view.w * 0.08 : 0;
      const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
      if (moves[event.key] && state.view) {
        event.preventDefault();
        state.view = { ...state.view, x: state.view.x + moves[event.key][0], y: state.view.y + moves[event.key][1] };
        applyView();
      } else if (event.key === "+" || event.key === "=") { zoom(1 / 1.2); } else if (event.key === "-") { zoom(1.2); } else if (event.key === "0") { fit(); }
    });
    $("zoom-in").addEventListener("click", () => zoom(1 / 1.25));
    $("zoom-out").addEventListener("click", () => zoom(1.25));
    $("zoom-fit").addEventListener("click", fit);
    $("mermaid").addEventListener("click", showMermaid);
  }

  /* ---------------------------------------------------------------------------------------------- side panel */

  function heading(text) { return element("h3", text); }

  function definitionList(rows) {
    const list = element("dl", null, "studio-facts");
    rows.forEach(([term, value]) => {
      list.appendChild(element("dt", term));
      list.appendChild(element("dd", value));
    });
    return list;
  }

  function changeList(title, items, kind, sign) {
    const block = element("div");
    if (!items.length) return block;
    block.appendChild(element("h4", title + " (" + items.length + ")"));
    const list = element("ul", null, "studio-changes");
    items.slice(0, 80).forEach((text) => list.appendChild(element("li", sign + " " + text, "studio-" + kind)));
    if (items.length > 80) list.appendChild(element("li", "… " + (items.length - 80) + " more", "studio-muted"));
    block.appendChild(list);
    return block;
  }

  async function renderSide() {
    const side = $("side");
    const design = state.design;
    side.replaceChildren();
    if (!design) return;
    if (state.tab === "diff") {
      try {
        const found = await call("diff", { project: state.project, a: $("diff-a").value, b: $("diff-b").value });
        side.appendChild(heading(found.a.short + " → " + found.b.short));
        side.appendChild(definitionList(Object.entries(found.stats).map(([key, value]) =>
          [key, number(value.before) + " → " + number(value.after) + " (" + (value.delta >= 0 ? "+" : "") + number(value.delta) + ")"])));
        side.appendChild(changeList("Components added", found.components.added, "added", "+"));
        side.appendChild(changeList("Components removed", found.components.removed, "removed", "−"));
        side.appendChild(changeList("Modules added", found.modules.added, "added", "+"));
        side.appendChild(changeList("Modules removed", found.modules.removed, "removed", "−"));
        side.appendChild(changeList("Dependencies added", found.dependencies.added.map((dep) => dep.from + " → " + dep.to + " (" + dep.weight + ")"), "added", "+"));
        side.appendChild(changeList("Dependencies removed", found.dependencies.removed.map((dep) => dep.from + " → " + dep.to + " (" + dep.weight + ")"), "removed", "−"));
        side.appendChild(changeList("Classes added", found.classes.added, "added", "+"));
        side.appendChild(changeList("Classes removed", found.classes.removed, "removed", "−"));
        side.appendChild(changeList("Modules moved", found.modules.moved.map((item) => item.id + ": " + item.from + " → " + item.to), "changed", "~"));
        side.appendChild(changeList("Size changes", found.components.changed.map((item) => item.id + " " + (item.delta >= 0 ? "+" : "") + number(item.delta) + " lines"), "changed", "~"));
      } catch (error) {
        side.appendChild(element("p", error.message, "studio-muted"));
      }
      return;
    }
    const stats = design.stats;
    side.appendChild(heading(design.project.name + " · " + design.version.short));
    side.appendChild(definitionList([
      ["files", number(stats.files)], ["lines", number(stats.lines)], ["modules", number(stats.modules)],
      ["components", String(design.components.length)], ["classes", number(stats.classes)], ["tests", number(stats.tests)],
      ["cycles", design.cycles.length + " (" + (design.import_cycles || []).length + " at import time)"],
    ]));
    if (state.tab === "architecture") {
      side.appendChild(element("h4", "Components, top layer first"));
      const list = element("ul", null, "studio-components");
      design.components.slice().sort((a, b) => b.layer - a.layer || a.id.localeCompare(b.id)).forEach((item) => {
        const row = element("li");
        const button = element("button", item.name, "studio-link");
        button.type = "button";
        button.addEventListener("click", () => openComponent(item.id));
        row.appendChild(button);
        row.appendChild(element("span", " " + item.kind + " · layer " + item.layer + " · " + number(item.lines) + " lines", "studio-muted"));
        if (item.summary) row.appendChild(element("div", item.summary, "studio-summary"));
        list.appendChild(row);
      });
      side.appendChild(list);
      side.appendChild(element("h4", "External dependencies"));
      const external = element("ul", null, "studio-components");
      design.external.forEach((item) => external.appendChild(element("li", item.name + (item.version ? " " + item.version : "") + " · " + item.source)));
      side.appendChild(external);
    } else if (state.tab === "dependencies" || state.tab === "classes") {
      const component = design.components.find((item) => item.id === $("component").value);
      if (component) {
        side.appendChild(element("h4", component.id));
        if (component.summary) side.appendChild(element("p", component.summary, "studio-summary"));
        const list = element("ul", null, "studio-components");
        design.modules.filter((module) => module.component === component.id).forEach((module) => {
          const row = element("li", module.id.split(".").pop());
          row.appendChild(element("span", " " + number(module.lines) + " lines", "studio-muted"));
          if (module.doc) row.appendChild(element("div", module.doc, "studio-summary"));
          list.appendChild(row);
        });
        side.appendChild(list);
      }
    } else if (state.tab === "sequence") {
      const sequence = design.sequences.find((item) => item.id === $("sequence").value);
      if (sequence) {
        side.appendChild(element("h4", sequence.title));
        const list = element("ol", null, "studio-steps");
        sequence.steps.forEach((step) => list.appendChild(element("li", step.from.split(".").pop() + " → " + step.to.split(".").pop() + ": " + step.call)));
        side.appendChild(list);
      }
    }
  }

  async function showMermaid() {
    const side = $("side");
    try {
      const text = await call("mermaid", query(), "text");
      const copy = element("button", "Copy", "studio-btn");
      copy.type = "button";
      copy.addEventListener("click", () => {
        if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => say("Mermaid text copied.", "good"), () => say("Copying was refused; select the text instead.", "warning"));
      });
      side.replaceChildren(heading("Mermaid"), copy, element("pre", text, "studio-mermaid"));
    } catch (error) {
      say(error.message, "critical");
    }
  }

  /* -------------------------------------------------------------------------------------------------- wiring */

  function wire() {
    $("pick").addEventListener("submit", analyse);
    $("project").addEventListener("change", () => chooseProject($("project").value).catch((error) => say(error.message, "critical")));
    $("scrub").addEventListener("input", () => chooseVersion(Number($("scrub").value)));
    $("ticks").addEventListener("click", (event) => {
      const button = event.target.closest(".studio-tick");
      if (button) chooseVersion(Number(button.dataset.index));
    });
    $("spark").addEventListener("click", (event) => {
      const dot = event.target.closest("circle");
      if (dot) chooseVersion(Number(dot.dataset.index));
    });
    document.querySelectorAll(".studio-tabs [role=tab]").forEach((tab) => {
      tab.addEventListener("click", () => { state.tab = tab.dataset.tab; renderTab(); });
    });
    $("component").addEventListener("change", () => { fillModules(); renderTab(); });
    ["module", "sequence", "all-deps", "diff-a", "diff-b"].forEach((id) => $(id).addEventListener("change", renderTab));
    token();
    wirePanZoom();
    window.addEventListener("resize", () => { if (state.svg) fit(); });
  }

  async function start() {
    wire();
    try {
      await loadProjects(params.get("project") || "");
      if (params.get("project")) await chooseProject(params.get("project"), params.get("version"));
    } catch (error) {
      say(error.message, "critical");
    }
  }

  start();
})();
