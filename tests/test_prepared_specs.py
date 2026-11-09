"""Approvals cover the prepared action, and stored steps keep the target actually observed."""

import json
import sqlite3
from dataclasses import replace

from tests.test_controls import _actor
from tests.test_dictation import Desk
from tests.test_hints import TOOLBAR, _setup
from voice_os import hints
from voice_os.approvals import digest
from voice_os.contracts import ActionSpec
from voice_os.registry import CAPABILITIES
from voice_os.taskstore import TaskStore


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


def test_a_stored_unbound_step_whose_words_were_edited_is_not_claimed_by_another_pack(tmp_path):
    """A tier-0 step has no bound target or preview, so a pack may still claim its words when it runs
    (Runtime.run_spec). Its words are covered by the digest, so a row edited to other words is refused on reading,
    and the hints showing now never turn it into a click."""
    desk, _wid, actor = _setup(TOOLBAR, cls="navigator firefox", title="Page — Mozilla Firefox")
    runtime = actor.runtime
    spec = runtime.spec_for("what windows are open")
    assert isinstance(spec, ActionSpec)
    assert not spec.target.identity and not spec.preview_digest
    path = tmp_path / "tasks.sqlite3"
    TaskStore(path).create("t1", "look", ["what windows are open"], [0], "sentence", [replace(spec, action_id="t1:0")])
    db = sqlite3.connect(path)
    row = json.loads(db.execute("SELECT specs FROM tasks").fetchone()[0])
    # Only the words change; the digest is left as it was written.
    row[0]["phrase"] = "click number one"
    db.execute("UPDATE tasks SET specs = ?, steps = ?", (json.dumps(row), json.dumps(["click number one"])))
    db.commit()
    db.close()
    hints.run_show_hints({}, runtime)
    acted = []
    runtime.capabilities = {**CAPABILITIES, "click_hint": replace(CAPABILITIES["click_hint"],
                           run=lambda args, ctx: acted.append(True) or "Clicked.")}
    stored = TaskStore(path).get("t1")
    assert stored is not None
    for kept in stored.specs:
        if kept is not None:
            runtime.run_spec(kept)
    assert acted == []
    assert stored.unreadable == "step 1's stored action could not be used: it was changed after it was stored"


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
