"""Speak commands with the local Piper voices and score what Voice OS hears.

Nothing is played or recorded. Piper writes the audio in memory, the small
Vosk model decodes it with the panel's own passes (``decode_hold``), and the
parser decides the command. Topics are spoken on a YouTube page too, to count
controls that steal ordinary words.

    .venv/bin/python scripts/voice_eval.py [samples] [phrase ...] [--fuzzy]

Phrases after the sample count limit the run to commands containing them
(searches, sentences and topics are then skipped).

``--fuzzy`` also applies the actor's "Did you mean …?" (voice_os.fuzzy) to each
command reading that no command took, with the actor's own rules: only a dead
end ("I did not catch that.", "I cannot open that.", or "There is no app called
…", as this computer's menu answers) or a guess at a new name, and never a goal
of four words or more for the planner. It reports the command
accuracy before and after, counting a phrase run unasked apart from one asked
about, and counts apart what the planner rule withholds. Ordinary sentences
(dictation, chat) are spoken too: they must stay unrecognized, and every
suggestion made for one is a false correction.

Commands marked "=golden" are scored against tests/fixtures/parse-golden.json
as it is when this runs.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import time
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from parse_golden import GOLDEN as GOLDEN_FILE, record  # noqa: E402
from voice_os import fuzzy, speech  # noqa: E402
from voice_os.agent import split_steps  # noqa: E402
from voice_os.appcatalog import choose, installed, never_reason  # noqa: E402
from voice_os.desktopitems import match_folder  # noqa: E402
from voice_os.files import FileLibrary, load_library  # noqa: E402
from voice_os.projects import find_root, sounds_like_root  # noqa: E402
from voice_os.panel import decode_hold  # noqa: E402
from voice_os.parse import Command, parse, strip_aios  # noqa: E402
from voice_os.paths import COMMAND_MODEL  # noqa: E402
from voice_os.planning import looks_like_task  # noqa: E402
from voice_os.ptt import _GUESSES, _words  # noqa: E402
from voice_os.registry import CAPABILITIES  # noqa: E402
from voice_os.runtime import plan  # noqa: E402
from voice_os.stt import Transcriber  # noqa: E402

# Phrase, then the command name and arguments it must become. "pause" alone is the actor's.
COMMANDS: list[tuple[str, str, dict[str, str]]] = [
    ("pause", "", {}),
    ("pause the video", "media_control", {"action": "pause"}),
    ("play the video", "media_control", {"action": "play"}),
    ("resume the video", "media_control", {"action": "play"}),
    ("next video", "media_control", {"action": "next"}),
    ("skip ahead two minutes", "media_seek", {"seconds": "120"}),
    ("go back ten seconds", "media_seek", {"seconds": "-10"}),
    ("volume to thirty percent", "set_volume", {"change": "30"}),
    ("volume up", "set_volume", {"change": "up"}),
    ("mute", "set_volume", {"change": "mute"}),
    ("mute everything", "set_volume", {"change": "mute"}),
    ("mute the sound", "set_volume", {"change": "mute"}),
    ("un mute", "set_volume", {"change": "unmute"}),
    ("sound on", "set_volume", {"change": "unmute"}),
    ("turn the sound on", "set_volume", {"change": "unmute"}),
    ("scroll down", "page_control", {"action": "down"}),
    ("scroll up", "page_control", {"action": "up"}),
    ("go back", "page_control", {"action": "back"}),
    ("new tab", "page_control", {"action": "new_tab"}),
    ("close this tab", "page_control", {"action": "close_tab"}),
    ("play the second video", "pick_result", {"index": "2"}),
    ("play the first one", "pick_result", {"index": "1"}),
    ("read the results", "list_results", {}),
    ("what is using my memory", "system_status", {"topic": "memory"}),
    ("how much disk space do i have", "system_status", {"topic": "disk"}),
    ("open firefox", "open_app", {}),
    ("open you tube", "open_site", {}),
    ("stop", "stop", {}),
    ("AIOS, open Firefox.", "open_app", {}),
    ("A I O S, open Firefox.", "open_app", {}),
    ("Hey AIOS, open Firefox.", "open_app", {}),
    ("AIOS, scroll down.", "page_control", {"action": "down"}),
    ("Stop AIOS.", "stop", {}),
    ("AIOS, stop.", "stop", {}),
    # Added 2026-10-31: clicks, copy and paste, recall, the project in VS Code.
    ("copy that", "copy_selection", {}),
    ("paste it", "", {}),
    ("what was i doing", "recall_activity", {}),
    ("click save", "click_control", {"label": "save", "index": "only"}),
    ("click the second next", "click_control", {"label": "next", "index": "2"}),
    ("click file", "click_control", {"label": "file", "index": "only"}),
    ("click save as", "click_control", {"label": "save as", "index": "only"}),
    ("click send", "click_control", {"label": "send", "index": "only"}),
    ("press the sign in button", "click_control", {"label": "sign in", "index": "only"}),
    ("click the first video", "pick_result", {"index": "1"}),
    ("open classroom os in vs code", "open_project", {"project": "classroom os"}),
    ("explain the project architecture", "explain_architecture", {"project": "this"}),
    ("find installation on the page", "find_on_page", {"text": "installation"}),
    ("what windows are open", "list_windows", {}),
    ("AIOS, click save.", "click_control", {"label": "save", "index": "only"}),
    # A label that is not a listed phrase must come through the free pass, not become a listed one.
    ("click random article", "click_control", {"label": "random article", "index": "only"}),
    # Added 2026-10-31 (autonomous session): the mission's listed phrases and the new commands.
    ("go to git hub", "open_site", {}),
    ("what can i click", "list_controls", {}),
    ("approve", "", {}),
    ("approve submit", "", {}),
    ("open the file menu", "menu_key", {"action": "open", "menu": "file"}),
    ("next menu", "menu_key", {"action": "next", "menu": "this"}),
    ("close the menu", "menu_key", {"action": "close", "menu": "this"}),
    ("model status", "", {}),
    ("propose a fix for the failing tests", "propose_fix", {"project": "this"}),
    ("AIOS, open the edit menu.", "menu_key", {"action": "open", "menu": "edit"}),
    # Added 2026-10-31 evening: the coding and everyday commands.
    ("fix the failing tests", "", {}),
    ("what time is it", "", {}),
    ("what changed in the project", "project_changes", {"project": "this"}),
    ("why did the tests fail", "explain_failures", {}),
    ("summarize this page", "summarize_page", {}),
    ("explain this file", "explain_file", {"project": "this", "file": "this"}),
    ("open my downloads folder", "open_folder", {"folder": "downloads"}),
    ("what did i download", "recent_downloads", {}),
    ("where is the file read me dot md", "find_home_file", {"file": "read me dot md"}),
    ("open that folder", "open_folder", {"folder": "found"}),
    ("write a summary of my current project", "project_summary", {"project": "this"}),
    ("move my newest download to my documents folder", "move_download", {"file": "newest", "to": "documents"}),
    ("move it back", "move_back", {}),
    ("what can i say", "", {}),
    ("help with code", "", {}),
    ("list every command", "", {}),
    # Added 2026-11-07 (Phase 7 review): what a plan, a task and the window tell the person to say about them.
    ("continue the plan", "", {}),
    ("resume the plan", "", {}),
    ("resume the task", "", {}),
    ("cancel the task", "", {}),
    ("task history", "", {}),
    ("show my tasks", "", {}),
    ("what went wrong", "", {}),
    ("what is the plan", "", {}),
    ("what are you doing", "", {}),
    ("forget my task history", "", {}),
    # Added 2026-11-01: research sites, desktop folders and coding agents; "target" is the page opened.
    ("open nvidia blog", "open_site", {"target": "nvidia_blog"}),
    ("search deep mind for robot learning", "search_research", {"site": "deepmind", "query": "robot learning"}),
    ("open the lab projects folder on my desktop", "open_desktop_folder", {"name": "lab projects"}),
    ("what is on my desktop", "list_desktop", {}),
    ("open claude code", "open_coding_agent", {"agent": "claude"}),
    ("open copilot chat", "open_coding_agent", {"agent": "copilot"}),
    # The probe phrases of tests/fixtures/parse-golden.json that run a command today, scored against what the
    # file records when this runs ("=golden"), so a recorded meaning changed on purpose is followed here.
    ("next tab", "=golden", {}),
    ("previous tab", "=golden", {}),
    ("close the tab", "=golden", {}),
    ("close this window", "=golden", {}),
    ("minimize the window", "=golden", {}),
    ("open fire folks", "=golden", {}),
    ("click twelve", "=golden", {}),
    ("press control shift p", "=golden", {}),
    ("search for cats", "=golden", {}),
    # Added 2026-11-06 (Phase 7): pages by the Bridge, memory, file operations, agent jobs; scored as recorded.
    ("ask claude code to explain the failing tests", "=golden", {}),
    ("ask codex to inspect my robotics repository and explain the failing tests", "=golden", {}),
    ("cancel the claude job", "=golden", {}),
    ("cancel the codex job", "=golden", {}),
    ("clear this task context", "=golden", {}),
    ("click in the search box", "=golden", {}),
    ("find the search box", "=golden", {}),
    ("forget that", "=golden", {}),
    ("go to the search field", "=golden", {}),
    ("move these documents into a folder called reports", "=golden", {}),
    ("open it again", "=golden", {}),
    ("open the file again", "=golden", {}),
    ("open the page again", "=golden", {}),
    ("organize my robotics notes", "=golden", {}),
    ("put everything back", "=golden", {}),
    ("read this article", "=golden", {}),
    ("rename these files consistently", "=golden", {}),
    ("save that summary", "=golden", {}),
    ("select the documentation tab", "=golden", {}),
    ("select the installation tab", "=golden", {}),
    ("summarize it", "=golden", {}),
    ("undo the file changes", "=golden", {}),
    ("what did you do with my files", "=golden", {}),
    ("what do you remember", "=golden", {}),
    ("what do you remember about this task", "=golden", {}),
]
# Several commands in one breath: the commands their steps must become.
SENTENCES: list[tuple[str, list[str]]] = [
    (
        "AIOS, open Firefox, go to my repositories, find my classroom os repository, open its read me, "
        "switch to VS Code and explain the project architecture.",
        ["open_app", "open_own_repositories", "open_own_repository", "open_readme", "open_app", "explain_architecture"],
    ),
]
# Project and repository names are checked the way the steps resolve them, against these approved roots.
PROJECTS = {"voice-os": "OS", "classroomos": "ClassroomOS"}
SPOKEN_PROJECT = "classroomos"
# Desktop folders are checked the way "open the <name> folder on my desktop" resolves a name against these
# (voice_os.desktopitems.match_folder: "lab project" is the start of one name only, so it opens Lab Projects).
DESKTOP = ("AIOS-main (2)", "Lab Projects", "Nafi_Job_GI", "OS")
# Searches spoken from the idle window: the topic must survive the command grammar.
SEARCHES: list[tuple[str, str, str]] = [
    ("search you tube for cats", "search_site", "cats"),
    ("search you tube for john nash movie", "search_site", "john nash movie"),
    ("search google maps for beach", "search_maps", "beach"),
    ("search the web for kalman filter", "search_web", "kalman filter"),
    # Probe phrases of tests/fixtures/parse-golden.json.
    ("search the web for robots", "search_web", "robots"),
    ("search you tube for kalman filter tutorials", "search_site", "kalman filter tutorials"),
]
# Dictation and chat, spoken from the idle window: with --fuzzy, none may be corrected into a command.
ORDINARY = [
    "hello world this is a test",
    "the meeting is at three pm tomorrow",
    "thank you",
    "good morning",
    "how are you today",
    "i will call you back later",
    "let me think about it",
    "that sounds good to me",
    "can you hear me",
    "see you tomorrow",
    "the weather is nice today",
    "i need to buy milk and bread",
    "please send me the report by friday",
    "my name is ahmad",
    "we should go to the beach",
    "the kalman filter estimates the state",
    "robots are learning to walk",
    "i love jazz piano",
    "dinner is ready",
    "where did i put my keys",
    "it is raining outside",
    "happy birthday to you",
    "never mind",
    "hold on a second",
    "okay thanks",
    "sounds good",
    "no problem",
    "i am back",
    "excuse me",
    "good night",
    "what a beautiful day",
    "see you later",
    "close the door",
    "turn on the light",
    "go home",
    "nice to meet you",
]
# Piper's synthesis is stochastic, so each phrase is spoken afresh this many times (first argument).
FUZZY = "--fuzzy" in sys.argv[1:]
ARGS = [arg for arg in sys.argv[1:] if arg != "--fuzzy"]
SAMPLES = int(ARGS[0]) if ARGS else 3
ONLY = [word.casefold() for word in ARGS[1:]]
if ONLY:
    COMMANDS = [item for item in COMMANDS if any(word in item[0].casefold() for word in ONLY)]
TOPICS = [
    "john nash movie",
    "stephen wolfram",
    "a beautiful mind",
    "cats",
    "music",
    "transformers",
    "cooking pasta",
    "kalman filter",
    "jazz piano",
    "news today",
]


def pcm16k(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes)) as wav:
        rate = wav.getframerate()
        data = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16).astype(np.float64)
    count = int(len(data) * 16000 / rate)
    resampled = np.interp(np.linspace(0, len(data) - 1, count), np.arange(len(data)), data)
    pad = np.zeros(4000)
    return np.concatenate([pad, resampled, pad]).astype(np.int16).tobytes()


def understood(heard: str) -> str:
    """What the window's actor acts on: unknown words, a stop and the spoken name handled."""
    return strip_aios(_words(heard))


