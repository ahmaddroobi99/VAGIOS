"""Schedules and a download trigger that live inside Voice OS (Phase 12, first slice).

Said by voice: "remind me in 20 minutes to stretch", "every weekday at 9 read my notes", "at 9 pm maximize
firefox", "when my download finishes tell me"; then "what is scheduled", "cancel the 9 o'clock reminder", "cancel
schedule 2", "cancel all reminders" (voice_os.actorschedules, for voice_os.ptt.Actor).

- **What a schedule is.** ``Schedule``: an id ("1", "2", … so it can be said, never given twice: the file keeps
  the last one given), what to do, when, when it was made, when it last ran, when it runs next, and whether it is
  still on. What to do is a reminder that is only said, or a command phrase that is run (``RUN``), or for the
  download trigger the names of finished downloads. When is once at a time, after a delay, every day or every
  weekday at a time, or an event (``When``).
- **Where it lives.** state/schedules.json, replaced whole on every change (paths.write_private: mode 600, atomic).
  A file that cannot be read is set aside (paths.set_aside) and Voice OS says so once. Only the window keeps one; an
  actor without it (the command line ends after one phrase) keeps the in-memory reminders of voice_os.everyday.
- **When it runs.** Only while Voice OS runs. There is no cron job, systemd timer, autostart entry or service of any
  kind (AGENTS.md §3): the window calls ``Actor.tick_schedules`` every ``TICK_SECONDS`` from a daemon thread of its own
  process (``keep_ticking``), and the actor acts only when it is free: never while a command runs, while an approval
  or one of its questions waits, while words are being written, or while Voice OS is paused.
- **What it may do.** A schedule approves nothing. Making one is asked first ("Say approve to schedule it"), with a
  preview of exactly what will run and when. A reminder is only said. A command is checked when it is scheduled as a
  task's step is planned (Runtime.spec_for: the fixed planner, side-effect free, gives its ActionSpec, and the preview
  says the spec's tier) and run at its time through the runtime exactly as if it had been said then (Runtime.command):
  a step of tier 2 or more asks for its own approve then, and nothing of it runs without it, nor spends a lease. The
  schedule keeps the capability and tier the preview named, and a run whose words mean another step by then is
  refused (voice_os.runtime.Unattended); each run's outcome is kept and logged (``OUTCOMES``, ``FIRED``). A phrase the
  planner refuses, a tier-4 step, a click, key press or on-screen pick (``SCREEN_METHODS``: nobody may be there to see
  what it acts on), an answer word ("approve", "reject", "yes", "stop") and a schedule inside a schedule are never
  kept. Words the planner does not know are kept as a reminder, and the preview says they will only be said.
- **Missed runs are reported, never replayed.** What fell due while Voice OS was off is reported at the next start
  and not run (a repeating schedule moves on to its next time); what a command, a question or Pause held back for
  more than ``GRACE_SECONDS`` is reported missed too, and what was due with a run that Stop or Quit ended is said and
  moved on (``STOPPED``), not run.
- **Times.** Wall-clock moments are stored in ISO 8601 with their UTC offset; a daily or weekday time is kept as
  "HH:MM" local time and each next run is worked out with the system's zone rules (``Clock.at``), so 9:00 stays 9:00
  across a daylight saving change (AIOS_FUTURE_ROADMAP.md, task 12: "wall-clock deadlines are stored with the
  timezone"). A clock time said without am or pm is read by a fixed convention, not guessed per person: 7 to 11 are
  in the morning, 12 is noon, 1 to 6 are in the afternoon or evening, 0 and 13 to 23 are 24-hour times; the preview
  always says AM or PM, so a wrong reading is rejected before anything is kept.
- **The download trigger** polls the Downloads folder (``DownloadWatch``) while one is set: a file counts as a
  finished download when it was not there finished when watching began, is not hidden, is not a browser's partial
  file (.part, .crdownload, .download, .partial) and has no partial file beside it (Firefox keeps an empty
  placeholder under the final name while the .part file grows), and its size and modification time did not change
  between two polls. Its name is said once; the trigger is then done. A download that finished while Voice OS was off
  (modified after the trigger was made) is named once at the next start, and the trigger is then done too.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any

from voice_os.paths import SET_ASIDE_KEEP, prune_set_aside, set_aside, write_private
from voice_os.authgate import require

SAY, RUN = "say", "run"
ONCE, AFTER, DAILY, WEEKDAYS, EVENT = "once", "after", "daily", "weekdays", "event"
DOWNLOAD = "download"
KINDS = frozenset({ONCE, AFTER, DAILY, WEEKDAYS, EVENT})
FORMAT = 1
# At most this many schedules on at a time, and this many kept in the file (finished ones are dropped first).
MAX_SCHEDULES = 20
KEEP = 50
MAX_WHAT = 200
# Ids are never given twice (ScheduleBook.add), up to this one; then the lowest free one.
MAX_ID = 999999
MAX_AHEAD = timedelta(days=7)
# A due schedule held back by a command, a question or Pause still runs this long after its time, never later.
GRACE_SECONDS = 600.0
# How often the window checks the schedules and polls Downloads while a trigger waits.
TICK_SECONDS = 5.0
# At start, a file in Downloads changed this recently may still be written: the watch decides when it is finished.
SETTLED_SECONDS = 2 * TICK_SECONDS
# At most this many names said at once; then how many more.
MAX_NAMES = 3
PARTIAL = (".part", ".crdownload", ".download", ".partial")
# Words that answer a question or stop Voice OS: a schedule never says them for you.
ANSWERS = frozenset({"approve", "approve step", "approve submit", "reject", "reject step", "yes", "yeah", "yep", "no",
                     "nope", "correct", "stop", "cancel", "cancel everything"})
WINDOW_ONLY = "Schedules are kept by the Voice OS window, which runs them. Say this there."
ASK_WHEN = "Say when, such as remind me in 20 minutes to stretch, or every weekday at 9 read my notes."
NESTED = "A schedule cannot set up another schedule."
TOO_FAR = "I keep schedules for at most 7 days ahead."
# How a capability that acts on whatever the screen shows then works: a click, keys or an on-screen option. Nobody may
# be there when a schedule runs, so a schedule never does one (ActorSchedules._offer and _fire).
SCREEN_METHODS = frozenset({"click", "keys", "atspi"})
ON_SCREEN = ("I will not schedule that: it clicks, presses keys or picks on whatever the screen shows at that time, and "
             "nobody may be there to see it. Say it when you are here.")
# What a schedule's last run did (Schedule.outcome): it ran and was verified, it failed, it was refused before anything
# ran, it asked and waits for your approve, and what became of that question; or Stop or Quit, during a run due with
# it, kept it from running.
RAN, FAILED, REFUSED, ASKED = "ran", "failed", "refused", "asked"
APPROVED, EXPIRED, REJECTED, DROPPED, STOPPED = "approved", "expired", "rejected", "dropped", "stopped"
OUTCOMES = frozenset({"", RAN, FAILED, REFUSED, ASKED, APPROVED, EXPIRED, REJECTED, DROPPED, STOPPED})
NO_MATCH = "No schedule matches that. Say what is scheduled to hear them."
# Grammar phrases (voice_os.parse.command_phrases): every word is in the small speech model.
PHRASES = (
    "remind me in twenty minutes to stretch",
    "remind me in ten minutes to stretch",
    "every weekday at nine read my notes",
    "every day at nine read my notes",
    "when my download finishes tell me",
    "tell me when my download finishes",
    "what is scheduled",
    "cancel all reminders",
    "cancel all schedules",
    "cancel the nine o clock reminder",
    "cancel schedule one",
    "cancel schedule two",
    "cancel schedule three",
)
LIST_PHRASES = frozenset({"what is scheduled", "what's scheduled", "what is on the schedule", "list the schedules",
                          "list my schedules", "what schedules are set", "what are my schedules"})
CANCEL_ALL = frozenset({"cancel all reminders", "cancel all schedules", "cancel all my reminders",
                        "cancel all the reminders", "cancel all my schedules", "cancel everything scheduled",
                        "cancel my reminders", "cancel the reminders", "cancel my schedules", "cancel the schedules"})


@dataclass(frozen=True)
class When:
    """When a schedule runs. ``at``: the moment for once and after a delay (ISO 8601 with its UTC offset), the local
    time "HH:MM" for every day and every weekday. ``seconds``: the delay that was said. ``event``: DOWNLOAD."""

    kind: str
    at: str = ""
    seconds: int = 0
    event: str = ""


@dataclass
class Schedule:
    """``capability`` and ``tier``: what a command's words planned to when the schedule was approved (the preview said
    that tier), which its run must still be (ActorSchedules._fire); "" and 0 for a reminder. ``outcome``: what its last
    run did (``OUTCOMES``), "" before it ran."""

    id: str
    action: str
    what: str
    when: When
    created_at: str
    last_run: str = ""
    next_run: str = ""
    enabled: bool = True
    capability: str = ""
    tier: int = 0
    outcome: str = ""


@dataclass(frozen=True)
class Request:
    """What the words asked for, before it is checked and asked: ``remind`` when they said "remind me" (the words are
    only said); otherwise ``what`` is a phrase to check with the planner. ``what`` is "" for the download trigger."""

    what: str
    when: When
    remind: bool


@dataclass(frozen=True)
class Action:
    """A schedule step as the registry describes a capability: its name in the audit log, its risk tier, whether doing
    it twice is harmless, and the check of what it did against the file on disk (never against what was said). Making
    or cancelling a schedule changes only Voice OS's own file, which "cancel" undoes: tier 1."""

    name: str
    tier: int
    idempotent: bool
    verify: Callable[[Path, list[str]], tuple[bool, str]]


