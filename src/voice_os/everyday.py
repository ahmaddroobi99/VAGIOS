"""Everyday questions and reminders: the time, the date, timers and "remind me in ten minutes to stretch".

Reminders live only in this Voice OS window's memory: they are not written to
disk or to the audit log (what you ask to be reminded of is yours), and they
are gone after a restart, which Voice OS says when you set one. At most
MAX_REMINDERS at a time, each at most MAX_SECONDS away. When one is due it is
spoken through the window (Actor.notify). "cancel the timers" drops them all;
Stop does not, because Stop ends what is running now, not what you planned.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

MAX_REMINDERS = 10
MAX_SECONDS = 24 * 60 * 60
TIME_PHRASES = frozenset({"what time is it", "what is the time", "tell me the time", "what's the time"})
DATE_PHRASES = frozenset({"what is the date", "what's the date", "what is today's date", "what day is it", "what is the date today"})
LIST_PHRASES = frozenset({"what timers are set", "what reminders are set", "list my reminders", "list my timers",
                          "what are my reminders", "what are my timers"})
CANCEL_PHRASES = frozenset({"cancel the timer", "cancel the timers", "cancel my timers", "cancel my reminders",
                            "cancel the reminder", "cancel the reminders", "cancel all timers"})
_UNITS = {"second": 1, "seconds": 1, "minute": 60, "minutes": 60, "hour": 3600, "hours": 3600}
_AMOUNT = r"(?P<amount>[a-z0-9 -]+?|an?|half an?)"
_UNIT = r"(?P<unit>seconds?|minutes?|hours?)"
_TIMER = re.compile(rf"^(?:set|start) (?:a |the )?timer (?:for )?{_AMOUNT} {_UNIT}$")
_REMIND_IN = re.compile(rf"^remind me in {_AMOUNT} {_UNIT} (?:to|that|about) (?P<note>.+)$")
_REMIND_TO = re.compile(rf"^remind me (?:to|that|about) (?P<note>.+?) in {_AMOUNT} {_UNIT}$")


def understood(text: str) -> bool:
    """Whether Reminders.handle answers ``text``, found without acting on it."""
    return (text in TIME_PHRASES or text in DATE_PHRASES or text in LIST_PHRASES or text in CANCEL_PHRASES
            or any(pattern.match(text) for pattern in (_TIMER, _REMIND_IN, _REMIND_TO)))


def clock_line(what: str, now: datetime | None = None) -> str:
    moment = now or datetime.now()
    if what == "time":
        return f"It is {moment.strftime('%I:%M %p').lstrip('0')}."
    return f"Today is {moment.strftime('%A, %B')} {moment.day}, {moment.year}."


def _seconds(amount: str, unit: str) -> int | None:
    from voice_os.controls import spoken_number

    amount = amount.strip()
    if amount in {"a", "an"}:
        number: float | None = 1
    elif amount in {"half a", "half an"}:
        number = 0.5
    else:
        number = spoken_number(amount)
    if number is None or number <= 0:
        return None
    return int(number * _UNITS[unit])


def _duration(seconds: int) -> str:
    for size, name in ((3600, "hour"), (60, "minute"), (1, "second")):
        if seconds >= size and seconds % size == 0:
            count = seconds // size
            return f"{count} {name}{'s' if count != 1 else ''}"
    return f"{seconds} seconds"


@dataclass
class Reminder:
    number: int
    due: float
    seconds: int
    note: str
    handle: Any


class Reminders:
    """Timers kept in memory. ``schedule(seconds, callback)`` returns a handle with ``cancel()``; tests pass a fake."""

    def __init__(self, notify: Callable[[str], None], schedule: Callable[[float, Callable[[], None]], Any] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.notify = notify
        self.schedule = schedule or _thread_timer
        self.clock = clock
        self.waiting: dict[int, Reminder] = {}
        self._next = 0
        self._lock = threading.Lock()

    def handle(self, text: str) -> str | None:
        """The answer when ``text`` is a time, date or reminder phrase; None otherwise."""
        if text in TIME_PHRASES:
            return clock_line("time")
        if text in DATE_PHRASES:
            return clock_line("date")
        if text in LIST_PHRASES:
            return self.listing()
        if text in CANCEL_PHRASES:
            return self.cancel_all()
        found = _TIMER.match(text)
        if found:
            return self.add(found.group("amount"), found.group("unit"), "")
        found = _REMIND_IN.match(text) or _REMIND_TO.match(text)
        if found:
            return self.add(found.group("amount"), found.group("unit"), found.group("note").strip())
        return None

    def add(self, amount: str, unit: str, note: str) -> str:
        seconds = _seconds(amount, unit)
        if seconds is None:
            return "Say how long, such as set a timer for ten minutes."
        if seconds > MAX_SECONDS:
            return "I keep reminders for at most a day."
        with self._lock:
            if len(self.waiting) >= MAX_REMINDERS:
                return f"I already keep {MAX_REMINDERS} reminders. Say cancel the timers first."
            self._next += 1
            number = self._next
            reminder = Reminder(number, self.clock() + seconds, seconds, note, None)
            self.waiting[number] = reminder
        reminder.handle = self.schedule(seconds, lambda: self._due(number))
        what = f"to {note}" if note else "for your timer"
        return f"I will remind you in {_duration(seconds)} {what}. Reminders are lost if Voice OS closes."

    def _due(self, number: int) -> None:
        with self._lock:
            reminder = self.waiting.pop(number, None)
        if reminder is None:
            return
        self.notify(f"Reminder: {reminder.note}." if reminder.note else f"Your {_duration(reminder.seconds)} timer is done.")

    def listing(self) -> str:
        with self._lock:
            items = sorted(self.waiting.values(), key=lambda item: item.due)
        if not items:
            return "No timers or reminders are set."
        now = self.clock()
        parts = []
        for item in items:
            left = max(0, int(item.due - now))
            minutes = max(1, round(left / 60)) if left >= 60 else 0
            when = f"in {minutes} minute{'s' if minutes != 1 else ''}" if minutes else f"in {left} seconds"
            parts.append(f"{item.note or 'a timer'} {when}")
        return "Set: " + "; ".join(parts) + "."

    def cancel_these(self, numbers: list[int]) -> str:
        """Cancel the timers ``numbers`` names that still wait (the approved "cancel all reminders", which named them;
        GATE-2 fix round 1, the auth review's L-2), with cancel_all's words; "" when none still waits."""
        with self._lock:
            items = [self.waiting.pop(number) for number in numbers if number in self.waiting]
        for item in items:
            cancel = getattr(item.handle, "cancel", None)
            if callable(cancel):
                cancel()
        if not items:
            return ""
        noun = "timer or reminder" if len(items) == 1 else "timers and reminders"
        return f"Cancelled {len(items)} {noun}."

    def cancel_all(self) -> str:
        with self._lock:
            items = list(self.waiting.values())
            self.waiting.clear()
        for item in items:
            cancel = getattr(item.handle, "cancel", None)
            if callable(cancel):
                cancel()
        if not items:
            return "No timers or reminders are set."
        noun = "timer or reminder" if len(items) == 1 else "timers and reminders"
        return f"Cancelled {len(items)} {noun}."


def _thread_timer(seconds: float, callback: Callable[[], None]) -> threading.Timer:
    timer = threading.Timer(seconds, callback)
    timer.daemon = True
    timer.start()
    return timer
