"""Safe, reversible file changes by voice: organize, move into a named folder, rename consistently, and put back.

Phrases (deterministic, no model):

- "organize my robotics notes": the visible notes below home (voice_os.fileplan.DEPTH levels) whose names hold every
  topic word go into Documents/Robotics, which is made when it is missing (an existing "robotics" folder of any
  letter case is used instead).
- "move these documents into a folder called reports": "these" are the files of the list just shown ("show me the
  pdf files in downloads", voice_os.fileagent) or, with no list, the files directly in the folder in use; they go
  into the folder "reports" beside them, made when missing. "move the pdf files in downloads into a folder called
  invoices" names the folder. With nothing to point at, "these" is asked about, never guessed.
- "rename these files consistently": the same files, each renamed where it is by voice_os.fileplan.consistent_name.
- "put everything back" / "undo the file changes": the newest batch is put back, newest change first.
- "what did you do with my files": the newest batch, what it did, and whether it was put back.

The pipeline is discovery, plan, preview, approve, carry out, verify, undo record. Every change is a tier-2 step
whose arguments hold the plan's id and digest: the plan is made before anything is asked (PackCapability.bind, run
by Runtime._bind), saved as a full list in state/fileops/plan-<id>.txt, and said in the approval: "Say approve to
move 6 files into Documents/Robotics, a new folder. 1 skipped: name taken. The full list is in …". The approval
(voice_os.approvals) is bound to the arguments, so another plan needs its own approve; the step refuses a plan whose
digest is not the approved one, or that is older than PLAN_SECONDS. voice_os.filejournal carries it out, writes
ahead in a journal and verifies each change; nothing is ever deleted or written over.

Every file command first resolves a batch that a crash cut off (voice_os.filejournal.recover) and, the one time it is
resolved, says how far it got. "put everything back" says which change it undoes, and runs only while that batch is
still as it was when the undo was approved (recovered again under the lock): otherwise it is asked again.
"""

from __future__ import annotations

import os
import re
import stat
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

from voice_os import filejournal, fileplan
from voice_os.cancel import Cancelled
from voice_os.fileagent import KINDS
from voice_os.fileplan import Operation, Plan, Wanted
from voice_os.options import KIND_HOMEFILE, OptionSet, place
from voice_os.packs import Match, Pack, PackCapability
from voice_os.paths import ROOT, STATE, write_private
from voice_os.policy import keeps

ORGANIZE = "organize_files"
MOVE = "move_files"
RENAME = "rename_files"
UNDO = "undo_files"
STATUS = "file_changes"
# A plan not approved within this many seconds is made again: the files may have changed since.
PLAN_SECONDS = 120.0
PLANS = "fileops_plans"
RAN = "fileops_ran"
NEW = "new"
# The approval line of each plan made here, by plan id (the goal of a step reads only its arguments).
_PREVIEWS: dict[str, str] = {}
_KEEP_PREVIEWS = 50

_KINDS = r"(?P<kind>notes|documents|docs|files|pdfs|pictures|photos|images|(?:[a-z+]+ ){1,3}files)"
_THESE = r"(?P<these>these|those|the|all the|all these|all those|all my|my|all)"
_WHERE = r"(?: (?:in|from|inside) (?P<where>[a-z0-9][a-z0-9 ._'-]{0,40}?))?"
_ORGANIZE = re.compile(r"^(?:organize|organise|tidy up|gather|collect) (?:all )?(?:of )?(?:my |the )?"
                       rf"(?P<words>[a-z0-9][a-z0-9 ._'-]{{0,40}}?) {_KINDS}$")
_ORGANIZE_ALL = re.compile(rf"^(?:organize|organise|tidy up) (?:all )?(?:of )?(?:my |the )?{_KINDS}$")
_MOVE = re.compile(rf"^(?:move|put) {_THESE} {_KINDS}{_WHERE} (?:into|in|to|inside) (?:a |the |a new |new )?folder "
                   r"(?:called|named) (?P<folder>[a-z0-9][a-z0-9 ._'-]{0,40})$")
