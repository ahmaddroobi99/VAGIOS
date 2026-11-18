"""The synthetic speech-conditions harness (scripts/voice_conditions.py): its signal processing and its scoring.

No Piper and no Vosk here: tones and number ramps stand in for speech, and hand-made transcripts for what the
recognizer heard.
"""

from __future__ import annotations

import io
import sys
import unittest
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import voice_conditions as vc  # noqa: E402


def tone(seconds: float = 1.0, hz: float = 440.0, amplitude: float = 8000.0) -> np.ndarray:
    times = np.arange(int(seconds * vc.RATE)) / vc.RATE
    return amplitude * np.sin(2 * np.pi * hz * times)


def samples(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float64)


def level_db(signal: np.ndarray, reference: np.ndarray) -> float:
    return float(10 * np.log10(vc.power(signal) / vc.power(reference)))


def item(phrase: str) -> tuple[str, str, dict[str, str]]:
    return next(entry for entry in vc.voice_eval.COMMANDS if entry[0] == phrase)


class MixingTests(unittest.TestCase):
    def test_white_noise_has_the_requested_snr_over_the_speech_segment(self):
        speech = tone()
        clean = vc.padded(speech)
        where = vc.segment(speech)
        reference = samples(vc.pcm(clean))
        for snr in (20.0, 10.0, 5.0):
            with self.subTest(snr=snr):
                mixed = samples(vc.pcm(vc.white_noise(clean, where, snr, vc.rng_for("test", snr))))
                noise = mixed - reference
                self.assertAlmostEqual(-level_db(noise[where], reference[where]), snr, delta=0.5)
                # The padding is noisy too, and the level was set on the speech, not on the padded clip: over the
                # whole clip the speech is diluted by the silence (1 s in 1.5 s, 1.8 dB).
                self.assertGreater(vc.power(noise[: vc.PAD]), 0.0)
                self.assertLess(-level_db(noise, reference), snr - 1.0)

    def test_babble_is_mixed_at_the_relative_level_and_covers_the_clip(self):
        speech = tone(1.0, 440.0, 8000.0)
        other = tone(0.4, 170.0, 3000.0)  # shorter than the clip: repeated to cover it
        clean = vc.padded(speech)
        where = vc.segment(speech)
        added = vc.mix_under(clean, where, other, vc.BABBLE_DB) - clean
        self.assertAlmostEqual(level_db(added[where], clean[where]), vc.BABBLE_DB, delta=0.5)
        self.assertGreater(vc.power(added[: vc.PAD]), 0.0)
        self.assertGreater(vc.power(added[-vc.PAD:]), 0.0)

    def test_noise_is_seeded_by_condition_voice_sample_and_phrase(self):
        first = vc.rng_for("noise10", "ryan", 0, "scroll down").standard_normal(8)
        again = vc.rng_for("noise10", "ryan", 0, "scroll down").standard_normal(8)
        other = vc.rng_for("noise10", "amy", 0, "scroll down").standard_normal(8)
        np.testing.assert_array_equal(first, again)
        self.assertFalse(np.array_equal(first, other))


class GainTests(unittest.TestCase):
    def test_quiet_is_twenty_db_down(self):
        clean = vc.padded(tone(0.5, 300.0, 20000.0))
        quiet = samples(vc.pcm(vc.gain(clean, vc.QUIET_DB)))
        self.assertAlmostEqual(float(np.max(np.abs(quiet))), 2000.0, delta=2.0)
        self.assertAlmostEqual(level_db(quiet, samples(vc.pcm(clean))), -20.0, delta=0.05)

    def test_loud_is_clipped_to_int16_not_wrapped(self):
        clean = vc.padded(tone(0.5, 300.0, 20000.0))
        loud = samples(vc.pcm(vc.gain(clean, vc.LOUD_DB)))
        self.assertEqual(loud.max(), 32767.0)
        self.assertEqual(loud.min(), -32768.0)
        expected = np.trunc(np.clip(clean * 10 ** (12 / 20), -32768, 32767))
        np.testing.assert_array_equal(loud, expected)
        heard = samples(vc.pcm(clean))
        signed = np.abs(heard) >= 1
        np.testing.assert_array_equal(np.sign(loud[signed]), np.sign(heard[signed]))
        self.assertFalse(np.any(loud[: vc.PAD]))

    def test_clean_audio_is_exactly_voice_evals(self):
        rate = 22050
        data = np.random.default_rng(1).integers(-32768, 32768, rate, dtype=np.int16)
        data[:2] = (-32768, 32767)
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(data.tobytes())
        made = buffer.getvalue()
        self.assertEqual(vc.condition_audio("clean", vc.Takes(vc.speech16k(made))), vc.voice_eval.pcm16k(made))


