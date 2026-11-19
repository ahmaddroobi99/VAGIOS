"""git for a read-only question, with nothing the repository's own configuration names allowed to run.

Shared by "what changed in the project" (voice_os.codehelp), the project summary (voice_os.projectreport) and the
allowlisted tier-0 git reads of voice_os.commands (git status, diff, log, show, blame ...). A tier-0 step runs
without an approve, so a cloned or planted .git/config must not turn it into a command (S3, 2026-11-11: on
2983a55 core.fsmonitor, a filter process and a textconv ran on git status, diff and log -p; review round 2: a
signature program through format.pretty %G?, and a filter driver named "a=b").

- Settings switch off fsmonitor, hooks, the pager, an external diff, every signature program (gpg, openpgp, ssh,
  x509), the repository's default log format and the submodule summary; every filter driver the config names is
  emptied. They go to git as GIT_CONFIG_COUNT/KEY/VALUE, which keep a key and its value apart: ``-c`` splits at the
  first "=", so a driver named "a=b" would escape it.
- The config is read first (``git config --list``, which runs nothing). If it cannot be read in time (an included
  file that never ends), git is not run: the read fails closed and says why. A core.worktree that is not the
  project itself (a relative one counted from the real git folder) is refused too, so git never reads files outside the approved project.
- diff, log, show and blame get --no-textconv (and --no-ext-diff where git takes it); diff and status skip
  submodules, whose own config is not checked.
- The environment loses every inherited GIT_ variable (GIT_DIR, GIT_EXTERNAL_DIFF, GIT_CONFIG_PARAMETERS could
  point git elsewhere or add commands) and gets GIT_CONFIG_NOSYSTEM=1, GIT_OPTIONAL_LOCKS=0 and GIT_NO_LAZY_FETCH=1;
  no transport is allowed (protocol.allow=never), so a partial clone never fetches what it lacks.
- Also the reader of the Studio's history and the Theater's file text (voice_os.studio.gitcmd,
  voice_os.theater.source), which read projects the person did not make.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

CONFIG_SECONDS = 10.0
SAFE_CONFIG: tuple[tuple[str, str], ...] = (
    ("core.fsmonitor", "false"), ("core.hooksPath", "/dev/null"), ("core.pager", "cat"), ("diff.external", ""),
    ("log.showSignature", "false"), ("status.submoduleSummary", "false"),
    # A format with %G? checks a commit's signature, whatever log.showSignature says: no program may do that.
    ("gpg.program", "false"), ("gpg.openpgp.program", "false"), ("gpg.ssh.program", "false"),
    ("gpg.x509.program", "false"), ("format.pretty", "medium"),
    # No read here needs the network: no transport, no ssh command, no credential helper (review of fb898c3: a
    # partial clone's lazy fetch ran the repository's core.sshCommand during a read).
    ("protocol.allow", "never"), ("core.sshCommand", "false"), ("credential.helper", ""),
)
# What each read that compares contents gets after its subcommand.
_EXTRA: dict[str, tuple[str, ...]] = {
    "diff": ("--no-ext-diff", "--no-textconv", "--ignore-submodules=all"),
    "log": ("--no-ext-diff", "--no-textconv"),
    "show": ("--no-ext-diff", "--no-textconv"),
    "blame": ("--no-textconv",),
    "status": ("--ignore-submodules=all",),
}


@dataclass(frozen=True)
class Prepared:
    """The git command line and environment for one read."""

    argv: list[str]
    env: dict[str, str]


def environment(base: Mapping[str, str]) -> dict[str, str]:
    """``base`` without any GIT_ variable, with no system config, no optional locks and no prompt."""
    kept = {name: value for name, value in base.items() if not name.upper().startswith("GIT_")}
    kept.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
                 "GIT_NO_LAZY_FETCH": "1"})
    return kept


def _config(root: Path, env: Mapping[str, str]) -> list[tuple[str, str]] | None:
    """Every (name, value) of the repository's config as git reads it, includes too; None when it cannot be read."""
    try:
        done = subprocess.run(["git", "-C", str(root), "config", "--list", "-z"], capture_output=True,
                              timeout=CONFIG_SECONDS, env=dict(env), stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    entries = []
    for entry in done.stdout.decode("utf-8", errors="replace").split("\0"):
        if entry:
            name, _newline, value = entry.partition("\n")
            entries.append((name, value))
    return entries


def outside(root: Path, value: str, env: Mapping[str, str]) -> bool:
    """A configured core.worktree that is not the project folder. A relative one counts from the real git folder
    (``git rev-parse --absolute-git-dir``): a submodule's is the superproject's .git/modules/<name>, whose
    core.worktree ../../../<name> is the submodule itself. Not knowing the git folder counts as outside."""
    place = Path(value).expanduser()
    if not place.is_absolute():
        try:
            found = subprocess.run(["git", "-C", str(root), "rev-parse", "--absolute-git-dir"], capture_output=True,
                                   timeout=CONFIG_SECONDS, env=dict(env), stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return True
        folder = found.stdout.decode("utf-8", errors="replace").strip()
        if found.returncode != 0 or not folder:
            return True
        place = Path(folder) / place
    try:
        return place.resolve() != root.resolve()
    except OSError:
        return True


def prepare(root: Path, arguments: Sequence[str], base: Mapping[str, str]) -> Prepared | str:
    """``git <arguments>`` in ``root`` with the settings above, or why it is not run."""
    env = environment(base)
    entries = _config(root, env)
    if entries is None:
        return (f"I did not run git in {root.name}: its git configuration could not be read in time, so I cannot be "
                "sure that nothing it names would run.")
    if any(name == "core.worktree" and outside(root, value, env) for name, value in entries):
        return (f"I did not run git in {root.name}: its git configuration puts the working tree outside the project "
                "(core.worktree), and I read only inside it.")
    drivers = sorted({name.rpartition(".")[0] for name, _value in entries
                      if name.startswith("filter.") and name.count(".") >= 2})
    overrides = [*SAFE_CONFIG, *((f"{driver}.{key}", value) for driver in drivers
                                 for key, value in (("clean", ""), ("smudge", ""), ("process", ""),
                                                    ("required", "false")))]
    env["GIT_CONFIG_COUNT"] = str(len(overrides))
    for number, (key, value) in enumerate(overrides):
        env[f"GIT_CONFIG_KEY_{number}"] = key
        env[f"GIT_CONFIG_VALUE_{number}"] = value
    command, *rest = arguments
    return Prepared(["git", "--no-pager", "-C", str(root), command, *_EXTRA.get(command, ()), *rest], env)
