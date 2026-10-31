"use strict";

const state = document.getElementById("state");

async function show() {
  const { port, token } = await browser.storage.local.get(["port", "token"]);
  state.textContent = port && token ? `Paired with Voice OS on port ${port}.` : "Not paired.";
}

document.getElementById("save").addEventListener("click", async () => {
  const parts = document.getElementById("pairing").value.trim().split(/\s+/);
  const port = Number(parts[0]);
  const token = parts[1] || "";
  if (!Number.isInteger(port) || port < 1024 || port > 65535 || !/^[0-9a-f]{32,}$/.test(token)) {
    state.textContent = "That is not a pairing line: a port, a space, and the token.";
    return;
  }
  await browser.storage.local.set({ port, token });
  document.getElementById("pairing").value = "";
  show();
});

document.getElementById("forget").addEventListener("click", async () => {
  await browser.storage.local.remove(["port", "token"]);
  show();
});

show();
