"""Bind a capability's target and compare it immediately before execution (M8.1, REQ-P7-003).

Only identities are retained: filesystem metadata and hashes of window/tab/job facts. Observations are data, never
permission. Existing capability-specific binders still own their argument schemas and finer checks.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from voice_os.contracts import TargetRef


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _path(path: Path) -> tuple[str, int, int, int, int]:
    """Directory identity ignores unrelated additions; a file's size/mtime also detect replacements and edits."""
    real = path.resolve()
    try:
        stat = path.stat()
    except OSError:
        return str(real), 0, 0, 0, 0
    return str(real), stat.st_dev, stat.st_ino, 0 if path.is_dir() else stat.st_size, 0 if path.is_dir() else stat.st_mtime_ns


def _window_process(ctx: Any, wid: int) -> tuple[int | None, int | None] | str:
    """Read process lifetime for the real desktop or a supplied process table, never a fake PID on the host."""
    from voice_os.desktop import Desktop
    from voice_os.procctl import ENDED, _root, _stat

    get_pid = getattr(ctx.desktop, "pid", None)
    pid = int(get_pid(wid) or 0) if callable(get_pid) else None
    if not isinstance(ctx.desktop, Desktop) and getattr(ctx, "proc", None) is None:
        return pid, None
    found = _stat(_root(ctx), pid) if pid is not None and pid > 0 else None
    if found is not None:
        _comm, fields = found
        try:
            ticks = int(fields[19])
        except ValueError:
            ticks = 0
        if ticks > 0 and fields[0] not in ENDED:
            return pid, ticks
    return "I could not check the window's process identity, so I did nothing."