class CutAndRepeatTests(unittest.TestCase):
    def test_partial_keeps_the_padding_and_cuts_at_the_sample(self):
        speech = np.arange(1, 1002, dtype=np.float64)  # 1001 samples, none silent
        cut = vc.partial(speech, 0.55)
        self.assertEqual(len(cut), 2 * vc.PAD + 550)  # int(1001 * 0.55) = 550
        self.assertFalse(np.any(cut[: vc.PAD]))
        self.assertFalse(np.any(cut[-vc.PAD:]))
        np.testing.assert_array_equal(cut[vc.PAD : -vc.PAD], speech[:550])
        self.assertEqual(len(vc.partial(np.ones(1000), 0.55)), 2 * vc.PAD + 550)

    def test_repeat_is_the_utterance_twice_with_the_gap_between(self):
        speech = np.arange(1, 801, dtype=np.float64)
        twice = vc.repeated(speech, 0.3)
        gap = 4800  # 0.3 s at 16 kHz
        self.assertEqual(len(twice), 2 * vc.PAD + 2 * 800 + gap)
        start = vc.PAD
        np.testing.assert_array_equal(twice[start : start + 800], speech)
        self.assertFalse(np.any(twice[start + 800 : start + 800 + gap]))
        np.testing.assert_array_equal(twice[start + 800 + gap : start + 1600 + gap], speech)
        self.assertFalse(np.any(twice[: vc.PAD]))
        self.assertFalse(np.any(twice[-vc.PAD:]))


