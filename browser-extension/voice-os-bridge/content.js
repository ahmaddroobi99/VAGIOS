// Voice OS Bridge, page side: on request, lists the visible controls of this page, or its readable text.
// Reported per control: role, accessible name and box; the words it shows when the page named it otherwise, where a
// link leads and the dialog or form it is in. Never field values (an editor or select is named only by its label,
// placeholder or title), never password fields.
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

// Fields someone types in or picks from; text inside one of them is never sent.
const EDITORS = 'textarea, select, input, [contenteditable], [role="textbox"], [role="searchbox"], [role="combobox"]';

// The text of an aria-labelledby target, unless it is an editor, holds one or sits in one (its text would be what
// was typed), or is the editor being named.
function referenced(ref, el, own) {
  if (!ref) return "";
  if (own && (ref === el || (typeof ref.contains === "function" && ref.contains(el)) ||
              (typeof el.contains === "function" && el.contains(ref)))) return "";
  if (typeof ref.querySelector === "function" && ref.querySelector(EDITORS)) return "";
  if (typeof ref.closest === "function" && ref !== el && ref.closest(EDITORS)) return "";
  return textOf(ref);
}

// The page's own name for an element: aria-labelledby, then aria-label. ``own`` when el is an editor.
function labelOf(el, own) {
  const ids = (el.getAttribute("aria-labelledby") || "").trim();
  if (ids) {
    const joined = ids.split(/\s+/).map((id) => referenced(document.getElementById(id), el, own)).join(" ").trim();
    if (joined) return joined;
  }
  return (el.getAttribute("aria-label") || "").trim();
}

// A <label>'s words without those of the field inside it (a textarea's text, a select's options).
function labelText(label, el) {
  const whole = textOf(label);
  const inner = typeof label.contains === "function" && label.contains(el) ? textOf(el) : "";
  return (inner ? whole.replace(inner, " ") : whole).replace(/\s+/g, " ").trim();
}

// A field someone types in or picks from: its text is what they wrote or the choices, never a name.
function editor(el, role) {
  const tag = el.tagName.toLowerCase();
  const editable = el.getAttribute("contenteditable");
  return tag === "textarea" || tag === "select" || role === "textbox" || role === "searchbox" ||
    role === "combobox" || el.isContentEditable === true || (editable !== null && editable.toLowerCase() !== "false");
}

