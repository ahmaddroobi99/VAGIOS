"""Running git read-only on a project: object-store reads that never touch its working tree or the network.

Every call goes through voice_os.readgit.prepare, the reader already used for tier-0 git reads: the repository's
configuration is read first and nothing it names may run (fsmonitor, hooks, pager, external diff, every signature
program, filter drivers, ssh command, credential helper), no transport is allowed, a partial clone never fetches
(``GIT_NO_LAZY_FETCH=1``), inherited ``GIT_`` variables are dropped, and a core.worktree outside the project is
refused. Review of fb898c3: ``git log`` honoured the analysed repository's log.showSignature and ran its
gpg.program. The studio uses only rev-parse, rev-list, log, ls-files, ls-tree and cat-file: none of them checks out
or writes the working tree.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from voice_os import readgit

TIMEOUT = 120.0


class GitError(RuntimeError):
    """git failed or is missing; the message is git's own first line."""


def environment() -> dict[str, str]:
    """The base environment for readgit: this process's, with no pager and the C locale for parsing."""
    env = dict(os.environ)
    env.update({"GIT_PAGER": "cat", "PAGER": "cat", "LC_ALL": "C"})
    return env


def run(root: Path, *args: str, stdin: bytes | None = None, timeout: float = TIMEOUT) -> bytes:
    """git's standard output for ``args`` run in ``root`` through readgit.prepare; GitError when it fails or is
    refused."""
    prepared = readgit.prepare(root, args, environment())
    if isinstance(prepared, str):
        raise GitError(prepared)
    try:
        done = subprocess.run(prepared.argv, input=stdin, capture_output=True, timeout=timeout, env=prepared.env,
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


def git_outside(root: Path, home: Path) -> bool:
    """Whether ``root``'s repository keeps its git folder or its top folder outside ``home`` (a ``.git`` file inside
    home can point at a repository anywhere; review of fb898c3). A folder that is not in a repository is not."""
    try:
        folder = run(root, "rev-parse", "--absolute-git-dir").decode("utf-8", "replace").strip()
        top = run(root, "rev-parse", "--show-toplevel").decode("utf-8", "replace").strip()
    except GitError:
        return False
    base = home.resolve()
    for place in (folder, top):
        try:
            resolved = Path(place).resolve()
        except OSError:
            return True
        if resolved == base or not resolved.is_relative_to(base):
            return True
    return False
