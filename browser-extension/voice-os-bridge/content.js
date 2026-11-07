// Voice OS Bridge, page side: on request, lists the visible controls of this page.
// Reported per control: role, accessible name and box. Never field values, never password fields.
"use strict";

const SELECTOR = 'a[href], button, input, select, textarea, summary, [role], [tabindex]:not([tabindex="-1"])';
const ROLES = new Set(["button", "link", "textbox", "searchbox", "checkbox", "radio", "combobox", "menuitem",
                       "tab", "option", "switch"]);
const MAX_ELEMENTS = 400;

function roleOf(el) {
  const explicit = (el.getAttribute("role") || "").trim().split(/\s+/)[0];
  if (explicit) return ROLES.has(explicit) ? explicit : "";
  const tag = el.tagName.toLowerCase();
  if (tag === "a") return "link";
  if (tag === "button" || tag === "summary") return "button";
  if (tag === "select") return "combobox";
  if (tag === "textarea") return "textbox";
  if (tag === "input") {
    const type = (el.getAttribute("type") || "text").toLowerCase();
    if (["button", "submit", "reset", "image"].includes(type)) return "button";
    if (type === "checkbox") return "checkbox";
    if (type === "radio") return "radio";
    if (type === "search") return "searchbox";
    if (["hidden", "password", "file"].includes(type)) return "";
    return "textbox";
  }
  return "";
}

function textOf(node) {
  return (node && node.textContent ? node.textContent : "").replace(/\s+/g, " ").trim();
}

function nameOf(el) {
  const ids = (el.getAttribute("aria-labelledby") || "").trim();
  if (ids) {
    const joined = ids.split(/\s+/).map((id) => textOf(document.getElementById(id))).join(" ").trim();
    if (joined) return joined;
  }
  const aria = (el.getAttribute("aria-label") || "").trim();
  if (aria) return aria;
  if (el.labels && el.labels.length) return textOf(el.labels[0]);
  const tag = el.tagName.toLowerCase();
  if (tag === "input") {
    const type = (el.getAttribute("type") || "text").toLowerCase();
    if (["button", "submit", "reset"].includes(type)) return (el.value || type).trim();
    if (type === "image") return (el.getAttribute("alt") || "").trim();
    return (el.getAttribute("placeholder") || el.getAttribute("title") || "").trim();
  }
  const own = textOf(el);
  if (own) return own;
  const image = el.querySelector("img[alt]");
  if (image) return (image.getAttribute("alt") || "").trim();
  return (el.getAttribute("title") || "").trim();
}

// Where a link leads, so Voice OS can check the page that opens: scheme, host and path only. The query and the
// fragment are never sent, so tokens or ids in them stay on the page.
function hrefOf(el) {
  if (el.tagName.toLowerCase() !== "a" || !el.href) return "";
  try {
    const url = new URL(el.href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return "";
    return (url.origin + url.pathname).slice(0, 2000);
  } catch (error) {
    return "";
  }
}

function visible(el, rect) {
  if (rect.width <= 0 || rect.height <= 0) return false;
  if (rect.bottom < 0 || rect.right < 0 || rect.top > window.innerHeight || rect.left > window.innerWidth) return false;
  if (el.closest('[aria-hidden="true"], [hidden], [inert]')) return false;
  const style = window.getComputedStyle(el);
  return style.visibility !== "hidden" && style.display !== "none" && style.opacity !== "0";
}

function snapshot() {
  const elements = [];
  for (const el of document.querySelectorAll(SELECTOR)) {
    if (elements.length >= MAX_ELEMENTS) break;
    const role = roleOf(el);
    if (!role) continue;
    const rect = el.getBoundingClientRect();
    if (!visible(el, rect)) continue;
    const item = {
      role,
      name: nameOf(el).slice(0, 200),
      x: rect.left, y: rect.top, width: rect.width, height: rect.height,
      disabled: Boolean(el.disabled) || el.getAttribute("aria-disabled") === "true",
    };
    const where = hrefOf(el);
    if (where) item.href = where;
    elements.push(item);
  }
  return {
    url: location.href.slice(0, 2000),
    title: document.title.slice(0, 2000),
    screen_x: window.mozInnerScreenX,
    screen_y: window.mozInnerScreenY,
    ratio: window.devicePixelRatio || 1,
    elements,
  };
}

browser.runtime.onMessage.addListener((message) => {
  if (message && message.kind === "snapshot" && window.top === window) {
    return Promise.resolve(snapshot());
  }
  return undefined;
});