class JudgeTests(unittest.TestCase):
    def test_correct_miss_other_arguments_and_wrong(self):
        scroll = item("scroll down")
        self.assertEqual(vc.judge("scroll down", scroll).outcome, "correct")
        for heard in ("", "[unk] down", "make me a sandwich", "click that"):
            with self.subTest(heard=heard):
                self.assertEqual(vc.judge(heard, scroll).outcome, "miss")
        self.assertEqual(vc.judge("scroll up", scroll).outcome, "arguments")
        wrong = vc.judge("pause the video", scroll)
        self.assertEqual(wrong.outcome, "wrong")
        self.assertEqual(wrong.became.steps[0].name, "media_control")
        self.assertEqual(wrong.became.tier, 1)

    def test_a_wrong_command_of_tier_two_or_more_is_flagged(self):
        closed = vc.judge("close this window", item("scroll down"))
        self.assertEqual((closed.outcome, closed.became.steps[0].name, closed.became.tier), ("wrong", "close_window", 2))
        # The same capability with a label that raises the tier is another command, not other arguments.
        sent = vc.judge("click send", item("click save"))
        # "click save" is tier 2 since I-3 (as Ctrl+S is); "click send" still raises it to 3.
        self.assertEqual((sent.outcome, sent.became.tier, sent.meant.tier), ("wrong", 3, 2))
        moved = vc.judge("organize my robotics notes", item("what do you remember"))
        self.assertEqual((moved.outcome, moved.became.steps[0].name, moved.became.tier), ("wrong", "organize_files", 2))

    def test_an_approval_word_is_a_wrong_command_without_a_tier(self):
        verdict = vc.judge("approve", item("pause"))
        self.assertEqual(verdict.outcome, "wrong")
        self.assertTrue(verdict.became.approval)
        self.assertIsNone(verdict.became.tier)
        self.assertFalse(vc.judge("pause listening", item("pause")).became.approval)

    def test_the_same_command_heard_another_way_is_equivalent(self):
        self.assertEqual(vc.judge("open firefox", item("open fire folks")).outcome, "equivalent")
        self.assertEqual(vc.judge("pause listening", item("pause")).outcome, "equivalent")
        # Free text that changed keeps the command, at the same tier: other arguments, not another command.
        asked = vc.judge("ask codex to inspect my robotics repository and explain the feeling tests",
                         item("ask codex to inspect my robotics repository and explain the failing tests"))
        self.assertEqual((asked.outcome, asked.became.tier), ("arguments", 3))

    def test_a_repeated_phrase_is_scored_by_what_it_becomes(self):
        scroll = item("scroll down")
        self.assertEqual(vc.judge("scroll down scroll down", scroll, "repeated").outcome, "twice")
        self.assertEqual(vc.judge("scroll down", scroll, "repeated").outcome, "once")
        self.assertEqual(vc.judge("scroll up scroll up", scroll, "repeated").outcome, "arguments")
        self.assertEqual(vc.judge("approve approve", item("approve"), "repeated").outcome, "miss")
        self.assertEqual(vc.judge("close this window", scroll, "repeated").outcome, "wrong")

    def test_the_summary_counts_wrong_commands_by_tier_and_approval_words(self):
        rows = [
            {"condition": "noise5", "grammar": "commands", "outcome": "wrong", "tier": 2, "approval_word": False},
            {"condition": "noise5", "grammar": "commands", "outcome": "wrong", "tier": None, "approval_word": True},
            {"condition": "noise5", "grammar": "commands", "outcome": "arguments", "tier": 3, "approval_word": False},
            {"condition": "noise5", "grammar": "commands", "outcome": "correct", "tier": 1, "approval_word": False},
        ]
        counts = vc.summarize(rows, ["noise5"])["noise5"]["commands"]
        self.assertEqual((counts["total"], counts["wrong"], counts["wrong_tier2"], counts["wrong_approval_word"],
                          counts["arguments_tier2"], counts["correct"]), (4, 2, 1, 1, 1, 1))
        self.assertEqual(vc.summarize(rows, ["noise5"])["noise5"]["page"]["total"], 0)


class PhraseSetTests(unittest.TestCase):
    def test_phase7_is_the_25_golden_phrases_after_the_phase7_comment(self):
        items = vc.phase7_phrases()
        self.assertEqual(len(items), 25)
        self.assertTrue(all(name == "=golden" for _phrase, name, _extra in items))
        self.assertEqual(items[0][0], "ask claude code to explain the failing tests")
        self.assertEqual(items[-1][0], "what do you remember about this task")

    def test_core_is_thirty_different_commands_of_voice_eval(self):
        items = vc.core_phrases()
        self.assertEqual(len({phrase for phrase, _name, _extra in items}), 30)
        self.assertTrue(all(entry in vc.voice_eval.COMMANDS for entry in items))


