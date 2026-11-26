"""Choose among the options a window shows, then open, install or use the choice: the reasoning layer's first slice.

The flow Ahmad asked for on 2026-11-03, in VS Code: "browse extensions" (voice_os.keyactions opens the extensions
view), "search themes" (typed here into its search box), the results read as numbered options, then what he likes
in his own words ("I like dark themes with blue colors") picks one (voice_os.options), and "open it", "install it"
or "use it" acts on the pick.

Capabilities, each tier computed here:

- read_options (0): the items of the list the window shows, numbered ("I see 10 extensions. 1, …").
- choose_option (0): the best item for what the person likes, and why. Nothing is pressed.
- search_here (1): words typed into VS Code's extensions search box, then the first results read. Ctrl+Shift+X
  puts the keyboard in that box; accessibility must then show an editable box that is not the terminal, sitting
  above the extensions list. The box is emptied, the words pasted and read back with Ctrl+A, Ctrl+Insert before
  anything else happens, and Enter is never pressed: the list searches as you type.
- open_option (1): an item pressed through accessibility: an extension's page, a file or folder in the explorer.
  An item of any other list is tier 2, raised to 3 by its words as a click is (voice_os.clicks.tier_for_label). A
  quick pick's items are commands and are never pressed by voice.
- install_option (3, "approve submit"): the Install button of a chosen extension VS Code does not have. It
  downloads code from the marketplace and runs it in VS Code, so it waits as a send or a download does. A question
  VS Code asks first (whether to trust the publisher) is left for the person to answer.
- use_option (2, "approve"): a color theme made VS Code's theme, a setting the same words can change back; checked
  in VS Code's own settings.json.

The replies of read_options, choose_option and search_here say what the screen shows, so the audit log keeps only
their length (private, as "where am i"). "it" and "that one" are the last choice; "number two" is the second option
read. Each acting step is bound before its tier is computed and anything is asked: the option becomes the exact item
read (its name, its list, its window), and the step presses that item or nothing. Only the window in use is read or
pressed, and never a terminal.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from voice_os.clicks import tier_for_label
from voice_os.dictation import Target, window_in_use
from voice_os.options import (
    CODE_EXTENSIONS, KIND_EXTENSION, KIND_FILE, KIND_FOLDER, KIND_HOMEFILE, KIND_ITEM, KIND_PICK, KIND_RESULT,
    KIND_THEME, Choice, Option, OptionSet, choose, installed_themes, is_quick_pick, match_note, option_set, plain_want,
    rank,
    remember_place, spoken, terms_of, theme_matches,
)
from voice_os.options import _kind as list_kind
from voice_os.cloudsend import BOUND as SENDS_BOUND, route_tier, sends_binder
from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import same_title

NOTE = "options"
CHOICE = "choice"
LIKES = "likes"
BOUND_NOTE = "option_bound"
DONE_NOTE = "option_done"
UNBOUND = "-"
# What an acting step names before it is bound to the item it stands for (bind_option).
BOUND = ("name", "kind", "window")
# Seconds to wait for what a step can see: the list to show search results, an extension to finish installing, the
# theme to reach settings.json, a page to open. Tests shorten them.
SEARCH_WAIT = 8.0
INSTALL_WAIT = 60.0
THEME_WAIT = 4.0
OPEN_WAIT = 3.0
POLL = 0.4
SETTINGS = Path.home() / ".config" / "Code" / "User" / "settings.json"
_KINDS = frozenset({KIND_EXTENSION, KIND_THEME, KIND_FILE, KIND_PICK, KIND_ITEM, KIND_FOLDER, KIND_RESULT,
                    KIND_HOMEFILE})
_SEARCH_MOST = 80
# Results read to choose from: the first screen or two. Ten took about three screens of OCR (live, 2026-11-03).
WEB_OPTIONS = 6
_SAID_AFTER_SEARCH = 3

_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
             "ninth": 9, "tenth": 10}
_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
            "ten": 10}
_IT = (r"(?P<it>it|that|this|that one|this one|your pick|your choice|your suggestion|the one you picked|"
       r"the one you chose|the one you suggested)")
_NTH = (r"(?:the )?(?P<nth>first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)"
        r"(?: one| option| theme| extension| item)?")
_NUMBER = r"(?:number|option|item) (?P<num>one|two|three|four|five|six|seven|eight|nine|ten|[1-9]|10)"
_WHICH = rf"(?:{_IT}|{_NTH}|{_NUMBER})"

_THEME_STATUS = frozenset({"what theme am i using", "what is my color theme", "which color theme is this",
                           "what color theme am i using", "which theme is on", "what is my theme",
                           "which theme am i using"})
_READ = frozenset({
    "what are my options", "what are my choices", "list the options", "read the choices", "what can i choose from",
    "read the extensions", "list the extensions", "what extensions are there", "read the themes", "list the themes",
    "what themes are there", "read this list", "what is in the list", "what is in this list", "read me the options",
})
_READ_MORE = frozenset({"read more options", "more options", "read the next options", "next options",
                        "read the other options"})
# Words that read a browser's search results elsewhere; in a window with a list, they read its options.
_READ_CLAIMED = frozenset({"read the options", "what are the options", "read the results", "what are the results",
                           "list the results", "read the list"})
_CHOOSE_PLAIN = frozenset({
    # "choose for me" and "you pick" reach the packs as "choose" and "pick": the polite words go first
    # (voice_os.controls._strip).
    "choose", "pick", "choose one", "pick one", "help me decide",
    "choose for me", "pick for me", "choose one for me", "pick one for me", "choose the best one", "pick the best one",
    "choose the best one for me", "pick the best one for me", "which one should i choose", "which one should i pick",
    "which one should i use", "which one should i install", "which one is best", "which one is the best",
    "which one is best for me", "which one is the best for me", "what do you recommend", "which one do you recommend",
    "what would you pick", "what would you choose", "you choose", "you pick", "help me choose", "help me pick",
})
# What a person likes, said in full. The packs see these words without their lead ("i like dark themes" reaches them
# as "dark themes", voice_os.controls._strip), so the actor asks liked() first, and "i prefer …" arrives as "prefer …".
_LIKING = re.compile(r"^(?:i (?:really |also |do )?(?:like|love|prefer|want|enjoy)|i would (?:prefer|like|love)|"
                     r"i'?d (?:prefer|like|love)|i'?m looking for|i am looking for|i'?m into|i am into) "
                     r"(?!to )(?P<want>.+)$")
_CHOOSE_WANT = (
    re.compile(r"^(?:prefer|love|enjoy) (?!to )(?P<want>.+)$"),
    re.compile(r"^my (?:preferred|favorite|favourite|ideal) (?:themes?|extensions?|one|option|colou?rs?|style|look)"
               r" (?:is|are|would be) (?P<want>.+)$"),
    re.compile(r"^(?:choose|pick|select)(?: me)? (?:a|an|one|something|the one|one of them|a theme|an extension|"
               r"a color theme)(?: for me)? (?:that is|that's|that has|which is|which has|with|in|like|that looks)"
               r" (?P<want>.+)$"),
    re.compile(r"^(?:choose|pick|select)(?: me)? (?:a|an|one|the) (?P<want>.+?) (?:theme|one|extension|option)"
               r"(?: for me)?$"),
    re.compile(r"^(?:something|anything) (?P<want>.+)$"),
    re.compile(r"^which (?:one|theme|extension|option) (?:is|would be) (?:the )?best for (?P<want>.+)$"),
)
# A pronoun is no preference: "i like it" is not a choice to make.
_NO_WANT = frozenset({"it", "that", "this", "that one", "this one", "them", "those", "these", "one"})
_OPEN = re.compile(rf"^(?:open|show|show me|go to|see) {_IT}$")
_OPEN_NUMBERED = re.compile(rf"^(?:open|show|show me|see) (?:{_NTH}|{_NUMBER})$")
_INSTALL = re.compile(rf"^install {_WHICH}(?: for me)?$")
_USE = re.compile(rf"^(?:use|set|switch to|make|try) {_WHICH}(?: as (?:my|the) (?:colou?r )?theme| my (?:colou?r )?"
                  r"theme| the (?:colou?r )?theme| as (?:my|the) theme)?$")
_USE_FIXED = {"use that theme": "it", "use this theme": "it", "use the theme you picked": "it",
              "switch to that theme": "it", "make that my theme": "it", "set the theme": "it"}
# "search themes", "search for dark themes", "find a python extension", "search the extensions for git".
_SEARCH_IN = re.compile(r"^(?:search|look in|look through) (?:the )?(?:vs code )?(?:extensions|extension marketplace|"
                        r"marketplace|extension store)(?: for)? (?P<text>.+)$")
# Not the web, a site or a folder: "search the web for dark themes" stays a web search (found 2026-11-03, when the
# planner's "search the web for dark blue theme" became an extensions search for "web for dark blue theme").
_SEARCH_KIND = re.compile(r"^(?:search for|look for|find me|get me|show me|search|find|browse)(?: some| a| an| the)? "
                          r"(?!(?:the )?(?:web|internet|you tube|youtube|git hub|github|google|wikipedia|reddit|"
                          r"duck duck go)\b)"
                          r"(?P<text>(?:[a-z0-9+#.'-]+ ){0,5}?(?:extensions?|(?:colou?r )?themes?))"
                          r"(?: (?:in|for|on) vs code)?$")
_SEARCH_CLAIMED = re.compile(r"^(?:search here for|search in here for|search this list for|search for|look for|"
                             r"search|find) (?P<text>.+)$")
_SEARCH_TEXT = re.compile(r"^[\w .,+#'/:@-]{1,80}$")
# "open the one about kalman filters", "play the video that explains it": pick by meaning, then open the pick.
_OPEN_BEST = re.compile(r"^(?:open|play|show me|watch) (?:the )?(?:one|result|video|link|page|extension)s? "
                        r"(?:about|on|for|that is about|that's about|that explains|that shows|that covers|explaining|"
                        r"showing|with) (?P<want>.+)$")
_WHICH_ABOUT = re.compile(r"^which (?:one|result|video|extension)s? (?:is|are) (?:about|for|on) (?P<want>.+)$")


def _number(found: re.Match[str]) -> str:
    """"it", or the number an ordinal or a number named."""
    groups = found.groupdict()
    if groups.get("it"):
        return "it"
    if groups.get("nth"):
        return str(_ORDINALS[groups["nth"]])
    raw = groups.get("num") or ""
    return str(_NUMBERS.get(raw) or int(raw))


_PLACE = re.compile(rf"^(?:(?:i mean|install|choose|pick|take) )?(?:{_NTH}|{_NUMBER})(?: please)?$")


def ordinal(phrase: str) -> int | None:
    """The place in a list that ``phrase`` names as this pack reads options ("the second one", "number two", "install
    the first one"), else None. Also how a choice between tied add-on listings is answered (voice_os.installcap)."""
    found = _PLACE.match(phrase)
    return int(_number(found)) if found else None


def _unbound(option: str) -> dict[str, str]:
    return {"option": option, **dict.fromkeys(BOUND, UNBOUND)}


def _want(raw: str) -> str | None:
    want = plain_want(raw)
    if not want or want in _NO_WANT:
        return None
    return want


def liked(text: str, ctx: Any) -> str | None:
    """What the person likes, from words said in full ("i like dark themes"), while there is something to choose
    from: options read in the window in use within FRESH_SECONDS, or VS Code showing its extensions list or a quick
    pick. None otherwise, and the words keep their other meanings. The actor (voice_os.ptt) asks this before the
    lead words are stripped, and sends "prefer <what>" on to this pack."""
    found = _LIKING.match(text)
    if found is None:
        return None
    want = _want(found.group("want"))
    if want is None:
        return None
    target = window_in_use(ctx.desktop)
    if target is None or target.kind == "terminal":
        return None
    if target.kind == "browser":
        return want if results_page(str(ctx.desktop.title(target.wid) or "")) else None
    shown = ctx.notes.get(NOTE)
    if isinstance(shown, OptionSet) and shown.fresh() and shown.wid == target.wid:
        return want
    if target.kind == "code" and ctx.screen is not None and any(
            item_list.name == CODE_EXTENSIONS or is_quick_pick(item_list, "code") for item_list in _lists(ctx, target)):
        return want
    return None


def match(phrase: str) -> Match:
    if phrase in _THEME_STATUS:
        return "theme_status", {}
    if phrase in _READ:
        return "read_options", {"start": "1"}
    if phrase in _READ_MORE:
        return "read_options", {"start": "more"}
    if phrase in _CHOOSE_PLAIN:
        return "choose_option", {"want": UNBOUND}
    found = _OPEN.match(phrase)
    if found:
        return "open_option", _unbound(_number(found))
    found = _INSTALL.match(phrase)
    if found:
        return "install_option", _unbound(_number(found))
    if phrase in _USE_FIXED:
        return "use_option", _unbound(_USE_FIXED[phrase])
    found = _USE.match(phrase)
    if found:
        return "use_option", _unbound(_number(found))
    for pattern in (_SEARCH_IN, _SEARCH_KIND):
        found = pattern.match(phrase)
        if found:
            text = " ".join(found.group("text").split())
            if not _SEARCH_TEXT.match(text):
                return "Say the words to search for, in plain letters and numbers."
            return "search_here", {"text": text, "where": "extensions"}
    found = _OPEN_BEST.match(phrase)
    if found:
        want = _want(found.group("want"))
        return None if want is None else ("open_best", {"want": want})
    for pattern in (_WHICH_ABOUT, *_CHOOSE_WANT):
        found = pattern.match(phrase)
        if found:
            want = _want(found.group("want"))
            return None if want is None else ("choose_option", {"want": want})
    return None


# --- what the window in use shows ---


def _app(target: Target) -> str:
    return "code" if target.kind == "code" else target.kind


def _where_label(target: Target) -> str:
    return "VS Code" if target.kind == "code" else target.label


def _lists(ctx: Any, target: Target) -> list[Any]:
    reader = getattr(ctx.screen, "accessible_lists", None) if ctx.screen is not None else None
    if reader is None:
        return []
    try:
        return list(reader(target.wid))
    except Exception:
        return []


def _read(ctx: Any, target: Target, *, all_themes: bool = True) -> OptionSet | None:
    title = str(ctx.desktop.title(target.wid) or "")
    themes = installed_themes() if all_themes and target.kind == "code" else ()
    return option_set(_lists(ctx, target), target.wid, title, _app(target), _where_label(target), themes)


def _usable(ctx: Any) -> Target | str:
    """The window in use when its lists can be read, else what to say."""
    target = window_in_use(ctx.desktop)
    if target is None:
        return "I cannot see a window to read."
    if target.kind == "terminal":
        return "I do not read or press anything in the terminal."
    if target.kind == "browser":
        return "Firefox's lists are not readable here. For search results, say read the results."
    if ctx.screen is None:
        return "I cannot read the screen."
    return target


def results_page(title: str) -> bool:
    """A page whose results "read the results" reads: DuckDuckGo's, or YouTube's (voice_os.pagecontrol)."""
    folded = title.casefold()
    return "duckduckgo" in folded or "youtube" in folded


def _web_options(ctx: Any, target: Target) -> OptionSet | None:
    """The search results Firefox shows, read as "read the results" reads them (voice_os.pagecontrol), as options."""
    from voice_os.pagecontrol import run_list_results

    title = str(ctx.desktop.title(target.wid) or "")
    if not results_page(title):
        return None
    ctx.notes.pop("results", None)
    run_list_results({"count": str(WEB_OPTIONS)}, ctx)
    titles = ctx.notes.get("results")
    if not isinstance(titles, list) or not titles:
        return None
    options = tuple(Option(number, str(name), "", str(name), "result") for number, name in enumerate(titles, start=1))
    return OptionSet(target.wid, title, "the search results", KIND_RESULT, "results", "results", options)


def _no_list(target: Target) -> str:
    if target.kind == "code":
        return "I see no list in VS Code. Say browse extensions, then search themes."
    return f"I see no list in {target.label}."


def _noun(found: OptionSet) -> str:
    return {KIND_EXTENSION: "extensions", KIND_THEME: "themes"}.get(found.kind, "options")


def claim(phrase: str, ctx: Any) -> tuple[str, dict[str, str]] | None:
    """Words other commands also understand, taken while the window in use shows what they are meant for here:
    "read the options" with a list showing, "open number two" with options read from it, and "search …" with VS
    Code's extensions list showing (voice_os.packs.Pack.claim, asked by the runtime)."""
    if phrase in _READ_CLAIMED:
        usable = _usable(ctx)
        if isinstance(usable, str) or not _lists(ctx, usable):
            return None
        return "read_options", {"start": "1"}
    target = window_in_use(ctx.desktop)
    found = _OPEN_NUMBERED.match(phrase)
    if found:
        shown = ctx.notes.get(NOTE)
        if not isinstance(shown, OptionSet) or not shown.fresh() or shown.by_number(int(_number(found))) is None:
            return None
        # Folders were said, not shown: their numbers hold whatever window is in front.
        if shown.kind != KIND_FOLDER and (target is None or target.wid != shown.wid):
            return None
        return "open_option", _unbound(_number(found))
    found = _SEARCH_CLAIMED.match(phrase)
    if found:
        if target is None or target.kind != "code" or ctx.screen is None:
            return None
        if not any(item_list.name == CODE_EXTENSIONS for item_list in _lists(ctx, target)):
            return None
        text = " ".join(found.group("text").split())
        return ("search_here", {"text": text, "where": "extensions"}) if _SEARCH_TEXT.match(text) else None
    return None


# --- read_options ---


def run_read_options(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    target = _usable(ctx)
    if isinstance(target, str):
        return target
    found = _read(ctx, target)
    if found is None:
        return _no_list(target)
    start = 1
    if arguments.get("start") == "more":
        last = ctx.notes.get("options_said")
        start = last + 1 if isinstance(last, int) and last < len(found.options) else 1
    ctx.notes[NOTE] = found
    ctx.notes["options_said"] = min(start - 1 + 5, len(found.options))
    ctx.notes[DONE_NOTE] = f"{len(found.options)} options read from {found.where}"
    return spoken(found, start)


def verify_read_options(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, f"{done} (accessibility tree)") if isinstance(done, str) else (False, said)


# --- choose_option ---


def _model(ctx: Any, arguments: dict[str, str]) -> tuple[Any, str]:
    """The "plan" route's model this step may ask, or None, and what to say when nothing may be sent. The step's bound
    route decides (cloudsend.SENDS, I-1): a cloud model only when the question named it and the route is still the
    one asked about; a step with no bound route asks only the local models (llm.bound_model)."""
    from voice_os.llm import bound_model

    agent = getattr(ctx, "agent_model", None)
    base = agent if agent is not None else getattr(ctx, "local_model", None)
    if base is None:
        return None, ""
    model, problem = bound_model(base, arguments, "plan")
    if problem or model is None:
        return None, problem
    from voice_os.llm import within_step

    model = within_step(model, ctx, "")  # Stop ends the send before each provider (H-2)
    try:
        return (None if str(model.ready() or "") else model), ""
    except Exception:
        return None, ""


def _bound_list(arguments: dict[str, str], kind: str) -> bool:
    """Whether the list itself may go with the words: what the step's bound "sends" names (voice_os.cloudsend). Search
    results are "results", the color theme picker's every installed theme "themes", the person's folders "folders",
    another list "options". A step with no binding asks only the local models, which may read it; a cloud route bound
    without "sends" lets no list go."""
    sends = arguments.get("sends")
    if sends is None:
        return "route" not in arguments
    named = set(sends.split(","))
    wanted = {KIND_RESULT: "results", KIND_THEME: "themes", KIND_FOLDER: "folders"}.get(kind, "options")
    return wanted in named


def front_list_kind(ctx: Any) -> str:
    """The kind of list "the options" means in the window in use (options.choose_list, options._kind), read without
    pressing anything; "" when none can be read (the terminal, Firefox, no screen)."""
    from voice_os.options import choose_list

    target = _usable(ctx)
    if isinstance(target, str):
        return ""
    chosen = choose_list(_lists(ctx, target), _app(target))
    return "" if chosen is None else list_kind(chosen, _app(target))


def _shares_options(model: Any, kind: str = "") -> bool:
    """May the model read the options? A local model may; a cloud one with cloud_choice_text, and search results,
    which are page text, also with cloud_page_text (the switch "summarize this page" already obeys)."""
    from voice_os.report import is_cloud, load_settings

    if model is None:
        return False
    settings = load_settings()
    return not is_cloud(model) or settings.cloud_choice_text or (kind == KIND_RESULT and settings.cloud_page_text)


def _next_words(found: OptionSet, option: Option) -> str:
    if found.kind == KIND_EXTENSION:
        if "Set Color Theme" in option.buttons:
            return "Say use it to make it your color theme."
        if option.installed:
            return "You have it already. Say open it to see its page."
        return "Say open it to see its page, or install it."
    if found.kind == KIND_THEME:
        return "Say use it to make it your color theme."
    if found.kind == KIND_PICK:
        return "Press Enter yourself to run it; I do not run commands from a quick pick."
    if found.kind == KIND_RESULT and "youtube" in found.title.casefold():
        return "Say open it to play it."
    return "Say open it."


def run_choose(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    raw = arguments.get("want", UNBOUND)
    want = raw if raw != UNBOUND else str(ctx.notes.get(LIKES) or "")
    if not want:
        return "Tell me what you like, for example: I like dark themes with blue colors."
    in_use = window_in_use(ctx.desktop)
    if in_use is not None and in_use.kind == "browser" and ctx.screen is not None:
        found = _web_options(ctx, in_use)
        if found is None:
            return ("I see no search results in Firefox. Say search the web for, or search you tube for, "
                    "and what you are looking for.")
    else:
        target = _usable(ctx)
        if isinstance(target, str):
            return target
        found = _read(ctx, target)
        if found is None:
            return _no_list(target)
    ctx.notes[NOTE] = found
    ctx.notes[LIKES] = want
    model, problem = _model(ctx, arguments)
    if problem:
        return problem
    ctx.cancel.check()
    shared = _shares_options(model, found.kind) and _bound_list(arguments, found.kind)
    picked = choose(found.options, want, model, share_options=shared)
    ctx.cancel.check()
    if isinstance(picked, str):
        search = f"Say search for {want}." if found.kind == KIND_EXTENSION else "Say read the options."
        return f"None of the {len(found.options)} {_noun(found)} here matches {want}. {search}"
    ctx.notes[CHOICE] = (found, picked.option)
    ctx.notes["choice_why"] = picked.why
    ctx.notes[DONE_NOTE] = f"picked number {picked.option.number} of {len(found.options)} by {picked.how}"
    how = match_note(picked, "the list")
    return (f"I would pick number {picked.option.number}, {picked.option.said(detail=False)}. {picked.why}{how} "
            f"{_next_words(found, picked.option)}")


# What "open the one about …" may open at once: what "open it" opens at tier 1. A theme is used, a quick pick's
# command is never run, and another program's item may need approval, so for those the pick is only said.
_OPENED_AT_ONCE = frozenset({KIND_RESULT, KIND_EXTENSION, KIND_FILE, KIND_FOLDER})


def run_open_best(arguments: dict[str, str], ctx: Any) -> str:
    """Pick the option that fits, as choose_option does, then open it as open_option does, with the same checks."""
    ctx.notes.pop(CHOICE, None)
    # The pick is this step's approved send: it carries the step's bound route and what it sends (cloudsend.SENDS).
    said = run_choose({key: arguments[key] for key in ("want", "route", "sends") if key in arguments}, ctx)
    chosen = ctx.notes.get(CHOICE)
    if not (isinstance(chosen, tuple) and len(chosen) == 2) or not isinstance(chosen[1], Option):
        return said
    found, option = chosen
    if found.kind not in _OPENED_AT_ONCE:
        return said
    head = f"Number {option.number}, {option.said(detail=False)}. {ctx.notes.get('choice_why') or ''}".strip()
    step = _unbound("it")
    problem = _bind(step, ctx, "open_option")
    if problem:
        return f"{head} {problem}"
    return f"{head} {run_open_option(step, ctx)}"


def verify_choose(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, done) if isinstance(done, str) else (False, said)


# --- binding an acting step to its item ---


def _safe_name(option: Option) -> str:
    """The option's name as an argument: words the argument check refuses (; | & $ ` and new lines) are dropped."""
    text = option.name.replace("&", " and ") + (f" by {option.publisher}" if option.publisher else "")
    return " ".join(re.sub(r"[;|$`\n]", " ", text).split())[:120] or "the item"


def _results_still(ctx: Any, found: OptionSet, option: Option) -> tuple[OptionSet, Option] | str:
    """A search result, while the Firefox window it was read in is in use and still shows results. The pick reads
    the page again before it clicks (voice_os.pagecontrol.run_pick_result)."""
    target = window_in_use(ctx.desktop)
    if target is None or target.wid != found.wid:
        return "Those results were in another window. Go back to them, or search again."
    if not results_page(str(ctx.desktop.title(found.wid) or "")):
        return "Firefox no longer shows those results. Say go back, or search again."
    return found, option


def _folder_still(found: OptionSet, option: Option) -> tuple[OptionSet, Option] | str:
    """A folder or file option, while it is still there; else what to say."""
    there = Path(option.raw).is_file() if found.kind == KIND_HOMEFILE else Path(option.raw).is_dir()
    return (found, option) if there else f"{option.name} is not there any more."


def _resolve(ctx: Any, which: str) -> tuple[OptionSet, Option] | str:
    """The option set and option "it" or a number stands for, read again now; else what to say."""
    shown = ctx.notes.get(NOTE)
    chosen = ctx.notes.get(CHOICE)
    on_disk = {KIND_FOLDER, KIND_HOMEFILE}
    if which == "it" and isinstance(chosen, tuple) and len(chosen) == 2 and isinstance(chosen[0], OptionSet) \
            and chosen[0].kind in on_disk and isinstance(chosen[1], Option):
        return _folder_still(chosen[0], chosen[1])
    if which != "it" and isinstance(shown, OptionSet) and shown.kind in on_disk:
        picked_folder = shown.by_number(int(which))
        if picked_folder is None:
            return f"There is no number {which}. They go from 1 to {len(shown.options)}."
        return _folder_still(shown, picked_folder)
    results = chosen[0] if which == "it" and isinstance(chosen, tuple) and len(chosen) == 2 else shown
    if isinstance(results, OptionSet) and results.kind == KIND_RESULT:
        result = chosen[1] if which == "it" and isinstance(chosen, tuple) else results.by_number(int(which))
        if not isinstance(result, Option):
            return f"There is no number {which}. Say read the results."
        return _results_still(ctx, results, result)
    target = _usable(ctx)
    if isinstance(target, str):
        return target
    if which == "it":
        if not (isinstance(chosen, tuple) and len(chosen) == 2):
            return "I have not picked anything yet. Say read the options, then tell me what you like."
        before, option = chosen
    else:
        if not isinstance(shown, OptionSet):
            return "Say read the options first, so the numbers are the ones you hear."
        before = shown
        picked = shown.by_number(int(which))
        if picked is None:
            return f"There is no number {which}. The options go from 1 to {len(shown.options)}."
        option = picked
    if not isinstance(before, OptionSet) or not isinstance(option, Option):
        return "I have not picked anything yet."
    if before.wid != target.wid:
        return "That list was in another window. Go back to it, or say read the options here."
    now = _read(ctx, target)
    same = None if now is None else next((item for item in now.options if item.raw == option.raw), None)
    if now is None or same is None:
        return f"{option.name} is no longer in the list, so I did nothing. Say read the options again."
    return now, same


def _bind(arguments: dict[str, str], ctx: Any, capability: str) -> str:
    which = arguments.get("option", "")
    if [arguments.get(key) for key in BOUND] != [UNBOUND] * len(BOUND) or not re.fullmatch(r"it|[0-9]{1,2}", which):
        return ""
    resolved = _resolve(ctx, which)
    if isinstance(resolved, str):
        return resolved
    found, option = resolved
    problem = _refusal(capability, found, option)
    if problem:
        return problem
    arguments.update({"name": _safe_name(option), "kind": found.kind, "window": str(found.wid)})
    ctx.notes[BOUND_NOTE] = (found, option, dict(arguments))
    return ""


def _refusal(capability: str, found: OptionSet, option: Option) -> str:
    if capability == "open_option":
        if found.kind == KIND_PICK:
            return "A quick pick's items are commands; I do not run them by voice. Press Enter yourself."
        if found.kind == KIND_THEME:
            return f"Say use it to make {option.name} your color theme."
    if capability == "install_option":
        if found.kind != KIND_EXTENSION:
            return "Only a VS Code extension can be installed this way."
        if option.installed or "Install" not in option.buttons:
            return f"{option.name} is installed already." if option.installed else (
                f"{option.name} shows no Install button, so I did nothing.")
    if capability == "use_option":
        if found.kind == KIND_EXTENSION:
            if "Set Color Theme" not in option.buttons:
                return (f"{option.name} is not installed yet. Say install it first." if not option.installed
                        else f"{option.name} has no color theme to use.")
        elif found.kind != KIND_THEME:
            return "I can only make a color theme VS Code's theme."
    return ""


def bind_open(arguments: dict[str, str], ctx: Any) -> str:
    return _bind(arguments, ctx, "open_option")


def bind_install(arguments: dict[str, str], ctx: Any) -> str:
    return _bind(arguments, ctx, "install_option")


def bind_use(arguments: dict[str, str], ctx: Any) -> str:
    return _bind(arguments, ctx, "use_option")


def _bound(arguments: dict[str, str], ctx: Any) -> tuple[OptionSet, Option] | str:
    """The item this step was bound to, when it is still the one asked and approved; else what to say."""
    note = ctx.notes.get(BOUND_NOTE)
    if not (isinstance(note, tuple) and len(note) == 3):
        return "I lost track of which item that was, so I did nothing. Say it again."
    found, option, asked = note
    if not isinstance(found, OptionSet) or not isinstance(option, Option) or asked != arguments:
        return "That is not the item that was asked about, so I did nothing. Say it again."
    if found.kind in {KIND_FOLDER, KIND_HOMEFILE}:
        return _folder_still(found, option)
    if found.kind == KIND_RESULT:
        return _results_still(ctx, found, option)
    target = window_in_use(ctx.desktop)
    if target is None or target.wid != found.wid:
        return "The window changed, so I did nothing."
    now = _read(ctx, target)
    same = None if now is None else next((item for item in now.options if item.raw == option.raw), None)
    if now is None or same is None:
        return f"{option.name} is no longer in the list, so I did nothing. Say read the options again."
    return now, same


def _front(ctx: Any, wid: int) -> bool:
    from voice_os.keyactions import _bring_to_front

    target = window_in_use(ctx.desktop)
    return target is not None and target.wid == wid and _bring_to_front(ctx.desktop, target)


def _press(ctx: Any, found: OptionSet, option: Option, button: str = "") -> str:
    """Press the option, or one of its buttons, through accessibility: "pressed", or why not."""
    from voice_os.a11y import MISSING, PRESSED

    item = ((found.list_role, found.list_name), (option.role, option.raw))
    status = MISSING
    for role in (("button", "push button") if button else ("",)):
        path = item + ((role, button),) if button else item
        status = ctx.screen.accessible_press(found.wid, path)
        if status != MISSING:
            break
    return PRESSED if status == PRESSED else status


def _not_pressed(status: str, what: str) -> str:
    if status == "several":
        return f"I see more than one {what}, so I pressed nothing."
    if status == "failed":
        return f"VS Code did not take the press on {what}. Check it before saying it again."
    if status == "no action":
        return f"{what} cannot be pressed through accessibility, so I did nothing."
    return f"I could not find {what} to press, so I did nothing."


# --- open_option ---


def _changed_title(ctx: Any, wid: int, before: str, wait: float) -> str:
    end = time.monotonic() + wait
    while True:
        title = str(ctx.desktop.title(wid) or "")
        if title and title != before:
            return title
        if time.monotonic() >= end:
            return ""
        ctx.cancel.check()
        time.sleep(POLL)


def run_open_option(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.a11y import PRESSED

    ctx.notes.pop(DONE_NOTE, None)
    bound = _bound(arguments, ctx)
    if isinstance(bound, str):
        return bound
    found, option = bound
    if found.kind == KIND_RESULT:
        return _open_result(ctx, found, option)
    if found.kind == KIND_HOMEFILE:
        from voice_os.fileagent import open_in_editor

        problem = open_in_editor(ctx, Path(option.raw))
        if problem:
            return problem
        remember_place(ctx.notes, file=Path(option.raw))
        ctx.notes[DONE_NOTE] = f"a window shows {Path(option.raw).name}"
        return f"{Path(option.raw).name} is open."
    if found.kind == KIND_FOLDER:
        from voice_os.folderpick import go_into, open_path

        target = window_in_use(ctx.desktop)
        # Folders read from a file manager window ("what folders are here") open in that same window.
        in_window = bool(found.wid) and target is not None and target.wid == found.wid
        problem = go_into(ctx, found.wid, Path(option.raw)) if in_window else open_path(ctx, Path(option.raw))
        if problem:
            return problem
        remember_place(ctx.notes, folder=Path(option.raw))
        ctx.notes[DONE_NOTE] = f"a Thunar window titled {Path(option.raw).name} is in front"
        return f"The folder {option.name} is open."
    if not _front(ctx, found.wid):
        return "That window did not come to the front, so I pressed nothing."
    before = str(ctx.desktop.title(found.wid) or "")
    status = _press(ctx, found, option)
    if status != PRESSED:
        return _not_pressed(status, option.name)
    title = _changed_title(ctx, found.wid, before, OPEN_WAIT)
    if found.kind == KIND_EXTENSION:
        if option.name.casefold() in title.casefold():
            ctx.notes[DONE_NOTE] = f"the editor title is now {title}"
            follow = "Say use it to make it your color theme." if "Set Color Theme" in option.buttons else (
                "Say install it." if "Install" in option.buttons else "")
            return f"Opened the page of {option.name}. {follow}".strip()
        return f"I pressed {option.name}, but its page did not open."
    ctx.notes[DONE_NOTE] = f"pressed {option.name}" + (f"; the title is now {title}" if title else "")
    return f"Opened {option.name}." if title else f"Pressed {option.name}; the title did not change."


def _open_result(ctx: Any, found: OptionSet, option: Option) -> str:
    """Open a search result by its number, as "open the third result" does, telling the pick which title it expects
    there: results can change order, and the pick then clicks nothing. One reading of the page, not two (a second,
    separate check took about seven of the fourteen seconds an "open it" took, live on 2026-11-03)."""
    from voice_os.pagecontrol import run_pick_result

    said = run_pick_result({"index": str(option.number), "expect": option.name}, ctx)
    if said.startswith(("Opened ", "Playing ")) and same_title(str(ctx.notes.get("pick") or ""), option.name):
        ctx.notes[DONE_NOTE] = f"opened result {option.number}: {said}"
    return said


def verify_done(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    done = ctx.notes.get(DONE_NOTE)
    return (True, done) if isinstance(done, str) else (False, said)


def _open_tier(arguments: dict[str, str]) -> int:
    kind = arguments.get("kind", "")
    if kind in {KIND_EXTENSION, KIND_FILE, KIND_FOLDER, KIND_RESULT, KIND_HOMEFILE, UNBOUND}:
        return 1
    # The label's words as a click's are judged: lower case, punctuation gone ("Delete all" is tier 3).
    words = " ".join(re.sub(r"[^a-z0-9]+", " ", arguments.get("name", "").casefold()).split())
    return max(2, tier_for_label(words))


# --- install_option ---


def _extension_folders() -> set[str]:
    try:
        return {path.name for path in (Path.home() / ".vscode" / "extensions").iterdir() if path.is_dir()}
    except OSError:
        return set()


def run_install_option(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.a11y import PRESSED

    ctx.notes.pop(DONE_NOTE, None)
    bound = _bound(arguments, ctx)
    if isinstance(bound, str):
        return bound
    found, option = bound
    if not _front(ctx, found.wid):
        return "VS Code did not come to the front, so I pressed nothing."
    folders = _extension_folders()
    status = _press(ctx, found, option, "Install")
    if status != PRESSED:
        return _not_pressed(status, f"{option.name}'s Install button")
    end = time.monotonic() + INSTALL_WAIT
    while time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(POLL)
        now = _read(ctx, window_in_use(ctx.desktop) or Target(found.wid, "", "code", "VS Code"))
        same = None if now is None else next((item for item in now.options if item.name == option.name
                                              and item.publisher == option.publisher), None)
        if same is not None and same.installed:
            added = sorted(_extension_folders() - folders)
            ctx.notes[DONE_NOTE] = (f"{option.name} shows {', '.join(same.buttons)}"
                                    + (f"; new folder {added[0]}" if added else ""))
            ctx.notes[NOTE] = now
            follow = " Say use it to make it your color theme." if "Set Color Theme" in same.buttons else ""
            return f"Installed {option.name}.{follow}"
    return (f"I pressed Install on {option.name}, but I cannot see it installed yet. VS Code may be asking you "
            "something, such as whether you trust the publisher: answer it yourself.")


# --- use_option ---


def color_theme(path: Path | None = None) -> str:
    """The color theme in VS Code's user settings.json ("" when unset or unreadable). The file may hold comments,
    so the one setting is read by its own pattern rather than as JSON."""
    try:
        text = (path or SETTINGS).read_text(encoding="utf-8")
    except OSError:
        return ""
    found = re.search(r'"workbench\.colorTheme"\s*:\s*("(?:[^"\\]|\\.)*")', text)
    if found is None:
        return ""
    try:
        value = json.loads(found.group(1))
    except ValueError:
        return ""
    return value if isinstance(value, str) else ""


def run_theme_status(_arguments: dict[str, str], ctx: Any) -> str:
    """The color theme VS Code's settings.json names: a question about the setup, answered without changing it."""
    ctx.notes.pop(DONE_NOTE, None)
    theme = color_theme()
    ctx.notes[DONE_NOTE] = f"settings.json workbench.colorTheme: {theme or 'unset'}"
    if not theme:
        return "VS Code uses its default color theme; your settings name none."
    return f"Your VS Code color theme is {theme}. Say change the color theme to pick another."


def _drawn_themes(ctx: Any, wid: int) -> list[Any]:
    """The rows the color theme picker draws now (accessibility shows about 14 at a time)."""
    target = window_in_use(ctx.desktop)
    if target is None or target.wid != wid:
        return []
    for item_list in _lists(ctx, target):
        if is_quick_pick(item_list, "code"):
            return list(item_list.items)
    return []


def _theme_row(rows: list[Any], name: str) -> Any:
    """The drawn row of the theme ``name`` ("Tomorrow Night Blue", "Dark 2026, Default Dark, dark themes")."""
    wanted = name.split(", ")[0].casefold()
    for row in rows:
        shown = re.sub(r",\s*(?:light|dark|high contrast)(?: light| dark)? themes?\b.*$", "", row.name,
                       flags=re.IGNORECASE)
        if shown.split(", ")[0].strip().casefold() == wanted:
            return row
    return None


def _filter_picker(ctx: Any, wid: int, name: str) -> str:
    """Type a theme's name into the open color theme picker, which filters its rows: "" when typed, else why not.

    The picker has the keyboard when accessibility names one of its rows as focused (its active row; the typing goes
    to its filter box). Only the theme's own name is typed, never Enter: the row is pressed afterwards by name."""
    reader = getattr(ctx.screen, "accessible_focus", None)
    field = reader(wid) if reader is not None else None
    if field is None or field.role not in {"list item", "entry"} or field.name.startswith("Terminal "):
        return "The color theme picker does not have the keyboard, so I typed nothing."
    if not re.fullmatch(r"[\w .,+()'-]{1,60}", name):
        return f"I do not type {name} into the picker."
    ctx.desktop.key("ctrl+a")
    if not ctx.desktop.paste_text(name):
        return "I could not type into the color theme picker."
    time.sleep(0.6)
    return ""


def _quick_themes(ctx: Any, wid: int, wait: float) -> OptionSet | None:
    """The color theme picker's themes, once it shows them."""
    end = time.monotonic() + wait
    while True:
        target = window_in_use(ctx.desktop)
        # The rows drawn: Set Color Theme lists that extension's themes only.
        found = None if target is None or target.wid != wid else _read(ctx, target, all_themes=False)
        if found is not None and found.kind == KIND_THEME:
            return found
        if time.monotonic() >= end:
            return None
        ctx.cancel.check()
        time.sleep(POLL)


def _theme_set(ctx: Any, wanted: str, before: str, row: str = "") -> str:
    """The theme settings.json shows once it changed to ``wanted``; "" while it has not. VS Code removes the setting
    when the theme chosen is its default, whose row the picker says as "Dark 2026, Default Dark, dark themes" (seen
    2026-11-03), so a setting gone after a default theme was chosen is that theme."""
    default = ", Default " in wanted or ", Default " in row
    end = time.monotonic() + THEME_WAIT
    while True:
        theme = color_theme()
        if theme and theme != before and (not wanted or theme_matches(theme, wanted)):
            return theme
        if default and not theme and before:
            return wanted.split(", ")[0]
        if time.monotonic() >= end:
            return ""
        ctx.cancel.check()
        time.sleep(POLL)


def run_use_option(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.a11y import PRESSED

    ctx.notes.pop(DONE_NOTE, None)
    bound = _bound(arguments, ctx)
    if isinstance(bound, str):
        return bound
    found, option = bound
    if not _front(ctx, found.wid):
        return "VS Code did not come to the front, so I pressed nothing."
    before = color_theme()
    themes, theme = found, option
    if found.kind == KIND_EXTENSION:
        status = _press(ctx, found, option, "Set Color Theme")
        if status != PRESSED:
            return _not_pressed(status, f"{option.name}'s Set Color Theme button")
        picker = _quick_themes(ctx, found.wid, THEME_WAIT)
        if picker is None:
            return f"I pressed Set Color Theme on {option.name}, but no list of its themes appeared."
        likes = str(ctx.notes.get(LIKES) or "")
        ranked: Choice | None = rank(picker.options, terms_of(likes), "word match") if likes else None
        themes, theme = picker, ranked.option if ranked is not None else picker.options[0]
    drawn = _drawn_themes(ctx, found.wid)
    current = before or next((item.name.split(", ")[0] for item in drawn if ", Default Dark" in item.name), "")
    if current and theme_matches(current, theme.name):
        # Nothing to change: the picker is closed again, and the theme stays as it is.
        ctx.desktop.key("Escape")
        ctx.notes[DONE_NOTE] = f"settings.json {'has ' + before if before else 'names no theme: VS Code default'}"
        return f"{theme.name.split(', ')[0]} is already your color theme."
    row = _theme_row(drawn, theme.name)
    if row is None:
        # Not among the rows drawn: the picker's own filter shows it, then it is pressed by name.
        problem = _filter_picker(ctx, found.wid, theme.name.split(", ")[0])
        if problem:
            return problem
        row = _theme_row(_drawn_themes(ctx, found.wid), theme.name)
        if row is None:
            ctx.desktop.key("Escape")
            return f"{theme.name} did not show in the color theme picker, so I changed nothing."
    status = _press(ctx, themes, replace(theme, raw=row.name, role=row.role))
    if status != PRESSED:
        return _not_pressed(status, theme.name)
    now = _theme_set(ctx, theme.name, before, row.name)
    if not now:
        return f"I chose {theme.name}, but VS Code's settings do not show it yet."
    ctx.notes[DONE_NOTE] = f"settings.json workbench.colorTheme is {now} (was {before or 'unset'})"
    back = f" To go back, say change the color theme and pick {before}." if before else ""
    return f"Your color theme is now {now}.{back}"


# --- search_here ---


def _field_value(ctx: Any, still: Any) -> str | None:
    """What the box with the keyboard holds: Ctrl+A, Ctrl+Insert, then End. The clipboard is put back.

    The same read-back dictation uses (voice_os.dictation.FieldDictation._field_value)."""
    from voice_os.dictation import _SENTINEL

    desktop = ctx.desktop
    try:
        previous = desktop.clipboard_text()
    except Exception:
        previous = ""
    try:
        desktop.set_clipboard_text(_SENTINEL)
        if not still():
            return None
        desktop.key("ctrl+a")
        desktop.key("ctrl+Insert")
        copied = desktop.clipboard_text()
        for _ in range(6):
            if copied != _SENTINEL:
                break
            time.sleep(0.05)
            copied = desktop.clipboard_text()
    except Exception:
        return None
    finally:
        try:
            desktop.set_clipboard_text(previous)
        except Exception:
            pass
    if still():
        desktop.key("End")
    return "" if copied == _SENTINEL else str(copied)


def _extension_names(ctx: Any, target: Target) -> tuple[str, ...]:
    for item_list in _lists(ctx, target):
        if item_list.name == CODE_EXTENSIONS:
            return tuple(item.name for item in item_list.items)
    return ()


_NOT_IN_BOX = "The keyboard is not in the extensions search box, so I typed nothing."


def _search_box(ctx: Any, target: Target) -> str:
    """"" when the keyboard is in VS Code's extensions search box, else why not.

    The box is an editor whose text area accessibility names "The editor is not accessible at this time …" and draws
    zero pixels wide at the box's left edge, just above the extensions list (read on 2026-11-03)."""
    reader = getattr(ctx.screen, "accessible_focus", None)
    field = reader(target.wid) if reader is not None else None
    if field is None:
        return "I cannot see what has the keyboard in VS Code, so I typed nothing."
    if field.password or not field.editable or field.name.startswith("Terminal "):
        return _NOT_IN_BOX
    for item_list in _lists(ctx, target):
        if item_list.name == CODE_EXTENSIONS:
            beside = item_list.x - 60 <= field.x <= item_list.x + item_list.width
            above = item_list.y - 200 <= field.y <= item_list.y
            return "" if beside and above else _NOT_IN_BOX
    return ""


def _into_search_box(ctx: Any, target: Target) -> str:
    """Put the keyboard in the extensions search box: "" when it is there, else why not.

    Show Extensions (Ctrl+Shift+X) puts it there from anywhere but the extensions view itself, where it sends the
    keyboard to the editor instead (seen on 2026-11-03). So it is pressed only when the box does not have the
    keyboard already, and once more when the first press took the keyboard out of the view."""
    problem = _search_box(ctx, target)
    for _press_number in range(2):
        if not problem:
            return ""
        ctx.cancel.check()
        ctx.desktop.key("ctrl+shift+x")
        time.sleep(0.5)
        problem = _search_box(ctx, target)
    return problem


def run_search_here(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(DONE_NOTE, None)
    text = arguments["text"]
    target = window_in_use(ctx.desktop)
    if target is None or target.kind != "code":
        return "I search VS Code's extensions when VS Code is the window you are using. Click in VS Code first."
    if ctx.screen is None:
        return "I cannot read the screen."
    if not _front(ctx, target.wid):
        return "VS Code did not come to the front, so I typed nothing."
    desktop = ctx.desktop

    def still() -> bool:
        active = desktop.active_window()
        return not ctx.cancel.cancelled and active is not None and active.id == target.wid

    before = _extension_names(ctx, target)
    problem = _into_search_box(ctx, target)
    if problem:
        return problem
    if not still():
        return "VS Code lost the keyboard, so I typed nothing."
    desktop.key("ctrl+a")
    if not desktop.paste_text(text, guard=still):
        return "I could not paste into the search box."
    value = _field_value(ctx, still)
    if value is None or " ".join(value.split()) != text:
        return "The search box does not read back what I typed. Check it before going on."
    ctx.cancel.check()
    end = time.monotonic() + SEARCH_WAIT
    names = _extension_names(ctx, target)
    while (not names or names == before) and time.monotonic() < end:
        ctx.cancel.check()
        time.sleep(POLL)
        names = _extension_names(ctx, target)
    found = _read(ctx, target)
    ctx.notes[DONE_NOTE] = f"the search box reads back '{text}'"
    if found is None or not names:
        return f"Searched the extensions for {text}. No results show yet."
    ctx.notes[NOTE] = found
    ctx.notes["options_said"] = min(_SAID_AFTER_SEARCH, len(found.options))
    ctx.notes[DONE_NOTE] += f"; the list shows {len(found.options)} items"
    return (f"Searched the extensions for {text}. {spoken(found, 1, _SAID_AFTER_SEARCH)} "
            "Tell me what you like, and I will pick one.")


# --- argument checks, tiers and goal lines ---


def _valid_start(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"start"} and (arguments["start"] == "more" or arguments["start"] == "1")


def _valid_want(arguments: dict[str, str]) -> bool:
    want = arguments.get("want", "")
    return set(arguments) == {"want"} and (want == UNBOUND or plain_want(want) == want != "")


def _valid_option(arguments: dict[str, str]) -> bool:
    if set(arguments) != {"option", *BOUND} or not re.fullmatch(r"it|[0-9]{1,2}", arguments["option"]):
        return False
    kind, window = arguments["kind"], arguments["window"]
    return (kind == UNBOUND or kind in _KINDS) and (window == UNBOUND or window.isdigit())


def _valid_search(arguments: dict[str, str]) -> bool:
    return (set(arguments) == {"text", "where"} and arguments["where"] == "extensions"
            and _SEARCH_TEXT.match(arguments["text"]) is not None and len(arguments["text"]) <= _SEARCH_MOST)


def _item_said(arguments: dict[str, str]) -> str:
    name = arguments.get("name", UNBOUND)
    if name != UNBOUND:
        return name
    return "your pick" if arguments.get("option") == "it" else f"number {arguments.get('option', '')}"


def _open_goal(arguments: dict[str, str]) -> str:
    said = f"open {_item_said(arguments)}"
    return said if _open_tier(arguments) >= 2 else f"{said[:1].upper()}{said[1:]}."


_PHRASES = (
    "read the options", "what are my options", "read more options", "choose for me", "pick the best one for me",
    "which one should i choose", "open it", "install it", "use it", "use that theme", "set it as my theme",
    "search themes", "search for themes", "search the extensions for themes", "search for dark themes",
    "find a dark theme", "i like dark themes", "i prefer light themes", "open the one about robots",
    "play the one about robots", "which one is about robots", "what theme am i using",
)

PACK = Pack(
    name="choose in apps",
    capabilities=(
        PackCapability(
            name="read_options",
            tier=0,
            arguments=frozenset({"start"}),
            run=run_read_options,
            verify=verify_read_options,
            valid=_valid_start,
            goal=lambda _arguments: "Read the options the window shows.",
            timeout_s=12.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The options the window shows are said.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="", reversible="yes",
        ),
        PackCapability(
            name="choose_option",
            tier=0,
            arguments=frozenset({"want"}),
            run=run_choose,
            verify=verify_choose,
            valid=_valid_want,
            goal=lambda arguments: ("Pick the option that fits what you like."
                                          if arguments.get("want", UNBOUND) == UNBOUND
                                          else f"Pick the option that fits: {arguments.get('want', '')}."),
            timeout_s=60.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="The option that fits best is said, and nothing is opened.",
            retry_limit=0,
            bind=sends_binder("choose_option"),
            tier_of=route_tier,
            bound_arguments=SENDS_BOUND,
            effects=frozenset({"cloud_send", "pointer"}),
            category="desktop-app-control", rollback="", reversible="partial",
        ),
        PackCapability(
            name="theme_status",
            tier=0,
            arguments=frozenset(),
            run=run_theme_status,
            verify=verify_done,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Say which color theme VS Code uses.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="window",
            expects="VS Code's color theme is said.",
            retry_limit=0,
            effects=frozenset(),
            category="system-configuration", rollback="", reversible="yes",
        ),
        PackCapability(
            name="open_best",
            tier=1,
            arguments=frozenset({"want"}),
            run=run_open_best,
            verify=verify_done,
            valid=lambda arguments: set(arguments) == {"want"} and arguments["want"] != UNBOUND
                       and _valid_want(arguments),
            goal=lambda arguments: f"Open the one that fits: {arguments.get('want', '')}.",
            timeout_s=90.0,
            idempotent=False,
            private=True,
            verify_level="self_reported",
            method="atspi",
            target_kind="window",
            expects="The option that fits best is open.",
            retry_limit=0,
            bind=sends_binder("open_best"),
            tier_of=route_tier,
            bound_arguments=SENDS_BOUND,
            effects=frozenset({"cloud_send", "keys", "network", "pointer", "spawn"}),
            category="browser-navigation", rollback="page_control", reversible="partial",
        ),
        PackCapability(
            name="search_here",
            tier=1,
            arguments=frozenset({"text", "where"}),
            run=run_search_here,
            verify=verify_done,
            valid=_valid_search,
            goal=lambda arguments: f"Search VS Code's extensions for {arguments.get('text', '')}.",
            timeout_s=30.0,
            private=True,
            idempotent=True,
            verify_level="self_reported",
            method="keys",
            target_kind="window",
            expects="VS Code's extensions list shows the search for {text}.",
            retry_limit=0,
            effects=frozenset({"clipboard", "keys", "network", "pointer", "type"}),
            category="search-information", rollback="", reversible="partial",
        ),
        PackCapability(
            name="open_option",
            tier=1,
            arguments=frozenset({"option", *BOUND}),
            run=run_open_option,
            verify=verify_done,
            valid=_valid_option,
            goal=_open_goal,
            timeout_s=15.0,
            tier_of=_open_tier,
            bind=bind_open,
            idempotent=False,
            verify_level="self_reported",
            method="atspi",
            target_kind="window",
            expects="The chosen item is open.",
            retry_limit=0,
            effects=frozenset({"keys", "network", "pointer", "spawn"}),
            category="desktop-app-control", rollback="page_control", reversible="partial",
        ),
        # Goals of tier 2 and 3 are read inside "Say approve to …", so they stay lower case.
        PackCapability(
            name="install_option",
            tier=3,
            arguments=frozenset({"option", *BOUND}),
            run=run_install_option,
            verify=verify_done,
            valid=_valid_option,
            goal=lambda arguments: f"install the VS Code extension {_item_said(arguments)}",
            timeout_s=INSTALL_WAIT + 30.0,
            idempotent=False,
            bind=bind_install,
            verify_level="self_reported",
            method="atspi",
            target_kind="window",
            expects="The chosen VS Code extension shows as installed.",
            retry_limit=0,
            effects=frozenset({"file_write", "network", "pointer"}),
            category="system-configuration", rollback="", reversible="partial",
        ),
        PackCapability(
            name="use_option",
            tier=2,
            arguments=frozenset({"option", *BOUND}),
            run=run_use_option,
            verify=verify_done,
            valid=_valid_option,
            goal=lambda arguments: f"make {_item_said(arguments)} VS Code's color theme",
            timeout_s=25.0,
            bind=bind_use,
            idempotent=True,
            verify_level="self_reported",
            method="atspi",
            target_kind="window",
            expects="The chosen theme is VS Code's color theme.",
            retry_limit=0,
            effects=frozenset({"clipboard", "keys", "pointer", "type"}),
            category="system-configuration", rollback="use_option", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: _PHRASES,
    commands=("read the options | choose for me | i like <what you like> | open it | install it | use it | "
              "search the extensions for <words> | open the one about <what>"),
    claim=claim,
)
