"""The Bridge add-on's page script (browser-extension/voice-os-bridge/content.js), run for real under node.

A small stand-in DOM gives the script its elements; what it would send to Voice OS is checked. What a person typed
in an editor (a textarea, a textbox, a contenteditable region) and a select's options never become a control's name
(bridge/editor-text-sent-as-control-name; the manifest says the add-on never sends what is in form fields). A control
also reports its visible text when the page named it otherwise, and the dialog or form it sits in, so a page cannot
make "click learn more" press a "Place order" button (s1-click-target-from-page-controlled-name). Skipped when node
is not installed; nothing is installed for it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from typing import Any

CONTENT = Path(__file__).resolve().parents[1] / "browser-extension" / "voice-os-bridge" / "content.js"

# The stand-in DOM: elements from JSON (argv[2]); an element names its "dialog" or "form" container by index into
# "containers", and a container its heading. Only what content.js reads is modelled.
HARNESS = r"""
const fs = require("fs");
const spec = JSON.parse(process.argv[2]);
let listener;
function node(item, index) {
  const attrs = item.attrs || {};
  // Each element on its own row (or at item.rect), so the point at a box's centre names one element.
  const rect = item.rect || {left: 0, top: 30 * index, width: 100, height: 20};
  const el = {
    tagName: item.tag.toUpperCase(), textContent: item.text || "", value: item.value || "", disabled: false,
    labels: null, href: attrs.href || "", isContentEditable: Boolean(item.editable),
    getAttribute(name) { return name in attrs ? attrs[name] : null; },
    hasAttribute(name) { return name in attrs; },
    getBoundingClientRect() { return {...rect, right: rect.left + rect.width, bottom: rect.top + rect.height}; },
    querySelector(selector) {
      if (item.heading && /h1|legend/.test(selector)) return {textContent: item.heading};
      if (item.image && selector.startsWith("img")) return {getAttribute: () => item.image};
      if (item.inside && selector.includes("textarea")) return {};
      return null;
    },
    contains(other) {
      return other === el || (item.inner || []).includes(other.__id) ||
        (item.covered === "child" && other.__id === `child:${index}`);
    },
    closest(selector) {
      if (selector.includes("aria-hidden")) return null;
      if (selector.includes("dialog") && item.dialog !== undefined) return containers[item.dialog];
      if (selector.trim() === "form" && item.form !== undefined) return containers[item.form];
      return null;
    },
    __id: item.id,
  };
  // Firefox's checkVisibility, when the element models it ("seen": false for a parent with opacity 0).
  if (item.seen !== undefined) el.checkVisibility = () => item.seen;
  // Firefox 106-121 (ESR 115): checkVisibility knows only checkOpacity and checkVisibilityCSS.
  if (item.old !== undefined) {
    el.checkVisibility = (options) => !((options.checkOpacity && item.old.opacity) ||
                                        (options.checkVisibilityCSS && item.old.hidden));
  }
  return el;
}
const containers = (spec.containers || []).map((item) => node(item, -100));
const els = spec.elements.map(node);
// The form owner, as the DOM gives it: the form named by form="..." or, without it, the enclosing form.
spec.elements.forEach((item, index) => { els[index].form = item.owner !== undefined ? containers[item.owner] : null; });
// aria-labelledby targets: plain text, the element itself ({"self": i}), or text holding an editor ({"editor": ...}).
function target(id) {
  const ref = (spec.ids || {})[id];
  if (ref === undefined) return null;
  if (typeof ref === "string") return {textContent: ref, contains: () => false, querySelector: () => null,
    closest: () => null};
  if (ref.self !== undefined) return els[ref.self];
  return {textContent: ref.editor, contains: () => false, querySelector: (selector) => selector.includes("textarea") ?
    {} : null, closest: () => null};
}
spec.elements.forEach((item, index) => {
  if (item.label !== undefined) els[index].labels = [{textContent: item.label, contains: (other) => other === els[index]}];
});
global.window = {innerHeight: 800, innerWidth: 800, top: null,
  getComputedStyle: () => ({visibility: "visible", display: "block", opacity: "1"})};
window.top = window;
// What is drawn at a point: the element whose box holds it, or what covers it ("covered": an overlay; "child": one
// of the element's own children, such as its icon).
const overlay = {__id: "overlay"};
function elementFromPoint(x, y) {
  const index = els.findIndex((el) => {
    const r = el.getBoundingClientRect();
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  });
  if (index < 0) return null;
  const covered = spec.elements[index].covered;
  if (covered === "child") return {__id: `child:${index}`};
  return covered ? overlay : els[index];
}
// The focused element, when the spec names one by index ("focused").
global.document = {title: "t", querySelectorAll: () => els, getElementById: target, elementFromPoint,
  activeElement: spec.focused === undefined ? null : els[spec.focused]};
