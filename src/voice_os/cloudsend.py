"""What a step that sends the person's words or a page's text to a model binds before it is asked (I-1).

Ahmad, 2026-11-16, "Ask every time" (docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md): "choose for me", "which one is about
…", "open the one about …", "which folder has …", "open the folder for …", "summarize this page" and "summarize it"
send the person's words, and a list or a page's text, to the model of the "plan" or "summary" route. Before the tier
is computed, the binder writes two arguments the person never says:

- ``route``: where the request would go now (voice_os.llm.route_label), from the model the handler asks
  (``agent_model``, else ``local_model``) and its purpose. "local" when it runs here; else every concrete cloud model it
  may reach, in order, which makes the step tier 2 (``route_tier``), so the runtime asks first and the question names
  them (voice_os.controls.route_phrase).
- ``sends``: what goes with the words, as the switches of config/agent.txt allow it now: "words", "words,results"
  (search results, cloud_page_text or cloud_choice_text), "words,themes" (the color theme picker's every installed
  theme, cloud_choice_text), "words,options" (another list, cloud_choice_text), "words,folders" (the folder list,
  cloud_choice_text) or "page" (a page's title and text, cloud_page_text). The question says it
  (voice_os.controls.sent_phrase), and the handler sends nothing that it does not name.

The approval covers both (voice_os.approvals.digest), the route is computed again before the run
(voice_os.llm.bound_model), and a run with no bound route asks only the local models. A leaf: it imports the modules it
reads only inside its functions, so the packs that use it (voice_os.choose, folderpick, remember) and the registry
(summarize_page) can all import it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

# The capabilities and the route each asks (voice_os.registry.ROUTED is the like table for project files).
SENDS = {"choose_option": "plan", "open_best": "plan", "find_folder": "plan", "open_folder_for": "plan",
         "summarize_page": "summary", "summarize_it": "summary"}
BOUND = frozenset({"route", "sends"})
# Every value "sends" may hold (voice_os.controls.sent_phrase says each; registry.validate refuses any other).
KINDS = frozenset({"words", "words,results", "words,options", "words,themes", "words,folders", "page"})
_FOLDERS = frozenset({"find_folder", "open_folder_for"})

Binder = Callable[[dict[str, str], Any], str]


def route_tier(arguments: dict[str, str]) -> int:
    """Tier 2 on a cloud route, as the same request sent to Claude is; 0 when it runs here (registry.tier_for keeps
    the capability's own tier when that is higher)."""
    return 0 if arguments.get("route", "local") == "local" else 2


def _choice_sends(name: str, ctx: Any, cloud: bool) -> str:
    """What a choice sends besides the words: what voice_os.choose._shares_options would let go, for the list the window
    in use shows (search results in Firefox, else the list in front), or the person's folders."""
    from voice_os.dictation import window_in_use
    from voice_os.report import load_settings

    settings = load_settings()
    if name in _FOLDERS:
        return "words,folders" if not cloud or settings.cloud_choice_text else "words"
    desktop = getattr(ctx, "desktop", None)
    in_use = window_in_use(desktop) if desktop is not None else None
    if in_use is not None and in_use.kind == "browser" and getattr(ctx, "screen", None) is not None:
        return "words,results" if not cloud or settings.cloud_choice_text or settings.cloud_page_text else "words"
    from voice_os.choose import front_list_kind
    from voice_os.options import KIND_THEME

    # The color theme picker's list is every installed theme, not only the rows it draws (options.option_set).
    shown = "words,themes" if front_list_kind(ctx) == KIND_THEME else "words,options"
    return shown if not cloud or settings.cloud_choice_text else "words"


def sends_binder(name: str, before: Binder | None = None) -> Binder:
    """The binder of ``name`` (one of SENDS): it writes ``route`` and ``sends``, then runs ``before`` (summarize_it's
    page check). The route comes first, because Runtime.spec_for ignores what a binder says but keeps what it binds."""

    def bind(arguments: dict[str, str], ctx: Any) -> str:
        from voice_os.llm import LOCAL_ROUTE, route_label
        from voice_os.report import load_settings

        agent = getattr(ctx, "agent_model", None)
        model = agent if agent is not None else getattr(ctx, "local_model", None)
        if SENDS[name] == "summary":
            # Page text may go to a cloud model only while cloud_page_text says yes (voice_os.codehelp).
            arguments["route"] = route_label(model, "summary", load_settings().cloud_page_text)
            arguments["sends"] = "page"
        else:
            from voice_os.choose import LIKES, UNBOUND
            from voice_os.options import plain_want

            if arguments.get("want") == UNBOUND:
                # "choose for me": the likes said earlier are what would be sent, so the question says them.
                notes: Any = getattr(ctx, "notes", None)
                likes = str(notes.get(LIKES) or "") if notes is not None and hasattr(notes, "get") else ""
                if likes and plain_want(likes) == likes:
                    arguments["want"] = likes
            # With no words to send ("choose for me" with nothing liked yet) nothing goes: it asks what you like.
            words = arguments.get("want", UNBOUND) != UNBOUND
            arguments["route"] = route_label(model, "plan") if words else LOCAL_ROUTE
            arguments["sends"] = _choice_sends(name, ctx, arguments["route"] != LOCAL_ROUTE)
        return before(arguments, ctx) if before is not None else ""

    return bind


__all__ = ["BOUND", "KINDS", "SENDS", "route_tier", "sends_binder"]
