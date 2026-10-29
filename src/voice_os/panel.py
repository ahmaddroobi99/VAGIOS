"""Visible push-to-talk window. The microphone is on only while the button is held."""

from __future__ import annotations

import os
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
from voice_os.speech import speak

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
        window.voice-os { background-color: #111111; }
        window.voice-os label { color: #ffffff; }
        window.voice-os label.muted { color: #aaaaaa; }
        window.voice-os label.next { color: #ff5500; }
        window.voice-os label.guide { color: #cccccc; }
        window.voice-os textview, window.voice-os textview text {
            background-color: #1c1c1c;
            color: #ffffff;
        }
        window.voice-os button.talk {
            background: #ff5500;
            color: #ffffff;
            font-weight: bold;
            border-radius: 18px;
            padding: 12px;
        }
        window.voice-os button.talk label { color: #ffffff; }
        window.voice-os button.talk:active { background: #e5484d; color: #ffffff; }
        window.voice-os button.talk:active label { color: #ffffff; }
        window.voice-os button.quiet {
            background: #222222;
            color: #ffffff;
            border-radius: 10px;
        }
        window.voice-os button.quiet label { color: #ffffff; }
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
        self.window.set_default_size(440, 740)
        self.window.set_keep_above(True)
        self.window.move(48, 48)
        self.window.get_style_context().add_class("voice-os")
        self._shown_last = ""
        _style(Gdk, Gtk)
        self.window.connect("destroy", self._on_destroy)
        self.window.connect("key-press-event", self._key_press)
        self.window.connect("key-release-event", self._key_release)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(16)
        box.set_margin_end(16)
        self.lamp = Gtk.Label()
        self.lamp.set_xalign(0)
        self.wordmark = Gtk.Label()
        self.wordmark.set_xalign(0)
        self.wordmark.set_markup('<span weight="bold" size="large">Voice OS</span>')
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
        self.transcript.get_buffer().set_text(
            "Hold to talk.\nWhat you say, and what I do, shows up here."
        )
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
        self.last_line = Gtk.Label(label="Last: nothing yet.")
        self.last_line.set_xalign(0)
        self.last_line.set_line_wrap(True)
        self.last_line.set_max_width_chars(48)
        self.last_line.get_style_context().add_class("muted")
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
        scroll.set_min_content_height(140)
        scroll.add(self.guide)
        phrases = Gtk.Expander(label="Phrases")
        phrases.add(scroll)
        self.talk = Gtk.Button(label="Hold to talk")
        self.talk.get_style_context().add_class("talk")
        self.talk.set_size_request(-1, 52)
        self.talk.connect("pressed", lambda *_: self._begin())
        self.talk.connect("released", lambda *_: self._end())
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
        for child, expand in (
            (header, False),
            (self.detail, False),
            (thread, True),
            (self.next_line, False),
            (self.heard_line, False),
            (self.last_line, False),
            (self.plan_line, False),
            (self.approval_line, False),
            (self.talk, False),
            (row, False),
            (phrases, False),
        ):
            box.pack_start(child, expand, expand, 0)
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
        # After a page is open, the next words are free speech. The command list would drop them.
        if (
            audio
            and not self.actor.writer.drafting
            and not self.actor.page.drafting
            and not self.actor.site_mode
            and not self.actor.addon_wait
            and not self.actor.session
        ):
            from voice_os.parse import command_grammar

            grammar = command_grammar()
        heard = self.transcriber.transcribe(audio, grammar=grammar) if audio else ""
        if audio and grammar:
            from voice_os.sites import needs_query_pass, salvage_search

            if needs_query_pass(heard):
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
        if token.cancelled or not text:
            return
        speak(text, token)

    def _confirm(self, text: str) -> None:
        self._idle_show("Idle", text)
        print(text, flush=True)
        if text:
            speak(text)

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
        from voice_os.speech import voice_label

        who = voice_label().split(" ", 1)[0]
        self.voice_name.set_markup(f'<span foreground="#ff5500" weight="bold">{who}</span>')
        if last and last != "nothing yet" and last != self._shown_last:
            self._append_turn("Voice OS", last)
            self._shown_last = last
        return False

    def _set_heard(self, heard: str) -> None:
        shown = heard.strip() or "nothing"
        from gi.repository import GLib

        GLib.idle_add(self._show_heard, shown)

    def _show_heard(self, shown: str) -> bool:
        self.heard_line.set_text(f"Heard: {shown}")
        if shown and shown != "nothing":
            self._append_turn("You", shown)
        return False

    def _append_turn(self, who: str, text: str) -> None:
        clean = _clip(text, 500)
        if not clean:
            return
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


