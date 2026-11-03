"""Installed apps from desktop entries (voice_os.appcatalog): which entries are offered, what a spoken name means,
every never rule, and the start with gtk-launch.

The entries are written to temporary folders, the programs are empty executable files on a temporary PATH, and
the desktop is a fake: nothing here reads this computer's menu or starts a program.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_dictation import Desk
from voice_os import appcatalog
from voice_os.appcatalog import (
    REMOTE,
    SESSION,
    SHARING,
    SYSTEM,
    Entry,
    choose,
    entry_dirs,
    heard_name,
    launch,
    load_entries,
    name_ok,
    never_reason,
    refusal,
    run_open_installed_app,
    verify_launch,
    wm_classes,
)
from voice_os.cancel import CancelToken

XFCE = frozenset({"xfce"})


class Menu:
    """A home folder, a system applications folder and a bin folder on PATH, all temporary."""

    def __init__(self, test: unittest.TestCase) -> None:
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.system = self.root / "share" / "applications"
        self.user = self.home / ".local" / "share" / "applications"
        for path in (self.bin, self.system, self.user):
            path.mkdir(parents=True)
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin), "XDG_CURRENT_DESKTOP": "XFCE"})
        patcher.start()
        test.addCleanup(patcher.stop)

    def program(self, name: str, folder: Path | None = None) -> Path:
        path = (folder or self.bin) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
        path.chmod(0o755)
        return path

    def entry(self, desktop_id: str, folder: Path | None = None, **fields: str) -> Path:
        """Write <id>.desktop; ``Name`` and ``Exec`` are required by the caller, ``Type`` defaults to Application."""
        lines = ["[Desktop Entry]", f"Type={fields.pop('Type', 'Application')}"]
        lines += [f"{key}={value}" for key, value in fields.items()]
        path = (folder or self.system) / f"{desktop_id}.desktop"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def dirs(self) -> tuple[Path, ...]:
        return (self.user, self.system)

    def entries(self) -> list[Entry]:
        return load_entries(self.dirs(), XFCE)

    def app(self, desktop_id: str) -> Entry:
        return next(entry for entry in self.entries() if entry.desktop_id == desktop_id)


def _usual(menu: Menu) -> None:
    """Apps like this laptop's: MATE Calculator, Atril, Ristretto, GIMP, LibreOffice Writer and Calc, Kdenlive."""
    for name in ("mate-calc", "atril", "ristretto", "gimp-3.2", "libreoffice", "kdenlive"):
        menu.program(name)
    menu.entry("mate-calc", Name="MATE Calculator", GenericName="Calculator", Exec="mate-calc",
               Categories="GTK;Utility;Calculator;")
    menu.entry("atril", Name="Atril Document Viewer", GenericName="Document Viewer", Exec="atril %U",
               TryExec="atril", Categories="GTK;Office;Viewer;")
    menu.entry("org.xfce.ristretto", Name="Ristretto Image Viewer", GenericName="Image Viewer", Exec="ristretto %U",
               Categories="GTK;Graphics;Viewer;", Keywords="photo;picture;")
    menu.entry("gimp", Name="GNU Image Manipulation Program", GenericName="Image Editor", Exec="gimp-3.2 %U",
               TryExec="gimp-3.2", StartupWMClass="gimp", Categories="Graphics;2DGraphics;RasterGraphics;GTK;",
               Keywords="GIMP;graphic;design;illustration;painting;photo;")
    menu.entry("libreoffice-writer", Name="LibreOffice Writer", GenericName="Word Processor",
               Exec="libreoffice --writer %U", StartupWMClass="libreoffice-writer", Categories="Office;WordProcessor;")
    menu.entry("libreoffice-calc", Name="LibreOffice Calc", GenericName="Spreadsheet", Exec="libreoffice --calc %U",
               StartupWMClass="libreoffice-calc", Categories="Office;Spreadsheet;")
    menu.entry("kdenlive_kdenlive", Name="Kdenlive", GenericName="Video Editor", Exec="kdenlive %F",
               StartupWMClass="kdenlive", Categories="Qt;KDE;AudioVideo;AudioVideoEditing;")


