"""Where am I (voice_os.context): titles, the parts of VS Code and Firefox from OCR words, what is said, and that
nothing read reaches the audit log. Fake desktops and screens only; the VS Code words are the three reads of a
real window kept in tests/fixtures/vscode-window.tsv (page 1 the whole window, page 2 its side bar read alone at
twice the size, page 3 its status bar at three times; editor text and chat left out)."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os import context
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken, Cancelled
from voice_os.files import ApprovedRoot, FileLibrary
from voice_os.screen import Word, read_tsv

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CODE_TITLE = "Bash tool output (7bbrg8) - OS - Visual Studio Code"
# Where code_regions puts the side bar and the status bar in the fixture's window.
SIDE_BOX = (62, 48, 359, 953)
STATUS_BOX = (0, 1001, 1920, 31)


def _passes() -> dict[str, list[Word]]:
    header, *rows = (FIXTURES / "vscode-window.tsv").read_text(encoding="utf-8").splitlines()
    return {page: read_tsv("\n".join([header, *(row for row in rows if row.split("\t")[1] == page)]))
            for page in ("1", "2", "3")}


PASSES = _passes()


def _line(text: str, left: int, top: int, *, line: int, height: int = 12, conf: float = 95) -> list[Word]:
    """Words of one OCR line, 7 px a letter and 6 px apart."""
    words, x = [], left
    for part in text.split():
        words.append(Word(part, x, top, 7 * len(part), height, conf, (line, 1, 1)))
        x += 7 * len(part) + 6
    return words


class Desk:
    """Windows in stacking order, the front one last. Any call other than these reads is recorded."""

    def __init__(self) -> None:
        self.windows: dict[int, dict[str, object]] = {}
        self.order: list[int] = []
        self.touched: list[str] = []

    def add(self, cls: str, title: str, *, kind: str = "normal", geometry=(0, 48, 1920, 1032)) -> int:
        wid = 100 + len(self.order)
        self.windows[wid] = {"cls": cls, "title": title, "kind": kind, "geometry": geometry}
        self.order.append(wid)
        return wid

    def stacking(self):
        return list(self.order)

    def title(self, wid):
        return self.windows[wid]["title"]

    def wm_class(self, wid):
        return self.windows[wid]["cls"]

    def window_kind(self, wid):
        return self.windows[wid]["kind"]

    def viewable(self, wid):
        return True

    def geometry(self, wid):
        return self.windows[wid]["geometry"]

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        self.touched.append(name)
        return lambda *args, **kwargs: None


class Screen:
    """Words for the whole window, and for a part read alone by the page segmentation asked for (4 the side bar,
    7 the status bar)."""

    def __init__(self, whole=(), parts=None, on_read=None) -> None:
        self.whole = list(whole)
        self.parts = parts or {}
        self.calls: list[tuple[object, ...]] = []
        self.on_read = on_read

    def words_private(self, wid):
        self.calls.append(("window", wid))
        if self.on_read is not None:
            self.on_read()
        return list(self.whole)

    def region_words(self, wid, box, *, scale, psm):
        self.calls.append(("part", wid, tuple(box), scale, psm))
        return list(self.parts.get(psm, []))


def _code_screen(**kwargs) -> Screen:
    return Screen(PASSES["1"], {4: PASSES["2"], 7: PASSES["3"]}, **kwargs)


def _library(folder: Path, branch: str = "main") -> FileLibrary:
    root = folder / "OS"
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    return FileLibrary((ApprovedRoot("voice-os", root),))


class Ctx:
    def __init__(self, desk: Desk, screen: Screen | None = None, files: FileLibrary | None = None) -> None:
        self.desktop = desk
        self.screen = screen
        self.files = files
        self.notes: dict[str, object] = {}
        self.cancel = CancelToken()


def _firefox_words(address: str, *, page: list[Word] | None = None) -> list[Word]:
    """Snap Firefox: two tabs with close marks and a "+" in the first 45 px, the address below, then the page."""
    tabs = _line("cats - YouTube x", 12, 14, line=1) + _line("Kalman filter - Wikipedia x", 260, 14, line=1)
    tabs += _line("+", 520, 14, line=1)
    toolbar = _line(address, 150, 60, line=2)
    return tabs + toolbar + (page or [])


class TitleTests(unittest.TestCase):
    def test_vs_code_titles(self):
        cases = {
            "● parse.py - OS - Visual Studio Code": ("file", "parse.py", "OS", True),
            "Claude Code - OS - Visual Studio Code": ("agent", "Claude Code", "OS", False),
            CODE_TITLE: ("tool output", "Bash tool output", "OS", False),
            "Welcome - OS - Visual Studio Code": ("welcome", "Welcome", "OS", False),
            "Settings - OS - Visual Studio Code": ("settings", "Settings", "OS", False),
            "Keyboard Shortcuts - Visual Studio Code": ("shortcuts", "Keyboard Shortcuts", "", False),
            "Extension: Python - OS - Visual Studio Code": ("extension", "Python", "OS", False),
            "parse.py (Working Tree) - OS - Visual Studio Code": ("diff", "parse.py", "OS", False),
            "Untitled-1 - Visual Studio Code": ("untitled", "Untitled-1", "", False),
            "zsh - OS - Visual Studio Code": ("terminal", "zsh", "OS", False),
            "OS - Visual Studio Code": ("", "", "OS", False),
            "notes.md - Visual Studio Code": ("file", "notes.md", "", False),
            "Visual Studio Code": ("", "", "", False),
        }
        for title, (view, name, workspace, unsaved) in cases.items():
            with self.subTest(title=title):
                parts = context.code_title(title)
                self.assertEqual((parts.view, parts.name, parts.workspace, parts.unsaved), (view, name, workspace, unsaved))

    def test_firefox_titles(self):
        ff = " — Original profile — Mozilla Firefox"
        cases = [
            ("Mozilla Firefox", "", "", ("new tab", "", "", "")),
            ("YouTube" + ff, "", "", ("home", "YouTube", "", "")),
            ("cats - YouTube" + ff, "youtube.com/results?search_query=cats", "", ("search", "YouTube", "cats", "cats")),
            ("cats - YouTube" + ff, "youtube.com/watch?v=abc", "cats", ("watch", "YouTube", "cats", "")),
            ("cats - YouTube" + ff, "", "cats", ("search", "YouTube", "cats", "cats")),
            ("(3) cats - YouTube" + ff, "", "", ("watch", "YouTube", "cats", "")),
            ("GitHub - ahmaddroobi99/voice-os: A voice-first layer" + ff, "", "",
             ("repository", "GitHub", "", "ahmaddroobi99/voice-os")),
            ("Issues · ahmaddroobi99/voice-os · GitHub" + ff, "", "",
             ("issues", "GitHub", "Issues", "ahmaddroobi99/voice-os")),
            ("Fix the orb · Issue #4 · ahmaddroobi99/voice-os · GitHub" + ff, "", "",
             ("issue", "GitHub", "issue #4: Fix the orb", "ahmaddroobi99/voice-os")),
            ("Repository search results · GitHub" + ff, "", "", ("search", "GitHub", "Repository search results", "")),
            ("kalman filter at DuckDuckGo" + ff, "", "", ("results", "DuckDuckGo", "", "kalman filter")),
            ("site:nvidia.com isaac sim at DuckDuckGo" + ff, "", "", ("results", "DuckDuckGo", "nvidia.com", "isaac sim")),
            ("[2401.01234v2] Learning to walk" + ff, "", "", ("paper", "arXiv", "Learning to walk", "2401.01234")),
            ("2401.01234v2.pdf" + ff, "", "", ("pdf", "arXiv", "", "2401.01234")),
            ("Isaac Sim gets faster | NVIDIA Technical Blog" + ff, "", "",
             ("research", "NVIDIA Technical Blog", "Isaac Sim gets faster", "")),
            ("Kalman filter - Wikipedia" + ff, "", "", ("page", "Wikipedia", "Kalman filter", "")),
            ("Some page with no site name" + ff, "lichess.org/analysis", "", ("page", "lichess.org", "Some page with no site name", "")),
            # A private window's title ends with "Mozilla Firefox Private Browsing".
            ("Kalman filter - Wikipedia — Mozilla Firefox Private Browsing", "", "", ("page", "Wikipedia", "Kalman filter", "")),
            ("New Private Tab — Mozilla Firefox Private Browsing", "", "", ("new tab", "", "", "")),
            ("Mozilla Firefox Private Browsing", "", "", ("new tab", "", "", "")),
        ]
        for title, address, searched, (view, site, name, detail) in cases:
            with self.subTest(title=title, address=address):
                parts = context.firefox_title(title, address, searched)
                self.assertEqual((parts.view, parts.site, parts.name, parts.detail), (view, site, name, detail))

    def test_a_site_named_inside_the_page_title_is_not_the_site(self):
        parts = context.firefox_title("Claude Code tutorial - Medium — Mozilla Firefox")
        self.assertEqual((parts.site, parts.name), ("Medium", "Claude Code tutorial"))

    def test_a_page_about_a_known_site_is_on_the_site_its_title_ends_with(self):
        # Wikipedia's articles about YouTube, Gmail or GitHub are on Wikipedia: sites end their titles with their
        # own name, and "GitHub - Wikipedia" names no repository.
        for title, (site, name) in {
            "YouTube - Wikipedia": ("Wikipedia", "YouTube"), "Gmail - Wikipedia": ("Wikipedia", "Gmail"),
            "GitHub - Wikipedia": ("Wikipedia", "GitHub"), "ChatGPT - Wikipedia": ("Wikipedia", "ChatGPT"),
            "Inbox (3) - Gmail": ("Gmail", "Inbox (3)"),
            # A site that puts its name first is still found there.
            "Hugging Face – The AI community": ("Hugging Face papers", "The AI community"),
        }.items():
            with self.subTest(title=title):
                parts = context.firefox_title(title + " — Mozilla Firefox")
                self.assertEqual((parts.site, parts.name), (site, name))
        self.assertEqual(context.firefox_title("GitHub - ahmaddroobi99/voice-os: A voice-first layer — Mozilla Firefox").view,
                         "repository")

    def test_other_app_titles(self):
        self.assertEqual(context.parse_title("files", "Lab Projects - Thunar"), context.Title("folder", "Lab Projects"))
        self.assertEqual(context.parse_title("files", "/home/ahmad/Desktop - Thunar").name, "Desktop")
        self.assertEqual(context.parse_title("editor", "*notes.txt - Mousepad"),
                         context.Title("file", "notes.txt", unsaved=True))
        self.assertEqual(context.parse_title("editor", "Untitled 1 - Mousepad").view, "untitled")
        self.assertEqual(context.parse_title("terminal", "ahmad@acer:  ~/Desktop/OS"),
                         context.Title("terminal", "ahmad@acer: ~/Desktop/OS"))
        self.assertEqual(context.parse_title("other", "Untitled 1 - LibreOffice Writer"),
                         context.Title("window", "Untitled 1", detail="LibreOffice Writer"))


class CodePartsTests(unittest.TestCase):
    def test_the_parts_of_a_real_vs_code_window(self):
        regions = context.code_regions(PASSES["1"], 1920, 1032, editor="Bash tool output")
        self.assertEqual([region.name for region in regions],
                         [context.ACTIVITY, context.SIDE, context.TABS, context.EDITOR, context.SECONDARY, context.STATUS])
        found = {region.name: region for region in regions}
        self.assertEqual(found[context.SIDE].label, "Explorer")
        self.assertEqual(found[context.SIDE].box, SIDE_BOX)
        self.assertEqual(found[context.TABS].items, ("Bash tool output (7bbrg8)",))
        self.assertEqual(found[context.SECONDARY].items, ("Chat", "Claude Code", "Codex"))
        # The side bar starts after the activity bar's strip, and the editor between it and the secondary side bar.
        self.assertEqual(found[context.ACTIVITY].box[2], SIDE_BOX[0])
        self.assertLess(found[context.EDITOR].box[0] + found[context.EDITOR].box[2], found[context.SECONDARY].box[0] + 1)

    def test_the_lines_of_a_real_explorer(self):
        entries = context.side_entries(PASSES["2"], SIDE_BOX, "OS")
        folders = [entry.name for entry in entries if entry.folder]
        files = [entry.name for entry in entries if not entry.folder and not entry.section]
        sections = [entry.name for entry in entries if entry.section]
        self.assertEqual(folders[:2] + folders[5:], [
            ".claude", ".grok", ".venv", ".vscode", "browser-extension", "config", "docs", "models", "requirements",
            "scripts", "spikes", "src", "state", "tests"])
        self.assertEqual(len(folders), 17)
        self.assertEqual(files, [
            "Explorer", ".gitignore", "AGENTS.md", "AIOS — Voice-First AI Operating Laye...", "CLAUDE.md", "PROMPTS.md",
            "pyproject.toml", "README.md", "requirements.txt", "voice-os"])
        self.assertEqual(sections, ["OS", "Outline", "Timeline", "NPM Scripts"])

    def test_the_lines_of_open_sections_are_not_files(self):
        rows = ["Explorer", "v Open Editors", "parse.py", "v OS", "> src", "README.md", "v Outline", "run_where_am_i",
                "match", "v Timeline", "feat: where am i", "> NPM Scripts"]
        words = [word for at, text in enumerate(rows) for word in _line(text, 80, 60 + 26 * at, line=at)]
        entries = context.side_entries(words, (62, 48, 359, 953), "OS")
        self.assertEqual([(entry.name, entry.folder, entry.section) for entry in entries], [
            ("Explorer", False, False), ("Open Editors", False, True), ("OS", False, True), ("src", True, False),
            ("README.md", False, False), ("Outline", False, True), ("Timeline", False, True),
            ("NPM Scripts", False, True)])

    def test_the_real_status_bar_read_alone(self):
        bar = context.status_bar(PASSES["3"], 1920, head="main")
        self.assertEqual((bar.branch, bar.changed, bar.errors, bar.warnings, bar.line, bar.column, bar.language),
                         ("main", True, 0, 0, 1, 1, "Plain Text"))
        self.assertEqual(bar.other, ("12 files and 0 cells to analyze", "ClaudeCode"))
        self.assertEqual(context.status_said(bar),
                         "branch main with changes not committed, no errors or warnings, line 1, column 1, Plain Text")

    def test_the_real_status_bar_read_with_the_whole_window(self):
        words = [word for word in PASSES["1"] if word.top >= 998]
        bar = context.status_bar(words, 1920)
        self.assertEqual((bar.branch, bar.errors, bar.warnings, bar.line, bar.language), ("main", 0, 0, 1, "Plain Text"))

    def test_a_branch_other_than_main_needs_the_repository_head(self):
        words = _line("Jepack/context* @WOA3", 55, 1009, line=1) + _line("Ln 12, Col 4 Spaces: 4 UTF-8 LF Python",
                                                                     1400, 1009, line=1)
        self.assertEqual(context.status_bar(words, 1920, head="pack/context").branch, "pack/context")
        bar = context.status_bar(words, 1920)
        self.assertEqual((bar.branch, bar.errors, bar.warnings, bar.line, bar.column, bar.language),
                         ("", 0, 3, 12, 4, "Python"))

    def test_the_panel_is_found_by_its_tab_row_and_its_contents_are_not_read(self):
        words = list(PASSES["1"]) + _line("PROBLEMS OUTPUT DEBUG CONSOLE TERMINAL PORTS", 440, 700, line=900)
        words += _line("$ cat secret notes", 440, 740, line=901)
        regions = {region.name: region for region in context.code_regions(words, 1920, 1032, editor="parse.py")}
        panel = regions[context.PANEL]
        self.assertEqual(panel.items, ("Problems", "Output", "Debug Console", "Terminal", "Ports"))
        self.assertEqual(regions[context.EDITOR].box[1] + regions[context.EDITOR].box[3], panel.box[1])

    def test_an_editor_line_that_names_panel_tabs_is_not_the_panel(self):
        words = list(PASSES["1"]) + _line("Look at the Output and the Problems before you push", 440, 700, line=900)
        names = [region.name for region in context.code_regions(words, 1920, 1032)]
        self.assertNotIn(context.PANEL, names)

    def test_a_line_of_the_editor_that_names_views_is_not_a_part(self):
        # The real window without its secondary side bar, and a line near the top of the editor that names two of
        # its views: the line is text, not the secondary side bar.
        without = [word for word in PASSES["1"] if not (word.left > 1100 and word.top < 80)]
        # A sentence that names two of them, and a heading that is one of them, below the tab row.
        for line in (_line("Ask Codex or use the Chat view to plan", 900, 150, line=900), _line("Codex", 900, 150, line=900)):
            with self.subTest(line=" ".join(word.text for word in line)):
                regions = {region.name: region
                           for region in context.code_regions(without + line, 1920, 1032, editor="Bash tool output")}
                self.assertNotIn(context.SECONDARY, regions)
                self.assertEqual(regions[context.EDITOR].box[0] + regions[context.EDITOR].box[2], 1920)
        # With the side bar closed, a line that says "Python" is not the header of a Python view: a sentence never,
        # a lone word when the active tab's row is known.
        menu = _line("File Edit Selection View Go Run Terminal Help", 53, 15, line=1)
        tab = _line("parse.py x", 60, 55, line=2)
        cases = [('"""Python helpers for the voice runtime.', "parse.py"), ('"""Python helpers for the voice runtime.', ""),
                 ("Python", "parse.py")]
        for text, editor in cases:
            with self.subTest(text=text, editor=editor):
                closed = menu + tab + _line(text, 60, 100, line=3)
                names = [region.name for region in context.code_regions(closed, 1920, 1032, editor=editor)]
                self.assertNotIn(context.SIDE, names)

    def test_an_agent_in_an_editor_tab_is_not_the_secondary_side_bar(self):
        # voice_os.agents opens Claude Code in an editor tab. Past the middle of the tab row, with the secondary
        # side bar closed, that tab is still an editor tab: its own close button follows it, the title names it,
        # and its close button is not the end of a name ("Code" and "X" are not "Codex").
        without = [word for word in PASSES["1"] if not (word.left > 1100 and word.top < 80)]
        tabs = _line("parse.py X", 690, 55, line=901)
        # Its close button read and the title naming it; the button not read; the title not parsed; the tab
        # starting before the middle, so only "Code" and its button lie past it.
        for text, left, editor in (("Claude Code X", 880, "Claude Code"), ("Claude Code", 880, "Claude Code"),
                                   ("Claude Code X", 880, ""), ("Claude Code X", 830, "Claude Code")):
            with self.subTest(text=text, left=left, editor=editor):
                agent = _line(text, left, 55, line=902)
                regions = {region.name: region
                           for region in context.code_regions(without + tabs + agent, 1920, 1032, editor=editor)}
                self.assertNotIn(context.SECONDARY, regions)
                self.assertEqual(regions[context.TABS].items, ("Bash tool output (7bbrg8)", "parse.py", "Claude Code"))
                self.assertEqual(regions[context.EDITOR].box[0] + regions[context.EDITOR].box[2], 1920)
        # The real secondary side bar is still found beside an agent's tab.
        regions = {region.name: region
                   for region in context.code_regions(PASSES["1"] + tabs + _line("Claude Code X", 880, 55, line=902),
                                                      1920, 1032, editor="Claude Code")}
        self.assertEqual(regions[context.SECONDARY].items, ("Chat", "Claude Code", "Codex"))
        self.assertEqual(regions[context.TABS].items, ("Bash tool output (7bbrg8)", "parse.py", "Claude Code"))

    def test_a_tab_named_like_a_view_is_not_the_side_bar_header(self):
        # The side bar closed and the Python extension's page open: its tab, "Extension: Python", names a view that
        # extension adds, but the side bar's header opens its row and no tab does.
        menu = _line("File Edit Selection View Go Run Terminal Help", 53, 15, line=1)
        page = _line("Python", 140, 120, line=4, height=24) + _line("ms-python.python Install", 140, 150, line=5)
        for tabs, editor in (([("Extension: Python x", 60)], "Python"),
                             ([("parse.py x", 60), ("Extension: Python x", 200)], "parse.py")):
            with self.subTest(editor=editor):
                row = [word for text, left in tabs for word in _line(text, left, 55, line=2)]
                regions = {region.name: region for region in context.code_regions(menu + row + page, 1920, 1032,
                                                                                   editor=editor)}
                self.assertNotIn(context.SIDE, regions)
                self.assertNotIn(context.ACTIVITY, regions)
                self.assertEqual(regions[context.TABS].items[-1], "Extension: Python")

    def test_a_header_with_its_view_s_own_words_beside_it_is_found(self):
        menu = _line("File Edit Selection View Go Run Terminal Help", 53, 15, line=1)
        row = _line("Run and Debug Python: Current File", 74, 55, line=2) + _line("parse.py x", 440, 55, line=3)
        regions = {region.name: region for region in context.code_regions(menu + row, 1920, 1032, editor="parse.py")}
        self.assertEqual(regions[context.SIDE].label, "Run and Debug")
        self.assertEqual(regions[context.TABS].items, ("parse.py",))

    def test_no_words_no_parts(self):
        self.assertEqual(context.code_regions([], 1920, 1032), ())
        self.assertEqual(context.firefox_regions([], 1920, 1032), ((), ""))

    def test_the_branch_is_read_from_an_approved_project_only(self):
        with tempfile.TemporaryDirectory() as folder:
            library = _library(Path(folder), "pack/context")
            self.assertEqual(context.head_branch(library, "OS"), "pack/context")
            self.assertEqual(context.head_branch(library, "classroomos"), "")
            self.assertEqual(context.head_branch(None, "OS"), "")
            # A worktree's .git is a file naming its folder in the main repository.
            main = Path(folder) / "OS" / ".git" / "worktrees" / "side"
            main.mkdir(parents=True)
            (main / "HEAD").write_text("ref: refs/heads/side-branch\n", encoding="utf-8")
            tree = Path(folder) / "side"
            tree.mkdir()
            (tree / ".git").write_text(f"gitdir: {main}\n", encoding="utf-8")
            both = FileLibrary(library.roots + (ApprovedRoot("side", tree),))
            self.assertEqual(context.head_branch(both, "side"), "side-branch")
            # A detached HEAD names no branch.
            (main / "HEAD").write_text("0123456789abcdef0123456789abcdef01234567\n", encoding="utf-8")
            self.assertEqual(context.head_branch(both, "side"), "")

    def test_a_head_that_is_not_a_file_is_never_opened(self):
        # Opening a pipe with no writer would block; a thread keeps a regression from hanging the tests.
        with tempfile.TemporaryDirectory() as folder:
            library = _library(Path(folder))
            head = Path(folder) / "OS" / ".git" / "HEAD"
            head.unlink()
            os.mkfifo(head)
            found: dict[str, str] = {}
            worker = threading.Thread(target=lambda: found.update(branch=context.head_branch(library, "OS")), daemon=True)
            worker.start()
            worker.join(5)
            self.assertEqual(found, {"branch": ""})


class RegionWordsTests(unittest.TestCase):
    """Screen.region_words with the screenshot and OCR programs faked: the crop it asks for, and the words put
    back in the window's coordinates."""

    def test_a_part_is_cropped_enlarged_read_and_put_back(self):
        from unittest.mock import patch

        from voice_os import screen as screen_module

        tsv = ("level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
               "5\t1\t1\t1\t1\t1\t40\t20\t60\t24\t96\tsrc\n")
        commands: list[list[str]] = []
        pictures: list[Path] = []

        def run(command, **_kwargs):
            commands.append(list(command))
            return type("Done", (), {"stdout": tsv if command[0] == "tesseract" else "", "returncode": 0})()

        reader = screen_module.Screen(None)
        with patch.object(reader, "capture", side_effect=lambda _wid, path: pictures.append(path)), \
                patch.object(screen_module.subprocess, "run", side_effect=run), \
                patch.object(screen_module, "_dark", return_value=True), \
                patch.object(screen_module, "_frame_origin", return_value=(0, 48)):
            words = reader.region_words(7, (62, 48, 359, 953), scale=2, psm=4)
        self.assertIn(["-crop", "359x953+62+48"], [command[2:4] for command in commands])
        self.assertIn("-negate", commands[1])
        self.assertEqual(commands[-1][-3:], ["--psm", "4", "tsv"])
        self.assertEqual([(word.text, word.left, word.top, word.width, word.height, word.origin_y) for word in words],
                         [("src", 82, 58, 30, 12, 48)])
        self.assertFalse(pictures[0].exists())

    def test_an_empty_part_is_not_read(self):
        from voice_os import screen as screen_module

        self.assertEqual(screen_module.Screen(None).region_words(7, (0, 0, 0, 10)), [])


