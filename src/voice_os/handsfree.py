"""Listening without a button. Speech is found by its loudness; it is acted on when addressed, or a simple command.

It is on unless you turned it off (the window's switch, settings.json, or
"hands free off"); the window and the orb say the microphone is on. Simple
commands are direct (Ahmad, 2026-11-14, "safe direct"): one whole fixed
command phrase whose tier the words fix at 0 or 1 and that is no click, no
writing and changes no data ("open firefox", "scroll down", "what can I
say"; direct) acts without her name.
Anything else starts with her name: "Layla", "hey Layla", "hi Layla", "hello
Layla", "ok Layla"; the older names "AIOS", "hey AIOS" and "computer" still
work. For FOLLOW_SECONDS after the reply to a named command the next words
need no name, so "Layla, open YouTube" then "search for robotics" works.
After that a conversation goes on for CONVERSATION_SECONDS of quiet: commands,
sentences of commands and autopilot goals need no name, each one renewing it,
while other speech is ignored; "that's all" ends it at once. A simple command
said without her name opens neither. While an approval waits, only its
answers, stop words and speech with her name act, so nothing said nearby can
take the question's place. Without her name, only these act besides simple
commands: stop words, the words of a waiting approval or VS Code
question, and dictation while it is on (dictated words are typed into the
proven field, as with the button). "approve submit" is the exception: it
grants tier 3 (send, submit, push, delete), so it needs her name ("Layla,
approve submit", or "Layla" alone and then "approve submit" as the next
words) or the button, every time, even in a follow-up, a conversation or
dictation. The words are judged as the actor will read them (parse.heard_words
then parse.strip_aios), so "i approve submit" or "approve submit." are the
same words; the sounds heard for "AIOS", "computer" and the other old wake
words do not name her for it. Said without her name it is shown, and while a
tier-3 approval waits she answers HINT, once per request; for
ECHO_GUARD_SECONDS after saying it no tier-3 grant is taken (it holds the
words of one); nothing is granted. Listening pauses while Voice OS speaks and
while the button is held.

Paused ("Layla, pause listening") still listens, with the lamp and orb saying
so, but only for "Layla, resume" (or "resume, Layla") and the stop words; the
window decodes with a grammar of just those, and every other word is dropped:
not acted on, not shown, not kept.

While a command it heard runs, the loop listens for the stop words alone (decision S4 of 2026-11-28), with the
window's say on when (``stop_ready``: while she speaks only with barge-in on, voice_os.panel): a stop word stops
the command, and every other word is dropped where it was decoded, unkept and unlogged.
"""

from __future__ import annotations

import functools
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from voice_os import presence
from voice_os.parse import (AIOS_SOUNDS, LAYLA_WAKES, WAKES, heard_words, is_command_phrase, strip_aios,
                            strip_layla, strip_wake)
from voice_os.text import normalize

FOLLOW_SECONDS = 8.0
# Conversation mode (Ahmad, 2026-11-01): after her name and a command, more commands need no name until this much
# quiet. Only command-shaped speech counts in it, so a video or a conversation nearby still cannot act.
CONVERSATION_SECONDS = 30.0
# Said in a conversation, these end it at once: the name is needed again.
_DONE = frozenset({"that's all", "that is all", "thats all", "we are done", "that will be all", "end the conversation"})
# Shorter than this is a cough or a click, not words.
MIN_AUDIO_BYTES = 9600
# A recording that delivered no sound at all (the microphone is unplugged, another program holds it, or arecord is
# missing) is tried again after a pause: LOST_FIRST_PAUSE seconds, doubling up to LOST_MAX_PAUSE, so plugging it back
# in is noticed within that ceiling (panel finding C1, 2026-11-25: with no pause arecord was started about 1800 times
# a second). After LOST_SAY_AFTER in a row the window says so, once.
LOST_FIRST_PAUSE = 1.0
LOST_MAX_PAUSE = 8.0
LOST_SAY_AFTER = 3
_STOP = frozenset({"stop", "cancel", "cancel everything", "stop listening", "stop dictation", "stop writing",
                   "stop layla", "cancel layla", "stop everything", "stop what you're doing",
                   "stop what you are doing"})
