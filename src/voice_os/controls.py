"""Spoken controls for the page, media, volume, YouTube results, and this computer.

A phrase table and small number words decide the command. There is no model
and no network here. The recognizer grammar is built from the same tables, so
a phrase that parses is a phrase the command model can hear.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from voice_os import packs
from voice_os.agents import AGENTS, agent_named
from voice_os.research import BY_KEY as RESEARCH_SOURCES
from voice_os.research import search_match as research_search
from voice_os.text import normalize

PAGE = "page_control"
MEDIA = "media_control"
SEEK = "media_seek"
PLAYING = "media_status"
VOLUME = "set_volume"
LOUDNESS = "volume_status"
PICK = "pick_result"
RESULTS = "list_results"
SYSTEM = "system_status"
READ_PAGE = "read_page"
FIND_TEXT = "find_on_page"
SWITCH_TAB = "switch_tab"
READ_SELECTION = "read_selection"
OPEN_REPO = "open_repository"
FIND_REPO = "find_repository"
OPEN_README = "open_readme"
OWN_REPO = "open_own_repository"
OWN_REPOS = "open_own_repositories"
BROWSING = frozenset(
    {READ_PAGE, FIND_TEXT, SWITCH_TAB, READ_SELECTION, OPEN_REPO, FIND_REPO, OPEN_README, OWN_REPO, OWN_REPOS}
)
SCREEN = "screen_report"
DESCRIBE_SCREEN = "describe_screen"
WINDOWS = "list_windows"
EXPLAIN = "explain_architecture"
EXPLAIN_CLAUDE = "explain_with_claude"
WINDOW = "window_control"
CLOSE_WINDOW = "close_window"
WINDOW_ACTIONS = frozenset({"maximize", "minimize", "restore"})
OPEN_PROJECT = "open_project"
RUN_TESTS = "run_tests"
TEST_RESULTS = "test_results"
LIST_CONTROLS = "list_controls"
PROPOSE_CHANGE = "propose_change"
PROPOSE_FIX = "propose_fix"
SHOW_CHANGE = "show_change"
APPLY_CHANGE = "apply_change"
UNDO_CHANGE = "undo_change"
DISCARD_CHANGE = "discard_change"
CLICK = "click_control"
MENU = "menu_key"
PROJECT_CHANGES = "project_changes"
OPEN_FILE = "open_file"
PROPOSE_TESTS = "propose_tests"
OPEN_FOLDER = "open_folder"
RECENT_DOWNLOADS = "recent_downloads"
FIND_HOME_FILE = "find_home_file"
PROJECT_SUMMARY = "project_summary"
MOVE_DOWNLOAD = "move_download"
CREATE_FOLDER = "create_folder"
CREATE_FILE = "create_file"
SAVE_SUMMARY = "save_summary_file"
MOVE_BACK = "move_back"
EXPLAIN_FILE = "explain_file"
EXPLAIN_FAILURES = "explain_failures"
SUMMARIZE_PAGE = "summarize_page"
COPY = "copy_selection"
RECALL = "recall_activity"
SEARCH_RESEARCH = "search_research"
OPEN_AGENT = "open_coding_agent"
CAPABILITIES = frozenset(
    {PAGE, MEDIA, SEEK, PLAYING, VOLUME, LOUDNESS, PICK, RESULTS, SYSTEM, WINDOW, CLOSE_WINDOW, EXPLAIN, EXPLAIN_CLAUDE,
     SCREEN, DESCRIBE_SCREEN, WINDOWS, OPEN_PROJECT, CLICK, COPY, RECALL, RUN_TESTS, TEST_RESULTS,
     PROPOSE_CHANGE, PROPOSE_FIX, SHOW_CHANGE, APPLY_CHANGE, UNDO_CHANGE, DISCARD_CHANGE, LIST_CONTROLS, MENU,
     PROJECT_CHANGES, EXPLAIN_FAILURES, SUMMARIZE_PAGE, OPEN_FILE, PROPOSE_TESTS, OPEN_FOLDER, EXPLAIN_FILE,
     RECENT_DOWNLOADS, FIND_HOME_FILE, PROJECT_SUMMARY, MOVE_DOWNLOAD, MOVE_BACK, CREATE_FOLDER, CREATE_FILE,
     SAVE_SUMMARY, SEARCH_RESEARCH, OPEN_AGENT}
) | BROWSING | packs.names()

MAX_VOLUME = 150
MAX_SEEK_SECONDS = 3 * 60 * 60


@dataclass(frozen=True)
class Control:
    """One recognized control. ``refusal`` is spoken instead of running anything."""

    capability: str = ""
    arguments: dict[str, str] = field(default_factory=dict)
    refusal: str = ""


_PAGE = {
    "scroll down": "down",
    "scroll": "down",
    "page down": "down",
    "go down": "down",
    "scroll up": "up",
    "page up": "up",
    "go up": "up",
    "scroll to the top": "top",
    "scroll to top": "top",
    "go to the top": "top",
    "back to the top": "top",
    "top of the page": "top",
    "scroll to the bottom": "bottom",
    "scroll to bottom": "bottom",
    "go to the bottom": "bottom",
    "bottom of the page": "bottom",
    "go back": "back",
    "back": "back",
    "go back a page": "back",
    "previous page": "back",
    "go to the previous page": "back",
    "go forward": "forward",
    "forward": "forward",
    "go forward a page": "forward",
    "reload": "reload",
    "reload the page": "reload",
    "reload page": "reload",
    "refresh": "reload",
    "refresh the page": "reload",
    "refresh page": "reload",
    "new tab": "new_tab",
    "open a new tab": "new_tab",
    "open new tab": "new_tab",
    "close tab": "close_tab",
    "close the tab": "close_tab",
    "close this tab": "close_tab",
    # "tab" heard as "tap" in the 2026-10-30 synthetic voice baseline.
    "close this tap": "close_tab",
    "close the tap": "close_tab",
    "reopen the tab": "reopen_tab",
    "reopen tab": "reopen_tab",
    "reopen the last tab": "reopen_tab",
    "reopen closed tab": "reopen_tab",
    "reopen the closed tab": "reopen_tab",
    "restore the tab": "reopen_tab",
    "undo close tab": "reopen_tab",
    "next tab": "next_tab",
    "previous tab": "previous_tab",
}
PAGE_ACTIONS = frozenset(_PAGE.values())

_MEDIA = {
    "pause the video": "pause",
    "pause video": "pause",
    "pause it": "pause",
    "pause playback": "pause",
    "pause the music": "pause",
    "pause the song": "pause",
    "stop the video": "pause",
    "stop video": "pause",
    "stop the music": "pause",
    "stop playback": "pause",
    "play": "play",
    "play it": "play",
    "play the video": "play",
    "play video": "play",
    "play the music": "play",
    "resume the video": "play",
    "resume video": "play",
    "resume playback": "play",
    "resume the music": "play",
    "continue the video": "play",
    "continue playing": "play",
    "unpause": "play",
    "unpause the video": "play",
    "un pause": "play",
    "un pause the video": "play",
    "next video": "next",
    "play the next video": "next",
    "skip this video": "next",
    "skip video": "next",
    "next song": "next",
    "skip this song": "next",
    "previous video": "previous",
    "play the previous video": "previous",
    "previous song": "previous",
}
MEDIA_ACTIONS = frozenset(_MEDIA.values())

_PLAYING = frozenset(
    {
        "what is playing",
        "what's playing",
        "whats playing",
        "what video is this",
        "what is this video",
        "what song is this",
        "what is this song",
    }
)

_VOLUME = {
    "volume up": "up",
    "turn the volume up": "up",
    "turn up the volume": "up",
    "turn it up": "up",
    "louder": "up",
    "make it louder": "up",
    "increase the volume": "up",
    "raise the volume": "up",
    "volume down": "down",
    "turn the volume down": "down",
    "turn down the volume": "down",
    "turn it down": "down",
    "quieter": "down",
    "softer": "down",
    "make it quieter": "down",
    "lower the volume": "down",
    "decrease the volume": "down",
    "mute": "mute",
    "mute everything": "mute",
    "mute the sound": "mute",
    "mute sound": "mute",
    "mute the volume": "mute",
    "mute audio": "mute",
    "mute the computer": "mute",
    "unmute": "unmute",
    "unmute the sound": "unmute",
    "unmute everything": "unmute",
    "un mute": "unmute",
    "un mute the sound": "unmute",
    "un mute everything": "unmute",
    "sound on": "unmute",
    "turn the sound on": "unmute",
    "turn on the sound": "unmute",
    "turn the sound back on": "unmute",
}
VOLUME_CHANGES = frozenset(_VOLUME.values())

_LOUDNESS = frozenset(
    {
        "what is the volume",
        "what's the volume",
        "whats the volume",
        "how loud is it",
        "volume level",
        "what volume is it",
    }
)

_RESULTS = frozenset(
    {
        "read the results",
        "what are the results",
        "list the results",
        "read the titles",
        "what are the options",
        "read the options",
        "what videos are there",
        "which videos are there",
        "show the results",
    }
)

_SYSTEM = {
    "what is using my memory": "memory",
    "what is using all my memory": "memory",
    "what's using my memory": "memory",
    "what's using all my memory": "memory",
    "what is using the memory": "memory",
    "memory usage": "memory",
    "how much memory is used": "memory",
    "how much memory do i have": "memory",
    "how much memory is free": "memory",
    "check the memory": "memory",
    "disk space": "disk",
    "how much disk space": "disk",
    "how much disk space do i have": "disk",
    "how much space do i have": "disk",
    "how much space is left": "disk",
    "how much storage do i have": "disk",
    "check the disk": "disk",
    "how full is my disk": "disk",
}
SYSTEM_TOPICS = frozenset(_SYSTEM.values())

_READ_PAGE = frozenset(
    {"read this page", "read the page", "read the current page", "read me the page", "read me this page",
     "read this article", "read the article", "read me this article", "read me the article"}
)
_RECALL = frozenset(
    {
        "what was i doing", "what was i doing before", "what were we doing", "what did i do last",
        "what did you do last", "what have you done", "what did you just do", "what did we do", "recent actions",
    }
)
_COPY = frozenset(
    {"copy that", "copy this", "copy it", "copy the selection", "copy selection", "copy the selected text", "copy the text"}
)
_READ_SELECTION = frozenset(
    {"read the selection", "read the selected text", "read selected text", "read what is selected", "read my selection"}
)
# "readme" is not in the small model's vocabulary; it hears "read me".
_OPEN_README = frozenset(
    {
        "open the read me",
        "open its read me",
        "show the read me",
        "show its read me",
        "go to the read me",
        "open the readme",
        "open its readme",
    }
)
_OPEN_FIRST_REPO = frozenset({"open the repository", "open the repo", "open the first repository", "open the first repo"})
_NAME = r"(?P<name>[a-z0-9][a-z0-9 .'-]{0,59}?)"
_OWN_REPOS = frozenset(
    {
        "my repositories",
        "my git hub repositories",
        "open my repositories",
        "show my repositories",
        "show me my repositories",
        "go to my repositories",
        "list my repositories",
        "find my repositories",
        "open my git hub repositories",
        "go to my git hub repositories",
    }
)
# "my" means the account in config/github-owner.txt. "project" counts only with "on git hub".
_OWN_REPO = re.compile(
    rf"^(?:find|open|show|go to|search for|look for)(?: me)? my {_NAME}"
    r"(?: (?:repository|repo)(?: on git hub| on github)?| project on git hub| project on github)$"
)
_FIND_REPO = re.compile(rf"^(?:find|search for|look for)(?: me)? (?:my |the )?{_NAME} (?:repository|repo)(?: on git hub| on github)?$")
_OPEN_REPO = re.compile(rf"^(?:open|show|go to)(?: me)? (?:my |the )?{_NAME} (?:repository|repo)$")
_SWITCH_TAB = re.compile(
    r"^(?:(?:switch|go|come|get) (?:back )?to (?:the )?(?P<a>[a-z0-9 .'-]{1,40}?) tab"
    r"|(?:return|go back|switch back|get back|come back) to (?:the )?(?P<b>[a-z0-9 .'-]{1,40}))$"
)
# "maximize firefox", "minimize it", "restore the window", "close vs code". "unmaximize" is not in the model.
_WINDOW_VERB = re.compile(r"^(?P<verb>maximize|maximise|minimize|minimise|restore)(?: (?P<what>.+?))?$")
_CLOSE_WINDOW = re.compile(r"^close (?P<what>.+?)$")
_THIS_WINDOW = frozenset({"", "it", "this", "that", "this window", "that window", "the window", "the current window", "this app"})
# "explain the project architecture", "explain the architecture of voice os", "explain the voice os architecture".
_EXPLAIN = re.compile(
    r"^(?:explain|describe|what is|examine|analyze|review)(?: me)? (?:the |this |its )?(?:project'?s? |projects )?architecture"
    r"(?: of (?:the |this )?(?P<a>[a-z0-9 .'-]{1,40}?))?(?: project)?$"
    r"|^(?:explain|describe|examine|analyze|review) (?:the |this )?(?P<b>[a-z0-9 .'-]{1,40}?) (?:project )?architecture$"
)
# "run the tests", "run its tests", "run the tests of classroom os", "run voice os tests".
_RUN_TESTS = re.compile(
    r"^(?:run|start) (?:the |its |all |all the )?(?:(?P<a>[a-z0-9 .'-]{1,40}?) )?tests"
    r"(?: (?:of|for|in) (?:the )?(?P<b>[a-z0-9 .'-]{1,40}?))?(?: project)?$"
)
# "propose a change to add a docstring to main", "propose a change in app dot py to rename count to total".
_PROPOSE_CHANGE = re.compile(
    r"^(?:propose|suggest) (?:a )?(?:code )?change"
    r"(?: in (?P<file>(?:[a-z0-9 _/-]{1,50}? )?dot [a-z0-9]{1,8}|[a-z0-9_./-]{0,60}\.[a-z0-9]{1,8}))?"
    r"[:,]?(?: to| that)? (?P<instruction>[a-z0-9].{2,199})$"
)
_LIST_CONTROLS = frozenset(
    {"what can i click", "what can i click here", "list the buttons", "what buttons are there", "read the buttons",
     "what menus are there", "list the controls"}
)
# A project file in VS Code (voice_os.editor): "open the file app dot py", "open ops dot py at line twelve".
_FILE_NAME = r"(?:[a-z0-9_ /-]{1,60}? dot [a-z0-9]{1,8}|[a-z0-9_./-]{1,80}\.[a-z0-9]{1,8})"
_OPEN_FILE = re.compile(
    rf"^open (?:the file (?P<a>{_FILE_NAME})|(?P<b>{_FILE_NAME})(?= in | at line ))"
    r"(?: in (?:vs code|visual studio code|the editor))?(?: at line (?P<line>[a-z0-9 -]{1,20}))?$"
)
# A new test file (voice_os.testgen): "propose tests for the add function", "propose tests for ops dot py".
_PROPOSE_TESTS = re.compile(r"^(?:propose|generate|suggest) (?:a |some )?tests? for (?P<what>[a-z0-9].{2,150})$")
_NAMED_FILE = re.compile(rf"^(?:the file )?(?P<file>{_FILE_NAME})$")
# One of your own folders in the file manager (voice_os.folders): "open my downloads folder".
_OPEN_FOLDER = re.compile(r"^(?:open|show) (?:me )?(?:my |the )?(?P<name>home|documents|downloads|desktop|pictures|music|videos) folder$")
# A written summary of a project, opened in the text editor (voice_os.projectreport).
_PROJECT_SUMMARY = re.compile(
    r"^(?:write|make|create) (?:me )?(?:a )?(?:summary of (?:my |the |this )?(?:current )?(?:(?P<name>[a-z0-9][a-z0-9 .'-]{0,40}?) )?project"
    r"|project summary)(?: in (?:a |the )?(?:text editor|mousepad|editor))?$"
)
# Organizing downloads (voice_os.organize): "move my newest download to my documents folder", "move it back".
_MOVE_DOWNLOAD = re.compile(r"^(?:move|put) (?:my |the )?(?:newest|latest|last|new) download (?:to|into|in) (?:my |the )?"
                            r"(?P<to>documents|desktop|pictures|music|videos)(?: folder)?$")
_MOVE_BACK = frozenset({"move it back", "put it back in downloads", "move it back to downloads", "undo the move"})
# New folders and text files in your home folders (voice_os.makefiles).
_PLACE = r"(?:my |the )?(?P<where>home|documents|downloads|desktop|pictures|music|videos)(?: folder| directory)?"
_CREATE_FOLDER = re.compile(rf"^(?:create|make) (?:me )?(?:a )?(?:new )?(?:folder|directory) (?:called|named) "
                            rf"(?P<name>[a-z0-9][a-z0-9 ._-]{{0,60}}?)(?: (?:in|inside) {_PLACE})?$")
_CREATE_FILE = re.compile(r"^(?:create|make) (?:me )?(?:a )?(?:new )?(?:empty )?(?:text )?file"
                          r"(?: (?:called|named) (?P<name>[a-z0-9][a-z0-9 ._-]{0,60}?))?"
                          r"(?: (?:in|inside) (?:(?P<it>it|there|that folder|the new folder)|" + _PLACE.replace("where", "where2") + r"))?"
                          r"(?: (?:saying|with the text|containing|that says) (?P<text>.{1,300}))?$")
_SAVE_SUMMARY = re.compile(r"^save (?:the |that |this |my )?(?:summary|summaries|report|findings) (?:to|as|in|into) (?:a )?(?:new )?"
                           r"(?:text )?file(?: (?:called|named) (?P<name>[a-z0-9][a-z0-9 ._-]{0,60}?))?"
                           r"(?: (?:in|inside) " + _PLACE + r")?$")
# "save that summary": the same new file, named summary, in Documents unless a folder is said. Not "save the report",
# which saves the report under state/reports (voice_os.report).
_SAVE_SUMMARY_SHORT = re.compile(r"^save (?:the |that |this |my )?(?:summary|summaries|findings)"
                                 r"(?: (?:in|inside|to|into) " + _PLACE + r")?$")
# The folder of the file "where is the file …" just found.
_FOUND_FOLDER = frozenset({"open that folder", "open the folder", "show that folder", "open the folder it is in",
                           "show me where it is", "open its folder"})
# Your own files, read only (voice_os.homefiles): "what did i download", "where is the file resume dot pdf".
_RECENT_DOWNLOADS = frozenset({"what did i download", "what did i just download", "what are my latest downloads",
                               "what are my recent downloads", "what is in my downloads folder", "what is in my downloads",
                               "list my downloads", "what was my last download"})
_FIND_HOME_FILE = re.compile(rf"^(?:where is|where's|find|look for|search for) (?:the |my )?file (?:called |named )?(?P<file>{_FILE_NAME})$"
                             rf"|^where (?:is|did i put|did i save) (?:the |my )?(?P<b>{_FILE_NAME})$")
# Read-only help with code and pages (voice_os.codehelp).
_READ_ONLY_HELP = {
    PROJECT_CHANGES: frozenset({"what changed in the project", "what changed in this project", "what did i change",
                                "show the git status", "what files changed", "what files did i change", "git status"}),
    EXPLAIN_FAILURES: frozenset({"why did the tests fail", "explain the test failures", "explain the failures",
                                 "why are the tests failing", "explain why the tests failed"}),
    SUMMARIZE_PAGE: frozenset({"summarize this page", "summarize the page", "give me a summary of this page",
                               "what is this page about"}),
    EXPLAIN_FILE: frozenset({"explain this file", "explain the file", "explain this code", "explain the code",
                             "what does this file do", "what does this code do"}),
}
# Menus by keyboard (voice_os.menus): "open the file menu", "next menu", "close the menu".
_OPEN_MENU = re.compile(r"^(?:open|show) (?:the |its )?(?P<menu>[a-z]+) menu$")
_MENU_MOVES = {
    "close": frozenset({"close the menu", "close this menu", "close menu", "close the menus"}),
    "next": frozenset({"next menu", "the next menu", "menu to the right"}),
    "previous": frozenset({"previous menu", "the previous menu", "menu to the left"}),
}
# A fix across the files the last failing test run points to (voice_os.fixes).
_PROPOSE_FIX = frozenset(
    {"propose a fix", "propose a fix for the failing tests", "propose a fix for the tests", "suggest a fix",
     "suggest a fix for the failing tests", "propose a fix for the test failures", "propose a fix for the failures"}
)
_CHANGE_COMMANDS = {
    SHOW_CHANGE: frozenset({"show the change", "show me the change", "read the change", "what is the change"}),
    APPLY_CHANGE: frozenset({"apply the change", "apply the proposed change", "apply the code change"}),
    UNDO_CHANGE: frozenset({"undo the change", "revert the change", "roll back the change", "rollback the change"}),
    DISCARD_CHANGE: frozenset({"discard the change", "drop the change", "forget the change", "throw away the change"}),
}
_THIS_PROJECT = frozenset({"this", "it", "this project", "this folder", "project", "the project", "its", "project's"})
_TEST_RESULTS = frozenset(
    {"explain the test results", "explain the results", "which tests failed", "what failed", "read the test results",
     "test results", "what were the test results"}
)
# The owner's directive's own wordings for capabilities that exist (DIRECTIVE_4 Phases 5 and 6; batch asked-skills,
# 2026-11-28). New phrases only, no tier moves: "check the git status", "show the git status of my current
# repository" and "git status of classroom os" are project_changes (before, "show … repository" opened a GitHub page);
# "summarize the failures" is test_results; "run the existing test suite" is run_tests, tier 2.
_ASKED_GIT_STATUS = re.compile(
    r"^(?:(?:check|show|show me|read|tell me|what is) )?(?:the )?git status"
    r"(?: of (?P<name>[a-z0-9][a-z0-9 .'-]{0,60}))?$"
)
_ASKED_CURRENT = frozenset({"current", "current project", "current repository", "current folder", "repository", "repo"})
_ASKED_RESULTS = frozenset({"summarize the failures", "summarize the result", "summarize the results",
                            "summarize the test results", "summarize the test failures"})
_ASKED_RUN_TESTS = frozenset({"run the existing test suite", "run the test suite", "run the existing tests"})
# DIRECTIVE_10 Phase D: a repository question with an approved project's spoken name is answered on this computer
# ("what changed in voice os", "is my voice os repository clean", "what branch is voice os on"); the name is resolved
# by projects.resolve, never by a model. "what changed since the last commit" is the project in view.
# The name is kept as said ("my voice project" may be a name the owner gave, files.load_library); _asked reads "the
# project", "my repository" and the like as the project in view, and projects.resolve drops "my" and "project".
# The words are a project's name only when they say so (the coordinator's answer 7, after review round 1): "the X
# project", "the project X", "my X repo", "the git status of X", or a name the grammar holds (_asked_known). Other
# words ("what changed in my files", "what changed in python", "is it clean") are left to what planned them before,
# and words that are an approved project's name only by the library's list are taken by voice_os.projectask. The
# name never takes "and …" or "then …" with it: "what changed in the project and run the tests" is two steps.
_ASKED_NAME = r"(?P<name>[a-z0-9][a-z0-9 .'-]{0,60}?)"
_ASKED_AROUND = re.compile(r"^(?:(?:the|my|this) )?(?:(?P<lead>project) )?(?P<core>.*?)"
                           r"(?: (?P<kind>project|repository|repo))?$")
_ASKED_THIS = frozenset({"", "project", "repository", "repo", "current", "current project", "current repository",
                         "current repo", "current folder"})
# This repository's own approved root (config/approved-roots.txt "voice-os ."); the other names the grammar holds are
# those of config/spoken-names.txt (parse.spoken_names).
_ASKED_OWN = ("voice os",)
_ASKED_REPO_QUESTIONS = (
    re.compile(rf"^what (?:has )?changed in {_ASKED_NAME}(?: since (?:the |my )?last commit)?$"),
    re.compile(rf"^is {_ASKED_NAME} clean$"),
    re.compile(rf"^(?:what|which) branch is {_ASKED_NAME} on$"),
)
_ASKED_SINCE = frozenset({"what changed since the last commit", "what has changed since the last commit",
                          "what changed since my last commit"})
# Phrases for the grammar with the name of a project; parse.command_phrases adds them for each spoken name too.
ASKED_NAMED = ("what changed in {name}", "is my {name} repository clean", "what branch is {name} on",
               "show the git status of {name}")
_ASKED_GRAMMAR = ("check the git status", "show the git status of my current repository", *sorted(_ASKED_RESULTS),
                  *sorted(_ASKED_RUN_TESTS), *sorted(_ASKED_SINCE), *(form.format(name="voice os") for form in ASKED_NAMED))


def _asked(phrase: str) -> Control | None:
    """The directive's wordings above, or None."""
    if phrase in _ASKED_RESULTS:
        return Control(TEST_RESULTS, {})
    if phrase in _ASKED_RUN_TESTS:
        return Control(RUN_TESTS, {"project": "this"})
    if phrase in _ASKED_SINCE:
        return Control(PROJECT_CHANGES, {"project": "this"})
    status = _ASKED_GIT_STATUS.match(phrase)
    found = status or next((match for match in (form.match(phrase) for form in _ASKED_REPO_QUESTIONS) if match), None)
    if found is None:
        return None
    name = (found.group("name") or "").strip()
    around = _ASKED_AROUND.match(name)
    if _JOINED.search(name) or around is None:
        return None
    core = around.group("core").strip()
    if (around.group("kind") and core in _ASKED_THIS) or (not around.group("lead") and core in _ASKED_THIS) or (
            status is not None and name in _THIS_PROJECT):
        return Control(PROJECT_CHANGES, {"project": "this"})
    if around.group("lead"):
        # "the project robotics lab": the name is the words after "project".
        name = core if not around.group("kind") else f"{core} {around.group('kind')}"
    if status is not None or around.group("lead") or around.group("kind") or _asked_known(core):
        return Control(PROJECT_CHANGES, {"project": name})
    return None


