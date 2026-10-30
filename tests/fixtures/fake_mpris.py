"""A stand-in MPRIS player for a private test bus. Run it only under dbus-run-session.

It answers the same D-Bus calls Firefox answers, so Voice OS's gdbus calls and
output parsing are exercised against a real bus without touching a real player.
"""

from __future__ import annotations

import sys
import threading

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

NAME = "org.mpris.MediaPlayer2.firefox.instance_1_99"
XML = """
<node>
  <interface name="org.mpris.MediaPlayer2.Player">
    <method name="Play"/>
    <method name="Pause"/>
    <method name="PlayPause"/>
    <method name="Next"/>
    <method name="Previous"/>
    <method name="Seek"><arg name="Offset" type="x" direction="in"/></method>
    <property name="PlaybackStatus" type="s" access="read"/>
    <property name="Metadata" type="a{sv}" access="read"/>
    <property name="Position" type="x" access="read"/>
    <property name="CanSeek" type="b" access="read"/>
    <property name="CanGoNext" type="b" access="read"/>
    <property name="CanGoPrevious" type="b" access="read"/>
  </interface>
</node>
"""
TITLES = ["John Nash's Equilibrium - A Beautiful Mind", "A Beautiful Mind (2001) Official Trailer"]


class Player:
    def __init__(self) -> None:
        self.status = "Playing"
        self.index = 0
        self.position = 30_000_000

    def call(self, _conn, _sender, _path, _iface, method, params, invocation) -> None:
        if method in {"Play"}:
            self.status = "Playing"
        elif method == "Pause":
            self.status = "Paused"
        elif method == "PlayPause":
            self.status = "Paused" if self.status == "Playing" else "Playing"
        elif method == "Next":
            self.index = (self.index + 1) % len(TITLES)
            self.position = 0
        elif method == "Previous":
            self.index = (self.index - 1) % len(TITLES)
            self.position = 0
        elif method == "Seek":
            self.position = max(0, self.position + params.unpack()[0])
        invocation.return_value(None)

    def get(self, _conn, _sender, _path, _iface, prop):
        if prop == "PlaybackStatus":
            return GLib.Variant("s", self.status)
        if prop == "Metadata":
            return GLib.Variant(
                "a{sv}",
                {
                    "mpris:trackid": GLib.Variant("o", "/org/mpris/MediaPlayer2/firefox"),
                    "xesam:title": GLib.Variant("s", TITLES[self.index]),
                    "xesam:artist": GLib.Variant("as", ["Rotten Tomatoes"]),
                },
            )
        if prop == "Position":
            return GLib.Variant("x", self.position)
        return GLib.Variant("b", True)


def main() -> None:
    player = Player()
    node = Gio.DBusNodeInfo.new_for_xml(XML)
    loop = GLib.MainLoop()

    def acquired(connection, _name) -> None:
        connection.register_object("/org/mpris/MediaPlayer2", node.interfaces[0], player.call, player.get, None)
        print("ready", flush=True)

    Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.NONE, acquired, None, None)
    threading.Thread(target=lambda: (sys.stdin.read(), loop.quit()), daemon=True).start()
    loop.run()


if __name__ == "__main__":
    main()