def _library() -> FileLibrary:
    base = Path(tempfile.mkdtemp())
    for folder in PROJECTS.values():
        (base / folder).mkdir()
    roots = base / "roots.txt"
    roots.write_text("".join(f"{name}\t{base / folder}\n" for name, folder in PROJECTS.items()), encoding="utf-8")
    return load_library(roots)


LIBRARY = _library()
# What tests/fixtures/parse-golden.json records for the "=golden" phrases.
RECORDED: dict[str, object] = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))


def project_of(name: str) -> str:
    """The approved project a spoken name resolves to, as open, explain and the GitHub steps resolve it."""
    root = find_root(LIBRARY, name) or sounds_like_root(LIBRARY, name)
    return root.name if root is not None else ""


def matches(heard: str, phrase: str, name: str, extra: dict[str, str]) -> bool:
    text = understood(heard)
    if name == "":
        # A phrase the window's actor answers itself ("pause", "paste it").
        return text == phrase
    if name == "=golden":
        return record(heard) == RECORDED.get(phrase)
    command = parse(text)
    if command.name != name:
        return False
    if name == "open_project":
        return project_of(command.extra.get("project", "")) == SPOKEN_PROJECT
    if name == "open_desktop_folder":
        folders = [Path(folder) for folder in DESKTOP]
        meant = match_folder(extra["name"], folders)[0]
        return meant is not None and match_folder(command.extra.get("name", ""), folders)[0] == meant
    wanted = dict(extra)
    if "target" in wanted and command.target != wanted.pop("target"):
        return False
    return not wanted or command.extra == wanted


