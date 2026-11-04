"""Plans for common goals, made without a model: the reasoning layer's first try (Phase 6, Workstreams A and C).

A recipe turns a goal it recognizes into the same JSON a model's plan has ({"parts", "steps", "say"}), so the plan
passes the same checks (voice_os.taskplan.build_plan): every step a known command, every part of the request
covered, nothing the person did not ask for, and every step's tier from the registry. A goal no recipe knows goes
to the model as before. Recipes are fast (no model call), the same every time, and testable; the model planner is
told the same patterns (taskplan rule 4c) for the goals they do not catch.

Goals recognized:

- the look of VS Code: "I want my programming environment to look more modern; I prefer dark blue themes",
  "find a dark blue theme, compare the options and apply the selected theme": the color themes are listed (or the
  marketplace searched, when the goal says new or install), one is picked by the preference, and used after
  "approve" (installed after "approve submit" first, for a new one);
- a web pick: "search for kalman filter tutorials and open the most relevant introductory result";
- a project's files: "find my robotics simulation project and show its python files";
- research notes: "find my robotics project, search for relevant documentation and save a summary".
"""

from __future__ import annotations

import re
from typing import Any

_THEME_WORDS = re.compile(r"\b(?:themes?|colou?r scheme|dark mode|light mode|appearance|look (?:more |less )?\w+|"
                          r"looks? (?:modern|nicer|better|cleaner))\b")
_CODE_PLACES = re.compile(r"\b(?:vs code|visual studio code|code editor|editor|programming environment|ide|"
                          r"development environment|coding environment)\b")
_NEW_THEME = re.compile(r"\b(?:new|install|download|marketplace|extension|more themes|other themes)\b")
# Words for how a theme looks, kept in the order said: "modern", "dark blue", "high contrast".
_LOOKS = ("high contrast", "low contrast", "dark", "light", "black", "white", "blue", "navy", "green", "purple", "violet",
          "red", "pink", "orange", "yellow", "brown", "gray", "grey", "teal", "cyan", "gold", "modern", "minimal",
          "clean", "calm", "warm", "cool", "colorful", "colourful", "soft", "retro", "professional", "elegant",
          "pastel", "vibrant", "bright", "muted", "night", "simple", "flat", "material", "solarized", "monokai")
_FILLER = frozenset("a an the my some new nice good more less really very kind of sort color colour colored "
                    "coloured selected".split())

_WEB_PICK = re.compile(
    r"^(?:please )?(?:search|look)(?: the web| online| on the web| you tube| youtube)? for (?P<query>.+?),? "
    r"(?:and |then )*"
    r"(?:open|show me|play) (?:the )?(?:most relevant |best |top |right |most useful |most helpful )?"
    r"(?P<criteria>(?:[a-z-]+ ){0,3}?)(?:result|one|page|tutorial|link|video|article)s?$")
_YOUTUBE = re.compile(r"\b(?:video|you tube|youtube|play)\b")
_PROJECT_FILES = re.compile(
    r"^(?:please )?(?:find|open|locate) (?:my |the )?(?P<project>[a-z0-9 ._'-]{2,60}?) (?:project|folder|repository)"
    r",? (?:and |then )*(?:show|list|tell)(?: me)? (?:its|the|all its|all the) (?P<kind>[a-z+ ]{0,24}?) ?files$")
_RESEARCH = re.compile(
    r"^(?:please )?(?:find|open|locate) (?:my |the )?(?P<project>[a-z0-9 ._'-]{2,60}?) (?:project|folder)"
    r",? (?:and |then )*search(?: the web)? for (?:relevant |related |the )?(?P<what>[a-z0-9 ._'-]{2,60}?)"
    r",? (?:and |then )*(?:save|write|keep) (?:a |the )?(?:summary|notes|summaries)$")


