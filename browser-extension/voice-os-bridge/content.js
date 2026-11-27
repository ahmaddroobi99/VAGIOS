// Voice OS Bridge, page side: on request, lists the visible controls of this page, or its readable text. A control
// counts as visible when some of it is in the view, the page shows it and nothing covers its centre; its box is the
// part in the view.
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

// The part of a box inside the view, or null when none of it is: Voice OS clicks the centre of what is reported, so
// a box cut by the view's edge is reported as its visible part, never as a centre outside the page.
function clipped(rect) {
  const left = Math.max(rect.left, 0), top = Math.max(rect.top, 0);
  const right = Math.min(rect.left + rect.width, window.innerWidth);
  const bottom = Math.min(rect.top + rect.height, window.innerHeight);
  if (right <= left || bottom <= top) return null;
  return {x: left, y: top, width: right - left, height: bottom - top};
}

// Shown by the page itself: Firefox's checkVisibility sees a parent's display, visibility and opacity (both option
// spellings: Firefox 106-121 know only checkOpacity and checkVisibilityCSS); without it, the element's own style
// and its ancestors' display.
function rendered(el, opacity) {
  if (typeof el.checkVisibility === "function") {
    return el.checkVisibility({visibilityProperty: true, opacityProperty: opacity,
                               checkVisibilityCSS: true, checkOpacity: opacity});
  }
  const style = window.getComputedStyle(el);
  if (style.visibility === "hidden" || style.display === "none" || (opacity && style.opacity === "0")) return false;
  for (let up = el.parentElement; up; up = up.parentElement) {
    if (window.getComputedStyle(up).display === "none") return false;
  }
  return true;
}

// What a click at the box's centre would reach is the element or a part of it (its icon, its text), not an overlay
// on top of it: a cookie banner, a modal's backdrop. Only what is drawn on top counts, so it is checked last.
function onTop(el, box) {
  if (typeof document.elementFromPoint !== "function") return false;
  const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
  return Boolean(hit) && (hit === el || (typeof el.contains === "function" && el.contains(hit)));
}

function visible(el, rect) {
  if (rect.width <= 0 || rect.height <= 0) return null;
  const box = clipped(rect);
  if (!box) return null;
  if (el.closest('[aria-hidden="true"], [hidden], [inert]')) return null;
  if (!rendered(el, true)) return null;
  return onTop(el, box) ? box : null;
}

// The character limit the page sets on a text field (maxlength on an input or a textarea), so a drafted answer can be
// made to fit it; 0 when it sets none or not a plain count. Never what is in the field.
function limitOf(el, role) {
  const tag = el.tagName.toLowerCase();
  if ((tag !== "input" && tag !== "textarea") || (role !== "textbox" && role !== "searchbox")) return 0;
  const raw = (el.getAttribute("maxlength") || "").trim();
  const limit = /^[0-9]{1,7}$/.test(raw) ? Number(raw) : 0;
  return limit >= 1 && limit <= 1000000 ? limit : 0;
}

function snapshot() {
  const elements = [];
  for (const el of document.querySelectorAll(SELECTOR)) {
    if (elements.length >= MAX_ELEMENTS) break;
    const role = roleOf(el);
    if (!role) continue;
    const box = visible(el, el.getBoundingClientRect());
    if (!box) continue;
    const name = nameOf(el, role).slice(0, 200);
    const item = {
      role,
      name,
      x: box.x, y: box.y, width: box.width, height: box.height,
      disabled: Boolean(el.disabled) || el.getAttribute("aria-disabled") === "true",
    };
    const where = hrefOf(el);
    if (where) item.href = where;
    const shown = shownOf(el, role, name);
    if (shown) item.text = shown;
    const around = contextOf(el);
    if (around) item.context = around;
    const limit = limitOf(el, role);
    if (limit) item.limit = limit;
    if (document.activeElement === el) item.focused = true;
    elements.push(item);
  }
  return {
    url: location.href.slice(0, 2000),
    title: document.title.slice(0, 2000),
    screen_x: window.mozInnerScreenX,
    screen_y: window.mozInnerScreenY,
    ratio: window.devicePixelRatio || 1,
    view_width: window.innerWidth,
    view_height: window.innerHeight,
    elements,
  };
}

// The page's readable text, for "read this page" and "scroll to the installation section": its headings (with
// where each is now, and whether it is in view) and the text of the main part of the page, in reading order: its
// paragraphs, lists, tables and divs that hold only words.
// Never form fields, never hidden text, never navigation, menus or footers. Voice OS treats all of it as data.
const MAX_HEADINGS = 200;
const MAX_TEXT = 40000;
const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, pre, blockquote, dt, dd, figcaption, td, th";
const SKIP = 'nav, footer, aside, form, menu, dialog, script, style, noscript, template, textarea, select, ' +
  'input, button, [contenteditable=""], [contenteditable="true"], [aria-hidden="true"], [hidden], [inert], ' +
  '[role="navigation"], [role="banner"], [role="contentinfo"], [role="search"], [role="dialog"]';

function shown(el) {
  return rendered(el, false);
}

// A div that holds words but no block of its own (pages laid out in plain divs): read as a block.
function textDiv(el) {
  return el.tagName.toLowerCase() === "div" && el.querySelectorAll(BLOCKS + ", div").length === 0;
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
  for (const el of root.querySelectorAll(BLOCKS + ", div")) {
    if (size >= MAX_TEXT) break;
    if (el.tagName.toLowerCase() === "div" && !textDiv(el)) continue;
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
  return page;
}

browser.runtime.onMessage.addListener((message) => {
  if (!message || window.top !== window) return undefined;
  if (message.kind === "snapshot") return Promise.resolve(snapshot());
  if (message.kind === "text") return Promise.resolve(textReport());
  return undefined;
});