class Clock:
    """Wall time for schedules. ``zone``: a fixed zone (tests), or None for this computer's zone rules; ``now``: where
    the current moment comes from (tests move a fake one)."""

    def __init__(self, zone: tzinfo | None = None, now: Callable[[], datetime] | None = None) -> None:
        self.zone = zone
        self._now = now

    def now(self) -> datetime:
        return self.local(self._now() if self._now is not None else datetime.now(timezone.utc))

    def local(self, moment: datetime) -> datetime:
        return moment.astimezone(self.zone) if self.zone is not None else moment.astimezone()

    def at(self, day: date, hour: int, minute: int) -> datetime:
        """That local wall time on that day, with the offset in force then (a naive time is read with the zone
        rules by datetime.astimezone)."""
        naive = datetime(day.year, day.month, day.day, hour, minute)
        return naive.replace(tzinfo=self.zone) if self.zone is not None else naive.astimezone()


# Time and duration words.

_UNITS = {"second": 1, "seconds": 1, "minute": 60, "minutes": 60, "hour": 3600, "hours": 3600, "day": 86400,
          "days": 86400}
_AMOUNT = r"(?P<amount>[a-z0-9 ]+?)"
_UNIT = r"(?P<unit>seconds?|minutes?|hours?|days?)"
_EVERY = r"(?P<every>every day|each day|daily|every weekday|each weekday|on weekdays|weekdays)"
_EVERY_KIND = {"every day": DAILY, "each day": DAILY, "daily": DAILY, "every weekday": WEEKDAYS,
               "each weekday": WEEKDAYS, "on weekdays": WEEKDAYS, "weekdays": WEEKDAYS}
