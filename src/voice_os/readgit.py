"""git for a read-only question, with nothing the repository's own configuration names allowed to run.

Shared by "what changed in the project" (voice_os.codehelp), the project summary (voice_os.projectreport) and the
allowlisted tier-0 git reads of voice_os.commands (git status, diff, log, show, blame ...). A tier-0 step runs
without an approve, so a cloned or planted .git/config must not turn it into a command (S3, 2026-11-11: on
2983a55 core.fsmonitor, a filter process and a textconv ran on git status, diff and log -p).

- ``-c`` settings switch off fsmonitor, hooks, the pager, an external diff, signature checks and the submodule
  summary; every filter driver the config names is emptied (read first with ``git config --get-regexp``, which
  runs nothing).
- diff, log, show and blame get --no-textconv (and --no-ext-diff where git takes it); diff and status skip
  submodules, whose own config is not checked.
- The environment loses every inherited GIT_ variable (GIT_DIR, GIT_EXTERNAL_DIFF, GIT_CONFIG_PARAMETERS could
  point git elsewhere or add commands) and gets GIT_CONFIG_NOSYSTEM=1 and GIT_OPTIONAL_LOCKS=0.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from pathlib import Path

CONFIG_SECONDS = 10.0
SAFE_CONFIG = ("core.fsmonitor=false", "core.hooksPath=/dev/null", "core.pager=cat", "diff.external=",
               "log.showSignature=false", "status.submoduleSummary=false")
# What each read that compares contents gets after its subcommand.
_EXTRA: dict[str, tuple[str, ...]] = {
    "diff": ("--no-ext-diff", "--no-textconv", "--ignore-submodules=all"),
    "log": ("--no-ext-diff", "--no-textconv"),
    "show": ("--no-ext-diff", "--no-textconv"),
    "blame": ("--no-textconv",),
    "status": ("--ignore-submodules=all",),
}


def environment(base: Mapping[str, str]) -> dict[str, str]:
    """``base`` without any GIT_ variable, with no system config, no optional locks and no prompt."""
    kept = {name: value for name, value in base.items() if not name.upper().startswith("GIT_")}
    kept.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
    return kept


def _filters(root: Path, env: Mapping[str, str]) -> list[str]:
    """``-c`` settings that empty every filter driver the repository's config names."""
    try:
        done = subprocess.run(["git", "-C", str(root), "config", "--name-only", "--get-regexp", r"^filter\."],
                              capture_output=True, timeout=CONFIG_SECONDS, env=dict(env), stdin=subprocess.DEVNULL,
                              check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    drivers = {line.rpartition(".")[0] for line in done.stdout.decode("utf-8", errors="replace").splitlines()
               if line.count(".") >= 2}
    return [part for driver in sorted(drivers)
            for part in ("-c", f"{driver}.clean=", "-c", f"{driver}.smudge=", "-c", f"{driver}.process=",
                         "-c", f"{driver}.required=false")]


def argv(root: Path, arguments: list[str] | tuple[str, ...], env: Mapping[str, str]) -> list[str]:
    """The git command line for ``git <arguments>`` in ``root`` with the settings above (``env``: from
    environment(), used to read the filter drivers)."""
    command, *rest = arguments
    settings = [part for setting in SAFE_CONFIG for part in ("-c", setting)] + _filters(root, env)
    return ["git", "--no-pager", "-C", str(root), *settings, command, *_EXTRA.get(command, ()), *rest]
