"""Voice OS command line."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from voice_os.llm import agent_chain, files_model
from voice_os.audit import AuditLog
from voice_os.autopilot import Autopilot
from voice_os.console import cli as console_cli
from voice_os.engine import Engine
from voice_os.listen import NO_SPEAKER, capture_devices, playback_devices, run_voice
from voice_os.paths import AUDIT, COMMAND_MODEL, MODEL, SESSION
from voice_os.speech import speak, voice_label
from voice_os.stt import Transcriber, ensure_model
from voice_os.sysinfo import desktop_session_line, host_lines, inspect_host
from voice_os.theater import cli as theater_cli

# "continue the plan" on the command line while the window keeps a plan.
WINDOW_PLAN = ("The unfinished plan belongs to the Voice OS window. Say continue the plan there; the command line "
               "does not run or change it.")
# install or "autostart on" in a tree whose launcher cannot start (no .venv/bin/python).
NOT_INSTALLED = "Nothing was added to the menu or to start at login. Run this again after that."
# `voice-os stop` waits this long for the running window to take its request (it looks every 0.7 s).
STOP_WAIT = 2.0
NOT_RUNNING = "Voice OS is not running, so nothing was stopped."
# `voice-os quit` (2026-12-19).
QUIT_WAIT = 20.0
NOT_RUNNING_QUIT = "Voice OS is not running, so nothing was quit."
QUIT_UNTAKEN = "Voice OS did not take the quit request; quit it with Quit Layla in its window."
QUIT_SLOW = "Voice OS took the quit request but was still closing {seconds:g} seconds later."
# What `voice-os stop` says when the window took its request (C3 of review r1, the coordinator's answer 1): "Stopped."
# only once the window answered that its Stop was done (voice_os.panel.answer_stop); else what it answered, exit 1.
STOP_WAITING = "A stop request is already waiting (state/stop.request), so this one was not written."
STOP_FAILED = "Voice OS took the stop request, but its Stop failed: {error}"
STOP_NOT_DONE = "Voice OS took the stop request, but {what} had not ended {seconds:g} seconds later."
STOP_UNANSWERED = "Voice OS took the stop request but did not say whether it stopped."
# How much longer than the window's own wait for a command to end (panel.STOP_LATE_SECONDS) the answer is waited for.
STOP_ANSWER_MARGIN = 2.0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice-os", description="Voice in. Actions out.")
    parser.add_argument("--dry-run", action="store_true", help="Plan the action and do not touch the desktop.")
    parser.add_argument("--read-only", action="store_true", help="Allow reads of the window and approved files.")
    parser.add_argument("--profile", help="Throwaway Firefox profile: a folder named state/firefox-<name> in this project. Any other folder is refused.")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("panel", help="Show the orb and listen hands-free, unless you turned listening off. "
                                 "This is the default.")
    sub.add_parser("listen", help="Open-microphone mode from the prototype. Say computer, then the request.")
    sub.add_parser("check", help="Check the microphone, speech model, and desktop tools.")
    sub.add_parser("memory", help="Summarize the memory log and show memory free now.")
    sub.add_parser("hear", help="Record about 4 seconds after Enter and show what Voice OS hears. Nothing is saved.")
    install = sub.add_parser("install", help="Add Voice OS to the applications menu.")
    install.add_argument("--autostart", action="store_true", help="Also start Voice OS when you log in.")
    sub.add_parser("uninstall", help="Remove the menu entry and the start-at-login entry.")
    login = sub.add_parser("autostart", help="Start Voice OS when you log in, or stop doing so.")
    login.add_argument("choice", choices=("on", "off", "status"))
    pairing = sub.add_parser("bridge", help="The Voice OS Bridge add-on for Firefox pages: on, off, status, pair.")
    pairing.add_argument("choice", choices=("on", "off", "status", "pair"))
    console_cli.add_arguments(sub.add_parser(
        "console", help="Open the local dashboard and live action log in the browser. It only reads."))

    studio = sub.add_parser("studio", help="System design of a project per version: snapshots and an HTML report.")
    studio.add_argument("path")
    studio.add_argument("--history", type=int, default=8, help="How many versions (commits) to analyse.")
    studio.add_argument("--out", help="Folder for report.html (default: the project's snapshot folder).")
    theater_cli.configure(sub.add_parser("theater", help=theater_cli.HELP, description=theater_cli.HELP))

    run = sub.add_parser("run", help="Run one phrase as if it had been spoken.")
    # SUPPRESS: a subcommand's own default would overwrite the flag given before "run", so
    # "voice-os --dry-run run …" acted on the real desktop until 2026-11-01.
    run.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS,
                     help="Plan the action and do not touch the desktop.")
    run.add_argument("--read-only", action="store_true", default=argparse.SUPPRESS,
                     help="Allow reads of the window and approved files.")
    run.add_argument("--profile", default=argparse.SUPPRESS, help="Throwaway Firefox profile: a folder named state/firefox-<name> in this project. Any other folder is refused.")
    run.add_argument("phrase", nargs="+")
    sub.add_parser("stop", help="Stop what Voice OS is doing, as its Stop button does. It starts nothing. "
                                "Exit code 1 when no Voice OS is running.")
    sub.add_parser("quit", help="Quit the running Voice OS, as its Quit Layla button does. Exit code 1 when none "
                                "is running or it did not close.")

    args = parser.parse_args(argv)
    command = args.command or "panel"
    try:
        if command == "check":
            return _check()
        if command == "memory":
            return _memory()
        if command == "hear":
            return _hear()
        if command in {"install", "uninstall", "autostart"}:
            return _lifecycle(command, args)
        if command == "bridge":
            return _bridge(args.choice)
        if command == "studio":
            from voice_os.studio.cli import run as run_studio

            return run_studio(args.path, history=args.history, out=args.out)
        if command == "theater":
            return theater_cli.run(args)
        if command == "console":
            return console_cli.run(args)
        if command == "stop":
            return _stop()
        if command == "quit":
            return _quit()
        if command == "run":
            return _run(
                " ".join(args.phrase),
                dry_run=args.dry_run,
                read_only=args.read_only,
                profile=args.profile,
            )
        if command == "listen":
            if args.dry_run:
                print(
                    'Listening has nothing to dry-run. Use: ./voice-os run --dry-run "open mousepad"',
                    file=sys.stderr,
                )
                return 2
            return _listen(profile=args.profile, read_only=args.read_only)
        if args.dry_run:
            print(
                'The status window has nothing to dry-run. Use: ./voice-os run --dry-run "open mousepad"',
                file=sys.stderr,
            )
            return 2
        return _panel(read_only=args.read_only)
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
        return 0
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _hear() -> int:
    """A microphone check you start yourself. It loads its own copy of the small model."""
    import time

    from voice_os.cancel import CancelToken
    from voice_os.listen import hearing_report, pick_device, record_held
    from voice_os.paths import COMMAND_MODEL
    from voice_os.stt import Transcriber

    chosen = pick_device()
    if chosen is None:
        print("No microphone opened. Check that a capture device is connected.")
        return 1
    device, label = chosen
    print(f"Microphone: {label} ({device}). Loading the speech model...")
    transcriber = Transcriber(COMMAND_MODEL)
    input("Press Enter, then say a command such as “open firefox” within 4 seconds. ")
    end = time.monotonic() + 4.0
    audio = record_held(device, lambda: time.monotonic() < end, CancelToken(), max_seconds=4.5)
    if audio is None:
        print("The microphone did not open.")
        return 1
    for line in hearing_report(audio, transcriber):
        print(line)
    return 0


def _memory() -> int:
    import os

    from voice_os.memwatch import other_runtimes, sample, summary
    from voice_os.paths import STATE

    now = sample(os.getpid())
    print(summary(STATE / "logs" / "memory.log"))
    print(f"Now: {now.available_kib // 1024} MiB available, {now.swap_free_kib // 1024} MiB swap free.")
    others = other_runtimes(os.getpid())
    voice = [item for item in others if item[1] == "Voice OS"]
    if len(voice) > 1:
        print(f"{len(voice)} Voice OS processes are running; one window is expected.")
    for pid, name, rss in others:
        if name == "Voice OS":
            print(f"Voice OS is running: pid {pid}, {rss // 1024} MiB.")
        else:
            print(f"Also running: {name}, pid {pid}, {rss // 1024} MiB. Voice OS does not stop it.")
    return 0


def _lifecycle(command: str, args: argparse.Namespace) -> int:
    """Menu and login entries. They point at this checkout's ./voice-os."""
    from voice_os.lifecycle import NOT_OURS, autostart_enabled, autostart_path, set_autostart, set_launcher
    from voice_os.paths import ROOT

    launcher = ROOT / "voice-os"
    if command == "autostart" and args.choice == "status":
        state = "on" if autostart_enabled() else "off"
        print(f"Start at login is {state}. Entry: {autostart_path()}")
        return 0
    # The launcher runs ROOT/.venv/bin/python and stops at once without it: no entry for one that cannot start (D1).
    python = ROOT / ".venv" / "bin" / "python"
    adding = command == "install" or (command == "autostart" and args.choice == "on")
    if adding and not (python.is_file() and os.access(python, os.X_OK)):
        print(f"Missing {ROOT}/.venv. Create it with: python3 -m venv --system-site-packages .venv && "
              ".venv/bin/pip install -r requirements.txt")
        print(NOT_INSTALLED)
        return 1
    if command == "autostart":
        lines = [set_autostart(args.choice == "on", launcher)]
    elif command == "install":
        lines = [set_launcher(True, launcher)]
        if args.autostart:
            lines.append(set_autostart(True, launcher))
    else:
        lines = [set_autostart(False, launcher), set_launcher(False, launcher)]
    for line in lines:
        print(line)
    refused = NOT_OURS.split("{path}", 1)[1]
    return 1 if any(line.endswith(refused) for line in lines) else 0