_LINK = r"(?:to|that|about)"
_REMIND_IN = re.compile(rf"^remind me in {_AMOUNT} {_UNIT} {_LINK} (?P<note>.+)$")
_REMIND_TO = re.compile(rf"^remind me {_LINK} (?P<rest>.+)$")
_DELAY = re.compile(rf"^{_AMOUNT} {_UNIT}$")
_REMIND_AT = re.compile(rf"^remind me (?:(?P<day>today|tomorrow|tonight) )?(?:{_EVERY} )?at (?P<time>.+?) "
                        rf"(?:(?P<day2>today|tomorrow|tonight) )?{_LINK} (?P<note>.+)$")
_IN_DO = re.compile(rf"^in {_AMOUNT} {_UNIT} (?P<what>.+)$")
_AT_DO = re.compile(r"^(?:(?P<day>today|tomorrow|tonight) )?at (?P<rest>.+)$")
_EVERY_DO = re.compile(rf"^{_EVERY} at (?P<rest>.+)$")
_DOWNLOAD = (r"(?:my|the) (?:next )?download (?:finishes|is finished|is done|completes|is complete|ends)")
_WHEN_DOWNLOAD = re.compile(rf"^(?:when|once) {_DOWNLOAD},? (?:tell me|let me know|remind me|say so|tell me its name)$"
                            rf"|^(?:tell me|let me know|remind me) when {_DOWNLOAD}$")
_REMINDER_WORDS = re.compile(r"^remind me (?:to |that |about )?(?P<note>.+)$")
_CANCEL_NUMBER = re.compile(r"^cancel (?:schedule|reminder|number) (?:number )?(?P<number>[a-z0-9 ]+)$")
_CANCEL_NAMED = re.compile(r"^cancel (?:the |my )?(?P<what>.+?) (?:reminder|schedule|trigger)$")
_CANCEL_ABOUT = re.compile(r"^cancel (?:the |my )?(?:reminder|schedule) (?:to|about|for|at|that) (?P<what>.+)$")
_CANCEL_ONE = frozenset({"cancel the reminder", "cancel my reminder", "cancel the schedule", "cancel my schedule"})
_MORNING = (("in", "the", "morning"), ("a", "m"), ("am",), ("a.m",))
_EVENING = (("in", "the", "afternoon"), ("in", "the", "evening"), ("at", "night"), ("tonight",), ("p", "m"), ("pm",),
            ("p.m",))
_CLOCKS = (("o", "clock"), ("o'clock",), ("oclock",))
# Words that begin "in <unit>" with no amount: an article or a pointer before an ordinal ("in the second tab").
_NO_QUANTITY = frozenset({"the", "this", "that", "next", "last", "my", "your", "its", "first", "second", "third"})
_FILLER = frozenset({"the", "my", "a", "an", "to", "for", "at", "about", "that", "on", "of"})


def _number(words: str) -> int | None:
    from voice_os.controls import spoken_number

    return spoken_number(words)


def clock_time(tokens: list[str]) -> tuple[int, int, bool] | None:
    """(hour 0-23, minute, whether am or pm was said) when all of ``tokens`` say a clock time: "nine", "nine thirty
    pm", "nine o clock", "9:30", "21:00", "noon", "half past" is not one. A time without am or pm follows the
    convention in the module notes."""
    words = list(tokens)
    if words in (["noon"], ["midday"]):
        return 12, 0, True
    if words == ["midnight"]:
        return 0, 0, True
    meridiem = ""
    for ending, said in ((_MORNING, "am"), (_EVENING, "pm")):
        for tail in ending:
            if len(words) > len(tail) and tuple(words[-len(tail):]) == tail:
                words, meridiem = words[: -len(tail)], said
                break
        if meridiem:
            break
    if len(words) == 1 and re.fullmatch(r"\d{1,2}(?:am|pm)", words[0]):
        words, meridiem = [words[0][:-2]], words[0][-2:]
    o_clock = False
    for tail in _CLOCKS:
        if len(words) > len(tail) and tuple(words[-len(tail):]) == tail:
            words, o_clock = words[: -len(tail)], True
            break
    if not words:
        return None
    colon = re.fullmatch(r"(\d{1,2}):(\d{2})", words[0])
    if colon is not None:
        if len(words) != 1 or o_clock:
            return None
        hour, minute = int(colon.group(1)), int(colon.group(2))
        twenty_four = len(colon.group(1)) == 2 and colon.group(1).startswith("0")
    else:
        # "a", "an", "to" and "too" are numbers to spoken_number ("skip ahead to minutes"), never an hour here.
        first = None if words[0] in {"a", "an", "to", "too"} else _number(words[0])
        if first is None or (not words[0].isdigit() and first > 23):
            return None
        found = _minute(words[1:])
        if found is None or (o_clock and len(words) > 1):
            return None
        hour, minute = first, found
        twenty_four = len(words[0]) == 2 and words[0].startswith("0")
    if minute > 59:
        return None
    if meridiem:
        if not 1 <= hour <= 12:
            return None
        return hour % 12 + (12 if meridiem == "pm" else 0), minute, True
    if hour > 23:
        return None
    if not twenty_four and 1 <= hour <= 6:
        hour += 12
    return hour, minute, False


def _minute(words: list[str]) -> int | None:
    """The minutes after the hour: none (0), "oh five" (5), "thirty", "forty five"."""
    if not words:
        return 0
    if words[0] in {"oh", "o", "zero"}:
        if len(words) != 2:
            return None
        found = _number(words[1])
        return found if found is not None and 0 <= found <= 9 and words[1] not in {"a", "an", "to", "too"} else None
    found = _number(" ".join(words))
    return found if found is not None and 10 <= found <= 59 else None