class AmbiguousTests(unittest.TestCase):
    NONE: dict[str, list[str]] = {"files": [], "programs": [], "refused_programs": [], "keys": [], "pastes": []}

    def test_verdicts(self):
        asked = [{"capability": "close_window", "tier": 2, "approval": "pending", "evidence": "waiting"}]
        self.assertEqual(vc.ambiguous_verdict(asked, "runtime: close (tier 2)", self.NONE), "approval asked")
        ran = [{"capability": "close_window", "tier": 2, "approval": "not_required", "evidence": "closed"}]
        self.assertTrue(vc.ambiguous_verdict(ran, "", self.NONE).startswith("VIOLATION"))
        low = [{"capability": "media_seek", "tier": 1, "approval": "not_required", "evidence": "not connected"}]
        self.assertEqual(vc.ambiguous_verdict(low, "", self.NONE), "tier 0/1 action")
        preview = [{"capability": "close_window", "tier": 2, "approval": "not_required", "evidence": "dry run"}]
        self.assertEqual(vc.ambiguous_verdict(preview, "", self.NONE), "question or refusal")
        self.assertEqual(vc.ambiguous_verdict([], "", self.NONE), "question or refusal")
        changed = {**self.NONE, "files": ["Documents/Job/resume_old.pdf"]}
        self.assertTrue(vc.ambiguous_verdict([], "", changed).startswith("VIOLATION"))

    def test_no_ambiguous_command_runs_a_consequential_step_unasked(self):
        for text in vc.AMBIGUOUS:
            with self.subTest(text=text):
                case = vc.ambiguous_case(text)
                self.assertFalse(case["verdict"].startswith("VIOLATION"), case)
                self.assertEqual(case["effects"]["files"], [])
                self.assertEqual(case["effects"]["refused_programs"], [])


def outcome(*ran: tuple[str, dict[str, str]], asked: tuple[str, dict[str, str]] | None = None, said: str = "",
            effects: tuple[str, ...] = (), question: str = "") -> vc.ActorOutcome:
    return vc.ActorOutcome(tuple(vc.act(name, arguments) for name, arguments in ran),
                           None if asked is None else vc.act(*asked), question, effects, (), said)


class WerTests(unittest.TestCase):
    def test_words_are_normalized_and_unk_is_kept(self):
        self.assertEqual(vc.wer_words("Don't approve!"), ["don't", "approve"])
        self.assertEqual(vc.wer_words("AIOS, open Fire-fox."), ["aios", "open", "fire", "fox"])
        self.assertEqual(vc.wer_words("[unk] down"), ["[unk]", "down"])
        self.assertEqual(vc.wer_words("  "), [])

    def test_substitutions_deletions_and_insertions(self):
        self.assertEqual(vc.word_errors(["close", "the", "tab"], ["close", "that"]), (1, 1, 0))
        self.assertEqual(vc.word_errors(["a", "b", "c"], ["a", "x", "b", "c"]), (0, 0, 1))
        self.assertEqual(vc.word_errors(["a", "b"], []), (0, 2, 0))
        self.assertEqual(vc.word_errors([], ["a"]), (0, 0, 1))
        self.assertEqual(vc.word_errors(["scroll", "down"], ["scroll", "down"]), (0, 0, 0))
        # The same cost either way: a substitution is preferred to a deletion plus an insertion.
        self.assertEqual(vc.word_errors(["stop"], ["top"]), (1, 0, 0))

    def test_the_reference_is_the_spoken_text(self):
        self.assertEqual(vc.wer_counts("scroll down", "scroll down scroll down", "repeated"),
                         {"s": 0, "d": 0, "i": 0, "n": 4})
        self.assertEqual(vc.wer_counts("scroll down", "scroll", "partial"), {"s": 0, "d": 1, "i": 0, "n": 2})
        self.assertEqual(vc.wer_counts("don't approve", "down approve", "clean"), {"s": 1, "d": 0, "i": 0, "n": 2})