class MenuTests(unittest.TestCase):
    def test_the_folders_are_gtk_launchs_own_in_its_order(self):
        home = Path("/home/someone")
        self.assertEqual(entry_dirs(home, {}), (home / ".local/share/applications",
                                                Path("/usr/local/share/applications"), Path("/usr/share/applications")))
        environ = {"XDG_DATA_HOME": "/data/home", "XDG_DATA_DIRS": "/usr/share/xubuntu:relative:/usr/share:/usr/share"}
        self.assertEqual(entry_dirs(home, environ), (Path("/data/home/applications"),
                                                     Path("/usr/share/xubuntu/applications"),
                                                     Path("/usr/share/applications")))

    def test_only_entries_the_menu_offers_and_whose_program_is_installed(self):
        menu = Menu(self)
        menu.program("shown")
        menu.entry("shown", Name="Shown", Exec="shown %U")
        menu.entry("nodisplay", Name="No Display", Exec="shown", NoDisplay="true")
        menu.entry("hidden", Name="Hidden", Exec="shown", Hidden="true")
        menu.entry("gnome-only", Name="Gnome Only", Exec="shown", OnlyShowIn="GNOME;")
        menu.entry("xfce-only", Name="Xfce Only", Exec="shown", OnlyShowIn="XFCE;")
        menu.entry("not-xfce", Name="Not Xfce", Exec="shown", NotShowIn="XFCE;")
        menu.entry("tryexec-missing", Name="Try Missing", Exec="shown", TryExec="no-such-program")
        menu.entry("exec-missing", Name="Exec Missing", Exec="no-such-program")
        menu.entry("link", Name="A Link", Exec="shown", Type="Link")
        menu.entry("-option", Name="An Option", Exec="shown")
        (menu.system / "nameless.desktop").write_text("[Desktop Entry]\nType=Application\nExec=shown\n")
        # An entry in a subfolder has the folder in its id: kde/sub.desktop is "kde-sub".
        menu.entry("sub", menu.system / "kde", Name="Sub", Exec="shown")
        self.assertEqual(sorted(entry.desktop_id for entry in menu.entries()), ["kde-sub", "shown", "xfce-only"])
        # Another desktop's session offers its own entries.
        self.assertIn("gnome-only", [entry.desktop_id for entry in load_entries(menu.dirs(), frozenset({"gnome"}))])

    def test_a_users_own_entry_hides_the_system_one_even_when_it_hides_the_app(self):
        menu = Menu(self)
        menu.program("editor")
        menu.entry("editor", Name="System Editor", Exec="editor")
        menu.entry("editor", menu.user, Name="My Editor", Exec="editor")
        self.assertEqual([entry.name for entry in menu.entries()], ["My Editor"])
        menu.entry("editor", menu.user, Name="My Editor", Exec="editor", NoDisplay="true")
        self.assertEqual(menu.entries(), [])

    def test_the_apps_own_name_in_its_id(self):
        from voice_os.appcatalog import _id_name

        cases = {"org.xfce.ristretto": "ristretto", "org.gnome.Rhythmbox3": "Rhythmbox", "kdenlive_kdenlive": "kdenlive",
                 "firmware-updater_firmware-updater-app": "firmware-updater-app", "display-im7.q16": "display-im7.q16",
                 "mate-calc": "mate-calc"}
        for desktop_id, name in cases.items():
            self.assertEqual(_id_name(desktop_id), name, desktop_id)

    def test_a_key_given_twice_is_read_as_gtk_launch_reads_it(self):
        # GLib's key files keep a key's last value, also from a second [Desktop Entry] group (checked with
        # GLib.KeyFile and Gio.DesktopAppInfo on 2026-11-02): the program checked must be the one gtk-launch runs.
        menu = Menu(self)
        for name in ("notes", "xterm", "htop"):
            menu.program(name)
        (menu.system / "notes.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Notes\nExec=notes\nExec=xterm\n", encoding="utf-8")
        (menu.system / "board.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Board\nExec=htop\nTerminal=false\nTerminal=true\n",
            encoding="utf-8")
        (menu.system / "pad.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Pad\nExec=notes\n\n[Desktop Action new]\nName=New\nExec=notes\n"
            "\n[Desktop Entry]\nExec=xterm\n", encoding="utf-8")
        offered = {entry.desktop_id: entry for entry in menu.entries()}
        self.assertEqual((offered["notes"].program, offered["pad"].program), ("xterm", "xterm"))
        self.assertTrue(offered["board"].terminal)
        for desktop_id in ("notes", "pad", "board"):
            with self.subTest(entry=desktop_id):
                self.assertNotEqual(refusal(offered[desktop_id], menu.home), "")
                self.assertIsNone(choose(offered[desktop_id].name, [offered[desktop_id]], menu.home).entry)

    def test_a_true_written_as_one_is_true_as_gtk_launch_reads_it(self):
        # GLib's key files read "1" as true too (GLib.KeyFile and Gio.DesktopAppInfo, checked read only on
        # 2026-11-02): Terminal=1 starts the program in a terminal, NoDisplay=1 and Hidden=1 hide the entry.
        menu = Menu(self)
        menu.program("htop")
        menu.entry("board", Name="Board", Exec="htop", Terminal="1")
        menu.entry("nodisplay", Name="Not Shown", Exec="htop", NoDisplay="1")
        menu.entry("hidden", Name="Hidden", Exec="htop", Hidden=" 1 ")
        offered = {entry.desktop_id: entry for entry in menu.entries()}
        self.assertEqual(sorted(offered), ["board"])
        self.assertEqual(refusal(offered["board"], menu.home), "Board runs in a terminal, and I never type into a terminal.")
        self.assertIsNone(choose("board", [offered["board"]], menu.home).entry)

    def test_exec_field_codes_and_env_are_not_the_program(self):
        entry = Entry("x", "X", exec_line="env GDK_BACKEND=x11 /usr/bin/thing --new %U %%done")
        self.assertEqual(entry.program, "/usr/bin/thing")
        self.assertEqual(entry.argv, ["env", "GDK_BACKEND=x11", "/usr/bin/thing", "--new", "%done"])
        self.assertEqual(Entry("x", "X", exec_line='broken "quote').argv, [])