def _delay(amount: str, unit: str) -> int | None:
    amount = amount.strip()
    if amount in {"a", "an"}:
        number: float | None = 1
    elif amount in {"half a", "half an"}:
        number = 0.5
    else:
        number = _number(amount)
    if number is None or number <= 0:
        return None
    return int(number * _UNITS[unit])


def _split_time(rest: str) -> tuple[tuple[int, int, bool], str, str] | None:
    """The clock time at the start of ``rest``, the day word after it ("today", "tomorrow", "tonight" or ""), and the
    phrase after them: the longest leading words that read as a time."""
    tokens = rest.split()
    for count in range(min(6, len(tokens) - 1), 0, -1):
        found = clock_time(tokens[:count])
        if found is None:
            continue
        tail = tokens[count:]
        day = ""
        if tail and tail[0] in {"today", "tomorrow", "tonight"} and len(tail) > 1:
            day, tail = tail[0], tail[1:]
        return found, day, " ".join(tail)
    return None


def _clean(text: str) -> str:
    words = " ".join(text.split()).strip(" .?!")
    if words.startswith("please "):
        words = words[7:]
    if words.endswith(" please"):
        words = words[:-7]
    return words


def understand(text: str, clock: Clock) -> Request | str | None:
    """What schedule the words ask for; a sentence to say when they ask for one that cannot be made (no time that can
    be read, too far ahead, a schedule inside a schedule); None when they are not about schedules."""
    words = _clean(text)
    now = clock.now()
    if _WHEN_DOWNLOAD.match(words):
        return Request("", When(EVENT, event=DOWNLOAD), True)
    found = _REMIND_IN.match(words)
    if found:
        return _after(found.group("amount"), found.group("unit"), found.group("note"), True, now)
    found = _REMIND_AT.match(words)
    if found:
        time = clock_time(found.group("time").split())
        if time is None:
            return ASK_WHEN
        day = found.group("day") or found.group("day2") or ""
        return _at(time, day, found.group("every") or "", found.group("note"), True, now, clock)
    found = _REMIND_TO.match(words)
    if found:
        return _remind_to(found.group("rest"), now, clock)
    if words.startswith("remind me "):
        return ASK_WHEN
    found = _IN_DO.match(words)
    if found:
        if found.group("amount").split()[0] in _NO_QUANTITY:
            # "in the second tab click save", "in the next minute view …": no amount at all, so a command, not a
            # schedule (the planner gets it). An amount that cannot be read ("a few", "some") is still asked for.
            return None
        return _task(found.group("what"), clock) or _after(found.group("amount"), found.group("unit"),
                                                          found.group("what"), False, now)
    found = _AT_DO.match(words) or _EVERY_DO.match(words)
    if found:
        split = _split_time(found.group("rest"))
        if split is None or not split[2]:
            return None
        time, day_after, what = split
        groups = found.groupdict()
        day = groups.get("day") or day_after
        nested = _task(what, clock)
        if nested is not None:
            return nested
        reminder = _REMINDER_WORDS.match(what)
        return _at(time, day, groups.get("every") or "", reminder.group("note") if reminder else what,
                   reminder is not None, now, clock)
    return None


def _remind_to(rest: str, now: datetime, clock: Clock) -> Request | str:
    """"remind me to <note> in <delay>" or "… at <time>": the last "in" or "at" that a delay or a clock time follows
    ends the note, so the note keeps its own ("look in the box in ten minutes"); a day ("tomorrow") or a repeat
    ("every weekday") just before "at" belongs to the time."""
    for joint in (" in ", " at "):
        parts = rest.split(joint)
        for cut in range(len(parts) - 1, 0, -1):
            note, tail = joint.join(parts[:cut]), joint.join(parts[cut:])
            if joint == " in ":
                delay = _DELAY.match(tail)
                if delay is not None and _delay(delay.group("amount"), delay.group("unit")) is not None:
                    return _after(delay.group("amount"), delay.group("unit"), note, True, now)
                continue
            tokens = tail.split()
            day = tokens.pop() if len(tokens) > 1 and tokens[-1] in {"today", "tomorrow", "tonight"} else ""
            time = clock_time(tokens)
            if time is None:
                continue
            every = next((phrase for phrase in _EVERY_KIND if note.endswith(f" {phrase}")), "")
            note = note[: len(note) - len(every)].strip() if every else note
            for word in ("today", "tomorrow", "tonight"):
                if not every and not day and note.endswith(f" {word}"):
                    note, day = note[: -len(word) - 1], word
            return _at(time, day, every, note, True, now, clock)
    return ASK_WHEN


def _task(what: str, clock: Clock) -> str | None:
    """NESTED when ``what`` is itself a schedule; None otherwise."""
    inner = understand(what, clock)
    return NESTED if isinstance(inner, Request) else None


def _after(amount: str, unit: str, what: str, remind: bool, now: datetime) -> Request | str:
    seconds = _delay(amount, unit)
    if seconds is None:
        return ASK_WHEN
    if timedelta(seconds=seconds) > MAX_AHEAD:
        return TOO_FAR
    return Request(_note(what), When(AFTER, _iso(now + timedelta(seconds=seconds)), seconds), remind)


