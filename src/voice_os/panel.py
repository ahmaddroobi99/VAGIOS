"""Visible push-to-talk window. The microphone is on only while the button is held."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time

from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.desktop import Desktop
from voice_os.listen import pick_device, record_held
from voice_os.paths import AUDIT, COMMAND_MODEL, STATE
from voice_os.ptt import Actor
from voice_os.sites import guide_markup

_COLORS = {
    "Idle": "#9aa0a6",
    "Listening": "#d93025",
    "Working": "#e37400",
    "Speaking": "#1a73e8",
    "Paused": "#e37400",
}


def _style(gdk, gtk) -> None:
    provider = gtk.CssProvider()
    provider.load_from_data(
        b"""
        window { background: #202124; }
        label { color: #e8eaed; }
        frame { color: #9aa0a6; }
        label.guide { color: #bdc1c6; }
        label.next { color: #8ab4f8; }
        button.talk {
            background: #8ab4f8;
            color: #202124;
            font-weight: bold;
            padding: 8px;
        }
        button.talk:active { background: #d93025; color: #ffffff; }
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


def run_panel(read_only: bool = False) -> int:
    if not os.environ.get("DISPLAY"):
        print("The status window needs a graphical session.", file=sys.stderr)
        return 1
    try:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except Exception as exc:
        print(f"The status window needs GTK 3, which did not load: {exc}", file=sys.stderr)
        return 1
    panel = Panel(read_only=read_only)
    panel.run()
    return 0


class Panel:
    def __init__(self, read_only: bool = False) -> None:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk

        self._gtk = Gtk
        self._gdk = Gdk
        from voice_os.installcap import browser_capabilities, browser_planner

        self.cancel = CancelToken()
        planner = browser_planner()
        self.actor = Actor(
            Desktop(),
            self.cancel,
            audit=AuditLog(AUDIT),
            read_only=read_only,
            capabilities=browser_capabilities(),
            planner=planner,
            drafts=STATE / "form-drafts.jsonl",
            profile=STATE / "profile.json",
        )
        self.actor.runtime.addon_stash = planner.stash
        self.actor.runtime.speaker = lambda text: print(text, flush=True) if text else None
        self.actor.runtime.on_plan = lambda text: self._idle_plan(text)
        self.transcriber = None
        self.model_error = ""
        self.device: tuple[str, str] | None = None
        self.holding = False
        self._space_down = False
        self._worker_alive = False
        self._closed = False

        self.window = Gtk.Window(title="Voice OS")
        self.window.set_default_size(460, 640)
        self.window.set_keep_above(True)
        self.window.move(48, 48)
        _style(Gdk, Gtk)
        self.window.connect("destroy", self._on_destroy)
        self.window.connect("key-press-event", self._key_press)
        self.window.connect("key-release-event", self._key_release)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        self.lamp = Gtk.Label()
        self.lamp.set_xalign(0)
        self.state = Gtk.Label()
        self.state.set_xalign(0)
        self.detail = Gtk.Label()
        self.detail.set_xalign(0)
        self.detail.set_line_wrap(True)
        self.detail.set_max_width_chars(42)
        self.heard_line = Gtk.Label(label="Heard: nothing yet.")
        self.heard_line.set_xalign(0)
        self.heard_line.set_line_wrap(True)
        self.heard_line.set_max_width_chars(48)
        self.plan_line = Gtk.Label(label="Plan: none")
        self.plan_line.set_xalign(0)
        self.plan_line.set_line_wrap(True)
        self.plan_line.set_max_width_chars(48)
        self.approval_line = Gtk.Label(label="Approval: none")
        self.approval_line.set_xalign(0)
        self.approval_line.set_line_wrap(True)
        self.approval_line.set_max_width_chars(48)
        self.last_line = Gtk.Label(label="Last: nothing yet.")
        self.last_line.set_xalign(0)
        self.last_line.set_line_wrap(True)
        self.last_line.set_max_width_chars(48)
        self.next_line = Gtk.Label(label="Next: Hold the button and say a phrase from the list.")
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
        scroll.set_min_content_height(180)
        scroll.add(self.guide)
        frame = Gtk.Frame(label="You can say")
        frame.add(scroll)
        self.talk = Gtk.Button(label="Hold to talk")
        self.talk.get_style_context().add_class("talk")
        self.talk.set_size_request(-1, 46)
        self.talk.connect("pressed", lambda *_: self._begin())
        self.talk.connect("released", lambda *_: self._end())
        self.talk.connect("key-press-event", self._key_press)
        self.talk.connect("key-release-event", self._key_release)
        row = Gtk.Box(spacing=8)
        self.stop = Gtk.Button(label="Stop")
        self.stop.connect("clicked", lambda *_: self.stop_now())
        self.pause = Gtk.Button(label="Pause")
        self.pause.connect("clicked", lambda *_: self.toggle_pause())
        for button in (self.stop, self.pause):
            button.connect("key-press-event", self._key_press)
            button.connect("key-release-event", self._key_release)
        row.pack_start(self.stop, True, True, 0)
        row.pack_start(self.pause, True, True, 0)
        for child in (
            self.lamp,
            self.state,
            self.heard_line,
            self.next_line,
            self.last_line,
            self.plan_line,
            self.approval_line,
            frame,
            self.detail,
            self.talk,
            row,
        ):
            box.pack_start(child, False, False, 0)
        self.window.add(box)
        self._show("Idle", "Loading the speech model. The microphone is off.")

    def run(self) -> None:
        threading.Thread(target=self._load_model, daemon=True).start()
        self.window.show_all()
        self._gtk.main()

    def stop_now(self) -> None:
        self.holding = False
        self._space_down = False
        self.cancel.cancel()
        self.actor.phase = "idle"
        self._show("Idle", "Stopped. The microphone is off.")
        self._apply_board()

    def toggle_pause(self) -> None:
        if self.actor.paused:
            self.actor.paused = False
            self.actor.phase = "idle"
            self.pause.set_label("Pause")
            self._show("Idle", "Listening resumed. The microphone is off.")
            self._apply_board()
            return
        self.holding = False
        self.actor.paused = True
        self.actor.phase = "paused"
        self.pause.set_label("Resume")
        self._show("Paused", "Paused. The microphone is off.")
        self._apply_board()

    def _begin(self) -> None:
        if self._closed or self._worker_alive:
            return
        self._worker_alive = True
        self.holding = True
        self.cancel = CancelToken()
        self.actor.use_cancel(self.cancel)
        self.actor.phase = "listening"
        self._show("Listening", "Recording. Release to send. The microphone is on.")
        token = self.cancel
        threading.Thread(target=self._worker, args=(token,), daemon=True).start()

    def _end(self) -> None:
        self.holding = False

    def _key_press(self, _widget, event) -> bool:
        if event.keyval != self._gdk.KEY_space:
            return False
        if self._space_down:
            return True
        self._space_down = True
        self._begin()
        return True

    def _key_release(self, _widget, event) -> bool:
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
            said = "That did not finish."
        finally:
            self.holding = False
            self._worker_alive = False
        if self._closed:
            return
        if token.cancelled:
            self._idle_show("Idle", "Stopped. The microphone is off.")
        elif self.actor.paused:
            self._idle_show("Paused", "Paused. The microphone is off.")
        elif said:
            self._idle_show("Idle", f"{said} The microphone is off.")
        else:
            self._idle_show("Idle", self._hint())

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
        audio = record_held(
            self.device[0],
            lambda: self.holding and not token.cancelled,
            token,
        )
        if token.cancelled:
            return "Stopped."
        if audio is None:
            return self.actor.accept("", microphone_open=False)
        self._idle_show("Working", "Transcribing. The microphone is off.")
        grammar = None
        if audio and not self.actor.writer.drafting and not self.actor.page.drafting:
            from voice_os.parse import command_grammar

            grammar = command_grammar()
        heard = self.transcriber.transcribe(audio, grammar=grammar) if audio else ""
        if audio and grammar:
            from voice_os.sites import bare_web_search, salvage_search

            if bare_web_search(heard):
                free = self.transcriber.transcribe(audio)
                print(f"heard free: {free}", flush=True)
                heard = salvage_search(heard, free)
        print(f"heard: {heard}", flush=True)
        self._set_heard(heard)
        if token.cancelled:
            return "Stopped."
        said = self.actor.accept(heard)
        print(f"reply: {said}", flush=True)
        self._idle_board()
        return said

    def _speak(self, text: str, token: CancelToken) -> None:
        self.actor.phase = "speaking"
        self._idle_show("Speaking", text)
        print(text, flush=True)
        if token.cancelled or not text or not shutil.which("espeak"):
            return
        process = subprocess.Popen(
            ["espeak", "-s", "155", text],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        token.track(process)
        while process.poll() is None:
            if token.cancelled:
                break
            time.sleep(0.05)
        token.untrack(process)

    def _confirm(self, text: str) -> None:
        self._idle_show("Idle", text)
        print(text, flush=True)
        if text and shutil.which("espeak"):
            subprocess.run(
                ["espeak", "-s", "155", text],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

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
            self.model_error = "The speech model did not load."
            print(str(exc), file=sys.stderr)
            self._idle_show("Idle", self.model_error + " The microphone is off.")
            return
        self.device = pick_device()
        if self.device is not None:
            print(f"microphone: {self.device[1]} ({self.device[0]})", flush=True)
        self._idle_show("Idle", self._hint())

    def _idle_plan(self, text: str) -> None:
        self._idle_show("Working", text)
        self._idle_board()

    def _idle_board(self) -> None:
        from gi.repository import GLib

        GLib.idle_add(self._apply_board)

    def _apply_board(self) -> bool:
        plan, approval, last = self.actor.board_lines()
        shown = plan if plan.lower().startswith("plan:") else f"Plan: {plan}"
        self.plan_line.set_text(_clip(shown))
        self.approval_line.set_text(f"Approval: {_clip(approval)}")
        self.last_line.set_text(f"Last: {_clip(last)}")
        self.next_line.set_text(f"Next: {_clip(self.actor.next_step(), 180)}")
        return False

    def _set_heard(self, heard: str) -> None:
        shown = heard.strip() or "nothing"
        from gi.repository import GLib

        GLib.idle_add(self.heard_line.set_text, f"Heard: {shown}")

    def _hint(self) -> str:
        prefix = "Read only. " if self.actor.runtime.read_only else ""
        if self.device is None:
            mic = "No microphone is available. "
        else:
            mic = f"Microphone: {self.device[1]}. "
        return prefix + mic + "Hold the button or Space to talk. The microphone is off."

    def _show(self, state: str, detail: str) -> None:
        color = _COLORS.get(state, "#9aa0a6")
        self.lamp.set_markup(f'<span size="xx-large" foreground="{color}">●</span>')
        self.state.set_text(state)
        self.detail.set_text(detail)

    def _idle_show(self, state: str, detail: str) -> None:
        from gi.repository import GLib

        GLib.idle_add(self._show, state, detail)

    def _on_destroy(self, *_args) -> None:
        self._closed = True
        self.holding = False
        self.cancel.cancel()
        self._gtk.main_quit()