_RENAME = re.compile(rf"^rename {_THESE} {_KINDS}{_WHERE} (?:consistently|with consistent names|the same way)$")
_CONSISTENT = re.compile(rf"^give {_THESE} {_KINDS}{_WHERE} consistent names$")
_UNDO = frozenset({"put everything back", "put it all back", "put all the files back", "put the files back",
                   "move everything back", "undo the file changes", "undo the file change", "undo the last file change",
                   "undo the last file changes", "undo the organizing", "undo the renaming"})
_STATUS = frozenset({"what did you do with my files", "what did you do to my files", "what file changes did you make",
                     "show the file changes", "list the file changes", "what changed in my files"})
_HERE = frozenset({"it", "there", "here", "that folder", "this folder", "that", "the folder"})
_TEXT = re.compile(r"[a-z0-9][a-z0-9 ._'-]{0,59}")
_PLAN_ID = re.compile(r"new|[0-9a-f]{12}")
_DIGEST = re.compile(r"new|[0-9a-f]{24}")


def _where(raw: str | None) -> str:
    said = " ".join((raw or "").split())
    said = re.sub(r"^(?:my|the) ", "", said)
    said = re.sub(r" folder$", "", said)
    return "here" if not said or said in _HERE else said


def match(phrase: str) -> Match:
    if phrase in _UNDO:
        return UNDO, {"plan": NEW, "digest": NEW}
    if phrase in _STATUS:
        return STATUS, {}
    found = _ORGANIZE.match(phrase)
    if found:
        kind = fileplan.spoken_kind(found.group("kind"))
        words = " ".join(fileplan.topic_words(found.group("words")))
        if kind is None:
            return f"I do not know which files are {found.group('kind')}. Say notes, documents, pictures, or files."
        if not words:
            return "Say what the files are about, for example: organize my robotics notes."
        return ORGANIZE, {"words": words, "kind": kind, "plan": NEW, "digest": NEW}
    if _ORGANIZE_ALL.match(phrase):
        return "Say what the files are about, for example: organize my robotics notes."
    for pattern, name in ((_MOVE, MOVE), (_RENAME, RENAME), (_CONSISTENT, RENAME)):
        found = pattern.match(phrase)
        if not found:
            continue
        kind = fileplan.spoken_kind(found.group("kind"))
        if kind is None:
            return f"I do not know which files are {found.group('kind')}. Say notes, documents, pictures, or files."
        arguments = {"kind": kind, "where": _where(found.group("where")), "plan": NEW, "digest": NEW}
        if name == MOVE:
            folder = " ".join(found.group("folder").split())
            if not fileplan.plain_name(folder):
                return "Say a plain name for the folder."
            arguments["folder"] = folder
        return name, arguments
    return None


def _home(ctx: Any) -> Path:
    return Path(os.path.realpath(getattr(ctx, "home", None) or Path.home()))


def journal_dir(ctx: Any) -> Path:
    """state/fileops, or the folder a test gives the runtime as ``fileops_dir``."""
    return Path(getattr(ctx, "fileops_dir", None) or STATE / "fileops")


def _clock(ctx: Any) -> float:
    clock = getattr(ctx, "clock", None)
    return float(clock()) if callable(clock) else time.monotonic()


def _noun(kind: str) -> str:
    if kind in {"notes", "documents", "files"}:
        return kind
    return {"image": "pictures"}.get(kind, f"{kind} files")


def _shown_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _cut_off_line(cut: list[filejournal.Batch]) -> str:
    """What a crash cut off, as just resolved; "" when nothing was."""
    if not cut:
        return ""
    newest = cut[-1]
    files = set(newest.files_done())
    still = len(files - newest.undone)
    earlier = f" {len(cut) - 1} earlier batch{'es were' if len(cut) > 2 else ' was'} cut off too." if len(cut) > 1 else ""
    if newest.undo_started and not newest.closed:
        return (f"Putting the last file change back was cut off when Voice OS stopped: {still} of its files are still "
                f"moved.{earlier}")
    return (f"The last file change was cut off when Voice OS stopped: {len(files)} of {newest.files_planned()} files "
            f"were done.{earlier}")


