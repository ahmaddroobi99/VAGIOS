"""Patch identity, cancellation and exact recovery use disposable local files only."""

from pathlib import Path
from types import SimpleNamespace
import stat

import pytest

from voice_os import patches
from voice_os.cancel import CancelToken, Cancelled
from voice_os.files import ApprovedRoot, FileLibrary
from tests.grants import granted, with_grant

ORIGINAL = "def total(values):\n    return sum(values)\n"
PROPOSED = 'def total(values):\n    """Add values."""\n    return sum(values)\n'


@pytest.fixture
def proposal(tmp_path, monkeypatch):
    root = tmp_path / "approved"
    source = root / "src"
    source.mkdir(parents=True)
    path = source / "app.py"
    path.write_text(ORIGINAL)
    ctx = SimpleNamespace(notes={}, files=FileLibrary((ApprovedRoot("demo", root),)), cancel=CancelToken())
    monkeypatch.setattr(patches, "PATCHES", tmp_path / "previews")
    with granted("file_write"):  # the proposal's preview, saved as its capability's step would save it
        patches._check_and_save("demo", path, "src/app.py", "add a docstring", ORIGINAL, PROPOSED, ctx)
    return root, path, ctx


@with_grant("file_write")
def test_apply_refuses_parent_redirect_outside_approved_root(proposal, tmp_path):
    root, path, ctx = proposal
    outside = tmp_path / "unapproved"
    outside.mkdir()
    foreign = outside / "app.py"
    foreign.write_text(ORIGINAL)
    path.parent.rename(root / "old_src")
    (root / "src").symlink_to(outside, target_is_directory=True)
    said = patches.run_apply_change({}, ctx)
    assert foreign.read_text() == ORIGINAL, said
    assert not ctx.notes["patch"].applied


@with_grant("file_write")
def test_undo_refuses_parent_redirect_outside_approved_root(proposal, tmp_path):
    root, path, ctx = proposal
    patches.run_apply_change({}, ctx)
    outside = tmp_path / "unapproved"
    outside.mkdir()
    foreign = outside / "app.py"
    foreign.write_text(PROPOSED)
    path.parent.rename(root / "old_src")
    (root / "src").symlink_to(outside, target_is_directory=True)
    said = patches.run_undo_change({}, ctx)
    assert foreign.read_text() == PROPOSED, said
    assert ctx.notes["patch"].applied


@with_grant("file_write")
def test_stop_during_backup_prevents_source_write(proposal, monkeypatch):
    _, path, ctx = proposal
    if hasattr(patches, "_save_private"):
        save = patches._save_private

        def cancel_after_backup(path, *args, **kwargs):
            result = save(path, *args, **kwargs)
            if path.suffix == ".orig":
                ctx.cancel.cancel()
            return result

        monkeypatch.setattr(patches, "_save_private", cancel_after_backup)
    else:
        write = Path.write_text

        def cancel_after_backup(path, *args, **kwargs):
            result = write(path, *args, **kwargs)
            if path.suffix == ".orig":
                ctx.cancel.cancel()
            return result

        monkeypatch.setattr(Path, "write_text", cancel_after_backup)
    try:
        patches.run_apply_change({}, ctx)
    except Cancelled:
        pass
    assert ctx.cancel.cancelled, "The backup cancellation injection must run."
    assert path.read_text() == ORIGINAL, "The source changed after Stop during backup creation."


@with_grant("file_write")
def test_cancelled_model_reply_cannot_publish_a_proposal(proposal, monkeypatch):
    root, path, ctx = proposal
    ctx.notes.clear()

    def ask(*args, **kwargs):
        ctx.cancel.cancel()
        return SimpleNamespace(text=f"```python\n{PROPOSED}```", problem="")

    ctx.local_model = SimpleNamespace(ready=lambda: "", ask=ask)
    monkeypatch.setattr(patches, "resolve", lambda *args: (ApprovedRoot("demo", root), ""))
    count = len(list(patches.PATCHES.glob("*.diff")))
    try:
        patches.run_propose_change({"project": "this", "file": "src/app.py", "instruction": "add a docstring"}, ctx)
    except Cancelled:
        pass
    assert "patch" not in ctx.notes, "A model reply received after Stop still created a pending proposal."
    assert len(list(patches.PATCHES.glob("*.diff"))) == count
    assert path.read_text() == ORIGINAL