def _no_such_app(command: Command) -> bool:
    """The reading is an "open the <name>" that this computer's menu answers "There is no app called …": a dead
    end for the actor (voice_os.ptt._dead_end), so the words may be a misheard command. Nothing is started."""
    if command.name != "open_installed_app":
        return False
    name = command.extra.get("name", "")
    if never_reason(name):
        return False
    choice = choose(name, installed(SimpleNamespace()), Path.home())
    return choice.entry is None and not choice.said


def corrected(heard: str) -> tuple[str, str]:
    """What the actor's "Did you mean …?" makes of a command reading: (phrase, "run" or "ask"), or ("", "").

    Only a reading that no command takes, or an "open the <name>" that no app on this computer has, is corrected,
    as in voice_os.ptt.Actor: a known phrase of the actor's own ("pause") is not, a guess at a new name
    (voice_os.ptt._GUESSES) is only asked about, and words that would end as "I did not catch that." with four
    words or more are a goal for the planner instead: then the phrase is returned with "goal", for the count of
    what that rule leaves to the planner.
    """
    text = understood(heard)
    command = parse(text)
    guess = command.name in _GUESSES
    # The dead ends "I cannot open that." and "There is no app called …" are asked about at any length: only
    # "I did not catch that." goes to the planner first.
    refused = command.name == "open_app" or _no_such_app(command)
    if not text or (plan(text, LIBRARY) is not None and not guess and not refused) or text in fuzzy._known_texts():
        return "", ""
    found = fuzzy.suggest(text)
    verdict = "" if found is None else fuzzy.decide(found, lambda phrase: plan(phrase, LIBRARY), CAPABILITIES)
    if found is None or not verdict:
        return "", ""
    if not refused and not guess and looks_like_task(text):
        return found.phrase, "goal"
    return found.phrase, ("ask" if guess else verdict)