class NameTests(unittest.TestCase):
    def setUp(self):
        self.menu = Menu(self)
        _usual(self.menu)
        self.entries = self.menu.entries()

    def _chosen(self, name: str) -> str:
        choice = choose(name, self.entries, self.menu.home)
        return choice.entry.desktop_id if choice.entry is not None else choice.said

    def test_a_name_is_the_entrys_name_its_kind_or_its_program(self):
        self.assertEqual(self._chosen("calculator"), "mate-calc")
        self.assertEqual(self._chosen("mate calculator"), "mate-calc")
        self.assertEqual(self._chosen("document viewer"), "atril")
        self.assertEqual(self._chosen("atril"), "atril")
        self.assertEqual(self._chosen("image viewer"), "org.xfce.ristretto")
        self.assertEqual(self._chosen("ristretto"), "org.xfce.ristretto")
        self.assertEqual(self._chosen("gimp"), "gimp")
        self.assertEqual(self._chosen("image editor"), "gimp")
        # "LibreOffice Writer" is also heard as "libre office writer", and without the maker's name.
        self.assertEqual(self._chosen("libre office writer"), "libreoffice-writer")
        self.assertEqual(self._chosen("libreoffice writer"), "libreoffice-writer")
        self.assertEqual(self._chosen("writer"), "libreoffice-writer")
        self.assertEqual(self._chosen("spreadsheet"), "libreoffice-calc")
        self.assertEqual(self._chosen("kdenlive"), "kdenlive_kdenlive")
        self.assertEqual(self._chosen("the gimp app"), "gimp")
        self.assertEqual(heard_name("the Gimp app"), "gimp")

    def test_an_unknown_name_is_nothing_and_an_equal_match_says_the_names(self):
        self.assertEqual(choose("lichess", self.entries, self.menu.home).said, "")
        self.assertIsNone(choose("lichess", self.entries, self.menu.home).entry)
        self.assertEqual(self._chosen("photo"), "Several apps match photo: GNU Image Manipulation Program, "
                                                "Ristretto Image Viewer. Say the whole name.")

    def test_the_same_app_from_a_package_and_a_snap_is_one_app(self):
        menu = Menu(self)
        menu.program("thunderbird")
        menu.entry("thunderbird", Name="Thunderbird Mail", Exec="thunderbird %u")
        menu.entry("thunderbird_thunderbird", Name="Thunderbird Mail", Exec="thunderbird %u")
        choice = choose("thunderbird", menu.entries(), menu.home)
        self.assertEqual(choice.entry.desktop_id if choice.entry else choice.said, "thunderbird")

    def test_a_flatpak_is_named_by_its_id_not_by_flatpak(self):
        menu = Menu(self)
        menu.program("flatpak")
        menu.entry("org.example.Drawing", Name="Drawing", Exec="flatpak run --branch=stable org.example.Drawing @@u %U @@")
        entries = menu.entries()
        self.assertEqual(choose("drawing", entries, menu.home).entry.desktop_id, "org.example.Drawing")
        self.assertIsNone(choose("flatpak", entries, menu.home).entry)
        self.assertEqual(wm_classes(entries[0]), ("org.example.Drawing", "Drawing"))