global.location = {href: "https://shop.test/basket"};
global.browser = {runtime: {onMessage: {addListener: (f) => { listener = f; }}}};
eval(fs.readFileSync(process.argv[1], "utf8"));
listener({kind: "snapshot"}).then((s) => console.log(JSON.stringify(s)));
"""


def _page(spec: dict[str, Any]) -> dict[str, Any]:
    """What content.js sends for these elements: its whole snapshot."""
    out = subprocess.run(["node", "-e", HARNESS, str(CONTENT), json.dumps(spec)], capture_output=True, text=True,
                         check=True, timeout=30).stdout
    found: dict[str, Any] = json.loads(out)
    return found


def _report(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """What content.js sends for these elements: its snapshot's controls."""
    found: list[dict[str, Any]] = _page(spec)["elements"]
    return found


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class EditorTextTests(unittest.TestCase):
    def test_typed_text_in_an_unlabeled_editor_is_never_sent_as_its_name(self):
        sent = _report({"elements": [
            {"tag": "div", "attrs": {"role": "textbox", "contenteditable": "true"}, "editable": True,
             "text": "my bank pin is 4921 and my secret note"},
            {"tag": "textarea", "text": "prefilled private draft text"},
            {"tag": "div", "attrs": {"contenteditable": ""}, "editable": True, "text": "a private draft"},
            {"tag": "select", "text": "Visa ending 4242 Mastercard ending 1881"},
        ]})
        self.assertEqual([item["role"] for item in sent], ["textbox", "textbox", "combobox"])
        self.assertEqual([item["name"] for item in sent], ["", "", ""], sent)
        self.assertNotIn("4921", json.dumps(sent))
        self.assertNotIn("draft", json.dumps(sent))
        self.assertNotIn("4242", json.dumps(sent))

    def test_an_editor_is_named_by_its_label_placeholder_or_title_only(self):
        sent = _report({"ids": {"n": "Message"}, "elements": [
            {"tag": "textarea", "attrs": {"aria-labelledby": "n"}, "text": "secret words"},
            {"tag": "div", "attrs": {"role": "textbox", "aria-label": "Comment"}, "text": "secret words"},
            {"tag": "textarea", "attrs": {"placeholder": "Write a reply"}, "text": "secret words"},
            {"tag": "select", "attrs": {"title": "Card"}, "text": "Visa ending 4242"},
            {"tag": "textarea", "label": "Notes secret words", "text": "secret words"},
        ]})
        self.assertEqual([item["name"] for item in sent], ["Message", "Comment", "Write a reply", "Card", "Notes"])
        self.assertNotIn("secret", json.dumps(sent))
        self.assertNotIn("4242", json.dumps(sent))

    def test_labelledby_never_names_an_editor_by_its_own_or_another_editors_text(self):
        # Review: aria-labelledby pointing at the editor itself, or at an element holding an editor.
        sent = _report({"ids": {"me": {"self": 0}, "box": {"editor": "my pin is 4921"}, "ok": "Notes"},
                        "elements": [
            {"tag": "textarea", "attrs": {"aria-labelledby": "me"}, "text": "my pin is 4921"},
            {"tag": "div", "attrs": {"role": "textbox", "aria-labelledby": "box", "contenteditable": "true"},
             "editable": True, "text": "my pin is 4921"},
            {"tag": "button", "attrs": {"aria-labelledby": "box"}, "text": "Save"},
            {"tag": "textarea", "attrs": {"aria-labelledby": "ok"}, "text": "my pin is 4921"},
        ]})
        self.assertEqual([item["name"] for item in sent], ["", "", "Save", "Notes"])
        self.assertNotIn("4921", json.dumps(sent))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ControlEvidenceTests(unittest.TestCase):
    def test_a_button_named_otherwise_by_the_page_reports_its_visible_text(self):
        sent = _report({"elements": [
            {"tag": "button", "attrs": {"aria-label": "Learn more"}, "text": "Place order"},
            {"tag": "button", "text": "Save"},
            {"tag": "input", "attrs": {"type": "submit", "aria-label": "Learn more"}, "value": "Pay now"},
        ]})
        self.assertEqual([(item["name"], item.get("text", "")) for item in sent],
                         [("Learn more", "Place order"), ("Save", ""), ("Learn more", "Pay now")])

    def test_a_control_reports_its_dialog_and_the_path_its_form_sends_to(self):
        sent = _report({
            "containers": [
                {"tag": "div", "attrs": {"role": "dialog"}, "heading": "Delete this account?"},
                {"tag": "form", "attrs": {"action": "/account/delete?token=abc#x"}},
            ],
            "elements": [
                {"tag": "a", "attrs": {"href": "https://x.test/next"}, "text": "Continue", "dialog": 0},
                {"tag": "button", "text": "Continue", "form": 1},
            ],
        })
        self.assertEqual(sent[0]["context"], "Delete this account?")
        self.assertEqual(sent[1]["context"], "/account/delete")
        self.assertNotIn("token", json.dumps(sent))

    def test_a_button_owned_by_a_form_elsewhere_reports_where_that_form_sends(self):
        # Review: <button form="pay" aria-label="Close"> outside <form id="pay" action="/checkout">, and a button
        # whose own formaction says where it sends.
        sent = _report({
            "containers": [{"tag": "form", "attrs": {"id": "pay", "action": "/checkout"}}],
            "elements": [
                {"tag": "button", "attrs": {"aria-label": "Close", "form": "pay"}, "text": "Dismiss", "owner": 0},
                {"tag": "button", "attrs": {"aria-label": "Close", "formaction": "/order/confirm"}, "text": "Close"},
            ],
        })
        self.assertEqual(sent[0]["context"], "/checkout")
        self.assertEqual(sent[1]["context"], "/order/confirm")

    def test_words_past_the_cut_alt_text_and_titles_are_reported_as_shown(self):
        # Review: a long text's tail, an image's alt, an image input's alt and a title.
        sent = _report({"elements": [
            {"tag": "button", "attrs": {"aria-label": "Close"}, "text": "x " * 110 + "Place order"},
            {"tag": "button", "attrs": {"aria-label": "Close"}, "image": "Delete account"},
            {"tag": "input", "attrs": {"type": "image", "alt": "Buy now", "aria-label": "Close"}},
            {"tag": "a", "attrs": {"href": "https://x.test/a", "aria-label": "Close", "title": "Remove item"}},
        ]})
        shown = [item.get("text", "") for item in sent]
        self.assertIn("Place order", shown[0])
        self.assertLessEqual(len(shown[0]), 420)
        self.assertEqual(shown[1:], ["Delete account", "Buy now", "Remove item"])



