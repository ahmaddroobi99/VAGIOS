"""Write tests/fixtures/parse-golden.json: what every known phrase parses to now.

    .venv/bin/python scripts/parse_golden.py            # rewrite the whole file from the current code
    .venv/bin/python scripts/parse_golden.py --add      # add phrases not yet recorded; keep the recorded ones

tests/test_parse_golden.py then fails when a recorded phrase starts to mean something else, so a new command
cannot quietly take over an older one ("open <anything>" eating "open firefox"). A deliberate change is made by
editing the recorded entry, with the reason in docs/DECISIONS.md.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.parse import _page_phrases, command_phrases, parse, strip_aios  # noqa: E402
from voice_os.ptt import _words  # noqa: E402

GOLDEN = ROOT / "tests" / "fixtures" / "parse-golden.json"
# Phrases that must keep meaning what they mean, beyond the grammar: dictation, near misses, open-ended opens.
PROBES = (
    "hello world this is a test",
    "the meeting is at three pm tomorrow",
    "open your mind to new ideas",
    "open the door for me please",
    "open calculator",
    "open gimp",
    "open reddit",
    "open stack overflow",
    "open lichess",
    "focus explorer",
    "toggle the sidebar",
    "zoom in",
    "zoom out",
    "press enter",
    "press control shift p",
    "go to line forty two",
    "where am i",
    "what can i do here",
    "show numbers",
    "click twelve",
    "scroll down five times",
    "next tab",
    "previous tab",
    "close the tab",
    "reopen the closed tab",
    "go to tab three",
    "show desktop",
    "switch window",
    "next workspace",
    "take a screenshot",
    "show the details",
    "hide the details",
    "open the details",
    "open details",
    "open the details window",
    # Parts of an editor, a browser or the file manager: the keys pack's key action, never a web search, and the
    # settings and the terminal as they were.
    "open quick open",
    "go to quick open",
    "open a new terminal",
    "open new terminal",
    "go to new terminal",
    "open the terminal panel",
    "show the terminal panel",
    "open the integrated terminal",
    "show the integrated terminal",
    "open the panel",
    "open the sidebar",
    "open the side bar",
    "open command palette",
    "open search view",
    "go to the search view",
    "open new document",
    "open the history",
    "open the bookmarks",
    "open incognito",
    "open an incognito window",
    "open developer tools",
    "open search",
    "open the search",
    "go to the search",
    "open find",
    "open the preview",
    "open the markdown preview",
    "go to symbol",
    "open settings",
    "go to settings",
    "show disk usage",
    "what is my ip address",
    "list the processes",
    "scroll town",
    "open fire folks",
    "search for cats",
    "search the web for robots",
    "search you tube for kalman filter tutorials",
    "open the lab projects folder on my desktop",
    "open claude code",
    "open nvidia blog",
    "search deep mind for robot learning",
    "new tab",
    "go back",
    "copy that",
    "paste it",
    "undo",
    "select all",
    "save the file",
    "close this window",
    "minimize the window",
    # Coding agents (Phase 7): a request to an agent is a job when no terminal runs it; "ask claude to explain the
    # architecture" keeps its older meaning (the Claude API), and "stop codex" ends only the Codex job.
    "ask claude to explain the architecture",
    "ask codex to inspect my robotics repository and explain the failing tests",
    "ask claude code to explain the failing tests",
    "stop codex",
    "stop claude code",
    # Coding-agent pipelines (Phase 10): requests to agents joined by "then" are one pipeline of read-only jobs, never
    # one Codex request holding the rest; "stop the pipeline" cancels only the pipeline.
    "ask codex to find why the tests fail then ask claude code to review that answer",
    "ask codex to explain the failing tests and then tell claude code to check it",
    "stop the pipeline",
)


def _voice_eval_phrases() -> list[str]:
    tree = ast.parse((ROOT / "scripts" / "voice_eval.py").read_text(encoding="utf-8"))
    found: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "COMMANDS":
            for item in ast.literal_eval(node.value):
                found.append(item[0])
    return found


def phrases() -> list[str]:
    seen: dict[str, None] = {}
    for phrase in [*command_phrases(), *_page_phrases(), *_voice_eval_phrases(), *PROBES]:
        seen.setdefault(phrase, None)
    return list(seen)


def record(phrase: str) -> dict[str, object]:
    """The parse of the phrase as the actor hears it: words cleaned, the name "AIOS" taken off."""
    command = dataclasses.asdict(parse(strip_aios(_words(phrase))))
    return {key: value for key, value in command.items() if value not in ("", None, {}, 0) or key == "kind"}


def main() -> int:
    current = json.loads(GOLDEN.read_text(encoding="utf-8")) if "--add" in sys.argv and GOLDEN.is_file() else {}
    for phrase in phrases():
        current.setdefault(phrase, record(phrase))
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(current)} phrases in {GOLDEN.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
