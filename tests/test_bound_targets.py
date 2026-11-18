"""M8.1: approval cannot be redirected by changes to a window, tab, file, project or job."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from tests.test_dictation import Desk
from tests.test_m2 import step
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from voice_os.cancel import CancelToken
from voice_os.files import load_library
from voice_os.registry import CAPABILITIES
from voice_os.runtime import Runtime
from voice_os.task import Task
from voice_os import targets
from voice_os.contracts import TargetRef


def _process(root, pid, start, program="firefox"):
    """A kernel-format process lifetime; no fake PID is looked up on the host."""
    directory = root / str(pid)
    directory.mkdir(parents=True, exist_ok=True)
    fields = ["S", 1, pid, pid, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 20, 0, 1, 0, start]
    (directory / "stat").write_text(f"{pid} ({program}) " + " ".join(map(str, fields)))
    (directory / "status").write_text("Uid:\t1000\t1000\t1000\t1000\n")
    (directory / "cmdline").write_bytes(f"/usr/bin/{program}\0".encode())


def test_changed_window_cannot_receive_an_approved_click():
    desk = Desk()
    first = desk.add("navigator firefox", "Settings — Mozilla Firefox")
    second = desk.add("code code", "README.md - project - Visual Studio Code")
    desk.raise_(first)
    calls = []
    cap = replace(CAPABILITIES["click_control"], tier=2,
                  run=lambda args, ctx: calls.append(ctx.desktop.active_window().id) or "Clicked.")
    runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
    assert "approve" in runtime.command("click save")
    desk.raise_(second)
    said = runtime.approve("approve")
    assert calls == []
    assert "changed" in said.casefold()
    assert not runtime.audit.records[-1]["verified"]


def test_project_resolved_from_this_does_not_change_while_approval_waits():
    with TemporaryDirectory() as folder:
        base = Path(folder)
        for name in ("one", "two"):
            (base / name).mkdir()
        roots = base / "roots.txt"
        roots.write_text(f"one\t{base / 'one'}\ntwo\t{base / 'two'}\n")
        desk = Desk()
        first = desk.add("code code", "README.md - one - Visual Studio Code")
        second = desk.add("code code", "README.md - two - Visual Studio Code")
        desk.raise_(first)
        calls = []
        cap = replace(CAPABILITIES["run_tests"], run=lambda args, ctx: calls.append(True) or "Ran.")
        runtime = Runtime(desk, CancelToken(), files=load_library(roots), capabilities={cap.name: cap}, gateway=memory_gateway())
        assert "approve" in runtime.command("run the tests")
        desk.raise_(second)
        runtime.approve("approve")
        assert calls == []


def test_replaced_download_does_not_consume_the_original_files_approval():
    with TemporaryDirectory() as folder:
        home = Path(folder)
        (home / "Downloads").mkdir()
        (home / "Documents").mkdir()
        source = home / "Downloads/report.pdf"
        source.write_bytes(b"the approved file")
        runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
        runtime.home = home
        task = Task("move", "Move report.pdf.", 2,
                    [step("move_download", {"file": "report.pdf", "to": "documents"})])
        assert "approve" in runtime.execute(task)
        replacement = source.with_name("replacement.pdf")
        replacement.write_bytes(b"a different file")
        replacement.replace(source)
        runtime.approve("approve")
        assert source.read_bytes() == b"a different file"
        assert not (home / "Documents/report.pdf").exists()


def test_new_job_does_not_consume_approval_to_cancel_an_older_job():
    current = [SimpleNamespace(id="old", pid=10, ticks=42, agent="codex")]
    calls = []
    cap = replace(CAPABILITIES["cancel_agent_job"], tier=2,
                  run=lambda args, ctx: calls.append(current[0].id) or "Cancelled.")
    runtime = Runtime(Desk(), CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
    runtime.agent_jobs = SimpleNamespace(running=lambda agent: list(current))
    assert "approve" in runtime.command("cancel the codex job")
    current[:] = [SimpleNamespace(id="new", pid=10, ticks=99, agent="codex")]
    runtime.approve("approve")
    assert calls == []


def test_tab_identity_matters_even_when_title_and_url_are_unchanged():
    from tests.test_bridge_results import BridgeScreen, ClickDesk

    desk = ClickDesk()
    screen = BridgeScreen(desk)
    calls = []
    cap = replace(CAPABILITIES["page_control"], tier=2,
                  run=lambda args, ctx: calls.append(True) or "Back.")
    runtime = Runtime(desk, CancelToken(), screen=screen, capabilities={cap.name: cap}, gateway=memory_gateway())
    assert "approve" in runtime.command("go back")
    screen.page["tab"] = {**screen.page["tab"], "id": 99}
    runtime.approve("approve")
    assert calls == []


def test_go_back_in_code_does_not_act_on_firefox():
    desk = Desk()
    desk.add("navigator firefox", "Page — Mozilla Firefox")
    code = desk.add("code code", "README.md - project - Visual Studio Code")
    desk.raise_(code)
    runtime = Runtime(desk, CancelToken(), gateway=memory_gateway())
    said = runtime.command("go back")
    assert desk.keys == []
    assert "Firefox" in said


def test_a_stored_bound_target_is_not_silently_rebound_on_resume():
    desk = Desk()
    first = desk.add("navigator firefox", "Settings — Mozilla Firefox")
    second = desk.add("code code", "README.md - project - Visual Studio Code")
    desk.raise_(first)
    calls = []
    cap = replace(CAPABILITIES["click_control"], run=lambda args, ctx: calls.append(True) or "Clicked.")
    runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
    spec = runtime.spec_for("click save")
    target = cap.locate(spec.arguments, runtime)
    bound = replace(spec, target=target)
    desk.raise_(second)
    runtime.run_spec(bound)
    assert calls == []


def test_a_stored_contract_cannot_restore_an_old_retry_policy():
    runtime = Runtime(None, CancelToken(), gateway=memory_gateway())
    spec = runtime.spec_for("what windows are open")
    changed = replace(spec, idempotent=False)
    assert runtime.spec_problem(changed)


def test_reused_process_identity_cannot_spend_the_previous_windows_approval():
    desk = Desk()
    wid = desk.add("navigator firefox", "Chat — Mozilla Firefox")
    desk.raise_(wid)
    process = {"pid": 1001}
    desk.pid = lambda window: process["pid"]
    calls = []
    cap = replace(CAPABILITIES["click_control"], run=lambda args, ctx: calls.append(process["pid"]) or "Clicked.")
    runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
    assert "approve submit" in runtime.command("click send")
    process["pid"] = 1002
    runtime.approve("approve submit")
    assert calls == []


def test_tier_one_steps_also_keep_the_browser_tab_identity():
    from tests.test_bridge_results import BridgeScreen, ClickDesk

    desk = ClickDesk()
    screen = BridgeScreen(desk)
    calls = []
    cap = replace(CAPABILITIES["page_control"], run=lambda args, ctx: calls.append(True) or "Back.")
    runtime = Runtime(desk, CancelToken(), screen=screen, capabilities={cap.name: cap}, gateway=memory_gateway())
    spec = runtime.spec_for("go back")
    bound = replace(spec, target=cap.locate(spec.arguments, runtime))
    screen.page["tab"] = {**screen.page["tab"], "id": 99}
    runtime.run_spec(bound)
    assert calls == []


def test_same_pid_with_a_new_lifetime_cannot_spend_a_windows_approval(tmp_path):
    desk = Desk()
    desk.raise_(desk.add("navigator firefox", "Chat — Mozilla Firefox"))
    desk.pid = lambda _wid: 1001
    _process(tmp_path, 1001, 50)
    calls = []
    cap = replace(CAPABILITIES["click_control"], run=lambda args, ctx: calls.append(True) or "Clicked.")
    runtime = Runtime(desk, CancelToken(), capabilities={cap.name: cap}, gateway=memory_gateway())
    runtime.proc = tmp_path
    assert "approve submit" in runtime.command("click send")
    _process(tmp_path, 1001, 99)
    assert "changed" in runtime.approve("approve submit")
    assert calls == []


def test_an_explicit_process_table_requires_readable_window_lifetime(tmp_path):
    desk = Desk()
    desk.raise_(desk.add("navigator firefox", "Chat — Mozilla Firefox"))
    desk.pid = lambda _wid: 1001
    runtime = Runtime(desk, CancelToken(), gateway=memory_gateway())
    runtime.proc = tmp_path
    target = CAPABILITIES["click_control"].locate({"label": "send"}, runtime)
    assert isinstance(target, str)
    assert "process" in target


def test_a_capability_bound_to_a_window_observes_that_window_not_the_foreground(tmp_path):
    from voice_os.windows import binding

    desk = Desk()
    named = desk.add("navigator firefox", "Chat — Mozilla Firefox")
    other = desk.add("code code", "README.md - project - Visual Studio Code")
    desk.raise_(other)
    desk.pid = lambda wid: 1001 if wid == named else 1002
    _process(tmp_path, 1001, 50)
    runtime = Runtime(desk, CancelToken(), gateway=memory_gateway())
    runtime.proc = tmp_path
    args = {"keys": "Return", "times": "1", **binding(desk, named)}
    target = CAPABILITIES["press_keys"].locate(args, runtime)
    assert isinstance(target, TargetRef), target
    assert target.window_id == named
    _process(tmp_path, 1001, 99)
    assert "changed" in targets.changed(target, "press_keys", args, runtime)


def test_a_bound_desktop_action_without_a_window_keeps_its_own_applicability_checks():
    from voice_os.windows import binding

    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    args = {"action": "show_desktop", **binding(runtime.desktop, None)}
    target = CAPABILITIES["key_action"].locate(args, runtime)
    assert isinstance(target, TargetRef), target
    assert target.window_id is None


@pytest.mark.parametrize("name", ["stop_app", "force_stop_app", "restart_app"])
@pytest.mark.parametrize("change", ["replaced", "added", "gone"])
def test_app_targets_keep_the_exact_process_set_and_lifetimes(tmp_path, name, change):
    from tests.test_procctl import AppDesk

    desk = AppDesk()
    first = desk.open("mousepad", "Notes - Mousepad", 1001)
    desk.activate(first)
    _process(tmp_path, 1001, 50, "mousepad")
    runtime = Runtime(desk, CancelToken(), gateway=memory_gateway())
    runtime.proc = tmp_path
    args = {"app": "mousepad"}
    target = CAPABILITIES[name].locate(args, runtime)
    assert isinstance(target, TargetRef)
    assert not targets.changed(target, name, args, runtime)
    if change == "replaced":
        _process(tmp_path, 1001, 99, "mousepad")
    elif change == "added":
        _process(tmp_path, 1002, 77, "mousepad")
        desk.open("mousepad", "Other notes - Mousepad", 1002)
    else:
        desk.close_of(1001)
    assert "changed" in targets.changed(target, name, args, runtime)


@pytest.mark.parametrize("name", ["stop_app", "restart_app"])
def test_process_replacement_while_app_approval_waits_signals_nothing(tmp_path, name):
    from tests.test_procctl import AppDesk

    desk = AppDesk()
    desk.open("mousepad", "Notes - Mousepad", 1001)
    _process(tmp_path, 1001, 50, "mousepad")
    calls = []
    cap = replace(CAPABILITIES[name], run=lambda args, ctx: calls.append(True) or "Signalled.")
    runtime = Runtime(desk, CancelToken(), capabilities={name: cap}, gateway=memory_gateway())
    runtime.proc = tmp_path
    task = Task("quit", "Stop Mousepad.", 2, [step(name, {"app": "mousepad"})])
    assert "approve" in runtime.execute(task)
    _process(tmp_path, 1001, 99, "mousepad")
    assert "changed" in runtime.approve("approve")
    assert calls == []


def _agent_arguments(repo):
    return {"agent": "codex", "request": "explain the code", "repo": str(repo), "name": "demo",
            "version": "0.166.0", "tests": "none", "digest": "none"}


@pytest.mark.parametrize("name", ["start_agent_job", "start_agent_pipeline"])
def test_agent_approval_cannot_start_in_a_replacement_repository(tmp_path, name):
    repo = tmp_path / "demo"
    repo.mkdir()
    arguments = _agent_arguments(repo)
    if name == "start_agent_pipeline":
        arguments = {"steps": "2", **{f"{key}{n}": value if n < 3 else "none"
                      for n in range(1, 4) for key, value in arguments.items()}}
    calls = []
    cap = replace(CAPABILITIES[name], bind=None, run=lambda args, ctx: calls.append(True) or "Started.")
    runtime = Runtime(Desk(), CancelToken(), capabilities={name: cap}, gateway=memory_gateway())
    assert "approve submit" in runtime.execute(Task("agent", "Start the agent.", 3, [step(name, arguments)]))
    repo.rename(tmp_path / "old-demo")
    repo.mkdir()
    assert "changed" in runtime.approve("approve submit")
    assert calls == []


@pytest.mark.parametrize("placeholder", ["-", "none"])
def test_unused_agent_pipeline_repos_do_not_bind_the_current_directory(tmp_path, monkeypatch, placeholder):
    repo = tmp_path / "repo"
    repo.mkdir()
    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    arguments = {"repo1": str(repo), "repo2": str(repo), "repo3": placeholder}
    target = targets.locate("start_agent_pipeline", "project", arguments, runtime)
    assert isinstance(target, TargetRef)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert not targets.changed(target, "start_agent_pipeline", arguments, runtime)


def test_open_file_here_binds_the_remembered_file_without_an_approved_project(tmp_path):
    file = tmp_path / "notes.py"
    file.write_text("print('hello')\n")
    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    runtime.notes["place"] = {"folder": str(tmp_path), "file": str(file)}
    target = CAPABILITIES["open_file_here"].locate({}, runtime)
    assert isinstance(target, TargetRef), target
    other = tmp_path / "other.py"
    other.write_text("print('other')\n")
    runtime.notes["place"]["file"] = str(other)
    assert "changed" in targets.changed(target, "open_file_here", {}, runtime)


def test_move_pointer_to_screen_needs_no_window():
    points = []
    desk = SimpleNamespace(screen_size=lambda: (1000, 800), point=lambda x, y: points.append((x, y)),
                           pointer=lambda: points[-1] if points else (0, 0))
    runtime = Runtime(desk, CancelToken(), gateway=memory_gateway())
    task = Task("point", "Move to the center of the screen.", 1,
                [step("move_pointer", {"place": "center", "of": "screen"})])
    said = runtime.execute(task)
    assert points == [(500, 400)], said
    assert runtime.audit.records[-1]["verified"]


def test_summary_approval_binds_exact_text_even_when_preview_word_count_is_unchanged(tmp_path):
    (tmp_path / "Documents").mkdir()
    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    runtime.home = tmp_path
    runtime.notes["reports"] = [("Page", "The original summary.", "https://example.org/page")]
    task = Task("summary", "Save the summaries.", 2,
                [step("save_summary_file", {"name": "summary", "where": "documents"})])
    assert "approve" in runtime.execute(task)
    runtime.notes["reports"] = [("Page", "The altered summary.", "https://example.org/page")]
    assert "changed" in runtime.approve("approve")
    assert list((tmp_path / "Documents").iterdir()) == []
    assert "original summary" not in str(runtime.audit.records)
    assert "altered summary" not in str(runtime.audit.records)


@pytest.mark.parametrize("name", ["create_file", "create_folder", "save_summary_file"])
def test_folder_targets_reject_parent_directory_replacement(tmp_path, name):
    parent = tmp_path / "Documents"
    parent.mkdir()
    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    runtime.home = tmp_path
    args = {"where": "documents", "name": "notes"}
    target = CAPABILITIES[name].locate(args, runtime)
    assert isinstance(target, TargetRef), target
    parent.rename(tmp_path / "original")
    parent.mkdir()
    assert "changed" in targets.changed(target, name, args, runtime)


def test_a_changed_targets_refusal_names_the_window_or_tab_it_was_bound_to(tmp_path):
    runtime = Runtime(Desk(), CancelToken(), gateway=memory_gateway())
    runtime.home = tmp_path
    generic = "That target changed since you asked, so I did nothing. Say the command again for the target you want."
    title = "Chat — Mozilla Firefox"
    cases = [
        ("press_keys", {"keys": "Return", "times": "1"}, TargetRef("window", title, 7, "bound"),
         f"The window titled {title} changed since you asked, so I did nothing. "
         "Say the command again for the window you want."),
        ("page_control", {"action": "back"}, TargetRef("tab", title, 7, "bound"),
         f"The tab in the window titled {title} changed since you asked, so I did nothing. "
         "Say the command again for the tab you want."),
        # Not bound to a window (the screen, desktop shortcuts): no window to name.
        ("move_pointer", {"place": "center", "of": "screen"}, TargetRef("window", "screen", None, "bound"), generic),
        ("move_download", {"file": "report.pdf", "to": "documents"}, TargetRef("file", "report.pdf", None, "bound"),
         generic),
    ]
    for name, arguments, target, reply in cases:
        assert targets.changed(target, name, arguments, runtime) == reply, name
