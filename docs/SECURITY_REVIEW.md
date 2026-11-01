# Security review

**Date:** 2026-11-01. **Branch:** `feat/aios-roadmap-2026-11-01` from `main` at `a249da6`. **Reviewer:** Claude (autonomous session). Commands and outputs are in `docs/TESTLOG.md` under the same date.

## 1. Dependency alerts (GitHub Dependabot)

Checked with `gh api repos/ahmaddroobi99/voice-os/dependabot/alerts`:

| # | Package | Advisory | Severity | Vulnerable | Fixed in | State |
|---|---|---|---|---|---|---|
| 1 | pytest | GHSA-6w46-j5rx-g56g (tmpdir handling) | medium | < 9.0.3 | 9.0.3 | **fixed** 2026-11-01 10:46 UTC |
| 2 | setuptools | GHSA-h35f-9h28-mq5c (MANIFEST.in exclusion bypass, macOS) | medium | < 83.0.0 | 83.0.0 | **fixed** 2026-11-01 10:46 UTC |
| 3 | setuptools | GHSA-xmj3-9gf7-h52w (Windows path escape, legacy wheels) | low | ≥ 38.2.2, < 84.1.0 | 84.1.0 | **fixed** 2026-11-01 10:46 UTC |

- The pins in `pyproject.toml` (pytest 9.0.3 dev, setuptools 84.1.0 build) are the patched versions. GitHub lists the manifest as `requirements.txt` although that file pins only vosk and anthropic; the alerts closed when the merged pins reached `main`.
- The project's `.venv` now has pytest 9.0.3 and setuptools 84.1.0 (`pip install` into the venv only). A wheel built with build isolation reports `Generator: setuptools (84.1.0)`.
- Side effect, not a vulnerability: the venv sees system site-packages, and the system's `colcon-core 0.21.3` (ROS tooling) declares `setuptools<80`. `pip check` reports the conflict inside the venv only; the system Python and its colcon are unchanged.
- Not done: a full dependency audit (`pip-audit` is not installed, and installing it was outside the authorized updates). Runtime dependencies are vosk 0.3.45 and anthropic 1.15.0, with no open alerts.

## 2. Findings this session

| Severity | Finding | Status |
|---|---|---|
| **High** | `voice-os --dry-run run "…"` ran for real: the `run` subcommand redeclared `--dry-run`, `--read-only` and `--profile` with defaults that overwrote the flags given before `run` (an argparse behaviour). A dry run of "open github, find my classroom os repository, and summarize its readme" navigated the open Firefox tab (audit records with `"dry_run": false`, 16:02 and 16:05 UTC). | **Fixed** in c53feb7 (`argparse.SUPPRESS`), tests in `tests/test_cli_flags.py`: both flag positions, and a dry run of a two-step sentence starts nothing. |
| Medium (system) | earlyoom here avoids Xorg, xfwm4, xfce4-session, xfce4-panel, xfdesktop, lightdm, systemd and code, but not the session D-Bus daemon. On 2026-10-30 15:04 it sent SIGTERM to `dbus-daemon --session`, which ended the desktop session (journal). | **Recommendation only**: a system setting, not changed. See §4. Voice OS now refuses to start a new Firefox or VS Code when memory and swap are both nearly used up (a97c538). |
| Low | The spoken help read every command (about 3,600 characters). Not a security issue by itself, but it kept the speakers busy and listening paused for minutes. | Fixed in 2707d21 (short overview, topics on request). |
| Info | No credential-shaped strings in tracked files (`git grep` for `sk-…`, `ghp_…`, `AKIA…`, private-key headers, Slack tokens): only the test fixture `sk-not-a-real-key`. `~/.config/voice-os/` does not exist; no key is configured. | Checked. |

## 3. Controls checked in the new code

