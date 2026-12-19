"""Turn one transcript into a command."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from voice_os.apps import _ALIASES, resolve_app
from voice_os.controls import ASKED_NAMED, control_command, control_phrases
from voice_os.files import file_command
from voice_os.layla import phrases as setting_phrases
from voice_os.sites import (
    SPOKEN,
    calendar_match,
    drive_match,
    github_match,
    gmail_match,
    library_match,
    maps_match,
    named_page_search,
    resolve_site,
    section_match,
    web_match,
    wiki_match,
    youtube_match,
)
from voice_os.presence import GOODBYE as _GOODBYE, HELLO as _HELLO, SLEEP as _SLEEP, WAKE as _WAKE, WAKE_GRAMMAR
from voice_os.schedules import PHRASES as SCHEDULE_PHRASES
from voice_os.text import normalize, number_word
from voice_os.webcatalog import BY_KEY as WEB_SITES
from voice_os.webplace import place_command

# The assistant is Layla (Ahmad, 2026-11-10): her name, alone or after a greeting, addresses her. The older names
# below still work, so nothing said before the rename stops working.
LAYLA_WAKES = ("hey layla", "hi layla", "hello layla", "okay layla", "ok layla", "layla")
# The grammar pass heard Ryan's "hi Layla" as "i layla" in 2 of 4 runs (2026-11-10); no sentence starts that way.
_LAYLA_READINGS = (*LAYLA_WAKES, "i layla")
GREETINGS = frozenset({"hey", "hi", "hello", "okay", "ok"})
# Other readings of "Layla" (spellings of the name; the free pass heard Lessac's "Layla" as "leila" and "lila",
# 2026-11-10). Only names: "later", "lay", "well" and "louder" were heard too and start everyday sentences, so they
# never count. Hands-free takes one of these as her name only before a command (voice_os.handsfree.addressed).
LAYLA_HEARD = frozenset({"leila", "laila", "leyla", "lela", "lila"})
WAKES = (
    *_LAYLA_READINGS,
    "hey desktop",
    "okay desktop",
    "ok desktop",
    "hey os",
    "okay os",
    "ok os",
    "hey a i o s",
    "a i o s",
    "computer",
)
# "AIOS" as the small command model heard it from Piper's Ryan and Amy on
# 2026-10-30: "a owes", "a is", "ai is", "i o s", "i owe us", "they i o s",
# "hey arrows", "hey as", "he owes", and "ios" or "hairs" after "stop". Under
# the command grammar Ryan's "AIOS" also became "videos", "those", "a his",
# "they chose".
AIOS_SOUNDS = frozenset(
    {
        # Typed: "AIOS, open firefox".
        "aios",
        "videos",
        "those",
        "his",
        "chose",
        "a",
        "ai",
        "ay",
        "eye",
        "i",
        "o",
        "oh",
        "owe",
        "owes",
        "os",
        "s",
        "ess",
        "us",
        "is",
        "as",
        "ios",
        "arrows",
        "hairs",
        "he",
        "hey",
        "they",
        "and",
        "okay",
        "ok",
    }
)
# Any of the names: "stop layla", "stop ios" and "cancel a i o s" still only stop.
NAME_SOUNDS = AIOS_SOUNDS | LAYLA_HEARD | {"layla"}

_EXTENSION = r"(?:browser\s+)?(?:extension|add on|addon)"
_ACTION = re.compile(
    rf"^(?:please\s+)?(?:download|install|add|get)\s+(?:the\s+)?{_EXTENSION}\s+(?:called\s+|named\s+)?(.+)$"
)
_ACTION_TAIL = re.compile(
    rf"^(?:please\s+)?(?:download|install|add|get)\s+(?:the\s+)?(.+?)\s+{_EXTENSION}$"
)
_WRITE = re.compile(r"^(?:please\s+)?(?:write|type|dictate)\s+(.+)$")
_START = re.compile(r"^(?:please\s+)?(?:start writing|start dictation|start dictating)$")
_FINISH = re.compile(r"^(?:please\s+)?(?:make it all set|finish setup|finish install|finish the install)$")
# "and open git" is the last step of a download. It is not a separate open.
_OPEN_GIT = re.compile(
    r"^(?P<body>.+?)\s+(?:and|then)\s+open\s+(?:the\s+)?(?:git hub|github|git)$"
)
_APP = re.compile(
    r"^(?:please\s+)?(?:download|install)\s+(?:the\s+)?app"
    r"(?:\s+(?:called\s+|named\s+)?(?P<name>.+))?$"
)
_OPEN = re.compile(r"(?:^|\s)(switch to|go to|navigate to|open|focus|show)\s+(?:the\s+)?(.+)$")
# Words heard before "open" in the failed holds, plus ordinary polite lead-in.
# "not" is absent on purpose, so "do not open firefox" is not an open command.
_FILLER = frozenset(
    {
        "a",
        "actually",
        "an",
        "been",
        "can",
        "could",
        "did",
        "do",
        "for",
        "hello",
        "hey",
        "hi",
        "i",
        "just",
        "like",
        "me",
        "my",
        "now",
        "oh",
        "ok",
        "okay",
        "pen",
        "please",
        "so",
        "the",
        "to",
        "uh",
        "um",
        "up",
        "want",
        "wanna",
        "well",
        "will",
        "would",
        "you",
    }
)


@dataclass
class Command:
    kind: str
    name: str = ""
    text: str = ""
    field_number: int | None = None
    sheet: str = ""
    query: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    target: str = ""


def _after_wake(norm: str, wakes: tuple[str, ...]) -> str | None:
    """The words after the longest of ``wakes`` that starts ``norm`` (a typed comma after it counts), else None."""
    for wake in sorted(wakes, key=len, reverse=True):
        found = re.match(rf"{re.escape(wake)}[,.!?;:]*(?:\s+|$)", norm)
        if found:
            return norm[found.end() :]
    return None


def strip_wake(text: str) -> tuple[str, bool]:
    """The words after a wake phrase, and whether one was said: "Layla, open firefox" → ("open firefox", True)."""
    norm = normalize(text)
    rest = _after_wake(norm, WAKES)
    return (norm, False) if rest is None else (rest, True)


def strip_layla(norm: str) -> str:
    """The words after a spoken "Layla" ("hey Layla", "ok Layla" …, or a reading of her name in LAYLA_HEARD, alone
    or after a greeting) when words follow it; "" otherwise."""
    rest = _after_wake(normalize(norm), _LAYLA_READINGS)
    if rest is not None:
        return rest
    words = norm.split()
    for count in (1, 2):
        if len(words) > count and words[count - 1].strip(",.!?;:") in LAYLA_HEARD and (
                count == 1 or words[0] in GREETINGS):
            return " ".join(words[count:])
    return ""


def heard_words(transcript: str | None) -> str:
    """A transcript as the actor reads it before anything else (voice_os.ptt.Actor._accept): normalized, one space
    between words, " ?.!" stripped from the ends; "" when the recognizer gave [unk] (not understood), except that
    "stop" or "cancel" followed only by [unk] or name sounds is a stop. voice_os.handsfree judges tier-3 words on this
    too, so the gate and the actor never read the same speech differently."""
    if transcript is None:
        return ""
    tokens = normalize(transcript).split()
    # Stopping is always safe: "stop [unk]" and "stop ios" (a heard "stop AIOS") still stop.
    if tokens and tokens[0] in {"stop", "cancel"} and all(
        token == "[unk]" or token in NAME_SOUNDS for token in tokens[1:]
    ):
        return tokens[0]
    if "[unk]" in transcript.lower():
        return ""
    text = normalize(transcript).replace("[unk]", " ")
    return " ".join(text.split()).strip(" ?.!")


def strip_aios(norm: str, accept: Callable[[str], bool] | None = None) -> str:
    """Drop a spoken "AIOS" in front of a command. Push to talk needs no name.

    Only a leading run of name sounds is dropped, and only when the words
    after it are a command, so a sentence that merely starts with "a" or
    "i" keeps every word. Typing commands are not unlocked this way.
    ``accept`` replaces the command test, as dictation does for its own controls.
    """
    named = strip_layla(norm)
    if named:
        # Her name never belongs to a command: it goes whatever follows, except while dictating, where the words
        # after it must be a dictation control ("Layla, stop dictation"), or "Layla is my name" is typed whole.
        if accept is None or accept(named):
            return named
    words = norm.split()
    # Six covers "hey a i o s" plus one more sound. A typed "AIOS," keeps its comma.
    for count in range(min(6, len(words) - 1), 0, -1):
        if all(word.strip(",.!?;:") in AIOS_SOUNDS for word in words[:count]):
            rest = " ".join(words[count:])
            if accept is not None:
                if accept(rest):
                    return rest
            elif is_command_phrase(rest) or parse(rest).kind in {"action", "control", "refuse"}:
                return rest
    return norm


def sentence_slips(text: str) -> str:
    """Mishearings fixed anywhere in a sentence: "which to vs code" and "search which to vs code" → "switch to vs code".

    Both synthetic voices heard "switch to VS Code" that way inside long sentences (2026-11-01). Only before an
    allowlisted program's name, where "which to" and "search to" mean nothing else.
    """
    names = "|".join(re.escape(alias) for alias in sorted(_ALIASES, key=len, reverse=True))
    return re.sub(rf"\b(?:search which|which|search) to (?=(?:{names})\b)", "switch to ", text)


# Phase 7 phrases as the synthetic voices misheard them (scripts/voice_eval.py, 2026-11-06); whole phrases whose
# heard words mean nothing else.
_ASK_SLIP = re.compile(r"^(?:task|as|asked|past|fast) (?P<rest>(?:claude code|claude|codex) (?:to|whether|if) .+)$")
_PHASE7_SLIPS = {
    "clear this task contacts": "clear this task context",
    "cancel the claw job": "cancel the claude job",
    "what do you remember about this tess": "what do you remember about this task",
    "and you the file changes": "undo the file changes",
    "and do the file changes": "undo the file changes",
}


def agent_slip(norm: str) -> str:
    """"ask claude code to …" heard as "task …", "as …", "asked …", "past …" or "fast …": the request to the agent."""
    slip = _ASK_SLIP.match(norm)
    return f"ask {slip.group('rest')}" if slip is not None else norm


def heard_slips(norm: str) -> str:
    """Fixed mishearings of whole commands, from the synthetic-voice runs of 2026-10-31.

    "switch to vs code" came out as "search to vs code", "find … on the page"
    as "fine … on the page", and "open classroom os in vs code" as "open
    classroom o s and vs code". Each rewrite applies only where the heard
    words mean nothing else.
    """
    from voice_os.apps import resolve_app

    norm = sentence_slips(norm)
    norm = _PHASE7_SLIPS.get(norm, agent_slip(norm))
    slip = re.match(r"^movies documents (?P<rest>(?:into|to|in) .+)$", norm)
    if slip is not None:
        return f"move these documents {slip.group('rest')}"
    slip = re.match(r"^search to (?P<app>.+)$", norm)
    if slip is not None and resolve_app(slip.group("app")) is not None:
        return f"switch to {slip.group('app')}"
    slip = re.match(r"^fine (?P<text>.+ on (?:the|this) page)$", norm)
    if slip is not None:
        return f"find {slip.group('text')}"
    slip = re.match(r"^(?P<verb>go to|open|navigate to) get hub$", norm)
    if slip is not None:
        # Both synthetic voices heard "go to git hub" as "go to get hub" on a page (4 of 4, 2026-10-31).
        return f"{slip.group('verb')} git hub"
    slip = re.match(r"^open (?P<name>.+) and (?P<editor>vs code|visual studio code)$", norm)
    if slip is not None and resolve_app(slip.group("name")) is None:
        # "open firefox and vs code" names two apps; a name that is no app is a project.
        return f"open {slip.group('name')} in {slip.group('editor')}"
    return norm


def parse(text: str) -> Command:
    norm = heard_slips(normalize(text))
    if not norm:
        return Command("empty")

    if _FINISH.match(norm):
        return Command("action", name="finish_install")
    if _START.match(norm):
        return Command("start_writing")

    control = _control(norm)
    if control is not None:
        return control

    spoken = control_command(norm)
    if spoken is not None:
        if spoken.refusal:
            return Command("refuse", text=spoken.refusal)
        return Command("action", name=spoken.capability, extra=dict(spoken.arguments), text=norm.strip(" ?.!"))

    github = github_match(norm)
    if github is not None:
        kind, query = github
        return Command(
            "action",
            name="search_github",
            query=query,
            extra={"kind": kind},
            text=norm.strip(" ?.!"),
        )

    web = web_match(norm)
    if web is not None:
        _kind, query = web
        return Command("action", name="search_web", query=query, text=norm.strip(" ?.!"))

    place = maps_match(norm)
    if place is not None:
        return Command("action", name="search_maps", query=place, text=norm.strip(" ?.!"))

    tube = youtube_match(norm)
    if tube is not None:
        kind, query = tube
        return Command(
            "action",
            name="search_site",
            target="youtube",
            query=query,
            extra={"kind": kind},
            text=norm.strip(" ?.!"),
        )
    for matcher, site in (
        (wiki_match, "wikipedia"),
        (drive_match, "drive"),
        (calendar_match, "calendar"),
        (gmail_match, "gmail"),
    ):
        found = matcher(norm)
        if found is not None:
            return Command(
                "action",
                name="search_site",
                target=site,
                query=found,
                extra={"kind": "search"},
                text=norm.strip(" ?.!"),
            )
    listed = library_match(norm)
    if listed is not None:
        return Command("action", name="open_library", target=listed, text=norm.strip(" ?.!"))

    section = section_match(norm)
    if section is not None:
        site, key = section
        return Command(
            "action",
            name="open_section",
            target=site,
            extra={"section": key},
            text=norm.strip(" ?.!"),
        )

    page = named_page_search(norm)
    if page is not None:
        return Command("action", name="open_site", target=page.key, text=norm.strip(" ?.!"))

    download = _download_command(norm)
    if download is not None:
        return download

    kind, _rest = file_command(norm)
    if kind:
        return Command("action", name=kind, text=norm.strip(" ?.!"))

    writing = _WRITE.match(norm)
    if writing:
        return Command("write_text", text=writing.group(1).strip())

    opened = _open_command(norm)
    if opened is not None:
        return opened

    return Command("dictation", text=norm)


def _open_command(norm: str) -> Command | None:
    """Find an allowlisted open even when polite words come first.

    The holds on 2026-10-28 were "hey i can you open mozilla firefox" and
    "oh been mozilla firefox". The verb does not have to be the first word.
    A phrase with no verb still counts when the only remaining words are an
    allowlisted name, which covers the misheard "oh been".

    The words after the lead-in are tried whole before every filler is
    dropped. "oh been you tube" (2026-10-29, three holds) lost "you" and
    became a Maps search for "tube".
    """
    for match in _OPEN.finditer(norm):
        verb = match.group(1)
        target = match.group(2).strip()
        before = norm[: match.start(1)].strip()
        if before and any(word not in _FILLER for word in before.split()):
            continue
        if not target:
            continue
        app = resolve_app(target)
        site = resolve_site(target)
        if verb == "show" and app is None and site is None:
            continue
        if site is not None and app is None:
            return Command("action", name="open_site", target=site.key, text=norm)
        if target == "git" and app is None and site is None:
            return Command("action", name="open_site", target="github", text=norm)
        if app is None and verb in {"open", "go to", "navigate to"}:
            # Any other name of one to four plain words: an installed app, else a site found on the web
            # (voice_os.webplace.place_command); a sentence keeps the older meaning below.
            place = place_command(norm[match.end(1) :])
            if isinstance(place, str):
                return Command("refuse", text=place)
            if place is not None:
                return Command("action", name=place[0], extra=dict(place[1]), text=norm)
        mode = "focus" if verb == "focus" else "launch"
        return Command("control", name="open_app", target=target, extra={"mode": mode})
    words = norm.split()
    phrases: list[str] = []
    for start, word in enumerate(words):
        phrases.append(" ".join(words[start:]))
        if word not in _FILLER:
            break
    phrases.append(" ".join(word for word in words if word not in _FILLER))
    for phrase in phrases:
        if phrase in _ALIASES:
            return Command("control", name="open_app", target=phrase, extra={"mode": "launch"})
        site = resolve_site(phrase)
        # The popular sites (voice_os.webcatalog) need the verb: "slack", "medium" or "booking" alone stay words.
        if site is not None and site.key not in WEB_SITES:
            return Command("action", name="open_site", target=site.key, text=norm)
        if phrase == "git":
            return Command("action", name="open_site", target="github", text=norm)
    return None


def _download_command(norm: str) -> Command | None:
    """A Firefox add-on download. ``and open git`` adds GitHub as the last step.

    A desktop program is not installed. An empty name asks which add-on.
    """
    body = norm
    open_git = False
    if norm.startswith(("download", "install", "add ", "get ", "please ")):
        match = _OPEN_GIT.match(norm)
        if match is not None:
            body = match.group("body").strip()
            open_git = True
    extra = {"open_git": "github"} if open_git else {}
    action = _ACTION.match(body) or _ACTION_TAIL.match(body)
    if action:
        query = _clean_query(action.group(1))
        if query:
            return Command("action", name="download_extension", query=query, extra=extra)
        return None
    app = _APP.match(body)
    if app is None:
        return None
    query = _clean_query(app.group("name") or "")
    return Command("action", name="download_extension", query=query, extra=extra)


def spoken_names(path: Path | None = None) -> list[str]:
    """Names from config/spoken-names.txt: plain lowercase words only, at most 40, each at most 4 words."""
    from voice_os.paths import SPOKEN_NAMES

    try:
        lines = (path or SPOKEN_NAMES).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    names = []
    for line in lines:
        name = " ".join(line.strip().lower().split())
        if name and not name.startswith("#") and re.fullmatch(r"[a-z]+( [a-z]+){0,3}", name) and name not in names:
            names.append(name)
    return names[:40]


# "How far along are you": the progress of the task in hand (voice_os.longtask).
PROGRESS_PHRASES = (
    "how far along are you", "how far along", "how far are you", "how far along is the task", "how is the task going",
    "how far is the task", "progress report", "what is the progress", "task progress",
)
# Supervising the task in hand (voice_os.supervise, Phase 8 M8.3): the whole plan with each step's state, pause this
# task (never the microphone), retry the failed step after a check that it did not happen, why it failed, and what is
# done and what is left. "Resume this task" is "resume the task" (voice_os.ptt). None of them can approve anything.
PLAN_PHRASES = ("show me the plan", "show me the whole plan", "show the whole plan", "read me the plan",
                "what is the whole plan")
PAUSE_TASK_PHRASES = ("pause the task", "pause this task", "pause my task", "hold the task")
RETRY_PHRASES = ("retry the failed step", "retry the step", "retry that step", "try the failed step again",
                 "try that step again")
WHY_FAILED_PHRASES = ("why did it fail", "why did the step fail", "why did the task fail", "why did that fail")
LEFT_PHRASES = ("what is done and what is left", "what is left", "what is left to do", "what is done so far",
                "what is still left")
SUPERVISION_PHRASES = (*PLAN_PHRASES, *PAUSE_TASK_PHRASES, *RETRY_PHRASES, *WHY_FAILED_PHRASES, *LEFT_PHRASES,
                       "resume this task")
# What Voice OS tells the person to say about a task or a plan, and the other words the actor takes for it
# (voice_os.ptt: _STATUS, _PLAN, _FAILED, _CONTINUE_PLAN, _TASK_RESUME, _TASK_CANCEL, _TASK_HISTORY, _TASK_FORGET;
# the replies of voice_os.autopilot and voice_os.orchestrator). Both grammars hold them: without its phrase the
# commands pass kept the grammar's guess for "continue the plan", the only words that went on with a plan kept over
# a restart, and the page pass after a web step heard it only as free words (2026-11-07 review).
TASK_PHRASES = (
    "what are you doing",
    "show the plan",
    "show the current plan",
    "what is the plan",
    "what failed",
    "what went wrong",
    "continue the plan",
    "resume the plan",
    "continue autopilot",
    "resume autopilot",
    "go on with the plan",
    "resume the task",
    "resume my task",
    "continue the task",
    "continue my task",
    "resume the last task",
    "cancel the task",
    "cancel my task",
    "drop the task",
    "task history",
    "show my tasks",
    "list my tasks",
    "what tasks were interrupted",
    "forget my tasks",
    "forget my task history",
    "delete my task history",
    "clear my task history",
    *PROGRESS_PHRASES,
    *SUPERVISION_PHRASES,
)


def command_phrases() -> list[str]:
    """Phrases the command recognizer is allowed to prefer.

    ``[unk]`` stays available so an unrelated sentence is not forced into
    one of these commands.
    """
    fixed = (
        "stop",
        "cancel",
        "a i o s",
        "hey a i o s",
        "stop a i o s",
        # Without her name in the grammar the pass heard "Layla" as "later", "louder", "lab" or "playlist" in 30 of
        # 30 synthetic runs (2026-11-10); the free pass heard it right.
        *LAYLA_WAKES,
        "stop layla",
        # Her name asked, her voice chosen, hands-free switched (voice_os.layla).
        *setting_phrases(),
        "yes",
        "no",
        "yes in the editor",
        "pause",
        "resume",
        "pause listening",
        "resume listening",
        "approve",
        "reject",
        "approve submit",
        "show the plan",
        "show the log",
        "read the screen",
        "explain this project",
        "find cancel token",
        "read the file readme",
        "read the file readme dot md",
        "plan a change",
        "edit the file readme",
        "proofread that",
        "draft resume",
        "read resume draft",
        "save resume draft",
        "rewrite professionally",
        "start writing",
        "stop writing",
        "pause writing",
        "resume writing",
        "scratch that",
        "paste it",
        "review the form",
        "review all fields",
        "submit the form",
        "show me the fields that still need information",
        # The record of the forms submitted (voice_os.forms, SPEC-2.5.6).
        "show my applications",
        "what did you hear",
        "model status",
        "which model are you using",
        "go to git hub",
        "fix the failing tests",
        "make the tests pass",
        "what time is it",
        "what is the date",
        "what timers are set",
        "cancel the timers",
        # Schedules and the download trigger (voice_os.schedules); other times and words come from the free pass.
        *SCHEDULE_PHRASES,
        "what are you about to do",
        "why do you need approval",
        "what failed",
        "show the current plan",
        "repeat the last result",
        "repeat that",
        "what are you doing",
        "undo last action",
        "cancel everything",
        *TASK_PHRASES,
        *SPOKEN,
        # Said after the name, the name's sounds pull these off course in the grammar pass: "AIOS, start
        # dictation" was heard as "a i o s start extension" in 4 of 4 synthetic runs (2026-11-01) and as
        # "start dictation" in 6 of 6 once the whole phrase was in the grammar.
        *(f"{wake} {phrase}" for wake in ("a i o s", "hey a i o s", "layla", "hey layla")
          for phrase in ("start dictation", "stop dictation", "what can i say")),
        "hey i can you open mozilla firefox",
        "oh been mozilla firefox",
        # Sleep, goodbye and hello (voice_os.presence), also with her name after them ("goodbye layla"). "hi" and
        # "hey" alone are left out: short sounds the grammar pass would read into other speech.
        *sorted(_SLEEP | _GOODBYE | ((_HELLO | _WAKE) - {"hi", "hey"})),
        *(f"{phrase} layla" for phrase in sorted(_SLEEP | _GOODBYE)),
    )
    phrases: list[str] = []
    seen: set[str] = set()

    def add(phrase: str) -> None:
        if phrase not in seen:
            seen.add(phrase)
            phrases.append(phrase)

    for phrase in fixed:
        add(phrase)
    for phrase in control_phrases():
        add(phrase)
    # Names the small model cannot hear inside a long sentence unless a phrase holds them: synthetic voices lost
    # "classroom" in 8 of 8 long sentences, and kept it in 12 of 12 phrases and sentences with these (2026-11-01).
    for name in spoken_names():
        add(f"find my {name} repository")
        add(f"open my {name} repository")
        add(f"open {name} in vs code")
        # The directive's repository questions by name (voice_os.controls, batch asked-skills).
        for form in ASKED_NAMED:
            add(form.format(name=name))
    for alias in _ALIASES:
        add(f"open {alias}")
        add(f"open the {alias}")
        add(f"focus {alias}")
        add(f"can you open {alias}")
    # Capability packs (voice_os.packs) bring their own phrases.
    from voice_os.packs import phrases as pack_phrases

    for phrase in pack_phrases():
        add(phrase)
    return phrases


# Words the small command model does not have; Vosk logged "Ignoring word missing
# in vocabulary" for each on every grammar (docs/ENV.md, 2026-10-30). Typed
# commands may still use them; the grammar leaves their phrases out.
_NOT_IN_MODEL = frozenset({"vscode", "readme", "unmute", "unpause", "sudo"})


def _in_model(phrases: tuple[str, ...] | list[str]) -> list[str]:
    return [phrase for phrase in phrases if _NOT_IN_MODEL.isdisjoint(phrase.split())]


def command_grammar() -> str:
    """JSON grammar for the small command model, including unknown speech."""
    return json.dumps([*_in_model(command_phrases()), "[unk]"])


@lru_cache(maxsize=1)
def _page_phrases() -> tuple[str, ...]:
    core = (
        "stop",
        "cancel",
        "a i o s",
        "hey a i o s",
        "stop a i o s",
        *LAYLA_WAKES,
        "stop layla",
        # Hands-free is switched on any page too: without these the page pass heard Amy's "hands free off" as
        # "and free off" (synthetic, 2026-11-10).
        *setting_phrases(),
        "cancel everything",
        "pause",
        "resume",
        "pause listening",
        "resume listening",
        "approve",
        "reject",
        # Approving a form submit happens on a page; without it the page pass heard
        # "a submit", "approved submit" and "a proof submit" (4 of 4 synthetic, 2026-10-31).
        "approve submit",
        "what did you hear",
        "undo last action",
        "help",
        # A plan's or a task's own words on any page: after a web step a plan is followed from the page pass.
        *TASK_PHRASES,
    )
    # Opening another app or page is a command on any page. Without these, the
    # 2026-10-30 evaluation forced "open you tube" onto the control "open new tab".
    opens = [phrase for phrase in command_phrases() if phrase.startswith(("open ", "focus "))]
    return (*core, *control_phrases(), *opens)


def page_grammar() -> str:
    """Commands that are whole phrases, for a page whose other words are free speech."""
    return json.dumps([*_in_model(_page_phrases()), "[unk]"])


# Paused in hands-free, the microphone listens only for these (voice_os.handsfree, voice_os.panel).
PAUSED_PHRASES = ("layla resume", "layla resume listening", "hey layla resume", "hey layla resume listening",
                  "resume layla", "stop", "stop layla", "layla stop", "cancel",
                  # Asleep (voice_os.presence): "Hey Layla" or her name with a wake word wakes her.
                  *WAKE_GRAMMAR)


def paused_grammar() -> str:
    """The whole grammar while paused: her name with resume, and the stop words; any other sound is unknown."""
    return json.dumps([*PAUSED_PHRASES, "[unk]"])


@lru_cache(maxsize=1)
def _command_set() -> frozenset[str]:
    return frozenset(command_phrases())


def _named_forms(heard: str) -> tuple[str, str]:
    """The reading, and the same reading without a spoken "a i o s" in front."""
    text = " ".join(normalize(heard).split())
    rest, woke = strip_wake(text)
    return text, (rest if woke and rest else text)


def is_command_phrase(heard: str) -> bool:
    """True when a command-grammar reading is one whole listed phrase, with or without the name."""
    text, rest = _named_forms(heard)
    if not text or "[unk]" in text:
        return False
    return text in _command_set() or rest in _command_set()


def is_page_command(heard: str) -> bool:
    """True when the page pass returned one whole phrase, not a recombination of its words."""
    text, rest = _named_forms(heard)
    if not text or "[unk]" in text:
        return False
    return text in _page_phrases() or rest in _page_phrases()


def is_control_or_action(command: Command) -> bool:
    return command.kind in {"action", "control", "empty"} or command.name in {"stop", "resume"}


def _control(norm: str) -> Command | None:
    exact = {
        "stop writing": "stop",
        "stop dictation": "stop",
        "stop dictating": "stop",
        "done writing": "stop",
        "stop": "stop",
        "resume": "resume",
        "resume writing": "resume",
        "resume dictation": "resume",
        "continue": "resume",
        "continue writing": "resume",
        "next field": "next_field",
        "next box": "next_field",
        "next text field": "next_field",
        "previous field": "previous_field",
        "last field": "previous_field",
        "next sheet": "next_sheet",
        "previous sheet": "previous_sheet",
        "new line": "newline",
        "newline": "newline",
        "new paragraph": "paragraph",
        "scratch that": "scratch",
        "undo that": "scratch",
        "delete that": "scratch",
    }
    if norm in exact:
        return Command("control", name=exact[norm])

    field_jump = re.match(r"^(?:resume\s+)?field\s+(\w+)$", norm)
    if field_jump:
        index = number_word(field_jump.group(1))
        if index is not None:
            name = "resume" if norm.startswith("resume") else "goto_field"
            return Command("control", name=name, field_number=index)

    sheet_jump = re.match(r"^(?:resume\s+)?sheet\s+(.+)$", norm)
    if sheet_jump:
        name = "resume" if norm.startswith("resume") else "goto_sheet"
        return Command("control", name=name, sheet=sheet_jump.group(1).strip())

    return None


def _clean_query(query: str) -> str:
    query = query.strip()
    for tail in (" please", " now", " for me"):
        if query.endswith(tail):
            query = query[: -len(tail)].strip()
    return query
