"""The everyday setup by voice: research sites and searching them, folders on the desktop, and a coding agent in
VS Code with dictation into its message box. Fake desktops only; no browser, no VS Code, no network."""

from __future__ import annotations

import tempfile
import unittest
import urllib.parse
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from tests.test_dictation import Box
from tests.test_dictation import Desk as FieldDesk
from tests.test_dictation import _actor as field_actor
from tests.test_m1 import Desk
from voice_os.cancel import CancelToken
from voice_os.desktopitems import match_folder, spoken_form
from voice_os.parse import command_phrases, parse
from voice_os.ptt import Actor
from voice_os.research import SOURCES, search_match, search_target
from voice_os.sites import _HOSTS, resolve_site


class ResearchTests(unittest.TestCase):
    def test_every_research_site_is_a_fixed_https_page_with_names_in_the_grammar(self):
        grammar = command_phrases()
        for source in SOURCES:
            with self.subTest(source=source.key):
                address = urllib.parse.urlparse(source.url)
                self.assertEqual(address.scheme, "https")
                self.assertIn(address.hostname, _HOSTS)
                self.assertEqual(resolve_site(source.aliases[0]).key, source.key)
                self.assertIn(f"open {source.aliases[0]}", grammar)
        self.assertEqual(parse("open nvidia blog").target, "nvidia_blog")
        self.assertEqual(parse("open deep mind").target, "deepmind")

    def test_searching_a_site_is_a_duckduckgo_search_limited_to_its_domain(self):
        self.assertEqual(search_match("search deep mind for robot learning"), ("deepmind", "robot learning"))
        self.assertEqual(search_match("search the nvidia blog for isaac sim"), ("nvidia_blog", "isaac sim"))
        # Not a research site, or words that are not plain words: not this command.
        self.assertIsNone(search_match("search the web for robots"))
        self.assertIsNone(search_match("search deep mind for https://evil.example"))
        url, label, token = search_target("deepmind", "robot learning")
        self.assertEqual(url, "https://duckduckgo.com/?q=site%3Adeepmind.google+robot+learning")
        self.assertEqual(token, "site:deepmind.google robot learning at DuckDuckGo")
        self.assertEqual(label, "Search of Google DeepMind for robot learning")

    def test_open_a_site_then_search_it_then_the_results_are_the_web_results(self):
        desk = Desk()
        desk.add("firefox", "Mozilla Firefox")
        spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            spawned.append(tuple(argv))
            query = urllib.parse.parse_qs(urllib.parse.urlparse(argv[-1]).query).get("q", [""])[0]
            desk.windows[0]["title"] = (f"{query} at DuckDuckGo — Mozilla Firefox" if query
                                        else "Google DeepMind — Mozilla Firefox")
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        self.assertEqual(actor.accept("open deep mind"), "Google DeepMind is open.")
        self.assertEqual(spawned, [("firefox", "--new-tab", "https://deepmind.google/")])
        # The next words search that site.
        self.assertEqual(actor.accept("robot learning"), "Searching Google DeepMind for robot learning.")
        self.assertIn("site%3Adeepmind.google+robot+learning", spawned[-1][-1])
        self.assertEqual(actor.runtime.notes["last_search"], ("web", "site:deepmind.google robot learning"))
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertEqual(actor.accept("search nvidia blog for isaac sim"), "Searching NVIDIA Blog for isaac sim.")


class DesktopFolderTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        desktop = self.home / "Desktop"
        for name in ("Lab Projects", "Nafi_Job_GI", "OS", "OS-req-Claudi", "AIOS-main", "AIOS-main (2)", ".hidden"):
            (desktop / name).mkdir(parents=True)
        (desktop / "Install Handy.desktop").write_text("[Desktop Entry]\nExec=sh install.sh\n")
        self.folders = sorted(p for p in desktop.iterdir() if p.is_dir() and not p.name.startswith("."))

    def test_spoken_names_match_one_folder_or_say_which_ones(self):
        self.assertEqual(spoken_form("Nafi_Job_GI"), "nafi job gi")
        self.assertEqual(match_folder("lab projects", self.folders)[0].name, "Lab Projects")
        self.assertEqual(match_folder("nafi job g i", self.folders)[0].name, "Nafi_Job_GI")
        self.assertEqual(match_folder("o s", self.folders)[0].name, "OS")
        self.assertEqual(match_folder("aios main 2", self.folders)[0].name, "AIOS-main (2)")
        path, said = match_folder("aios", self.folders)
        self.assertIsNone(path)
        self.assertIn("AIOS-main, AIOS-main (2)", said)
        self.assertIsNone(match_folder("hidden", self.folders)[0])
        # A launcher is never a folder, so it is never run by name.
        self.assertIsNone(match_folder("install handy", self.folders)[0])

    def test_open_a_desktop_folder_by_name_and_list_the_desktop(self):
        desk = Desk()
        spawned: list[tuple[str, ...]] = []

        def spawn(argv):
            spawned.append(tuple(argv))
            desk.add("thunar", f"{Path(argv[-1]).name} - Thunar")
            return None

        actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
        actor.runtime.home = self.home
        said = actor.accept("what is on my desktop")
        self.assertTrue(said.startswith("On your desktop: 6 folders: AIOS-main, AIOS-main (2), Lab Projects"), said)
        self.assertIn("There is also 1 file or launcher; I do not open those by name.", said)
        self.assertTrue(said.endswith("Say, for example, open the AIOS-main folder on my desktop."), said)
        self.assertEqual(actor.accept("open the lab projects folder on my desktop"), "The folder Lab Projects is open.")
        self.assertEqual(spawned, [("thunar", str(self.home / "Desktop" / "Lab Projects"))])
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertIn("There is no folder called install handy",
                      actor.accept("open the install handy folder on my desktop"))
        self.assertEqual(len(spawned), 1)