class FirefoxPartsTests(unittest.TestCase):
    def test_tabs_address_and_headings(self):
        page = _line("Kalman filter", 300, 160, line=3, height=30) + _line("From Wikipedia, the free encyclopedia",
                                                                          300, 210, line=4)
        page += _line("In statistics and control theory, Kalman filtering is an algorithm", 300, 240, line=5)
        page += _line("History", 300, 300, line=6, height=22) + _line("The filter is named after", 300, 340, line=7)
        regions, typed = context.firefox_regions(_firefox_words("en.wikipedia.org/wiki/Kalman_filter", page=page),
                                                 1920, 1032)
        found = {region.name: region for region in regions}
        self.assertEqual(found[context.TAB_STRIP].items, ("cats - YouTube", "Kalman filter - Wikipedia"))
        self.assertEqual(found[context.ADDRESS].items, ("en.wikipedia.org",))
        self.assertEqual(typed, "en.wikipedia.org/wiki/Kalman_filter")
        self.assertEqual(found[context.TITLES].items, ("Kalman filter", "History"))

    def test_an_address_like_word_on_the_page_is_not_the_address(self):
        page = _line("README.md", 300, 120, line=3)
        regions, typed = context.firefox_regions(_firefox_words("github.com/ahmaddroobi99/voice-os", page=page), 1920, 1032)
        self.assertEqual(typed, "github.com/ahmaddroobi99/voice-os")
        self.assertEqual([region.items for region in regions if region.name == context.ADDRESS], [("github.com",)])

    def test_a_youtube_search_is_told_from_a_video_by_the_address(self):
        desk = Desk()
        desk.add("navigator firefox_firefox", "cats - YouTube — Original profile — Mozilla Firefox")
        place = context.read_context(desk, Screen(_firefox_words("youtube.com/results?search_query=cats")))
        self.assertEqual((place.parts.view, place.parts.detail), ("search", "cats"))
        self.assertEqual(context.describe_place(place), "You are in Firefox on YouTube, on the results for cats.")
        self.assertEqual(context.context_line(place), "Firefox · YouTube · search: cats")