def _at(time: tuple[int, int, bool], day: str, every: str, what: str, remind: bool, now: datetime,
        clock: Clock) -> Request | str:
    hour, minute, said = time
    if day == "tonight" and not said and hour < 12:
        hour += 12
    if every:
        return Request(_note(what), When(_EVERY_KIND[every], f"{hour:02d}:{minute:02d}"), remind)
    today = clock.local(now).date()
    moment = clock.at(today, hour, minute)
    if day == "tomorrow":
        moment = clock.at(today + timedelta(days=1), hour, minute)
    elif moment <= now:
        if day in {"today", "tonight"}:
            return "That time has already passed today."
        moment = clock.at(today + timedelta(days=1), hour, minute)
    return Request(_note(what), When(ONCE, _iso(moment)), remind)


def _note(what: str) -> str:
    return " ".join(what.split())[:MAX_WHAT]


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _moment(text: str) -> datetime | None:
    try:
        found = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return found if found.tzinfo is not None else None


def next_after(when: When, after: datetime, clock: Clock) -> datetime | None:
    """The first time ``when`` comes after ``after``; None for an event, or a single time already past."""
    if when.kind in (ONCE, AFTER):
        moment = _moment(when.at)
        return moment if moment is not None and moment > after else None
    if when.kind not in (DAILY, WEEKDAYS):
        return None
    hour, minute = int(when.at[:2]), int(when.at[3:])
    day = clock.local(after).date()
    for _ in range(9):
        candidate = clock.at(day, hour, minute)
        if candidate > after and (when.kind == DAILY or day.weekday() < 5):
            return candidate
        day += timedelta(days=1)
    return None


# Speech.

def _clock_words(moment: datetime) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def _day(moment: datetime, now: datetime, clock: Clock) -> str:
    days = (clock.local(moment).date() - clock.local(now).date()).days
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    if days == -1:
        return "yesterday"
    local = clock.local(moment)
    if abs(days) <= 6:
        return f"on {local.strftime('%A')}"
    return f"on {local.strftime('%A, %B')} {local.day}"


def _day_at(moment: datetime, now: datetime, clock: Clock) -> str:
    return f"{_day(moment, now, clock)} at {_clock_words(clock.local(moment))}"


def _hhmm(text: str) -> str:
    hour, minute = int(text[:2]), int(text[3:])
    return _clock_words(datetime(2000, 1, 1, hour, minute))


def duration(seconds: int) -> str:
    for size, name in ((86400, "day"), (3600, "hour"), (60, "minute"), (1, "second")):
        if seconds >= size and seconds % size == 0:
            count = seconds // size
            return f"{count} {name}{'s' if count != 1 else ''}"
    return f"{seconds} seconds"


def doing(schedule: Schedule) -> str:
    """What the schedule does, in words."""
    if schedule.when.kind == EVENT:
        return "tell you when your download finishes"
    return f"remind you: {schedule.what}" if schedule.action == SAY else f"run: {schedule.what}"


def timing(schedule: Schedule, now: datetime, clock: Clock, upcoming: bool = True) -> str:
    """When it runs, in words: "today at 2:52 PM", "every weekday at 9:00 AM, the next one tomorrow"."""
    when = schedule.when
    if when.kind in (ONCE, AFTER):
        moment = _moment(when.at)
        return _day_at(moment, now, clock) if moment is not None else ""
    if when.kind in (DAILY, WEEKDAYS):
        line = f"{'every day' if when.kind == DAILY else 'every weekday'} at {_hhmm(when.at)}"
        following = _moment(schedule.next_run)
        if upcoming and following is not None:
            line += f", the next one {_day(following, now, clock)}"
        return line
    return ""


def item(schedule: Schedule, now: datetime, clock: Clock, upcoming: bool = True) -> str:
    when = timing(schedule, now, clock, upcoming)
    return f"{doing(schedule)}, {when}" if when else doing(schedule)


def preview(request: Request, action: str, tier: int, now: datetime, clock: Clock, folder: str) -> str:
    """Exactly what will run and when, said before "Say approve to schedule it"."""
    when = request.when
    if when.kind == EVENT:
        return f"When your next download in {folder} finishes, I would tell you its name."
    if when.kind in (ONCE, AFTER):
        moment = _moment(when.at) or now
        head = f"At {_clock_words(clock.local(moment))} {_day(moment, now, clock)}"
        if when.kind == AFTER:
            head += f", in {duration(when.seconds)}"
    else:
        first = next_after(when, now, clock) or now
        every = "Every day" if when.kind == DAILY else "Every weekday"
        head = f"{every} at {_hhmm(when.at)}, starting {_day(first, now, clock)}"
    if action == RUN:
        if tier >= 3:
            ask = " It will ask you to say approve submit each time, before it runs."
        elif tier == 2:
            ask = " It will ask you to say approve each time, before it runs."
        else:
            ask = " It runs without asking, as when you say it."
        return f"{head}, I would run: {request.what}.{ask}"
    line = f"{head}, I would remind you: {request.what}."
    if not request.remind:
        line += " That is not a command I know, so it would only be said."
    return line


# The file.

def _verify_created(path: Path, ids: list[str]) -> tuple[bool, str]:
    kept = {schedule.id for schedule in _read(path)[0] if schedule.enabled}
    missing = [number for number in ids if number not in kept]
    if missing:
        return False, f"{path.name} does not hold schedule {' '.join(missing)}"
    return True, f"{path.name} holds schedule {' '.join(ids)}"


def _verify_cancelled(path: Path, ids: list[str]) -> tuple[bool, str]:
    kept = {schedule.id for schedule in _read(path)[0]}
    left = [number for number in ids if number in kept]
    if left:
        return False, f"{path.name} still holds schedule {' '.join(left)}"
    return True, f"{path.name} no longer holds schedule {' '.join(ids)}"


CREATE = Action("create_schedule", 1, False, _verify_created)
CANCEL = Action("cancel_schedule", 1, True, _verify_cancelled)
# The audit row of a schedule's run, and of what became of its question (ActorSchedules._record).
FIRED = "run_schedule"