# Said while dictating, these end only the dictation (USER_GUIDE section 4; voice_os.ptt _STOP_WRITING), also while a
# dictated chunk is being typed (R3 of review r2).
_STOP_WRITING = frozenset({"stop writing", "stop dictation"})


def _dictating(actor: Any) -> bool:
    return bool(actor.field.drafting or actor.writer.drafting or actor.page.drafting)


def stop_phrases() -> frozenset[str]:
    """The stop words Gate.admit takes without her name, alone or after it, as whole phrases: the grammar the loop
    listens with while a command runs (decision S4 of 2026-11-28; every one of them, C2 of its review r1)."""
    return _STOP | {f"layla {word}" for word in _STOP if "layla" not in word}


# Heard for "AIOS" and never the first word of an ordinary sentence, so one of them is enough.
_DISTINCT = frozenset({"ios", "aios"})
# A question for the local model: "Layla, what is a kalman filter".
# Only explicit asks: "layla is my sister" and "layla can come tomorrow" are sentences about someone called Layla.
_ASKS = re.compile(r"^(?:what|why|how|tell me|explain|define|describe)\b")
# While paused, only her name with one of these resumes (a television saying "resume" does not).
_RESUME = frozenset({"resume", "resume listening"})
# What paused writing takes without her name: nothing is typed while it is paused, so other words are not dictation
# and must not become commands (review of fb898c3: a bystander's "search the web for x" ran during paused Mousepad
# writing, and tier 2 was approvable without the name).
_WRITING_RESUME = frozenset({"resume", "resume writing", "resume dictation", "resume dictating", "continue writing",
                             "continue dictation"})
_RESUME_AFTER = frozenset({"resume layla", "resume listening layla"})
# Asleep or paused, these alone wake her (voice_os.presence): a greeting with her name, as "Hey Siri" would. Her bare
# name does not: a sentence nearby about someone called Layla must not wake her.
_GREETED = frozenset({"hey layla", "hi layla", "hello layla", "ok layla", "okay layla", "i layla"})
# Grants tier 3, so it counts only with her name (or the button): Gate.admit.
_TIER_3 = "approve submit"
# Said when those words are heard without her name while a tier-3 approval waits (HandsFree.once).
HINT = "Say Layla, approve submit. Nothing has been sent."
# The hint holds a whole named grant, so for this long after it has been said no tier-3 grant is taken: an echo of her
# own voice (longer than the window's 0.6 s echo guard) must not approve. Said once per waiting request.
ECHO_GUARD_SECONDS = 2.5
_ANSWERS = frozenset({"approve", "approve step", "approve submit", "reject", "reject step", "yes", "no", "yeah", "nope"})
# Safe direct (Ahmad, 2026-11-14): without her name only a fixed command phrase that needs no approval acts (direct).
# Of the phrases that are no plan, only these controls count: they change nothing outside Voice OS.
_DIRECT_CONTROLS = frozenset({"what can i say", "help", "pause listening", "hands free on", "hands free off",
                              "hands free mode", "hands free mode on", "hands free mode off", "enable hands free",
                              "disable hands free", "go hands free", "always listen"})
_HELP_WITH = re.compile(r"^help with [a-z ]+$")
# A click's tier can rise once the control is found (Runtime._bind), so a click always needs her name.
_CLICKS = frozenset({"click_control", "click_hint", "click_pointer"})
# Fixed phrases the actor takes as the start of writing (an email, a text into a page or a file): her name needed.
_WRITES = frozenset({"new email", "write an email", "gmail compose"})
# A tier decided at run time from arguments bound then (a cloud route, the list item opened, the link played) is not
# known from the words, so such a capability needs her name. Key actions and key presses take their tier from the
# keys said, so they may act (reviewed 2026-11-14); a new capability like that needs the same review to be added.
_TIER_FROM_WORDS = frozenset({"key_action", "press_keys"})
# Simple commands that delete, cancel, overwrite or send something still need her name (Ahmad, 2026-11-14), as does
# anything that changes what Voice OS keeps (the memory effect, Capability.effects).
_CHANGES_DATA = frozenset({"discard_change", "cancel_agent_job", "cancel_agent_pipeline", "copy_selection",
                           "summarize_page", "summarize_it"})
