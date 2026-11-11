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
global.document = {title: "t", querySelectorAll: () => els, getElementById: target, elementFromPoint};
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

# background.js under node with a stand-in ``browser``: the tab's addresses arrive (tabs.onUpdated), Voice OS asks
# for a snapshot once, and what the add-on posts back is printed.
BACKGROUND_HARNESS = r"""
const fs = require("fs"), vm = require("vm");
const spec = JSON.parse(process.argv[2]);
const tab = {id: 5, windowId: 1, index: 0, status: "complete", ...spec.tab};
const page = {url: tab.url, title: tab.title, screen_x: 0, screen_y: 0, ratio: 1, elements: []};
let polled = false, updated;
const browser = {
  tabs: {onUpdated: {addListener(f) { updated = f; }}, onRemoved: {addListener() {}},
    query: async () => [tab], sendMessage: async () => page},
  windows: {get: async () => ({left: 0, top: 0})},
  storage: {local: {get: async () => ({port: 1, token: "t"})}},
};
const fetch = async (url, opts) => {
  if (url.endsWith("/poll")) {
    if (polled) return new Promise(() => {});
    polled = true;
    return {status: 200, json: async () => ({id: "j1", kind: "snapshot"})};
  }
  console.log(opts.body);
  process.exit(0);
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"),
  {browser, fetch, setTimeout, console, URL, window: {devicePixelRatio: 1}, Promise});
for (const address of spec.visited || []) updated(tab.id, {url: address});
"""


def _answered(tab: dict[str, Any], visited: list[str] | None = None) -> Any:
    """What background.js posts to Voice OS for one snapshot request about ``tab``."""
    spec = {"tab": tab, "visited": visited or []}
    out = subprocess.run(["node", "-e", BACKGROUND_HARNESS, str(BACKGROUND), json.dumps(spec)], capture_output=True,
                         text=True, check=True, timeout=30).stdout
    return json.loads(out)["snapshot"]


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


if __name__ == "__main__":
    unittest.main()
