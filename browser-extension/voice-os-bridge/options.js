"use strict";

const state = document.getElementById("state");

// The pairing line, then what the add-on last found on the port (background.js writes "status").
async function show() {
  const { port, token, status } = await browser.storage.local.get(["port", "token", "status"]);
  const paired = port && token ? `Paired with Voice OS on port ${port}.` : "Not paired.";
  state.textContent = port && token && status ? `${paired} ${status}` : paired;
}

document.getElementById("save").addEventListener("click", async () => {
  const parts = document.getElementById("pairing").value.trim().split(/\s+/);
  const port = Number(parts[0]);
  const token = parts[1] || "";
  if (!Number.isInteger(port) || port < 1024 || port > 65535 || !/^[0-9a-f]{32,}$/.test(token)) {
    state.textContent = "That is not a pairing line: a port, a space, and the token.";
    return;
  }
  // A new line starts without the old line's state.
  await browser.storage.local.remove(["status"]);
  await browser.storage.local.set({ port, token });
  document.getElementById("pairing").value = "";
  show();
});

document.getElementById("forget").addEventListener("click", async () => {
  await browser.storage.local.remove(["port", "token", "status"]);
  show();
});

browser.storage.onChanged.addListener((changes, area) => {
  if (area === "local") show();
});

show();
