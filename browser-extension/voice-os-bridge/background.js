// Voice OS Bridge, browser side: asks Voice OS on 127.0.0.1 for work and answers with the active tab's controls
// or its readable text. Only after pairing (port and token saved in the options page). It never runs anything Voice
// OS sends: the requests it knows are "snapshot" and "text", and its answer goes only to 127.0.0.1. Private windows
// are never read. Its token and a page go only to a program that has just proved it holds the token too (proved).
"use strict";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const KINDS = new Set(["snapshot", "text"]);
const HISTORY = 6;
// What Voice OS signs with the pairing token to prove it holds it (voice_os.bridge.PROOF_CONTEXT).
const CONTEXT = "voice-os-bridge/v1/server-proof";
// What the options page shows after the pairing line, as the add-on last found the program on the port.
const PROVED = "Voice OS proved it has the pairing token, so the add-on answers it.";
const SILENT = "Nothing answers on that port: Voice OS is not running, or its bridge is off.";
const UNPROVED = (status) => `The program on that port did not prove it has the pairing token (it answered ${status}), ` +
  "so nothing was sent to it. A Voice OS from before this check cannot prove it: update Voice OS.";
const WRONG = "The program on that port gave a wrong proof of the pairing token, so nothing was sent to it. If Voice " +
  "OS made a new pairing line, save it here again; otherwise another program is using the port.";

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

const hex = (bytes) => Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");

// HMAC-SHA256 (RFC 2104) keyed with the token over "nonce|CONTEXT|port" (voice_os.bridge.proof): the port is in it,
// so the right token's answer from a server on another port is not the proof for this one.
async function proofOf(token, nonce, port) {
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", encoder.encode(token), { name: "HMAC", hash: "SHA-256" }, false,
    ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, encoder.encode(`${nonce}|${CONTEXT}|${port}`)));
}

// Whether two texts are the same, reading every character of both whatever differs (no early exit).
function same(offered, expected) {
  if (typeof offered !== "string" || typeof expected !== "string" || offered.length !== expected.length) return false;
  let differs = 0;
  for (let index = 0; index < expected.length; index += 1) {
    differs |= offered.charCodeAt(index) ^ expected.charCodeAt(index);
  }
  return differs === 0;
}

// The state for the options page, written only when it changes. Never a token, nonce or proof.
async function say(status) {
  const { status: was } = await browser.storage.local.get(["status"]);
  if (was !== status) await browser.storage.local.set({ status });
}

// Whether the program on the port proves, over a fresh nonce, that it holds the token. Asked without the token: a
// listener that was shown the token could work out any proof itself.
async function proved(base, token, port) {
  const nonce = hex(crypto.getRandomValues(new Uint8Array(32)));
  let reply;
  try {
    reply = await fetch(`${base}/challenge`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nonce }),
      cache: "no-store",
      redirect: "error",
    });
  } catch (error) {
    await say(SILENT);
    return false;
  }
  if (reply.status !== 200) {
    await say(UNPROVED(reply.status));
    return false;
  }
  let offered;
  try {
    offered = await reply.json();
  } catch (error) {
    offered = null;
  }
  const right = same(offered && offered.proof, await proofOf(token, nonce, port));
  await say(right ? PROVED : WRONG);
  return right;
}

async function serve() {
  for (;;) {
    const { port, token } = await browser.storage.local.get(["port", "token"]);
    if (!port || !token) {
      await sleep(5000);
      continue;
    }
    const base = `http://127.0.0.1:${port}/v1`;
    if (!(await proved(base, token, port))) {
      await sleep(5000);
      continue;
    }
    const headers = { Authorization: `Bearer ${token}` };
    try {
      const poll = await fetch(`${base}/poll`, { headers, cache: "no-store", redirect: "error" });
      if (poll.status === 204) continue;
      if (poll.status !== 200) {
        await sleep(5000);
        continue;
      }
      const job = await poll.json();
      if (!job || !KINDS.has(job.kind) || typeof job.id !== "string") continue;
      const snapshot = await answer(job.kind);
      // Asked again: the proof before the poll can be a long poll old, and the port may have changed hands since.
      if (!(await proved(base, token, port))) continue;
      await fetch(`${base}/result`, {
        method: "POST",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ id: job.id, snapshot }),
        cache: "no-store",
        redirect: "error",
      });
    } catch (error) {
      await sleep(5000);  // Voice OS is not running, or the bridge is off.
    }
  }
}

serve();