class ReadContextTests(unittest.TestCase):
    def test_reads_vs_code_its_parts_and_its_status_bar(self):
        desk = Desk()
        wid = desk.add("code Code", CODE_TITLE)
        screen = _code_screen()
        with tempfile.TemporaryDirectory() as folder:
            place = context.read_context(desk, screen, files=_library(Path(folder)))
        self.assertEqual((place.kind, place.label, place.window_id, place.geometry), ("code", "VS Code", wid, (0, 48, 1920, 1032)))
        self.assertTrue(place.read)
        self.assertEqual(place.status.branch, "main")
        # The status bar is read again alone, at three times its size, as one line.
        self.assertEqual(screen.calls, [("window", wid), ("part", wid, STATUS_BOX, 3, 7)])
        self.assertEqual(context.describe_place(place),
                         "You are in VS Code, in the OS workspace, reading a coding agent's Bash tool output. "
                         "The explorer is open on the left; Chat, Claude Code and Codex are on the right. "
                         "Status bar: branch main with changes not committed, no errors or warnings, line 1, column 1, "
                         "Plain Text.")
        self.assertEqual(context.evidence(place), "VS Code in front; read by OCR: activity bar, side bar (Explorer), "
                                                  "editor tabs (1), editor, secondary side bar (3), status bar")
        self.assertEqual(desk.touched, [])

    def test_the_window_under_voice_os_is_the_one_read(self):
        desk = Desk()
        wid = desk.add("code Code", "parse.py - OS - Visual Studio Code")
        desk.add("voice-os Voice-os", "Voice OS")
        place = context.read_context(desk, ocr=False)
        self.assertEqual((place.window_id, place.parts.name), (wid, "parse.py"))

    def test_without_ocr_only_the_title_is_read(self):
        desk = Desk()
        desk.add("code Code", "● parse.py - OS - Visual Studio Code")
        screen = _code_screen()
        place = context.read_context(desk, screen, ocr=False)
        self.assertEqual((place.regions, place.read, screen.calls), ((), False, []))
        self.assertEqual(context.describe_place(place),
                         "You are in VS Code, in the OS workspace, editing parse.py, not saved. I read only its title.")

    def test_other_windows_terminals_and_dialogs_are_never_read_by_ocr(self):
        cases = [
            ("xfce4-terminal Xfce4-terminal", "ahmad@acer: ~/Desktop/OS", "normal", "You are in the terminal: ahmad@acer: ~/Desktop/OS."),
            ("thunar Thunar", "Lab Projects - Thunar", "normal", "You are in Files, in the folder Lab Projects."),
            ("mousepad Mousepad", "*notes.txt - Mousepad", "normal", "You are in Mousepad, editing notes.txt, not saved."),
            ("libreoffice-writer libreoffice-writer", "Untitled 1 - LibreOffice Writer", "normal",
             "You are in LibreOffice Writer: Untitled 1."),
            ("code Code", "Save changes?", "dialog", "You are in a VS Code dialog: Save changes?"),
            ("xfce4-terminal Xfce4-terminal", "Close window?", "dialog", "You are in a Terminal dialog: Close window?"),
        ]
        for cls, title, kind, said in cases:
            with self.subTest(title=title):
                desk = Desk()
                desk.add(cls, title, kind=kind)
                screen = _code_screen()
                place = context.read_context(desk, screen)
                self.assertEqual(screen.calls, [])
                self.assertEqual(context.describe_place(place), said)

    def test_no_window_in_front(self):
        place = context.read_context(Desk(), _code_screen())
        self.assertIsNone(place.window_id)
        self.assertEqual(context.describe_place(place), "I cannot see a window in front.")
        self.assertEqual(context.context_line(place), "Nothing in front")
        self.assertEqual(context.evidence(place), "no window in front")

    def test_a_window_ocr_cannot_read_is_said_from_its_title(self):
        desk = Desk()
        desk.add("code Code", "parse.py - OS - Visual Studio Code")
        place = context.read_context(desk, Screen())
        self.assertFalse(place.read)
        self.assertTrue(context.describe_place(place).endswith("I read only its title."))

    def test_a_cancel_stops_before_the_screen_is_read(self):
        desk = Desk()
        desk.add("code Code", CODE_TITLE)
        cancel, screen = CancelToken(), _code_screen()
        cancel.cancel()
        with self.assertRaises(Cancelled):
            context.read_context(desk, screen, cancel=cancel)
        self.assertEqual(screen.calls, [])