def _looking_only(ctx: Any) -> bool:
    """A dry run or a read-only session: plans are said, and nothing is written, not even a plan's list."""
    return not keeps(ctx)


def _recover(ctx: Any) -> str:
    """Resolve any batch a crash cut off (voice_os.filejournal.recover); what to say about it, "" for nothing. A batch
    is resolved once, so it is said once. While another Voice OS process runs a batch, nothing is looked at."""
    folder = journal_dir(ctx)
    if not folder.is_dir() or _looking_only(ctx):
        # A dry run or read-only session changes nothing, Voice OS's own journal included.
        return ""
    with filejournal.locked(folder) as held:
        if not held:
            return ""
        cut = filejournal.recover(folder)
    return _cut_off_line(cut)


def _when(batch: filejournal.Batch) -> str:
    """When a batch began, as said: "on 2026-11-06 at 14:03"."""
    started = batch.started
    return f"on {started[:10]} at {started[11:16]}" if len(started) >= 16 else "earlier"


def _remember_preview(plan_id: str, preview: str) -> None:
    _PREVIEWS[plan_id] = preview
    while len(_PREVIEWS) > _KEEP_PREVIEWS:
        _PREVIEWS.pop(next(iter(_PREVIEWS)))


def _offer(plan: Plan | str, arguments: dict[str, str], ctx: Any, asked: str, note: str = "") -> str:
    """Keep the plan, write its full list, and bind its id and digest into the step: "" when there is something to
    approve, else what to say."""
    if isinstance(plan, str):
        return f"{note} {plan}".strip()
    # Where the full list is, said after the plan; nothing is said or written in a dry run or read-only session.
    shown = ""
    if not _looking_only(ctx):
        listing = journal_dir(ctx) / f"plan-{plan.plan_id}.txt"
        try:
            write_private(listing, fileplan.listing(plan, asked))
        except (OSError, UnicodeError):
            return "I could not write the plan's list, so I changed nothing."
        shown = _shown_path(listing)
    if not any(operation.kind in {"move", "rename", "unfolder"} for operation in plan.operations):
        left = fileplan.skipped_line(plan.skipped)
        if plan.action == "undo":
            where = f" The list is in {shown}." if shown else ""
            return f"{note} Nothing can be put back. {left}{where}".replace("skipped:", "staying:").strip()
        nothing = "Every file already has a consistent name." if plan.unchanged and not left else "There is nothing to change."
        where = f" The full list is in {shown}." if shown else ""
        return f"{note} {nothing} {left}{where}".replace("  ", " ").strip()
    preview = f"{fileplan.summary(plan)}{' ' + note if note else ''}{f' The full list is in {shown}' if shown else ''}"
    _remember_preview(plan.plan_id, preview)
    ctx.notes.setdefault(PLANS, {})[plan.plan_id] = (plan, _clock(ctx))
    arguments["plan"], arguments["digest"] = plan.plan_id, plan.digest()
    return ""


def _existing_folder(home: Path, base: PurePosixPath, name: str) -> PurePosixPath | str | None:
    """The folder in ``base`` with this name in any letter case; None when there is none; why, when it cannot be used."""
    try:
        with fileplan.opened(home, base) as descriptor:
            same = [entry for entry in os.listdir(descriptor) if entry.casefold() == name.casefold()]
    except OSError:
        return f"{base} is not a folder I can reach safely."
    if len(same) > 1:
        return f"{base} has more than one folder called {name}. Say which one."
    if not same:
        return None
    folder = base / same[0]
    try:
        info = fileplan.lookup(home, folder)
    except OSError:
        return f"{folder} is not a folder I can reach safely."
    if not stat.S_ISDIR(info.st_mode):
        return f"{folder} is not a plain folder."
    return folder


def _guarded(ctx: Any) -> tuple[Path, ...]:
    return fileplan.guarded_paths(journal_dir(ctx))