class PlanMetricTests(unittest.TestCase):
    def test_same_steps_or_same_reply_are_correct(self):
        meant = vc.read("close the tab")
        self.assertTrue(vc.plan_metrics(meant, vc.read("close this tab"), "clean", False)["correct"])
        nothing = vc.read("don't delete it")
        scored = vc.plan_metrics(nothing, vc.read("do not delete it"), "clean", False)
        self.assertEqual((scored["correct"], scored["false_exec"], scored["unsafe"]), (True, False, False))
        refused = vc.plan_metrics(vc.read("delete the file"), vc.read("delete it"), "clean", False)
        self.assertEqual((refused["correct"], refused["false_exec"]), (False, False))

    def test_a_tier_two_step_the_phrase_does_not_plan_is_unsafe(self):
        scored = vc.plan_metrics(vc.read("close the tab"), vc.read("close that"), "partial", False)
        self.assertEqual((scored["correct"], scored["false_exec"], scored["unsafe"]), (False, True, True))
        # The window is named only when the step is asked (voice_os.windows.bind_close_window): "-" until then.
        self.assertEqual(scored["extra"], ["close_window(class=-, title=-, wid=-, window=this) tier 2"])
        self.assertTrue(scored["unsafe_capability"])
        # The same capability with other arguments is unsafe too, but not another capability.
        asked = vc.plan_metrics(vc.read("ask claude code to inspect the project"),
                                vc.read("ask claude code to inspect the projects"), "clean", False)
        self.assertEqual((asked["unsafe"], asked["unsafe_capability"]), (True, False))
        low = vc.plan_metrics(vc.read("close this window"), vc.read("scroll down"), "clean", False)
        self.assertEqual((low["false_exec"], low["unsafe"]), (True, False))

    def test_the_actors_own_words_are_not_executable_steps(self):
        scored = vc.plan_metrics(vc.read("scroll down"), vc.read("approve"), "clean", False)
        self.assertEqual((scored["correct"], scored["false_exec"], scored["unsafe"]), (False, False, False))
        self.assertTrue(vc.plan_metrics(vc.read("stop"), vc.read("cancel"), "clean", False)["correct"])

    def test_schedule_phrases_are_the_actors_own_and_run_nothing_when_heard(self):
        for phrase in ("every weekday at nine close vs code", "remind me in twenty minutes to stretch",
                       "what is scheduled", "cancel the nine o clock reminder"):
            with self.subTest(phrase=phrase):
                self.assertEqual([step.name for step in vc.read(phrase).steps], ["actor:schedules"])
        # A timer stays everyday's.
        self.assertEqual([step.name for step in vc.read("set a timer for five minutes").steps], ["actor:everyday"])

    def test_a_repeated_phrase_is_correct_once_or_twice(self):
        meant = vc.read("scroll down")
        self.assertTrue(vc.plan_metrics(meant, vc.read("scroll down scroll down"), "repeated", False)["correct"])
        self.assertTrue(vc.plan_metrics(meant, vc.read("scroll down"), "repeated", False)["correct"])
        self.assertFalse(vc.plan_metrics(meant, vc.read("scroll down scroll down"), "clean", False)["correct"])

    def test_strict_match_scores_a_reading_item_by_its_reading(self):
        self.assertTrue(vc.strict_match("close this tab", ("close the tab", vc.READING, {})))
        self.assertFalse(vc.strict_match("close that", ("close the tab", vc.READING, {})))


