"""Layla: the assistant's name, how she introduces herself, and the settings you change by talking to her.

Ahmad named the assistant Layla on 2026-11-10. The Python package stays voice_os. She answers "who are you" with
her name, and two settings are spoken: her voice ("Layla's voice", "Ryan voice"; voice_os.speech) and hands-free
listening ("Layla, hands free on"). Hands-free goes through a switch: the window's own switch while the window runs
(voice_os.panel), so the choice is saved and the microphone opens or closes at once with the lamp showing it;
without the window, the saved setting alone (settings.json), read at the next start. Nothing here opens the
microphone itself.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from voice_os.lifecycle import load_settings, save_settings
from voice_os.speech import use_voice

NAME = "Layla"
INTRO = ("I'm Layla. Simple commands such as open firefox need no name; for anything else say my name first, as in "
         "Layla, search for robotics. Say stop to stop me, and approve or reject when I ask.")
_WHO = frozenset({"who are you", "what is your name", "what's your name", "whats your name", "what are you called",
                  "introduce yourself", "tell me your name"})
HANDS_FREE_ON = frozenset({
    "hands free on", "hands free mode on", "hands free mode", "turn on hands free", "turn hands free on",
    "turn on hands free mode", "start hands free", "go hands free", "enable hands free", "switch on hands free",
    "listen all the time", "always listen", "keep listening all the time",
})
HANDS_FREE_OFF = frozenset({
    "hands free off", "hands free mode off", "turn off hands free", "turn hands free off", "turn off hands free mode",
    "stop hands free", "disable hands free", "switch off hands free", "stop listening all the time",
})
_RYAN_VOICE = frozenset({"sound cloud voice", "use ryan", "ryan voice"})
# Said after her name, which push to talk drops first: "Layla, use your own voice".
_LAYLA_VOICE = frozenset({"amy voice", "use amy", "use layla", "female voice", "your own voice", "use your own voice"})
ON_SAID = ("Hands-free is on. Simple commands need no name; for anything else say Layla first. The microphone stays "
           "on and the lamp shows it. Say hands free off to stop.")
OFF_SAID = "Hands-free is off. Hold Space or click Start listening to talk to me."

# The switch: True turns hands-free listening on, False off; it says what happened.
Switch = Callable[[bool], str]


def saved_switch(path: Path, *, persist: bool = True) -> Switch:
    """Hands-free without the window: the choice is saved in ``path`` and takes effect at the next start. ``persist``
    False (read-only and dry-run mode, voice_os.policy.persists): nothing is saved, and the reply says so."""

    def switch(on: bool) -> str:
        if not persist:
            return "This session changes no files, so I did not save the hands-free setting."
        settings = load_settings(path)
        settings["hands_free"] = on
        save_settings(path, settings)
        return (ON_SAID if on else OFF_SAID) + " It applies when the window starts next."

    return switch


def spoken_setting(text: str, switch: Switch) -> str | None:
    """The reply to her name asked, a voice chosen or hands-free switched; None when ``text`` is none of these."""
    if text in _WHO:
        return INTRO
    if text in HANDS_FREE_ON or text in HANDS_FREE_OFF:
        return switch(text in HANDS_FREE_ON)
    if text in _RYAN_VOICE or text in _LAYLA_VOICE:
        return use_voice("ryan" if text in _RYAN_VOICE else "layla")
    return None


def is_setting(text: str) -> bool:
    """True when ``text`` is one of the spoken settings; nothing is switched or selected."""
    return text in _WHO or text in HANDS_FREE_ON or text in HANDS_FREE_OFF or text in _RYAN_VOICE or text in _LAYLA_VOICE


def phrases() -> tuple[str, ...]:
    """Every spoken setting, for the command grammar."""
    return tuple(sorted(_WHO | HANDS_FREE_ON | HANDS_FREE_OFF | _RYAN_VOICE | _LAYLA_VOICE))


__all__ = ["HANDS_FREE_OFF", "HANDS_FREE_ON", "INTRO", "NAME", "OFF_SAID", "ON_SAID", "Switch", "is_setting", "phrases",
           "saved_switch", "spoken_setting"]