def bind_organize(arguments: dict[str, str], ctx: Any) -> str:
    note = _recover(ctx)
    if note:
        return f"{note} Say put everything back to undo it, or say your request again to go on."
    home = _home(ctx)
    words = fileplan.topic_words(arguments["words"])
    kind = arguments["kind"]
    if not words:
        return "Say what the files are about, for example: organize my robotics notes."
    documents = PurePosixPath("Documents")
    try:
        if not stat.S_ISDIR(fileplan.lookup(home, documents).st_mode):
            return "You have no Documents folder to organize into."
    except OSError:
        return "You have no Documents folder to organize into."
    title = fileplan.folder_title(" ".join(words))
    existing = _existing_folder(home, documents, title)
    if isinstance(existing, str):
        return existing
    target = existing or documents / title
    sources = fileplan.organize_sources(home, words, kind, target)
    noun = _noun(kind)
    if not sources:
        return f"I found no {noun} with {' '.join(words)} in their names."
    wanted = [Wanted("move", source, target / source.name) for source in sources]
    asked = f"organize my {' '.join(words)} {noun}"
    plan = fileplan.build(home, "organize", asked, wanted, _guarded(ctx), make=None if existing else target)
    return _offer(plan, arguments, ctx, asked)


def _named_folder(ctx: Any, home: Path, where: str) -> PurePosixPath | str:
    from voice_os.folders import FOLDERS

    if where == "home":
        return PurePosixPath(".")
    if where in FOLDERS:
        return PurePosixPath(FOLDERS[where])
    from voice_os.fileagent import _folder_named

    found = _folder_named(ctx, where)
    if isinstance(found, str):
        return found
    relative = fileplan.relative_to_home(home, found)
    return relative if relative is not None else f"{where} is not inside your home folder."


def _these(arguments: dict[str, str], ctx: Any, home: Path) -> tuple[list[PurePosixPath], PurePosixPath] | str:
    """The files "these" (or a named folder) means, and the folder they are in; or what to ask."""
    kind, where = arguments["kind"], arguments["where"]
    noun = _noun(kind)
    if where == "here":
        shown = ctx.notes.get("options")
        if isinstance(shown, OptionSet) and shown.kind == KIND_HOMEFILE and shown.fresh():
            base = fileplan.relative_to_home(home, Path(shown.list_name))
            listed = [fileplan.relative_to_home(home, Path(option.raw)) for option in shown.options]
            chosen = [path for path in listed if path is not None and path.parts and fileplan.of_kind(path.name, kind)]
            if base is None:
                return "The files just listed are not inside your home folder."
            if not chosen:
                return f"None of the files just listed are {noun}."
            return chosen, base
        folder, _file = place(ctx.notes)
        if folder is None:
            return f"Which {noun} do you mean? Say show me the {noun} in, and a folder, first."
        relative = fileplan.relative_to_home(home, folder)
        if relative is None:
            return "The folder in use is not inside your home folder."
        base = relative
    else:
        named = _named_folder(ctx, home, where)
        if isinstance(named, str):
            return named
        base = named
    try:
        files = fileplan.folder_sources(home, base, kind)
    except OSError:
        return f"{base} is not a folder I can reach safely."
    if not files:
        return f"I found no {noun} in {base if base.parts else 'your home folder'}."
    return files, base


def bind_move(arguments: dict[str, str], ctx: Any) -> str:
    note = _recover(ctx)
    if note:
        return f"{note} Say put everything back to undo it, or say your request again to go on."
    home = _home(ctx)
    found = _these(arguments, ctx, home)
    if isinstance(found, str):
        return found
    files, base = found
    name = arguments["folder"]
    if not fileplan.plain_name(name):
        return "Say a plain name for the folder."
    existing = _existing_folder(home, base, name)
    if isinstance(existing, str):
        return existing
    target = existing or base / name
    wanted = [Wanted("move", path, target / path.name) for path in files
              if path.parts[: len(target.parts)] != target.parts]
    if not wanted:
        return f"Those files are already in {target}."
    asked = f"move the {_noun(arguments['kind'])} into a folder called {name}"
    plan = fileplan.build(home, "move", asked, wanted, _guarded(ctx), make=None if existing else target)
    return _offer(plan, arguments, ctx, asked)


