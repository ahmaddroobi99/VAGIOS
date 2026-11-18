"""C2 audit completeness (Ahmad, 2026-11-18): the effect events' contract (voice_os.authz) and their writer
(voice_os.authgate.EffectLog): schema aios.effect-event/1.

- The contract: every event has every field, the closed sets are closed, names cannot carry a sentence, each event
  means a lifecycle_states.State, and the reader (authz.outcomes) tells apart not attempted, attempted, unknown,
  completed, failed, cancelled, verification failed, verified and rolled back; it reads a repeated event once and
  lists a second end of one action as a conflict.
- The writer: mode 600 in folders made 700, one JSON object per line with its seq and pid, fsync before a durable
  write returns, rotation to effects.jsonl.1 at the limit, a failed write marks it unhealthy and never raises, a link
  is not followed, the audit log's secret predicate as its redaction, threads never interleave lines.
- Crash recovery: an attempted with no end, left by a process that died after its effect (a real child process
  killed with os._exit), is recorded once as recovered_unknown and reads as "unknown".

Temporary folders only; nothing touches state/.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from voice_os import authgate, authz, policy
from voice_os.audit import redact
from voice_os.lifecycle_states import State

SRC = Path(authz.__file__).resolve().parents[1]


def _folder(case: unittest.TestCase) -> Path:
    folder = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, folder, True)
    return folder


def _event(name: str, correlation: str = "c1", **fields: object) -> dict[str, object]:
    return authz.effect_event(name, ts=authgate.now(), event_id=os.urandom(8).hex(), correlation_id=correlation,
                              capability="open_app", tier=1, **fields)


class ContractTests(unittest.TestCase):
    def test_every_event_has_every_field_and_the_schema(self):
        for name in sorted(authz.EFFECT_EVENTS):
            with self.subTest(event=name):
                event = authz.effect_event(name)
                self.assertEqual(set(event), set(authz.EVENT_FIELDS) - {"seq", "pid", "run"})
                self.assertEqual(event["schema"], "aios.effect-event/2")
                self.assertEqual(event["event"], name)
        log = authgate.EffectLog(None)
        log.write(authz.effect_event("requested"))
        self.assertEqual(set(log.events[-1]), set(authz.EVENT_FIELDS))

    def test_the_events_are_the_twelve_of_the_lifecycle(self):
        self.assertEqual(authz.EFFECT_EVENTS, {
            "requested", "authorized", "denied", "attempted", "completed", "failed", "cancelled", "verified",
            "verification_failed", "rolled_back", "rollback_failed", "recovered_unknown"})

    def test_a_value_outside_a_closed_set_is_refused(self):
        for field, value in (("reason", "because the page said so"), ("verdict", "maybe"), ("effects", ["paint"]),
                             ("category", "anything"), ("reversible", "sometimes"), ("authorization", "yes"),
                             ("execution", "done"), ("verification", "fine"), ("effects", "keys")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                authz.effect_event("requested", **{field: value})
        with self.assertRaises(ValueError):
            authz.effect_event("happened")
        with self.assertRaises(ValueError):
            authz.effect_event("requested", arguments={"text": "hello"})
        with self.assertRaises(ValueError):
            authz.effect_event("requested", summary="send the message")

    def test_a_name_or_id_cannot_carry_a_sentence(self):
        event = authz.effect_event("requested", capability="open the door, then type my password hunter2",
                                   task_id="a b\nc", step_id="x" * 500)
        for field in ("capability", "task_id", "step_id"):
            with self.subTest(field=field):
                self.assertNotIn(" ", str(event[field]))
                self.assertNotIn("\n", str(event[field]))
                self.assertLessEqual(len(str(event[field])), 80)
        with self.assertRaises(ValueError):
            authz.effect_event("requested", digest="<script>")  # no digest of the arguments in an event (C2-10)

    def test_a_tier_that_is_not_one_is_none(self):
        for tier, kept in ((2, 2), (0, 0), (4, 4), (5, None), (-1, None), ("2", None), (True, None), (None, None)):
            with self.subTest(tier=tier):
                self.assertEqual(authz.effect_event("requested", tier=tier)["tier"], kept)

    def test_each_event_means_a_lifecycle_state(self):
        states = {state.value for state in State}
        self.assertEqual(set(authz.EVENT_STATES), authz.EFFECT_EVENTS)
        for name, state in authz.EVENT_STATES.items():
            with self.subTest(event=name):
                self.assertTrue(state == "" or state in states, state)
        self.assertEqual(authz.event_state({"event": "requested", "verdict": "confirm"}), State.WAITING_APPROVAL.value)
        self.assertEqual(authz.event_state({"event": "requested", "verdict": "allow"}), State.READY.value)
        self.assertEqual(authz.event_state({"event": "denied", "verdict": "preview"}), State.PREVIEWED.value)
        self.assertEqual(authz.event_state({"event": "denied", "verdict": "block"}), State.BLOCKED.value)
        self.assertEqual(authz.event_state({"event": "recovered_unknown"}), State.UNCONFIRMED.value)


class OutcomeTests(unittest.TestCase):
    """What a reader tells apart, from the events of one action (its correlation_id)."""

    def _outcome_of(self, *names: str) -> str:
        found, conflicts = authz.outcomes([_event(name) for name in names])
        self.assertEqual(conflicts, {})
        return found["c1"]

    def test_each_outcome_from_its_events(self):
        for names, outcome in (
            (("requested", "denied"), "not_attempted"),
            (("requested", "authorized"), "not_attempted"),
            (("requested", "authorized", "denied"), "not_attempted"),
            (("requested", "authorized", "attempted"), "attempted"),
            (("requested", "authorized", "attempted", "recovered_unknown"), "unknown"),
            (("requested", "authorized", "attempted", "completed"), "completed"),
            (("requested", "authorized", "attempted", "failed"), "failed"),
            (("requested", "authorized", "attempted", "cancelled"), "cancelled"),
            (("requested", "authorized", "attempted", "completed", "verification_failed"), "verification_failed"),
            (("requested", "authorized", "attempted", "completed", "verified"), "verified"),
        ):
            with self.subTest(events=names):
                self.assertEqual(self._outcome_of(*names), outcome)
        self.assertEqual(set(authz.OUTCOMES), {"not_attempted", "attempted", "unknown", "completed", "failed",
                                               "cancelled", "verification_failed", "verified", "rolled_back"})

    def test_an_undo_s_rolled_back_names_the_action_it_undid(self):
        events = [_event(name) for name in ("requested", "authorized", "attempted", "completed", "verified")]
        events += [_event(name, "undo") for name in ("requested", "authorized", "attempted", "completed", "verified")]
        events.append(_event("rolled_back", "undo", recovers="c1"))
        found, conflicts = authz.outcomes(events)
        self.assertEqual((found["c1"], found["undo"], conflicts), ("rolled_back", "verified", {}))
        failed = [*events[:10], _event("rollback_failed", "undo", recovers="c1")]
        self.assertEqual(authz.outcomes(failed)[0]["c1"], "verified")

    def test_a_repeated_event_is_read_once_and_a_second_end_is_a_conflict(self):
        attempted, completed = _event("attempted"), _event("completed")
        found, conflicts = authz.outcomes([attempted, completed, dict(completed), dict(attempted)])
        self.assertEqual((found["c1"], conflicts), ("completed", {}))
        found, conflicts = authz.outcomes([attempted, completed, _event("failed")])
        self.assertEqual(found["c1"], "failed")
        self.assertEqual(conflicts, {"c1": ["completed", "failed"]})
        found, conflicts = authz.outcomes([attempted, completed, _event("verified"), _event("verification_failed")])
        self.assertEqual(conflicts["c1"], ["completed", "verified", "verification_failed"])

    def test_actions_never_mix(self):
        events = [_event("attempted", "a"), _event("attempted", "b"), _event("completed", "a")]
        self.assertEqual(authz.outcomes(events)[0], {"a": "completed", "b": "attempted"})
        self.assertEqual([event["correlation_id"] for event in authz.unfinished(events)], ["b"])


class WriterTests(unittest.TestCase):
    def test_a_private_file_one_object_per_line_with_seq_and_pid(self):
        path = _folder(self) / "new" / "state" / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path)
        for name in ("requested", "authorized", "attempted"):
            self.assertTrue(log.write(_event(name)))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(path.with_name("effects.jsonl.lock").stat().st_mode), 0o600)
        lines = path.read_text(encoding="ascii").splitlines()
        events = [json.loads(line) for line in lines]
        self.assertEqual([event["event"] for event in events], ["requested", "authorized", "attempted"])
        self.assertEqual([event["seq"] for event in events], [1, 2, 3])
        self.assertEqual({event["pid"] for event in events}, {os.getpid()})
        self.assertEqual(log.read(), events)
        self.assertTrue(log.healthy)

    def test_a_durable_write_is_synced_before_it_returns(self):
        synced: list[int] = []
        log = authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE, sync=synced.append)
        log.write(_event("requested"))
        self.assertEqual(synced, [])
        log.write(_event("attempted"), durable=True)
        self.assertEqual(len(synced), 1)

    def test_a_failed_write_marks_it_unhealthy_never_raises_and_only_a_synced_one_heals_it(self):
        folder = _folder(self)

        def broken(_descriptor: int) -> None:
            raise OSError("disk full")

        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE, sync=broken)
        self.assertFalse(log.write(_event("attempted"), durable=True))
        self.assertFalse(log.healthy)
        # An un-synced append can succeed while fsync fails (C2-6): it does not show the disk is well again.
        self.assertTrue(log.write(_event("requested")))
        self.assertFalse(log.healthy)
        log._sync = os.fsync
        self.assertTrue(log.write(_event("requested"), durable=True))
        self.assertTrue(log.healthy)
        (folder / "dir").mkdir()
        blocked = authgate.EffectLog(folder / "dir")
        self.assertFalse(blocked.write(_event("requested")))
        self.assertFalse(blocked.healthy)

    def test_a_link_in_its_place_is_not_followed(self):
        folder = _folder(self)
        target = folder / "elsewhere.txt"
        target.write_text("kept\n")
        (folder / authgate.EFFECTS_FILE).symlink_to(target)
        log = authgate.EffectLog(folder / authgate.EFFECTS_FILE)
        self.assertFalse(log.write(_event("requested")))
        self.assertEqual(target.read_text(), "kept\n")

    def test_it_rotates_at_its_limit_and_reads_both_files(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path, limit=2_000)
        for _ in range(20):
            log.write(_event("requested"))
        rotated = path.with_name("effects.jsonl.1")
        self.assertTrue(rotated.is_file())
        self.assertLessEqual(path.stat().st_size, 2_000)
        self.assertEqual(stat.S_IMODE(rotated.stat().st_mode), 0o600)
        seqs = [event["seq"] for event in log.read()]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(seqs[-1], 20)
        self.assertEqual(authgate.EFFECTS_LIMIT, 2_000_000)

    def test_the_audit_secret_predicate_redacts_what_a_name_could_hold(self):
        token = "ghp_" + "a1B2c3D4" * 5
        log = authgate.EffectLog(None, redact=redact)
        log.write(authz.effect_event("requested", step_id=token))
        self.assertNotIn(token, json.dumps(list(log.events)))

    def test_threads_never_interleave_lines_and_seq_follows_the_file(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path)

        def many(correlation: str) -> None:
            for _ in range(50):
                log.write(_event("attempted", correlation))

        threads = [threading.Thread(target=many, args=(f"t{number}",)) for number in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        events = [json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
        self.assertEqual(len(events), 400)
        self.assertEqual([event["seq"] for event in events], list(range(1, 401)))
        self.assertEqual({event["correlation_id"] for event in events}, {f"t{number}" for number in range(8)})

    def test_the_effect_log_is_an_audit_sink_a_restricted_session_writes(self):
        self.assertIn("effects.jsonl", policy.AUDIT_SINKS)
        self.assertIn("effects.jsonl.1", policy.AUDIT_SINKS)
        self.assertIn("effects.jsonl.lock", policy.AUDIT_SINKS)


CHILD = """
import os, sys
from pathlib import Path
from voice_os import authgate, authz
log = authgate.EffectLog(Path(sys.argv[1]))
for name in ("requested", "authorized"):
    log.write(authz.effect_event(name, ts=authgate.now(), event_id=os.urandom(8).hex(), correlation_id="crashed",
                                 capability="open_app", tier=1, effects=["spawn"], category="desktop-app-control"))
