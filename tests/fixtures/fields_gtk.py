"""A small form with two fields and two sheet buttons. Writes its state to a file."""

from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

STATE = Path("/tmp/voice-os-fields-state.txt")
sheet = {"name": ""}


def publish(first, second) -> None:
    STATE.write_text(f"{sheet['name']}|{first.get_text()}|{second.get_text()}\n", encoding="utf-8")


window = Gtk.Window(title="voice-os-fields")
window.set_default_size(720, 320)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
box.set_margin_top(28)
box.set_margin_start(28)
box.set_margin_end(28)
first = Gtk.Entry()
second = Gtk.Entry()
first.set_placeholder_text("First field")
second.set_placeholder_text("Second field")
budget = Gtk.Button(label="Budget")
notes = Gtk.Button(label="Notes")


def changed(_widget) -> None:
    publish(first, second)


def choose(name):
    def clicked(_button) -> None:
        sheet["name"] = name
        publish(first, second)

    return clicked


first.connect("changed", changed)
second.connect("changed", changed)
budget.connect("clicked", choose("budget"))
notes.connect("clicked", choose("notes"))
for widget in (first, second, budget, notes):
    box.pack_start(widget, False, False, 0)
window.add(box)
window.connect("destroy", Gtk.main_quit)
window.show_all()
first.grab_focus()
publish(first, second)
Gtk.main()