class ContextLineTests(unittest.TestCase):
    def _line(self, cls: str, title: str) -> str:
        desk = Desk()
        desk.add(cls, title)
        return context.context_line(context.read_context(desk, ocr=False))

    def test_lines_for_the_orb(self):
        self.assertEqual(self._line("code Code", "● parse.py - OS - Visual Studio Code"), "VS Code · OS · parse.py ●")
        self.assertEqual(self._line("code Code", "OS - Visual Studio Code"), "VS Code · OS")
        self.assertEqual(self._line("thunar Thunar", "Lab Projects - Thunar"), "Files · Lab Projects")
        self.assertEqual(self._line("navigator firefox_firefox",
                                    "Issues · ahmaddroobi99/voice-os · GitHub — Mozilla Firefox"),
                         "Firefox · GitHub · ahmaddroobi99/voice-os · Issues")
        self.assertEqual(self._line("navigator firefox_firefox", "Mozilla Firefox"), "Firefox · New tab")
        self.assertEqual(self._line("mousepad Mousepad", "*notes.txt - Mousepad"), "Mousepad · notes.txt ●")
        self.assertEqual(self._line("xfce4-terminal Xfce4-terminal", "ahmad@acer: ~"), "Terminal · ahmad@acer: ~")

    def test_a_long_title_is_cut(self):
        line = self._line("navigator firefox_firefox", "A" * 90 + " — Mozilla Firefox")
        self.assertEqual(line, "Firefox · " + "A" * 39 + "…")

    def test_the_line_of_the_desktop_reads_titles_only(self):
        desk = Desk()
        desk.add("code Code", "● parse.py - OS - Visual Studio Code")
        desk.add("voice-os Voice-os", "Voice OS")
        self.assertEqual(context.desktop_line(desk), "VS Code · OS · parse.py ●")
        self.assertEqual(desk.touched, [])
        self.assertEqual(context.desktop_line(Desk()), "Nothing in front")

    def test_a_dialog_names_its_app(self):
        desk = Desk()
        desk.add("xfce4-terminal Xfce4-terminal", "Close window?", kind="dialog")
        self.assertEqual(context.context_line(context.read_context(desk, ocr=False)), "Terminal · dialog · Close window?")