_CHANGES_DATA_ACTIONS = frozenset({("page_control", "close_tab")})


def addressed(heard: str) -> tuple[str, bool]:
    """The words after the name, and whether the name was said.

    A wake phrase counts at once ("Layla", "hey Layla", "computer" …). Another
    reading of her name (parse.LAYLA_HEARD: "leila", "lila" …) counts only
    before a command. Sounds the model hears for "AIOS" count only
    as two or more in a row followed by a command, because single ones ("a",
    "i", "and") start ordinary sentences. The one exception is a single
    "ios" or "aios", which no ordinary sentence starts with, followed by a
    command: synthetic Ryan's "AIOS" came out as "ios" in 2 of 6 runs.
    After such sounds an open of any other name does not count either ("and I
    go to Paris" is a sentence, not "AIOS, go to Paris"; _opens_by_name).
    """
    text = " ".join(normalize(heard).replace("[unk]", " ").split())
    rest, woke = strip_wake(text)
    if woke and rest and text.split()[0] in {"layla", "i"} and not _for_her(rest):
        # Her bare name before words that are no command, question or answer is a sentence: Ryan's "lay it on the
        # table" was heard as "layla on the toggle" (synthetic, 2026-11-10). "hey Layla" and the others still count.
        return text, False
    if woke:
        return rest, True
    named = strip_layla(text)
    if named and (is_command_phrase(named) or _is_command(named)):
        return named, True
    words = text.split()
    for count in range(min(6, len(words) - 1), 1, -1):
        if all(word in AIOS_SOUNDS for word in words[:count]):
            tail = " ".join(words[count:])
            # A grammar phrase is no exception: "open calculator" and "open reddit" are in the grammar.
            if (is_command_phrase(tail) or _is_command(tail)) and not _opens_by_name(tail):
                return tail, True
    if len(words) > 1 and words[0] in _DISTINCT:
        tail = " ".join(words[1:])
        if is_command_phrase(tail) or _is_command(tail):
            return tail, True
    return text, False


@functools.lru_cache(maxsize=2048)
def direct(text: str) -> bool:
    """Whether ``text`` acts without her name outside a conversation (Ahmad, 2026-11-14, "safe direct"): one whole
    fixed command phrase (parse.is_command_phrase) whose plan needs no approval (tier 0 or 1, computed by the
    runtime's planner from the words alone, and no capability whose tier is bound at run time) and is no click, no
    writing, no recipe and changes no data (_CHANGES_DATA, the memory effect), or one of _DIRECT_CONTROLS or "help
    with …". Commands with words of your own, sentences of several, autopilot goals and anything that asks first
    need her name."""
    if not is_command_phrase(text) or text in _WRITES:
        return False
    if text in _DIRECT_CONTROLS or _HELP_WITH.match(text):
        return True
    from voice_os.ptt import COMPOSE, WRITE_INTO
    from voice_os.runtime import plan
    from voice_os.task import Task

    from voice_os.installcap import browser_capabilities
    from voice_os.recipes import recipe

    if COMPOSE.match(text) or WRITE_INTO.match(text) or recipe(strip_aios(text)) is not None:
        # The actor takes these before the runtime: writing, or a recipe's plan (autopilot).
        return False
    try:
        task = plan(strip_aios(text), library=None)
    except Exception:
        return False
    if not isinstance(task, Task) or task.risk > 1:
        return False
    table = browser_capabilities()
    for step in task.steps:
        capability = table.get(step.capability)
        if (capability is None or step.capability in _CLICKS or step.capability in _CHANGES_DATA
                or "memory" in capability.effects):
            return False
        if (step.capability, str(step.arguments.get("action", ""))) in _CHANGES_DATA_ACTIONS:
            return False
        bound_later = capability.bind is not None or bool(capability.bound_arguments)
        if capability.tier_of is not None and bound_later and step.capability not in _TIER_FROM_WORDS:
            return False
    return True