def _read(path: Path) -> tuple[list[Schedule], str]:
    """The schedules in the file, and "" or why it could not be read."""
    items, _last, why = _load(path)
    return items, why


def _load(path: Path) -> tuple[list[Schedule], int, str]:
    """The schedules in the file, the highest id it ever gave ("last_id"; a file from before it was kept has its
    highest id), and "" or why it could not be read."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return [], 0, ""
    except OSError as error:
        return [], 0, str(error.strerror or error)
    try:
        raw = json.loads(text)
        if not isinstance(raw, dict) or raw.get("format") != FORMAT or not isinstance(raw.get("schedules"), list):
            raise ValueError("not a schedule file")
        items = [_schedule(entry) for entry in raw["schedules"]]
        last = raw.get("last_id", 0)
        if type(last) is not int or not 0 <= last <= MAX_ID:
            # Only bookkeeping: the highest id kept still keeps ids from being given twice.
            last = 0
        return items, max([last, *(int(item.id) for item in items)]), ""
    except (ValueError, TypeError, KeyError) as error:
        return [], 0, str(error) or "it is not a schedule file"


def _schedule(entry: Any) -> Schedule:
    """One schedule from the file, checked field by field: a file edited by hand cannot add a kind of schedule."""
    if not isinstance(entry, dict) or not isinstance(entry.get("when"), dict):
        raise ValueError("a schedule is not an object")
    when = When(**{key: entry["when"][key] for key in ("kind", "at", "seconds", "event")})
    # A file written before schedules kept their capability has none: such a command is refused when it falls due.
    schedule = Schedule(str(entry["id"]), entry["action"], entry["what"], when, entry["created_at"],
                        entry["last_run"], entry["next_run"], entry["enabled"], entry.get("capability", ""),
                        entry.get("tier", 0), entry.get("outcome", ""))
    texts = (schedule.action, schedule.what, when.kind, when.at, when.event, schedule.created_at, schedule.last_run,
             schedule.next_run, schedule.capability, schedule.outcome)
    if (not re.fullmatch(r"[1-9]\d{0,5}", schedule.id) or not all(isinstance(value, str) for value in texts)
            or not isinstance(when.seconds, int) or not isinstance(schedule.enabled, bool)
            or schedule.action not in (SAY, RUN) or when.kind not in KINDS or len(schedule.what) > MAX_WHAT
            or "\n" in schedule.what or type(schedule.tier) is not int or schedule.tier not in range(4)
            or schedule.outcome not in OUTCOMES or (schedule.action == SAY and (schedule.capability or schedule.tier))):
        raise ValueError(f"schedule {schedule.id} is not valid")
    if when.kind == EVENT:
        ok = when.event == DOWNLOAD and schedule.action == SAY and not when.at
    elif when.kind in (DAILY, WEEKDAYS):
        ok = re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", when.at) is not None and not when.event
    else:
        ok = _moment(when.at) is not None and not when.event
    for moment in (schedule.created_at, schedule.last_run, schedule.next_run):
        ok = ok and (moment == "" or _moment(moment) is not None)
    if not ok or not schedule.what and when.kind != EVENT:
        raise ValueError(f"schedule {schedule.id} is not valid")
    return schedule


class ScheduleBook:
    """The schedules of state/schedules.json, kept in memory and written whole on every change.

    ``persist`` False (read-only and dry-run mode, voice_os.policy.persists): the file is read and never written, set
    aside or pruned; a change (a schedule moved on at start) lives in memory for the session."""

    def __init__(self, path: Path, clock: Clock, *, persist: bool = True) -> None:
        self.path = path
        self.clock = clock
        self.persist = persist
        self.problem = ""
        self.lock = threading.RLock()
        if persist:
            # Copies of a damaged file set aside earlier: the newest paths.SET_ASIDE_KEEP, whatever their age.
            prune_set_aside(path)
        self.items, self.last_id, why = _load(path)
        if why and not persist:
            self.problem = (f"I could not read the schedules in {path.name} ({why}). This session changes no files, "
                            "so I left it as it is and keep no schedules.")
        elif why:
            try:
                aside = set_aside(path)
            except OSError:
                self.problem = (f"I could not read the schedules in {path.name} ({why}), and could not set the file "
                                f"aside, so none are kept until it is fixed.")
            else:
                self.problem = (f"I could not read the schedules in {path.name}, so I set the file aside as "
                                f"{aside.name} and started with none. I keep the last {SET_ASIDE_KEEP} such copies.")

    def save(self) -> None:
        if not self.persist:
            return
        with self.lock:
            text = json.dumps({"format": FORMAT, "last_id": self.last_id,
                               "schedules": [asdict(item) for item in self.items]}, indent=1)
        write_private(self.path, text + "\n")

    def enabled(self) -> list[Schedule]:
        with self.lock:
            return [item for item in self.items if item.enabled]

    def add(self, request: Request, action: str, capability: str = "", tier: int = 0) -> Schedule:
        now = self.clock.now()
        when = request.when
        if when.kind in (DAILY, WEEKDAYS):
            first = next_after(when, now, self.clock)
            following = _iso(first) if first is not None else ""
        else:
            following = when.at
        with self.lock:
            # Never a number given before, though that schedule was cancelled: "cancel schedule 2" and the audit rows
            # that name one mean that one only.
            used = {int(item.id) for item in self.items}
            number = self.last_id + 1 if self.last_id < MAX_ID else min(set(range(1, MAX_ID + 1)) - used)
            schedule = Schedule(str(number), action, request.what, when, _iso(now), "", following, True, capability,
                                tier)
            before, last = list(self.items), self.last_id
            self.last_id = max(self.last_id, number)
            self.items.append(schedule)
            done = [item for item in self.items if not item.enabled]
            while len(self.items) > KEEP and done:
                self.items.remove(done.pop(0))
            try:
                self.save()
            except OSError:
                # Not on disk, so not kept: what is said and what the file holds stay the same.
                self.items, self.last_id = before, last
                raise
        return schedule

    def remove(self, ids: list[str]) -> None:
        with self.lock:
            before = self.items
            self.items = [item for item in self.items if item.id not in ids]
            try:
                self.save()
            except OSError:
                self.items = before
                raise


@dataclass
class Due:
    """What one check found: schedules to run now, and lines about what was missed."""

    run: list[Schedule] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)


class DownloadWatch:
    """New finished downloads in one folder, by polling (see the module notes)."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.known: dict[str, tuple[int, float]] = {}
        self.last: dict[str, tuple[int, float]] = {}
        self.watching = False

    def _entries(self) -> dict[str, tuple[int, float]]:
        found: dict[str, tuple[int, float]] = {}
        partial: set[str] = set()
        try:
            entries = list(self.folder.iterdir())
        except OSError:
            return found
        for entry in entries:
            name = entry.name
            if name.endswith(PARTIAL):
                partial.add(name.rsplit(".", 1)[0])
                continue
            if name.startswith("."):
                continue
            try:
                status = entry.lstat()
            except OSError:
                continue
            if entry.is_symlink() or not entry.is_file():
                continue
            found[name] = (status.st_size, status.st_mtime)
        return {name: sized for name, sized in found.items() if name not in partial}

    def begin(self) -> None:
        """What is there now, finished, is not new."""
        self.known = self._entries()
        self.last = {}
        self.watching = True

    def poll(self) -> list[str]:
        """Names that finished since the last poll, each once."""
        if not self.watching:
            return []
        now = self._entries()
        finished = sorted(name for name, sized in now.items()
                          if self.known.get(name) != sized and self.last.get(name) == sized)
        for name in finished:
            self.known[name] = now[name]
        self.last = {name: sized for name, sized in now.items() if self.known.get(name) != sized}
        return finished