def _bridge(choice: str) -> int:
    """Turn the loopback bridge on or off (next start), or print the pairing line for the add-on's options page."""
    from voice_os.bridge import PORT, TOKEN_FILE, ensure_token, wanted
    from voice_os.lifecycle import load_settings, save_settings
    from voice_os.paths import STATE

    path = STATE / "settings.json"
    settings = load_settings(path)
    if choice in {"on", "off"}:
        settings["browser_bridge"] = choice == "on"
        save_settings(path, settings)
        print(f"The browser bridge is {choice} from the next start of Voice OS.")
        return 0
    if choice == "status":
        paired = "a pairing token exists" if TOKEN_FILE.exists() else "not paired yet"
        print(f"The browser bridge is {'on' if wanted(settings) else 'off'} (127.0.0.1:{PORT}); {paired}.")
        return 0
    print("Paste this line into the Voice OS Bridge add-on's options page. Keep it private:")
    print(f"{PORT} {ensure_token()}")
    return 0


def _quit(wait: float = QUIT_WAIT) -> int:
    """Quit the running window from outside it (2026-12-19), as its Quit Layla button does: a request file it takes
    within 0.7 s (as `voice-os stop`), then the single-instance lock it holds is free once it has closed. Only that
    window is asked; no process is signalled. With no state folder no Voice OS runs from this tree, and none is made."""
    import time

    from voice_os import panel
    from voice_os.lifecycle import SingleInstance, ask_running_window

    request = panel.QUIT_REQUEST
    lock = SingleInstance(request.with_name("panel.lock"))  # in state/, as the window's own (panel.main)
    if not request.parent.is_dir() or lock.acquire():
        lock.release()
        print(NOT_RUNNING_QUIT, file=sys.stderr)
        return 1
    if not ask_running_window(request, wait=STOP_WAIT):
        print(QUIT_UNTAKEN, file=sys.stderr)
        return 1
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if lock.acquire():
            lock.release()
            print("Voice OS has quit.")
            return 0
        time.sleep(0.2)
    print(QUIT_SLOW.format(seconds=wait), file=sys.stderr)
    return 1