function nameOf(el, role) {
  const named = labelOf(el, editor(el, role));
  if (named) return named;
  if (el.labels && el.labels.length) return labelText(el.labels[0], el);
  const tag = el.tagName.toLowerCase();
  if (editor(el, role)) return (el.getAttribute("placeholder") || el.getAttribute("title") || "").trim();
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

// What a control shows when the page named it otherwise ("Place order" on a button labelled "Learn more"), so Voice
// OS can judge the control by its words as well as its name: its text, an image's alt text, an image button's alt
// and a title. Never an editor's or a select's text. A long text keeps its first 200 characters and then each other
// word once, up to 200 more, so a word near its end still counts.
function shownOf(el, role, name) {
  if (editor(el, role)) return "";
  const parts = [];
  const tag = el.tagName.toLowerCase();
  if (tag === "input") {
    const type = (el.getAttribute("type") || "text").toLowerCase();
    if (["button", "submit", "reset"].includes(type)) parts.push((el.value || "").trim());
    if (type === "image") parts.push((el.getAttribute("alt") || "").trim());
  } else {
    parts.push(textOf(el));
    const image = el.querySelector("img[alt]");
    if (image) parts.push((image.getAttribute("alt") || "").trim());
  }
  parts.push((el.getAttribute("title") || "").trim());
  const seen = new Set([name.toLowerCase()]);
  const kept = [];
  for (const part of parts) {
    if (part && !seen.has(part.toLowerCase())) {
      seen.add(part.toLowerCase());
      kept.push(part);
    }
  }
  const shown = kept.join(" ");
  if (shown.length <= 200) return shown;
  const words = [];
  const known = new Set(shown.slice(0, 200).toLowerCase().split(/\s+/));
  for (const word of shown.slice(200).split(/\s+/)) {
    if (word && !known.has(word.toLowerCase())) {
      known.add(word.toLowerCase());
      words.push(word);
    }
  }
  return (shown.slice(0, 200) + " " + words.join(" ").slice(0, 200)).trim();
}

// The name of a dialog or form a control sits in, and the path a form sends to (no host, query or fragment):
// "Delete this account?", "/account/delete". Never the fields' contents.
function regionOf(box) {
  return labelOf(box) || textOf(box.querySelector("h1, h2, h3, h4, h5, h6, legend"));
}

function actionOf(form, el) {
  const raw = (el.getAttribute("formaction") || (form ? form.getAttribute("action") : "") || "").trim();
  if (!raw) return "";
  try {
    const url = new URL(raw, location.href);
    return url.protocol === "https:" || url.protocol === "http:" ? url.pathname.slice(0, 200) : "";
  } catch (error) {
    return "";
  }
}

function contextOf(el) {
  const parts = [];
  const box = el.closest('dialog, [role="dialog"], [role="alertdialog"]');
  if (box) parts.push(regionOf(box));
  // The form it submits: its form owner (form="..." names one anywhere on the page), else the enclosing form; and
  // its own formaction even without one.
  const form = el.form || el.closest("form");
  if (form) parts.push(regionOf(form));
  parts.push(actionOf(form, el));
  return parts.filter(Boolean).join(" ").replace(/\s+/g, " ").trim().slice(0, 400);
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
    const name = nameOf(el, role).slice(0, 200);
    const item = {
      role,
      name,
      x: rect.left, y: rect.top, width: rect.width, height: rect.height,
      disabled: Boolean(el.disabled) || el.getAttribute("aria-disabled") === "true",
    };
    const where = hrefOf(el);
    if (where) item.href = where;
    const shown = shownOf(el, role, name);
    if (shown) item.text = shown;
    const around = contextOf(el);
    if (around) item.context = around;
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

// The page's readable text, for "read this page" and "scroll to the installation section": its headings (with
// where each is now, and whether it is in view) and the text of the main part of the page, in reading order.
// Never form fields, never hidden text, never navigation, menus or footers. Voice OS treats all of it as data.
const MAX_HEADINGS = 200;
const MAX_TEXT = 40000;
const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, pre, blockquote, dt, dd, figcaption, td, th";
const SKIP = 'nav, footer, aside, form, menu, dialog, script, style, noscript, template, textarea, select, ' +
  'input, button, [contenteditable=""], [contenteditable="true"], [aria-hidden="true"], [hidden], [inert], ' +
  '[role="navigation"], [role="banner"], [role="contentinfo"], [role="search"], [role="dialog"]';

function shown(el) {
  const style = window.getComputedStyle(el);
  return style.visibility !== "hidden" && style.display !== "none";
}

function textReport() {
  const page = snapshot();
  const root = document.querySelector("article, main, [role='main']") || document.body;
  const headings = [];
  for (const el of document.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    if (headings.length >= MAX_HEADINGS) break;
    if (el.closest(SKIP) || !shown(el)) continue;
    const name = textOf(el).slice(0, 200);
    if (!name) continue;
    const rect = el.getBoundingClientRect();
    headings.push({
      level: Number(el.tagName.slice(1)), name, y: rect.top,
      visible: rect.bottom > 0 && rect.top < window.innerHeight,
    });
  }
  const parts = [];
  let size = 0;
  for (const el of root.querySelectorAll(BLOCKS)) {
    if (size >= MAX_TEXT) break;
    if (el.closest(SKIP) || !shown(el)) continue;
    // A block inside another block is read with its parent.
    if (el.parentElement && el.parentElement.closest(BLOCKS) && root.contains(el.parentElement.closest(BLOCKS))) continue;
    const words = textOf(el);
    if (!words) continue;
    parts.push(words);
    size += words.length + 2;
  }
  page.headings = headings;
  page.text = parts.join("\n\n").slice(0, MAX_TEXT);
  page.view_height = window.innerHeight;
  return page;
}

browser.runtime.onMessage.addListener((message) => {
  if (!message || window.top !== window) return undefined;
  if (message.kind === "snapshot") return Promise.resolve(snapshot());
  if (message.kind === "text") return Promise.resolve(textReport());
  return undefined;
});