@unittest.skipUnless(shutil.which("node"), "node is not installed")
class CoveredAndClippedTests(unittest.TestCase):
    """bridge/covered-controls-reported and bridge/centre-outside-viewport: what the add-on reports is what a click at
    its place would reach. Voice OS clicks the box's centre on the screen, so a control an overlay covers, or one
    whose box runs past the view, must not be reported as it is."""

    def test_a_control_under_an_overlay_is_not_reported(self):
        # A cookie banner or a modal's backdrop sits on top of the button: a click there lands on the overlay.
        sent = _report({"elements": [
            {"tag": "button", "text": "Delete account", "covered": True},
            {"tag": "button", "text": "Save"},
            {"tag": "a", "attrs": {"href": "https://x.test/icon"}, "text": "Settings", "covered": "child"},
        ]})
        self.assertEqual([item["name"] for item in sent], ["Save", "Settings"])

    def test_a_control_hidden_by_a_parent_is_not_reported(self):
        # checkVisibility sees an ancestor's opacity 0 or visibility, which the element's own style does not show.
        sent = _report({"elements": [{"tag": "button", "text": "Pay now", "seen": False},
                                     {"tag": "button", "text": "Save", "seen": True}]})
        self.assertEqual([item["name"] for item in sent], ["Save"])

    def test_an_older_firefox_checks_opacity_and_visibility_too(self):
        # Review: Firefox 115-121 ignore opacityProperty/visibilityProperty; the old spellings are passed as well.
        sent = _report({"elements": [{"tag": "button", "text": "Pay now", "old": {"opacity": True}},
                                     {"tag": "button", "text": "Delete", "old": {"hidden": True}},
                                     {"tag": "button", "text": "Save", "old": {}}]})
        self.assertEqual([item["name"] for item in sent], ["Save"])

    def test_a_box_cut_by_the_view_edge_is_reported_clipped_with_the_view_size(self):
        page = _page({"elements": [
            {"tag": "button", "text": "Cut at the bottom", "rect": {"left": 700, "top": 790, "width": 200,
                                                                    "height": 30}},
            {"tag": "button", "text": "Below the view", "rect": {"left": 0, "top": 820, "width": 100, "height": 20}},
            {"tag": "button", "text": "Cut at the top", "rect": {"left": -50, "top": -10, "width": 100, "height": 30}},
        ]})
        self.assertEqual((page["view_width"], page["view_height"]), (800, 800))
        boxes = {item["name"]: (item["x"], item["y"], item["width"], item["height"]) for item in page["elements"]}
        self.assertEqual(boxes, {"Cut at the bottom": (700, 790, 100, 10), "Cut at the top": (0, 0, 50, 20)})