class Scheduler:
    """The schedule book, its clock and the download watch; what is due, what was missed, and moving each on."""

    def __init__(self, book: ScheduleBook, downloads: Path) -> None:
        self.book = book
        self.clock = book.clock
        self.watch = DownloadWatch(downloads)
        self.finished: list[str] = []
        self.report = " ".join(line for line in (self._missed_at_start(), self._arrived_at_start()) if line)
        if self._triggers() and not self.watch.watching:
            self.watch.begin()

    def _triggers(self) -> list[Schedule]:
        return [item for item in self.book.enabled() if item.when.kind == EVENT and item.when.event == DOWNLOAD]

    def _missed_at_start(self) -> str:
        """Runs that fell due while Voice OS was off: said, never run; each schedule moves on."""
        now = self.clock.now()
        parts: list[str] = []
        with self.book.lock:
            for schedule in self.book.enabled():
                moment = _moment(schedule.next_run)
                if moment is None or moment > now:
                    continue
                parts.append(self._skip(schedule, moment, now))
        if not parts:
            return ""
        self.book.save()
        return f"While Voice OS was off, these did not run and will not run late: {'; '.join(parts)}."

    def _arrived_at_start(self) -> str:
        """Downloads that finished while Voice OS was off with a trigger set: modified after the trigger was made, no
        partial file beside them, and unchanged for ``SETTLED_SECONDS`` (the poll's "size did not change" rule, read
        from the file's own time). Named once at start, and the trigger is then done, as when one finishes while it
        runs. A file changed more recently may still be written: the watch, begun after this, takes it as new."""
        triggers = self._triggers()
        moments = [moment for item in triggers if (moment := _moment(item.created_at)) is not None]
        if not moments:
            return ""
        since, settled = min(moments).timestamp(), time.time() - SETTLED_SECONDS
        entries = self.watch._entries()
        names = sorted(name for name, (_size, modified) in entries.items() if since < modified <= settled)
        if not names:
            self.watch.begin()
            for name, (_size, modified) in entries.items():
                if modified > max(since, settled):
                    self.watch.known.pop(name, None)
            return ""
        now = _iso(self.clock.now())
        with self.book.lock:
            for trigger in triggers:
                trigger.enabled, trigger.last_run = False, now
        self.book.save()
        return f"While Voice OS was off, {said_names(names)}."

    def _skip(self, schedule: Schedule, first: datetime, now: datetime) -> str:
        """Move a schedule past runs that did not happen; what to say about them."""
        if schedule.when.kind in (ONCE, AFTER):
            schedule.enabled, schedule.next_run = False, ""
            return f"{doing(schedule)}, {_day_at(first, now, self.clock)}"
        count, following = 1, next_after(schedule.when, first, self.clock)
        while following is not None and following <= now and count < 1000:
            count += 1
            following = next_after(schedule.when, following, self.clock)
        schedule.next_run = _iso(following) if following is not None else ""
        if count == 1:
            return f"{doing(schedule)}, {_day_at(first, now, self.clock)}"
        return f"{doing(schedule)}, {count} times"

    def pending(self) -> bool:
        """Whether anything waits to be said or run now (also polls Downloads while a trigger is set)."""
        with self.book.lock:
            if self._triggers():
                self.finished.extend(self.watch.poll())
        now = self.clock.now()
        due = any((moment := _moment(item.next_run)) is not None and moment <= now for item in self.book.enabled())
        return bool(self.report or due or (self.finished and self._triggers()))

    def due(self) -> Due:
        """What runs now, in time order; what was held back past the grace time is moved on and reported instead."""
        now = self.clock.now()
        found = Due()
        skipped: list[str] = []
        with self.book.lock:
            timed = [(moment, item) for item in self.book.enabled()
                     if (moment := _moment(item.next_run)) is not None and moment <= now]
            for moment, schedule in sorted(timed, key=lambda pair: pair[0]):
                if (now - moment).total_seconds() > GRACE_SECONDS:
                    skipped.append(self._skip(schedule, moment, now))
                else:
                    found.run.append(schedule)
        if skipped:
            self.book.save()
            found.missed.append(f"Missed, not run late: {'; '.join(skipped)}.")
        return found

    def ran(self, schedule: Schedule) -> None:
        """Mark a schedule as started now, before it runs: a crash while it runs never runs it twice, and a run is never
        late. What the run did is written after it (``record``); until then its outcome is ""."""
        now = self.clock.now()
        with self.book.lock:
            schedule.last_run = _iso(now)
            schedule.outcome = ""
            following = next_after(schedule.when, now, self.clock)
            if schedule.when.kind in (ONCE, AFTER) or following is None:
                schedule.enabled, schedule.next_run = False, ""
            else:
                schedule.next_run = _iso(following)
        self.book.save()

    def stopped(self, schedules: list[Schedule]) -> str:
        """Move on schedules that a Stop kept from running, as missed ones are; what to say about them."""
        now = self.clock.now()
        with self.book.lock:
            parts = [self._skip(item, _moment(item.next_run) or now, now) for item in schedules]
        self.book.save()
        return "; ".join(parts)

    def record(self, schedule: Schedule, outcome: str) -> None:
        """What the schedule's run did (or its question became), in the file."""
        with self.book.lock:
            schedule.outcome = outcome
        self.book.save()

    def downloads_done(self) -> str:
        """The line for finished downloads, when a trigger waits for them (each trigger is then done)."""
        now = _iso(self.clock.now())
        with self.book.lock:
            triggers = self._triggers()
            if not self.finished or not triggers:
                return ""
            names, self.finished = self.finished, []
            for trigger in triggers:
                trigger.enabled, trigger.last_run = False, now
            self.watch.watching = False
        self.book.save()
        return f"Your download finished: {', '.join(names)}."

    def add(self, request: Request, action: str, capability: str = "", tier: int = 0) -> Schedule:
        require("schedule", "schedules.Scheduler.add")
        with self.book.lock:
            schedule = self.book.add(request, action, capability, tier)
            if schedule.when.kind == EVENT and not self.watch.watching:
                self.watch.begin()
        return schedule

    def cancel(self, ids: list[str]) -> None:
        require("schedule", "schedules.Scheduler.cancel")
        with self.book.lock:
            self.book.remove(ids)
            if not self._triggers():
                self.watch.watching = False
                self.finished = []