def sentence_matches(heard: str, names: list[str]) -> bool:
    steps = [parse(step) for step in split_steps(understood(heard))]
    if [step.name for step in steps] != names:
        return False
    return all(project_of(step.extra.get("name", "")) == SPOKEN_PROJECT for step in steps if step.name == "open_own_repository")


def main() -> int:
    ears = Transcriber(COMMAND_MODEL)
    keys = ("commands", "page", "searches", "sentences", "topics")
    score = dict.fromkeys(keys, 0)
    total = dict.fromkeys(keys, 0)
    # --fuzzy: command misses corrected unasked or by a yes, wrong suggestions, suggestions the planner rule
    # withholds ("goal"), and the ordinary sentences.
    fixed = {"run": 0, "ask": 0, "goal": 0}
    wrong = {"run": 0, "ask": 0, "goal": 0}
    ordinary = {"spoken": 0, "taken": 0, "run": 0, "ask": 0, "goal": 0}
    timings: list[float] = []
    for voice in ("ryan", "amy"):
        speech.use_voice(voice)
        for _sample in range(SAMPLES):
            for phrase, name, extra in COMMANDS:
                audio = pcm16k(speech._ENGINE.wav(phrase) or b"")
                for mode in ("commands", "page"):
                    start = time.monotonic()
                    heard = decode_hold(ears, audio, mode)
                    timings.append(time.monotonic() - start)
                    good = matches(heard, phrase, name, extra)
                    score[mode] += good
                    total[mode] += 1
                    if not good:
                        print(f"MISS {voice:4} {mode:8} | {phrase:30} -> {heard!r}")
                    if FUZZY and mode == "commands" and not good:
                        offered, verdict = corrected(heard)
                        if offered:
                            right = matches(offered, phrase, name, extra)
                            (fixed if right else wrong)[verdict] += 1
                            print(f"  FUZZY {'fixed' if right else 'WRONG'} ({verdict}) -> {offered!r}")
            if ONLY:
                continue
            for sentence in ORDINARY if FUZZY else []:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(sentence) or b""), "commands")
                ordinary["spoken"] += 1
                command = parse(understood(heard))
                if command.kind in {"action", "control", "refuse"} and plan(understood(heard), LIBRARY) is not None:
                    # The recognizer itself made a command of it, before any correction.
                    ordinary["taken"] += 1
                    print(f"TAKEN {voice:4} ordinary | {sentence:30} -> {heard!r} ({command.name})")
                offered, verdict = corrected(heard)
                if offered:
                    ordinary[verdict] += 1
                    label = "HELD " if verdict == "goal" else "FALSE"
                    print(f"{label} {voice:4} ordinary | {sentence:30} -> {heard!r} -> {offered!r} ({verdict})")
            for phrase, name, query in SEARCHES:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(phrase) or b""), "commands")
                command = parse(understood(heard))
                good = command.name == name and command.query == query
                score["searches"] += good
                total["searches"] += 1
                if not good:
                    print(f"MISS {voice:4} search   | {phrase:30} -> {heard!r}")
            for phrase, steps in SENTENCES:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(phrase) or b""), "commands")
                good = sentence_matches(heard, steps)
                score["sentences"] += good
                total["sentences"] += 1
                if not good:
                    print(f"MISS {voice:4} sentence | {phrase[:30]:30} -> {heard!r}")
            for topic in TOPICS:
                heard = decode_hold(ears, pcm16k(speech._ENGINE.wav(topic) or b""), "page")
                command = parse(understood(heard))
                stolen = command.kind in {"action", "control", "refuse"} and command.name not in {
                    "search_site",
                    "search_web",
                    "search_maps",
                }
                score["topics"] += not stolen
                total["topics"] += 1
                if stolen:
                    print(f"STOLEN {voice:4} page     | {topic:30} -> {heard!r} ({command.name})")
    speech._ENGINE.reset()
    for key in keys:
        if total[key]:
            print(f"{key:8}: {score[key]}/{total[key]}")
    if FUZZY and total["commands"]:
        before, count = score["commands"], total["commands"]
        print(f"fuzzy commands: before {before}/{count} ({before / count:.1%}); "
              f"after, unasked {before + fixed['run']}/{count} ({(before + fixed['run']) / count:.1%}); "
              f"after, with a yes {before + fixed['run'] + fixed['ask']}/{count} "
              f"({(before + fixed['run'] + fixed['ask']) / count:.1%})")
        print(f"fuzzy fixes: {fixed['run']} run unasked, {fixed['ask']} asked; wrong suggestions: "
              f"{wrong['run']} run unasked, {wrong['ask']} asked")
        print(f"left to the planner (four words or more): {fixed['goal']} it would fix, {wrong['goal']} wrong")
    if FUZZY and ordinary["spoken"]:
        sentences = sum(1 for sentence in ORDINARY if fuzzy.suggest(sentence) is not None)
        print(f"ordinary sentences: {ordinary['spoken']} spoken, {ordinary['taken']} made commands by the "
              f"recognizer, false corrections {ordinary['run']} run unasked and {ordinary['ask']} asked "
              f"({ordinary['goal']} more withheld for the planner); as text, {sentences} of {len(ORDINARY)} corrected")
    timings.sort()
    print(f"decode median {timings[len(timings) // 2]:.3f}s, max {timings[-1]:.3f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