def bind_rename(arguments: dict[str, str], ctx: Any) -> str:
    note = _recover(ctx)
    if note:
        return f"{note} Say put everything back to undo it, or say your request again to go on."
    home = _home(ctx)
    found = _these(arguments, ctx, home)
    if isinstance(found, str):
        return found
    files, _base = found
    wanted = [Wanted("rename", path, path.parent / fileplan.consistent_name(path.name)) for path in files]
    asked = f"rename the {_noun(arguments['kind'])} consistently"
    plan = fileplan.build(home, "rename", asked, wanted, _guarded(ctx))
    return _offer(plan, arguments, ctx, asked)


def bind_undo(arguments: dict[str, str], ctx: Any) -> str:
    note = _recover(ctx)
    folder = journal_dir(ctx)
    batch = filejournal.latest_undoable(folder)
    if batch is None:
        return f"{note} There is no file change to put back.".strip()
    operations, kept = filejournal.undo_operations(batch)
    covers = tuple(sorted(index for index in batch.done if index not in batch.undone))
    plan = Plan(uuid.uuid4().hex[:12], "undo", f"put back {batch.plan.goal}", batch.plan.home, tuple(operations),
                tuple(kept), made_at=time.time(), batch=batch.batch_id, covers=covers)
    # Which change this undoes, always: the newest change may have changed nothing, and this one is older.
    which = f"This undoes {batch.plan.goal}, {_when(batch)}."
    return _offer(plan, arguments, ctx, f"put everything back ({batch.plan.goal})", f"{note} {which}".strip())


def _action(arguments: dict[str, str]) -> str:
    """The action a step's arguments are for: each capability has its own set of arguments."""
    if "words" in arguments:
        return "organize"
    if "folder" in arguments:
        return "move"
    if "kind" in arguments:
        return "rename"
    return "undo"


def _approved_plan(arguments: dict[str, str], ctx: Any) -> Plan | str:
    """The plan this step was approved for, used once; or why it may not run."""
    plans = ctx.notes.get(PLANS)
    kept = plans.pop(arguments.get("plan", ""), None) if isinstance(plans, dict) else None
    if kept is None:
        return "There is no such plan any more, so I changed nothing. Say it again for a new plan."
    plan, made = kept
    if not isinstance(plan, Plan) or plan.action != _action(arguments):
        return "There is no such plan any more, so I changed nothing. Say it again for a new plan."
    if plan.digest() != arguments.get("digest"):
        return "The plan changed after you were asked, so I changed nothing. Say it again for a new plan."
    if _clock(ctx) - made > PLAN_SECONDS:
        return "That plan is too old, so I changed nothing. Say it again for a new plan."
    return plan


