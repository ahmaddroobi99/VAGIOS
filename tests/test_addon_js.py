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
function node(item) {
  const attrs = item.attrs || {};
  const el = {
    tagName: item.tag.toUpperCase(), textContent: item.text || "", value: item.value || "", disabled: false,
    labels: null, href: attrs.href || "", isContentEditable: Boolean(item.editable),
    getAttribute(name) { return name in attrs ? attrs[name] : null; },
    hasAttribute(name) { return name in attrs; },
    getBoundingClientRect() { return {left: 0, top: 0, width: 100, height: 20, right: 100, bottom: 20}; },
    querySelector(selector) {
      if (item.heading && /h1|legend/.test(selector)) return {textContent: item.heading};
      if (item.image && selector.startsWith("img")) return {getAttribute: () => item.image};
      if (item.inside && selector.includes("textarea")) return {};
      return null;
    },
    contains(other) { return other === el || (item.inner || []).includes(other.__id); },
    closest(selector) {
      if (selector.includes("aria-hidden")) return null;
      if (selector.includes("dialog") && item.dialog !== undefined) return containers[item.dialog];
      if (selector.trim() === "form" && item.form !== undefined) return containers[item.form];
      return null;
    },
    __id: item.id,
  };
  return el;
}
const containers = (spec.containers || []).map(node);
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
global.document = {title: "t", querySelectorAll: () => els, getElementById: target};
global.location = {href: "https://shop.test/basket"};
global.browser = {runtime: {onMessage: {addListener: (f) => { listener = f; }}}};
eval(fs.readFileSync(process.argv[1], "utf8"));
listener({kind: "snapshot"}).then((s) => console.log(JSON.stringify(s.elements)));
"""


def _report(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """What content.js sends for these elements: its snapshot's controls."""
    out = subprocess.run(["node", "-e", HARNESS, str(CONTENT), json.dumps(spec)], capture_output=True, text=True,
                         check=True, timeout=30).stdout
    found: list[dict[str, Any]] = json.loads(out)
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


if __name__ == "__main__":
    unittest.main()