def _clean(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 '+-]", " ", text.casefold()).split())


def _want(words: str) -> str:
    kept = [word for word in words.split() if word not in _FILLER]
    return " ".join(kept)


def theme_preference(goal: str) -> str:
    """What the person likes in a theme, in their own words and order: "modern dark blue", or "" for none."""
    text = f" {_clean(goal)} "
    found: list[tuple[int, str]] = []
    for word in _LOOKS:
        for hit in re.finditer(rf"(?<= ){re.escape(word)}(?= )", text):
            if not any(start <= hit.start() < start + len(seen) for start, seen in found):
                found.append((hit.start(), word))
    return " ".join(word for _start, word in sorted(found))


def _plan(goal: str, steps: list[tuple[str, list[str]]], say: str) -> dict[str, Any]:
    """The JSON of a plan of one part (the whole request, in the person's words), steps in order."""
    made = []
    for number, (phrase, needs) in enumerate(steps, start=1):
        made.append({"id": f"s{number}", "part": 1, "do": phrase, "needs": needs, "expect": ""})
    return {"parts": [" ".join(goal.split())], "steps": made, "say": say}


def _theme(goal: str, text: str) -> dict[str, Any] | None:
    if not _THEME_WORDS.search(text):
        return None
    if "theme" not in text and not _CODE_PLACES.search(text):
        return None
    want = theme_preference(goal)
    if not want:
        return None
    if _NEW_THEME.search(text):
        steps = [(f"search the extensions for {want} theme", []), (f"prefer {want} themes", ["s1"]),
                 ("install it", ["s2"]), ("use it", ["s3"])]
        say = f"I will search the marketplace for {want} themes, pick one, and install and use it after you approve."
    else:
        steps = [("change the color theme", []), (f"prefer {want} themes", ["s1"]), ("use it", ["s2"])]
        say = f"I will list your color themes, pick the one that fits {want}, and use it after you approve."
    return _plan(goal, steps, say)


def _web_pick(goal: str, text: str) -> dict[str, Any] | None:
    found = _WEB_PICK.match(text)
    if found is None:
        return None
    query = found.group("query").strip()
    criteria = _want(found.group("criteria") or "")
    want = f"{criteria} {query}".strip()
    if _YOUTUBE.search(text):
        steps = [(f"search you tube for {query}", []), (f"play the one about {want}", ["s1"])]
    else:
        steps = [(f"search the web for {query}", []), (f"open the one about {want}", ["s1"])]
    return _plan(goal, steps, f"I will search for {query} and open the result that fits {want} best.")


def _project_files(goal: str, text: str) -> dict[str, Any] | None:
    found = _PROJECT_FILES.match(text)
    if found is None:
        return None
    project = found.group("project").strip()
    kind = (found.group("kind") or "").strip() or "all"
    shown = "" if kind == "all" else f"{kind} "
    steps = [(f"which folder has my {project} project", []), (f"show me its {shown}files", ["s1"])]
    return _plan(goal, steps, f"I will find your {project} project and list its {shown}files.")


def _research(goal: str, text: str) -> dict[str, Any] | None:
    found = _RESEARCH.match(text)
    if found is None:
        return None
    project = found.group("project").strip()
    name = f"{project} notes"
    # "Relevant documentation" is for what the project is built with: it is looked at first (ROS 2, Gazebo …), and
    # the search is for that (a search for "robotics documentation" found an unrelated library, live 2026-11-03).
    steps = [(f"which folder has my {project} project", []), ("what technologies does it use", ["s1"]),
             ("search the web for its documentation", ["s2"]), ("open the one about official documentation", ["s3"]),
             ("summarize this page", ["s4"]), (f"save the summary to a text file called {name}", ["s5"])]
    return _plan(goal, steps, f"I will find your {project} project, see what it is built with, read the first "
                              "documentation result for that, and save a summary in Documents.")


def recipe(goal: str) -> dict[str, Any] | None:
    """A plan for ``goal`` as a model would write it, when a recipe knows this kind of goal; else None."""
    text = _clean(goal)
    for make in (_research, _project_files, _web_pick, _theme):
        made = make(goal, text)
        if made is not None:
            return made
    return None
