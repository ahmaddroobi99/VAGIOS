"""``voice-os studio <path> [--history N] [--out DIR] [--state DIR]``: analyse a project's versions, keep the
snapshots under ``<state>/studio/<slug>/`` and write a self-contained HTML report (``report.html`` in ``--out``, by
default the project's snapshot folder). Reads the project; writes only the snapshots and the report.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from voice_os.paths import STATE, write_private
from voice_os.studio import gitcmd, report, store
from voice_os.studio.analyze import ProjectRef
from voice_os.studio.history import DEFAULT_COUNT, MOST, analyse


def run(path: str, *, history: int = DEFAULT_COUNT, out: str | None = None, state: Path | None = None,
        quiet: bool = False) -> int:
    root = Path(path).expanduser()
    if not root.is_dir():
        print(f"Not a folder: {path}", file=sys.stderr)
        return 2
    if not 1 <= history <= MOST:
        print(f"--history is a number from 1 to {MOST}", file=sys.stderr)
        return 2
    root = root.resolve()
    folder = state or STATE
    project = ProjectRef(root.name, store.slug(root), str(root))

    def progress(snapshot: dict[str, Any]) -> None:
        if not quiet:
            version, stats = snapshot["version"], snapshot["stats"]
            print(f"  {version['index'] + 1}/{version['of']} {version['short']:>9} {version['date'][:10]} "
                  f"{stats['modules']:>4} modules {stats['lines']:>7,} lines {len(snapshot['components']):>3} "
                  f"components  {snapshot['analysis']['seconds']:.2f} s  {version['subject'][:50]}", flush=True)

    if not quiet:
        print(f"Analysing {root} (up to {history} versions)…", flush=True)
    try:
        done = analyse(root, project, history, on_version=progress)
    except gitcmd.GitError as error:
        print(f"git failed: {error}", file=sys.stderr)
        return 1
    index = store.save(folder, done.snapshots)
    target = Path(out).expanduser() if out else store.project_dir(folder, project.slug)
    page = target / "report.html"
    write_private(page, report.render(done.snapshots))
    if not quiet:
        for note in done.notes:
            print(f"  note: {note}")
        print(f"{len(index['versions'])} versions in {done.seconds:.1f} s.")
        print(f"Snapshots: {store.project_dir(folder, project.slug)}")
        print(f"Report: {page}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice-os studio", description="System design of a project, per version.")
    parser.add_argument("path", help="the project folder")
    parser.add_argument("--history", type=int, default=DEFAULT_COUNT, help="how many versions (commits) to analyse")
    parser.add_argument("--out", help="folder for report.html (default: the project's snapshot folder)")
    parser.add_argument("--state", help="state folder for the snapshots (default: Voice OS's state/)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    return run(args.path, history=args.history, out=args.out, state=Path(args.state) if args.state else None,
               quiet=args.quiet)


if __name__ == "__main__":
    raise SystemExit(main())
