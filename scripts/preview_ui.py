"""Render the GTK interface without capture, speech or desktop actions."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
from voice_os.panel import Panel


def main() -> None:
    panel = Panel(read_only=True)
    offscreen = Gtk.OffscreenWindow()
    offscreen.get_style_context().add_class('voice-os')
    child = panel.window.get_child()
    panel.window.remove(child)
    offscreen.add(child)
    offscreen.set_default_size(540, 820)
    offscreen.show_all()
    output = Path('state/previews')
    output.mkdir(parents=True, exist_ok=True)
    for mode, name in [(0, 'commands'), (1, 'draft')]:
        panel.mode.set_active(mode)
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        loop = GLib.MainLoop()
        GLib.timeout_add(300, lambda loop=loop: (loop.quit(), False)[1])
        loop.run()
        image = offscreen.get_pixbuf()
        if image is None:
            raise RuntimeError('GTK did not produce a preview image.')
        image.savev(str(output / f'{name}.png'), 'png', [], [])
        print(name, offscreen.get_size(), 'draft visible:', panel.draft_actions.get_visible(), 'insert visible:', panel.insert_draft.get_visible())
    offscreen.destroy()


if __name__ == '__main__':
    main()