def asked_name(phrase: str) -> str:
    """The words a repository question names that the grammar left alone ("what changed in lab seven"), for
    voice_os.projectask to look up among the approved projects; "" for any other phrase."""
    found = next((match for match in (form.match(phrase) for form in _ASKED_REPO_QUESTIONS) if match), None)
    if found is None or _asked(phrase) is not None:
        return ""
    name = found.group("name").strip()
    around = _ASKED_AROUND.match(name)
    if _JOINED.search(name) or around is None or around.group("lead") or around.group("kind"):
        return ""
    return name


def _asked_known(core: str) -> bool:
    """A name the command grammar holds: this repository's, or one of config/spoken-names.txt."""
    from voice_os.parse import spoken_names

    said = " ".join(core.replace("-", " ").split())
    return said in _ASKED_OWN or said in spoken_names()
# "open classroom os in vs code", "open the voice os project in visual studio code". A trailing
# "project" stays in the name: "demo project" may be the root's own name (projects.resolve).
_OPEN_PROJECT = re.compile(
    r"^(?:open|show|load)(?: up)? (?:the |my )?(?P<name>[a-z0-9 .'-]{1,40}?)"
    r" in (?:vs code|visual studio code|visual studio|the editor)$"
)
# "click save", "press the sign in button", "click the second next", "tap on accept".
_CLICK = re.compile(
    r"^(?:click|press|tap|hit)(?: on)? (?:the )?(?:(?P<ord>first|second|third|fourth|fifth|last) )?"
    r"(?P<label>[a-z0-9][a-z0-9 .'-]{0,39}?)(?: button| link| tab| item| option| icon| box| menu)?$"
)
# A page's field or tab by what it is (Phase 7): "find the search box" clicks into the search field (a text box,
# never a button of the same name), "select the documentation tab" presses the page's tab. Both are clicks, with the
# click's checks and tiers (voice_os.clicks).
_FOCUS_FIELD = re.compile(r"^(?P<verb>find|go to|focus|focus on|click in|click into|put the cursor in|move to) "
                          r"(?:the )?(?P<label>[a-z0-9][a-z0-9 .'-]{0,29}?) (?P<field>box|field|bar)$")
