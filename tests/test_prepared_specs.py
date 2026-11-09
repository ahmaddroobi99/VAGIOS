"""Approvals cover the prepared action, and stored steps keep the target actually observed."""

from dataclasses import replace

from tests.test_controls import _actor
from tests.test_dictation import Desk
from tests.test_hints import TOOLBAR, _setup
from voice_os import hints
from voice_os.approvals import digest
from voice_os.contracts import ActionSpec
from voice_os.registry import CAPABILITIES


def test_a_bound_spec_cannot_be_reclaimed_for_another_windows_hints():
    desk, wid, actor = _setup(TOOLBAR, cls="navigator firefox", title="Page — Mozilla Firefox")
    runtime = actor.runtime
    spec = runtime.spec_for("click number one")
    assert isinstance(spec, ActionSpec)
    target = CAPABILITIES[spec.capability].locate(spec.arguments, runtime)
    bound = replace(spec, target=target)
    other = desk.add("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
    desk.active, desk.order = other, [other, wid]
    hints.run_show_hints({}, runtime)
    acted = []
    runtime.capabilities = {**CAPABILITIES, "click_hint": replace(CAPABILITIES["click_hint"],
                           run=lambda args, ctx: acted.append(other) or "Clicked.")}
    said = runtime.run_spec(bound)
    assert acted == []
    assert "changed" in said.casefold()


def test_the_real_orchestrator_persists_the_bound_spec_before_asking(tmp_path):
    desk = Desk()
    wid = desk.add("navigator firefox", "Chat — Mozilla Firefox")
    desk.raise_(wid)
    actor = _actor(desk, tasks=tmp_path / "tasks.sqlite3")
    said = actor._run_steps(["click send", "what windows are open"], goal="send then look")
    assert "approve submit" in said
    stored = actor.tasks.recent(1)[0]
    bound = stored.specs[0]
    assert bound is not None and bound.target.identity
    assert bound.target.window_id == wid
    assert actor.runtime.ticket.digest == digest({"spec_digest": bound.digest()})
    assert actor.runtime.pending.steps[0].prepared == bound


def test_same_length_summary_changes_invalidate_its_preview(tmp_path):
    (tmp_path / "Documents").mkdir()
    actor = _actor(Desk())
    runtime = actor.runtime
    runtime.home = tmp_path
    runtime.notes["summary"] = "The original private words."
    said = actor.accept("save the summary to a text file called notes")
    assert "approve" in said
    runtime.notes["summary"] = "The replaced private words."
    said = actor.accept("approve")
    assert list((tmp_path / "Documents").iterdir()) == []
    assert "changed" in said.casefold()


def test_changing_the_pending_goal_invalidates_the_grant():
    desk = Desk()
    wid = desk.add("navigator firefox", "Chat — Mozilla Firefox")
    desk.raise_(wid)
    actor = _actor(desk)
    runtime = actor.runtime
    acted = []
    runtime.capabilities = {**CAPABILITIES, "click_control": replace(CAPABILITIES["click_control"],
                           run=lambda args, ctx: acted.append(True) or "Clicked.")}
    assert "approve submit" in actor.accept("click send")
    runtime.pending.goal = "A different action."
    said = actor.accept("approve submit")
    assert acted == []
    assert "no longer valid" in said