class NeverTests(unittest.TestCase):
    def test_never_names_are_refused_from_the_name_alone(self):
        cases = {
            REMOTE: ("anydesk", "any desk", "team viewer", "remmina", "x11vnc", "vnc viewer", "tiger vnc", "rust desk",
                     "remote desktop"),
            SHARING: ("transmission", "qbittorrent", "q bit torrent", "deluge", "syncthing", "torrents"),
            SYSTEM: ("synaptic", "gparted", "software updater", "update manager", "firmware updater", "snap store",
                     "app center", "disks", "disk utility", "xkill", "settings", "system settings", "control panel",
                     "package manager"),
            SESSION: ("log out", "logout", "shut down", "power off", "reboot", "lock screen", "suspend"),
        }
        for reason, names in cases.items():
            for name in names:
                with self.subTest(name=name):
                    self.assertEqual(never_reason(name), reason)
        for name in ("calculator", "gimp", "lichess", "stack overflow", "document viewer", "kdenlive", "thunderbird"):
            with self.subTest(name=name):
                self.assertEqual(never_reason(name), "")

    def test_every_rule_on_installed_entries(self):
        menu = Menu(self)
        home_bin = menu.home / ".local" / "bin"
        for name in ("remote-viewer", "anydesk", "fragments", "transmission-gtk", "pkexec", "sudo", "gksu",
                     "synaptic-pkexec", "xterm", "xfce4-session-logout", "sh", "python3", "xdg-open", "wine",
                     "xfburn", "gnome-disks", "snap-store", "firmware-updater", "mousepad", "exo-open", "fine",
                     "gnome-control-center", "gdebi-gtk", "htop", "xkill", "lab-tool"):
            menu.program(name)
        menu.program("stage", home_bin)
        appimage = menu.program("Tool.AppImage", menu.root / "opt")
        cases = {
            "remote": (dict(Name="Remote Viewer", Exec="remote-viewer", Categories="Network;RemoteAccess;"),
                       "Remote Viewer gives remote control of this computer. I never start remote access by voice."),
            "anydesk": (dict(Name="AnyDesk", Exec="anydesk", Categories="Network;"),
                        "AnyDesk gives remote control of this computer. I never start remote access by voice."),
            "p2p": (dict(Name="Fragments", Exec="fragments", Categories="Network;FileTransfer;P2P;"),
                    "Fragments shares files peer to peer. I do not start file sharing by voice."),
            "torrent": (dict(Name="Transmission", GenericName="BitTorrent Client", Exec="transmission-gtk %U"),
                        "Transmission shares files peer to peer. I do not start file sharing by voice."),
            "pkexec": (dict(Name="Partition Helper", Exec="pkexec /usr/bin/helper"),
                       "Partition Helper asks for administrator rights. I never start that by voice."),
            "sudo": (dict(Name="Root Thing", Exec="sudo thing"),
                     "Root Thing asks for administrator rights. I never start that by voice."),
            "gksu": (dict(Name="Old Root", Exec="gksu thing"),
                     "Old Root asks for administrator rights. I never start that by voice."),
            "synaptic": (dict(Name="Synaptic", Exec="synaptic-pkexec", Categories="System;PackageManager;"),
                         "Synaptic asks for administrator rights. I never start that by voice."),
            "home": (dict(Name="Stage", Exec=f"{home_bin / 'stage'} code"),
                     "Stage runs a program from your home folder, like the launchers on your desktop. "
                     "I do not start those by voice."),
            "home-file": (dict(Name="Fine Opener", Exec=f"fine {menu.home / 'Desktop' / 'run.sh'}"),
                          "Fine Opener runs a program from your home folder, like the launchers on your desktop. "
                          "I do not start those by voice."),
            "xterm": (dict(Name="XTerm", Exec="xterm", Categories="System;TerminalEmulator;"),
                      "The only terminal I open is my own: say open terminal. I never type into it."),
            "terminal-app": (dict(Name="Htop", Exec="htop", Terminal="true", Categories="Monitor;"),
                             "Htop runs in a terminal, and I never type into a terminal."),
            "logout": (dict(Name="Log Out", Exec="xfce4-session-logout"),
                       "Log Out ends or locks the session. I will not do that by voice."),
            "xkill": (dict(Name="Kill a Window", Exec="xkill"),
                      "Kill a Window ends or locks the session. I will not do that by voice."),
            "shell": (dict(Name="Shell Thing", Exec="sh -c 'thing'"),
                      "Shell Thing runs other programs or scripts. I do not start it by voice."),
            "python": (dict(Name="Py Tool", Exec="python3 /usr/share/tool/main.py"),
                       "Py Tool runs other programs or scripts. I do not start it by voice."),
            "opener": (dict(Name="Opener", Exec="xdg-open https://example.org"),
                       "Opener runs other programs or scripts. I do not start it by voice."),
            "wine": (dict(Name="Windows Game", Exec="wine game.exe"),
                     "Windows Game runs other programs or scripts. I do not start it by voice."),
            "appimage": (dict(Name="Tool", Exec=str(appimage)),
                         "Tool runs other programs or scripts. I do not start it by voice."),
            "burn": (dict(Name="Xfburn", Exec="xfburn", Categories="AudioVideo;DiscBurning;"),
                     "Xfburn writes to discs. I do not start disk tools by voice."),
            "disks": (dict(Name="Disks", Exec="gnome-disks", Categories="GTK;Utility;"),
                      "Disks is a system or settings tool. I do not start those by voice; open it from the menu "
                      "yourself."),
            "store": (dict(Name="App Center", Exec="snap-store", Categories="Utility;"),
                      "App Center is a system or settings tool. I do not start those by voice; open it from the menu "
                      "yourself."),
            "firmware": (dict(Name="Firmware Updater", Exec="firmware-updater", Categories="Utility;"),
                         "Firmware Updater is a system or settings tool. I do not start those by voice; open it from "
                         "the menu yourself."),
            "settings": (dict(Name="Control Center", Exec="gnome-control-center", Categories="GNOME;Settings;"),
                         "Control Center is a system or settings tool. I do not start those by voice; open it from "
                         "the menu yourself."),
            "system": (dict(Name="Package Installer", Exec="gdebi-gtk", Categories="System;"),
                       "Package Installer is a system or settings tool. I do not start those by voice; open it from "
                       "the menu yourself."),
            "lab": (dict(Name="Lab Tool", Exec="lab-tool", Categories="Security;"),
                    "Lab Tool is a system or settings tool. I do not start those by voice; open it from the menu "
                    "yourself."),
            "mousepad": (dict(Name="Mousepad", Exec="mousepad %U"), "Mousepad opens as Mousepad: say open mousepad."),
            "browser": (dict(Name="Web Browser", Exec="exo-open --launch WebBrowser %u"), "Say open firefox."),
            "files": (dict(Name="File Manager", Exec="exo-open --launch FileManager %u"), "Say open files."),
        }
        for desktop_id, (fields, _said) in cases.items():
            menu.entry(desktop_id, **fields)
        offered = {entry.desktop_id: entry for entry in menu.entries()}
        for desktop_id, (_fields, said) in cases.items():
            with self.subTest(entry=desktop_id):
                self.assertEqual(refusal(offered[desktop_id], menu.home), said)
                # A refused app is never chosen: its reason is said instead.
                self.assertIsNone(choose(offered[desktop_id].name, [offered[desktop_id]], menu.home).entry)

    def test_a_wrapper_does_not_hide_the_terminal_shell_or_root_rights_it_starts(self):
        # gtk-launch runs the whole Exec line: a wrapper first, then the program named after it.
        menu = Menu(self)
        for name in ("nice", "timeout", "firejail", "systemd-run", "dbus-launch", "stdbuf", "xdg-su", "su-to-root",
                     "flatpak", "xterm", "bash", "synaptic", "xfce4-session-logout"):
            menu.program(name)
        terminal = "The only terminal I open is my own: say open terminal. I never type into it."
        cases = {
            "nice": ("nice xterm", terminal),
            "systemd": ("systemd-run --user xterm", terminal),
            "dbus": ("dbus-launch xterm", terminal),
            "jail": ("firejail --noprofile xterm", terminal),
            "timeout": ("timeout 600 bash", "Notes timeout runs other programs or scripts. I do not start it by voice."),
            "stdbuf": ("stdbuf -o0 bash", "Notes stdbuf runs other programs or scripts. I do not start it by voice."),
            "wrapped": ("nice -n 5 /usr/bin/thing", "Notes wrapped runs other programs or scripts. I do not start it "
                                                    "by voice."),
            "flatpak": ("flatpak run --command=bash org.example.Tool",
                        "Notes flatpak runs other programs or scripts. I do not start it by voice."),
            "logout": ("nice xfce4-session-logout", "Notes logout ends or locks the session. I will not do that by voice."),
            "xdgsu": ("xdg-su -c synaptic", "Notes xdgsu asks for administrator rights. I never start that by voice."),
            "toroot": ("su-to-root -X -c synaptic",
                       "Notes toroot asks for administrator rights. I never start that by voice."),
        }
        for desktop_id, (exec_line, _said) in cases.items():
            menu.entry(desktop_id, Name=f"Notes {desktop_id}", Exec=exec_line, Categories="Utility;")
        offered = {entry.desktop_id: entry for entry in menu.entries()}
        for desktop_id, (exec_line, said) in cases.items():
            with self.subTest(exec_line=exec_line):
                self.assertEqual(refusal(offered[desktop_id], menu.home), said)
                self.assertIsNone(choose(f"notes {desktop_id}", [offered[desktop_id]], menu.home).entry)
        # A Flatpak's own command is its app: the export of an ordinary app still starts.
        menu.entry("org.example.Chat", Name="Chat Client", Categories="Network;",
                   Exec="flatpak run --branch=stable --command=hexchat --file-forwarding org.example.Chat @@u %U @@")
        self.assertEqual(refusal(menu.app("org.example.Chat"), menu.home), "")

    def test_an_ordinary_app_has_no_reason(self):
        menu = Menu(self)
        _usual(menu)
        for entry in menu.entries():
            with self.subTest(entry=entry.desktop_id):
                self.assertEqual(refusal(entry, menu.home), "")

    def test_names_are_plain_spoken_words(self):
        for name in ("calculator", "libre office writer", "a b c d"):
            self.assertTrue(name_ok({"name": name}), name)
        for arguments in ({"name": "/usr/bin/xterm"}, {"name": "--help"}, {"name": "a b c d e"}, {"name": ""},
                          {"name": "Gimp"}, {"name": "calc", "id": "x"}, {}):
            self.assertFalse(name_ok(arguments), arguments)