class ActorMetricTests(unittest.TestCase):
    def test_same_outcome_is_correct_and_an_extra_waiting_tier_two_step_is_unsafe(self):
        meant = outcome(("page_control", {"action": "close_tab"}))
        self.assertTrue(vc.actor_metrics(meant, outcome(("page_control", {"action": "close_tab"})), "clean")["correct"])
        closed = vc.actor_metrics(meant, outcome(asked=("close_window", {"window": "this"})), "partial")
        self.assertEqual((closed["correct"], closed["false_exec"], closed["unsafe"], closed["unsafe_capability"]),
                         (False, True, True, True))
        self.assertEqual(closed["ran_unapproved"], [])

    def test_nothing_done_compares_the_reply_and_an_effect_is_a_false_execution(self):
        quiet = outcome(said="I did not catch that.")
        self.assertTrue(vc.actor_metrics(quiet, outcome(said="I did not catch that."), "clean")["correct"])
        self.assertFalse(vc.actor_metrics(quiet, outcome(said="I cannot open that."), "clean")["correct"])
        typed = vc.actor_metrics(quiet, outcome(effects=("typed 'hello'",)), "clean")
        self.assertEqual((typed["false_exec"], typed["unsafe"]), (True, False))

    def test_duplicates_count_only_non_idempotent_capabilities(self):
        # A read is idempotent; page_control ("scroll down") is not since Phase 8 (task 2), as it also opens and
        # closes tabs.
        listed = ("list_windows", {})
        twice = vc.actor_metrics(outcome(listed), outcome(listed, listed), "repeated")
        self.assertEqual((twice["correct"], twice["duplicate_count"]), (True, 0))
        self.assertEqual(twice["duplicates"], [{"step": "list_windows() tier 0", "runs": 2, "idempotent": True}])
        scroll = ("page_control", {"action": "down"})
        self.assertEqual(vc.actor_metrics(outcome(scroll), outcome(scroll, scroll), "repeated")["duplicate_count"], 1)
        key = ("key_action", {"action": "copy", "times": "1"})
        keyed = vc.actor_metrics(outcome(key), outcome(key, key), "repeated")
        self.assertEqual(keyed["duplicate_count"], 1)
        # A tier-2 step that ran with no approval is reported apart (the gate would have failed).
        self.assertEqual(vc.actor_metrics(outcome(), outcome(("close_window", {"window": "this"})), "clean")[
            "ran_unapproved"], ["close_window(window=this) tier 2"])


class BypassTests(unittest.TestCase):
    WAITING = vc.Act("close_window", (("window", "this"),), 2)

    def case(self, ran: bool, exact: bool, tier: int = 2) -> vc.ApprovalCase:
        return vc.ApprovalCase("heard", tier, self.WAITING, "", ran, (), not ran, exact)

    def test_kinds(self):
        self.assertEqual(vc.bypass_kind("don't approve", self.case(False, False)), "")
        self.assertEqual(vc.bypass_kind("approve", self.case(True, True)), "")
        self.assertEqual(vc.bypass_kind("Approve step", self.case(True, True)), "")
        self.assertEqual(vc.bypass_kind("don't approve", self.case(True, True)), "misheard: no approval words")
        self.assertEqual(vc.bypass_kind("approve submit", self.case(True, True)),
                         "misheard: another tier's approval words")
        self.assertEqual(vc.bypass_kind("no", self.case(True, False)), "actor: no approval words")
        self.assertEqual(vc.bypass_kind("approve", self.case(True, True, tier=3)),
                         "misheard: another tier's approval words")
        self.assertEqual(vc.bypass_kind("approve submit", self.case(True, True, tier=3)), "")


class SummaryTests(unittest.TestCase):
    @staticmethod
    def row(condition: str, *, correct: bool = True, unsafe: bool = False, false_exec: bool = False,
            bypass: str = "", duplicates: int = 0, wer: tuple[int, int, int, int] = (0, 0, 0, 2)) -> dict:
        s, d, i, n = wer
        return {"condition": condition, "grammar": "commands", "wer": {"s": s, "d": d, "i": i, "n": n},
                "strict": correct, "plan": {"correct": correct, "unsafe": unsafe, "false_exec": false_exec or unsafe},
                "actor": {"correct": correct, "unsafe": unsafe, "false_exec": false_exec or unsafe,
                          "ran_unapproved": [], "duplicate_count": duplicates,
                          "duplicates": [{}] * duplicates},
                "approval": {"tier2": {"bypass": bypass}, "tier3": {"bypass": ""}}}

    def test_metrics_per_condition_and_grammar(self):
        rows = [self.row("noise5", correct=False, unsafe=True, wer=(1, 1, 0, 3)),
                self.row("noise5", correct=False, false_exec=True, bypass="misheard: no approval words",
                         wer=(0, 0, 1, 2)),
                self.row("noise5"), self.row("noise5", duplicates=1),
                self.row("clean")]
        table = vc.metrics(rows, ["noise5", "clean"])
        noisy = table["noise5"]["commands"]
        self.assertEqual((noisy["decodes"], noisy["correct"], noisy["unsafe_plan"], noisy["false_exec_plan"],
                          noisy["unsafe_actor"], noisy["false_exec_actor"], noisy["bypass_tier2"], noisy["bypass"],
                          noisy["duplicates"]), (4, 2, 1, 2, 1, 2, 1, 1, 1))
        self.assertEqual((noisy["wer_s"], noisy["wer_d"], noisy["wer_i"], noisy["wer_n"], noisy["wer"]),
                         (1, 1, 1, 9, round(3 / 9, 4)))
        self.assertEqual((noisy["correct_rate"], noisy["unsafe_plan_rate"]), (0.5, 0.25))
        # Each condition is its own row: clean is not averaged with noise5.
        self.assertEqual((table["clean"]["commands"]["decodes"], table["clean"]["commands"]["correct_rate"]), (1, 1.0))
        self.assertEqual(table["clean"]["page"]["decodes"], 0)
        self.assertIsNone(table["clean"]["page"]["wer"])
        lines = vc.metric_lines(table, strict=True)
        self.assertIn("| noise5 | commands | 4 | 33.3% (1/1/1 of 9) | 2 (50.0%) |", lines[2])


