"""Running git read-only on a project: object-store reads that never touch its working tree or the network.

Every call is ``git -c core.fsmonitor=false -c protocol.allow=never -C <root> …`` with ``GIT_OPTIONAL_LOCKS=0`` (no
opportunistic index refresh), ``GIT_NO_LAZY_FETCH=1`` (a partial clone does not fetch missing objects),
``GIT_TERMINAL_PROMPT=0`` and no pager. The studio uses only rev-parse, rev-list, log, ls-files, ls-tree and
cat-file: none of them checks out, writes the working tree, or runs a clean/smudge filter or a hook.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

TIMEOUT = 120.0


class GitError(RuntimeError):
    """git failed or is missing; the message is git's own first line."""


def environment() -> dict[str, str]:
    env = dict(os.environ)
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
                "GIT_PAGER": "cat", "PAGER": "cat", "LC_ALL": "C"})
    return env


def run(root: Path, *args: str, stdin: bytes | None = None, timeout: float = TIMEOUT) -> bytes:
    """git's standard output for ``args`` run in ``root``; GitError when it fails."""
    command = ["git", "-c", "core.fsmonitor=false", "-c", "protocol.allow=never", "-C", str(root), *args]
    try:
        done = subprocess.run(command, input=stdin, capture_output=True, timeout=timeout, env=environment(),
                              check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(f"git {args[0]}: {error}") from error
    if done.returncode != 0:
        message = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitError(f"git {args[0]}: {message[0] if message else f'exit {done.returncode}'}")
    return done.stdout


def toplevel(root: Path) -> tuple[Path, str] | None:
    """(the repository's top folder, ``root``'s path inside it with a trailing '/', or '') when ``root`` is inside a
    git work tree with at least one commit; None otherwise."""
    try:
        top = run(root, "rev-parse", "--show-toplevel").decode("utf-8", "replace").strip()
        prefix = run(root, "rev-parse", "--show-prefix").decode("utf-8", "replace").strip()
        run(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    except GitError:
        return None
    return Path(top), prefix
