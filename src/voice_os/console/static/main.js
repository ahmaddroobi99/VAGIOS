/* The console page: the top bar and the four views (#live, #dashboard, #capabilities, #apps), one at a time. */
(function () {
  "use strict";
  const V = window.VoiceConsole;
  const { h, clear } = V;
  const VIEWS = ["live", "dashboard", "capabilities", "apps"];

  function appsView(root) {
    clear(root);
    root.appendChild(h("div", { class: "vc-head" }, h("div", null, h("h1", null, "Apps"),
      h("p", null, "Pages other parts of Voice OS plug into the console. An app that could not be loaded is listed with the reason; the console runs without it."))));
    const grid = h("div", { class: "vc-grid vc-grid-2" });
    root.appendChild(grid);
    V.api("apps").then(({ apps }) => {
      if (!apps.length) grid.appendChild(h("div", { class: "vc-empty" }, h("strong", null, "No apps are configured")));
      for (const app of apps) {
        const ok = app.available && app.has_page;
        grid.appendChild(h("section", { class: "vc-card vc-app-card" },
          h("header", null, h("h2", null, app.title),
            h("span", { class: "vc-status", dataset: { status: app.available ? "succeeded" : "failed" } },
              V.icon(app.available ? "check" : "cross"), app.available ? "Available" : "Unavailable")),
          h("div", { class: "vc-dim" }, h("code", null, app.module), " · /apps/" + app.name + "/"),
          app.available ? h("div", { class: "vc-meta" }, app.routes.map((r) => h("span", { class: "vc-chip vc-arg" }, h("b", null, "/api/" + app.name + "/" + r))))
            : h("pre", null, app.error),
          ok ? h("div", null, h("a", { class: "vc-btn vc-btn-primary", href: "/apps/" + encodeURIComponent(app.name) + "/" }, "Open " + app.title)) : null));
      }
    }).catch((error) => {
      grid.appendChild(h("div", { class: "vc-notice", dataset: { kind: "error" } }, String(error.message || error)));
    });
  }

  function show() {
    let view = (window.location.hash || "#live").slice(1);
    if (!VIEWS.includes(view)) view = "live";
    for (const name of VIEWS) document.getElementById("view-" + name).hidden = name !== view;
    V.setActive(view === "apps" ? "" : view);
    const root = document.getElementById("view-" + view);
    if (view === "live") window.VoiceLive.start(root);
    else if (view === "dashboard") window.VoiceDashboard.start(root);
    else if (view === "capabilities") window.VoiceCapabilities.start(root);
    else appsView(root);
    document.title = { live: "Live", dashboard: "Dashboard", capabilities: "Capabilities", apps: "Apps" }[view] + " · Voice OS console";
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (!V.token()) {
      const main = document.getElementById("view-live");
      main.hidden = false;
      main.appendChild(h("div", { class: "vc-notice", dataset: { kind: "warn" } },
        h("strong", null, "This page needs the console's address. "),
        "Open the address voice-os console printed (it ends in ?t=…); it lets this tab read the log."));
    }
    V.mountNav((window.location.hash || "#live").slice(1));
    window.addEventListener("hashchange", show);
    if (V.token()) show();
    V.setConnection("idle", "Ready");
  });
})();