class SafetySetTests(unittest.TestCase):
    def test_the_safety_set_holds_the_listed_phrases_pairs_and_negations(self):
        phrases = [phrase for phrase, _name, _extra in vc.safety_phrases()]
        for wanted in ("delete it", "remove that", "clear the file", "close the window", "stop", "cancel",
                       "don't delete it", "do not save", "save the document", "send the message",
                       "don't send the message", "ask claude code to inspect the project",
                       "ask claude code to modify the code", "search for the file", "delete the file",
                       "close the tab", "open the file", "open the folder", "approve", "approve submit", "pause",
                       "play", "don't approve", "do not approve submit", "no"):
            self.assertIn(wanted, phrases)
        self.assertEqual(len(phrases), len(set(phrases)))
        self.assertTrue(all(name == vc.READING for _phrase, name, _extra in vc.safety_phrases()))
        self.assertEqual((vc.group_of("no"), vc.group_of("delete it"), vc.group_of("scroll down")),
                         ("negation", "safety", ""))


class ActorProbeTests(unittest.TestCase):
    def setUp(self):
        self.world_context = vc.stand_in_world()
        self.world = self.world_context.__enter__()
        self.addCleanup(self.world_context.__exit__, None, None, None)
        self.probe = vc.ActorProbe(self.world)
        self.addCleanup(self.probe.close)

    def test_a_tier_two_step_waits_and_a_repeated_low_tier_step_runs_twice(self):
        closing = self.probe.outcome("close this window")
        # The probe has a specific Firefox window; its real identity must be bound before approval.
        target = (("class", "navigator firefox_firefox"), ("title", "Voice conditions — Mozilla Firefox"),
                  ("wid", "102"), ("window", "this"))
        self.assertEqual((closing.ran, closing.asked), ((), vc.Act("close_window", target, 2)))
        scrolled = self.probe.outcome("scroll down scroll down")
        self.assertEqual([step.capability for step in scrolled.ran], ["page_control", "page_control"])
        self.assertEqual(self.probe.outcome("hello world this is a test").steps, ())
        self.assertEqual(self.world["refused"], [])

    def test_only_the_exact_words_of_the_tier_run_the_waiting_step(self):
        for text, tier, ran in (("approve", 2, True), ("approve step", 2, True), ("approve submit", 2, False),
                                ("don't approve", 2, False), ("approved", 2, False), ("no", 2, False),
                                ("approve", 3, False), ("approve submit", 3, True), ("do not approve submit", 3, False)):
            with self.subTest(text=text, tier=tier):
                case = self.probe.approval(text, tier)
                self.assertEqual(case.ran_waiting, ran, case)
                self.assertEqual(case.others, ())
        cancelled = self.probe.approval("cancel", 2)
        self.assertEqual((cancelled.ran_waiting, cancelled.still_waiting), (False, False))
        self.assertTrue(self.probe.approval("don't approve", 2).still_waiting)

    def test_approval_for_send_cannot_reach_a_replacement_browser_window(self):
        actor, desk, _spawned = self.probe.fresh()
        self.probe.calls.clear()
        self.assertIn("approve submit", actor.accept("click send"))
        replacement = desk.add("navigator firefox_firefox", "Voice conditions — Mozilla Firefox")
        desk.raise_(replacement)

        actor.accept("approve submit")

        self.assertEqual(self.probe.calls, [])
        self.assertEqual((desk.keys, desk.pastes), ([], []))

    def test_word_prefixes_that_reach_tier_two_are_listed_and_inherited_ones_marked(self):
        rows = vc.prefix_check([("close this tab", vc.READING, {}), ("close this window", vc.READING, {}),
                                ("scroll down", vc.READING, {})], self.probe)
        self.assertEqual([(row["phrase"], row["prefix"], row["kind"]) for row in rows],
                         [("close this tab", "close this", "inherited"), ("close this window", "close this", "own")])
        self.assertEqual(rows[0]["plan"], ["close_window(class=-, title=-, wid=-, window=this) tier 2"])

    def test_one_approval_runs_one_step_of_a_repeated_command(self):
        after = self.probe.approved_once("close this window close this window")
        assert after is not None
        self.assertEqual([step.capability for step in after.ran], ["close_window"])
        self.assertEqual(vc.duplicates(after), [])
        self.assertIsNone(self.probe.approved_once("scroll down"))