def _window(name: str, kind: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    from voice_os.dictation import plain_title, window_in_use
    from voice_os.pagecontrol import _bridge_snapshot
    from voice_os.windows import target_window

    if name == "move_pointer" and arguments.get("of") == "screen":
        from voice_os.keyactions import _screen_size

        size = _screen_size(ctx.desktop)
        if size is None:
            return "I cannot read the screen size, so the pointer did not move."
        return TargetRef(kind, "screen", identity=_digest(size))
    # Existing binders keep exact IDs in their own argument schemas. Their action still checks foreground/focus;
    # this observation adds process lifetime without changing those capability-specific refusal messages.
    explicit = arguments.get("wid", "")
    if name in {"click_hint", "open_option", "install_option", "use_option"}:
        explicit = arguments.get("window", "")
    wid: int | None
    if explicit.isdigit():
        wid = int(explicit)
        if not wid:
            # Desktop shortcuts and filesystem options legitimately have no window; their own checks apply.
            return TargetRef(kind, "no window", identity=_digest(dict(arguments)))
    elif name in {"window_control", "close_window"}:
        last = ctx.notes.get("window") if arguments.get("action") == "restore" else None
        wid, _label, problem = target_window(ctx.desktop, arguments.get("window", "this"),
                                             last if isinstance(last, int) else None)
        if problem:
            return problem
    else:
        current = window_in_use(ctx.desktop)
        wid = current.wid if current is not None else None
        if kind == "tab" and current is not None and current.kind != "browser":
            return "Use the Firefox window you mean, then say that again. I did nothing."
    if wid is None:
        return "Firefox is not open." if kind == "tab" else "I cannot see a window to act on."
    title = plain_title(str(ctx.desktop.title(wid) or ""))
    cls = str(ctx.desktop.wm_class(wid) or "")
    process = _window_process(ctx, wid)
    if isinstance(process, str):
        return process
    facts: list[Any] = [wid, cls, title, *process]
    from voice_os.registry import tier_for

    if kind == "tab" and (tier_for(name, dict(arguments), ctx.capabilities) or 0) >= 1:
        page = _bridge_snapshot(ctx, wid)
        if page is not None:
            tab = getattr(page, "tab", None)
            facts.extend([getattr(tab, "id", None), getattr(tab, "window_id", None), str(page.url)])
    return TargetRef(kind, title, wid, _digest(facts))


def _project(name: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    from voice_os.projects import resolve

    if name == "open_file_here":
        from voice_os.options import place

        _folder, file = place(ctx.notes)
        if file is None:
            return "I have not found a file yet. Say find the main python file, or find the latest version of, and a name."
        return TargetRef("project", file.name, identity=_digest(_path(file)))
    # Agent starts bind concrete repos into their arguments; identity also detects replacing the directory at
    # that same path. Unused pipeline slots are not filesystem paths.
    repos = [value for key, value in sorted(arguments.items())
             if key in {"repo", "repo1", "repo2", "repo3"} and value not in {"-", "none", ""}]
    if repos:
        if not all(Path(repo).is_dir() for repo in repos):
            return "The requested repository is no longer a folder, so I started nothing."
        return TargetRef("project", name, identity=_digest([_path(Path(repo)) for repo in repos]))
    root, problem = resolve(dict(arguments), ctx)
    if root is None:
        return problem
    return TargetRef("project", root.name, identity=_digest(_path(root.path)))


def _file(name: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    from voice_os.folders import FOLDERS
    from voice_os.projects import resolve

    home = Path(getattr(ctx, "home", None) or Path.home())
    if name in {"set_editor_setting", "undo_editor_setting"}:
        # The editor's settings.json (voice_os.editorext): its identity, size and time, as for any file written.
        from voice_os.editorext import settings_file

        path = settings_file(dict(arguments), ctx)
        return TargetRef("file", path.name, identity=_digest(_path(path)))
    if name == "move_download":
        path = home / FOLDERS["downloads"] / arguments["file"]
        return TargetRef("file", path.name, identity=_digest([_path(path), _path(home / FOLDERS[arguments["to"]])]))
    if name == "move_back":
        moved = ctx.notes.get("moved")
        state = [moved, _path(Path(moved[1]))] if isinstance(moved, tuple) else None
        return TargetRef("file", "last moved file", identity=_digest(state))
    if name in {"apply_change", "undo_change"}:
        proposal = ctx.notes.get("patch")
        # Proposal includes the expected contents/identity; its own descriptor-based checks reject changed files.
        return TargetRef("file", "reviewed change", identity=_digest(repr(proposal)))
    root, problem = resolve(dict(arguments), ctx)
    if root is None:
        return problem
    path = root.path / arguments.get("path", arguments.get("file", ""))
    return TargetRef("file", path.name, identity=_digest(_path(path)))


def _job(name: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef:
    from voice_os.agentjobs import board
    from voice_os.agentpipes import pipelines

    if "pipeline" in name:
        pipes = pipelines(ctx).running()
        facts: list[Any] = [(pipe.id, pipe.at()) for pipe in pipes]
    else:
        jobs_board = getattr(ctx, "agent_jobs", None)
        jobs = (jobs_board if jobs_board is not None else board(ctx)).running(arguments.get("agent", ""))
        facts = [(job.id, job.pid, job.ticks) for job in jobs]
    return TargetRef("job", arguments.get("agent", "pipeline"), identity=_digest(facts))


def _app(name: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    if name in {"stop_app", "force_stop_app", "restart_app"}:
        from voice_os.procctl import _app_processes, _key, _root

        found = _app_processes(ctx, _key(arguments["app"]), _root(ctx))
        # An empty/refused set remains a target: the action owns its precise refusal, and a newly appearing
        # process must never inherit that approval. Its problem is also evidence, not permission to signal.
        facts = [sorted((proc.pid, proc.start) for proc in found.mains), found.problem]
        return TargetRef("app", arguments["app"], identity=_digest(facts))
    return TargetRef("app", name, identity=_digest(dict(arguments)))


def _folder(name: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    if name in {"create_file", "create_folder", "save_summary_file"}:
        from voice_os.makefiles import _gathered, _place

        directory, problem = _place(arguments.get("where", ""), ctx)
        if directory is None:
            return problem
        facts: list[Any] = [_path(directory)]
        if name == "save_summary_file":
            # Only the hash leaves this function. A preview's word count cannot identify approved private text.
            facts.append(_digest(_gathered(ctx)))
        return TargetRef("folder", directory.name, identity=_digest(facts))
    return TargetRef("folder", name, identity=_digest(dict(arguments)))


def locate(name: str, kind: str, arguments: Mapping[str, str], ctx: Any) -> TargetRef | str:
    """One locator per target kind; failure to observe a target never permits its action."""
    try:
        if kind in {"window", "tab"}:
            return _window(name, kind, arguments, ctx)
        if kind == "project":
            return _project(name, arguments, ctx)
        if kind == "file":
            return _file(name, arguments, ctx)
        if kind == "job":
            return _job(name, arguments, ctx)
        if kind == "app":
            return _app(name, arguments, ctx)
        if kind == "folder":
            return _folder(name, arguments, ctx)
        # App launches, explicit sites and folders are named by arguments. Their existing implementations own
        # allowlisting, resolution, symlink refusal and verification; there is no implicit active target to inherit.
        return TargetRef(kind, name, identity=_digest(dict(arguments)))
    except Exception:
        return "I could not check that target, so I did nothing. Say it again."


def changed(target: TargetRef, name: str, arguments: Mapping[str, str], ctx: Any) -> str:
    """"" when ``target`` is still what the step acts on; else the refusal, naming the window (or the tab in it) the
    approval was for when the target is one. Other kinds' names can be a capability's, so they are not said."""
    now = locate(name, target.kind, arguments, ctx)
    if isinstance(now, TargetRef) and now.fingerprint() == target.fingerprint():
        return ""
    if target.kind in {"window", "tab"} and target.window_id is not None and target.name:
        what = "window" if target.kind == "window" else "tab"
        place = f"window titled {target.name}" if what == "window" else f"tab in the window titled {target.name}"
        return f"The {place} changed since you asked, so I did nothing. Say the command again for the {what} you want."
    return "That target changed since you asked, so I did nothing. Say the command again for the target you want."
