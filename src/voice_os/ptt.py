"""Push-to-talk commands. This module does not use the network."""

from __future__ import annotations

import re
import time

from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.forms import FormSession
from voice_os.runtime import Runtime
from voice_os.text import normalize
from voice_os.writing import Writer

_STOP = {
    "stop",
    "cancel",
    "stop listening",
    "stop writing",
    "stop dictation",
    "stop dictating",
}
_STOP_WRITING = {
    "stop writing",
    "stop dictation",
    "stop dictating",
    "done writing",
}
_PAUSE = {"pause", "pause listening"}
_RESUME = {"resume", "resume listening"}
_PAUSE_WRITING = {"pause writing", "pause dictation", "pause dictating"}
_RESUME_WRITING = {"resume writing", "resume dictation", "resume dictating"}
_STATUS = {"what are you doing", "status"}
_REPEAT = {"repeat that", "repeat"}
_APPROVE = {"approve", "approve step"}
_REJECT = {"reject", "reject step"}
_PLAN = {"show the plan", "show plan"}
_LOG = {"show the log", "read the log"}
_READ = {"read that", "read back", "read it back"}
_SCRATCH = {"scratch that", "undo that", "delete that"}
_START = {"start writing", "start dictation", "start dictating"}
_WRITE = re.compile(r"^(?:please\s+)?(?:write|type|dictate)\s+(.+)$")
_DURING_PAUSE = _RESUME | _APPROVE | _REJECT | _PLAN | _LOG | _PAUSE_WRITING | _RESUME_WRITING


class Actor:
    """Turn one transcript into a checked action."""

    def __init__(
        self,
        desktop,
        cancel: CancelToken,
        *,
        dry_run: bool = False,
        read_only: bool = False,
        spawn=None,
        audit: AuditLog | None = None,
        capabilities=None,
        planner=None,
        command_line=None,
        reader=None,
        clock=None,
        inspect=None,
        drafts=None,
        profile=None,
        files=None,
    ):
        self.desktop = desktop
        self.cancel = cancel
        self.dry_run = dry_run
        self.spawn = spawn
        self.paused = False
        self.last = ""
        self.phase = "idle"
        self.writer = Writer(
            desktop,
            dry_run=dry_run,
            read_only=read_only,
            command_line=command_line,
            reader=reader,
        )
        self.runtime = Runtime(
            desktop,
            cancel,
            audit=audit,
            dry_run=dry_run,
            read_only=read_only,
            spawn=spawn,
            capabilities=capabilities,
            planner=planner,
            files=files,
        )
        self.forms = FormSession(
            self.runtime.audit,
            clock=clock or time.monotonic,
            dry_run=dry_run,
            read_only=read_only,
            command_line=command_line,
            inspect=inspect,
            drafts=drafts,
            profile=profile,
            desktop=desktop,
        )

    def use_cancel(self, cancel: CancelToken) -> None:
        self.cancel = cancel
        self.runtime.cancel = cancel

    def accept(self, transcript: str | None, *, microphone_open: bool = True) -> str:
        if not microphone_open:
            return self._say("No microphone is available.")
        if self.cancel.cancelled:
            return self._say("Stopped.")
        text = _words(transcript)
        if text in _STOP_WRITING and self.writer.drafting:
            self.phase = "idle"
            return self._logged(self.writer.stop())
        if text in _STOP:
            self.writer.abandon()
            self.forms.clear()
            self.runtime.pending = None
            self.cancel.cancel()
            self.paused = False
            self.phase = "idle"
            return self._say("Stopped.")
        if not text or transcript is None:
            if self.paused or self.runtime.pending:
                return ""
            return self._say("I did not catch that.")
        if self.paused and text not in _DURING_PAUSE:
            return ""
        if text in _PAUSE:
            self.paused = True
            self.phase = "paused"
            return self._say("Paused.")
        if text in _RESUME_WRITING or (text == "resume" and self.writer.paused and not self.paused):
            return self._say(self.writer.resume())
        if text in _RESUME:
            self.paused = False
            self.phase = "idle"
            return self._say("Listening resumed.")
        if text in _STATUS:
            return self._say(self.status_line())
        if text in _REPEAT:
            return self._say(self.last or "I have not said anything.")
        if text in _PLAN:
            return self._say(self.runtime.plan_text or "There is no plan.")
        if text in _LOG:
            return self._say(self.runtime.audit.latest())
        if text in _PAUSE_WRITING:
            return self._say(self.writer.pause())
        echo = self.runtime.pending and self.runtime.pending_mode == "echo"
        if text == "approve submit" and self.forms.submit_pid and not echo:
            return self._say(self.forms.confirm_submit())
        if text in _APPROVE and self.runtime.pending:
            return self._say(self.runtime.approve(text))
        if text in _APPROVE and self.forms.pending is not None:
            return self._say(self.forms.approve_fill())
        if text in _APPROVE or echo:
            return self._say(self.runtime.approve(text))
        if text in _REJECT:
            waiting = self.forms.pending is not None or self.forms.submit_pid != 0
            self.forms.clear()
            if waiting and self.runtime.pending is None:
                return self._say("Rejected.")
            return self._say(self.runtime.reject())
        if self.runtime.pending:
            return self._say("Say approve or reject.")
        form_said = self.forms.handle(text)
        if form_said is not None:
            return self._say(form_said)
        if text in _READ:
            return self._logged(self.writer.read_back())
        if text in _SCRATCH:
            return self._logged(self.writer.scratch())
        if text in _START:
            return self._logged(self.writer.start())
        written = _WRITE.match(text)
        if written:
            return self._logged(self.writer.insert(written.group(1)))
        if self.writer.drafting and self.writer.paused:
            said = self.runtime.command(text)
            if said == "I did not catch that.":
                return self._say("Writing is paused.")
            return self._say(said)
        if self.writer.drafting:
            return self._logged(self.writer.insert(text))
        return self._say(self.runtime.command(text))

    def status_line(self) -> str:
        if self.paused or self.phase == "paused":
            return "Voice OS is paused."
        if self.phase == "listening":
            return "Voice OS is listening."
        if self.phase == "speaking":
            return "Voice OS is speaking."
        return "Voice OS is idle."

    def _say(self, text: str) -> str:
        if text:
            self.last = text
        return text

    def _logged(self, result) -> str:
        if result.log:
            self.runtime.audit.append(
                {
                    "task_id": "",
                    "goal": result.goal,
                    "step_id": f"{result.capability}-1",
                    "capability": result.capability,
                    "arguments": {"target": "mousepad", "chars": result.chars},
                    "tier": result.tier,
                    "approval": "not_required",
                    "outcome": result.logged_outcome,
                    "verified": result.verified,
                    "evidence": result.evidence,
                    "dry_run": self.dry_run,
                    "read_only": self.runtime.read_only,
                }
            )
        return self._say(result.said)


def _words(transcript: str | None) -> str:
    if transcript is None:
        return ""
    return normalize(transcript).strip(" ?.!")