class SentenceTests(unittest.TestCase):
    def test_a_name_that_ends_with_its_own_stop_gets_no_second_one(self):
        desk = Desk()
        desk.add("navigator firefox_firefox", "What is a Kalman filter? - Medium — Mozilla Firefox")
        self.assertEqual(context.describe_place(context.read_context(desk, ocr=False)),
                         "You are in Firefox on Medium: What is a Kalman filter? I read only its title.")
        entries = [context.Entry("src", folder=True), context.Entry("AIOS — Voice-First AI Operating Laye...")]
        self.assertEqual(context.explorer_said(entries, "OS"),
                         "The explorer shows OS: 1 folder: src; 1 file: AIOS — Voice-First AI Operating Laye...")


class PrivacyTests(unittest.TestCase):
    def test_a_title_that_looks_like_a_secret_is_left_out(self):
        desk = Desk()
        desk.add("mousepad Mousepad", "token=ghp_abcdefghijklmnopqrstuvwxyz12 - Mousepad")
        place = context.read_context(desk, ocr=False)
        self.assertEqual(context.describe_place(place),
                         "You are in Mousepad; I left out its title because it may hold a secret.")
        self.assertEqual(context.context_line(place), "Mousepad")

    def test_an_explorer_name_that_looks_like_a_secret_is_left_out(self):
        entries = [context.Entry("src", folder=True), context.Entry("password=hunter2"), context.Entry("README.md")]
        self.assertEqual(context.explorer_said(entries, "OS"), "The explorer shows OS: 1 folder: src; 1 file: README.md.")
        self.assertEqual(context.explorer_said(entries, "token=abc123"),
                         "The explorer shows the folder: 1 folder: src; 1 file: README.md.")

    def test_the_audit_log_keeps_the_length_of_what_was_said_never_the_words(self):
        from voice_os.runtime import Runtime

        desk = Desk()
        wid = desk.add("code Code", CODE_TITLE)
        with tempfile.TemporaryDirectory() as folder:
            runtime = Runtime(desk, CancelToken(), audit=AuditLog(), screen=_code_screen(), files=_library(Path(folder)), gateway=memory_gateway())
            said = runtime.command("where am i")
            self.assertTrue(said.startswith("You are in VS Code, in the OS workspace"), said)
            record = runtime.audit.records[-1]
            self.assertEqual((record["capability"], record["verified"]), ("where_am_i", True))
            self.assertEqual(record["outcome"], f"Said {len(said)} characters; the words are not kept.")
            self.assertNotIn("Bash", record["evidence"] + record["goal"])
            # A reply that could not be checked (the title changed while it was read) is not kept either.
            desk.windows[wid]["title"] = CODE_TITLE
            screen = _code_screen(on_read=lambda: desk.windows[wid].update(title="● " + CODE_TITLE))
            runtime.screen = screen
            said = runtime.command("read the status bar")
            record = runtime.audit.records[-1]
            self.assertEqual((record["capability"], record["verified"]), ("read_status_bar", False))
            self.assertEqual(record["outcome"], f"Said {len(said)} characters; the words are not kept.")
            self.assertEqual(record["evidence"], "VS Code's title changed while it was read")