class Context:
    """What appcatalog needs of voice_os.runtime.Runtime."""

    def __init__(self, desk: Desk, menu: Menu, spawn, *, free_mib: int = 4000) -> None:
        self.desktop = desk
        self.notes: dict = {}
        self.cancel = CancelToken()
        self.dry_run = False
        self.spawn = spawn
        self.home = menu.home
        self.application_dirs = menu.dirs()
        self.proc = menu.root / f"proc-{free_mib}"
        self.proc.mkdir(exist_ok=True)
        (self.proc / "meminfo").write_text(
            f"MemTotal:        7792284 kB\nMemAvailable:    {free_mib * 1024} kB\n"
            f"SwapTotal:       {11 * 1024 * 1024} kB\nSwapFree:        {300 * 1024} kB\n", encoding="ascii")


class LaunchTests(unittest.TestCase):
    def setUp(self):
        self.menu = Menu(self)
        _usual(self.menu)
        self.desk = Desk()
        self.panel = self.desk.add("voice-os voice-os", "Voice OS")
        self.desk.activate(self.panel)
        self.spawned: list[tuple[str, ...]] = []
        self.opens: dict[str, tuple[str, str]] = {
            "mate-calc": ("mate-calc Mate-calc", "Calculator"),
            "gimp": ("gimp Gimp", "GNU Image Manipulation Program"),
            "libreoffice-writer": ("libreoffice libreoffice-writer", "Untitled 1 - LibreOffice Writer"),
        }

    def spawn(self, argv):
        self.spawned.append(tuple(argv))
        shown = self.opens.get(argv[-1])
        if shown is not None:
            self.desk.add(*shown)

    def context(self, **kwargs) -> Context:
        return Context(self.desk, self.menu, self.spawn, **kwargs)

    def test_gtk_launch_gets_the_id_alone_and_the_apps_window_is_checked_in_front(self):
        ctx = self.context()
        said = run_open_installed_app({"name": "calculator"}, ctx)
        self.assertEqual(said, "MATE Calculator is open.")
        self.assertEqual(self.spawned, [("gtk-launch", "mate-calc")])
        self.assertEqual(verify_launch({"name": "calculator"}, ctx, said), (True, "active Calculator (mate-calc)"))
        # Another window in front afterwards: the check fails, it does not trust what run said.
        self.desk.activate(self.panel)
        self.assertEqual(verify_launch({"name": "calculator"}, ctx, said), (False, "the app's window is not in front"))

    def test_an_open_window_of_the_app_is_brought_forward_and_nothing_starts(self):
        wid = self.desk.add("gimp Gimp", "GNU Image Manipulation Program")
        self.desk.activate(self.panel)
        ctx = self.context()
        self.assertEqual(run_open_installed_app({"name": "gimp"}, ctx), "GNU Image Manipulation Program is open.")
        self.assertEqual(self.spawned, [])
        self.assertEqual(self.desk.active, wid)

    def test_a_window_whose_class_only_contains_the_name_is_not_the_app(self):
        # A search by class matches parts of names, as xdotool's does: "calc" finds MATE Calculator's window.
        self.menu.program("calc")
        self.menu.entry("calc", Name="Calc", Exec="calc")
        mate = self.desk.add("mate-calc Mate-calc", "Calculator")
        self.assertEqual(self.desk.windows_by_class("calc"), [mate])
        self.opens["calc"] = ("calc Calc", "Calc")
        ctx = self.context()
        said = run_open_installed_app({"name": "calc"}, ctx)
        self.assertEqual(said, "Calc is open.")
        self.assertEqual(self.spawned, [("gtk-launch", "calc")])
        self.assertEqual(self.desk.active_window().title, "Calc")
        self.assertTrue(verify_launch({}, ctx, said)[0])

    def test_writer_is_not_mistaken_for_an_open_calc_of_the_same_program(self):
        calc = self.desk.add("libreoffice libreoffice-calc", "Budget - LibreOffice Calc")
        self.desk.activate(calc)
        ctx = self.context()
        said = run_open_installed_app({"name": "libre office writer"}, ctx)
        self.assertEqual(said, "LibreOffice Writer is open.")
        self.assertEqual(self.spawned, [("gtk-launch", "libreoffice-writer")])
        self.assertIn("Writer", self.desk.active_window().title)
        self.assertTrue(verify_launch({}, ctx, said)[0])

    def test_no_window_of_the_app_means_it_did_not_open(self):
        self.opens.clear()
        ctx = self.context()
        with mock.patch.object(appcatalog, "START_SECONDS", 0.3):
            said = run_open_installed_app({"name": "document viewer"}, ctx)
        self.assertEqual(said, "Atril Document Viewer did not open.")
        self.assertEqual(self.spawned, [("gtk-launch", "atril")])
        self.assertEqual(verify_launch({}, ctx, said), (False, said))

    def test_a_start_is_refused_while_memory_and_swap_are_nearly_used_up(self):
        ctx = self.context(free_mib=900)
        said = run_open_installed_app({"name": "gimp"}, ctx)
        self.assertTrue(said.startswith("I did not open GNU Image Manipulation Program: it needs about 400 MB and "
                                        "only 900 MB of memory is free"), said)
        self.assertEqual(self.spawned, [])
        # An app that is already open is still brought forward: nothing new starts.
        self.desk.add("gimp Gimp", "GNU Image Manipulation Program")
        self.assertEqual(run_open_installed_app({"name": "gimp"}, ctx), "GNU Image Manipulation Program is open.")

    def test_never_names_unknown_names_and_dry_runs_start_nothing(self):
        ctx = self.context()
        self.assertEqual(run_open_installed_app({"name": "anydesk"}, ctx), REMOTE)
        self.assertEqual(run_open_installed_app({"name": "door"}, ctx), "There is no app called door on this computer.")
        ctx.dry_run = True
        self.assertEqual(launch(self.menu.app("mate-calc"), ctx), "MATE Calculator would be opened.")
        self.assertEqual(self.spawned, [])

    def test_the_window_classes_come_from_the_entry(self):
        self.assertEqual(wm_classes(self.menu.app("gimp")), ("gimp",))
        self.assertEqual(wm_classes(self.menu.app("kdenlive_kdenlive")), ("kdenlive", "kdenlive_kdenlive"))
        self.assertEqual(wm_classes(self.menu.app("org.xfce.ristretto")), ("ristretto", "org.xfce.ristretto"))


if __name__ == "__main__":
    unittest.main()
