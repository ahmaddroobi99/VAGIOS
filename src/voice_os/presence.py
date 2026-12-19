"""Opening and closing: how Layla greets at start, goes to sleep, wakes, says hello and goodbye.

Ahmad, 2026-12-19: the opening and closing should feel intelligent, short and intentional. So the greeting fits the
time of day and names only what is wrong (no microphone, no speech recognizer, no cloud model, no network) and what a
restart left unfinished; sleep keeps listening for her name alone (the paused grammar, voice_os.parse.PAUSED_PHRASES)
so "Hey Layla" wakes her with no button; goodbye fits the hour and goes to sleep; waking after a long sleep greets
the new part of the day. The words are whole phrases, judged after her name is taken off (voice_os.handsfree.Gate),
so a television saying "good night" does not put her to sleep unless it says her name too.

Nothing here opens the microphone, speaks, reads the network or touches the desktop: the window speaks what these
functions return (voice_os.panel), and the actor keeps the state (voice_os.ptt.Actor.asleep, slept_at; ``turn``).
The computer's own shutdown, restart and log out are the capability power_off (voice_os.power), asked first.
"""

from __future__ import annotations

import re
import time
from collections.abc import Collection, Sequence
from typing import Any

# Said to her (with her name, or inside a conversation): she sleeps, listening only for "Hey Layla".
SLEEP = frozenset({
    "go to sleep", "go to sleep now", "sleep", "sleep now", "time to sleep", "sleep mode", "stand by", "standby",
    "take a break", "take a rest", "rest now", "you can sleep", "you can go to sleep",
})
# Said to her: a goodbye that fits the hour, then sleep.
GOODBYE = frozenset({
    "goodbye", "good bye", "bye", "bye bye", "bye for now", "see you", "see you later", "see you soon",
    "talk to you later", "good night", "goodnight", "night night", "that's all for today", "that is all for today",
    "we are done for today", "i'm done for today", "i am done for today",
})
# Said while she sleeps (with her name), or "Hey Layla" alone: she wakes. "resume" stays the paused word.
WAKE = frozenset({
    "wake up", "wake up now", "i'm back", "i am back", "are you there", "start listening", "good morning",
    "good afternoon", "good evening", "hello", "hi", "hey", "resume", "resume listening",
})
# Said to her while she is awake: a greeting back, nothing else happens.
HELLO = frozenset({"hello", "hi", "hey", "good morning", "good afternoon", "good evening", "how are you",
                   "are you there"})
_NIGHT = frozenset({"good night", "goodnight", "night night"})

# What the window and the orb say while she sleeps.
SLEEP_TITLE = "Sleeping · say “Hey Layla”"
SLEEP_LINE = ("Sleeping: listening only for “Hey Layla” or “Layla, wake up”. Nothing else is heard or kept. "
              "The microphone is on.")
SLEEP_SAID = "Going to sleep. Say “Hey Layla” to wake me."
# A long sleep: waking after it greets the part of the day.
LONG_SLEEP_SECONDS = 3600.0


def part_of_day(hour: int) -> str:
    """"morning" 05:00-11:59, "afternoon" 12:00-16:59, "evening" 17:00-21:59, "night" otherwise."""
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


def _hello(hour: int) -> str:
    part = part_of_day(hour)
    return "Hello." if part == "night" else f"Good {part}."


def opening(hour: int, *, listening: bool, problems: Sequence[str] = (), waiting: str = "") -> str:
    """The first words at start: a greeting for the hour, how to talk to her, then only what is wrong.

    "Good morning. I'm listening." when all is well; each problem is one short sentence after it; ``waiting`` is what
    a restart left unfinished (voice_os.ptt.Actor.resume_hint), said last."""
    ready = "I'm listening." if listening else "I'm ready. Click the orb or hold Space to talk to me."
    parts = [_hello(hour), ready, *(problem.strip() for problem in problems if problem.strip())]
    if waiting.strip():
        parts.append(waiting.strip())
    return " ".join(parts)


def farewell(phrase: str, hour: int) -> str:
    """A goodbye for the hour ("Good night." late or when said), then how to wake her."""
    part = part_of_day(hour)
    if phrase in _NIGHT or part == "night":
        first = "Good night."
    elif part == "morning":
        first = "Goodbye. Have a good day."
    else:
        first = f"Goodbye. Have a good {part}."
    return f"{first} Say “Hey Layla” when you need me."


def waking(hour: int, slept_seconds: float) -> str:
    """What she says on waking: a short "I'm here." after a nap, the part of the day after a long sleep."""
    if slept_seconds >= LONG_SLEEP_SECONDS:
        return f"{_hello(hour)} I'm listening."
    return "I'm here. I'm listening."


def hello_back(phrase: str, hour: int) -> str:
    """A greeting said to her while awake gets one back; "how are you" gets an honest answer."""
    if phrase == "how are you":
        return "I'm running fine, thank you. What can I do for you?"
    if phrase == "are you there":
        return "I'm here. What can I do for you?"
    return f"{_hello(hour)} What can I do for you?"