_SELECT_TAB = re.compile(r"^(?:select|choose) (?:the )?(?P<label>[a-z0-9][a-z0-9 .'-]{0,39}?) tab$")
_SCREEN = frozenset(
    {
        "what is on my screen", "what is on the screen", "what am i looking at", "what do you see",
        "what's on my screen", "what's on the screen",
        "what can you see", "look at my screen", "look at the screen", "what is in front",
    }
)
_DESCRIBE_SCREEN = frozenset(
    {
        "describe my screen", "describe the screen", "summarize my screen", "summarize the screen",
        "explain my screen", "explain the screen", "what is this page about", "what is this about",
        "what's this page about", "what's this about",
    }
)
_WINDOWS = frozenset({"what windows are open", "which windows are open", "list my windows", "list the windows", "what is running"})
_JOINED = re.compile(r"\b(?:and|then)\b")
_FIND_TEXT = re.compile(
    r"^(?:(?:find|search for|look for) (?P<a>[a-z0-9 .'-]{1,60}?) on (?:the|this) page"
    r"|search the page for (?P<b>[a-z0-9 .'-]{1,60})"
    r"|(?:scroll|go|jump|skip) to (?:the )?(?P<c>[a-z0-9 .'-]{1,60}?) section"
    r"|find the (?P<d>[a-z0-9 .'-]{1,60}?) section"
    r"|scroll to (?:the )?(?P<e>[a-z0-9 .'-]{1,60}))$"
)