# textReport() on a small tree: getComputedStyle is per element, as in a browser (a child of a display:none parent
# keeps its own display), and there is no checkVisibility, so hidden ancestors must be found by walking up.
TEXT_HARNESS = r"""
const fs = require("fs");
class El {
  constructor(tag, style, kids, text) {
    this.tagName = tag.toUpperCase();
    this.style = Object.assign({visibility: "visible", display: "block"}, style || {});
    this.kids = kids || []; this.own = text || ""; this.parentElement = null;
    this.kids.forEach((kid) => { kid.parentElement = this; });
  }
  get textContent() { return [this.own, ...this.kids.map((kid) => kid.textContent)].join(" "); }
  getAttribute() { return null; }
  getBoundingClientRect() { return {top: 0, bottom: 10, left: 0, right: 10, width: 10, height: 10}; }
  all() { return this.kids.flatMap((kid) => [kid, ...kid.all()]); }
  matches(selector) { return selector.split(",").map((part) => part.trim()).includes(this.tagName.toLowerCase()); }
  closest(selector) { for (let e = this; e; e = e.parentElement) if (e.matches(selector)) return e; return null; }
  contains(other) { for (let e = other; e; e = e.parentElement) if (e === this) return true; return false; }
  querySelectorAll(selector) { return this.all().filter((e) => e.matches(selector)); }
}
const body = new El("body", {}, [
  new El("p", {}, [], "Visible paragraph."),
  new El("div", {display: "none"}, [new El("p", {}, [], "SECRET hidden accordion text")]),
  new El("div", {visibility: "hidden"}, [], "SECRET folded panel"),
  new El("div", {}, [], "Text only in a plain div layout."),
  new El("div", {}, [new El("p", {}, [], "A paragraph in a wrapper.")]),
  new El("ul", {}, [new El("li", {}, [new El("div", {}, [], "An item's words in a div.")])]),
]);
global.document = {body, title: "t", querySelector: () => null, querySelectorAll: (s) => body.querySelectorAll(s),
  getElementById: () => null, elementFromPoint: () => null};
global.location = {href: "https://x.test/"};
global.window = {getComputedStyle: (e) => e.style, innerHeight: 800, innerWidth: 800, devicePixelRatio: 1, top: null};
window.top = window;
let listener;
global.browser = {runtime: {onMessage: {addListener: (f) => { listener = f; }}}};
eval(fs.readFileSync(process.argv[1], "utf8"));
listener({kind: "text"}).then((page) => console.log(JSON.stringify(page.text)));
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TextReportTests(unittest.TestCase):
    """bridge/text-report-hidden-and-missed-text: "read this page" reads what a person sees, and text a page lays out
    in plain divs too."""

    def test_hidden_text_is_not_read_and_div_text_is_not_missed(self):
        out = subprocess.run(["node", "-e", TEXT_HARNESS, str(CONTENT)], capture_output=True, text=True, check=True,
                             timeout=30).stdout
        text: str = json.loads(out)
        self.assertNotIn("SECRET", text)
        self.assertEqual(text.split("\n\n"), ["Visible paragraph.", "Text only in a plain div layout.",
                                              "A paragraph in a wrapper.", "An item's words in a div."])


BACKGROUND = CONTENT.parent / "background.js"
MANIFEST = CONTENT.parent / "manifest.json"

# background.js under node with a stand-in ``browser`` and a program on the paired port (argv[2] says which). The
# program is Voice OS unless ``listener`` names another: it answers the add-on's challenge as that kind would, hands
# out ``jobs`` at the poll and takes the result. What the add-on asked for, in order, what it kept in its storage and
# what it logged are printed as one JSON object when the work runs out, when the add-on has waited ``sleeps`` times,
# or after ``unit`` (JavaScript to run beside the add-on's own functions) gave its value.
BACKGROUND_HARNESS = r"""
const fs = require("fs"), vm = require("vm"), nodeCrypto = require("crypto");
const spec = JSON.parse(process.argv[2]);
const tab = {id: 5, windowId: 1, index: 0, status: "complete", ...spec.tab};
const page = {url: tab.url, title: tab.title, screen_x: 0, screen_y: 0, ratio: 1, elements: [], ...spec.page};
const TOKEN = spec.token || "t".repeat(48), PORT = spec.port || 47863, kind = spec.listener || "voice-os";
const mac = (token, nonce, port) =>
  nodeCrypto.createHmac("sha256", token).update(`${nonce}|voice-os-bridge/v1/server-proof|${port}`).digest("hex");