- `projectreport.py` reads only the approved project. It withholds secret-looking README lines before anything is read, writes only new files (`O_CREAT|O_EXCL|O_NOFOLLOW`, mode 600) in `state/reports`, refuses a symlinked reports folder, verifies the saved bytes, and runs git with `GIT_OPTIONAL_LOCKS=0` and secret-like environment variables removed.
- `extract.py` returns only sentences from the page itself. Nothing is generated, so a page cannot inject instructions into the summary path. The page text is never sent anywhere.
- `homefiles.py` (2026-10-31) only lists folders: six home folders, no hidden folders or symlinks, bounded, with found names kept out of the log.
- `memwatch.launch_headroom` only reads `/proc/meminfo`. It never frees memory or kills anything.
- `organize.py` (move a download) is tier 2. `Runtime._bind` replaces "newest" with the exact file name before the approval is asked, so the grant's argument digest covers that file only. The move is `os.link` (fails if the target exists, does not follow symlinks), then `unlink`; if the unlink fails, the new link is removed again. It cannot replace a file, cross a disk, move a hidden or partial file, or take anything from outside `~/Downloads`. `move it back` checks device and inode before moving.
- `config/spoken-names.txt` only adds grammar phrases. Lines must be plain lowercase words (at most 4 words, at most 40 names), and the file grants no access.
- `stt.pick_dictation` chooses among the recognizer's own readings and changes only "com a" to "comma". No text is invented.
- The compound phrases in `agent.COMPOUNDS` expand into ordinary steps. Each still passes the fixed planner, the registry, the tier check and verification, so the expansion cannot raise a tier.
- The hands-free change (`handsfree._is_command`) wakes on two or more name-like sounds followed by a sentence whose every step is a command. A single sound still never wakes, so MIC-07's "no name, no action" holds. The unit tests cover both cases.

## 4. Proposed system change (needs Ahmad's approval; not done)

Add the session bus and the XFCE settings daemon to earlyoom's avoid list, so memory pressure ends a browser tab before it ends the session:

```bash
sudo cp /etc/default/earlyoom /etc/default/earlyoom.bak-2026-11-01
sudo sed -i "s/--avoid '^(Xorg|xfwm4|xfce4-session|xfce4-panel|xfdesktop|lightdm|systemd|code)\$'/--avoid '^(Xorg|xfwm4|xfce4-session|xfce4-panel|xfdesktop|lightdm|systemd|code|dbus-daemon|dbus-broker|xfconfd|xfsettingsd|pipewire|wireplumber)\$'/" /etc/default/earlyoom
sudo systemctl restart earlyoom
journalctl -u earlyoom -n 5 --no-pager    # expect the new --avoid regex in "Will avoid killing process names that match regex"
```

Undo: `sudo cp /etc/default/earlyoom.bak-2026-11-01 /etc/default/earlyoom && sudo systemctl restart earlyoom`.

## 5. Branches and worktrees

| Ref | Where | In `main`? | Notes |
|---|---|---|---|
| `fix/approved-patch-safety` (798e622) | local, worktree `state/worktrees/codex-patch-safety` | yes (0 commits not in main) | worktree has only untracked `.venv` and `models` links |
| `fix/phase5-click-safety` (fc5a3bf) | local, worktree `state/worktrees/codex-click-safety` | yes | worktree holds untracked **`state-click-review.diff`** (10 KB, sha256 `90a3847d…a4f7e`): preserve it |
| `origin/claude/ecstatic-euler-f36h9e` (5af59d2) | remote only, draft PR #4 | **no** (7 commits ahead) | another session's autonomy work: cloud providers with your keys, a command allowlist, an autopilot loop. Not reviewed in depth here; it needs its own security review before merge. |
| `feat/autonomous-2026-10-31`, `feat/end-to-end-readiness`, `aios/focus-safety-2026-10-31` | gone (deleted between sessions) | were fully merged | — |

Deleting a local branch was refused by this session's permission mode (2026-10-31 and again 2026-11-01). Only you should run these, after copying the review file out:

```bash
cp state/worktrees/codex-click-safety/state-click-review.diff state/backups/   # already copied 2026-11-01, same sha256
git worktree remove state/worktrees/codex-click-safety     # refuses while untracked files remain; add --force only after the copy
git worktree remove state/worktrees/codex-patch-safety
git branch -d fix/phase5-click-safety fix/approved-patch-safety
```

## 6. Cloud model (added 2026-11-01, at Ahmad's request)

- `config/agent.txt` `providers openrouter …` with `openrouter openai/gpt-4o` in `config/cloud-models.txt` (the separate `config/brain.txt` of 893ecb3 was folded into these on the consolidation branch). The key is in `~/.config/voice-os/.env` (mode 600, folder 700) and is read at each request. A key file others can read is refused. `git grep sk-or-v1` finds nothing in the repository.
- **Data that now leaves the computer** whenever a model is asked: the request, window titles (plans), page text (summaries), source files (explain this file, code changes, fixes, propose tests), test output (why the tests failed), questions. Each feature withholds secret-looking lines, and `brain.CloudModel` withholds them again.
- The key was pasted into a chat transcript. If that transcript may be shared, rotate the key at https://openrouter.ai/keys and replace the line in the key file.
- Model output still cannot run anything: plans are re-checked by the fixed planner, code changes wait for approve, and tiers are computed in code.