_ORDINALS = {
    "first": "1",
    "1st": "1",
    "second": "2",
    "2nd": "2",
    "third": "3",
    "3rd": "3",
    "fourth": "4",
    "4th": "4",
    "fifth": "5",
    "5th": "5",
    "sixth": "6",
    "6th": "6",
    "seventh": "7",
    "7th": "7",
    "eighth": "8",
    "8th": "8",
    "ninth": "9",
    "9th": "9",
    "tenth": "10",
    "10th": "10",
    "last": "last",
}
_PICK_VERB = r"(?:(?:play|open|watch|click|choose|pick|select|start|run)\s+(?:on\s+)?)?"
_PICK_ORDINAL = re.compile(
    rf"^{_PICK_VERB}(?:the\s+)?(?P<ord>{'|'.join(_ORDINALS)})"
    r"(?:\s+(?:one|video|videos|result|link|clip|you tube video|youtube video|you tube|youtube))?"
    r"(?:\s+(?:on the list|in the list|on the page|please))?$"
)
_PICK_NUMBER = re.compile(
    rf"^{_PICK_VERB}(?:the\s+)?(?:video|result|option|link)?\s*number\s+(?P<n>one|two|three|four|five|six|seven|eight|nine|ten|10|[1-9])$"
)
# "run one of the videos" and "run you tube video" on 2026-10-29 asked for a video to play.
_PICK_ANY = re.compile(
    r"^(?:play|open|watch|run|start|click)\s+"
    r"(?:one of the videos|one of them|one of these|a video|any video|you tube video|youtube video|a you tube video)$"
)

_SEEK_FORWARD = re.compile(
    r"^(?:(?:skip|jump|go|move|seek)\s+(?:ahead|forward|forwards)|fast\s+forward)"
    r"(?:\s+(?:by\s+)?(?P<amount>[a-z0-9 ]+?)\s+(?P<unit>seconds?|secs?|minutes?|mins?))?$"
)
_SEEK_BACK = re.compile(
    r"^(?:skip|jump|go|move|seek)\s+(?:back|backward|backwards)"
    r"\s+(?:by\s+)?(?P<amount>[a-z0-9 ]+?)\s+(?P<unit>seconds?|secs?|minutes?|mins?)$"
)
_REWIND = re.compile(
    r"^rewind(?:\s+(?:by\s+)?(?P<amount>[a-z0-9 ]+?)\s+(?P<unit>seconds?|secs?|minutes?|mins?))?$"
)
_SET_VOLUME = re.compile(
    r"^(?:(?:set|turn|change|put)\s+)?(?:the\s+)?(?:volume|sound)\s+(?:to\s+|at\s+)?"
    r"(?P<n>[a-z0-9 ]+?)(?:\s*(?:percent|per cent|%))?$"
)

_SYSTEM_COMMAND = re.compile(
    r"^(?:(?:run|execute|type|do)\s+)?(?:sudo|apt|apt get|aptitude|rm|chmod|chown|dd|mkfs|killall|kill all)\b"
)
_DELETE = re.compile(
    r"^(?:delete|remove|erase|wipe|empty|trash)\s+(?:all\s+|every\s+|the\s+|my\s+|this\s+|these\s+)*"
    r"(?:everything|files?|folders?|downloads?|documents?|desktop|pictures|photos|home|screenshots?|disk|drive)\b"
)
_POWER = re.compile(
    r"^(?:(?:shut\s*down|power\s+off|reboot)(?:\s+(?:the|my|this))?(?:\s+(?:computer|laptop|system|machine|pc))?"
    r"|(?:restart|turn\s+off|log\s+out|log\s+off|sign\s+out)\s+(?:the\s+|my\s+|this\s+)?"
    r"(?:computer|laptop|system|machine|pc|session))$"
)
_FORMAT = re.compile(r"^format\s+(?:the\s+|my\s+|this\s+)?(?:disk|drive|hard drive|usb|partition|computer)\b")

