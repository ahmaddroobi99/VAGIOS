"""The desktop's settings by voice (voice_os.ossettings, voice_os.nav.desktopconf): reading, the allow-list, typed
values, the preview, the change read back, undo, and every refusal.

xfconf-query, gsettings, setxkbmap and xdg-settings are a fake that keeps its settings in memory and records each
argument list; /sys, the theme folders and the state folder are temporary. Nothing here runs a setting tool or
changes a setting of this computer.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from tests.test_dictation import Desk
from voice_os import ossettings
from voice_os.cancel import CancelToken, Cancelled
from voice_os.nav import desktopconf, journal
from voice_os.nav.desktopconf import BY_ID, NOT_LISTED
from tests.grants import with_grant


class Tools:
    """xfconf-query, gsettings, setxkbmap and xdg-settings over in-memory settings."""

    def __init__(self) -> None:
        self.xfconf: dict[str, dict[str, str]] = {
            "xsettings": {"/Net/ThemeName": "Kiln", "/Net/IconThemeName": "Papirus-Dark",
                          "/Gtk/FontName": "Noto Sans 10", "/Gtk/CursorThemeSize": "24",
                          "/Gtk/CursorThemeName": "DMZ-White"},
            "xfce4-notifyd": {"/do-not-disturb": "false", "/notify-location": "top-right", "/do-fadeout": "true"},
            "keyboards": {"/Default/Numlock": "true"},
        }
        self.gsettings: dict[str, dict[str, str]] = {"org.gnome.desktop.interface": {"color-scheme": "'default'",
                                                                                     "gtk-theme": "'Kiln'"}}
        self.calls: list[tuple[str, ...]] = []
        self.refuse_sets = False

    def writes(self) -> list[tuple[str, ...]]:
        return [call for call in self.calls if "-s" in call or "-r" in call or call[:2] == ("gsettings", "set")]

    def __call__(self, argv: tuple[str, ...], seconds: float, cancel: CancelToken) -> tuple[int, str]:
        assert isinstance(argv, tuple) and all(isinstance(part, str) for part in argv), argv
        assert argv[0] in desktopconf.PROGRAMS and 0 < seconds <= 10
        cancel.check()
        self.calls.append(argv)
        if argv[0] == "xfconf-query":
            return self.xfconf_query(argv)
        if argv[0] == "gsettings":
            return self.gsettings_tool(argv)
        if argv == ("setxkbmap", "-query"):
            return 0, "rules:      evdev\nmodel:      pc105\nlayout:     us\n"
        if argv == ("xdg-settings", "get", "default-web-browser"):
            return 0, "firefox_firefox.desktop\n"
        return 2, "usage"

    def xfconf_query(self, argv: tuple[str, ...]) -> tuple[int, str]:
        assert argv[1] == "-c"
        channel = self.xfconf.get(argv[2])
        if argv[3:] == ("-l", "-v"):
            if not channel:
                return 1, f'Channel "{argv[2]}" contains no properties.\n'
            return 0, "".join(f"{prop:<30}{value}\n" for prop, value in channel.items())
        assert argv[3] == "-p"
        prop, rest = argv[4], argv[5:]
        if channel is None:
            channel = self.xfconf.setdefault(argv[2], {})
        if rest == ():
            if prop in channel:
                return 0, channel[prop] + "\n"
            return 1, f'Property "{prop}" does not exist on channel "{argv[2]}".\n'
        if rest == ("-r",):
            channel.pop(prop, None)
            return 0, ""
        if self.refuse_sets:
            return 1, "refused"
        if len(rest) == 2 and rest[0] == "-s":
            if prop not in channel:
                return 1, f'Property "{prop}" does not exist on channel "{argv[2]}".\n'
            channel[prop] = rest[1]
            return 0, ""
        if len(rest) == 5 and rest[:2] == ("-n", "-t") and rest[3] == "-s":
            channel[prop] = rest[4]
            return 0, ""
        return 1, "bad"

    def gsettings_tool(self, argv: tuple[str, ...]) -> tuple[int, str]:
        if argv[1] == "list-recursively":
            schema = self.gsettings.get(argv[2])
            if schema is None:
                return 1, "No such schema"
            return 0, "".join(f"{argv[2]} {key} {value}\n" for key, value in schema.items())
        schema = self.gsettings.get(argv[2])
        if schema is None or argv[3] not in schema:
            return 1, "No such schema or key"
        if argv[1] == "get":
            return 0, schema[argv[3]] + "\n"
        if argv[1] == "set" and len(argv) == 5:
            schema[argv[3]] = argv[4]
            return 0, ""
        return 1, "bad"


class Place:
    def __init__(self, test: unittest.TestCase) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "home"
        self.share = self.root / "share"
        self.state = self.root / "state"
        self.sys = self.root / "sys"
        for name in ("Papirus-Dark", "Papirus-Light"):
            icons = self.share / "icons" / name
            (icons / "48x48").mkdir(parents=True)
            (icons / "index.theme").write_text("[Icon Theme]\n", encoding="utf-8")
        (self.share / "icons" / "DMZ-White" / "cursors").mkdir(parents=True)
        (self.share / "icons" / "DMZ-White" / "index.theme").write_text("[Icon Theme]\n", encoding="utf-8")
        for name in ("Kiln", "Greybird"):
            (self.share / "themes" / name / "gtk-3.0").mkdir(parents=True)
        (self.share / "themes" / "Greybird" / "xfwm4").mkdir()
        (self.share / "themes" / "bad;name" / "gtk-3.0").mkdir(parents=True)
        self.home.mkdir()
        self.tools = Tools()

    def ctx(self, **more: Any) -> SimpleNamespace:
        values: dict[str, Any] = {"home": self.home, "notes": {}, "cancel": CancelToken(), "share_dirs": [self.share],
                                  "nav_state_dir": self.state, "os_settings_runner": self.tools,
                                  "sys_root": self.sys, "dry_run": False, "read_only": False,
                                  "which": lambda name: None}
        values.update(more)
        return SimpleNamespace(**values)


def _bound(arguments: dict[str, str], ctx: Any) -> dict[str, str]:
    problem = ossettings.bind_set(arguments, ctx)
    if problem:
        raise AssertionError(problem)
    return arguments


class ReadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.place = Place(self)
        self.ctx = self.place.ctx()

    def read(self, setting: str) -> str:
        return ossettings.run_read({"setting": setting}, self.ctx)

    def test_named_settings_are_read_with_their_own_tool(self):
        self.assertEqual(self.read("theme"), "The desktop theme is Kiln.")
        self.assertEqual(self.read("icon_theme"), "The icon theme is Papirus-Dark.")
        self.assertEqual(self.read("font_size"), "The system font is Noto Sans 10.")
        self.assertEqual(self.read("cursor_size"), "The cursor size is 24 pixels.")
        self.assertEqual(self.read("do_not_disturb"), "Do not disturb is off: notifications show.")
        self.assertEqual(self.read("notification_position"), "Where notifications show is top right.")
        self.assertEqual(self.read("color_scheme"), "The color scheme asks apps for default (default).")
        self.assertEqual(self.read("key_repeat_delay"), "The key repeat delay is not set, so the program's default "
                                                        "applies.")
        self.assertEqual(self.place.tools.calls[:2], [("xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"),
                                                      ("xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName")])
        self.assertIn(("gsettings", "get", "org.gnome.desktop.interface", "color-scheme"), self.place.tools.calls)
        self.assertEqual(self.place.tools.writes(), [])
        self.assertEqual(ossettings.verify_read({}, self.ctx, "x"),
                         (True, "xfconf keyboards /Default/KeyRepeat/Delay read"))

    def test_the_keyboard_layout_from_xfconf_or_else_the_system(self):
        self.assertEqual(self.read("keyboard_layout"), "The keyboard layout is us, the system's own.")
        self.place.tools.xfconf["keyboard-layout"] = {"/Default/XkbLayout": "us,ara"}
        self.assertEqual(self.read("keyboard_layout"),
                         "The keyboard layout is us,ara, set in the desktop's keyboard settings.")

    def test_the_brightness_is_read_from_the_backlight(self):
        self.assertEqual(self.read("brightness"), "This computer shows no screen backlight I can read.")
        light = self.place.sys / "class" / "backlight" / "intel_backlight"
        light.mkdir(parents=True)
        (light / "brightness").write_text("9600\n", encoding="ascii")
        (light / "max_brightness").write_text("19200\n", encoding="ascii")
        self.assertTrue(self.read("brightness").startswith("The screen brightness is 50 percent. I only read it"))

    def test_night_light_says_what_this_desktop_has(self):
        self.assertEqual(self.read("night_light"),
                         "This desktop has no night light: XFCE has none, and neither redshift nor gammastep is "
                         "installed.")
        self.ctx.which = lambda name: "/usr/bin/redshift" if name == "redshift" else None
        self.assertIn("would be redshift, a program", self.read("night_light"))
        self.place.tools.gsettings["org.gnome.settings-daemon.plugins.color"] = {"night-light-enabled": "true"}
        self.assertEqual(self.read("night_light"), "Night light is on.")

    def test_the_default_browser_by_its_menu_name(self):
        apps = self.place.root / "applications"
        apps.mkdir()
        (apps / "firefox_firefox.desktop").write_text("[Desktop Entry]\nType=Application\nName=Firefox\nExec=firefox\n",
                                                      encoding="utf-8")
        self.ctx.application_dirs = [apps]
        self.assertEqual(self.read("default_browser"), "Your default browser is Firefox (firefox_firefox.desktop).")

    def test_a_named_channel_is_listed(self):
        said = ossettings.run_list({"channel": "notification"}, self.ctx)
        self.assertEqual(said, "xfce4-notifyd has 3 settings: /do-not-disturb false; /notify-location top-right; "
                               "/do-fadeout true.")
        self.assertEqual(self.place.tools.calls[-1], ("xfconf-query", "-c", "xfce4-notifyd", "-l", "-v"))
        said = ossettings.run_list({"channel": "interface"}, self.ctx)
        self.assertEqual(said, "org.gnome.desktop.interface has 2 settings: color-scheme default; gtk-theme Kiln.")
        self.assertEqual(ossettings.run_list({"channel": "panel"}, self.ctx), "That channel is not on this desktop.")


class ChangeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.place = Place(self)
        self.tools = self.place.tools
        self.ctx = self.place.ctx()

    @with_grant("file_write")
    def test_turning_do_not_disturb_on_previews_sets_reads_back_and_undoes(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        self.assertEqual(arguments["value"], "true")
        self.assertRegex(arguments["seen"], r"^[0-9a-f]{16}$")
        self.assertEqual(ossettings.preview_set(arguments, self.ctx),
                         ("Do not disturb (xfconf xfce4-notifyd /do-not-disturb) changes from off to on. Say undo the "
                          "system setting to put it back.", True))
        said = ossettings.run_set(dict(arguments), self.ctx)
        self.assertEqual(said, "Do not disturb is now on; it was off. Say undo the system setting to put it back.")
        self.assertEqual(self.tools.writes(), [("xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-s",
                                                "true")])
        self.assertEqual(self.tools.xfconf["xfce4-notifyd"]["/do-not-disturb"], "true")
        self.assertEqual(ossettings.verify_change(arguments, self.ctx, said),
                         (True, "xfconf xfce4-notifyd /do-not-disturb reads true"))
        entry = journal.latest(self.place.state / "os-settings.jsonl")
        assert entry is not None
        self.assertEqual((entry.state, entry.record["old"], entry.record["new"]), ("done", "false", "true"))
        undo = {"entry": "new"}
        self.assertEqual(ossettings.bind_undo(undo, self.ctx), "")
        self.assertEqual(ossettings.preview_undo(undo, self.ctx),
                         ("Do not disturb (xfconf xfce4-notifyd /do-not-disturb) goes back from on to off.", True))
        self.assertEqual(ossettings.run_undo(undo, self.ctx), "Do not disturb is back to off.")
        self.assertEqual(self.tools.writes()[-1], ("xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-s",
                                                   "false"))
        self.assertTrue(ossettings.verify_change(undo, self.ctx, "")[0])
        self.assertEqual(ossettings.bind_undo({"entry": "new"}, self.ctx),
                         "There is no system setting change to put back.")

    @with_grant("file_write")
    def test_a_theme_must_be_installed_and_is_named_exactly(self):
        arguments = _bound({"setting": "icon_theme", "value": "papirus light", "seen": "new"}, self.ctx)
        self.assertEqual(arguments["value"], "Papirus-Light")
        self.assertEqual(ossettings.bind_set({"setting": "icon_theme", "value": "papirus", "seen": "new"}, self.ctx),
                         "Several themes match papirus: Papirus-Dark, Papirus-Light. Say the whole name.")
        self.assertEqual(ossettings.bind_set({"setting": "icon_theme", "value": "nord", "seen": "new"}, self.ctx),
                         "No installed theme is called nord. I see: Papirus-Dark, Papirus-Light.")
        self.assertIn("No installed theme is called dmz white",
                      ossettings.bind_set({"setting": "icon_theme", "value": "dmz white", "seen": "new"}, self.ctx))
        self.tools.xfconf["xsettings"]["/Gtk/CursorThemeName"] = "Other"
        self.assertEqual(_bound({"setting": "cursor_theme", "value": "dmz white", "seen": "new"}, self.ctx)["value"],
                         "DMZ-White")
        self.assertIn("No installed theme", ossettings.bind_set({"setting": "theme", "value": "bad name", "seen": "new"},
                                                                self.ctx))
        self.assertEqual(_bound({"setting": "window_theme", "value": "grey bird", "seen": "new"}, self.ctx)["value"],
                         "Greybird")
        ossettings.run_set(dict(arguments), self.ctx)
        self.assertEqual(self.tools.writes()[-1], ("xfconf-query", "-c", "xsettings", "-p", "/Net/IconThemeName", "-s",
                                                   "Papirus-Light"))

    def test_numbers_are_whole_and_in_range_and_a_font_keeps_its_family(self):
        self.assertEqual(_bound({"setting": "cursor_size", "value": "thirty two", "seen": "new"}, self.ctx)["value"],
                         "32")
        self.assertEqual(ossettings.bind_set({"setting": "cursor_size", "value": "two hundred", "seen": "new"}, self.ctx),
                         "The cursor size goes from 16 to 96 pixels.")
        self.assertEqual(ossettings.bind_set({"setting": "cursor_size", "value": "big", "seen": "new"}, self.ctx),
                         "Say a number for the cursor size.")
        self.assertEqual(ossettings.bind_set({"setting": "cursor_size", "value": "twenty four", "seen": "new"},
                                             self.ctx), "The cursor size is already 24 pixels.")
        font = _bound({"setting": "font_size", "value": "eleven", "seen": "new"}, self.ctx)
        self.assertEqual(font["value"], "Noto Sans 11")
        self.assertEqual(ossettings.preview_set(font, self.ctx),
                         ("The system font size (xfconf xsettings /Gtk/FontName) changes from Noto Sans 10 to Noto Sans "
                          "11. Say undo the system setting to put it back.", True))
        self.assertEqual(_bound({"setting": "screen_blank", "value": "never", "seen": "new"}, self.ctx)["value"], "0")

    @with_grant("file_write")
    def test_a_choice_goes_to_gsettings_quoted(self):
        arguments = _bound({"setting": "color_scheme", "value": "dark", "seen": "new"}, self.ctx)
        self.assertEqual(arguments["value"], "prefer-dark")
        said = ossettings.run_set(dict(arguments), self.ctx)
        self.assertEqual(said, "The color scheme is now dark; it was default. Say undo the system setting to put it "
                               "back.")
        self.assertEqual(self.tools.writes(), [("gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
                                                "'prefer-dark'")])
        self.assertEqual(ossettings.bind_set({"setting": "notification_position", "value": "middle", "seen": "new"},
                                             self.ctx),
                         "Where notifications show is one of: top left, top right, bottom left, bottom right.")

    @with_grant("file_write")
    def test_a_setting_that_is_not_set_is_made_with_its_type_and_undo_resets_it(self):
        arguments = _bound({"setting": "key_repeat_delay", "value": "five hundred", "seen": "new"}, self.ctx)
        self.assertEqual((arguments["value"], arguments["seen"]), ("500", "absent"))
        self.assertEqual(ossettings.preview_set(arguments, self.ctx)[0],
                         "The key repeat delay (xfconf keyboards /Default/KeyRepeat/Delay) changes from not set to 500 "
                         "milliseconds. Say undo the system setting to put it back.")
        ossettings.run_set(dict(arguments), self.ctx)
        self.assertEqual(self.tools.writes(), [("xfconf-query", "-c", "keyboards", "-p", "/Default/KeyRepeat/Delay",
                                                "-n", "-t", "int", "-s", "500")])
        undo = {"entry": "new"}
        self.assertEqual(ossettings.bind_undo(undo, self.ctx), "")
        self.assertEqual(ossettings.run_undo(undo, self.ctx), "The key repeat delay is back to not set.")
        self.assertEqual(self.tools.writes()[-1], ("xfconf-query", "-c", "keyboards", "-p", "/Default/KeyRepeat/Delay",
                                                   "-r"))
        self.assertNotIn("/Default/KeyRepeat/Delay", self.tools.xfconf["keyboards"])
        self.assertTrue(ossettings.verify_change(undo, self.ctx, "")[0])

    def test_a_value_that_changed_after_the_question_is_not_written(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        self.tools.xfconf["xfce4-notifyd"]["/do-not-disturb"] = "TRUE"
        self.assertEqual(ossettings.preview_set(arguments, self.ctx),
                         ("Do not disturb changed since I read it, so I changed nothing. Say it again.", False))
        self.assertEqual(ossettings.run_set(dict(arguments), self.ctx),
                         "Do not disturb changed after you were asked, so I changed nothing. Say it again.")
        self.assertEqual(self.tools.writes(), [])

    @with_grant("file_write")
    def test_a_refused_value_and_a_different_read_back_are_said_and_journaled(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        self.tools.refuse_sets = True
        self.assertEqual(ossettings.run_set(dict(arguments), self.ctx),
                         "I changed nothing: the setting tool refused the value.")
        self.assertEqual(journal.entries(self.place.state / "os-settings.jsonl")[-1].state, "failed")
        self.assertFalse(ossettings.verify_change(arguments, self.ctx, "x")[0])

    @with_grant("file_write")
    def test_undo_refuses_a_value_that_moved_on_or_a_change_that_may_not_have_finished(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        ossettings.run_set(dict(arguments), self.ctx)
        self.tools.xfconf["xfce4-notifyd"]["/do-not-disturb"] = "false"
        self.assertEqual(ossettings.bind_undo({"entry": "new"}, self.ctx),
                         "Do not disturb changed since I set it, so I put nothing back.")
        path = self.place.state / "os-settings.jsonl"
        journal.append(path, "intent", "aaaaaa123456", setting="numlock", backend="xfconf", place="keyboards",
                       key="/Default/Numlock", old_present=True, old="true", new="false")
        self.assertIn("may not have finished", ossettings.bind_undo({"entry": "new"}, self.ctx))
        journal.append(path, "intent", "bbbbbb123456", setting="numlock", backend="xfconf", place="xfce4-session",
                       key="/shutdown/LockScreen", old_present=True, old="true", new="false")
        journal.append(path, "done", "bbbbbb123456")
        self.assertEqual(ossettings.bind_undo({"entry": "new"}, self.ctx),
                         "The last system setting change cannot be read, so I put nothing back.")

    def test_dry_run_and_stop_change_nothing(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        self.assertEqual(ossettings.run_set(dict(arguments), self.place.ctx(dry_run=True)),
                         "I would set do not disturb to on.")
        stopped = self.place.ctx()
        stopped.cancel.cancel()
        with self.assertRaises(Cancelled):
            ossettings.run_set(dict(arguments), stopped)
        self.assertEqual(self.tools.writes(), [])

    @with_grant("file_write")
    def test_no_value_starting_with_a_dash_or_holding_a_newline_reaches_a_tool(self):
        for value in ("-r", "--help", "a\nb", ""):
            with self.subTest(value=value):
                self.assertEqual(desktopconf.write(BY_ID["theme"], value, True, self.tools, CancelToken()),
                                 "That value cannot be passed to the setting tool.")
        self.assertEqual(self.tools.calls, [])
        self.assertFalse(ossettings._valid_set({"setting": "theme", "value": "-x", "seen": "new"}))
        self.assertFalse(ossettings._valid_set({"setting": "lock_screen", "value": "off", "seen": "new"}))


class RefusalTests(unittest.TestCase):
    def test_settings_off_the_allow_list_are_refused_with_a_sentence(self):
        cases = {
            "turn off the lock screen": "That is a security setting.",
            "set the screensaver lock to off": "That is a security setting.",
            "turn off the firewall": "That is a security setting.",
            "turn off wifi": "That is a network setting.",
            "set the proxy to none": "That is a network setting.",
            "set the power button to nothing": "That decides when the computer sleeps or turns off.",
            "set the lid action to nothing": "That decides when the computer sleeps or turns off.",
            "turn off suspend": "That decides when the computer sleeps or turns off.",
            "set the user name to bob": "That is a user account setting.",
            "turn off updates": "That is a software and updates setting.",
            "set the keyboard shortcuts to default": "Keyboard shortcuts can start any command",
            "set the default browser to chrome": "I do not change your default apps by voice",
            "set the brightness to fifty": "The screen brightness is changed through",
            "set the screen resolution to ten eighty": "A display mode change could leave the screen unusable",
            "set the keyboard layout to arabic": "A keyboard layout change could leave you unable to type",
            "set the wallpaper setting to blue": NOT_LISTED,
        }
        for phrase, said in cases.items():
            with self.subTest(phrase=phrase):
                found = ossettings.match(phrase)
                self.assertIsInstance(found, str)
                self.assertTrue(str(found).startswith(said), found)
        # Words that are not a setting's are left for other commands; num lock is not a lock.
        for phrase in ("set a timer to five minutes", "turn on the radio", "set the table to blue"):
            self.assertIsNone(ossettings.match(phrase), phrase)
        self.assertEqual(ossettings.match("turn on num lock"),
                         (ossettings.SET, {"setting": "numlock", "value": "on", "seen": "new"}))

    def test_every_allowed_setting_is_in_one_of_the_four_groups_and_typed(self):
        groups = {desktopconf.APPEARANCE, desktopconf.KEYBOARD, desktopconf.DISPLAY_POWER, desktopconf.NOTIFICATIONS}
        for setting in desktopconf.ALLOWED:
            with self.subTest(setting=setting.id):
                self.assertIn(setting.group, groups)
                self.assertIn(setting.backend, {"xfconf", "gsettings"})
                self.assertIn(setting.kind, {"bool", "int", "enum", "font_size", "gtk_theme", "xfwm_theme",
                                             "icon_theme", "cursor_theme"})
                if setting.backend == "xfconf":
                    self.assertIn(setting.xftype, {"bool", "int", "uint", "string"})
                    self.assertTrue(setting.key.startswith("/"))
                self.assertEqual(desktopconf.refusal(setting.label), "", setting.label)
                for heard in setting.heard:
                    self.assertEqual(desktopconf.refusal(heard), "", heard)


class ProgramTests(unittest.TestCase):
    def test_only_the_setting_tools_run_as_an_argument_list_in_their_own_session(self):
        with self.assertRaises(ValueError):
            desktopconf.run_program(("sh", "-c", "xfconf-query"), 1.0, CancelToken())
        process = mock.Mock(returncode=0)
        with mock.patch.dict("os.environ", {"API_TOKEN": "secret", "DISPLAY": ":0"}), \
                mock.patch.object(desktopconf.subprocess, "Popen", return_value=process) as popen, \
                mock.patch.object(desktopconf, "end_group", return_value=(b"Kiln\n", False)):
            token = CancelToken()
            with mock.patch.object(token, "track") as track, mock.patch.object(token, "untrack") as untrack:
                self.assertEqual(desktopconf.run_program(("xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"),
                                                         5.0, token), (0, "Kiln\n"))
        args, kwargs = popen.call_args
        self.assertEqual(args[0], ["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"])
        self.assertTrue(kwargs["start_new_session"])
        self.assertNotIn("shell", kwargs)
        self.assertNotIn("API_TOKEN", kwargs["env"])
        self.assertEqual(kwargs["env"]["DISPLAY"], ":0")
        track.assert_called_once_with(process)
        untrack.assert_called_once_with(process)

    def test_a_stopped_step_starts_no_tool_and_a_late_one_is_said(self):
        token = CancelToken()
        token.cancel()
        with mock.patch.object(desktopconf.subprocess, "Popen") as popen, self.assertRaises(Cancelled):
            desktopconf.run_program(("gsettings", "get", "a", "b"), 1.0, token)
        popen.assert_not_called()
        late = CancelToken()
        with mock.patch.object(desktopconf.subprocess, "Popen", return_value=mock.Mock(returncode=None)), \
                mock.patch.object(desktopconf, "end_group", return_value=(b"", True)), \
                mock.patch.object(late, "track"), mock.patch.object(late, "untrack"):
            self.assertEqual(desktopconf.run_program(("gsettings", "get", "a", "b"), 1.0, late), (124, ""))


class PhraseTests(unittest.TestCase):
    def test_phrases_reach_the_pack_with_the_tier_set_here(self):
        from voice_os.controls import control_command
        from voice_os.registry import CAPABILITIES, tier_for

        cases = {
            "list the notification settings": (ossettings.LIST, {"channel": "notification"}, 0),
            "show the power manager settings": (ossettings.LIST, {"channel": "power manager"}, 0),
            "what is my icon theme": (ossettings.READ, {"setting": "icon_theme"}, 0),
            "what is my keyboard layout": (ossettings.READ, {"setting": "keyboard_layout"}, 0),
            "what is my screen brightness": (ossettings.READ, {"setting": "brightness"}, 0),
            "is night light on": (ossettings.READ, {"setting": "night_light"}, 0),
            "are notifications on": (ossettings.READ, {"setting": "do_not_disturb"}, 0),
            "what is my default browser": (ossettings.READ, {"setting": "default_browser"}, 0),
            "what is the key repeat rate setting": (ossettings.READ, {"setting": "key_repeat_rate"}, 0),
            "set the icon theme to papirus light": (ossettings.SET, {"setting": "icon_theme", "value": "papirus light",
                                                                     "seen": "new"}, 2),
            "turn on do not disturb": (ossettings.SET, {"setting": "do_not_disturb", "value": "on", "seen": "new"}, 2),
            "turn dark mode off": (ossettings.SET, {"setting": "color_scheme", "value": "default", "seen": "new"}, 2),
            "set the screen blank time to ten minutes": (ossettings.SET, {"setting": "screen_blank",
                                                                          "value": "ten minutes", "seen": "new"}, 2),
            "undo the system setting": (ossettings.UNDO, {"entry": "new"}, 2),
        }
        for phrase, (name, arguments, tier) in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertEqual((found.capability, found.arguments), (name, arguments))
                self.assertEqual(tier_for(name, arguments, CAPABILITIES), tier)
        self.assertEqual(control_command("what is my theme").capability, "theme_status")  # type: ignore[union-attr]

    def test_grammar_phrases_are_in_the_grammar_and_their_words_in_the_small_model(self):
        from voice_os.parse import command_phrases

        grammar = set(command_phrases())
        for phrase in ossettings.PACK.phrases():
            self.assertIn(phrase, grammar)
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk is not installed")
        from voice_os.paths import COMMAND_MODEL

        if not (COMMAND_MODEL / "conf").is_dir():
            self.skipTest("the small command model is not present")
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(COMMAND_MODEL))
        words = {word for phrase in ossettings.PACK.phrases() for word in phrase.split()}
        self.assertEqual(sorted(word for word in words if model.vosk_model_find_word(word) < 0), [])


class RuntimeTests(unittest.TestCase):
    def test_turn_on_do_not_disturb_through_the_runtime_and_put_it_back(self):
        from tests.test_controls import _actor

        place = Place(self)
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        actor = _actor(desk)
        actor.runtime.home = place.home
        actor.runtime.nav_state_dir = place.state
        actor.runtime.os_settings_runner = place.tools
        actor.runtime.share_dirs = [place.share]
        said = actor.accept("turn on do not disturb")
        self.assertEqual(said, "Do not disturb (xfconf xfce4-notifyd /do-not-disturb) changes from off to on. Say undo "
                               "the system setting to put it back. Say approve to set do not disturb to true.")
        self.assertEqual(place.tools.writes(), [])
        said = actor.accept("approve")
        self.assertTrue(said.startswith("Do not disturb is now on; it was off."), said)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), (ossettings.SET, True))
        said = actor.accept("undo the system setting")
        self.assertTrue(said.endswith("Say approve to put the last system setting change back."), said)
        self.assertEqual(actor.accept("approve"), "Do not disturb is back to off.")
        self.assertEqual(place.tools.xfconf["xfce4-notifyd"]["/do-not-disturb"], "false")
        lines = (place.state / "os-settings.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["event"] for line in lines], ["intent", "done", "undone"])


if __name__ == "__main__":
    unittest.main()


class PresentationModeTests(unittest.TestCase):
    """Review of fb898c3: presentation mode stops the screensaver, so it is read but never changed by voice."""

    def test_presentation_mode_is_refused_before_anything_is_read_or_written(self):
        place = Place(self)
        ctx = place.ctx()
        said = ossettings.bind_set({"setting": "presentation_mode", "value": "on", "seen": "new"}, ctx)
        self.assertEqual(said, ossettings.NOT_BY_VOICE["presentation_mode"])
        self.assertEqual(place.tools.writes(), [])


class UnsureOutcomeTests(unittest.TestCase):
    """Review of fb898c3: a tool that applied the value and then timed out was journaled "failed", so Voice OS said
    "I changed nothing" and undo skipped the change and put back an older one."""

    def setUp(self) -> None:
        self.place = Place(self)
        self.tools = self.place.tools
        self.ctx = self.place.ctx()

    @with_grant("file_write")
    def test_applied_then_timed_out_is_done_when_the_read_back_shows_it(self):
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        real = self.tools.xfconf_query

        def applies_then_times_out(argv: tuple[str, ...]) -> tuple[int, str]:
            status, output = real(argv)
            return (124, "") if "-s" in argv else (status, output)

        self.tools.xfconf_query = applies_then_times_out  # type: ignore[method-assign]
        said = ossettings.run_set(dict(arguments), self.ctx)
        self.assertEqual(said, "Do not disturb is now on; it was off. Say undo the system setting to put it back.")
        entry = journal.latest(self.place.state / "os-settings.jsonl")
        assert entry is not None
        self.assertEqual(entry.state, "done")

    @with_grant("file_write")
    def test_an_unreadable_outcome_is_said_as_may_have_changed_and_never_undone_blindly(self):
        older = _bound({"setting": "notification_fade", "value": "off", "seen": "new"}, self.ctx)
        ossettings.run_set(dict(older), self.ctx)
        arguments = _bound({"setting": "do_not_disturb", "value": "on", "seen": "new"}, self.ctx)
        real = self.tools.xfconf_query
        state = {"after_set": False}

        def times_out_then_cannot_read(argv: tuple[str, ...]) -> tuple[int, str]:
            if "-s" in argv:
                state["after_set"] = True
                return 124, ""
            if state["after_set"]:
                return 124, ""
            return real(argv)

        self.tools.xfconf_query = times_out_then_cannot_read  # type: ignore[method-assign]
        said = ossettings.run_set(dict(arguments), self.ctx)
        self.assertTrue(said.startswith("Do not disturb may have changed"), said)
        self.assertNotIn("I changed nothing", said)
        entry = journal.latest(self.place.state / "os-settings.jsonl")
        assert entry is not None
        self.assertEqual((entry.state, entry.record["setting"]), ("intent", "do_not_disturb"))
        self.tools.xfconf_query = real  # type: ignore[method-assign]
        refusal = ossettings.bind_undo({"entry": "new"}, self.ctx)
        self.assertNotEqual(refusal, "", "undo must not skip the unsure change and put back the older one")
        self.assertEqual(self.tools.xfconf["xfce4-notifyd"]["/do-fadeout"], "false")