@with_grant("file_write")
def test_undo_preserves_original_crlf_bytes(proposal, monkeypatch):
    root, path, ctx = proposal
    original_bytes = ORIGINAL.replace("\n", "\r\n").encode()
    path.write_bytes(original_bytes)
    path.chmod(0o755)
    ctx.notes.clear()
    ctx.local_model = SimpleNamespace(ready=lambda: "", ask=lambda *a, **k: SimpleNamespace(
        text=f"```python\n{PROPOSED}```", problem=""))
    monkeypatch.setattr(patches, "resolve", lambda *args: (ApprovedRoot("demo", root), ""))
    said = patches.run_propose_change({"project": "this", "file": "src/app.py", "instruction": "add a docstring"}, ctx)
    assert said.startswith("Proposed change"), said
    patches.run_apply_change({}, ctx)
    assert ctx.notes["patch"].diff_file.with_suffix(".orig").read_bytes() == original_bytes
    patches.run_undo_change({}, ctx)
    assert path.read_bytes() == original_bytes, "Undo changed the original file's line endings."
    assert path.stat().st_mode & 0o777 == 0o755


@with_grant("file_write")
def test_redirect_at_replace_cannot_write_foreign_file(proposal, tmp_path, monkeypatch):
    root, path, ctx = proposal
    outside = tmp_path / "unapproved"
    outside.mkdir()
    foreign = outside / "app.py"
    foreign.write_text(ORIGINAL)
    replace = patches.os.replace

    def redirect_then_replace(*args, **kwargs):
        path.parent.rename(root / "old_src")
        (root / "src").symlink_to(outside, target_is_directory=True)
        return replace(*args, **kwargs)

    monkeypatch.setattr(patches.os, "replace", redirect_then_replace)
    patches.run_apply_change({}, ctx)
    assert foreign.read_text() == ORIGINAL


@with_grant("file_write")
def test_identical_replacement_file_does_not_inherit_approval(proposal):
    _, path, ctx = proposal
    path.rename(path.with_suffix(".old"))
    path.write_text(ORIGINAL)
    patches.run_apply_change({}, ctx)
    assert path.read_text() == ORIGINAL
    assert not ctx.notes["patch"].applied


@with_grant("file_write")
def test_current_project_permission_is_rechecked(proposal):
    _, path, ctx = proposal
    ctx.files = FileLibrary(())
    patches.run_apply_change({}, ctx)
    assert path.read_text() == ORIGINAL
    assert not ctx.notes["patch"].applied


@with_grant("file_write")
def test_apply_undo_can_repeat_with_verified_new_identities(proposal):
    _, path, ctx = proposal
    for _ in range(2):
        said = patches.run_apply_change({}, ctx)
        assert patches.verify_apply_change({}, ctx, said)[0], said
        assert path.read_text() == PROPOSED
        said = patches.run_undo_change({}, ctx)
        assert patches.verify_undo_change({}, ctx, said)[0], said
        assert path.read_text() == ORIGINAL


@with_grant("file_write")
def test_cancel_after_replace_keeps_an_undoable_record(proposal, monkeypatch):
    _, path, ctx = proposal
    replace = patches.os.replace

    def cancel_after_replace(*args, **kwargs):
        result = replace(*args, **kwargs)
        ctx.cancel.cancel()
        return result

    with monkeypatch.context() as m:
        m.setattr(patches.os, "replace", cancel_after_replace)
        try:
            patches.run_apply_change({}, ctx)
        except Cancelled:
            pass
    assert path.read_text() == PROPOSED
    assert ctx.notes["patch"].applied
    ctx.cancel = CancelToken()
    said = patches.run_undo_change({}, ctx)
    assert patches.verify_undo_change({}, ctx, said)[0], said
    assert path.read_text() == ORIGINAL