# Sounds and polite words heard before a control. "been" and "pen" are "open" misheard.
_LEAD = frozenset(
    {
        "oh",
        "uh",
        "um",
        "hmm",
        "hey",
        "okay",
        "ok",
        "please",
        "so",
        "well",
        "now",
        "just",
        "and",
        "can",
        "could",
        "would",
        "will",
        "you",
        "i",
        "want",
        "wanna",
        "to",
        "lets",
        "let's",
        "like",
        "been",
        "pen",
        "computer",
        # Her name (voice_os.parse.LAYLA_WAKES): "hey Layla scroll down".
        "layla",
    }
)
_TAIL = ("please", "now", "for me", "thanks", "thank you")
# The small command model cannot output these. Vosk warned "Ignoring word
# missing in vocabulary" for each one on 2026-10-30. They stay parseable.
_UNSPEAKABLE = frozenset({"unmute", "unpause", "sudo"})

_UNITS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
_TENS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_WORDS_FOR = {value: word for word, value in {**_UNITS, **_TENS}.items()}


def spoken_number(text: str) -> int | None:
    """Read "thirty", "forty five", "one hundred and fifty", "a", or digits.

    A lone "to" is two: the 2026-10-30 synthetic baseline heard
    "skip ahead two minutes" as "skip ahead to minutes".
    """
    tokens = [token for token in text.replace("%", " ").split() if token != "and"]
    if not tokens:
        return None
    if len(tokens) == 1:
        token = tokens[0]
        if token.isdigit():
            return int(token)
        if token in {"a", "an"}:
            return 1
        if token in {"to", "too"}:
            return 2
    current = 0
    for index, token in enumerate(tokens):
        if token in {"a", "an"} and index == 0:
            current = 1
        elif token.isdigit():
            current += int(token)
        elif token in _UNITS:
            current += _UNITS[token]
        elif token in _TENS:
            current += _TENS[token]
        elif token == "hundred":
            current = max(current, 1) * 100
        else:
            return None
    return current


def number_words(value: int) -> str:
    """Words for 0 to 150, the range the grammar lists."""
    if value in _WORDS_FOR:
        return _WORDS_FOR[value]
    if value >= 100:
        rest = value - 100
        return "one hundred" if rest == 0 else f"one hundred {number_words(rest)}"
    tens, units = divmod(value, 10)
    return f"{_WORDS_FOR[tens * 10]} {_WORDS_FOR[units]}"


def _strip(norm: str) -> str:
    words = norm.strip(" ?.!,").split()
    while words and words[0] in _LEAD:
        words = words[1:]
    phrase = " ".join(words)
    changed = True
    while changed:
        changed = False
        for tail in _TAIL:
            if phrase.endswith(" " + tail):
                phrase = phrase[: -len(tail) - 1].strip()
                changed = True
    return phrase


def control_command(norm: str) -> Control | None:
    """Return the control in this phrase, or None when it is not a control."""
    phrase = _strip(normalize(norm))
    if not phrase:
        return None
    refusal = refusal_line(phrase)
    if refusal:
        return Control(refusal=refusal)
    if phrase in _PAGE:
        return Control(PAGE, {"action": _PAGE[phrase]})
    if phrase in _MEDIA:
        return Control(MEDIA, {"action": _MEDIA[phrase]})
    if phrase in _PLAYING:
        return Control(PLAYING, {})
    if phrase in _VOLUME:
        return Control(VOLUME, {"change": _VOLUME[phrase]})
    if phrase in _LOUDNESS:
        return Control(LOUDNESS, {})
    if phrase in _RESULTS:
        return Control(RESULTS, {})
    if phrase in _SYSTEM:
        return Control(SYSTEM, {"topic": _SYSTEM[phrase]})
    if phrase.startswith("how much disk space") or phrase.startswith("how much free space"):
        return Control(SYSTEM, {"topic": "disk"})
    if phrase in _SCREEN:
        return Control(SCREEN, {})
    if phrase in _DESCRIBE_SCREEN:
        return Control(DESCRIBE_SCREEN, {})
    if phrase in _WINDOWS:
        return Control(WINDOWS, {})
    if phrase in _COPY:
        return Control(COPY, {})
    if phrase in _RECALL:
        return Control(RECALL, {})
    window = _window(phrase)
    if window is not None:
        return window
    found = _FOCUS_FIELD.match(phrase)
    # "go to the search bar" keeps its older meaning: a bar of Firefox or VS Code itself, not a page's field.
    if (found and found.group("label") not in {"address", "url", "location", "tab", "task", "status", "menu"}
            and not (found.group("verb") == "go to" and found.group("field") == "bar")):
        return Control(CLICK, {"label": f"{found.group('label')} {found.group('field')}", "index": "only"})
    found = _SELECT_TAB.match(phrase)
    if found and found.group("label") not in {"next", "previous", "last", "new", "other", "closed"}:
        return Control(CLICK, {"label": found.group("label"), "index": "only"})
    click = _click(phrase)
    if click is not None:
        return click
    found = _OPEN_FOLDER.match(phrase)
    if found:
        return Control(OPEN_FOLDER, {"folder": found.group("name")})
    research = research_search(phrase)
    if research is not None:
        return Control(SEARCH_RESEARCH, {"site": research[0], "query": research[1]})
    agent = agent_named(phrase)
    if agent is not None:
        return Control(OPEN_AGENT, {"agent": agent.key})
    if phrase in _FOUND_FOLDER:
        return Control(OPEN_FOLDER, {"folder": "found"})
    if phrase in _RECENT_DOWNLOADS:
        return Control(RECENT_DOWNLOADS, {})
    found = _SAVE_SUMMARY.match(phrase) or _SAVE_SUMMARY_SHORT.match(phrase)
    if found:
        named = found.groupdict().get("name")
        return Control(SAVE_SUMMARY, {"name": named or "summary", "where": found.group("where") or "documents"})
    found = _CREATE_FOLDER.match(phrase)
    if found:
        return Control(CREATE_FOLDER, {"name": found.group("name"), "where": found.group("where") or "home"})
    found = _CREATE_FILE.match(phrase)
    if found:
        where = found.group("it") or found.group("where2") or "home"
        return Control(CREATE_FILE, {"name": found.group("name") or "notes", "where": where,
                                     "text": found.group("text") or "-"})
    found = _MOVE_DOWNLOAD.match(phrase)
    if found:
        return Control(MOVE_DOWNLOAD, {"file": "newest", "to": found.group("to")})
    if phrase in _MOVE_BACK:
        return Control(MOVE_BACK, {})
    found = _PROJECT_SUMMARY.match(phrase)
    if found:
        name = (found.group("name") or "").strip()
        return Control(PROJECT_SUMMARY, {"project": name if name and name not in {"current", "this", "my"} else "this"})
    found = _FIND_HOME_FILE.match(phrase)
    if found:
        return Control(FIND_HOME_FILE, {"file": found.group("file") or found.group("b")})
    found = _OPEN_FILE.match(phrase)
    if found and _JOINED.search(phrase) is None:
        line = spoken_number(found.group("line")) if found.group("line") else 0
        if line is not None:
            return Control(OPEN_FILE, {"project": "this", "file": (found.group("a") or found.group("b")).strip(),
                                       "line": str(line)})
    found = _OPEN_PROJECT.match(phrase)
    if found and _JOINED.search(phrase) is None:
        name = found.group("name").strip()
        return Control(OPEN_PROJECT, {"project": "this" if name in _THIS_PROJECT else name})
    asked = _asked(phrase)
    if asked is not None:
        return asked
    if phrase in _TEST_RESULTS:
        return Control(TEST_RESULTS, {})
    for capability, phrases in _READ_ONLY_HELP.items():
        if phrase in phrases:
            arguments = {"project": "this", "file": "this"} if capability == EXPLAIN_FILE else {}
            return Control(capability, {"project": "this"} if capability == PROJECT_CHANGES else arguments)
    found = _OPEN_MENU.match(phrase)
    if found:
        from voice_os.menus import MENU_NAMES

        name = found.group("menu")
        if name in MENU_NAMES:
            return Control(MENU, {"action": "open", "menu": name})
    for action, phrases in _MENU_MOVES.items():
        if phrase in phrases:
            return Control(MENU, {"action": action, "menu": "this"})
    if phrase in _LIST_CONTROLS:
        return Control(LIST_CONTROLS, {})
    for capability, phrases in _CHANGE_COMMANDS.items():
        if phrase in phrases:
            return Control(capability, {})
    if phrase in _PROPOSE_FIX:
        return Control(PROPOSE_FIX, {"project": "this"})
    found = _PROPOSE_TESTS.match(phrase)
    if found:
        what = found.group("what").strip()
        named = _NAMED_FILE.match(what)
        return Control(PROPOSE_TESTS, {"project": "this", "file": named.group("file") if named else "this", "what": what})
    found = _PROPOSE_CHANGE.match(phrase)
    if found:
        return Control(PROPOSE_CHANGE, {"project": "this", "file": (found.group("file") or "this").strip(),
                                        "instruction": found.group("instruction").strip()})
    found = _RUN_TESTS.match(phrase)
    if found and _JOINED.search(phrase) is None:
        name = (found.group("a") or found.group("b") or "").strip()
        return Control(RUN_TESTS, {"project": "this" if not name or name in _THIS_PROJECT else name})
    # "ask claude to explain the architecture" goes to Claude; without the name, to the local model.
    claude = re.match(r"^(?:ask|use) claude (?:to )?", phrase)
    found = _EXPLAIN.match(phrase[claude.end():] if claude else phrase)
    if found and _JOINED.search(phrase) is None:
        name = (found.group("a") or found.group("b") or "").strip()
        project = "this" if name in {"", "this", "the", "this project", "project"} else name
        return Control(EXPLAIN_CLAUDE if claude else EXPLAIN, {"project": project})
    browsing = _browsing(phrase)
    if browsing is not None:
        return browsing
    seek = _seek(phrase)
    if seek is not None:
        return seek
    volume = _volume(phrase)
    if volume is not None:
        return volume
    picked = _pick(phrase)
    if picked is not None:
        return picked
    return _pack(phrase)


