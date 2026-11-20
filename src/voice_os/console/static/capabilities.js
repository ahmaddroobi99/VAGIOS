/* The Capabilities page: every capability the runtime knows (/api/capabilities), with its tier and contract, and
 * its effects once the registry declares them. Filters by words, tier and pack.
 */
(function () {
  "use strict";
  const V = window.VoiceConsole;
  const { h, clear, fmt } = V;
  let started = false;

  function start(root) {
    if (started) return;
    started = true;
    const filters = { text: "", tiers: new Set(), pack: "" };
    const search = h("input", { class: "vc-input", type: "search", placeholder: "Filter by name, argument, method, outcome…",
      aria: { label: "Filter the capabilities" } });
    const tiers = h("div", { class: "vc-seg", role: "group", aria: { label: "Tiers" } },
      ["0", "1", "2", "3"].map((tier) => h("button", { type: "button", "aria-pressed": "false", title: "Tier " + tier + ": " + V.TIERS[tier],
        onclick: (e) => {
          const on = !filters.tiers.has(tier);
          if (on) filters.tiers.add(tier); else filters.tiers.delete(tier);
          e.currentTarget.setAttribute("aria-pressed", on ? "true" : "false");
          draw();
        } }, "T" + tier)));
    const packs = h("select", { class: "vc-select", aria: { label: "Pack" }, onchange: (e) => { filters.pack = e.target.value; draw(); } });
    const counter = h("span", { class: "vc-count" });
    const summary = h("div");
    const table = h("div");
    root.append(
      h("div", { class: "vc-head" }, h("div", null, h("h1", null, "Capabilities"),
        h("p", null, "What Voice OS can do, read from its registry: each capability's tier (computed in code, never from a model or a page), how it acts and how it checks itself."))),
      summary,
      h("div", { class: "vc-toolbar" }, h("div", { class: "vc-grow" }, search), tiers, packs, counter),
      table);
    let items = [];
    let withEffects = 0;
    search.addEventListener("input", () => { filters.text = search.value.trim().toLowerCase(); draw(); });

    function draw() {
      const shown = items.filter((c) => {
        if (filters.tiers.size && !filters.tiers.has(String(c.tier))) return false;
        if (filters.pack && (c.pack || "core") !== filters.pack) return false;
        if (filters.text) {
          const hay = [c.name, c.pack, c.method, c.verify_level, c.target_kind, c.expects, ...(c.arguments || []), ...(c.effects || [])]
            .join(" ").toLowerCase();
          if (!hay.includes(filters.text)) return false;
        }
        return true;
      });
      counter.textContent = shown.length + " of " + items.length;
      clear(table);
      if (!shown.length) { table.appendChild(h("div", { class: "vc-empty" }, h("strong", null, "No capability matches"), "Clear the filters to see all.")); return; }
      table.appendChild(h("div", { class: "vc-table-wrap" }, h("table", { class: "vc-table" },
        h("thead", null, h("tr", null, ["Capability", "Tier", "Pack", "Arguments", "Acts by", "Checks", "Target",
          withEffects ? "Effects" : null, "Afterwards"].filter(Boolean).map((t) => h("th", null, t)))),
        h("tbody", null, shown.map((c) => h("tr", null,
          h("td", { class: "vc-name" }, c.name, c.private ? h("span", { class: "vc-dim", title: "Private: its log keeps lengths only" }, " · private") : null),
          h("td", null, V.tierBadge(c.tier)),
          h("td", null, c.pack || "core"),
          h("td", null, (c.arguments || []).length ? (c.arguments || []).map((a) => h("span", { class: "vc-chip vc-arg" }, h("b", null, a))) : h("span", { class: "vc-dim" }, "none")),
          h("td", null, c.method),
          h("td", null, c.verify_level),
          h("td", null, c.target_kind),
          withEffects ? h("td", null, (c.effects || []).length ? c.effects.map((k) => h("span", { class: "vc-chip vc-effect", dataset: { kind: k } }, k)) : h("span", { class: "vc-dim" }, "reads only")) : null,
          h("td", { class: "vc-wrap" }, c.expects)))))));
    }

    V.api("capabilities").then((data) => {
      if (data.error) {
        summary.appendChild(h("div", { class: "vc-notice", dataset: { kind: "error" } }, h("strong", null, "The registry could not be read. "), data.error));
        return;
      }
      items = data.capabilities;
      withEffects = data.with_effects || 0;
      const tierCounts = [0, 1, 2, 3].map((t) => items.filter((c) => c.tier === t).length);
      summary.appendChild(h("div", { class: "vc-tiles" },
        h("div", { class: "vc-tile" }, h("div", { class: "vc-tile-label" }, "Capabilities"), h("div", { class: "vc-tile-value" }, fmt.number(data.count)),
          h("div", { class: "vc-tile-note" }, fmt.number(data.packs) + " packs and the core registry")),
        ...tierCounts.map((n, t) => h("div", { class: "vc-tile" }, h("div", { class: "vc-tile-label" }, V.tierBadge(t)),
          h("div", { class: "vc-tile-value" }, fmt.number(n)), h("div", { class: "vc-tile-note" }, V.TIERS[t]))),
        h("div", { class: "vc-tile" }, h("div", { class: "vc-tile-label" }, "Effects declared"), h("div", { class: "vc-tile-value" }, fmt.number(withEffects)),
          h("div", { class: "vc-tile-note" }, withEffects ? "capabilities state what they do" : "not yet (C1)"))));
      summary.lastChild.style.marginBottom = "16px";
      const names = [...new Set(items.map((c) => c.pack || "core"))].sort();
      packs.appendChild(h("option", { value: "" }, "All packs"));
      for (const name of names) packs.appendChild(h("option", { value: name }, name));
      draw();
    }).catch((error) => {
      summary.appendChild(h("div", { class: "vc-notice", dataset: { kind: "error" } }, h("strong", null, "The catalogue could not be read. "), String(error.message || error)));
    });
  }

  window.VoiceCapabilities = Object.freeze({ start });
})();
