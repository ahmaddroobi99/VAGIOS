// Voice OS Bridge, browser side: asks Voice OS on 127.0.0.1 for work and answers with the active tab's controls
// or its readable text. Only after pairing (port and token saved in the options page). It never runs anything Voice
// OS sends: the requests it knows are "snapshot" and "text", and its answer goes only to 127.0.0.1. Private windows
// are never read.
"use strict";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const KINDS = new Set(["snapshot", "text"]);
const HISTORY = 6;

// Where each tab has been lately (scheme, host and path; never the query or fragment), so Voice OS can tell a
// redirect from a wrong page. Kept in memory only, and forgotten when the tab closes.
const visited = new Map();

function plain(address) {
  try {
    const url = new URL(address);
    // A file's origin is "null": its place is file:// and its path.
    if (url.protocol === "file:") return ("file://" + url.pathname).slice(0, 2000);
    if (url.protocol !== "https:" && url.protocol !== "http:") return "";
    return (url.origin + url.pathname).slice(0, 2000);
  } catch (error) {
    return "";
  }
}

browser.tabs.onUpdated.addListener((tabId, change, tab) => {
  if (!change.url || (tab && tab.incognito)) return;
  const place = plain(change.url);
  if (!place) return;
  const list = visited.get(tabId) || [];
  if (list[list.length - 1] !== place) list.push(place);
  visited.set(tabId, list.slice(-HISTORY));
});
browser.tabs.onRemoved.addListener((tabId) => visited.delete(tabId));

async function tabFacts(tab) {
  const others = await browser.tabs.query({ windowId: tab.windowId });
  return {
    id: tab.id,
    window_id: tab.windowId,
    index: tab.index,
    count: others.length,
    status: tab.status === "loading" ? "loading" : "complete",
    history: visited.get(tab.id) || [],
  };
}

// A page the content script cannot read (Firefox's PDF viewer, a page still loading): its address and title from
// the tab itself, placed at the window's corner, with no controls. Pages that are not web pages or files: nothing.
async function tabOnly(tab) {
  if (!tab.url || !/^(https?|file):/.test(tab.url)) return null;
  const frame = await browser.windows.get(tab.windowId);
  return {
    url: tab.url.slice(0, 2000),
    title: (tab.title || "").slice(0, 2000),
    screen_x: (frame.left || 0) + 1,
    screen_y: (frame.top || 0) + 1,
    ratio: window.devicePixelRatio || 1,
    elements: [],
    reader: "tab",
  };
}

async function answer(kind) {
  const [tab] = await browser.tabs.query({ active: true, lastFocusedWindow: true });
  // A private window's tab is never reported (the manifest also keeps the add-on out of private windows).
  if (!tab || tab.id === undefined || tab.incognito) return null;
  let page = null;
  try {
    page = await browser.tabs.sendMessage(tab.id, { kind });
  } catch (error) {
    page = null;
  }
  if (!page) page = await tabOnly(tab);
  if (!page) return null;
  page.tab = await tabFacts(tab);
  return page;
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
      if (!job || !KINDS.has(job.kind) || typeof job.id !== "string") continue;
      const snapshot = await answer(job.kind);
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