def _pack(phrase: str) -> Control | None:
    """A phrase of a capability pack (voice_os.packs), tried after every older phrase so none changes meaning."""
    found = packs.match(phrase)
    if found is None:
        return None
    if isinstance(found, str):
        return Control(refusal=found)
    return Control(found[0], dict(found[1]))


def _click(phrase: str) -> Control | None:
    from voice_os.agent import starts_command
    from voice_os.clicks import KEY_LABELS, ORDINALS, PRONOUNS

    found = _CLICK.match(phrase)
    if found is None:
        return None
    # "click save and open firefox" is two commands; "click save and send" is one label.
    if any(starts_command(part.strip()) for part in _JOINED.split(phrase)[1:]):
        return None
    if _pick(phrase) is not None:
        # "click the first video", "click on the second link": a result by its place, as before clicks by words.
        return None
    from voice_os.hints import hint_number
    from voice_os.keyactions import takes

    if hint_number(phrase) is not None:
        # "click twelve": a number that "show numbers" put on the screen (voice_os.hints), not words on a control.
        return None
    if takes(phrase):
        # "press control shift p", "hit escape", "click here": keys and the pointer (voice_os.keyactions), whose
        # tiers make Enter wait for "approve submit".
        return None
    label = found.group("label").strip()
    # No control's words end in "and": the speech model hears "sign in" as "sign and".
    label = re.sub(r" and$", " in", label)
    if label in PRONOUNS:
        return Control(refusal="Say the words on the control, such as click save.")
    if label in KEY_LABELS or label.endswith(" key"):
        return Control(refusal="Keys are pressed, not clicked: say press and the key, such as press escape.")
    index = ORDINALS[found.group("ord")] if found.group("ord") else "only"
    return Control(CLICK, {"label": label, "index": index})


def window_name(what: str) -> str:
    """"this" for the window in use, an allowlisted app's key, or "" when it is neither."""
    from voice_os.apps import resolve_app

    what = re.sub(r"\s+window$", "", what.strip()) if what.strip() not in _THIS_WINDOW else what.strip()
    if what in _THIS_WINDOW:
        return "this"
    app = resolve_app(re.sub(r"^the\s+", "", what))
    return app.key if app is not None else ""


def _window(phrase: str) -> Control | None:
    found = _WINDOW_VERB.match(phrase)
    if found:
        target = window_name(found.group("what") or "")
        if target:
            verb = found.group("verb").replace("ise", "ize")
            return Control(WINDOW, {"action": verb, "window": target})
        return None
    found = _CLOSE_WINDOW.match(phrase)
    if found and _JOINED.search(phrase) is None:
        target = window_name(found.group("what"))
        if target:
            from voice_os.windows import unbound

            # The window itself is named when the step is asked (voice_os.windows.bind_close_window).
            return Control(CLOSE_WINDOW, {"window": target, **unbound()})
    return None


def _browsing(phrase: str) -> Control | None:
    if phrase in _READ_PAGE:
        return Control(READ_PAGE, {})
    if phrase in _READ_SELECTION:
        return Control(READ_SELECTION, {})
    if phrase in _OPEN_README:
        return Control(OPEN_README, {})
    if phrase in _OPEN_FIRST_REPO:
        return Control(OPEN_REPO, {"name": "1"})
    # "open git hub and find my classroom os repository" is two steps, not one name.
    joined = _JOINED.search(phrase) is not None
    if phrase in _OWN_REPOS:
        return Control(OWN_REPOS, {})
    found = _OWN_REPO.match(phrase)
    if found and not joined and found.group("name") not in _ORDINALS:
        return Control(OWN_REPO, {"name": found.group("name")})
    found = _FIND_REPO.match(phrase)
    if found and not joined:
        return Control(FIND_REPO, {"name": found.group("name")})
    found = _OPEN_REPO.match(phrase)
    if found and not joined and found.group("name") not in _ORDINALS:
        return Control(OPEN_REPO, {"name": found.group("name")})
    found = _SWITCH_TAB.match(phrase)
    if found and not joined:
        return Control(SWITCH_TAB, {"name": found.group("a") or found.group("b")})
    found = _FIND_TEXT.match(phrase)
    if found:
        text = next(group for group in found.groups() if group)
        # "find the installation on the page": the article only narrows the search.
        text = re.sub(r"^(?:the|a|an) (?=\S)", "", text)
        return Control(FIND_TEXT, {"text": text})
    return None


def refusal_line(phrase: str) -> str:
    """Spoken refusal for a request Voice OS never runs. Empty when there is none."""
    if _SYSTEM_COMMAND.match(phrase):
        return "I will not run system commands. Voice OS has no shell."
    if _DELETE.match(phrase):
        return "I will not delete files by voice. Nothing was deleted."
    if _POWER.match(phrase):
        return "I will not shut down, restart, or log out this computer."
    if _FORMAT.match(phrase):
        return "I will not format a disk."
    return ""


def _seconds(amount: str | None, unit: str | None) -> int | None:
    if amount is None or unit is None:
        return 10
    value = spoken_number(amount)
    if value is None or value <= 0:
        return None
    return value * 60 if unit.startswith("min") else value


def _seek(phrase: str) -> Control | None:
    for pattern, sign in ((_SEEK_FORWARD, 1), (_SEEK_BACK, -1), (_REWIND, -1)):
        match = pattern.match(phrase)
        if match is None:
            continue
        seconds = _seconds(match.group("amount"), match.group("unit"))
        if seconds is None:
            return None
        if seconds > MAX_SEEK_SECONDS:
            return Control(refusal="That is longer than three hours. Say a shorter time.")
        return Control(SEEK, {"seconds": str(sign * seconds)})
    return None


def _volume(phrase: str) -> Control | None:
    match = _SET_VOLUME.match(phrase)
    if match is None:
        return None
    value = spoken_number(match.group("n"))
    if value is None:
        return None
    if value > MAX_VOLUME:
        return Control(refusal=f"I keep the volume at {MAX_VOLUME} percent or lower.")
    return Control(VOLUME, {"change": str(value)})


def _pick(phrase: str) -> Control | None:
    match = _PICK_ORDINAL.match(phrase)
    if match is not None:
        return Control(PICK, {"index": _ORDINALS[match.group("ord")]})
    match = _PICK_NUMBER.match(phrase)
    if match is not None:
        raw = match.group("n")
        index = raw if raw.isdigit() else str(_UNITS[raw])
        return Control(PICK, {"index": index})
    if _PICK_ANY.match(phrase):
        return Control(PICK, {"index": "1"})
    return None


_PAGE_GOALS = {
    "down": "Scroll down.",
    "up": "Scroll up.",
    "top": "Scroll to the top.",
    "bottom": "Scroll to the bottom.",
    "back": "Go back a page.",
    "forward": "Go forward a page.",
    "reload": "Reload the page.",
    "new_tab": "Open a new tab.",
    "close_tab": "Close this tab.",
    "reopen_tab": "Reopen the last closed tab.",
    "next_tab": "Switch to the next tab.",
    "previous_tab": "Switch to the previous tab.",
}
_MEDIA_GOALS = {
    "pause": "Pause the video.",
    "play": "Play the video.",
    "next": "Play the next video.",
    "previous": "Play the previous video.",
}
_PLACES = {"1": "first", "2": "second", "3": "third", "4": "fourth", "5": "fifth", "last": "last"}


