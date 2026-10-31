"""Guided microphone acceptance: you speak to the Voice OS window, this records what happened.

    .venv/bin/python scripts/acceptance_guide.py          # every step
    .venv/bin/python scripts/acceptance_guide.py 26 28    # chosen steps

Run it in a terminal beside the Voice OS window. For each step it prints
what to say, waits while you hold the button and speak, then shows what
Voice OS logged for that step (action, result, verified) and asks whether
it did what you expected. Your answers, each logged action's outcome and
Voice OS's memory after each step go to state/acceptance/; spoken text and
page text are not saved, only your own note. This script
never opens the microphone, presses a key, or touches a window. Only your
answer marks a step passed.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_os.contracts import classify  # noqa: E402
from voice_os.memwatch import sample  # noqa: E402

AUDIT = ROOT / "state" / "audit.jsonl"
LOCK = ROOT / "state" / "panel.lock"
RESULTS = ROOT / "state" / "acceptance"

STEPS: dict[str, tuple[str, list[str], str]] = {
    "21": (
        "Dictation in a Firefox text box",
        ["Click into any text box on a Firefox page (not a real message).", "start dictation", "hello world period",
         "delete the last sentence", "testing one period", "replace the last word with check", "stop dictation"],
        "The box reads “Testing check.” and no Enter was pressed.",
    ),
    "22": (
        "VS Code with the spoken question",
        ["Open a scratch file in VS Code and click in the editor.", "start dictation in vs code", "yes",
         "a dictated line period", "undo", "Then click in the VS Code terminal panel.", "start dictation in vs code", "no"],
        "The line appears, then disappears. After “no”, nothing is typed in the terminal.",
    ),
    "23": (
        "Focus change stops dictation",
        ["Start dictation in a Firefox text box.", "Click another window.", "more words"],
        "Reply “Focus moved to …”; nothing typed anywhere.",
    ),
    "24": ("Terminals are refused", ["Click in a terminal window.", "start dictation"], "Refused; nothing typed."),
    "25": (
        "Reading and finding on a page",
        ["Open a long article in Firefox.", "read this page", "find installation on the page (or a word on that page)",
         "Select a sentence with the mouse.", "read the selection", "Open a second tab, then:", "return to <first site name>"],
        "Each reply matches the page; the clipboard is unchanged afterwards.",
    ),
    "26": (
        "Your GitHub repository, signed in",
        ["In a Firefox signed in to GitHub:", "open firefox navigate to git hub find my classroom os repository and open its read me"],
        "“Done, 4 steps.” and the ClassroomOS README is in front.",
    ),
    "27": (
        "The YouTube workflow and stop",
        ["With a GitHub tab open:", "open you tube search for robotics open the second result pause the video return to git hub",
         "Say it again and say “stop” while it runs."],
        "First run: “Done, 5 steps.”. Second run: “Stopped after …”, and later steps do not run.",
    ),
    "28": (
        "A web form, with approval",
        ["Open a test form you control (or field_check's local form).", "start dictation", "ada lovelace", "read this field",
         "next field", "change this field to london", "submit the form", "approve submit"],
        "Nothing is submitted before “approve submit”; afterwards the reply names the new page.",
    ),
    "30": (
        "What the microphone hears (run in a terminal, not by voice)",
        ["./voice-os hear", "Press Enter and say: open firefox"],
        "Level “usable”; command pass “open firefox -> open_app”; both passes under about 1 s.",
    ),
    "31": (
        "Window control",
        ["Click a window you can safely close (a scratch Mousepad or Firefox window).", "maximize it", "minimize it",
         "restore it", "close this window", "approve"],
        "Each reply matches the window; nothing closes before “approve”; a save question is reported, not answered.",
    ),
    "32": (
        "The Phase 5 sentence",
        ["With Firefox and VS Code open:", "open firefox maximize it navigate to git hub find my repositories then switch to vs code"],
        "“Done, 5 steps.”; your repository list was opened; VS Code is in front.",
    ),
    "33": (
        "The Stop button during dictation",
        ["Start dictation in a Firefox text box.", "Click Stop in the Voice OS window.", "Hold and say: more words"],
        "Nothing is typed after Stop.",
    ),
    "34": (
        "Hands-free: the name wakes it, other speech does not",
        ["Settings: “Listen without holding” on (the lamp says Hands-free).", "Say without the name: open firefox",
         "Say: AIOS, open firefox", "Within 8 seconds, without the name: maximize it"],
        "The first is ignored (shown as “not for me”); the second and the follow-up act.",
    ),
    "35": (
        "Screen awareness",
        ["Click a page with text, then say: AIOS, what is on my screen", "Then: AIOS, describe my screen",
         "Then: AIOS, what windows are open"],
        "The front program, its page and its words; a short description (local model, may take a minute); the window list.",
    ),
    "36": (
        "Pausing turns the microphone off",
        ["Say: AIOS, pause listening", "Say: AIOS, open firefox", "Click Resume."],
        "After pausing nothing is heard (the lamp says Paused); after Resume it listens again.",
    ),
    "37": (
        "Dictation with nothing copied (the 22:11 ChatGPT failure)",
        ["Copy nothing after logging in (or restart Firefox so the clipboard is empty).", "AIOS, open chat gee pee tee",
         "AIOS, start writing", "hello from voice os", "AIOS, stop writing"],
        "The words appear in the ChatGPT box and nothing is sent. Before the fix this said “That did not land in ChatGPT.”",
    ),
    "38": (
        "Click a control by its words",
        ["Open a page with a link or button you can safely press, such as Wikipedia's Random article.",
         "AIOS, click random article", "Open a page where one word appears twice, then: AIOS, click <that word>",
         "AIOS, click the second <that word>", "On a test page with a Send button: AIOS, click send", "reject"],
        "The first click opens the page; the repeated word is asked about, then the second one is clicked; Send waits for approve submit and reject cancels it.",
    ),
    "39": (
        "Copy and paste",
        ["Select a sentence on a page.", "AIOS, copy that", "Click into a text box you can safely type in.",
         "AIOS, start dictation", "AIOS, paste it", "AIOS, stop dictation"],
        "Voice OS says how many characters it copied; the sentence appears in the box and is read back.",
    ),
    "40": (
        "This project, in VS Code (after adding ClassroomOS to config/approved-roots.txt)",
        ["AIOS, open classroom os in vs code", "AIOS, explain the project architecture", "AIOS, what was i doing"],
        "ClassroomOS opens (or comes forward) in VS Code; the explanation is about ClassroomOS, not Voice OS; the last actions are read with times.",
    ),
    "29": (
        "Memory log",
        ["Leave Voice OS open for five minutes, then in a terminal run:", "./voice-os memory"],
        "Samples are listed; Voice OS stays near 400 MiB with its helpers.",
    ),
}


def _audit_lines() -> int:
    try:
        return len(AUDIT.read_text(encoding="utf-8").splitlines())
    except OSError:
        return 0


def _since(start: int) -> list[dict]:
    try:
        lines = AUDIT.read_text(encoding="utf-8").splitlines()[start:]
    except OSError:
        return []
    records = []
    for line in lines:
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def _memory() -> dict[str, int] | None:
    """Voice OS and its helpers right now, from the pid in the window's lock file."""
    try:
        pid = int(LOCK.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    if not Path(f"/proc/{pid}").exists():
        return None
    item = sample(pid)
    return {"voice_os_kib": item.rss_kib, "helpers_kib": item.helpers_kib, "available_kib": item.available_kib}


def main() -> int:
    chosen = sys.argv[1:] or sorted(STEPS, key=int)
    unknown = [step for step in chosen if step not in STEPS]
    if unknown:
        print(f"Unknown step: {', '.join(unknown)}. Steps: {', '.join(STEPS)}.")
        return 2
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"results-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    print("Voice OS must be running. Hold its button (or Space in its window) for each phrase.\n")
    tally: dict[str, str] = {}
    for number in chosen:
        title, actions, expect = STEPS[number]
        print(f"Step {number}: {title}")
        for action in actions:
            print(f"   say or do: {action}")
        print(f"   expected: {expect}")
        start = _audit_lines()
        input("   Press Enter here when you have finished the step... ")
        records = _since(start)
        for record in records:
            print(f"   logged: {record.get('capability')}: {record.get('outcome')} -> {classify(record).value}")
        if not records:
            print("   logged: nothing (replies such as “I did not catch that.” are not logged)")
        memory = _memory()
        if memory is None:
            print("   memory: Voice OS is not running")
        else:
            print(f"   memory: Voice OS {memory['voice_os_kib'] // 1024} MiB + helpers {memory['helpers_kib'] // 1024} MiB, "
                  f"{memory['available_kib'] // 1024} MiB available")
        answer = ""
        while answer not in {"y", "n", "s"}:
            answer = input("   Did it do what was expected? y = pass, n = fail, s = skip: ").strip().lower()[:1]
        note = input("   Note (what you heard or saw; optional): ").strip() if answer != "s" else ""
        verdict = {"y": "PASS", "n": "FAIL", "s": "SKIPPED"}[answer]
        tally[number] = verdict
        entry = {
            "step": number, "title": title, "verdict": verdict, "note": note, "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "logged": [
                {"capability": record.get("capability"), "verified": record.get("verified"), "result": classify(record).value}
                for record in records
            ],
            "memory": memory,
        }
        with out.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=True) + "\n")
        print()
    print("Summary: " + ", ".join(f"{step} {verdict}" for step, verdict in tally.items()))
    print(f"Saved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