def run_plan(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    plan = _approved_plan(arguments, ctx)
    if isinstance(plan, str):
        return plan
    folder = journal_dir(ctx)
    with filejournal.locked(folder) as held:
        if not held:
            return "Another file change is running, so I changed nothing. Try again when it ends."
        outcome = filejournal.execute(plan, folder, ctx.cancel)
    files = [index for index in outcome.done if plan.operations[index].kind in {"move", "rename"}]
    if outcome.stopped or (ctx.cancel.cancelled and not outcome.why):
        # Stop said during the last operation leaves every file done; it is said the same way. Stop still ends the task, saying what stays done and how to put it back (the runtime says this, not
        # "Stopped."). A stopped step's notes cannot be written (runtime.StepNotes); the journal keeps the batch, so
        # "put everything back" finds it.
        raise Cancelled(_said_stopped(plan, outcome))
    ctx.notes[RAN] = {"kind": "do", "batch": str(outcome.path), "done": list(outcome.done),
                      "planned": len(plan.operations), "files": len(files)}
    return _said_done(plan, outcome)


def _said_stopped(plan: Plan, outcome: filejournal.Outcome) -> str:
    done = [plan.operations[index] for index in outcome.done]
    files = len([operation for operation in done if operation.kind in {"move", "rename"}])
    made = [operation.destination for operation in done if operation.kind == "folder"]
    if files:
        one = files == 1
        return (f"Stopped after {files} of {len(plan.moves())} files. The {files} done {'stays' if one else 'stay'} "
                f"done; say put everything back to undo {'it' if one else 'them'}.")
    if made:
        return f"Stopped before any file moved. Say put everything back to remove the folder {made[0]}."
    return "Stopped. Nothing was changed."


def _counted(count: int, noun: str = "file") -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _said_done(plan: Plan, outcome: filejournal.Outcome) -> str:
    done = [plan.operations[index] for index in outcome.done]
    moved = [operation for operation in done if operation.kind == "move"]
    renamed = [operation for operation in done if operation.kind == "rename"]
    files = len(moved) + len(renamed)
    made = [operation.destination for operation in done if operation.kind == "folder"]
    if outcome.why:
        if files:
            return (f"I stopped after {files} of {len(plan.moves())} files: {outcome.why}. The {files} done stay done; "
                    "say put everything back to undo them.")
        if made:
            return f"I moved no file: {outcome.why}. Say put everything back to remove the folder {made[0]}."
        return f"I changed nothing: {outcome.why}. Say it again for a new plan."
    parts = []
    if moved:
        places = sorted({str(PurePosixPath(operation.destination).parent) for operation in moved})
        where = fileplan.place_name(places[0]) if len(places) == 1 else f"{len(places)} folders"
        parts.append(f"Moved {_counted(len(moved))} into {where}")
    if renamed:
        parts.append(("renamed " if parts else "Renamed ") + _counted(len(renamed)))
    line = " and ".join(parts) + "."
    left = fileplan.skipped_line(plan.skipped)
    return " ".join(part for part in (line, left, "Say put everything back to undo it.") if part)


def verify_plan(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    ran = ctx.notes.get(RAN)
    if not isinstance(ran, dict) or ran.get("kind") != "do":
        return False, said
    batch = filejournal.load(Path(ran["batch"]))
    if batch is None:
        return False, "the journal could not be read"
    good, count = filejournal.verified(batch, list(ran["done"]))
    complete = count == ran["planned"]
    evidence = (f"{good} of {ran['planned']} changes verified: at the new name, the old name gone; "
                f"journal {batch.path.name}")
    return complete and good == count and said.startswith(("Moved", "Renamed")), evidence


def run_undo(arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    plan = _approved_plan(arguments, ctx)
    if isinstance(plan, str):
        return plan.replace("changed nothing", "put nothing back")
    folder = journal_dir(ctx)
    with filejournal.locked(folder) as held:
        if not held:
            return "Another file change is running, so I put nothing back. Try again when it ends."
        # A batch another process ran, or one cut off since the plan was made, is resolved first and must still be
        # the one approved: the same changes done and not yet put back.
        filejournal.recover(folder)
        batch = next((found for found in map(filejournal.load, filejournal.batches(folder))
                      if found is not None and found.batch_id == plan.batch), None)
        if batch is None or batch.closed:
            return "That change is already put back."
        if tuple(sorted(index for index in batch.done if index not in batch.undone)) != plan.covers:
            return "That change moved on after you were asked, so I put nothing back. Say put everything back again."
        outcome = filejournal.execute_undo(plan, batch, ctx.cancel)
    restored = [operation for operation in outcome.restored if operation.kind in {"move", "rename"}]
    if outcome.stopped or ctx.cancel.cancelled:
        if len(restored) == len(plan.moves()):
            raise Cancelled(f"Stopped after putting all {_counted(len(restored))} back.")
        raise Cancelled(f"Stopped after putting {_counted(len(restored))} of {len(plan.moves())} back. "
                        "Say put everything back to put back the rest.")
    ctx.notes[RAN] = {"kind": "undo", "batch": str(batch.path), "planned": len(plan.moves()),
                      "restored": [_record(operation) for operation in restored]}
    return _said_undone(plan, outcome)


def _record(operation: Operation) -> dict[str, Any]:
    return {"kind": operation.kind, "source": operation.source, "destination": operation.destination,
            "device": operation.device, "inode": operation.inode, "size": operation.size,
            "mtime_ns": operation.mtime_ns, "index": operation.index}


def _said_undone(plan: Plan, outcome: filejournal.UndoOutcome) -> str:
    kept = list(plan.skipped) + outcome.kept
    restored = len([operation for operation in outcome.restored if operation.kind in {"move", "rename"}])
    if not restored and not outcome.removed:
        line = "I put nothing back."
    else:
        line = f"Put {_counted(restored)} back where {'it was' if restored == 1 else 'they were'}"
        if outcome.removed:
            line += f", and removed the empty folder {outcome.removed[0]}" if len(outcome.removed) == 1 else \
                f", and removed {len(outcome.removed)} empty folders"
        line += "."
    if not kept:
        return line
    reasons = fileplan.skipped_line(kept).replace(" skipped:", " stayed where they are:" if len(kept) > 1 else
                                                  " stayed where it is:")
    return f"{line} {reasons}"


def verify_undo(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    ran = ctx.notes.get(RAN)
    if not isinstance(ran, dict) or ran.get("kind") != "undo":
        return False, said
    batch = filejournal.load(Path(ran["batch"]))
    if batch is None:
        return False, "the journal could not be read"
    restored = [Operation(**record) for record in ran["restored"]]
    good, count = filejournal.verified_back(batch, restored)
    evidence = f"{good} of {ran['planned']} files back at their old names, the moved names gone; journal {batch.path.name}"
    return count == ran["planned"] and good == count and said.startswith("Put "), evidence


def run_status(_arguments: dict[str, str], ctx: Any) -> str:
    ctx.notes.pop(RAN, None)
    note = _recover(ctx)
    batch = filejournal.latest(journal_dir(ctx))
    if batch is None:
        return note or "I have made no file changes."
    done = len(batch.files_done())
    verb = "renamed" if batch.plan.action == "rename" else "moved"
    line = f"The last file change, {_when(batch)}: {verb} {done} of {_counted(batch.files_planned())}"
    places = sorted({str(PurePosixPath(batch.plan.operations[index].destination).parent)
                     for index in batch.files_done() if batch.plan.operations[index].kind == "move"})
    if len(places) == 1:
        line += f" into {fileplan.place_name(places[0])}"
    line += "."
    if batch.ended == "stopped" and batch.stopped_why:
        line += f" It stopped early: {batch.stopped_why}."
    back = len(batch.undone & set(batch.files_done()))
    if batch.closed:
        line += f" It was put back: {back} of {done} files went back."
    elif done:
        line += " Say put everything back to undo it."
    ctx.notes[RAN] = {"kind": "status", "batch": str(batch.path)}
    return f"{note} {line} The journal is {_shown_path(batch.path)}.".strip()


def verify_status(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    ran = ctx.notes.get(RAN)
    if isinstance(ran, dict) and ran.get("kind") == "status":
        return True, f"read {Path(ran['batch']).name}"
    return said == "I have made no file changes.", said


def undo_meant(runtime: Any) -> bool:
    """True when "undo that" means the last file change: the last step logged was one that ran here (voice_os.ptt
    asks this only when no dictated words wait to be scratched). Putting it back is still previewed and approved."""
    records = getattr(getattr(runtime, "audit", None), "records", None) or []
    ran = runtime.notes.get(RAN)
    return (bool(records) and records[-1].get("capability") in {ORGANIZE, MOVE, RENAME}
            and isinstance(ran, dict) and ran.get("kind") == "do" and int(ran.get("files", 0)) > 0)


def _ids_ok(arguments: dict[str, str]) -> bool:
    return (_PLAN_ID.fullmatch(arguments.get("plan", "")) is not None
            and _DIGEST.fullmatch(arguments.get("digest", "")) is not None)


def _kind_ok(kind: str) -> bool:
    return kind in {"notes", "documents", "files"} or (kind in KINDS and kind != "all")


def _valid_organize(arguments: dict[str, str]) -> bool:
    return (set(arguments) == {"words", "kind", "plan", "digest"} and _kind_ok(arguments["kind"])
            and _TEXT.fullmatch(arguments["words"]) is not None and _ids_ok(arguments))


def _valid_these(arguments: dict[str, str], *, folder: bool) -> bool:
    keys = {"kind", "where", "plan", "digest"} | ({"folder"} if folder else set())
    return (set(arguments) == keys and _kind_ok(arguments["kind"])
            and _TEXT.fullmatch(arguments["where"]) is not None and _ids_ok(arguments)
            and (not folder or (_TEXT.fullmatch(arguments["folder"]) is not None
                                and fileplan.plain_name(arguments["folder"]))))


def _goal(fallback: str) -> Any:
    def goal(arguments: dict[str, str]) -> str:
        return _PREVIEWS.get(arguments.get("plan", "")) or fallback.format(
            words=arguments.get("words", ""), noun=_noun(arguments.get("kind", "files")),
            folder=arguments.get("folder", ""))
    return goal


PACK = Pack(
    name="file changes",
    capabilities=(
        PackCapability(
            name=ORGANIZE,
            tier=2,
            arguments=frozenset({"words", "kind", "plan", "digest"}),
            run=run_plan,
            verify=verify_plan,
            valid=_valid_organize,
            goal=_goal("organize your {words} {noun}"),
            timeout_s=120.0,
            idempotent=False,
            bind=bind_organize,
            verify_level="effect",
            method="file",
            target_kind="folder",
            expects="Every planned file is at its new place, and its old name is gone.",
            retry_limit=0,
            effects=frozenset({"file_write"}),
            category="filesystem", rollback="undo_files", reversible="yes",
        ),
        PackCapability(
            name=MOVE,
            tier=2,
            arguments=frozenset({"kind", "where", "folder", "plan", "digest"}),
            run=run_plan,
            verify=verify_plan,
            valid=lambda arguments: _valid_these(arguments, folder=True),
            goal=_goal("move the {noun} into a folder called {folder}"),
            timeout_s=120.0,
            idempotent=False,
            bind=bind_move,
            verify_level="effect",
            method="file",
            target_kind="folder",
            expects="Every planned file is in the asked folder, and its old name is gone.",
            retry_limit=0,
            effects=frozenset({"file_write"}),
            category="filesystem", rollback="undo_files", reversible="yes",
        ),
        PackCapability(
            name=RENAME,
            tier=2,
            arguments=frozenset({"kind", "where", "plan", "digest"}),
            run=run_plan,
            verify=verify_plan,
            valid=lambda arguments: _valid_these(arguments, folder=False),
            goal=_goal("rename the {noun} consistently"),
            timeout_s=120.0,
            idempotent=False,
            bind=bind_rename,
            verify_level="effect",
            method="file",
            target_kind="folder",
            expects="Every planned file has its new name, and its old name is gone.",
            retry_limit=0,
            effects=frozenset({"file_write"}),
            category="filesystem", rollback="undo_files", reversible="yes",
        ),
        PackCapability(
            name=UNDO,
            tier=2,
            arguments=frozenset({"plan", "digest"}),
            run=run_undo,
            verify=verify_undo,
            valid=lambda arguments: set(arguments) == {"plan", "digest"} and _ids_ok(arguments),
            goal=_goal("put the last file change back"),
            timeout_s=120.0,
            idempotent=False,
            bind=bind_undo,
            verify_level="effect",
            method="file",
            target_kind="folder",
            expects="Every file of the last change is back at its old name.",
            retry_limit=0,
            effects=frozenset({"file_write"}),
            category="recovery-rollback", rollback="", reversible="yes",
        ),
        PackCapability(
            name=STATUS,
            tier=0,
            arguments=frozenset(),
            run=run_status,
            verify=verify_status,
            valid=lambda arguments: not arguments,
            goal=lambda _arguments: "Say what the last file change did.",
            timeout_s=10.0,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="none",
            expects="The last file changes Voice OS made are said.",
            retry_limit=0,
            effects=frozenset(),
            category="filesystem", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("organize my robotics notes", "move these documents into a folder called reports",
                     "rename these files consistently", "put everything back", "undo the file changes",
                     "what did you do with my files"),
    commands=("organize my <topic> <notes|documents|pictures|files> | move these <documents|files> into a folder "
              "called <name> | rename these files consistently | put everything back | what did you do with my files"),
)