def _window_label(window: str) -> str:
    from voice_os.apps import resolve_app

    app = resolve_app(window) if window != "this" else None
    return f"the {app.label} window" if app is not None else "the window you were using"


def goal_line(capability: str, arguments: dict[str, str]) -> str:
    """The task goal for one control, as shown in the plan and the audit log."""
    route = arguments.get("route", "local")
    if route != "local":
        # A cloud route (voice_os.registry.ROUTED, voice_os.cloudsend.SENDS), read inside "Say approve to ...": what
        # leaves, and for whom.
        what = sent_phrase(capability, arguments)
        spoken = {key: value for key, value in arguments.items() if key not in {"route", "sends"}}
        doing = _lowered(goal_line(capability, spoken)).replace(" with the local model", "")
        return f"send {what} to {route_phrase(route)}, to {doing}"
    if capability == SCREEN:
        return "Say what is on the screen."
    if capability == DESCRIBE_SCREEN:
        return "Describe the screen with the local model."
    if capability == WINDOWS:
        return "List the open windows."
    if capability in {EXPLAIN, EXPLAIN_CLAUDE}:
        project = arguments.get("project", "this")
        whose = "this project's" if project == "this" else f"the {project}"
        if capability == EXPLAIN:
            return f"Explain {whose} architecture with the local model."
        # Read inside "Say approve to ...": the person hears that files leave the computer.
        return f"send {whose} files to Claude Opus 5.5 to explain its architecture"
    if capability == COPY:
        return "Copy the selected text."
    if capability == RECALL:
        return "Say the last finished actions."
    if capability == CLICK:
        place = {"only": "", "last": "last "}.get(arguments.get("index", ""), "")
        if not place and arguments.get("index", "").isdigit():
            place = {"1": "first ", "2": "second ", "3": "third ", "4": "fourth ", "5": "fifth "}[arguments["index"]]
        # Read inside "Say approve submit to ..." when the label sends or deletes, so it stays lower case.
        from voice_os.clicks import context_phrase, control_phrase

        label = arguments.get("label", "")
        return (f"click the {place}{label} control{context_phrase(label, arguments.get('context', ''))}"
                f"{control_phrase(arguments)}")
    if capability == OPEN_PROJECT:
        project = arguments.get("project", "this")
        return f"Open {'this project' if project == 'this' else project} in VS Code."
    if capability == RUN_TESTS:
        project = arguments.get("project", "this")
        # Read inside "Say approve to ...": tests run the project's own code.
        return f"run the declared tests of {'this project' if project == 'this' else project}, which runs its code here"
    if capability == TEST_RESULTS:
        return "Say the last test results."
    if capability == PROPOSE_FIX:
        return "Propose a fix for the failing tests, across the files they point to."
    if capability == PROPOSE_CHANGE:
        where = "the file open in VS Code" if arguments.get("file", "this") == "this" else arguments.get("file", "")
        return f"Propose a code change to {where}: {arguments.get('instruction', '')}."
    if capability == SHOW_CHANGE:
        return "Show the proposed code change."
    if capability == EXPLAIN_FILE:
        return "Explain the file open in VS Code."
    if capability == SEARCH_RESEARCH:
        source = RESEARCH_SOURCES.get(arguments.get("site", ""))
        return f"Search {source.label if source else 'that site'} for {arguments.get('query', '')}."
    if capability == OPEN_AGENT:
        agent = AGENTS.get(arguments.get("agent", ""))
        return f"Open {agent.label if agent else 'the coding agent'} in VS Code."
    if capability == OPEN_FOLDER:
        if arguments.get("folder") == "found":
            return "Open the folder of the file just found in the file manager."
        return f"Open your {arguments.get('folder', 'home')} folder in the file manager."
    if capability == RECENT_DOWNLOADS:
        return "Say your newest downloads."
    if capability == MOVE_DOWNLOAD:
        # Read inside "Say approve to ...", so it stays lower case.
        file = arguments.get("file", "newest")
        what = "your newest download" if file == "newest" else f"{file} from Downloads"
        return f"move {what} to your {arguments.get('to', 'documents')} folder"
    if capability == MOVE_BACK:
        return "move the file just moved back to your downloads folder"
    if capability == SAVE_SUMMARY:
        return f"Save the page summaries as a text file called {arguments.get('name', 'summary')} in your {arguments.get('where', 'documents')} folder."
    if capability == CREATE_FOLDER:
        return f"Make a folder called {arguments.get('name', '')} in your {arguments.get('where', 'home')} folder."
    if capability == CREATE_FILE:
        where = arguments.get("where", "home")
        place = "the folder just made" if where in {"it", "there", "that folder", "the new folder"} else f"your {where} folder"
        return f"Make a text file called {arguments.get('name', 'notes')} in {place}."
    if capability == PROJECT_SUMMARY:
        where = "the project in view" if arguments.get("project", "this") == "this" else arguments.get("project", "")
        return f"Write a summary of {where} and open it in the text editor."
    if capability == FIND_HOME_FILE:
        # The file's name stays out of the goal, which the audit log keeps.
        return "Find a file by name in your home folders."
    if capability == PROPOSE_TESTS:
        return f"Propose a new test file for {arguments.get('what', 'the file open in VS Code')}."
    if capability == OPEN_FILE:
        line = arguments.get("line", "0")
        return f"Open {arguments.get('file', 'the file')} in VS Code" + (f" at line {line}." if line != "0" else ".")
    if capability == PROJECT_CHANGES:
        return "Say what changed in the project since its last commit."
    if capability == EXPLAIN_FAILURES:
        return "Explain why the last test run failed."
    if capability == SUMMARIZE_PAGE:
        return "Summarize the page in front."
    if capability == MENU:
        action, menu = arguments.get("action", ""), arguments.get("menu", "")
        return {"open": f"Open the {menu} menu.", "close": "Close the open menu.",
                "next": "Move to the next menu.", "previous": "Move to the previous menu."}.get(action, "Use a menu.")
    if capability == LIST_CONTROLS:
        return "List what can be clicked by name."
    if capability == APPLY_CHANGE:
        # Read inside "Say approve to ...".
        return "apply the proposed code change to its file and run the project's tests"
    if capability == UNDO_CHANGE:
        removes = arguments.get("removes", "")
        if removes:
            # voice_os.patches.bind_undo_change: undoing deletes the files the change made, and the ask says so.
            what = "the new files it made" if ", " in removes else "the new file it made"
            return f"undo the change, which deletes {removes}, {what}"
        return "put the changed file back as it was before the change"
    if capability == DISCARD_CHANGE:
        return "Discard the proposed code change."
    if capability == WINDOW:
        return f"{arguments.get('action', 'change').capitalize()} {_window_label(arguments.get('window', 'this'))}."
    if capability == CLOSE_WINDOW:
        from voice_os.windows import window_said

        # Read inside "Say approve to ...", so it stays lower case. Once bound it names the window it closes.
        return f"close {window_said(arguments, _window_label(arguments.get('window', 'this')))}"
    if capability == PAGE:
        return _PAGE_GOALS.get(arguments.get("action", ""), "Control the page.")
    if capability == MEDIA:
        return _MEDIA_GOALS.get(arguments.get("action", ""), "Control the video.")
    if capability == SEEK:
        seconds = int(arguments.get("seconds", "0") or 0)
        minutes, rest = divmod(abs(seconds), 60)
        parts = [f"{minutes} minute" + ("" if minutes == 1 else "s")] if minutes else []
        if rest:
            parts.append(f"{rest} second" + ("" if rest == 1 else "s"))
        span = " and ".join(parts)
        return f"Skip ahead {span}." if seconds > 0 else f"Go back {span}."
    if capability == PLAYING:
        return "Say what is playing."
    if capability == VOLUME:
        change = arguments.get("change", "")
        words = {
            "up": "Turn the volume up.",
            "down": "Turn the volume down.",
            "mute": "Mute the sound.",
            "unmute": "Unmute the sound.",
        }
        return words.get(change, f"Set the volume to {change} percent.")
    if capability == LOUDNESS:
        return "Read the volume."
    if capability == PICK:
        return f"Play the {_PLACES.get(arguments.get('index', ''), 'chosen')} video."
    if capability == RESULTS:
        return "Read the video results."
    if capability == SYSTEM:
        return "Report memory use." if arguments.get("topic") == "memory" else "Report free disk space."
    browsing = {
        READ_PAGE: "Read this page.",
        READ_SELECTION: "Read the selected text.",
        OPEN_README: "Open the README.",
        OWN_REPOS: "Open your repositories on GitHub.",
        OWN_REPO: f"Open your {arguments.get('name', '')} repository on GitHub.",
        FIND_TEXT: f"Find {arguments.get('text', '')} on the page.",
        SWITCH_TAB: f"Switch to the {arguments.get('name', '')} tab.",
        FIND_REPO: f"Find the {arguments.get('name', '')} repository on GitHub.",
    }
    if capability == OPEN_REPO:
        name = arguments.get("name", "")
        return "Open the first repository." if name == "1" else f"Open the {name} repository."
    packed = packs.capabilities().get(capability)
    if packed is not None and packed.goal is not None:
        return packed.goal(arguments)
    return browsing.get(capability, "Run a control.")