class CapabilityTests(unittest.TestCase):
    def _code(self, screen: Screen | None = None, title: str = CODE_TITLE) -> tuple[Ctx, Desk, int]:
        desk = Desk()
        wid = desk.add("code Code", title)
        return Ctx(desk, screen or _code_screen()), desk, wid

    def test_where_am_i_is_checked_against_the_window_in_front(self):
        ctx, desk, wid = self._code()
        said = context.run_where_am_i({}, ctx)
        self.assertTrue(said.startswith("You are in VS Code"))
        self.assertEqual(context.verify_where_am_i({}, ctx, said),
                         (True, "VS Code in front; read by OCR: activity bar, side bar (Explorer), editor tabs (1), "
                                "editor, secondary side bar (3), status bar"))
        desk.windows[wid]["title"] = "parse.py - OS - Visual Studio Code"
        self.assertEqual(context.verify_where_am_i({}, ctx, said), (False, "VS Code's title changed while it was read"))
        desk.add("navigator firefox_firefox", "Mozilla Firefox")
        self.assertEqual(context.verify_where_am_i({}, ctx, said), (False, "the window in front changed"))

    def test_read_the_explorer(self):
        ctx, _desk, wid = self._code()
        said = context.run_read_explorer({}, ctx)
        self.assertTrue(said.startswith("The explorer shows OS: 17 folders: .claude, .grok, "), said)
        self.assertIn(", and 5 more; 9 files: .gitignore, AGENTS.md, ", said)
        self.assertTrue(said.endswith(" Below them: Outline, Timeline and NPM Scripts."), said)
        self.assertNotIn("Explorer", said)
        # The side bar is read alone at twice its size, as a column of lines.
        self.assertIn(("part", wid, SIDE_BOX, 2, 4), ctx.screen.calls)
        self.assertEqual(context.verify_read_explorer({}, ctx, said), (True, "VS Code side bar (Explorer) read: 30 lines"))

    def test_the_explorer_is_not_read_when_the_side_bar_shows_another_view(self):
        whole = [Word("Search" if word.text == "Explorer" else word.text, word.left, word.top, word.width, word.height,
                      word.conf, word.line) for word in PASSES["1"]]
        ctx, _desk, _wid = self._code(Screen(whole, {4: PASSES["2"], 7: PASSES["3"]}))
        said = context.run_read_explorer({}, ctx)
        self.assertEqual(said, "The side bar shows Search, not the explorer, so I did not read it.")
        self.assertFalse(any(call[0] == "part" and call[4] == 4 for call in ctx.screen.calls))
        self.assertEqual(context.verify_read_explorer({}, ctx, said), (True, "VS Code side bar (Search), not read"))

    def test_read_the_explorer_elsewhere(self):
        desk = Desk()
        desk.add("navigator firefox_firefox", "Mozilla Firefox")
        ctx = Ctx(desk, Screen())
        said = context.run_read_explorer({}, ctx)
        self.assertEqual(said, "The explorer is part of VS Code, and Firefox is in front.")
        self.assertEqual(context.verify_read_explorer({}, ctx, said), (False, "the side bar was not read"))

    def test_read_the_status_bar(self):
        ctx, _desk, _wid = self._code()
        said = context.run_read_status_bar({}, ctx)
        self.assertEqual(said, "Status bar: branch main with changes not committed, no errors or warnings, line 1, "
                               "column 1, Plain Text; 12 files and 0 cells to analyze, ClaudeCode.")
        self.assertEqual(context.verify_read_status_bar({}, ctx, said), (True, "VS Code status bar read: 6 items"))
        desk = Desk()
        desk.add("thunar Thunar", "Lab Projects - Thunar")
        self.assertEqual(context.run_read_status_bar({}, Ctx(desk, Screen())),
                         "I read only VS Code's status bar, and Files is in front.")

    def test_read_the_tabs(self):
        ctx, _desk, _wid = self._code()
        said = context.run_read_tabs({}, ctx)
        self.assertEqual(said, "1 editor tab: Bash tool output (7bbrg8). On the right: Chat, Claude Code and Codex.")
        self.assertEqual(context.verify_read_tabs({}, ctx, said), (True, "VS Code tabs read: 4 names"))
        desk = Desk()
        desk.add("navigator firefox_firefox", "cats - YouTube — Original profile — Mozilla Firefox")
        ctx = Ctx(desk, Screen(_firefox_words("youtube.com/results?search_query=cats")))
        said = context.run_read_tabs({}, ctx)
        self.assertEqual(said, "2 tabs: cats - YouTube; Kalman filter - Wikipedia. In front: cats - YouTube.")
        self.assertTrue(context.verify_read_tabs({}, ctx, said)[0])

    def test_without_a_status_bar_the_bottom_line_is_not_read_as_one(self):
        # The status bar hidden (or Zen mode): the panel's terminal reaches the bottom of the window. Its prompt is
        # not the status bar, and what a terminal shows is never said.
        menu = _line("File Edit Selection View Go Run Terminal Help", 53, 15, line=1)
        row = _line("Explorer", 74, 55, line=2) + _line("parse.py x", 440, 55, line=3)
        panel = _line("PROBLEMS OUTPUT TERMINAL PORTS", 440, 700, line=4)
        for text in ("ahmad@acer:~/Desktop/OS$ cat notes/meeting-with-landlord.txt",
                     "ahmad@acer:~/Desktop/OS$ git checkout main"):
            with self.subTest(prompt=text):
                prompt = _line(text, 440, 1010, line=5)
                ctx, _desk, _wid = self._code(Screen(menu + row + panel + prompt, {7: prompt}),
                                              "parse.py - OS - Visual Studio Code")
                said = context.run_read_status_bar({}, ctx)
                self.assertEqual(said, "I could not read VS Code's status bar.")
                self.assertEqual(context.verify_read_status_bar({}, ctx, said), (False, "no status bar was read"))
                place = ctx.notes["context.place"]
                self.assertIsNone(place.status)
                self.assertNotIn(context.STATUS, [region.name for region in place.regions])
                said = context.run_where_am_i({}, ctx)
                self.assertNotIn("Status bar", said)
                self.assertNotIn("main", said)
        # A code line at the bottom of the editor, in Zen mode, is not the status bar either.
        code = _line("print('Python and JSON') # Ln 3 notes", 1000, 1010, line=6)
        ctx, _desk, _wid = self._code(Screen(menu + row + code, {7: code}), "parse.py - OS - Visual Studio Code")
        self.assertNotIn("Status bar", context.run_where_am_i({}, ctx))

    def test_terminals_are_not_read(self):
        desk = Desk()
        desk.add("xfce4-terminal Xfce4-terminal", "ahmad@acer: ~")
        ctx = Ctx(desk, _code_screen())
        self.assertEqual(context.run_read_tabs({}, ctx), "I do not read terminal windows.")
        self.assertEqual(ctx.screen.calls, [])
        self.assertEqual(context.verify_read_tabs({}, ctx, "I do not read terminal windows."), (False, "no tabs were read"))

    def test_nothing_on_the_desktop_changes(self):
        ctx, desk, _wid = self._code()
        for run in (context.run_where_am_i, context.run_read_explorer, context.run_read_status_bar, context.run_read_tabs):
            run({}, ctx)
        self.assertEqual(desk.touched, [])


class PhraseTests(unittest.TestCase):
    def test_phrases_name_their_capability_at_tier_0(self):
        from voice_os.controls import control_command
        from voice_os.registry import CAPABILITIES, tier_for

        cases = {
            "where am i": "where_am_i", "what is this": "where_am_i", "describe this window": "where_am_i",
            "what page am i on": "where_am_i", "read the explorer": "read_explorer",
            "what files are in the explorer": "read_explorer", "read the status bar": "read_status_bar",
            "read the tabs": "read_window_tabs", "what tabs are open": "read_window_tabs",
        }
        for phrase, name in cases.items():
            with self.subTest(phrase=phrase):
                found = control_command(phrase)
                assert found is not None
                self.assertEqual((found.capability, found.arguments), (name, {}))
                self.assertEqual(tier_for(found.capability, found.arguments, CAPABILITIES), 0)

    def test_longer_or_older_phrases_are_not_taken(self):
        # "list the files in the explorer" is the command line pack's "list the files in <project>".
        for phrase in ("where am i going", "what is this song", "read the file explorer", "read the tabs aloud slowly",
                       "describe this window to me in french", "what can i do here", "list the files in the explorer"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(context.match(phrase))


if __name__ == "__main__":
    unittest.main()