@functools.cache
def _answers() -> frozenset[str]:
    """Words that answer what waits: the approval words, and the actor's own yes and no for the VS Code and
    coding-agent questions (ptt._YES, ptt._NO: "yep", "yes in the editor", "correct", "no it is not" …). None of
    them grants tier 3; "approve submit" keeps its own rule."""
    from voice_os.ptt import _NO, _YES

    return _ANSWERS | frozenset(_YES) | frozenset(_NO)


def _for_her(text: str) -> bool:
    """Words that make sense said to Layla: a command or a sentence of them, a goal, a question, a stop or an
    answer to a waiting approval."""
    return (text in _STOP or text in _ANSWERS or text in _DONE or _ASKS.match(text) is not None
            or is_command_phrase(text) or _is_command(text) or _is_goal(text))


def _is_goal(text: str) -> bool:
    from voice_os.autopilot import explicit_goal

    return explicit_goal(text) is not None


def _is_command(text: str) -> bool:
    """One command, or a sentence of several ("open firefox and go to git hub") where every step is one."""
    from voice_os.agent import is_step, split_steps

    return is_step(text) or len(split_steps(text)) > 1


def _opens_by_name(text: str) -> bool:
    """The words, or one of their steps, are "open" or "go to" with a name only the catch-all for names takes
    (voice_os.webplace): an app or a page found by that name, or a program that is never started; or one of the
    popular sites only the catalog knows (voice_os.webcatalog), opened or searched. Everyday sentences start that
    way ("and I go to Paris", "oh I open the door", "and I go to Amazon"), so it never shows that Voice OS was
    addressed, while "open you tube" or "open firefox" after the same sounds still does."""
    from voice_os.agent import split_steps
    from voice_os.appcatalog import OPEN_INSTALLED_APP, REMOTE, SESSION, SHARING, SYSTEM
    from voice_os.parse import parse
    from voice_os.webcatalog import BY_KEY as WEB_SITES
    from voice_os.webcatalog import SEARCH_WEB_SITE
    from voice_os.webplace import OPEN_WEB_PLACE

    for step in {text, *split_steps(text)}:
        command = parse(step)
        if command.name in {OPEN_WEB_PLACE, OPEN_INSTALLED_APP, SEARCH_WEB_SITE}:
            return True
        if command.name == "open_site" and command.target in WEB_SITES:
            return True
        if command.kind == "refuse" and command.text in {REMOTE, SHARING, SYSTEM, SESSION}:
            return True
    return False


def _sounds_then_a_name(text: str) -> bool:
    """Words before an open of any other name: the sounds the parser drops as a heard "AIOS" ("and I go to Paris
    tomorrow"), or the lead-in words it lets come before the verb ("so I go to Paris", "now go to the office", "can
    you go to the office"). Those are sentences, so in a conversation they do not count as a command; "open
    lichess" said with its verb first does."""
    from voice_os.parse import strip_aios

    rest = strip_aios(text)
    if rest != text and _opens_by_name(rest):
        return True
    return not text.startswith(("open ", "go to ", "navigate to ")) and _opens_by_name(text)


def _tier_3_waiting(actor: Any) -> str:
    """Which tier-3 approval waits ("" for none): the broker's request by its id (a step, the actor's own question),
    else a send or a form submit by what holds it."""
    request = actor.approvals.waiting()
    if request is not None and request.tier >= 3:
        return str(request.request_id)
    if actor.field.awaiting_confirmation:
        return f"send:{id(actor.field)}"
    return f"submit:{actor.forms.submit_pid}" if actor.forms.submit_pid else ""