# The company that made a model, from its id ("openai/gpt-oss-120b" at Groq is still OpenAI's model).
_MAKERS = {"deepseek": "DeepSeek", "openai": "OpenAI", "gpt": "OpenAI", "qwen": "Qwen", "meta-llama": "Meta",
           "llama": "Meta", "google": "Google", "gemini": "Google", "mistralai": "Mistral", "mistral": "Mistral",
           "anthropic": "Anthropic", "claude": "Anthropic", "nvidia": "NVIDIA", "moonshotai": "Moonshot",
           "kimi": "Moonshot", "x-ai": "xAI", "grok": "xAI"}


def _maker(model: str) -> str:
    head = model.split("/", 1)[0] if "/" in model else model
    for prefix, maker in _MAKERS.items():
        if head == prefix or (("/" not in model) and head.startswith(prefix)):
            return maker
    return head.split("-", 1)[0] or model


def _joined(words: list[str], last: str) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" {last} {words[-1]}"


# What a step of cloudsend.SENDS sends, by its bound "sends" (I-1; docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md §2, D2).
_SENT = {
    "words": "your words",
    "words,results": "your words and the search results on the screen",
    "words,options": "your words and the options in that list",
    "words,themes": "your words and every installed theme",
    "words,folders": "your words and your folder list (each folder's name, where it is and what it holds)",
}


def sent_phrase(capability: str, arguments: dict[str, str]) -> str:
    """What a step sends to a cloud model, as its question says it: a page's title and text, the person's words and
    the list they choose from (cloudsend.SENDS), the words on the screen or project files (registry.ROUTED)."""
    sends = arguments.get("sends")
    if sends == "page":
        return "this page's title and text" if capability == SUMMARIZE_PAGE else "that page's title and text"
    if sends is not None:
        # Only cloudsend.KINDS reach here (registry.validate); anything else is said as widely as it could be.
        return _SENT.get(sends, "your words and what the window in use shows")
    return "the words on the screen" if capability == DESCRIBE_SCREEN else "project files"


def route_phrase(route: str) -> str:
    """The cloud models a bound route (voice_os.llm.route_label) may reach, said briefly: their makers in order and
    the services they go through ("DeepSeek, then OpenAI models through OpenRouter, cloud models each named in the
    plan"; "show the plan" says them). Every model is in the route itself, which is bound, audited and in the plan
    (voice_os.task.describe). A route of stand-ins without a service names each one in order."""
    names = route.split(", ")
    if all(" at " in name for name in names):
        makers = list(dict.fromkeys(_maker(name.rsplit(" at ", 1)[0]) for name in names))
        hosts = list(dict.fromkeys(name.rsplit(" at ", 1)[1] for name in names))
        return f"{', then '.join(makers)} models through {_joined(hosts, 'and')}, cloud models each named in the plan"
    if len(names) == 1:
        return f"{names[0]}, a cloud model"
    later = "".join(f", or if that fails {name}" for name in names[2:])
    return f"{names[0]}, or if it fails {names[1]}{later}, cloud models"


def _lowered(goal: str) -> str:
    text = goal.rstrip(".")
    return text[:1].lower() + text[1:]


def preview_line(capability: str, arguments: dict[str, str]) -> str:
    return f"I would {_lowered(goal_line(capability, arguments))}."


def blocked_line(capability: str, arguments: dict[str, str]) -> str:
    return f"Read only mode will not {_lowered(goal_line(capability, arguments))}."


# One or two phrases per meaning. Vosk turns a grammar into a word model
# weighted by how often each word occurs, so every synonym added here pulls
# short commands toward its words: with all synonyms and twenty "percent"
# phrases, the 2026-10-30 evaluation heard "pause" as "percent". The parser
# still accepts every synonym, and a page's free-speech pass hears them too.
_CLICK_WORDS = (
    "send", "save", "save as", "file", "edit", "view", "help", "next", "more", "sign in", "log in", "submit",
    "cancel", "ok", "yes", "no", "close", "open", "new", "search", "settings", "done", "continue", "back",
    "reply", "delete", "accept", "subscribe", "download",
)
_GRAMMAR = (
    "scroll down",
    "scroll up",
    "page down",
    "page up",
    "scroll to the top",
    "scroll to the bottom",
    "go back",
    "go forward",
    "reload the page",
    "refresh the page",
    "new tab",
    "close this tab",
    "maximize the window",
    "maximize it",
    "minimize it",
    "minimize the window",
    "restore the window",
    "close this window",
    "copy that",
    "what was i doing",
    "run the tests",
    "run its tests",
    "explain the test results",
    "which tests failed",
    "examine its architecture",
    "task history",
    "resume the task",
    "cancel the task",
    "what can i click",
    "propose a fix for the failing tests",
    "what changed in the project",
    "open the file read me dot md",
    "open my downloads folder",
    "open my documents folder",
    "what did i download",
    "where is the file read me dot md",
    "open that folder",
    "write a summary of my current project",
    "move my newest download to my documents folder",
    "move it back",
    "create a folder called notes in my home folder",
    "create a text file inside it",
    "why did the tests fail",
    "summarize this page",
    "save that summary",
    "explain this file",
    "open the file menu",
    "open the edit menu",
    "open the view menu",
    "open the help menu",
    "next menu",
    "previous menu",
    "close the menu",
    "show the change",
    "apply the change",
    "undo the change",
    "discard the change",
    "make it shorter",
    "make it more formal",
    "make it friendlier",
    "fix the grammar",
    "explain the architecture",
    "what is on my screen",
    "describe my screen",
    "what windows are open",
    "explain the project architecture",
    "reopen the tab",
    "next tab",
    "previous tab",
    "pause the video",
    "stop the video",
    "play the video",
    "resume the video",
    "next video",
    "previous video",
    "play",
    "what is playing",
    "skip ahead",
    "fast forward",
    "rewind",
    "skip ahead ten seconds",
    "skip ahead thirty seconds",
    "skip ahead a minute",
    "skip ahead two minutes",
    "skip ahead five minutes",
    "skip ahead ten minutes",
    "go back ten seconds",
    "go back thirty seconds",
    "go back a minute",
    "go back two minutes",
    "volume up",
    "volume down",
    "turn it up",
    "turn it down",
    "louder",
    "quieter",
    "mute",
    "mute everything",
    "mute the sound",
    "un mute",
    "sound on",
    "turn the sound on",
    "what is the volume",
    *(f"volume to {number_words(level)} percent" for level in range(10, 101, 10)),
    *(f"play the {place} video" for place in ("first", "second", "third", "fourth", "fifth", "last")),
    "the first one",
    "the second one",
    "the third one",
    "play one of the videos",
    "read the results",
    "read this page",
    "read this article",
    "find the search box",
    "click in the search box",
    "go to the search field",
    "select the documentation tab",
    "select the installation tab",
    "read the selection",
    "open its read me",
    "open the repository",
    "my repositories",
    "open my repositories",
    "return to git hub",
    "go back to you tube",
    "what are the results",
    "what is using my memory",
    "memory usage",
    "how much disk space do i have",
    "disk space",
    "delete everything in downloads",
    "run apt upgrade",
    "shut down the computer",
    # Common control words as whole phrases: on synthetic speech the free pass heard "click send"
    # as "click sam", "click save as" as "click save us" and "click file" as "play fire" (2026-10-31).
    *(f"click {label}" for label in _CLICK_WORDS),
    *_ASKED_GRAMMAR,
)


def control_phrases() -> list[str]:
    """Phrases for the command grammar. Each one parses to the control it names."""
    return [phrase for phrase in _GRAMMAR if not _UNSPEAKABLE.intersection(phrase.split())]