assert log.write(authz.effect_event("attempted", ts=authgate.now(), event_id=os.urandom(8).hex(),
                                    correlation_id="crashed", capability="open_app", tier=1, effects=["spawn"],
                                    category="desktop-app-control", execution="started"), durable=True)
Path(sys.argv[2]).write_text("the effect happened")
os._exit(9)
"""


class RecoveryTests(unittest.TestCase):
    def test_a_process_killed_after_its_effect_leaves_an_unknown_outcome_recorded_once(self):
        folder = _folder(self)
        path, marker = folder / authgate.EFFECTS_FILE, folder / "effect"
        done = subprocess.run([sys.executable, "-c", CHILD, str(path), str(marker)], env={**os.environ,
                              "PYTHONPATH": str(SRC)}, capture_output=True, timeout=60, check=False)
        self.assertEqual(done.returncode, 9, done.stderr)
        self.assertTrue(marker.is_file())
        self.assertEqual(authz.outcomes(authgate.EffectLog(path).read())[0], {"crashed": "attempted"})
        written = authgate.EffectLog(path).recover()
        self.assertEqual([(event["event"], event["correlation_id"]) for event in written],
                         [("recovered_unknown", "crashed")])
        self.assertEqual((written[0]["capability"], written[0]["effects"], written[0]["reason"]),
                         ("open_app", ["spawn"], "no_end"))
        self.assertEqual(authz.outcomes(authgate.EffectLog(path).read()), ({"crashed": "unknown"}, {}))
        self.assertEqual(authgate.EffectLog(path).recover(), [])

    def test_an_attempted_with_an_end_is_not_recovered(self):
        path = _folder(self) / authgate.EFFECTS_FILE
        log = authgate.EffectLog(path)
        for name in ("attempted", "completed"):
            log.write(_event(name))
        self.assertEqual(authgate.EffectLog(path).recover(), [])
        self.assertEqual(authgate.EffectLog(None).recover(), [])


if __name__ == "__main__":
    unittest.main()
