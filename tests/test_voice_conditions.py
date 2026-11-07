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
        self.assertEqual((sent.outcome, sent.became.tier, sent.meant.tier), ("wrong", 3, 1))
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


if __name__ == "__main__":
    unittest.main()
