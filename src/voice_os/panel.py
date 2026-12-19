"""The visible Voice OS: the orb, and the details window behind it.

The microphone is on while the button is held, or all the time with hands-free on. Since 2026-11-01 the orb
(voice_os.orb) is what shows: a small pill under the window in front that says what was heard and answered. The
big window is the details window, hidden at start unless state/settings.json has "ui": "window"; a right click on
the orb, "show the details", or starting Voice OS a second time shows it. Every state, heard line, reply, plan
step and waiting approval goes to both.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import signal
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from voice_os import presence
from voice_os.llm import agent_chain, files_model, last_use_line
from voice_os.a11y import focused_in
from voice_os.agent import is_step, split_steps
from voice_os.assistant import Assistant
from voice_os.audit import AuditLog, redact
from voice_os.authgate import EFFECTS_FILE, EffectLog
from voice_os.cancel import CancelToken, end_signalled
from voice_os.desktop import Desktop
from voice_os.lifecycle import (
    SingleInstance,
    ask_running_window,
    autostart_enabled,
    hands_free_wanted,
    load_settings,
    quiet_output,
    raise_window,
    save_settings,
    set_autostart,
    set_launcher,
    should_ask_autostart,
    start_power,
    take_request,
)
from voice_os.context import desktop_line
from voice_os.dictation import PANEL_TITLE
from voice_os.handsfree import LOST_SAY_AFTER, HandsFree, stop_phrases
from voice_os.layla import NAME, OFF_SAID, ON_SAID
from voice_os.listen import NO_SOUND, calibrate, pick_device, record_held, record_utterance
from voice_os.media import Media, Volume
from voice_os.memwatch import record, sample
from voice_os.schedules import keep_ticking
from voice_os.orb import (
    COLORS,
    FOLLOW_MS,
    UI_KEY,
    DetailsHook,
    HintOverlay,
    OrbModel,
    OrbWindow,
    OverlayHook,
    front_window,
    step_line,
    ui_mode,
    window_xid,
    work_area,
)
from voice_os.parse import (
    PAUSED_PHRASES,
    command_grammar,
    is_command_phrase,
    is_page_command,
    page_grammar,
    paused_grammar,
)
from voice_os.paths import AUDIT, COMMAND_MODEL, ROOT, STATE
from voice_os.ptt import Actor
from voice_os.screen import Screen
from voice_os.sites import drop_grammar_query, guide_markup, needs_query_pass, salvage_search
from voice_os.speech import speak
from voice_os.sysinfo import SystemInfo

# The lamp colours, shared with the orb (voice_os.orb.COLORS).
_COLORS = COLORS
# A second launch asks the running window to show itself with this file (lifecycle.ask_running_window).
DETAILS_REQUEST = STATE / "show-details.request"
# `voice-os quit` (2026-12-19): the window quits as its Quit Layla button does.
QUIT_REQUEST = STATE / "quit.request"
# `voice-os stop` (detailed-b SEC-007) asks the running window to press its own Stop with this file, the same way.
STOP_REQUEST = STATE / "stop.request"
# A command a Stop found still ending is named in the start log once more if it has not ended this long after it.
STOP_LATE_SECONDS = 5.0
# Words heard without her name go to the details window only; the orb shows what Voice OS acts on.
NOT_FOR_ME = " (not for me: no command, and no “Layla”)"
_OUTCOME_LAMPS = {
    "succeeded": "Done",
    "failed": "Failed",
    "blocked": "Refused",
    "cancelled": "Stopped",
    "waiting_approval": "Approval",
    "unknown": "Unconfirmed",
}
# How long the outcome lamp shows before the window goes back to listening.
OUTCOME_SECONDS = 3.0


def outcome_lamp(records: list[dict[str, Any]], said: str) -> str:
    """The lamp word after an action, from the audit records it wrote; "" when it wrote none (a reply only)."""
    if not records:
        return ""
    from voice_os.contracts import result_from_records

    return _OUTCOME_LAMPS.get(result_from_records(records, said).outcome.value, "")


def _style(gdk: Any, gtk: Any) -> None:
    provider = gtk.CssProvider()
    provider.load_from_data(
        b"""
        window.voice-os { background-color: #101114; }
        window.voice-os label { color: #f4f2ef; }
        window.voice-os label.muted { color: #a5a5ad; font-size: 12px; }
        window.voice-os label.next { color: #ffb483; font-size: 13px; }
        window.voice-os label.guide { color: #c4c2ca; }
        window.voice-os label.title { font-size: 24px; font-weight: 700; }
        window.voice-os label.eyebrow { color: #ff995f; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
        window.voice-os textview, window.voice-os textview text {
            background-color: #1b1c22; color: #eeeaf4; font-size: 14px;
        }
        window.voice-os scrolledwindow { border-radius: 16px; border: 1px solid #30313a; }
        window.voice-os button { min-height: 32px; border-radius: 10px; border: 1px solid #363740; }
        window.voice-os button.talk {
            background: linear-gradient(110deg, #f16c32, #fb9659);
            color: #15100d; font-weight: 700; font-size: 15px;
            border: none; border-radius: 16px; padding: 12px;
        }
        window.voice-os button.talk label { color: #15100d; }
        window.voice-os button.talk:active { background: #ef5350; }
        window.voice-os button.quiet { background: #25262e; color: #eeeaf4; padding: 6px 12px; }
        window.voice-os button.quiet label { color: #eeeaf4; }
        window.voice-os button:disabled { opacity: 0.45; }
        window.voice-os combobox button { background: #25262e; }
        window.voice-os expander { color: #a5a5ad; padding: 4px; }
        """
    )
    gtk.StyleContext.add_provider_for_screen(
        gdk.Screen.get_default(),
        provider,
        gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def _clip(text: str, limit: int = 160) -> str:
    words = " ".join(text.split())
    if len(words) <= limit:
        return words
    return words[: limit - 3].rstrip() + "..."


# A second reading this close to the first is a near tie. In the 2026-10-30
# evaluation a real "pause" ranked second 0.5 behind "percent"; the topic
# "news today" put the phrase "new tab" third, 2.1 to 2.5 behind. Measured, not derived.
NEAR_TIE = 1.0
MEMORY_SECONDS = 60
SCREEN_SECONDS = 3
# Paused in hands-free: the lamp and orb say what still listens (AGENTS.md: the indicator is always visible).
PAUSED_LINE = "Paused: listening only for “Layla, resume”. Nothing else is heard or kept. The microphone is on."
# After Voice OS speaks, hands-free waits this long so it does not hear its own last word.
ECHO_SECONDS = 0.6
# Said and shown when a command raised inside the actor, held or hands-free (panel finding A6).
DID_NOT_FINISH = "That did not finish."
# The microphone stopped delivering sound while hands-free listens (panel findings C1, A1): the lamp says it is off,
# it is said once after a few tries (handsfree.LOST_SAY_AFTER), and listening goes on by itself once sound is back.
MIC_LOST_LINE = "The microphone stopped delivering sound. Plug it in again: listening goes on by itself."
MIC_LOST_SAID = "The microphone stopped delivering sound."
MIC_BACK_LINE = "The microphone works again."


def intro_text(hands_free: bool) -> str:
    """The first words in the conversation pane, for the way Voice OS is listening."""
    if hands_free:
        return (
            "I'm Layla. No button needed. Simple commands such as “open Firefox”, “scroll down” or “what can I "
            "say” need no name; for anything else say my name first (“Layla, search for robotics”), then more "
            "commands need no name until 30 seconds of quiet. Other talk around you is ignored.\n"
            "Say “pause listening” or click Pause to turn the microphone off."
        )
    return (
        "I'm Layla.\n\nClick Start listening, or hold Space to speak once. Say “Layla, hands free on” to keep "
        "listening without the button.\n"
        "Choose Draft to collect and edit words before inserting them."
    )


def talk_label(hands_free: bool) -> str:
    """The big button turns listening on and off (2026-11-01: it replaced hold-to-talk)."""
    return "Listening · say a command — click to stop" if hands_free else "Start listening"


def next_hint(hands_free: bool) -> str:
    return "Next: say “what can I say”." if hands_free else "Next: click Start listening, or hold Space and speak."


def working_line(loop: HandsFree | None, line: str) -> str:
    """The Working line; while the hands-free loop listens for a stop over the command it heard (decision S4 of
    2026-11-28), it says the microphone is on (the lamp's and the orb's red dot), as long as sound is delivered."""
    if loop is not None and loop.acting and loop.delivering():
        return f"{line} The microphone is on."
    return line


def stop_targets(actor: Any, working: bool) -> dict[str, str]:
    """What a Stop finds running, by kind, for the start log (the owner's Stop cases, 2026-11-28): the window's
    command (``working``), dictation, a waiting question, coding-agent jobs. Kinds only: never a heard word or a name."""
    from voice_os.agentjobs import Board

    found: dict[str, str] = {"command": "a command"} if working else {}
    if actor.field.drafting or actor.writer.drafting or actor.page.drafting:
        found["dictation"] = "dictation"
    if (actor.runtime.pending is not None or actor.forms.pending is not None or actor.field.awaiting_confirmation
            or actor.approvals.waiting() is not None):
        found["question"] = "a waiting question"
    board = getattr(actor.runtime, "agent_jobs", None)
    jobs = len(board.running()) if isinstance(board, Board) else 0
    if jobs:
        found["jobs"] = f"{jobs} coding-agent job{'s' if jobs != 1 else ''}"
    return found


def keep_clicks_off_the_orb(desktop: Any, orb: Any) -> None:
    """Wrap ``desktop``'s pointer actions that press a button or rest the pointer on a point (voice_os.desktop: click,
    and through it click_word; point, press_button, wheel, scroll) so the orb steps aside while each runs
    (OrbWindow.aside): a click Voice OS sends on a point under the orb's Stop box reaches the window there and cannot
    stop the task, and one the orb could not step aside for in time raises OrbInTheWay without being made, so it is
    never reported as made (review r1 S2)."""
    desktop.click = _stepping_aside(orb, desktop.click)
    desktop.point = _stepping_aside(orb, desktop.point)
    desktop.press_button = _stepping_aside(orb, desktop.press_button)
    desktop.wheel = _stepping_aside(orb, desktop.wheel)
    desktop.scroll = _stepping_aside(orb, desktop.scroll)


def _stepping_aside(orb: Any, action: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(action)
    def stepped(*args: Any, **kwargs: Any) -> Any:
        with orb.aside():
            return action(*args, **kwargs)

    return stepped


def stop_answer_path(token: str) -> Path:
    """Where the window answers the `voice-os stop` request ``token`` (C3 of review r1): beside the request, in the
    private state folder, one file per request, so two commands waiting at once each read their own (R4 of review
    r2). The token is hex (take_stop_request)."""
    return STOP_REQUEST.with_name(f"stop.done.{token}")


def take_stop_request() -> str | None:
    """The token of a waiting `voice-os stop` request, once (the request is removed); "" for one whose token could not
    be read (a link is not followed: it is removed and still asks for a Stop, which can only stop); None for none."""
    try:
        fd = os.open(STOP_REQUEST, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError:
        token = ""
    else:
        try:
            token = os.read(fd, 64).decode("ascii", "replace").strip()
        finally:
            os.close(fd)
    if not take_request(STOP_REQUEST):
        return None
    return token if 0 < len(token) <= 32 and all(char in "0123456789abcdef" for char in token) else ""


def answer_stop(token: str, outcome: str) -> None:
    """The window's answer to the `voice-os stop` request ``token``: "stopped", "not-stopped <what>" or "failed
    <error>", one line in a new private file put in place by a rename (a link there is replaced, never followed). A
    failed write is logged: the command then says it had no answer."""
    if not token:
        return
    path = stop_answer_path(token)
    temporary = path.with_name(f".{path.name}.{os.getpid()}")
    try:
        temporary.unlink(missing_ok=True)
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            os.write(fd, f"{token} {' '.join(outcome.split())}\n".encode("utf-8", "replace"))
        finally:
            os.close(fd)
        os.replace(temporary, path)
    except OSError as exc:
        _logged(f"stop: the answer to voice-os stop was not written: {exc}")
        with contextlib.suppress(OSError):
            temporary.unlink(missing_ok=True)


def stop_answer(token: str, wait: float) -> str | None:
    """`voice-os stop`'s side: the window's answer to its request ``token`` within ``wait`` seconds (answer_stop), read
    without following a link; the answer is removed once read. None when none came."""
    path = stop_answer_path(token)
    end = time.monotonic() + wait
    while True:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        except OSError:
            line = ""
        else:
            try:
                line = os.read(fd, 1024).decode("utf-8", "replace").strip()
            finally:
                os.close(fd)
        mine, _, answer = line.partition(" ")
        if mine == token and answer:
            path.unlink(missing_ok=True)
            return answer
        if time.monotonic() >= end:
            return None
        time.sleep(0.05)


def _readings(transcriber: Any, audio: bytes, grammar: str) -> list[tuple[str, float]]:
    """N-best readings and scores when the recognizer offers them, else its one answer."""
    choose = getattr(transcriber, "choices", None)
    if choose is not None:
        readings = [(str(text), float(score)) for text, score in choose(audio, grammar)]
        if readings:
            return readings
    return [(str(transcriber.transcribe(audio, grammar=grammar)), 0.0)]


def _whole(readings: list[tuple[str, float]], accept: Callable[[str], bool]) -> str | None:
    """The first reading that is a whole phrase, if it ranks first or ties the first."""
    if not readings:
        return None
    best = readings[0][1]
    for rank, (text, score) in enumerate(readings[:2]):
        if accept(text) and (rank == 0 or best - score <= NEAR_TIE):
            return text
    return None


def decode_hold(transcriber: Any, audio: bytes, mode: str, log: Callable[[str], None] | None = None) -> str:
    """Choose the recognizer passes for one hold.

    ``commands``: the command grammar. A whole phrase that ranks first, or ties
    the first, wins over the top reading. Words after ``search … for`` always
    come from a free pass. Without a whole phrase, a free pass that reads as a
    command or a list of commands wins.
    ``page``: a page takes free speech, but a whole command phrase wins. The
    2026-10-30 synthetic baseline heard "pause" as "has" and "mute" as "this" without it.
    ``free``: free speech only, for drafts, typing into a page, and add-on names; among equally likely
    readings the one with spoken punctuation wins (stt.pick_dictation).
    ``stops``: while a hands-free command runs, the stop words alone (handsfree.stop_phrases), one pass with
    nothing logged; anything else is "" (decision S4 of 2026-11-28, C2 of its review r1).
    """
    if not audio:
        return ""
    if mode == "stops":
        phrases = stop_phrases()
        grammar = json.dumps([*sorted(phrases), "[unk]"])
        return _whole(_readings(transcriber, audio, grammar), phrases.__contains__) or ""
    if mode == "paused":
        # Paused: one pass with the tiny grammar and nothing logged; only a whole phrase of it counts.
        return _whole(_readings(transcriber, audio, paused_grammar()), PAUSED_PHRASES.__contains__) or ""
    if mode == "commands":
        readings = _readings(transcriber, audio, command_grammar())
        whole = _whole(readings, is_command_phrase)
        heard = drop_grammar_query(whole or readings[0][0])
        if needs_query_pass(heard):
            free = str(transcriber.transcribe(audio))
            if log is not None:
                log(f"heard free: {free}")
            return salvage_search(heard, free)
        if whole is None:
            # No listed phrase: free speech, when it is a command with a name in it
            # ("find my classroom os repository") or several commands in a row.
            free = str(transcriber.transcribe(audio))
            if log is not None:
                log(f"heard free: {free}")
            if free and (is_step(free) or len(split_steps(free)) > 1):
                return free
        return heard
    if mode == "page":
        command = _whole(_readings(transcriber, audio, page_grammar()), is_page_command)
        if command is not None:
            if log is not None:
                log(f"heard command: {command}")
            return command
        return str(transcriber.transcribe(audio))
    # Free speech is mostly dictation: prefer readings with spoken punctuation (stt.pick_dictation) when the
    # transcriber offers n-best readings; test fakes may not.
    dictation = getattr(transcriber, "dictation", None)
    return str(dictation(audio) if callable(dictation) else transcriber.transcribe(audio))


def run_panel(read_only: bool = False) -> int:
    def refuse(sentence: str) -> None:
        print(sentence, file=sys.stderr, flush=True)
        if sys.stdout.isatty():
            return
        # Started from the menu or at login no terminal shows it: a dated start/stop line (the form of _life) in the
        # log the window keeps its errors in (FC-1). Not through quiet_output: this start must not rotate the log a
        # running Voice OS writes. A log that cannot be written changes nothing else.
        from voice_os.paths import private_dir

        log = STATE / "logs" / "panel.log"
        line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} Voice OS did not start: {sentence}\n"
        try:
            private_dir(log.parent)
            descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(descriptor, line.encode())
            finally:
                os.close(descriptor)
        except OSError:
            pass

    if not os.environ.get("DISPLAY"):
        refuse("The status window needs a graphical session.")
        return 1
    try:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401 - imported only to prove GTK 3 loads
    except Exception as exc:
        refuse(f"The status window needs GTK 3, which did not load: {exc}")
        return 1
    lock = SingleInstance(STATE / "panel.lock")
    if not lock.acquire():
        # The running Voice OS shows its details window; one from before the orb is raised by its title.
        raised = ask_running_window(DETAILS_REQUEST) or raise_window()
        refuse("Voice OS is already running." + (" Its window is in front." if raised else ""))
        return 0
    if not sys.stdout.isatty():
        # Started from the menu or at login: errors go to state/logs, heard words go nowhere.
        quiet_output(STATE / "logs" / "panel.log")
    # Start and stop go to the error log with the reason, so an exit is never a mystery
    # again (two ended on 2026-10-30 with nothing logged). Heard words are not written.
    _life(f"started, pid {os.getpid()}")
    from voice_os.report import settings_problem

    if settings_problem():
        _life(settings_problem())  # config/agent.txt consents to nothing: said at start (fix round 2)
    reason = "window closed"
    try:
        panel = Panel(read_only=read_only)
        panel.run()
        reason = panel.exit_reason or reason
    except BaseException as exc:
        reason = f"error: {type(exc).__name__}: {exc}"
        raise
    finally:
        _life(f"stopped: {reason}")
        lock.release()
    return 0


def screen_context(desktop: Any) -> str:
    """The Screen line and the orb's second line, from window titles only (voice_os.context.desktop_line):
    "Screen: VS Code · OS · parse.py ●", "Screen: Firefox · YouTube · search: cats"."""
    return f"Screen: {desktop_line(desktop)}"


def _life(event: str) -> None:
    _logged(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} Voice OS {event}")


def _logged(line: str) -> None:
    """One line on stderr, the start log (state/logs/panel.log in a menu start). A line that cannot be written (that
    log on a full disk) is lost, never raised: no record can stop a Stop (R1 of review r2)."""
    try:
        print(line, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


class Panel:
    def __init__(self, read_only: bool = False, context_line: Callable[[Any], str] = screen_context) -> None:
        """``context_line`` reads where you are from the desktop, for the Screen line and the orb's second line
        (every SCREEN_SECONDS, off the GTK thread): screen_context, or another reader."""
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        gi.require_version("GdkX11", "3.0")
        from gi.repository import Gdk, GdkX11, Gtk  # noqa: F401 - GdkX11 gives X11 windows their get_xid()

        self._gtk = Gtk
        self._gdk = Gdk
        from voice_os.installcap import browser_capabilities, browser_planner

        self.cancel = CancelToken()
        # What the effect guard may do here is the person's setting (config/agent.txt effect_guard; "off" by default).
        from voice_os import authgate
        from voice_os.report import guard_setting

        authgate.limit(guard_setting())
        # The mode in force, in the words of `voice-os check` (SEC-3): it reports and changes nothing.
        _life(f"Effect guard (config/agent.txt): {authgate.LIMIT}")
        # The lookup runs only after the actor below exists.
        planner = browser_planner(here=lambda: self.actor.runtime.project_here())
        desktop = Desktop()
        brain = agent_chain()
        self.actor = Actor(
            desktop,
            self.cancel,
            audit=AuditLog(AUDIT),
            read_only=read_only,
            capabilities=browser_capabilities(),
            planner=planner,
            drafts=STATE / "form-drafts.jsonl",
            profile=STATE / "profile.json",
            media=Media(),
            volume=Volume(),
            screen=self._screen(desktop),
            system=SystemInfo(),
            code_focus=focused_in,
            assistant=Assistant(),
            # One model chain (config/agent.txt); project files reach it only while cloud_files allows.
            local_model=files_model(brain),
            agent_model=brain,
            # Only the window keeps tasks on disk: it is the one instance, so it alone may mark open tasks interrupted.
            tasks=STATE / "tasks.sqlite3",
            approvals_log=STATE / "approvals.jsonl",
            # Every effect is recorded here first (C2): the file the command line shares.
            effects=EffectLog(STATE / EFFECTS_FILE, redact=redact),
            # What "it", the page opened and the summary were, kept across a restart (voice_os.contextstore).
            context=STATE / "context.sqlite3",
            # Schedules and the download trigger, run by this window only while it runs (voice_os.schedules).
            schedules=STATE / "schedules.json",
        )
        if self.actor.interrupted_at_start:
            print(f"tasks interrupted by the last exit: {self.actor.interrupted_at_start}", flush=True)
        if self.actor.notice:
            # A state file that could not be read was set aside; the first reply says it too.
            print(self.actor.notice, flush=True)
        self.actor.runtime.addon_stash = planner.stash
        self.actor.runtime.speaker = lambda text: print(text, flush=True) if text else None
        self.actor.runtime.on_plan = lambda text: self._idle_plan(text)
        # "Layla, shut down the computer", after its question: only this window starts the session tool.
        self.actor.runtime.power_start = start_power
        from voice_os.webresults import fetch_text

        # Search results by rank from the searched site itself (voice_os.webresults); off with page_fetch no.
        self.actor.runtime.fetch = fetch_text
        # An unfinished autopilot plan survives a restart ("continue the plan").
        self.actor.autopilot.store = STATE / "autopilot.json"
        # A reminder that is due is shown and spoken from its timer's thread, and what a schedule says from its own.
        self.actor.notify = self._confirm
        # Set when Voice OS ends: the schedule thread stops checking.
        self._schedule_stop = threading.Event()
        self.transcriber: Any = None
        self.model_error = ""
        self.device: tuple[str, str] | None = None
        self.holding = False
        self._space_down = False
        self._worker_alive = False
        # A command a Stop found running: its cancelled token, when, and whether "not stopped" was logged (_watch_stop).
        self._stop_watch: tuple[CancelToken, float, bool] | None = None
        # What the last Stop left running besides a command, and the `voice-os stop` requests waiting for its answer.
        self._stop_left: list[str] = []
        self._stop_asked: list[str] = []
        # Held while _worker_alive is tested and set: the button, hands-free, the draft and the schedule thread each
        # take the window for one command, and never two at once.
        self._worker_lock = threading.Lock()
        self._closed = False
        self.collect_draft = False
        self.memory_note = ""
        self.exit_reason = ""
        # Hands-free listening: chosen in Settings and kept in settings.json.
        self.hands_free_on = hands_free_wanted(load_settings(STATE / "settings.json"))
        self.hands_free: HandsFree | None = None
        self.speaking = False
        self._quiet_until = 0.0
        # Barge-in (2026-12-19): "stop" said while she speaks a reply ends it. Her own words heard back cannot: a stop
        # word that is in what she is saying is dropped (_hear_stop). "barge_in": false in settings.json turns it off.
        self.barge_in = load_settings(STATE / "settings.json").get("barge_in") is not False
        self._spoken_now = ""
        self._threshold = 0.0
        from voice_os.draft import DictationDraft

        self.draft = DictationDraft()

        self.window = Gtk.Window(title=PANEL_TITLE)
        self.window.set_default_size(540, 820)
        self.window.set_size_request(420, 640)
        self.window.set_keep_above(False)
        self.window.move(48, 48)
        self.window.get_style_context().add_class("voice-os")
        self._shown_last = ""
        _style(Gdk, Gtk)
        self.window.connect("destroy", self._on_destroy)
        self.window.connect("key-press-event", self._key_press)
        self.window.connect("key-release-event", self._key_release)
        self.window.connect("focus-out-event", self._focus_lost)
        # Closing the details window only hides it: the orb stays and Voice OS keeps running (Settings has Quit).
        self.window.connect("delete-event", self._close_details)
        # "orb" (the default) opens only the orb at start; "window" opens this window too (settings.json "ui").
        self.start_ui = ui_mode(load_settings(STATE / "settings.json"))
        # The Screen line and the orb's context line: what is in front, read from the desktop.
        self.context_line = context_line
        # The orb and the numbers of "show numbers" (voice_os.orb): built here, shown from run().
        self.orb_model = OrbModel()
        self.orb = OrbWindow(Gtk, Gdk, self.orb_model, on_left=self._flip_listening, on_right=self.toggle_details,
                             on_stop=self.stop_now, on_reject=self.reject_now)
        # Voice OS's own clicks step the orb aside, so none lands on its Stop box (review r1 S2).
        keep_clicks_off_the_orb(desktop, self.orb)
        self.overlay = HintOverlay(Gtk, Gdk)
        # The last error of the follow timer, logged once rather than every 0.7 seconds.
        self._follow_problem = ""
        self.actor.runtime.ui = DetailsHook(self.show_details, self.hide_details, self.details_shown)
        # "Layla, hands free on" turns the same switch as Settings (built below, before any words are heard).
        self.actor.hands_free_switch = self._spoken_hands_free
        self.actor.runtime.overlay = OverlayHook(self.overlay)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        self.lamp = Gtk.Label()
        self.lamp.set_xalign(0)
        self.wordmark = Gtk.Label()
        self.wordmark.set_xalign(0)
        self.wordmark.set_text(NAME)
        self.wordmark.get_style_context().add_class("title")
        self.wave = Gtk.Label()
        self.wave.set_markup('<span foreground="#ff5500" size="large">▁▃▅▇▅▃▁</span>')
        self.voice_name = Gtk.Label()
        self.voice_name.set_xalign(0)
        self.voice_name.set_markup('<span foreground="#ff5500" weight="bold">Ryan</span>')
        self.state = Gtk.Label()
        self.state.set_xalign(1)
        self.state.get_style_context().add_class("muted")
        header = Gtk.Box(spacing=8)
        header.pack_start(self.lamp, False, False, 0)
        header.pack_start(self.wave, False, False, 0)
        header.pack_start(self.wordmark, False, False, 0)
        header.pack_start(self.voice_name, True, True, 0)
        header.pack_end(self.state, False, False, 0)
        self.detail = Gtk.Label()
        self.detail.set_xalign(0)
        self.detail.set_line_wrap(True)
        self.detail.set_max_width_chars(42)
        self.detail.get_style_context().add_class("muted")
        self.transcript = Gtk.TextView()
        self.transcript.set_editable(False)
        self.transcript.set_cursor_visible(False)
        self.transcript.set_wrap_mode(Gtk.WrapMode.WORD)
        self.transcript.set_left_margin(12)
        self.transcript.set_right_margin(12)
        self.transcript.set_top_margin(12)
        self.transcript.set_bottom_margin(12)
        self.transcript.get_buffer().set_text(intro_text(self.hands_free_on))
        thread = Gtk.ScrolledWindow()
        thread.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        thread.set_min_content_height(240)
        thread.add(self.transcript)
        self.heard_line = Gtk.Label(label="Heard: nothing yet.")
        self.heard_line.set_xalign(0)
        self.heard_line.set_line_wrap(True)
        self.heard_line.set_max_width_chars(48)
        self.heard_line.get_style_context().add_class("muted")
        self.plan_line = Gtk.Label(label="Plan: none")
        self.plan_line.set_xalign(0)
        self.plan_line.set_line_wrap(True)
        self.plan_line.set_max_width_chars(48)
        self.plan_line.get_style_context().add_class("muted")
        self.approval_line = Gtk.Label(label="Approval: none")
        self.approval_line.set_xalign(0)
        self.approval_line.set_line_wrap(True)
        self.approval_line.set_max_width_chars(48)
        self.approval_line.get_style_context().add_class("muted")
        # The autopilot's plan, step by step, while it works; hidden otherwise.
        self.task_line = Gtk.Label(label="")
        self.task_line.set_xalign(0)
        self.task_line.set_line_wrap(True)
        self.task_line.set_max_width_chars(48)
        self.task_line.set_no_show_all(True)
        # Which model answered last, how fast, and today's use and credits (llm.last_use_line).
        self.model_line = Gtk.Label(label="Model: none used yet.")
        self.model_line.set_xalign(0)
        self.model_line.set_line_wrap(True)
        self.model_line.set_max_width_chars(48)
        self.model_line.get_style_context().add_class("muted")
        self.last_line = Gtk.Label(label="Last: nothing yet.")
        self.last_line.set_xalign(0)
        self.last_line.set_line_wrap(True)
        self.last_line.set_max_width_chars(48)
        self.last_line.get_style_context().add_class("muted")
        self.screen_line = Gtk.Label(label="Screen: looking...")
        self.screen_line.set_xalign(0)
        self.screen_line.set_line_wrap(True)
        self.screen_line.set_max_width_chars(48)
        self.screen_line.get_style_context().add_class("muted")
        self.next_line = Gtk.Label(label=next_hint(self.hands_free_on))
        self.next_line.set_xalign(0)
        self.next_line.set_line_wrap(True)
        self.next_line.set_max_width_chars(48)
        self.next_line.get_style_context().add_class("next")
        self.guide = Gtk.Label()
        self.guide.set_xalign(0)
        self.guide.set_line_wrap(False)
        self.guide.set_selectable(True)
        self.guide.set_markup(guide_markup())
        self.guide.get_style_context().add_class("guide")
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(140)
        scroll.add(self.guide)
        phrases = Gtk.Expander(label="Explore voice commands")
        phrases.add(scroll)
        self.talk = Gtk.Button(label=talk_label(self.hands_free_on))
        self.talk.get_style_context().add_class("talk")
        self.talk.set_size_request(-1, 60)
        self.talk.set_tooltip_text("Turns listening on or off. Simple commands need no name; say “Layla” first for "
                                   "anything else. Holding Space still records once.")
        self.talk.connect("clicked", lambda *_: self._flip_listening())
        self.talk.connect("key-press-event", self._key_press)
        self.talk.connect("key-release-event", self._key_release)
        row = Gtk.Box(spacing=8)
        self.stop = Gtk.Button(label="Stop")
        self.stop.get_style_context().add_class("quiet")
        self.stop.connect("clicked", lambda *_: self.stop_now())
        self.pause = Gtk.Button(label="Pause")
        self.pause.get_style_context().add_class("quiet")
        self.pause.connect("clicked", lambda *_: self.toggle_pause())
        for button in (self.stop, self.pause):
            button.connect("key-press-event", self._key_press)
            button.connect("key-release-event", self._key_release)
        row.pack_start(self.stop, True, True, 0)
        row.pack_start(self.pause, True, True, 0)
        eyebrow = Gtk.Label(label="YOUR DESKTOP, BY VOICE")
        eyebrow.set_xalign(0)
        eyebrow.get_style_context().add_class("eyebrow")
        self.mode = Gtk.ComboBoxText()
        self.mode.append_text("Commands  -  take an action")
        self.mode.append_text("Draft  -  collect words, then review")
        self.mode.set_active(0)
        self.mode.connect("changed", self._mode_changed)
        self.mode.set_tooltip_text("Draft mode collects words without running commands.")
        self.pages = Gtk.Stack()
        self.pages.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.pages.add_named(thread, "commands")
        self.draft_view = Gtk.TextView()
        self.draft_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.draft_view.set_left_margin(16)
        self.draft_view.set_right_margin(16)
        self.draft_view.set_top_margin(16)
        self.draft_view.set_bottom_margin(16)
        self.draft_view.set_tooltip_text("Private draft. Edit recognition mistakes here before inserting.")
        draft_scroll = Gtk.ScrolledWindow()
        draft_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        draft_scroll.add(self.draft_view)
        self.pages.add_named(draft_scroll, "draft")
        self.draft_actions = Gtk.Box(spacing=8)
        self.insert_draft = Gtk.Button(label="Insert into Mousepad")
        self.insert_draft.get_style_context().add_class("quiet")
        self.insert_draft.connect("clicked", self._insert_draft)
        self.clear_draft = Gtk.Button(label="Clear draft")
        self.clear_draft.get_style_context().add_class("quiet")
        self.clear_draft.connect("clicked", self._clear_draft)
        self.draft_actions.pack_start(self.insert_draft, True, True, 0)
        self.draft_actions.pack_start(self.clear_draft, False, False, 0)
        self.draft_actions.set_no_show_all(True)
        self.draft_count = Gtk.Label(label="Private draft - kept in memory only")
        self.draft_count.set_xalign(0)
        self.draft_count.get_style_context().add_class("muted")
        self.draft_count.set_no_show_all(True)
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for label in (self.heard_line, self.last_line, self.plan_line, self.model_line):
            details.pack_start(label, False, False, 0)
        inspector = Gtk.Expander(label="Activity details")
        inspector.add(details)
        # First run asks once whether to start at login. Nothing is written until a button is pressed.
        self.settings_path = STATE / "settings.json"
        self.launcher = ROOT / "voice-os"
        self._syncing = False
        self.ask_box = Gtk.Box(spacing=8)
        ask = Gtk.Label(label="Start Layla when you log in?")
        ask.set_xalign(0)
        ask.set_line_wrap(True)
        yes = Gtk.Button(label="Yes")
        later = Gtk.Button(label="Not now")
        for button, answer in ((yes, True), (later, False)):
            button.get_style_context().add_class("quiet")
            button.connect("clicked", lambda _button, choice=answer: self._answer_autostart(choice))
        self.ask_box.pack_start(ask, True, True, 0)
        self.ask_box.pack_start(yes, False, False, 0)
        self.ask_box.pack_start(later, False, False, 0)
        self.ask_box.set_no_show_all(not should_ask_autostart(load_settings(self.settings_path), autostart_enabled()))
        self.login_toggle = Gtk.CheckButton(label="Start Layla when I log in")
        self.login_toggle.set_tooltip_text("Adds or removes ~/.config/autostart/voice-os.desktop.")
        self._sync_login_toggle()
        self.login_toggle.connect("toggled", self._toggle_autostart)
        self.listen_toggle = Gtk.CheckButton(label="Hands-free: listen for commands")
        self.listen_toggle.set_tooltip_text("Keeps the microphone on. Simple commands need no name; after “Layla” and a "
                                            "command, more commands need none until 30 seconds of quiet.")
        self.listen_toggle.set_active(self.hands_free_on)
        self.listen_toggle.connect("toggled", self._toggle_hands_free)
        self.window_toggle = Gtk.CheckButton(label="Open this window when Layla starts")
        self.window_toggle.set_tooltip_text("Otherwise only the orb shows. Right-click the orb, or say “show the "
                                            "details”, to open this window; closing it leaves the orb.")
        self.window_toggle.set_active(self.start_ui == "window")
        self.window_toggle.connect("toggled", self._toggle_start_window)
        quit_button = Gtk.Button(label="Quit Layla")
        quit_button.get_style_context().add_class("quiet")
        quit_button.set_tooltip_text("Turns the microphone off and closes the orb and this window.")
        quit_button.connect("clicked", lambda *_: self._quit())
        settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        settings_box.pack_start(self.listen_toggle, False, False, 0)
        settings_box.pack_start(self.login_toggle, False, False, 0)
        settings_box.pack_start(self.window_toggle, False, False, 0)
        settings_box.pack_start(quit_button, False, False, 0)
        settings = Gtk.Expander(label="Settings")
        settings.add(settings_box)
        for child, expand in (
            (eyebrow, False), (header, False), (self.ask_box, False), (self.detail, False),
            (self.mode, False), (self.pages, True), (self.draft_count, False),
            (self.draft_actions, False), (self.screen_line, False), (self.next_line, False),
            (self.task_line, False), (self.approval_line, False), (self.talk, False), (row, False),
            (inspector, False), (phrases, False), (settings, False),
        ):
            box.pack_start(child, expand, expand, 0)
        self.window.add(box)
        self._show("Idle", "Loading the speech model. The microphone is off.")

    def _answer_autostart(self, yes: bool) -> None:
        settings = load_settings(self.settings_path)
        settings["asked_autostart"] = True
        save_settings(self.settings_path, settings)
        self.ask_box.hide()
        if yes:
            said = self._cannot_start() or f"{set_autostart(True, self.launcher)} {set_launcher(True, self.launcher)}"
        else:
            said = "Layla will not start at login. You can change this under Settings."
        self._sync_login_toggle()
        self._show("Idle", said)

    def _toggle_autostart(self, button: Any) -> None:
        if self._syncing:
            return
        on = bool(button.get_active())
        said = (self._cannot_start() if on else "") or set_autostart(on, self.launcher)
        self._sync_login_toggle()
        self._show("Idle", said)

    @staticmethod
    def _cannot_start() -> str:
        """The launcher runs ROOT/.venv/bin/python and stops at once without it, so no menu or login entry is written
        for a tree that has none (D1, the window started the worktree way): the check and the two lines of
        ./voice-os install (__main__._lifecycle; tests/test_quit_cleanly.py pins them equal). "" when it can start."""
        python = ROOT / ".venv" / "bin" / "python"
        if python.is_file() and os.access(python, os.X_OK):
            return ""
        return (f"Missing {ROOT}/.venv. Create it with: python3 -m venv --system-site-packages .venv && "
                ".venv/bin/pip install -r requirements.txt Nothing was added to the menu or to start at login. "
                "Run this again after that.")

    def _sync_login_toggle(self) -> None:
        # The switch shows what is on disk, so a refused write cannot leave it lying.
        self._syncing = True
        try:
            self.login_toggle.set_active(autostart_enabled())
        finally:
            self._syncing = False

    def _toggle_start_window(self, button: Any) -> None:
        settings = load_settings(self.settings_path)
        settings[UI_KEY] = "window" if button.get_active() else "orb"
        save_settings(self.settings_path, settings)
        self.start_ui = ui_mode(settings)

    def show_details(self) -> bool:
        """The details window in front (a right click on the orb, "show the details", or a second launch)."""
        if self._closed:
            return False
        self.window.show()
        self.window.present()
        return bool(self.window.get_visible())

    def hide_details(self) -> bool:
        if self._closed:
            return False
        self.window.hide()
        # A hidden window gets no key release: Space must not stay held.
        self.holding = False
        self._space_down = False
        return not self.window.get_visible()

    def details_shown(self) -> bool:
        return bool(self.window.get_visible())

    def toggle_details(self) -> None:
        if self.window.get_visible():
            self.hide_details()
        else:
            self.show_details()

    def _close_details(self, *_args: Any) -> bool:
        self.hide_details()
        # Handled: the window is kept, hidden. Destroying it would end Voice OS.
        return True

    def _quit(self) -> None:
        self.exit_reason = "Quit in the details window"
        self.window.destroy()

    def _focus_lost(self, *_args: Any) -> bool:
        # A missed key release must not leave the microphone recording.
        self.holding = False
        self._space_down = False
        return False

    def _mode_changed(self, combo: Any) -> None:
        self.collect_draft = combo.get_active() == 1
        self.pages.set_visible_child_name("draft" if self.collect_draft else "commands")
        self.draft_actions.set_visible(self.collect_draft)
        self.insert_draft.set_visible(self.collect_draft)
        self.clear_draft.set_visible(self.collect_draft)
        self.draft_count.set_visible(self.collect_draft)
        self._apply_board()

    def _screen(self, desktop: Any) -> Any:
        """The screen reader, with page controls from the Voice OS Bridge add-on when you turned it on."""
        from voice_os import bridge

        screen = Screen(desktop)
        if not bridge.wanted(load_settings(STATE / "settings.json")):
            return screen
        started = bridge.start()
        if isinstance(started, str):
            print(started, flush=True)
            return screen
        print(f"browser bridge listening on 127.0.0.1:{started.port}", flush=True)
        return bridge.BridgedScreen(screen, started, desktop)

    def _draft_text(self) -> str:
        buffer = self.draft_view.get_buffer()
        return str(buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True))

    def _clear_draft(self, *_args: Any) -> None:
        if self._worker_alive:
            return
        self.draft.clear()
        self.draft_view.get_buffer().set_text("")
        self.draft_count.set_text("Private draft - kept in memory only")

    def _collect_transcript(self, text: str) -> bool:
        if self.draft.append(text):
            self.draft_view.get_buffer().set_text(self.draft.text)
            self.draft_count.set_text(f"{len(self.draft.text)} characters - review before inserting")
        else:
            self.draft_count.set_text("No clear words added, or draft limit reached. Please try again.")
        return False

    def _insert_draft(self, *_args: Any) -> None:
        if self._worker_alive or self.actor.runtime.read_only:
            return
        text = self._draft_text()
        if not text.strip():
            self._show("Idle", "The draft is empty.")
            return
        if len(text) > self.draft.limit:
            self._show("Idle", "The draft is too long. Keep it under 20,000 characters.")
            return
        if self.actor.runtime.pending or self.actor.forms.pending or self.actor.writer.revision:
            self._show("Idle", "Resolve the waiting approval before inserting a draft.")
            return
        targets = self.actor.writer._candidates()
        if len(targets) != 1:
            self._show("Idle", "Open exactly one Mousepad window to choose a clear destination.")
            return
        with self._worker_lock:
            if self._worker_alive:
                return
            self._worker_alive = True
        self.cancel = CancelToken()
        self.actor.use_cancel(self.cancel)
        self.actor.writer.window_id = targets[0]
        self.mode.set_sensitive(False)
        self.draft_view.set_editable(False)
        self._show("Working", "Inserting the reviewed draft into Mousepad.")

        def insert() -> None:
            from gi.repository import GLib
            try:
                result = self.actor.writer.insert(text, literal=True)
                self.actor._logged(result)
                message = result.said
            except Exception:
                message = "Insertion did not finish. Check Mousepad before retrying."
            finally:
                self._worker_alive = False
            GLib.idle_add(self._finish_insert, message)
        threading.Thread(target=insert, daemon=True).start()

    def _finish_insert(self, message: str) -> bool:
        if self._closed:
            return False
        self.mode.set_sensitive(True)
        self.draft_view.set_editable(True)
        self._show("Idle", message + " The draft is retained here.")
        self._apply_board()
        return False

    def run(self) -> None:
        from gi.repository import GLib

        self._adopt_agent_jobs()
        threading.Thread(target=self._start_up, daemon=True).start()
        threading.Thread(target=self._watch_screen, daemon=True).start()
        # Schedules are checked inside this process only, while it runs: no cron job, timer unit or service.
        threading.Thread(target=keep_ticking, args=(self._schedule_turn, self._schedule_stop), daemon=True,
                         name="schedules").start()
        # The details window's contents are ready; the window itself opens at start only with "ui": "window".
        child = self.window.get_child()
        if child is not None:
            child.show_all()
        if self.start_ui == "window":
            self.window.show()
        # A request left before this start is stale: this start shows what the setting says.
        take_request(DETAILS_REQUEST)
        take_request(STOP_REQUEST)  # a stop asked before this start has nothing to stop
        take_request(QUIT_REQUEST)
        # Placed under the window in front before it is shown, so it never appears anywhere else first.
        self._follow()
        self.orb.show()
        GLib.timeout_add(FOLLOW_MS, self._follow)
        GLib.timeout_add_seconds(MEMORY_SECONDS, self._watch_memory)
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, self._on_signal, number)
        self._gtk.main()

    def _adopt_agent_jobs(self) -> None:
        """Coding-agent jobs and pipelines a Voice OS killed outright left running are taken over as the window starts,
        not at the first agent phrase: their time limit is watched again and Stop reaches them (voice_os.agentpipes.
        pipelines, voice_os.agentjobs.Board.recover). A failure is logged; the window starts anyway."""
        from voice_os.agentpipes import pipelines

        try:
            pipelines(self.actor.runtime)
        except Exception as exc:
            print(f"agent jobs: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)

    def _follow(self) -> bool:
        """Every 0.7 s: a stop request and a second launch's request, the window in front for the orb and the numbers, and the orb's
        own view (a reply folds away after a few seconds). The orb moves only when that window moved."""
        if self._closed:
            return False
        try:
            asked = take_stop_request()
            if asked is not None:
                try:
                    self.stop_now()  # `voice-os stop`: the Stop button's own path, and nothing else
                except Exception as exc:
                    # Logged and answered; the rest of this tick still runs (C3 of review r1).
                    _logged(f"stop: {type(exc).__name__}: {exc}")
                    answer_stop(asked, f"failed {type(exc).__name__}: {exc}")
                else:
                    self._stop_asked.append(asked)
            Panel._watch_stop(self)
            if take_request(DETAILS_REQUEST):
                self.show_details()
            if take_request(QUIT_REQUEST):
                self.exit_reason = "voice-os quit"
                self.window.destroy()  # the Quit Layla button's own path
                return False
            own = {xid for xid in (self.orb.xid(), self.overlay.xid(), window_xid(self.window)) if xid is not None}
            front = front_window(self._gdk, own)
            area = front.area if front is not None else work_area(self._gdk)
            self.orb.follow(front, area)
            self.overlay.follow(front)
            self.orb.refresh()
        except Exception as exc:
            # GLib drops a timer whose callback raises: one bad reading must not stop the orb following for good.
            problem = f"orb: {type(exc).__name__}: {exc}"
            if problem != self._follow_problem:
                _logged(problem)  # a line that cannot be written must not end the timer either (R1 of review r2)
                self._follow_problem = problem
        return True

    def _on_signal(self, number: int) -> bool:
        """SIGHUP arrives when the session ends, SIGTERM from earlyoom or a logout."""
        self.exit_reason = f"signal {signal.Signals(number).name}"
        self.window.destroy()
        return False

    def _watch_memory(self) -> bool:
        """One line a minute in state/logs/memory.log; the hint warns when memory is low."""
        if self._closed:
            return False
        try:
            item = sample(os.getpid())
            if self.actor.persist:
                # No telemetry is kept in read-only mode (voice_os.policy.persists); the hint still warns.
                record(STATE / "logs" / "memory.log", item)
        except OSError:
            return True
        self.memory_note = f"Memory is low: {item.available_kib // 1024} MiB free. " if item.low else ""
        model = self.actor.runtime.local_model
        if item.low and getattr(model, "last_choice", None) is not None:
            # A model Voice OS used is unloaded now rather than a minute later; off the window's thread.
            threading.Thread(target=model.release, daemon=True).start()
        return True

    def stop_now(self) -> None:
        """The Stop button, Escape, the orb's Stop box, a stop said while a hands-free command runs, and `voice-os
        stop`. The start log tells a requested Stop apart from what it stopped (the owner's Stop cases, 2026-11-28):
        "stop requested" with what was running, then "stopped" with what ended and "not stopped yet" with what did
        not; a command still ending is followed by the 0.7 s timer (_watch_stop). Those lines are written after the
        cancelling, and a line that cannot be written is lost, never raised (R1 of review r2)."""
        try:
            found = stop_targets(self.actor, self._worker_alive)  # memory only, read before anything ends
        except Exception:
            found = {}
        token = self.cancel
        self.holding = False
        self._space_down = False
        self.cancel.cancel()
        try:
            # The same reset as a spoken stop; this button once left field dictation on.
            self.actor.halt()
        except Exception as exc:
            _life("stop requested; " + (f"running: {', '.join(found.values())}" if found else "nothing was running"))
            _life(f"stop failed part way: {type(exc).__name__}: {exc}")
            raise
        # Stop first, records last (R1 of review r2): the lines below are written once everything is cancelled, and
        # one that cannot be written (_life) never raises.
        _life("stop requested; " + (f"running: {', '.join(found.values())}" if found else "nothing was running"))
        left = stop_targets(self.actor, self._worker_alive)
        ended = [name for kind, name in found.items() if kind not in left]
        still = [name for kind, name in found.items() if kind in left]
        if ended:
            _life(f"stopped: {', '.join(ended)}")
        if still:
            _life(f"not stopped yet: {', '.join(still)}")
        self._stop_left = [name for kind, name in found.items() if kind in left and kind != "command"]
        if "command" in found and "command" in left:
            watch = self._stop_watch
            if watch is None or watch[0] is not token:
                self._stop_watch = (token, time.monotonic(), False)
        self.pause.set_label("Pause")
        if self.hands_free is not None and self.hands_free.running and not self.hands_free.delivering():
            # No sound comes from the microphone: the lamp must not say it is on (F4 of the mic-lost review).
            state, detail = self._resting()
            self._show(state, f"Stopped. {detail}")
        elif self.hands_free is not None and self.hands_free.running:
            self._show("Hands-free", "Stopped. Still listening. The microphone is on.")
        else:
            self._show("Idle", "Stopped. The microphone is off.")
        self._apply_board()

    def _watch_stop(self) -> None:
        """Every 0.7 s (_follow): once a command a Stop found running has ended, "stopped: a command" in the start log;
        if it has not STOP_LATE_SECONDS after the Stop, "not stopped" once. It ended when the window's worker is no
        longer alive or a later command holds the window's token. Then each `voice-os stop` waiting is answered
        (answer_stop): "stopped" once nothing the Stop found is left, else "not-stopped <what>" once that is late."""
        watch = self._stop_watch
        if watch is not None:
            token, began, late = watch
            took = time.monotonic() - began
            if not self._worker_alive or self.cancel is not token:
                self._stop_watch = watch = None
                _life(f"stopped: a command, {took:.1f} s after the stop request")
            elif not late and took >= STOP_LATE_SECONDS:
                self._stop_watch = watch = (token, began, True)
                _life(f"not stopped {STOP_LATE_SECONDS:g} s after the stop request: a command")
        if not self._stop_asked or (watch is not None and not watch[2]):
            return  # nobody asks, or the command is still ending and not late yet
        left = [*self._stop_left, *(["a command"] if watch is not None else [])]
        outcome = f"not-stopped {', '.join(left)}" if left else "stopped"
        for asked in self._stop_asked:
            answer_stop(asked, outcome)
        self._stop_asked = []

    def reject_now(self) -> None:
        """The orb's Reject control (detailed-b UI-004): the word "reject" through the turn words heard hands-free take
        (_hands_free_act), on a worker of its own as theirs, so it refuses exactly what the spoken word refuses."""
        threading.Thread(target=self._hands_free_act, args=("reject",), daemon=True).start()

    def toggle_pause(self) -> None:
        if self.actor.paused:
            self.actor.paused = self.actor.asleep = False
            self.actor.phase = "idle"
            self.pause.set_label("Pause")
            self._show(*self._resting())
            self._apply_board()
            return
        self.holding = False
        self.actor.paused = True
        self.actor.phase = "paused"
        self.pause.set_label("Resume")
        listening = self.hands_free is not None and self.hands_free.running
        if listening and self.hands_free is not None and not self.hands_free.delivering():
            # As after a Stop: the lost microphone's line, never "The microphone is on." (F4 of the mic-lost review).
            self._show(*self._resting())
        else:
            self._show("Paused", PAUSED_LINE if listening else "Paused. The microphone is off.")
        self._apply_board()

    def _begin(self) -> None:
        if self._closed or self._worker_alive:
            return
        if self.collect_draft:
            try:
                self.draft.replace(self._draft_text())
            except ValueError as exc:
                self._show("Idle", str(exc))
                return
        with self._worker_lock:
            if self._closed or self._worker_alive:
                return
            self._worker_alive = True
        self.mode.set_sensitive(False)
        self.draft_view.set_editable(False)
        self.holding = True
        self.cancel = CancelToken()
        self.actor.use_cancel(self.cancel)
        self.actor.phase = "listening"
        self._show("Listening", "Recording. Release to send. The microphone is on.")
        token = self.cancel
        threading.Thread(target=self._worker, args=(token,), daemon=True).start()

    def _end(self) -> None:
        self.holding = False

    def _key_press(self, _widget: Any, event: Any) -> bool:
        if event.keyval == self._gdk.KEY_Escape:
            self.stop_now()
            return True
        if self.window.get_focus() == self.draft_view:
            return False
        if event.keyval != self._gdk.KEY_space:
            return False
        if self._space_down:
            return True
        self._space_down = True
        self._begin()
        return True

    def _key_release(self, _widget: Any, event: Any) -> bool:
        if event.keyval != self._gdk.KEY_space:
            return False
        self._space_down = False
        self._end()
        return True

    def _worker(self, token: CancelToken) -> None:
        said = ""
        try:
            said = self._listen_and_act(token)
            if said and token.cancelled:
                # Confirm the stop. Do not track this speech or the token kills it.
                self._confirm(said)
            elif said:
                self._speak(said, token)
        except Exception as exc:
            print(str(exc), file=sys.stderr)
            said = DID_NOT_FINISH
            self._say_failure(token)
        finally:
            self.holding = False
            self._worker_alive = False
        if self._closed:
            return
        from gi.repository import GLib
        GLib.idle_add(self._finish_worker)
        listening = self.hands_free is not None and self.hands_free.running
        if listening:
            # The microphone stays on for hands-free; the line must not say otherwise.
            state, detail = self._resting()
            self._idle_show(state, f"{said} {detail}".strip() if said and not token.cancelled else detail)
        elif token.cancelled:
            self._idle_show("Idle", "Stopped. The microphone is off.")
        elif self.actor.paused:
            self._idle_show("Paused", "Paused. The microphone is off.")
        elif said:
            self._idle_show("Idle", f"{said} The microphone is off.")
        else:
            self._idle_show("Idle", self._hint())

    def _finish_worker(self) -> bool:
        if not self._closed:
            self.mode.set_sensitive(True)
            self.draft_view.set_editable(True)
        return False

    def _listen_and_act(self, token: CancelToken) -> str:
        if self.model_error:
            return self.model_error
        if self.transcriber is None:
            return "The speech model is still loading."
        if token.cancelled:
            return "Stopped."
        if not self.holding:
            return ""
        if self.device is None:
            self.device = pick_device()
        if token.cancelled:
            return "Stopped."
        if not self.holding:
            return ""
        if self.device is None:
            return self.actor.accept("", microphone_open=False)
        # Hands-free lets go of the microphone within a tenth of a second; wait for it.
        for _ in range(20):
            if self.hands_free is None or not self.hands_free.recording:
                break
            time.sleep(0.05)
        audio = record_held(
            self.device[0],
            lambda: self.holding and not token.cancelled,
            token,
        )
        if token.cancelled:
            return "Stopped."
        if audio is None or audio is NO_SOUND:
            # The recorder could not start, or it ended before delivering anything (the device is gone or busy):
            # forget the device, so the hint names none and the next hold chooses again (panel finding A1).
            self.device = None
            return self.actor.accept("", microphone_open=False)
        self._idle_show("Working", "Transcribing. The microphone is off.")
        busy = (
            self.collect_draft
            or self.actor.writer.drafting
            or self.actor.page.drafting
            or self.actor.field.drafting
            or self.actor.addon_wait
            or self.actor.session
        )
        mode = "free" if busy else ("page" if self.actor.site_mode else "commands")
        heard = decode_hold(self.transcriber, audio, mode, log=lambda line: print(line, flush=True))
        if not self.collect_draft:
            print(f"heard: {heard}", flush=True)
        self._set_heard(heard)
        if token.cancelled:
            return "Stopped."
        if self.collect_draft:
            from gi.repository import GLib
            GLib.idle_add(self._collect_transcript, heard)
            return ""  # Draft text is data, even when it sounds like an action.
        said = self.actor.accept(heard)
        print(f"reply: {said}", flush=True)
        self._idle_board()
        return said

    def _speak(self, text: str, token: CancelToken) -> None:
        from gi.repository import GLib

        self.actor.phase = "speaking"
        self._idle_show("Speaking", text)
        # What is said is the orb's reply, also when it is the same words as the last one ("I did not catch that."),
        # which the conversation pane does not add again.
        GLib.idle_add(self._orb_reply, text)
        print(text, flush=True)
        if token.cancelled or not text:
            return
        # Nothing but a stop is heard while this plays (barge-in, _stop_ready), so a question it asks is timed from
        # its end (approvals.Broker.heard).
        asked = self.actor.approvals.waiting()
        self._spoken_now = text
        self.speaking = True
        try:
            speak(text, token)
        finally:
            self.speaking = False
            self._quiet_until = time.monotonic() + ECHO_SECONDS
            self.actor.gateway.heard(asked)

    def _confirm(self, text: str) -> None:
        from gi.repository import GLib

        self._idle_show("Idle", text)
        print(text, flush=True)
        if text:
            # A due reminder or a confirmed stop is said too: the orb shows it as a reply.
            GLib.idle_add(self._orb_reply, text)
            self._spoken_now = text
            self.speaking = True
            try:
                speak(text)
            finally:
                self.speaking = False
                self._quiet_until = time.monotonic() + ECHO_SECONDS

    def _start_up(self) -> None:
        """The opening: the speech model, the microphone and hands-free listening, then one short greeting."""
        try:
            self._load_model()
        finally:
            self._greet()

    def _greet(self) -> None:
        """Say the opening (voice_os.presence.opening): a greeting for the hour, how to talk, then only what is wrong
        (the speech recognizer, the microphone, every cloud model) and what a restart left unfinished. Said once per
        start; "greeting": false in state/settings.json keeps the start silent. A failure is only logged."""
        try:
            if self._closed or load_settings(self.settings_path).get("greeting") is False:
                return
            problems: list[str] = []
            if self.model_error:
                problems.append(f"{self.model_error} I cannot hear you yet.")
            elif self.hands_free_on and self.device is None:
                problems.append("I cannot find a working microphone yet. I will keep trying.")
            try:
                ready = self.actor.runtime.agent_model.ready() == ""
            except Exception:
                ready = False
            if not ready:
                problems.append("No cloud model is ready, so only fixed commands work.")
            listening = self.hands_free is not None and self.hands_free.running and not self.model_error
            text = presence.opening(time.localtime().tm_hour, listening=listening, problems=problems,
                                    waiting=self.actor.resume_hint())
            print(f"greeting: {text}", flush=True)
            self._speak(text, CancelToken())
            self._idle_show(*self._resting())
        except Exception as exc:
            print(f"greeting: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)

    def _load_model(self) -> None:
        path = COMMAND_MODEL
        if not (path / "conf").is_dir():
            self.model_error = "The speech model is missing."
            self._idle_show("Idle", self.model_error + " The microphone is off.")
            return
        try:
            from voice_os.stt import Transcriber

            self.transcriber = Transcriber(path)
        except Exception as exc:
            print(str(exc), file=sys.stderr)
            if isinstance(exc, ImportError) and (exc.name or "").split(".")[0] == "vosk":
                # The model is there; the library that reads it is not (D2, ./voice-os check says the same). "vosk"
                # and "./voice-os" are no words of the small speech model, so push-to-talk says a shorter sentence.
                self.model_error = "The speech recognizer is not installed. Run voice OS check."
                self._idle_show("Idle", "The speech recognizer (vosk) is not installed. Run ./voice-os check. "
                                        "The microphone is off.")
                return
            self.model_error = "The speech model did not load."
            self._idle_show("Idle", self.model_error + " The microphone is off.")
            return
        self.device = pick_device()
        if self.device is not None:
            print(f"microphone: {self.device[1]} ({self.device[0]})", flush=True)
        if self.hands_free_on:
            self._start_hands_free()
        self._idle_show(*self._resting())

    def _resting(self) -> tuple[str, str]:
        """The lamp and line when nothing is happening."""
        if self.hands_free is not None and self.hands_free.running:
            if not self.hands_free.delivering():
                # Nothing is being recorded while no sound comes: the lamp must not say the microphone is on.
                return "Idle", MIC_LOST_LINE + " The microphone is off."
            if self.actor.paused:
                return ("Sleeping", presence.SLEEP_LINE) if self.actor.asleep is True else ("Paused", PAUSED_LINE)
            if self.actor.runtime.pending is not None or self.actor.forms.pending is not None:
                return "Approval", f"Waiting for you: {self.actor.about_line()} Say approve or reject. The microphone is on."
            hint = self.actor.resume_hint()
            waiting = f" {hint}" if hint else ""
            return "Hands-free", (self.memory_note + "Listening: simple commands need no name; say “Layla” first for "
                                  "anything else." + waiting + " The microphone is on.")
        return "Idle", self._hint()

    def _flip_listening(self) -> None:
        """The big button: listening on or off, through the same switch as Settings, so the choice is saved."""
        toggle: Any = self.listen_toggle
        toggle.set_active(not toggle.get_active())

    def _toggle_hands_free(self, button: Any) -> None:
        settings = load_settings(self.settings_path)
        settings["hands_free"] = bool(button.get_active())
        save_settings(self.settings_path, settings)
        self.hands_free_on = bool(button.get_active())
        self.talk.set_label(talk_label(self.hands_free_on))
        self.next_line.set_text(next_hint(self.hands_free_on))
        if self.hands_free_on:
            threading.Thread(target=self._start_hands_free, daemon=True).start()
        elif self.hands_free is not None:
            self.hands_free.stop()
            self.hands_free = None
        self._show(*self._resting())

    def _spoken_hands_free(self, on: bool) -> str:
        """"Layla, hands free on" or "off": saved at once, then the Settings switch is turned on the window's thread,
        which opens or closes the microphone and changes the lamp (_toggle_hands_free)."""
        from gi.repository import GLib

        if not self.actor.persist:
            # Read-only mode (voice_os.policy.persists): a spoken setting is not saved.
            return "This session changes no files, so I did not save the hands-free setting."
        settings = load_settings(self.settings_path)
        settings["hands_free"] = on
        save_settings(self.settings_path, settings)
        GLib.idle_add(self.listen_toggle.set_active, on)
        return ON_SAID if on else OFF_SAID

    def _start_hands_free(self) -> None:
        """Measure the room once, then listen in a thread until the switch goes off. With no device known (none was
        found, or a hold forgot a gone one) the loop starts as after a lost microphone: it chooses one on each try,
        with a pause, and the lamp says the microphone is off until one delivers sound (review r1 F2)."""
        if self.hands_free is not None or self.transcriber is None or self._closed:
            return
        if self.device is not None:
            self._threshold = calibrate(self.device[0])
            print(f"hands-free threshold: {self._threshold:.0f}", flush=True)
        else:
            self._threshold = 0.0  # not measured: the room is measured on the device found (review r2 R1)
        transcriber = self.transcriber
        self.hands_free = HandsFree(
            record=self._hands_free_record,
            decode=lambda audio: decode_hold(transcriber, audio, self._decode_mode(), log=lambda line: print(line, flush=True)),
            act=self._hands_free_act,
            ignored=lambda heard: self._set_heard(f"{heard}{NOT_FOR_ME}"),
            ready=self._hands_free_ready,
            actor=self.actor,
            say=self._hands_free_hint,
            lost=self._hands_free_lost,
            back=self._hands_free_back,
            # While a command it heard runs, the stop words alone, decoded with their own grammar, which logs nothing
            # (decision S4 of 2026-11-28; every stop word, C2 of its review r1). Called on the class: the window's
            # stand-ins carry only the state they read.
            stop_ready=lambda: Panel._stop_ready(self),
            hear_stop=lambda audio: Panel._hear_stop(self, transcriber, audio),
            on_stop=lambda: Panel._stop_heard(self),
        )
        if self.device is None:
            self.hands_free.missed = 1
        threading.Thread(target=self.hands_free.run, daemon=True).start()
        self._idle_show(*self._resting())

    def _hands_free_record(self, keep_going: Callable[[], bool]) -> bytes | None:
        """One hands-free recording; None when no sound was delivered. After a recording that delivered none the
        device is chosen again first, as at start (a re-plugged USB card can come back under another number), and a
        new one is measured; while none delivers nothing is recorded and the device is forgotten, so the hint names
        none."""
        device = self.device
        loop = self.hands_free
        if device is None or (loop is not None and not loop.delivering()):
            if not keep_going():
                return b""
            chosen = pick_device()
            if chosen is None:
                self.device, self._threshold = None, 0.0  # the room's measure goes with its device
                return None
            if loop is not None:
                # From here the room is measured and then recorded: the lamp says the microphone is on (review r1 F1).
                loop.found()
                if not self._closed:
                    self._idle_show(*self._resting())
            if chosen != device:
                print(f"microphone: {chosen[1]} ({chosen[0]})", flush=True)
                self.device = chosen
            if chosen != device or self._threshold <= 0.0:
                # 0.0 is "not measured" (calibrate never gives under 450): a hold chose the device (review r2 R1).
                self._threshold = calibrate(chosen[0])
            device = chosen
        audio = record_utterance(device[0], self._threshold, 12, keep_going)
        return None if audio is None or audio is NO_SOUND else audio

    def _hands_free_lost(self, count: int) -> None:
        """``count`` hands-free recordings in a row delivered no sound: the lamp says the microphone is off, and after
        LOST_SAY_AFTER of them it is said, once."""
        if self._closed:
            return
        self._idle_show(*self._resting())
        loop = self.hands_free
        if count < LOST_SAY_AFTER or loop is None or loop.told:
            return
        with self._worker_lock:
            if self._worker_alive:
                return  # said at the next miss, when nothing else runs
            # A token of its own, made the window's so Stop still cuts it short: the last one may be cancelled
            # already, and a cancelled token says nothing (review r1 F5).
            token = CancelToken()
            self.cancel = token
        loop.told = True
        self._speak(MIC_LOST_SAID, token)
        self._idle_show(*self._resting())

    def _hands_free_back(self) -> None:
        """Sound again after a lost microphone: the lamp says so, and listening goes on."""
        if not self._closed:
            state, detail = self._resting()
            self._idle_show(state, f"{MIC_BACK_LINE} {detail}")

    def _hands_free_ready(self) -> bool:
        return (
            self.hands_free_on
            and not self._closed
            and not self._worker_alive
            and not self.holding
            and not self.speaking
            and not self.collect_draft
            # Paused still listens, only for "Layla, resume" and stop (_decode_mode, handsfree.Gate).
            and time.monotonic() >= self._quiet_until
        )

    def _stop_ready(self) -> bool:
        """Whether the hands-free loop may listen for a stop while the command it heard runs (decision S4 of
        2026-11-28): hands-free on, the command running, Space not held, no draft, Voice OS not speaking and past the
        echo guard after she spoke (her own voice must not stop her), and the microphone delivering sound."""
        loop = self.hands_free
        talking = self.speaking and getattr(self, "barge_in", False) is True
        return (
            self.hands_free_on
            and not self._closed
            and self._worker_alive
            and not self.holding
            and (talking or not self.speaking)
            and not self.collect_draft
            and (talking or time.monotonic() >= self._quiet_until)
            and loop is not None
            and loop.delivering()
        )

    def _hear_stop(self, transcriber: Any, audio: bytes) -> str:
        """The stop words in ``audio`` (decode_hold's "stops" pass), or "". Heard while she speaks or just after
        (barge-in, _stop_ready), words that are all in what she is saying (a word of it starts with each: "stop" in
        "stopped") are her own voice back from the speakers, never a stop."""
        said = decode_hold(transcriber, audio, "stops")
        if not said or not (self.speaking or time.monotonic() < self._quiet_until):
            return said
        spoken = "".join(c if c.isalpha() or c == "'" else " " for c in str(getattr(self, "_spoken_now", "")).lower())
        heard = [word for word in said.split() if word != "layla"]
        if heard and all(any(token.startswith(word) for token in spoken.split()) for word in heard):
            return ""
        return said

    def _stop_heard(self) -> None:
        """A stop word heard while a hands-free command runs: its token is cancelled at once (the loop's thread), and
        the Stop button's own stop_now runs on the window's thread. It can only stop."""
        from gi.repository import GLib

        self.cancel.cancel()
        GLib.idle_add(self.stop_now)

    def _decode_mode(self) -> str:
        busy = (
            self.collect_draft
            or self.actor.writer.drafting
            or self.actor.page.drafting
            or self.actor.field.drafting
            or self.actor.addon_wait
            or self.actor.session
        )
        if self.actor.paused:
            return "paused"
        return "free" if busy else ("page" if self.actor.site_mode else "commands")

    def _hands_free_hint(self, line: str) -> None:
        """Tier-3 words heard without her name while one waits (handsfree.HINT): say how to give them. It grants
        nothing and runs nothing; Stop still cuts it short."""
        if self._worker_alive or self._closed:
            return
        self._speak(line, self.cancel)
        self._idle_show(*self._resting())

    def _hands_free_act(self, text: str) -> None:
        """What a release of the button does, for words heard without it."""
        with self._worker_lock:
            if self._worker_alive or self._closed:
                return
            self._worker_alive = True
        token = CancelToken()
        self.cancel = token
        self.actor.use_cancel(token)
        said = ""
        failed = False
        before = self.actor.runtime.audit.mark()
        try:
            print(f"heard: {text}", flush=True)
            self._set_heard(text)
            self._idle_show("Working", working_line(self.hands_free, f"Heard: {text}"))
            said = self.actor.accept(text)
            print(f"reply: {said}", flush=True)
            self._idle_board()
            if said and token.cancelled:
                self._confirm(said)
            elif said:
                self._speak(said, token)
        except Exception as exc:
            print(str(exc), file=sys.stderr)
            said, failed = DID_NOT_FINISH, True
            self._say_failure(token)
        finally:
            self._worker_alive = False
        lamp = "Failed" if failed else outcome_lamp(self.actor.runtime.audit.since(before), said)
        state, detail = self._resting()
        if lamp and state == "Hands-free":
            # Done, Failed, Stopped… for a few seconds; the line still says the microphone is on.
            self._idle_show(lamp, f"{_clip(said, 160)} {detail}".strip())
            threading.Timer(OUTCOME_SECONDS, self._back_to_rest).start()
        else:
            self._idle_show(state, detail)

    def _say_failure(self, token: CancelToken) -> None:
        """Say DID_NOT_FINISH after a command raised: the person hears that it failed, not silence. A voice that fails
        too is only written to the log."""
        try:
            self._speak(DID_NOT_FINISH, token)
        except Exception as exc:
            print(str(exc), file=sys.stderr)

    def _back_to_rest(self) -> None:
        if not self._worker_alive and not self._closed:
            self._idle_show(*self._resting())

    def _watch_screen(self) -> None:
        """The Screen line: what is in front, every few seconds. Titles only; nothing is stored."""
        from gi.repository import GLib

        while not self._closed:
            try:
                line = self.context_line(self.actor.desktop)
            except Exception:
                line = "Screen: unknown."
            GLib.idle_add(self._show_screen, _clip(line, 120))
            time.sleep(SCREEN_SECONDS)

    def _show_screen(self, line: str) -> bool:
        self.screen_line.set_text(line)
        self.orb_model.context(line)
        self.orb.refresh()
        return False

    def _idle_plan(self, text: str) -> None:
        self._idle_show("Working", working_line(self.hands_free, text))
        self._idle_board()

    def _idle_board(self) -> None:
        from gi.repository import GLib

        GLib.idle_add(self._apply_board)

    def _apply_board(self) -> bool:
        # A spoken pause or resume changes the button too.
        self.pause.set_label(("Wake" if self.actor.asleep is True else "Resume") if self.actor.paused else "Pause")
        plan, approval, last = self.actor.board_lines()
        shown = plan if plan.lower().startswith("plan:") else f"Plan: {plan}"
        self.plan_line.set_text(_clip(shown))
        self.approval_line.set_text(f"Approval: {_clip(approval)}")
        self.last_line.set_text(f"Last: {_clip(last)}")
        session = self.actor.autopilot.last
        working = session is not None and session.state in {"running", "waiting", "paused", "recovering"}
        self.task_line.set_text(self.actor.autopilot.board()[:900] if working else "")
        self.task_line.set_visible(working)
        if working and session is not None and session.plan is not None:
            phrases = [step.phrase or step.text for step in session.plan.steps]
            self.orb_model.progress(step_line(session.position, phrases))
        self.orb_model.approval(approval)
        self.model_line.set_text(_clip(last_use_line(), 240) or "Model: none used yet.")
        hint = "Speak freely. Review your draft, then choose Insert into Mousepad." if self.collect_draft else self.actor.next_step()
        self.next_line.set_text(_clip(hint, 180))
        from voice_os.speech import voice_label

        who = voice_label().split(" ", 1)[0]
        self.voice_name.set_markup(f'<span foreground="#ff5500" weight="bold">{who}</span>')
        if last and last != "nothing yet" and last != self._shown_last:
            self._append_turn(NAME, last)
            self._shown_last = last
        self.orb.refresh()
        return False

    def _set_heard(self, heard: str) -> None:
        shown = heard.strip() or "nothing"
        from gi.repository import GLib

        GLib.idle_add(self._show_heard, shown)

    def _show_heard(self, shown: str) -> bool:
        self.heard_line.set_text(f"Heard: {shown}")
        if shown and shown != "nothing":
            self._append_turn("You", shown)
            if not shown.endswith(NOT_FOR_ME):
                self.orb_model.heard(shown)
                self.orb.refresh()
        return False

    def _orb_reply(self, text: str) -> bool:
        self.orb_model.reply(text)
        self.orb.refresh()
        return False

    def _append_turn(self, who: str, text: str) -> None:
        clean = _clip(text, 500)
        if not clean:
            return
        if who == NAME:
            self._orb_reply(text)
        buf = self.transcript.get_buffer()
        end = buf.get_end_iter()
        if buf.get_char_count():
            buf.insert(end, "\n\n")
            end = buf.get_end_iter()
        buf.insert(end, f"{who}\n{clean}")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        self.transcript.scroll_mark_onscreen(mark)

    def _hint(self) -> str:
        prefix = "Read only. " if self.actor.runtime.read_only else ""
        if self.device is None:
            mic = "No microphone is available. "
        else:
            mic = f"Microphone: {self.device[1]}. "
        return self.memory_note + prefix + mic + "Hold the button or Space to talk. The microphone is off."

    def _show(self, state: str, detail: str) -> None:
        color = _COLORS.get(state, "#9aa0a6")
        self.lamp.set_markup(f'<span size="xx-large" foreground="{color}">●</span>')
        self.state.set_text(state)
        self.detail.set_text(detail)
        self.orb_model.show(state, detail)
        self.orb.refresh()

    def _idle_show(self, state: str, detail: str) -> None:
        from gi.repository import GLib

        GLib.idle_add(self._show, state, detail)

    def _schedule_turn(self) -> None:
        """One check of the schedules (Actor.tick_schedules). When something is due it runs on this thread only if no
        command of this window runs and nothing is being recorded or said, and while it runs it counts as the
        window's command, so the button and hands-free wait for it; Stop and Quit end it, and what else was due then,
        through the token it holds, which is the window's."""
        claimed: list[bool] = []

        def claim() -> bool:
            with self._worker_lock:
                if self._closed or self._worker_alive or self.holding or self.speaking:
                    return False
                self._worker_alive = True
            claimed.append(True)
            self.cancel = CancelToken()
            self.actor.use_cancel(self.cancel)
            return True

        try:
            self.actor.tick_schedules(ready=claim, closing=self._schedule_stop.is_set)
        finally:
            if claimed:
                self._worker_alive = False
                self._idle_board()

    def _on_destroy(self, *_args: Any) -> None:
        self._closed = True
        self._schedule_stop.set()
        self.holding = False
        self.cancel.cancel()
        # And the token the actor holds now, should a run have taken one of its own.
        self.actor.cancel.cancel()
        try:
            # Coding-agent jobs run in their own session: they end now, or they would outlive Voice OS unwatched.
            self.actor.quit()
        except Exception as exc:
            print(f"quit: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        # The helpers just signalled end before the process does: the SIGKILL timer of one that ignores SIGTERM is a
        # daemon and would die with it (C2). At most cancel.QUIT_BOUND; nothing when they ended at once.
        end_signalled()
        self._gtk.main_quit()


