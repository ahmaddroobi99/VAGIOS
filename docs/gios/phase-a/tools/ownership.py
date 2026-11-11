"""Who made each voice_os module and which open branches change it now, from git history (read-only git commands).

Usage (from the repository root):

    python -I docs/gios/phase-a/tools/ownership.py [--base 99666f5] [--branches B1 B2 ...]

For every ``src/voice_os/*.py`` at ``--base``: the commit that added it (date, subject), how many commits on the base
touched it, the date of the last one, and which of ``--branches`` change it relative to their merge base with
``--base``. Only ``git log``, ``git merge-base`` and ``git diff --name-only`` are run.
"""

from __future__ import annotations

import argparse
import subprocess
from collections import defaultdict


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="99666f5")
    ap.add_argument("--branches", nargs="*", default=[
        "fix/sec-s3-autopilot-reporting", "fix/sec-s3-memory-durability-retention",
        "fix/sec-s3-process-and-git-hardening", "fix/p7-save"])
    args = ap.parse_args()
    files = sorted(f for f in git("ls-tree", "--name-only", args.base, "src/voice_os/").split()
                   if f.endswith(".py"))
    touched: dict[str, list[str]] = defaultdict(list)
    added_by_branch: dict[str, list[str]] = defaultdict(list)
    for branch in args.branches:
        base = git("merge-base", args.base, branch).strip()
        for line in git("diff", "--name-status", base, branch, "--", "src/voice_os/").splitlines():
            status, path = line.split("\t")[0], line.split("\t")[-1]
            if status.startswith("A"):
                added_by_branch[branch].append(path)
            touched[path].append(branch.split("/")[-1])
    print(f"| module | added (date, subject) | commits on {args.base} | last change | open branches changing it |")
    print("|---|---|---:|---|---|")
    for path in files:
        log = git("log", "--format=%ad\t%s", "--date=short", "--follow", args.base, "--", path).splitlines()
        first = log[-1].split("\t", 1) if log else ["?", "?"]
        last = log[0].split("\t", 1)[0] if log else "?"
        subject = first[1].replace("|", "\\|")[:90]
        print(f"| `{path.rsplit('/', 1)[-1][:-3]}` | {first[0]} {subject} | {len(log)} | {last} | "
              f"{', '.join(touched.get(path, [])) or '-'} |")
    for branch, paths in added_by_branch.items():
        print(f"\nNew modules on {branch}: {', '.join(paths)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
