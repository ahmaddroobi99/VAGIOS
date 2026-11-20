/* The Dashboard page: counts from the audit log, the task store, the memory log and the model-use log
 * (/api/dashboard). Every number is a count of what the files hold; the definitions are in
 * voice_os/console/dashboard.py and in each card's subtitle. It refreshes every 30 s while the page is shown and keeps
 * the previous drawing (dimmed) while it reloads.
 */
(function () {
  "use strict";
  const V = window.VoiceConsole;
  const C = window.VoiceCharts;
  const { h, clear, fmt } = V;
  const VERIFIED = { key: "verified", label: "Verified", color: "#3987e5" };
  const UNVERIFIED = { key: "unverified", label: "Not verified", color: "#d95926" };
  const OUTCOMES = [
    ["succeeded", "Verified", "#0ca30c", "light"],
    ["failed", "Failed", "#d03b3b", "light"],
    ["unknown", "Unconfirmed", "#fab219", "dark"],
    ["blocked", "Blocked", "#ec835a", "dark"],
    ["waiting_approval", "Waiting for approval", "#3987e5", "light"],
    ["cancelled", "Cancelled", "#898781", "dark"],
  ];
  let root, body, updated, days = 30, timer = null, loading = false, started = false;

  function tile(label, value, note, color) {
    const key = h("i");
    if (color) key.style.background = color;
    return h("div", { class: "vc-tile" }, h("div", { class: "vc-tile-label" }, color ? key : null, label),
      h("div", { class: "vc-tile-value" }, value), note ? h("div", { class: "vc-tile-note" }, note) : null);
  }

  function card(title, sub, content, wide) {
    return h("section", { class: "vc-card" + (wide ? " vc-span-2" : "") }, h("h2", null, title), sub ? h("p", { class: "vc-sub" }, sub) : null, content);
  }

  function hourLabel(iso) { return new Date(iso).toLocaleTimeString([], { hour: "2-digit" }); }

  function draw(data) {
    const a = data.audit, tasks = data.tasks, memory = data.memory, models = data.models;
    clear(body);
    const failed = (a.statuses.failed || 0) + (a.statuses.unknown || 0);
    body.appendChild(h("div", { class: "vc-tiles" },
      tile("Steps recorded", fmt.number(a.total), a.first ? "since " + fmt.day(a.first) : "none yet"),
      tile("Verified", fmt.percent(a.verified_rate), fmt.number(a.verified) + " of " + fmt.number(a.ran) + " that ran", "#0ca30c"),
      tile("Failed or unconfirmed", fmt.number(failed), fmt.number(a.statuses.blocked || 0) + " blocked before acting", "#d03b3b"),
      tile("Approvals asked", fmt.number(a.approvals.asked), fmt.number(a.approvals.granted) + " granted · " +
        fmt.number((a.approvals.rejected || 0) + (a.approvals.expired || 0) + (a.approvals.cancelled || 0)) + " refused", "#fab219"),
      tile("Private steps", fmt.number(a.private), "kept as lengths only"),
      tile("Tasks in the store", tasks.available ? fmt.number(tasks.total) : "—", tasks.available ?
        Object.entries(tasks.statuses).map(([k, v]) => v + " " + k).join(" · ") || "none" : tasks.error)));
    if (a.bad_lines) {
      body.appendChild(h("div", { class: "vc-notice", dataset: { kind: "warn" } },
        h("strong", null, fmt.number(a.bad_lines) + " line(s) "), "of the audit log are not records and are not counted."));
    }

    const grid = h("div", { class: "vc-grid vc-grid-2" });
    grid.style.marginTop = "16px";
    body.appendChild(grid);

    const perDay = h("div");
    grid.appendChild(card("Steps per day", "The last " + days + " days, local time. A step is one audit record.", perDay, true));
    C.columns(perDay, a.per_day.map((d) => ({ label: fmt.day(d.start), tip: fmt.day(d.start), values: d })), [VERIFIED, UNVERIFIED],
      { title: "Steps per day", itemName: "Day", empty: "No steps in the last " + days + " days." });

    const perHour = h("div");
    grid.appendChild(card("Steps per hour", "The last 24 hours.", perHour));
    C.columns(perHour, a.per_hour.map((d) => ({ label: hourLabel(d.start), tip: fmt.dateTime(d.start), values: d })), [VERIFIED, UNVERIFIED],
      { title: "Steps per hour", itemName: "Hour", height: 160, empty: "No steps in the last 24 hours." });

    const outcomes = h("div");
    grid.appendChild(card("Outcomes", "As the runtime classifies each record (voice_os.contracts.classify).", outcomes));
    C.segmented(outcomes, OUTCOMES.map(([key, label, color, ink]) => ({ label, value: a.statuses[key] || 0, color, ink })),
      { empty: "No records yet." });
    const tierBars = h("div");
    tierBars.style.marginTop = "14px";
    outcomes.appendChild(h("h2", null, "Tiers"));
    outcomes.appendChild(tierBars);
    C.bars(tierBars, ["0", "1", "2", "3"].map((tier) => ({
      label: "Tier " + tier + " · " + V.TIERS[tier], value: a.tiers[tier] || 0,
    })), { valueName: "Steps" });

    const top = h("div");
    grid.appendChild(card("Top capabilities", "Steps per capability; the note is the share verified.", top));
    if (a.top_capabilities.length) {
      C.bars(top, a.top_capabilities.map((c) => ({
        label: c.name, mono: true, value: c.count, note: fmt.number(c.count) + " · " + fmt.percent(c.count ? c.verified / c.count : null),
        extra: [{ label: "Verified", value: fmt.number(c.verified) }, { label: "Failed or unconfirmed", value: fmt.number(c.failed) }],
      })), { valueName: "Steps" });
    } else top.appendChild(h("p", { class: "vc-dim" }, "No steps yet."));

    const failures = h("ul", { class: "vc-list" });
    const more = h("ul", { class: "vc-list" });
    a.failures.forEach((f, index) => {
      (index < 5 ? failures : more).appendChild(h("li", null,
        h("div", { class: "vc-row" }, V.statusPill(f.status), h("span", { class: "vc-cap" }, f.capability || "(no step)"),
          h("span", { class: "vc-dim" }, f.ts ? fmt.dateTime(f.ts) : "")),
        f.goal ? h("div", { class: "vc-line" }, "“" + f.goal + "”") : null,
        h("div", { class: "vc-line" }, f.outcome || ""),
        f.evidence && f.evidence !== f.outcome ? h("div", { class: "vc-line vc-dim" }, "Evidence: " + f.evidence) : null));
    });
    grid.appendChild(card("Recent failures", "The newest steps that failed or could not be confirmed (dry runs left out).",
      a.failures.length ? h("div", null, failures, more.childElementCount ?
        h("details", { class: "vc-table-toggle" }, h("summary", null, more.childElementCount + " more"), more) : null)
        : h("p", { class: "vc-dim" }, "Nothing has failed.")));

    const approvals = h("div");
    approvals.appendChild(h("dl", { class: "vc-kv" },
      h("dt", null, "Asked"), h("dd", null, fmt.number(a.approvals.asked)),
      h("dt", null, "Granted"), h("dd", null, fmt.number(a.approvals.granted)),
      h("dt", null, "Rejected or blocked"), h("dd", null, fmt.number(a.approvals.rejected)),
      h("dt", null, "Expired"), h("dd", null, fmt.number(a.approvals.expired)),
      h("dt", null, "Cancelled"), h("dd", null, fmt.number(a.approvals.cancelled)),
      h("dt", null, "Dry runs"), h("dd", null, fmt.number(a.dry_runs))));
    const sources = h("div");
    sources.style.marginTop = "16px";
    approvals.appendChild(h("h2", null, "Where requests came from"));
    approvals.appendChild(sources);
    C.bars(sources, Object.entries(a.sources).map(([name, count]) => ({ label: name, value: count })), { valueName: "Steps" });
    grid.appendChild(card("Approvals", "Asked: an approval was requested (pending). Granted: a step ran after its approval.", approvals));

    const effects = h("div");
    const kinds = Object.entries(a.effects);
    if (kinds.length) {
      C.bars(effects, kinds.map(([kind, count]) => ({ label: kind, mono: true, value: count })), { valueName: "Steps", color: "var(--vc-series-7)" });
      const extra = [...Object.entries(a.reversible).map(([k, v]) => "reversible " + k + ": " + v),
        ...Object.entries(a.categories).slice(0, 6).map(([k, v]) => k + ": " + v)];
      if (extra.length) effects.appendChild(h("p", { class: "vc-sub" }, extra.join(" · ")));
    } else {
      effects.appendChild(h("p", { class: "vc-dim" }, "No record declares its effects yet. Once capabilities declare them (C1: keys, pointer, type, clipboard, spawn, signal, file_write, cloud_send, memory, network), each record carries them and they are counted here."));
    }
    grid.appendChild(card("Effects", "What the steps did to the world, as each record declares it.", effects));

    const taskBox = h("div");
    if (tasks.available && tasks.recent.length) {
      taskBox.appendChild(h("div", { class: "vc-table-wrap" }, h("table", { class: "vc-table" },
        h("thead", null, h("tr", null, h("th", null, "Request"), h("th", null, "Status"), h("th", { class: "vc-num" }, "Steps verified"),
          h("th", { class: "vc-num" }, "Tier"), h("th", null, "Updated"))),
        h("tbody", null, tasks.recent.map((t) => h("tr", null,
          h("td", { class: "vc-wrap" }, t.goal), h("td", null, t.status), h("td", { class: "vc-num" }, t.verified_steps + " of " + t.steps),
          h("td", { class: "vc-num" }, t.tier === null ? "—" : String(t.tier)), h("td", null, fmt.dateTime(t.updated))))))));
    } else taskBox.appendChild(h("p", { class: "vc-dim" }, tasks.available ? "No tasks of several steps yet." : tasks.error));
    grid.appendChild(card("Tasks", "Requests of several steps, from the task store (read only)." +
      (tasks.available && (tasks.budgets || tasks.confirmations) ? " Long tasks: " + tasks.budgets + " budgets, " + tasks.confirmations + " confirmations." : ""), taskBox));

    const memoryBox = h("div");
    if (memory.available) {
      memoryBox.appendChild(h("div", { class: "vc-tiles" },
        tile("Now", fmt.mib(memory.rss_now), "resident memory"),
        tile("Idle", fmt.mib(memory.rss_idle), "least in the window"),
        tile("Peak", fmt.mib(memory.rss_peak), "most in the window"),
        tile("Least available", fmt.mib(memory.available_min), "memory free for apps")));
      const chart = h("div");
      chart.style.marginTop = "16px";
      memoryBox.appendChild(chart);
      C.line(chart, memory.series.map((p) => ({ t: new Date(p.ts), v: p.rss_mib })), { name: "Resident", unit: "MiB",
        title: "Voice OS resident memory", height: 170 });
    } else memoryBox.appendChild(h("p", { class: "vc-dim" }, "No memory samples yet (state/logs/memory.log)."));
    grid.appendChild(card("Voice OS memory", memory.available ? "One sample a minute from the memory log, " + fmt.dateTime(memory.from) + " to " + fmt.dateTime(memory.to) + "." : "", memoryBox, true));

    const modelBox = h("div");
    if (models.available && models.calls) {
      modelBox.appendChild(h("dl", { class: "vc-kv" },
        h("dt", null, "Calls"), h("dd", null, fmt.number(models.calls)),
        h("dt", null, "Failed"), h("dd", null, fmt.number(models.failed)),
        h("dt", null, "Cost"), h("dd", null, "$" + models.cost_usd.toFixed(4))));
      const list = h("div");
      list.style.marginTop = "14px";
      modelBox.appendChild(list);
      C.bars(list, models.models.map((m) => ({ label: m.name, value: m.calls })), { valueName: "Calls" });
    } else modelBox.appendChild(h("p", { class: "vc-dim" }, "No model calls in this period."));
    grid.appendChild(card("Model calls", "The last " + days + " days. The log keeps the provider, model, tokens and cost; never the prompt.", modelBox));
  }

  async function load() {
    if (loading) return;
    loading = true;
    body.classList.add("vc-loading");
    try {
      const data = await V.api("dashboard", { days });
      draw(data);
      updated.textContent = "Updated " + fmt.time(data.generated);
    } catch (error) {
      clear(body).appendChild(h("div", { class: "vc-notice", dataset: { kind: "error" } },
        h("strong", null, "The dashboard could not be read. "), String(error.message || error)));
    } finally {
      loading = false;
      body.classList.remove("vc-loading");
    }
  }

  function start(container) {
    if (started) { load(); return; }
    started = true;
    root = container;
    const range = h("div", { class: "vc-seg", role: "group", aria: { label: "Period" } },
      [7, 30, 90].map((n) => h("button", { type: "button", "aria-pressed": n === days ? "true" : "false",
        onclick: (e) => {
          days = n;
          for (const b of range.querySelectorAll("button")) b.setAttribute("aria-pressed", b === e.currentTarget ? "true" : "false");
          load();
        } }, n + " days")));
    updated = h("span", { class: "vc-count" });
    body = h("div");
    root.append(
      h("div", { class: "vc-head" }, h("div", null, h("h1", null, "Dashboard"),
        h("p", null, "What Voice OS did, counted from its own records: steps, verification, approvals, tasks, memory and model use."))),
      h("div", { class: "vc-toolbar" }, range,
        h("button", { class: "vc-btn", type: "button", onclick: load }, V.icon("refresh"), "Refresh"), updated),
      body);
    load();
    timer = setInterval(() => { if (!document.hidden && root.offsetParent !== null) load(); }, 30000);
  }

  window.VoiceDashboard = Object.freeze({ start, stop() { clearInterval(timer); } });
})();
