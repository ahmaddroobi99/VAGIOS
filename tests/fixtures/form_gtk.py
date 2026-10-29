"""Local test form. It writes values to the path in argv[1] and never leaves this process."""

from __future__ import annotations

import json
import signal
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Atk", "1.0")
from gi.repository import Atk, GLib, Gtk

STATE = Path(sys.argv[1])
submitted = {"value": False}


def entry(name: str, *, required: bool = False, secret: bool = False) -> Gtk.Entry:
    widget = Gtk.Entry()
    if secret:
        widget.set_visibility(False)
    accessible = widget.get_accessible()
    accessible.set_name(name)
    if required:
        accessible.set_description("required")
        accessible.ref_state_set().add_state(Atk.StateType.REQUIRED)
    return widget


first = entry("First name", required=True)
last = entry("Last name", required=True)
email = entry("Email", required=True)
summary = entry("Summary")
password = entry("Password", secret=True)
submit = Gtk.Button(label="Submit")


def publish(_widget=None) -> None:
    STATE.write_text(
        json.dumps(
            {
                "first": first.get_text(),
                "last": last.get_text(),
                "email": email.get_text(),
                "summary": summary.get_text(),
                "password": password.get_text(),
                "submitted": submitted["value"],
            }
        )
        + "\n",
        encoding="utf-8",
    )


def on_submit(_button) -> None:
    submitted["value"] = True
    publish()


for widget in (first, last, email, summary, password):
    widget.connect("changed", publish)
submit.connect("clicked", on_submit)

window = Gtk.Window(title="Voice OS form")
window.set_default_size(640, 360)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
box.set_margin_top(16)
box.set_margin_start(16)
box.set_margin_end(16)
for widget in (first, last, email, summary, password, submit):
    box.pack_start(widget, False, False, 0)
window.add(box)
window.connect("destroy", Gtk.main_quit)
window.show_all()
window.move(80, 80)
first.grab_focus()
publish()
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, Gtk.main_quit)
Gtk.main()
