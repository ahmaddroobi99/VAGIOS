// Voice OS Bridge, browser side: asks Voice OS on 127.0.0.1 for work and answers with the active tab's controls.
// Only after pairing (port and token saved in the options page). It never runs anything Voice OS sends:
// the one request it knows is "snapshot", and its answer goes only to 127.0.0.1.
"use strict";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function activeSnapshot() {
  const [tab] = await browser.tabs.query({ active: true, lastFocusedWindow: true });
  if (!tab || tab.id === undefined) return null;
  try {
    return await browser.tabs.sendMessage(tab.id, { kind: "snapshot" });
  } catch (error) {
    return null;  // A page the add-on cannot read (about:, the add-ons store, a PDF viewer).
  }
}

async function serve() {
  for (;;) {
    const { port, token } = await browser.storage.local.get(["port", "token"]);
    if (!port || !token) {
      await sleep(5000);
      continue;
    }
    const base = `http://127.0.0.1:${port}/v1`;
    const headers = { Authorization: `Bearer ${token}` };
    try {
      const poll = await fetch(`${base}/poll`, { headers, cache: "no-store" });
      if (poll.status === 204) continue;
      if (poll.status !== 200) {
        await sleep(5000);
        continue;
      }
      const job = await poll.json();
      if (!job || job.kind !== "snapshot" || typeof job.id !== "string") continue;
      const snapshot = await activeSnapshot();
      await fetch(`${base}/result`, {
        method: "POST",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ id: job.id, snapshot }),
      });
    } catch (error) {
      await sleep(5000);  // Voice OS is not running, or the bridge is off.
    }
  }
}

serve();