class Gate:
    """Decides, for each stretch of speech, what the actor hears. None means it is ignored.

    The follow-up window restarts when the reply to a named command, or to a
    follow-up that is itself a command, has been spoken: an action and its
    reply can take longer than the window. Free words in the window (a topic
    for a search, words typed into a chat page) act once and do not extend it,
    so a conversation near the microphone cannot keep it open.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.follow_until = 0.0
        self.talk_until = 0.0
        self.renew = False
        # Until when her name said alone ("Layla", "hey Layla") names the next words, for tier 3; one stretch only.
        self.named_until = 0.0
        # What to say about the last words ignored ("" for nothing): HINT for tier-3 words without her name.
        self.hint = ""
        # The waiting request the hint was said for (said once per request), and until when no tier-3 grant is taken.
        self.hinted = ""
        self.grant_after = 0.0

    def conversing(self) -> float:
        """Seconds left in the conversation (no name needed for commands); 0 when the name is needed."""
        return max(0.0, self.talk_until - self.clock())

    def admit(self, heard: str, actor: Any) -> str | None:
        self.renew = False
        self.hint = ""
        named_just_now, self.named_until = self.clock() < self.named_until, 0.0
        rest, woke = addressed(heard)
        if not woke and presence.named_after(rest):
            # Her name after a sleep, goodbye or wake phrase ("goodbye Layla", "wake up Layla") names her too.
            rest, woke = presence.named_after(rest), True
        if actor.paused:
            # Paused: only a stop, or her name with resume ("Layla, resume"), is taken; nothing else is. Asleep or
            # paused, her name with a wake word ("Layla, wake up"), or "Hey Layla" alone, wakes her (presence.WAKE).
            if rest in _STOP or (woke and rest in _RESUME):
                return rest
            if woke and rest in presence.WAKE:
                return rest
            if woke and not rest and heard_words(heard) in _GREETED:
                return "wake up"
            return "resume" if rest in _RESUME_AFTER else None
        if strip_aios(heard_words(rest)) == _TIER_3:
            # What the actor will read grants tier 3, so speech that did not address her never may (SPEC Appendix A
            # R7): a video or someone nearby must not send, submit or delete. Only her own name counts, said with
            # the words or alone just before them; "a i o s", "computer" and name-like sounds do not.
            words = heard_words(heard)
            if self.clock() < self.grant_after:
                # Just after her hint: maybe its echo. Not granted, and not hinted again.
                return None
            # After the name alone only the very words count, as heard: no lead-in sound, nothing around them.
            if strip_layla(words) or (named_just_now and " ".join(heard.lower().split()) == _TIER_3):
                return _TIER_3
            asked = _tier_3_waiting(actor)
            if asked and asked != self.hinted:
                self.hint, self.hinted = HINT, asked
            return None
        if woke:
            if not rest and heard_words(heard) in {*LAYLA_WAKES, "i layla"}:
                self.named_until = self.clock() + FOLLOW_SECONDS
            self.follow_until = self.clock() + FOLLOW_SECONDS
            self.talk_until = self.clock() + CONVERSATION_SECONDS
            self.renew = bool(rest)
            # The name alone: listen for the command without it.
            return rest if rest else None
        text = rest
        if not text:
            return None
        if text in _STOP:
            return text
        waiting = (
            actor.runtime.pending is not None or actor.field.awaiting_confirmation or actor.forms.pending is not None
            or actor.approvals.waiting() is not None
        )
        if waiting and text in _answers():
            return text
        if waiting:
            # While an approval waits only its answers, stop and speech with her name act, dictation included:
            # anything else would take the question's place, so the next "approve" would grant that instead, or would
            # change words already asked about (reviews of 2026-11-14). "that's all" still ends a conversation.
            if text in _DONE and self.clock() < self.talk_until:
                self.talk_until = 0.0
                self.follow_until = 0.0
            return None
        if any(part.drafting and getattr(part, "paused", False) for part in (actor.field, actor.writer, actor.page)):
            # Paused writing: only resuming (or a stop, above) is taken without her name; "Layla, …" still acts.
            return text if text in _WRITING_RESUME else None
        if actor.field.drafting or actor.writer.drafting or actor.page.drafting:
            # Dictated words are typed, "that's all" too (it ends a conversation only when not dictating).
            return text
        if self.clock() < self.talk_until and text in _DONE:
            # "that's all": the conversation ends; nothing runs.
            self.talk_until = 0.0
            self.follow_until = 0.0
            return None
        if self.clock() < self.follow_until:
            if is_command_phrase(text) or _is_command(text):
                self.follow_until = self.clock() + FOLLOW_SECONDS
                self.talk_until = self.clock() + CONVERSATION_SECONDS
                self.renew = True
            return text
        if self.clock() < self.talk_until and (is_command_phrase(text) or _is_goal(text)
                                               or (_is_command(text) and not _sounds_then_a_name(text))):
            # In the conversation, commands (or a sentence of them, or an autopilot goal) need no name.
            self.follow_until = self.clock() + FOLLOW_SECONDS
            self.talk_until = self.clock() + CONVERSATION_SECONDS
            self.renew = True
            return text
        if direct(text):
            # Safe direct (Ahmad, 2026-11-14): a fixed command phrase that needs no approval acts without her name.
            # It opens no follow-up window and no conversation: the words after it count only if they are one too.
            return text
        return None

    def hint_said(self) -> None:
        """The hint has been said in full: no tier-3 grant for ECHO_GUARD_SECONDS from now."""
        self.grant_after = self.clock() + ECHO_GUARD_SECONDS

    def acted(self) -> None:
        """The reply has been spoken: a command's follow-up window and the conversation start now."""
        if self.renew:
            self.follow_until = self.clock() + FOLLOW_SECONDS
            self.talk_until = self.clock() + CONVERSATION_SECONDS
        self.renew = False