const report = {requests: [], proofs: [], writes: [], logs: [], sleeps: 0};
const store = spec.unit === undefined ? {port: PORT, token: TOKEN, ...spec.stored} : {};
const jobs = [...(spec.jobs || [{id: "j1", kind: "snapshot"}])];
let updated, challenges = 0;
function finish(why) {
  report.ended = why;
  process.stdout.write(JSON.stringify(report) + "\n", () => process.exit(0));
  return new Promise(() => {});
}
// What the program on the port answers to "prove that you hold the token", by its kind.
function proved(nonce) {
  challenges += 1;
  const right = mac(TOKEN, nonce, PORT), other = mac("x".repeat(48), nonce, PORT);
  const flipped = (text, at) => text.slice(0, at) + (text[at] === "0" ? "1" : "0") + text.slice(at + 1);
  const answers = {
    "voice-os": {proof: right},
    "turns": {proof: challenges === 1 ? right : other},      // Voice OS at first, then another program on the port
    "other-token": {proof: other},
    "other-port": {proof: mac(TOKEN, nonce, PORT + 1)},      // the real Voice OS's answer, passed on from elsewhere
    "replays": {proof: mac(TOKEN, "0".repeat(64), PORT)},    // an answer recorded earlier, for another nonce
    "first-digit": {proof: flipped(right, 0)}, "last-digit": {proof: flipped(right, 63)},
    "upper": {proof: right.toUpperCase()}, "short": {proof: right.slice(0, -1)}, "long": {proof: right + "0"},
    "number": {proof: 5}, "no-proof": {}, "null": null,
  };
  if (kind === "old") return {status: 403};                  // a Voice OS from before the check: no token, no answer
  if (kind === "missing") return {status: 404};
  if (kind === "not-json") return {status: 200, json: async () => { throw new SyntaxError("not JSON"); }};
  if (!(kind in answers)) throw new Error(`unknown listener ${kind}`);
  if (answers[kind] && typeof answers[kind].proof === "string") report.proofs.push(answers[kind].proof);
  return {status: 200, json: async () => answers[kind]};
}
const pretend = async (url, opts) => {
  if (kind === "silent") throw new TypeError("NetworkError when attempting to fetch resource.");
  if (url.endsWith("/challenge")) return proved(JSON.parse(opts.body).nonce);
  if (url.endsWith("/poll")) return jobs.length ? {status: 200, json: async () => jobs.shift()} : finish("no more work");
  if (url.endsWith("/result")) return {status: 200, json: async () => ({ok: true})};
  return {status: 404, json: async () => ({})};
};
// "real": the requests go over HTTP to the Voice OS the test started, and the run ends when the page was answered.
const real = async (url, opts) => {
  const reply = await fetch(url, opts);
  if (url.endsWith("/result")) {
    report.result = reply.status;
    return finish("answered");
  }
  return reply;
};
const asked = async (url, opts = {}) => {
  report.requests.push({url, method: opts.method || "GET", auth: (opts.headers || {}).Authorization || "",
    body: opts.body === undefined ? null : opts.body, redirect: opts.redirect || "", cache: opts.cache || ""});
  return (kind === "real" ? real : pretend)(url, opts);
};
// The add-on's five-second waits pass at once and are counted; a unit run never wakes its loop.
const wait = (callback, ms) => {
  if (ms < 1000) return setTimeout(callback, ms);
  if (spec.unit !== undefined) return 0;
  report.sleeps += 1;
  if (report.sleeps >= (spec.sleeps || 1)) return finish("waited");
  return setTimeout(callback, 0);
};
const said = (...words) => { report.logs.push(words.map(String).join(" ")); };
const browser = {
  tabs: {onUpdated: {addListener(f) { updated = f; }}, onRemoved: {addListener() {}},
    query: async () => [tab], sendMessage: async () => page},
  windows: {get: async () => ({left: 0, top: 0})},
  storage: {local: {
    get: async (keys) => Object.fromEntries(keys.filter((key) => key in store).map((key) => [key, store[key]])),
    set: async (values) => { Object.assign(store, values); report.writes.push(values); },
  }},
};
const context = vm.createContext({browser, fetch: asked, setTimeout: wait, URL, Promise, TextEncoder,
  console: {log: said, info: said, warn: said, error: said, debug: said}, crypto: nodeCrypto.webcrypto,
  window: {devicePixelRatio: 1}});
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);
for (const address of spec.visited || []) updated(tab.id, {url: address});
if (spec.unit !== undefined) {
  Promise.resolve(vm.runInContext(spec.unit, context)).then((value) => { report.value = value; finish("unit"); });
}
setTimeout(() => { report.ended = "timeout"; console.log(JSON.stringify(report)); process.exit(1); }, 20000);
"""


def _served(spec: dict[str, Any]) -> dict[str, Any]:
    """What background.js did with the program on its port that ``spec`` describes (BACKGROUND_HARNESS)."""
    out = subprocess.run(["node", "-e", BACKGROUND_HARNESS, str(BACKGROUND), json.dumps(spec)], capture_output=True,
                         text=True, check=True, timeout=60).stdout
    done: dict[str, Any] = json.loads(out)
    return done


def _route(request: dict[str, Any]) -> str:
    return str(request["url"]).rsplit("/", 1)[-1]


def _answered(tab: dict[str, Any], visited: list[str] | None = None, page: dict[str, Any] | None = None) -> Any:
    """What background.js posts to Voice OS for one snapshot request about ``tab``."""
    done = _served({"tab": tab, "visited": visited or [], "page": page or {}})
    posted = [request for request in done["requests"] if _route(request) == "result"]
    return json.loads(posted[0]["body"])["snapshot"]


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BackgroundTests(unittest.TestCase):
    def test_a_private_window_tab_is_never_reported(self):
        # bridge/private-windows-not-excluded: the manifest opts out of private windows, and a tab in one is not
        # answered even if Firefox was told to run the add-on there.
        secret = {"url": "https://bank.example/account?token=SECRET", "title": "My account", "incognito": True}
        self.assertIsNone(_answered(secret))
        self.assertEqual(json.loads(MANIFEST.read_text())["incognito"], "not_allowed")
        ordinary = _answered({"url": "https://example.org/a", "title": "Example", "incognito": False})
        self.assertEqual((ordinary["url"], ordinary["tab"]["id"]), ("https://example.org/a", 5))

    def test_a_local_file_in_the_tabs_history_keeps_the_report(self):
        # bridge/file-url-history-voids-reports: a file: address was sent as "null/home/..." and the whole report
        # was refused.
        from voice_os.bridge import Tab, parse_snapshot

        sent = _answered({"url": "https://example.org/b", "title": "Example"},
                         ["https://example.org/a?token=1", "file:///home/someone/Documents/paper.pdf",
                          "https://example.org/b#top"])
        self.assertEqual(sent["tab"]["history"], ["https://example.org/a", "file:///home/someone/Documents/paper.pdf",
                                                  "https://example.org/b"])
        report = parse_snapshot(sent)
        self.assertNotIsInstance(report, str, report)
        assert not isinstance(report, str)
        self.assertIsInstance(report.tab, Tab)


TAB = {"url": "https://bank.example/statement", "title": "Your statement"}
# What the options page shows after "Paired with Voice OS on port N." (background.js writes it to its storage).
PROVED = "Voice OS proved it has the pairing token, so the add-on answers it."
SILENT = "Nothing answers on that port: Voice OS is not running, or its bridge is off."
UNPROVED = ("The program on that port did not prove it has the pairing token (it answered {status}), so nothing was "
            "sent to it. A Voice OS from before this check cannot prove it: update Voice OS.")
WRONG = ("The program on that port gave a wrong proof of the pairing token, so nothing was sent to it. If Voice OS "
         "made a new pairing line, save it here again; otherwise another program is using the port.")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ChallengeTests(unittest.TestCase):
    """p7-p8 NFR-002.3 (audit finding addon-trusts-any-listener): the add-on's token and the pages it reads go only
    to a program that just proved it holds the pairing token. background.js itself runs, under node."""

    def _steps(self, done: dict[str, Any]) -> list[tuple[str, bool]]:
        return [(_route(request), bool(request["auth"])) for request in done["requests"]]

    def _only_asked(self, done: dict[str, Any]) -> None:
        """Nothing but the question left the add-on: no token, no poll, no page."""
        self.assertEqual({_route(request) for request in done["requests"]}, {"challenge"}, done["requests"])
        sent = json.dumps(done["requests"])
        for kept in ("t" * 48, "Bearer", TAB["url"], TAB["title"], "snapshot"):
            self.assertNotIn(kept, sent)

    def test_no_page_data_leaves_before_the_server_proved_the_token(self):
        done = _served({"tab": TAB})
        # Asked first and without the token; asked again just before the page's report; and before the next poll.
        self.assertEqual(self._steps(done), [("challenge", False), ("poll", True), ("challenge", False),
                                             ("result", True), ("challenge", False), ("poll", True)])
        questions = [json.loads(request["body"]) for request in done["requests"] if _route(request) == "challenge"]
        for question in questions:
            self.assertEqual(list(question), ["nonce"])
            self.assertRegex(question["nonce"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(len({question["nonce"] for question in questions}), 3, "a nonce was used twice")
        report = json.loads(done["requests"][3]["body"])
        self.assertEqual((report["id"], report["snapshot"]["url"]), ("j1", TAB["url"]))
        self.assertEqual(done["writes"], [{"status": PROVED}])
        self.assertEqual(done["ended"], "no more work")

    def test_an_old_server_is_refused_with_a_reason(self):
        # A Voice OS from before the check answers 403 to a request without the token, and would hand out work to one
        # with it. The add-on keeps asking (it connects by itself after an update) and says why once.
        done = _served({"tab": TAB, "listener": "old", "sleeps": 3})
        self._only_asked(done)
        self.assertEqual(len(done["requests"]), 3)
        self.assertEqual(done["writes"], [{"status": UNPROVED.format(status=403)}])
        other = _served({"tab": TAB, "listener": "missing"})
        self._only_asked(other)
        self.assertEqual(other["writes"], [{"status": UNPROVED.format(status=404)}])

    def test_a_wrong_or_replayed_proof_is_not_accepted(self):
        for listener in ("other-token", "other-port", "replays", "first-digit", "last-digit", "upper", "short",
                         "long", "number", "no-proof", "null", "not-json"):
            with self.subTest(listener=listener):
                done = _served({"tab": TAB, "listener": listener})
                self._only_asked(done)
                self.assertEqual(done["writes"], [{"status": WRONG}])

    def test_nothing_on_the_port_is_said_and_nothing_is_sent(self):
        done = _served({"tab": TAB, "listener": "silent", "sleeps": 2})
        self._only_asked(done)
        self.assertEqual(done["writes"], [{"status": SILENT}])

    def test_the_proof_is_asked_again_just_before_the_page_leaves(self):
        # Voice OS proved itself and handed out work; by the time the page is read another program has the port.
        done = _served({"tab": TAB, "listener": "turns"})
        self.assertEqual(self._steps(done), [("challenge", False), ("poll", True), ("challenge", False),
                                             ("challenge", False)])
        self.assertNotIn(TAB["url"], json.dumps(done["requests"]))
        self.assertEqual(done["writes"], [{"status": PROVED}, {"status": WRONG}])

    def test_the_state_is_written_only_when_it_changes(self):
        # Still proved from the last time: nothing is written again.
        done = _served({"tab": TAB, "stored": {"status": PROVED}})
        self.assertEqual(done["writes"], [])
        back = _served({"tab": TAB, "stored": {"status": WRONG}})
        self.assertEqual(back["writes"], [{"status": PROVED}])

    def test_no_token_nonce_or_proof_is_written_or_logged(self):
        for listener in ("voice-os", "other-token", "replays", "old", "silent"):
            with self.subTest(listener=listener):
                done = _served({"tab": TAB, "listener": listener})
                nonces = [json.loads(request["body"])["nonce"] for request in done["requests"]
                          if _route(request) == "challenge"]
                kept = json.dumps([done["writes"], done["logs"]])
                for secret in ["t" * 48, *nonces, *done["proofs"]]:
                    self.assertNotIn(secret, kept)
                self.assertEqual(done["logs"], [])

    def test_every_request_goes_to_the_paired_port_and_follows_no_redirect(self):
        done = _served({"tab": TAB, "port": 50123})
        self.assertEqual(len(done["requests"]), 6)
        for request in done["requests"]:
            self.assertTrue(request["url"].startswith("http://127.0.0.1:50123/v1/"), request["url"])
            self.assertEqual((request["redirect"], request["cache"]), ("error", "no-store"), request["url"])

    def test_the_add_on_and_voice_os_work_out_the_same_proof(self):
        from voice_os import bridge

        done = _served({"unit": '(async () => [await proofOf("a".repeat(48), "0".repeat(64), 47863), CONTEXT])()'})
        proof, context = done["value"]
        # The known answer tests/test_bridge.py has too.
        self.assertEqual(proof, "c9b77e943ab1f81e7042407c31dbae0895ba78c4633403f2a2c6eceba97c2221")
        self.assertEqual(proof, bridge.proof("a" * 48, "0" * 64, 47863))
        self.assertEqual(context, bridge.PROOF_CONTEXT)

    def test_the_comparison_reads_every_character_whatever_differs(self):
        # Counted through String.prototype.charCodeAt, which same() reads the two texts with.
        right = "0123456789abcdef" * 4
        unit = """(() => {
          const real = String.prototype.charCodeAt;
          let reads = 0;
          String.prototype.charCodeAt = function (index) { reads += 1; return real.call(this, index); };
          const run = (a, b) => { reads = 0; return [same(a, b), reads]; };
          const right = %s;
          const out = [run(right, right), run("f" + right.slice(1), right), run(right.slice(0, -1) + "0", right),
                       run(right, right.slice(1)), run(right, 5), run(undefined, right)];
          String.prototype.charCodeAt = real;
          return out;
        })()""" % json.dumps(right)
        same, first, last, shorter, number, missing = _served({"unit": unit})["value"]
        self.assertEqual(same, [True, 128])
        self.assertEqual(first, [False, 128])
        self.assertEqual(last, [False, 128])
        self.assertEqual((shorter[0], number[0], missing[0]), (False, False, False))

    def test_the_reloaded_add_on_and_voice_os_work_together_over_http(self):
        # The add-on's own code against the real server on 127.0.0.1: the proof, the poll and the page's report.
        import time

        from voice_os.bridge import BrowserBridge

        token = "c" * 48
        bridge = BrowserBridge(token, port=0)
        port = bridge.start()
        self.addCleanup(bridge.stop)
        spec = {"tab": TAB, "listener": "real", "token": token, "port": port, "sleeps": 40}
        addon = subprocess.Popen(["node", "-e", BACKGROUND_HARNESS, str(BACKGROUND), json.dumps(spec)],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def end() -> None:
            if addon.poll() is None:
                addon.kill()
            addon.communicate()

        self.addCleanup(end)
        deadline = time.monotonic() + 30
        while not bridge.connected and addon.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(bridge.connected, "the add-on never polled")
        found = bridge.snapshot(timeout=15)
        assert not isinstance(found, str), found
        self.assertEqual((found.url, found.title, found.tab.id if found.tab else None),
                         (TAB["url"], TAB["title"], 5))
        out, problems = addon.communicate(timeout=30)
        done = json.loads(out)
        self.assertEqual((done["ended"], done["result"], problems), ("answered", 200, ""))
        self.assertEqual(self._steps(done), [("challenge", False), ("poll", True), ("challenge", False),
                                             ("result", True)])
        self.assertEqual(done["writes"], [{"status": PROVED}])

    def test_the_check_needs_no_new_permission(self):
        manifest = json.loads(MANIFEST.read_text())
        self.assertEqual(manifest["permissions"], ["tabs", "storage", "http://127.0.0.1/*"])
        self.assertEqual(manifest["incognito"], "not_allowed")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TargetTests(unittest.TestCase):
    """The pairing and target-identity audit (the owner's directive, P0 item 6), the add-on's side: it answers only
    the two kinds of question, each result names the job it answers, and it reads the active tab when it answers."""

    def test_a_job_of_another_kind_or_without_an_id_is_never_answered(self):
        jobs = [{"id": "j1", "kind": "click"}, {"id": "j2", "kind": "type"}, {"id": 5, "kind": "snapshot"},
                {"kind": "snapshot"}, {"id": "j3"}]
        done = _served({"tab": TAB, "jobs": jobs})
        self.assertNotIn("result", [_route(request) for request in done["requests"]])
        self.assertNotIn(TAB["url"], json.dumps(done["requests"]))
        self.assertEqual(done["ended"], "no more work")

    def test_each_result_names_the_job_it_answers_and_the_tab_it_read(self):
        done = _served({"tab": TAB, "jobs": [{"id": "j1", "kind": "text"}, {"id": "j2", "kind": "snapshot"}]})
        posted = [json.loads(request["body"]) for request in done["requests"] if _route(request) == "result"]
        self.assertEqual([(report["id"], report["snapshot"]["url"], report["snapshot"]["tab"]["id"])
                          for report in posted], [("j1", TAB["url"], 5), ("j2", TAB["url"], 5)])
        self.assertEqual(set(posted[0]), {"id", "snapshot"})


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class FieldFactsTests(unittest.TestCase):
    """base SPEC-8.6, the snapshot part: a field is reported with its label (its name), the character limit the page
    sets on it and whether it has the focus, so a drafted answer can be made to fit it. Never what is in it."""

    def test_a_field_reports_its_character_limit_and_whether_it_is_focused(self):
        sent = _report({"focused": 1, "elements": [
            {"tag": "input", "attrs": {"aria-label": "Title", "maxlength": "80"}, "value": "my draft title"},
            {"tag": "textarea", "attrs": {"aria-label": "Why do you want this job?", "maxlength": "500"},
             "text": "a private draft"},
            {"tag": "textarea", "attrs": {"aria-label": "Notes"}},
            {"tag": "input", "attrs": {"type": "search", "placeholder": "Search", "maxlength": "2048"}},
        ]})
        self.assertEqual([(item["name"], item.get("limit"), item.get("focused")) for item in sent],
                         [("Title", 80, None), ("Why do you want this job?", 500, True), ("Notes", None, None),
                          ("Search", 2048, None)])
        self.assertNotIn("draft", json.dumps(sent))

    def test_a_limit_that_is_not_a_plain_count_or_not_on_a_text_field_is_left_out(self):
        sent = _report({"elements": [
            {"tag": "input", "attrs": {"aria-label": "A", "maxlength": "-1"}},
            {"tag": "input", "attrs": {"aria-label": "B", "maxlength": "0"}},
            {"tag": "input", "attrs": {"aria-label": "C", "maxlength": "ten"}},
            {"tag": "input", "attrs": {"aria-label": "D", "maxlength": "99999999"}},
            {"tag": "button", "text": "Send", "attrs": {"maxlength": "5"}},
            {"tag": "div", "attrs": {"role": "textbox", "aria-label": "E", "maxlength": "40"}, "editable": True},
        ]})
        self.assertEqual(len(sent), 6)
        self.assertEqual([item.get("limit") for item in sent], [None] * 6)


if __name__ == "__main__":
    unittest.main()