def _stop() -> int:
    """Stop from outside the window (detailed-b SEC-007), for a desktop keyboard shortcut: a private request file the
    running window takes within 0.7 s and answers with its own Stop (voice_os.panel.Panel.stop_now). It can only stop:
    it takes no phrase, starts nothing and needs no focus. The request is a new file of this command's own, made 600
    without following a link (O_EXCL, O_NOFOLLOW): a file already there is left as it is. With no state folder no
    Voice OS runs from this tree (its lock is there), and none is made. "Stopped." and exit 0 only when the window
    answered that the Stop was done; its failure, a command that had not ended, or no answer: said, exit 1."""
    import secrets
    import time

    from voice_os import panel

    request = panel.STOP_REQUEST
    if not request.parent.is_dir():
        print(NOT_RUNNING, file=sys.stderr)
        return 1
    token = secrets.token_hex(8)
    try:
        fd = os.open(request, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    except FileExistsError:
        print(STOP_WAITING, file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"The stop request could not be written: {exc}", file=sys.stderr)
        return 1
    try:
        os.write(fd, f"{token}\n".encode("ascii"))
    finally:
        os.close(fd)
    end = time.monotonic() + STOP_WAIT
    while request.exists() and time.monotonic() < end:
        time.sleep(0.05)
    if request.exists():
        try:
            request.unlink()  # this command's own request, which no window took
        except FileNotFoundError:
            pass  # taken just now
        else:
            print(NOT_RUNNING, file=sys.stderr)
            return 1
    answer = panel.stop_answer(token, wait=panel.STOP_LATE_SECONDS + STOP_ANSWER_MARGIN)
    if answer == "stopped":
        print("Stopped.")
        return 0
    kind, _, detail = (answer or "").partition(" ")
    if kind == "failed":
        print(STOP_FAILED.format(error=detail), file=sys.stderr)
    elif kind == "not-stopped":
        print(STOP_NOT_DONE.format(what=detail, seconds=panel.STOP_LATE_SECONDS), file=sys.stderr)
    else:
        print(STOP_UNANSWERED, file=sys.stderr)
    return 1


def _panel(read_only: bool = False) -> int:
    from voice_os.panel import run_panel

    return run_panel(read_only=read_only)


def _listen(profile: str | None, read_only: bool = False) -> int:
    from voice_os.audit import redact
    from voice_os.authgate import EFFECTS_FILE, EffectLog
    from voice_os.lifecycle import SingleInstance
    from voice_os.paths import STATE

    # The window's own lock (voice_os.panel.run_panel): one recorder on the microphone, one actor on the desktop (C5).
    lock = SingleInstance(STATE / "panel.lock")
    if not lock.acquire():
        print("Voice OS is already running. Quit it first, then run ./voice-os listen again.", file=sys.stderr)
        return 1
    try:
        ensure_model()
        # Every effect of the listen path is recorded in state/effects.jsonl first (C2-2).
        # Its questions wait in one broker whose trail is state/approvals.jsonl, as the window's (RFC-01 Q2, BC-5).
        engine = Engine(_speak, profile=profile, read_only=read_only,
                        effects=EffectLog(STATE / EFFECTS_FILE, redact=redact), approvals_log=STATE / "approvals.jsonl")
        run_voice(engine, Transcriber(), _speak)
    finally:
        lock.release()
    return 0


class CommandLinePilot(Autopilot):
    """The command line's autopilot: its plans live in this process only.

    state/autopilot.json is the window's. Only the window keeps tasks on disk, where a restored plan's last round is
    looked up, and it may still hold that plan paused in memory: a second process that took the file would run the
    plan's steps again, tiers 0 and 1 unasked, and rewrite or remove the file under the window. So this keeps no
    plan file (``store`` stays None), and "continue the plan" with no plan of its own says whose plan it is.
    """

    def __init__(self, pilot: Autopilot, window_plan: Path) -> None:
        super().__init__(pilot.model, pilot.hooks)
        self.window_plan = window_plan

    def continue_plan(self) -> str:
        if self.paused is None and self.held is None:
            reader = Autopilot(None, self.hooks)
            reader.store = self.window_plan
            # Only read: kept() never writes or removes the file.
            if reader.kept() is not None:
                return WINDOW_PLAN
        return super().continue_plan()


def effect_log(desktop: Any) -> Any:
    """The effect log of an actor on ``desktop``: state/effects.jsonl, the file the window shares, whenever it acts on
    the real desktop (none given, or the real ``Desktop`` itself; the C2 review's L5, the auth review's Info 2), else a
    memory log (a test's or a script's stand-in desk)."""
    from voice_os.audit import redact
    from voice_os.authgate import EFFECTS_FILE, EffectLog
    from voice_os.desktop import Desktop
    from voice_os.paths import STATE

    on_desktop = desktop is None or type(desktop) is Desktop
    return EffectLog(STATE / EFFECTS_FILE, redact=redact) if on_desktop else EffectLog.memory(redact=redact)


def build_actor(
    *,
    dry_run: bool = False,
    read_only: bool = False,
    profile: str | None = None,
    desktop: Any = None,
    audit: Any = None,
    spawn: Any = None,
) -> Any:
    """The actor the window uses, on the real desktop unless ``desktop`` is given, for typed phrases and scripts."""
    from voice_os.a11y import focused_in
    from voice_os.cancel import CancelToken
    from voice_os.desktop import Desktop
    from voice_os.assistant import Assistant
    from voice_os.installcap import browser_capabilities, browser_planner
    from voice_os.media import Media, Volume
    from voice_os.paths import STATE
    from voice_os.ptt import Actor
    from voice_os.screen import Screen
    from voice_os.sysinfo import SystemInfo

    # What the effect guard may do here is the person's setting (config/agent.txt effect_guard; "off" by default).
    from voice_os import authgate
    from voice_os.report import guard_setting

    authgate.limit(guard_setting())
    # Called only after the actor below exists.
    planner = browser_planner(profile, here=lambda: actor.runtime.project_here())
    real = desktop is None
    brain = agent_chain() if real else None
    screen_desktop = desktop if desktop is not None else Desktop()
    actor = Actor(
        screen_desktop,
        CancelToken(),
        dry_run=dry_run,
        read_only=read_only,
        spawn=spawn,
        # Marked, so "what was i doing" leaves out what other programs ran this way.
        audit=audit if audit is not None else AuditLog(AUDIT, source="command line"),
        capabilities=browser_capabilities(),
        planner=planner,
        drafts=STATE / "form-drafts.jsonl",
        profile=STATE / "profile.json",
        # A test that passes its own desktop never reaches the real players or volume.
        media=Media() if real else None,
        volume=Volume() if real else None,
        screen=Screen(screen_desktop) if real else None,
        system=SystemInfo() if real else None,
        # As the window: what has the keyboard in VS Code or another program, for dictation into its text boxes.
        code_focus=focused_in if real else None,
        assistant=Assistant() if real else None,
        # One model chain (config/agent.txt); project files reach it only while cloud_files allows.
        local_model=files_model(brain) if brain is not None else None,
        agent_model=brain,
        # On the real desktop its effects are recorded in state/effects.jsonl first, the file the window shares (C2-2).
        effects=effect_log(desktop),
    )
    actor.runtime.addon_stash = planner.stash
    if real:
        from voice_os.webresults import fetch_text

        # Search results by rank from the searched site itself (voice_os.webresults); off with page_fetch no.
        actor.runtime.fetch = fetch_text
        # A plan started here lasts as long as this process; the window's plan file is the window's.
        actor.autopilot = CommandLinePilot(actor.autopilot, STATE / "autopilot.json")
    return actor


def answer_phrase(
    phrase: str,
    *,
    dry_run: bool = False,
    read_only: bool = False,
    profile: str | None = None,
    desktop: Any = None,
    audit: Any = None,
    spawn: Any = None,
) -> str:
    """One typed phrase through the same actor the window uses."""
    actor = build_actor(dry_run=dry_run, read_only=read_only, profile=profile, desktop=desktop, audit=audit, spawn=spawn)
    return str(actor.accept(phrase))


def _run(phrase: str, *, dry_run: bool, read_only: bool, profile: str | None) -> int:
    print(f"heard: {phrase}", flush=True)
    said = answer_phrase(phrase, dry_run=dry_run, read_only=read_only, profile=profile)
    _speak(said)
    lowered = said.lower()
    if lowered.startswith("could not") or "did not" in lowered:
        return 1
    return 0


def _check() -> int:
    import importlib.util

    def importable(package: str) -> bool:
        """Whether this interpreter can import ``package``, found without importing it."""
        try:
            return importlib.util.find_spec(package) is not None
        except (ImportError, ValueError):
            return False

    ok = True
    print(f"Session file: {SESSION}")
    if (COMMAND_MODEL / "conf").is_dir():
        print(f"Command model: {COMMAND_MODEL}")
    else:
        print(f"Command model: missing at {COMMAND_MODEL}")
        ok = False
    if (MODEL / "conf").is_dir():
        print(f"Speech model: {MODEL}")
    else:
        print("Speech model: missing. Download requires explicit approval.")
        ok = False
    for tool in ("arecord", "xdotool", "tesseract", "xclip", "espeak", "firefox", "import"):
        found = shutil.which(tool)
        print(f"{tool}: {found or 'MISSING'}")
        if not found:
            ok = False
    print(f"Voice: {voice_label()}")
    devices = capture_devices()
    if devices:
        for device_id, label in devices:
            print(f"Microphone: {label} ({device_id})")
    else:
        print("Microphone: none listed")
        ok = False
    # Replies still show in the window without a speaker, so none does not fail the check (base SPEC-4.3.1).
    speakers = playback_devices()
    for name in speakers:
        print(f"Speaker: {name}")
    if not speakers:
        print(f"Speaker: {NO_SPEAKER}")
    # A warning only: on Wayland the desktop tools cannot act, which the person needs to know (next-steps I-5).
    print(desktop_session_line(os.environ))
    # CPU, RAM, graphics and one tier (aios-spec CAP-0001); a CPU or memory that cannot be read assigns none.
    host = inspect_host()
    for line in host_lines(host):
        print(line)
    if host.tier is None:
        ok = False
    try:
        import pyatspi  # noqa: F401

        print("Accessibility: available")
    except Exception:
        print("Accessibility: not available, field resume will use the keyboard")
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401

        print("GTK: available")
    except Exception:
        print("GTK: MISSING")
        ok = False
    # Found by its import spec: nothing is imported and no model loaded. The window cannot hear without vosk (D2).
    if importable("vosk"):
        print("Speech recognizer (vosk): available")
    else:
        print("Speech recognizer (vosk): MISSING. Run: .venv/bin/pip install -r requirements.txt")
        ok = False
    # Only "ask claude" answers need it, so it never changes the exit code.
    if importable("anthropic"):
        print("Claude library (anthropic): available")
    else:
        print("Claude library (anthropic): MISSING; “ask claude” answers need it. Run: .venv/bin/pip install -r "
              "requirements.txt")
    _check_optional()
    return 0 if ok else 1


def _check_optional() -> None:
    """What some commands need beyond the basics. None of these changes the exit code."""
    from voice_os.assistant import Assistant
    from voice_os.files import load_library
    from voice_os.report import load_settings as agent_settings
    from voice_os.lifecycle import autostart_enabled, hands_free_wanted, load_settings
    from voice_os.paths import STATE

    roots = load_library().roots
    print("Approved projects: " + ("; ".join(f"{root.name} ({root.path})" for root in roots) or "none"))
    print(f"Model (config/agent.txt, config/cloud-models.txt): {agent_chain().status()}")
    print(f"Project files may go to a cloud model (cloud_files): {'yes' if agent_settings().cloud_files else 'no'}")
    from voice_os.report import guard_setting, settings_problem

    print(f"Sharing (config/agent.txt): {settings_problem() or 'as written'}")
    print(f"Effect guard (config/agent.txt): {guard_setting()}")  # SEC-3: what the guard may do, never unsaid
    claude = Assistant().ready()
    print(f"Claude (ask claude to ...): {claude or 'key set'}")
    hands_free = hands_free_wanted(load_settings(STATE / "settings.json"))
    print(f"Hands-free listening: {'on (simple commands need no name; others start with “Layla”)' if hands_free else 'off (hold the button to talk)'}")
    print(f"Start at login: {'on' if autostart_enabled() else 'off'}")


def _speak(text: str) -> None:
    if not text:
        return
    print(text, flush=True)
    speak(text)


if __name__ == "__main__":
    sys.exit(main())
