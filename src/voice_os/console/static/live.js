/* The Live page: every step Voice OS takes as a voice → action → effect trace, newest first, as it is written.
 *
 * History comes from /api/live/recent, then /api/live/stream continues from the cursors it gave, so nothing written
 * in between is missed. Records of one request (same task id, one after another) share a card: the words once, then
 * each step's action and effect. Filters only hide; pause keeps what arrives and shows it on resume.
 */
(function () {
  "use strict";
  const V = window.VoiceConsole;
  const { h, clear, icon, fmt } = V;
  const KEEP = 1500;
  const SEVERITY = ["unknown", "failed", "cancelled", "blocked", "waiting_approval", "succeeded"];
  const NOISE = /^WARNING \(VoskAPI:/;

  const state = {
    items: [],          // {kind: "group", ...} | {kind: "sys", ...}, oldest first
    queue: [],          // arrived while paused
    paused: false,
    cutoff: 0,          // items before this sequence number are cleared from view
    seq: 0,
    filters: { text: "", capability: "", tiers: new Set(), outcome: "", runtime: "events" },
    capabilities: new Set(),
    cursors: { cursor: "", panel_cursor: "" },
    stream: null,
    total: 0,
  };
  let root, list, counter, capabilitySelect, pauseButton, banner, started = false;

  function timeOf(item) { const t = new Date(item.ts || 0).getTime(); return isNaN(t) ? 0 : t; }

  function groupStatus(group) {
    const last = new Map();
    for (const step of group.steps) last.set(step.step_id || step.capability || "", step.status);
    let worst = "succeeded";
    for (const status of last.values()) if (SEVERITY.indexOf(status) < SEVERITY.indexOf(worst)) worst = status;
    return worst;
  }

  function addTrace(trace, fresh) {
    state.total += 1;
    if (trace.capability) {
      if (!state.capabilities.has(trace.capability)) { state.capabilities.add(trace.capability); fillCapabilities(); }
    }
    const top = state.items[state.items.length - 1];
    if (top && top.kind === "group" && top.task_id && top.task_id === trace.task_id && top.goal === (trace.goal || "")) {
      top.steps.push(trace);
      top.fresh = fresh;
      top.seq = ++state.seq;
      return top;
    }
    const group = { kind: "group", task_id: trace.task_id || "", goal: trace.goal || "", ts: trace.ts, source: trace.source || "",
      steps: [trace], seq: ++state.seq, fresh };
    state.items.push(group);
    return group;
  }

  function addSys(line, fresh) {
    state.items.push({ kind: "sys", ts: line.ts, text: line.text, level: line.level, seq: ++state.seq, fresh });
  }

  function trim() {
    if (state.items.length > KEEP) state.items.splice(0, state.items.length - KEEP);
  }

  /* Filtering */
  function stepMatches(step) {
    const f = state.filters;
    if (f.capability && step.capability !== f.capability) return false;
    const tier = step.step_tier !== undefined ? step.step_tier : step.tier;
    if (f.tiers.size && !f.tiers.has(String(tier))) return false;
    if (f.outcome === "verified" && step.verified !== true) return false;
    if (f.outcome === "unverified" && step.verified === true) return false;
    if (f.outcome === "failed" && !["failed", "unknown"].includes(step.status)) return false;
    if (f.outcome === "blocked" && step.status !== "blocked") return false;
    if (f.outcome === "waiting" && step.status !== "waiting_approval") return false;
    if (f.text) {
      const hay = [step.goal, step.capability, step.outcome, step.evidence, step.approval, step.source,
        ...(step.effects || []), ...Object.entries(step.arguments || {}).flat()].join(" ").toLowerCase();
      if (!hay.includes(f.text)) return false;
    }
    return true;
  }
  function sysVisible(item) {
    const mode = state.filters.runtime;
    if (mode === "off") return false;
    if (state.filters.capability || state.filters.tiers.size || state.filters.outcome) return false;
    if (state.filters.text && !item.text.toLowerCase().includes(state.filters.text)) return false;
    return mode === "all" || !NOISE.test(item.text);
  }

  /* Rendering */
  function argChips(args) {
    return Object.entries(args || {}).map(([key, value]) =>
      h("span", { class: "vc-chip vc-arg", title: key + " = " + value }, h("span", null, key + "="), h("b", null, value)));
  }

  function approvalChip(approval) {
    if (!approval || approval === "not_required") return null;
    const words = { pending: "approval asked", spoken: "approved by voice", rejected: "rejected", expired: "approval expired",
      cancelled: "cancelled" };
    return h("span", { class: "vc-chip" }, words[approval] || "approval: " + approval);
  }

  function stepNodes(step, expanded) {
    const tier = step.step_tier !== undefined ? step.step_tier : step.tier;
    const action = h("div", { class: "vc-action" },
      h("span", { class: "vc-cap" }, step.capability || "(no step)"),
      argChips(step.arguments),
      V.tierBadge(tier),
      approvalChip(step.approval),
      step.dry_run ? h("span", { class: "vc-chip" }, "dry run") : null,
      step.read_only ? h("span", { class: "vc-chip" }, "read-only mode") : null,
      step.late ? h("span", { class: "vc-chip", title: "Written after its step was reported timed out" }, "late") : null);
    const meta = [];
    for (const kind of step.effects || []) meta.push(h("span", { class: "vc-chip vc-effect", dataset: { kind } }, kind));
    if (step.category) meta.push(h("span", { class: "vc-chip" }, h("span", null, "category "), h("b", null, step.category)));
    if (step.reversible) meta.push(h("span", { class: "vc-chip" }, h("span", null, "reversible "), h("b", null, step.reversible)));
    if (step.rollback) meta.push(h("span", { class: "vc-chip" }, h("span", null, "undo "), h("b", null, step.rollback)));
    if (step.private) meta.push(h("span", { class: "vc-private", title: "A private capability: the log keeps lengths, not words" }, icon("lock"), "private · lengths only"));
    const effect = h("div", null,
      h("div", { class: "vc-effect-line" }, V.statusPill(step.status), h("span", { class: "vc-outcome" }, step.outcome || "")),
      step.evidence ? h("div", { class: "vc-evidence" }, h("b", null, "Evidence "), step.evidence) : null,
      meta.length ? h("div", { class: "vc-meta" }, meta) : null,
      expanded ? details(step) : null);
    return { action, effect };
  }

  function details(step) {
    const rows = [["task", step.task_id], ["step", step.step_id], ["action id", step.action_id], ["time", step.ts],
      ["tier (task)", step.tier], ["tier (step)", step.step_tier], ["approval", step.approval], ["verified", step.verified],
      ["target", step.target_identity], ["source", step.source], ["dry run", step.dry_run], ["read-only mode", step.read_only],
      ["contract schema", step.contract_schema], ["category", step.category], ["reversible", step.reversible],
      ["rollback", step.rollback], ["effects", (step.effects || []).join(", ")],
      ...Object.entries(step.extra || {})];
    return h("dl", { class: "vc-details" }, rows.filter(([, v]) => v !== undefined && v !== null && v !== "")
      .map(([k, v]) => [h("dt", null, k), h("dd", null, String(v))]));
  }

  function renderGroup(group, steps) {
    const status = groupStatus({ steps });
    const expanded = !!group.expanded;
    const card = h("article", { class: "vc-trace" + (group.fresh ? " vc-new" : ""), dataset: { status, seqKey: group.key || "" },
      "aria-expanded": expanded ? "true" : "false" });
    const toggle = h("button", { class: "vc-more", type: "button", "aria-expanded": expanded ? "true" : "false",
      onclick: () => { group.expanded = !group.expanded; group.fresh = false; card.replaceWith(renderGroup(group, steps)); } },
      expanded ? "Less" : "Details");
    card.appendChild(h("div", { class: "vc-trace-head" },
      h("time", { datetime: group.ts, title: group.ts }, fmt.time(group.ts)),
      h("span", { dataset: { ago: group.ts } }, fmt.ago(group.ts)),
      h("span", { class: "vc-chip" }, group.source || "voice"),
      steps.length > 1 ? h("span", null, steps.length + " records") : null,
      // One step: its effect line carries the status; several: the card's worst status leads.
      h("span", { class: "vc-push" }, steps.length > 1 ? V.statusPill(status) : null, toggle)));
    const flow = h("div", { class: "vc-flow" });
    flow.appendChild(h("div", { class: "vc-flow-label" }, icon("mic"), "Voice"));
    flow.appendChild(h("div", { class: "vc-flow-body" },
      group.goal ? h("div", { class: "vc-goal" }, "“" + group.goal + "”") : h("div", { class: "vc-goal vc-quiet" }, "(no words recorded)")));
    steps.forEach((step) => {
      const nodes = stepNodes(step, expanded);
      flow.appendChild(h("div", { class: "vc-flow-label" }, icon("bolt"), "Action"));
      flow.appendChild(h("div", { class: "vc-flow-body vc-step" }, nodes.action));
      flow.appendChild(h("div", { class: "vc-flow-label" }, icon("target"), "Effect"));
      flow.appendChild(h("div", { class: "vc-flow-body" }, nodes.effect));
    });
    card.appendChild(flow);
    return card;
  }

  function renderSys(item) {
    return h("div", { class: "vc-sys", dataset: { level: item.level } },
      h("span", null, item.ts ? fmt.time(item.ts) : ""), h("span", null, item.text));
  }
  function sysBlock() {
    return h("div", { class: "vc-sys-block" }, h("div", { class: "vc-sys-head" }, icon("terminal"), "Runtime log"));
  }

  function render() {
    clear(list);
    let groups = 0, steps = 0, shown = 0, block = null;
    for (let i = state.items.length - 1; i >= 0; i--) {
      const item = state.items[i];
      if (item.seq <= state.cutoff) break;
      if (item.kind === "group") {
        const matching = item.steps.filter(stepMatches);
        if (!matching.length) continue;
        groups += 1; steps += matching.length;
        list.appendChild(renderGroup(item, matching));
        block = null;
        shown += 1;
      } else if (sysVisible(item)) {
        // Runtime lines next to each other share one box.
        if (!block) { block = sysBlock(); list.appendChild(block); }
        block.appendChild(renderSys(item));
        shown += 1;
      }
      item.fresh = false;
    }
    if (!shown) {
      list.appendChild(h("div", { class: "vc-empty" },
        h("strong", null, state.total ? "Nothing matches these filters" : "Waiting for the first step"),
        state.total ? "Clear the filters to see every step." :
          "Say something to Voice OS, or run ./voice-os run --dry-run \"open mousepad\". Each step appears here as it is written to the audit log."));
    }
    counter.textContent = steps + (steps === 1 ? " step" : " steps") + " in " + groups + (groups === 1 ? " request" : " requests");
  }

  function prependNew(items) {
    // Fast path: put new cards on top without redrawing the whole list.
    if (state.cutoff || !list.firstChild || list.firstChild.classList.contains("vc-empty")) { render(); return; }
    for (const item of items) {
      if (item.kind === "group") {
        const matching = item.steps.filter(stepMatches);
        if (!matching.length) continue;
        const existing = list.querySelector(`[data-seq-key="${item.key}"]`);
        if (existing) existing.remove();
        list.insertBefore(renderGroup(item, matching), list.firstChild);
      } else if (sysVisible(item)) {
        let block = list.firstChild;
        if (!block || !block.classList.contains("vc-sys-block")) { block = sysBlock(); list.insertBefore(block, list.firstChild); }
        block.insertBefore(renderSys(item), block.children[1] || null);
      }
      item.fresh = false;
    }
    while (list.childElementCount > 600) list.removeChild(list.lastChild);
    updateCounter();
  }
  function updateCounter() {
    let groups = 0, steps = 0;
    for (const item of state.items) {
      if (item.kind !== "group" || item.seq <= state.cutoff) continue;
      const n = item.steps.filter(stepMatches).length;
      if (n) { groups += 1; steps += n; }
    }
    counter.textContent = steps + (steps === 1 ? " step" : " steps") + " in " + groups + (groups === 1 ? " request" : " requests");
  }

  let keys = 0;
  function apply(events) {
    const touched = [];
    for (const [kind, data] of events) {
      if (kind === "trace") {
        const group = addTrace(data, true);
        if (!group.key) group.key = "g" + (++keys);
        if (!touched.includes(group)) touched.push(group);
      } else if (kind === "panel") {
        addSys(data, true);
        touched.push(state.items[state.items.length - 1]);
      } else if (kind === "reset") {
        addSys({ ts: new Date().toISOString(), text: (data.file === "audit" ? "The audit log was " : "The runtime log was ") +
          ({ rotated: "replaced", truncated: "cut short", missing: "removed" }[data.why] || data.why) + "; following the new file.", level: "warning" }, true);
        touched.push(state.items[state.items.length - 1]);
      }
    }
    trim();
    prependNew(touched);
  }

  function onEvent(kind, data) {
    if (kind === "hello" || kind === "cursor") { state.cursors = data; return; }
    if (state.paused) {
      state.queue.push([kind, data]);
      banner.hidden = false;
      const waiting = state.queue.filter(([k]) => k === "trace").length;
      banner.textContent = waiting + (waiting === 1 ? " new step" : " new steps") + " while paused · Resume";
      return;
    }
    apply([[kind, data]]);
  }

  function setPaused(paused) {
    state.paused = paused;
    pauseButton.setAttribute("aria-pressed", paused ? "true" : "false");
    clear(pauseButton).append(icon(paused ? "play" : "pause"), paused ? "Resume" : "Pause");
    if (!paused) {
      const queued = state.queue.splice(0);
      banner.hidden = true;
      if (queued.length) apply(queued);
    }
    V.setConnection(paused ? "paused" : (state.live ? "live" : "connecting"), paused ? "Paused" : (state.live ? "Live" : "Connecting"));
  }

  function fillCapabilities() {
    if (!capabilitySelect) return;
    const current = capabilitySelect.value;
    clear(capabilitySelect);
    capabilitySelect.appendChild(h("option", { value: "" }, "All capabilities"));
    for (const name of [...state.capabilities].sort()) capabilitySelect.appendChild(h("option", { value: name }, name));
    capabilitySelect.value = current;
  }

  function toolbar() {
    const search = h("input", { class: "vc-input", type: "search", placeholder: "Filter steps…", title: "Matches the words, capability, arguments, outcome and evidence",
      aria: { label: "Filter the steps" } });
    let timer = null;
    search.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { state.filters.text = search.value.trim().toLowerCase(); render(); }, 120);
    });
    capabilitySelect = h("select", { class: "vc-select", aria: { label: "Capability" },
      onchange: (e) => { state.filters.capability = e.target.value; render(); } });
    fillCapabilities();
    const tiers = h("div", { class: "vc-seg", role: "group", aria: { label: "Tiers" } },
      ["0", "1", "2", "3"].map((tier) => h("button", { type: "button", "aria-pressed": "false", title: "Tier " + tier + ": " + V.TIERS[tier],
        onclick: (e) => {
          const on = !state.filters.tiers.has(tier);
          if (on) state.filters.tiers.add(tier); else state.filters.tiers.delete(tier);
          e.currentTarget.setAttribute("aria-pressed", on ? "true" : "false");
          render();
        } }, "T" + tier)));
    const outcome = h("select", { class: "vc-select", aria: { label: "Outcome" }, onchange: (e) => { state.filters.outcome = e.target.value; render(); } },
      h("option", { value: "" }, "All outcomes"), h("option", { value: "verified" }, "Verified"),
      h("option", { value: "unverified" }, "Not verified"), h("option", { value: "failed" }, "Failed or unconfirmed"),
      h("option", { value: "blocked" }, "Blocked"), h("option", { value: "waiting" }, "Waiting for approval"));
    const runtime = h("select", { class: "vc-select", aria: { label: "Runtime log" }, onchange: (e) => { state.filters.runtime = e.target.value; render(); } },
      h("option", { value: "events" }, "Runtime log: events"), h("option", { value: "all" }, "Runtime log: everything"),
      h("option", { value: "off" }, "Runtime log: off"));
    pauseButton = h("button", { class: "vc-btn", type: "button", "aria-pressed": "false", onclick: () => setPaused(!state.paused) },
      icon("pause"), "Pause");
    const clearButton = h("button", { class: "vc-btn", type: "button", title: "Hide what is shown now; the log itself is not changed",
      onclick: () => { state.cutoff = state.seq; render(); } }, "Clear view");
    counter = h("span", { class: "vc-count", aria: { live: "polite" } });
    return h("div", { class: "vc-toolbar" }, h("div", { class: "vc-grow" }, search), capabilitySelect, tiers, outcome, runtime,
      pauseButton, clearButton, counter);
  }

  async function start(container) {
    if (started) return;
    started = true;
    root = container;
    banner = h("button", { class: "vc-banner", type: "button", hidden: true, onclick: () => setPaused(false) });
    list = h("div", { class: "vc-stream", role: "feed", aria: { busy: "false", label: "Steps, newest first" } });
    root.append(
      h("div", { class: "vc-head" }, h("div", null, h("h1", null, "Live"),
        h("p", null, "Every step Voice OS takes, as it is written to the audit log: the words, the action that ran, and what it did. Newest first."))),
      toolbar(), banner, list);
    list.appendChild(h("div", { class: "vc-empty" }, h("strong", null, "Loading the log…")));
    try {
      const recent = await V.api("live/recent", { n: 300 });
      // Each file keeps its own order; runtime lines are merged in among the traces by time.
      const merged = [];
      let a = 0, b = 0;
      while (a < recent.traces.length || b < recent.panel.length) {
        const trace = recent.traces[a], line = recent.panel[b];
        if (line === undefined || (trace !== undefined && timeOf(trace) <= timeOf(line))) { merged.push({ kind: "trace", data: trace }); a += 1; }
        else { merged.push({ kind: "panel", data: line }); b += 1; }
      }
      for (const item of merged) {
        if (item.kind === "trace") { const g = addTrace(item.data, false); if (!g.key) g.key = "g" + (++keys); }
        else addSys(item.data, false);
      }
      state.cursors = { cursor: recent.cursor, panel_cursor: recent.panel_cursor };
      if (recent.skipped) addSys({ ts: "", text: recent.skipped + " line(s) of the audit log are not records and were skipped.", level: "warning" }, false);
      render();
    } catch (error) {
      clear(list).appendChild(h("div", { class: "vc-notice", dataset: { kind: "error" } },
        h("strong", null, "The log could not be read. "), String(error.message || error)));
      if (error.status === 401) { V.setConnection("offline", "No token"); return; }
    }
    state.stream = V.stream("live/stream", () => state.cursors, {
      onEvent,
      onState(value) {
        state.live = value === "live";
        if (state.paused) return;
        V.setConnection(value, { live: "Live", connecting: "Connecting", offline: "Offline" }[value] || value);
      },
    });
    setInterval(() => {
      for (const node of list.querySelectorAll("[data-ago]")) node.textContent = fmt.ago(node.dataset.ago);
    }, 20000);
  }

  window.VoiceLive = Object.freeze({ start });
})();