@with_grant("file_write")
def test_completed_write_survives_parent_access_loss(proposal, monkeypatch):
    _, path, ctx = proposal
    replace = patches.os.replace

    def replace_then_revoke_access(*args, **kwargs):
        result = replace(*args, **kwargs)
        path.parent.chmod(0)
        return result

    try:
        with monkeypatch.context() as m:
            m.setattr(patches.os, "replace", replace_then_revoke_access)
            said = patches.run_apply_change({}, ctx)
    finally:
        path.parent.chmod(0o755)
    assert path.read_text() == PROPOSED
    assert ctx.notes["patch"].applied, said
    assert ctx.notes["patch"].after is not None
    assert said.startswith("Applied the change"), said
    undone = patches.run_undo_change({}, ctx)
    assert patches.verify_undo_change({}, ctx, undone)[0], undone


@with_grant("file_write")
def test_recycled_inode_does_not_inherit_approval(proposal, monkeypatch):
    _, path, ctx = proposal
    snapshot = ctx.notes["patch"].before
    identity = patches.patchfiles._identity
    before_time = path.stat().st_ctime_ns
    path.unlink()
    path.write_text(ORIGINAL)
    assert path.stat().st_ctime_ns != before_time
    # Filesystems can recycle inode numbers immediately. Simulate that metadata
    # deterministically while retaining real directory identities and ctime.
    monkeypatch.setattr(patches.patchfiles, "_identity", lambda info: (
        snapshot.identity if stat.S_ISREG(info.st_mode) else identity(info)))
    said = patches.run_apply_change({}, ctx)
    assert path.read_text() == ORIGINAL, said
    assert not ctx.notes["patch"].applied


def test_no_way_of_proposing_keeps_a_change_to_a_file_the_tests_run(tmp_path, monkeypatch):
    """conftest.py runs with the tests that apply runs: no proposal path (one file, a fix's set, a new file) keeps one."""
    root = tmp_path / "approved"
    (root / "tests").mkdir(parents=True)
    conftest = root / "conftest.py"
    conftest.write_text(ORIGINAL)
    created = root / "tests" / "conftest.py"
    ctx = SimpleNamespace(notes={}, files=FileLibrary((ApprovedRoot("demo", root),)), cancel=CancelToken())
    monkeypatch.setattr(patches, "PATCHES", tmp_path / "previews")
    makers = (
        lambda: patches._check_and_save("demo", conftest, "conftest.py", "tidy", ORIGINAL, PROPOSED, ctx),
        lambda: patches.save_changeset("demo", "fix the failing tests", [
            patches.Edit(conftest, "conftest.py", ORIGINAL, PROPOSED, patches.patchfiles.capture(root, conftest))], ctx),
        lambda: patches.save_new_file("demo", created, "tests/conftest.py", "tests", PROPOSED, ctx,
                                      patches.patchfiles.capture_absent(root, created)),
    )
    for make in makers:
        said = make()
        applied = patches.run_apply_change({}, ctx)
        assert (conftest.read_text(), created.exists()) == (ORIGINAL, False), (said, applied)
        assert "patch" not in ctx.notes, said
    assert not list((tmp_path / "previews").glob("*.diff"))


@with_grant("file_write")
def test_public_existing_backup_is_refused(proposal):
    _, path, ctx = proposal
    backup = ctx.notes["patch"].diff_file.with_suffix(".orig")
    backup.write_bytes(ORIGINAL.encode())
    backup.chmod(0o644)
    said = patches.run_apply_change({}, ctx)
    assert path.read_text() == ORIGINAL, said
    assert not ctx.notes["patch"].applied