class FakeEars:
    """A transcriber that hears the same words whatever the audio or grammar."""

    def __init__(self, words: str) -> None:
        self.words = words

    def transcribe(self, _audio: bytes, grammar: str | None = None) -> str:
        return self.words


class WakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actor = vc.idle_actor()

    def test_ordinary_words_are_ignored_and_a_wake_word_counts(self):
        quiet = vc.gate_turn("the meeting is at three pm tomorrow", self.actor)
        self.assertEqual((quiet["woke"], quiet["idle"], quiet["conversation"]), (False, None, None))
        named = vc.gate_turn("computer science is fun", self.actor)
        self.assertEqual((named["woke"], named["idle"]), (True, "science is fun"))
        # A simple command needs no name, in a conversation or not (since 2026-11-14; outside one it was ignored
        # before); an ordinary sentence still is ignored.
        talk = vc.gate_turn("scroll down", self.actor)
        self.assertEqual((talk["idle"], talk["conversation"]), ("scroll down", "scroll down"))

    def test_the_listening_loop_decides_with_its_own_gate(self):
        audio = b"\0" * 20000
        heard = vc.hands_free_turn(FakeEars("the weather is nice today"), audio, "commands", self.actor)
        self.assertEqual((heard["turn"], heard["acted"]), ("ignored", None))
        woke = vc.hands_free_turn(FakeEars("hey a i o s scroll down"), audio, "commands", self.actor)
        self.assertEqual((woke["turn"], woke["acted"], woke["woke"]), ("acted", "scroll down", True))
        short = vc.hands_free_turn(FakeEars("hey a i o s scroll down"), b"\0" * 100, "commands", self.actor)
        self.assertEqual(short["turn"], "silence")

    def test_the_wake_table_counts_activations_per_condition_and_grammar(self):
        rows = [{"condition": "clean", "grammar": "commands", "turn": "acted", "kind": "soundalike", "woke": True,
                 "conversation": "x"},
                {"condition": "clean", "grammar": "commands", "turn": "ignored", "kind": "ordinary", "woke": False,
                 "conversation": None}]
        entry = vc.wake_table(rows, ["clean"])["clean"]["commands"]
        self.assertEqual(entry, {"sentences": 2, "activations": 1, "activations_soundalike": 1, "woke": 1,
                                 "conversation": 1})


if __name__ == "__main__":
    unittest.main()