def named_after(text: str) -> str:
    """A sleep, goodbye or wake phrase said with her name after it ("goodbye Layla", "good night Layla"): the phrase;
    "" for anything else. Only these whole phrases count, so "call Layla" or "I told Layla" never does."""
    words = text.split()
    if len(words) < 2 or words[-1] != "layla":
        return ""
    phrase = " ".join(words[:-1])
    return phrase if phrase in SLEEP | GOODBYE | WAKE else ""


def turn(actor: Any, text: str, resume: Collection[str], during_pause: Collection[str]) -> str | None:
    """Sleep, waking, goodbye and hello, for the actor's turn (voice_os.ptt.Actor._accept, before its paused check):
    what she says, or None for other words, and for every word while dictation is on (dictated words are words to
    write). ``resume`` and ``during_pause`` are the actor's own sets (ptt._RESUME, ptt._DURING_PAUSE)."""
    if actor.field.drafting or actor.writer.drafting or actor.page.drafting:
        return None
    hour = time.localtime().tm_hour
    if actor.paused and text in WAKE and (actor.asleep or text not in resume):
        slept = time.monotonic() - actor.slept_at if actor.asleep else 0.0
        actor.paused = actor.asleep = False
        actor.phase = "idle"
        said: str = actor._say(waking(hour, slept))
        return said
    if actor.asleep and text not in during_pause:
        # While she sleeps hands-free passes only stop and waking words (voice_os.handsfree.Gate), so other words come
        # from the button, the orb or a typed line: a deliberate turn, so she wakes and hears them.
        actor.paused = actor.asleep = False
        actor.phase = "idle"
        return None
    if text in SLEEP or text in GOODBYE:
        actor._remember(text)
        actor.paused = actor.asleep = True
        actor.slept_at = time.monotonic()
        actor.phase = "paused"
        said = actor._say(farewell(text, hour) if text in GOODBYE else SLEEP_SAID)
        return said
    if (not actor.paused and not (actor.site_mode or actor.session or actor.addon_wait)
            and actor.runtime.pending is None and actor.forms.pending is None and not actor.field.awaiting_confirmation
            and actor.confirm_wait is None and actor.suggested is None and actor.writer.revision is None
            and (text in HELLO or (text in WAKE and text not in resume))):
        # Said while she is awake: a greeting back ("wake up" or "I'm back" too: she is here already). In a site, a
        # terminal or a session the words keep their meaning there (a Gmail search for "hello").
        said = actor._say(hello_back(text if text in HELLO else "are you there", hour))
        return said
    return None


# The computer itself (Ahmad, 2026-12-19: "turn off the computer", asked first): the whole phrases of the capability
# power_off (voice_os.power, tier 2). "log out" alone stays a page's own button ("log out of the computer" is the
# session; "log out of my account" stays a site's).
_POWER = re.compile(
    r"^(?:please\s+)?(?:"
    r"(?P<shutdown>(?:shut\s*down|power\s+off|turn\s+off|switch\s+off)"
    r"(?:\s+(?:(?:the|my|this)\s+)?(?:computer|laptop|machine|pc|system))?|(?:shut|turn|switch|power)\s+"
    r"(?:the|my|this)\s+(?:computer|laptop|machine|pc)\s+(?:down|off))"
    r"|(?P<restart>(?:restart|reboot)(?:\s+(?:(?:the|my|this)\s+)?(?:computer|laptop|machine|pc|system))?)"
    r"|(?P<logout>(?:log\s*out|log\s+off|sign\s+out)(?:\s+me)?\s+(?:of\s+)?(?:the|my|this)\s+"
    r"(?:computer|laptop|session))"
    r")(?:\s+now)?$"
)
# "turn off" and "switch off" alone are no computer: "turn off the lights", "turn off" (the music) stay theirs.
_BARE = frozenset({"turn off", "switch off", "restart"})


def power_action(text: str) -> str:
    """"shutdown", "restart" or "logout" for a whole phrase that asks it of the computer; "" for anything else."""
    words = " ".join(text.split())
    match = _POWER.match(words)
    if match is None or words in _BARE:
        return ""
    return next(name for name in ("shutdown", "restart", "logout") if match.group(name))


def power_said(action: str) -> str:
    """What she says as it begins."""
    return {"shutdown": "Shutting down the computer. Goodbye.", "restart": "Restarting the computer. See you soon.",
            "logout": "Logging out. Goodbye."}[action]


# The paused grammar's extra phrases: waking with her name ("Hey Layla" alone counts; "Layla" alone does not, so a
# name in a sentence nearby does not wake her).
WAKE_GRAMMAR = (
    "hey layla", "hi layla", "hello layla", "ok layla", "layla wake up", "wake up layla", "hey layla wake up",
    "good morning layla", "layla i'm back",
)

__all__ = ["GOODBYE", "HELLO", "LONG_SLEEP_SECONDS", "SLEEP", "SLEEP_LINE", "SLEEP_SAID", "SLEEP_TITLE", "WAKE",
           "WAKE_GRAMMAR", "farewell", "hello_back", "named_after", "opening", "part_of_day", "power_action",
           "power_said", "turn", "waking"]