class HandsFree:
    """The listening loop. Every outside piece is passed in, so it runs the same in tests.

    ``record(keep_going)`` returns one stretch of speech, b"" for none, or None when the recorder delivered no sound
    at all (then the next try waits, longer each time: LOST_FIRST_PAUSE to LOST_MAX_PAUSE);
    ``decode(audio)`` returns the words; ``act(text)`` runs them and speaks the reply;
    ``ignored(words)`` shows speech that was not for Voice OS; ``ready()`` says whether to listen now;
    ``say(line)``, when given, speaks the gate's hint about ignored words (Gate.hint), which grants nothing;
    ``lost(count)``, when given, is told of each recording in a row that delivered no sound, and ``back()`` of the
    first one that delivers sound again. While none delivers, ``record`` chooses a device again and calls ``found()``
    before it records from one, so the lamp says the microphone is on while it records (review r1 F1).
    With ``stop_ready``, ``hear_stop`` and ``on_stop`` given, a command runs on a thread of its own and, until it is
    done, the loop records only while ``stop_ready()`` holds; ``hear_stop(audio)`` gives the words (the stop grammar),
    and a stop word calls ``on_stop()``; anything else is dropped (decision S4 of 2026-11-28). Without them a command
    runs on the loop's thread and nothing is recorded meanwhile.
    """

    def __init__(
        self,
        record: Callable[[Callable[[], bool]], bytes | None],
        decode: Callable[[bytes], str],
        act: Callable[[str], None],
        ignored: Callable[[str], None],
        ready: Callable[[], bool],
        actor: Any,
        gate: Gate | None = None,
        sleep: Callable[[float], None] = time.sleep,
        say: Callable[[str], None] | None = None,
        lost: Callable[[int], None] | None = None,
        back: Callable[[], None] | None = None,
        stop_ready: Callable[[], bool] | None = None,
        hear_stop: Callable[[bytes], str] | None = None,
        on_stop: Callable[[], None] | None = None,
    ) -> None:
        self.record = record
        self.decode = decode
        self.act = act
        self.ignored = ignored
        self.ready = ready
        self.actor = actor
        self.gate = gate or Gate()
        self.sleep = sleep
        self.say = say
        self.lost = lost
        self.back = back
        self.stop_ready = stop_ready
        self.hear_stop = hear_stop
        self.on_stop = on_stop
        self.running = True
        # True only while this loop holds the microphone.
        self.recording = False
        # Recordings in a row that delivered no sound: while this is not 0 the microphone is not on, unless a device
        # was found again and is being recorded from (trying).
        self.missed = 0
        self.trying = False
        # Whether this loss was said (the window says it once per loss).
        self.told = False
        # True while a command this loop heard runs and the loop listens for a stop meanwhile (_act_listening).
        self.acting = False

    def once(self) -> str:
        """One turn: "waiting", "lost", "silence", "ignored" or "acted"."""
        if not self.ready():
            self.sleep(0.2)
            return "waiting"
        self.recording = True
        try:
            audio = self.record(lambda: self.running and self.ready())
        finally:
            self.recording = False
        if audio is None:
            # No sound delivered: the device is gone or busy. A pause before the next try, never a tight loop.
            self.missed += 1
            self.trying = False
            if self.lost is not None:
                self.lost(self.missed)
            self.sleep(min(LOST_FIRST_PAUSE * 2 ** min(self.missed - 1, 16), LOST_MAX_PAUSE))
            return "lost"
        if self.missed:
            self.missed, self.trying, self.told = 0, False, False
            if self.back is not None:
                self.back()
        if len(audio) < MIN_AUDIO_BYTES or not self.ready():
            return "silence"
        heard = self.decode(audio)
        text = self.gate.admit(heard, self.actor)
        if text is None:
            # While paused nothing that was not "Layla, resume" is shown either: it is dropped here, unkept.
            if heard.strip() and not self.actor.paused:
                self.ignored(heard)
            if self.gate.hint and self.say is not None:
                # ``say`` returns when the hint has been said (the window speaks it on this thread).
                self.say(self.gate.hint)
                self.gate.hint_said()
            return "ignored"
        if self.stop_ready is None or self.hear_stop is None or self.on_stop is None:
            self.act(text)
        else:
            self._act_listening(text, self.stop_ready, self.hear_stop, self.on_stop)
        self.gate.acted()
        return "acted"

    def _act_listening(self, text: str, stop_ready: Callable[[], bool], hear_stop: Callable[[bytes], str],
                       on_stop: Callable[[], None]) -> None:
        """Run the command on a thread of its own and, until it is done, listen for the stop words alone while
        ``stop_ready()`` holds (decision S4 of 2026-11-28). A heard stop calls ``on_stop``; any other words are
        dropped here: not acted on, not queued, not shown, not printed. While dictating, "stop writing" and "stop
        dictation" keep their meaning (R3 of review r2): the chunk being typed is cancelled (its token), and once it
        is over the words are acted on as a command of their own, so the actor ends only the dictation. A recording
        that delivers no sound ends the listening until the command is over; the next turn deals with the loss. What
        the command raised is raised here once it is over, as when it ran on this thread."""
        failure: list[BaseException] = []
        dictation_ended = ""

        def command() -> None:
            try:
                self.act(text)
            except BaseException as exc:  # re-raised on the loop's thread below
                failure.append(exc)

        worker = threading.Thread(target=command, daemon=True)
        self.acting = True
        try:
            worker.start()
            listening = True
            while worker.is_alive():
                if not (listening and self.running and stop_ready()):
                    worker.join(0.05)
                    continue
                self.recording = True
                try:
                    audio = self.record(lambda: self.running and worker.is_alive() and stop_ready())
                finally:
                    self.recording = False
                if audio is None:
                    self.missed, self.trying, listening = self.missed + 1, False, False
                    continue
                if len(audio) < MIN_AUDIO_BYTES or not worker.is_alive() or not stop_ready():
                    continue
                words = " ".join(normalize(hear_stop(audio)).replace("[unk]", " ").split())
                phrase = words if words in _STOP else strip_wake(words)[0]
                if phrase in _STOP_WRITING and _dictating(self.actor):
                    self.actor.cancel.cancel()  # only the chunk being typed
                    dictation_ended = phrase
                elif phrase in _STOP:
                    on_stop()
        finally:
            worker.join()
            self.acting = False
        try:
            if dictation_ended and self.running:
                self.act(dictation_ended)
        finally:
            if failure:
                raise failure[0]

    def delivering(self) -> bool:
        """Whether the last recording delivered sound, or a device found again is being recorded from; otherwise the
        microphone is not on."""
        return self.missed == 0 or self.trying

    def found(self) -> None:
        """A device was chosen again after recordings that delivered no sound, and is recorded from now: the
        microphone is on. The count of misses stays (the pause still grows) until a recording delivers sound."""
        self.trying = True

    def run(self) -> None:
        while self.running:
            try:
                self.once()
            except Exception:
                # A failed turn must not end listening; the next one starts fresh.
                self.sleep(0.5)

    def stop(self) -> None:
        self.running = False


__all__ = ["ECHO_GUARD_SECONDS", "FOLLOW_SECONDS", "HINT", "LOST_FIRST_PAUSE", "LOST_MAX_PAUSE", "LOST_SAY_AFTER",
           "Gate", "HandsFree", "WAKES", "addressed"]