class AgentDesk(FieldDesk):
    """VS Code with a file and an agent's message box. Claude Code's URI opens its tab (the title says so) with
    the cursor in the box; Ctrl+Alt+I moves the cursor to Copilot's box without a title change."""

    def __init__(self, *, installed: bool = True) -> None:
        super().__init__()
        self.file = Box("print(1)\n")
        self.chat = Box(chat=True)
        self.wid = self.add("com.microsoft.vscode com.microsoft.vscode", "parse.py - OS - Visual Studio Code",
                            [self.file, self.chat])
        self.raise_(self.add("python3 python3", "Voice OS"))
        self.installed = installed
        self.spawned: list[tuple[str, ...]] = []

    def windows_by_name(self, token):
        return [wid for wid, item in self.windows.items() if token in item["title"]]

    def type_text(self, text):
        raise AssertionError("nothing is typed into VS Code to open an agent")

    def spawn(self, argv):
        self.spawned.append(tuple(argv))
        if self.installed and argv[:2] == ("code", "--open-url") and "anthropic.claude-code" in argv[2]:
            self.windows[self.wid]["title"] = "Claude Code - OS - Visual Studio Code"
            self.windows[self.wid]["focus"] = 1
        return None

    def key(self, combo):
        if combo == "ctrl+alt+i":
            self.keys.append(combo)
            self.windows[self.wid]["focus"] = 1
            return
        super().key(combo)


class AgentTests(unittest.TestCase):
    def setUp(self):
        from voice_os import agents

        old = agents.OPEN_SECONDS
        agents.OPEN_SECONDS = 0.3
        self.addCleanup(setattr, agents, "OPEN_SECONDS", old)

    def test_an_agent_that_does_not_open_types_nothing(self):
        desk = AgentDesk(installed=False)
        actor = field_actor(desk, spawn=desk.spawn)
        said = actor.accept("open claude code")
        self.assertEqual(said, "Claude Code did not open in VS Code. Is its extension installed and signed in?")
        self.assertEqual(desk.spawned, [("code", "--open-url", "vscode://anthropic.claude-code/open")])
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.file.text, "print(1)\n")

    def test_open_claude_code_dictate_a_request_and_send_it_only_after_approve_submit(self):
        desk = AgentDesk()
        actor = field_actor(desk, spawn=desk.spawn)
        said = actor.accept("open claude code")
        self.assertEqual(said, "Claude Code is open in VS Code. Dictating to Claude Code. Say your request. "
                               "I will not press Enter; say send it when it is ready.")
        self.assertEqual(actor.accept("fix the failing test in the parser"), "Wrote that.")
        self.assertEqual(desk.chat.text, "Fix the failing test in the parser")
        self.assertEqual(desk.file.text, "print(1)\n")
        self.assertNotIn("Return", desk.keys)
        self.assertEqual(actor.accept("send it"), 'I will send "Fix the failing test in the parser" to Claude Code in '
                                                  "VS Code. Say approve submit to send the message in Claude Code.")
        self.assertEqual(desk.chat.enters, 0)
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertEqual(desk.chat.enters, 1)
        self.assertEqual(desk.chat.text, "")

    def test_a_side_panel_agent_asks_where_the_cursor_is_before_any_key(self):
        desk = AgentDesk()
        actor = field_actor(desk, spawn=desk.spawn)
        said = actor.accept("open copilot chat")
        self.assertEqual(said, "Copilot Chat is open in VS Code. Is the cursor in Copilot Chat's message box? Say yes or no.")
        self.assertEqual(desk.pastes, [])
        self.assertEqual(actor.mode_line(), "Waiting for yes or no about Copilot Chat's message box.")
        self.assertTrue(actor.accept("yes").startswith("Dictating to Copilot Chat."))
        self.assertEqual(actor.accept("explain this function"), "Wrote that.")
        self.assertEqual(desk.chat.text, "Explain this function")
        self.assertEqual(parse("open codex").extra, {"agent": "codex"})
        # "open claude" stays the Claude website.
        self.assertEqual(parse("open claude").name, "open_site")


if __name__ == "__main__":
    unittest.main()