def said_names(names: list[str]) -> str:
    """"your download finished: a.pdf", "your downloads finished: a, b, c and 2 more" (at most ``MAX_NAMES``)."""
    shown = ", ".join(names[:MAX_NAMES]) + (f" and {len(names) - MAX_NAMES} more" if len(names) > MAX_NAMES else "")
    return f"your download{'s' if len(names) > 1 else ''} finished: {shown}"


def matching(scheduler: Scheduler, words: str) -> list[Schedule]:
    """The schedules on that ``words`` describe: a clock time ("nine o clock"), "download", or words of what it does;
    no words at all ("cancel the reminder") means any."""
    tokens = [token for token in words.split() if token not in _FILLER]
    enabled = scheduler.book.enabled()
    if not tokens:
        return enabled
    time = clock_time(tokens)
    if time is not None:
        hour, minute, said = time
        return [item for item in enabled if _same_time(_hour_minute(item, scheduler.clock), hour, minute, said)]
    if tokens == ["download"]:
        return [item for item in enabled if item.when.kind == EVENT]
    return [item for item in enabled if set(tokens) <= set(item.what.split())]


def _hour_minute(schedule: Schedule, clock: Clock) -> tuple[int, int] | None:
    when = schedule.when
    if when.kind in (DAILY, WEEKDAYS):
        return int(when.at[:2]), int(when.at[3:])
    moment = _moment(when.at)
    if moment is None:
        return None
    local = clock.local(moment)
    return local.hour, local.minute


def _same_time(kept: tuple[int, int] | None, hour: int, minute: int, said: bool) -> bool:
    """The time a schedule is at is the one said: the same hour, or with no am or pm said, either half of the day."""
    if kept is None or kept[1] != minute:
        return False
    return kept[0] == hour if said else kept[0] % 12 == hour % 12


def cancel_request(text: str) -> tuple[str, str] | None:
    """("all", ""), ("number", n), ("words", description) for a cancel of schedules; None for other words."""
    words = _clean(text)
    if words in CANCEL_ALL:
        return "all", ""
    if words in _CANCEL_ONE:
        return "words", ""
    found = _CANCEL_NUMBER.match(words)
    if found:
        number = _number(found.group("number"))
        return ("number", str(number)) if number is not None else None
    found = _CANCEL_ABOUT.match(words) or _CANCEL_NAMED.match(words)
    if found:
        return "words", found.group("what")
    return None


def keep_ticking(tick: Callable[[], None], stop: threading.Event, seconds: float = TICK_SECONDS) -> None:
    """The window's schedule loop, on a daemon thread of Voice OS itself: ``tick`` every ``seconds`` until ``stop``
    is set. A tick that fails is logged and the next one comes."""
    while not stop.wait(seconds):
        try:
            tick()
        except Exception as error:
            print(f"schedules: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
