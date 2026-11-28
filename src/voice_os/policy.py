"""Permission check. The tier is computed by the caller, never read from a model.

Besides its tier, what a step or question changes decides what read-only and dry-run mode allow (F1, 2026-11-13):

- A capability of tier 0 that changes what Voice OS keeps (the ``memory`` effect of ``Capability.effects``: a memory
  forgotten or corrected) is blocked in read-only mode like a step above tier 0, though it needs no approval in
  ordinary mode. A dry run previews every step, so it runs none of them.
- A question of the actor's own (``Actor._ask_confirm``) is classed in ``ACTOR_QUESTIONS``. One whose approve changes
  something itself (``EFFECT``: stored tasks deleted, a schedule kept, a leased job, a stopped task's record moved
  on, a draft sent to cloud models) is refused in both modes before it is asked. One whose approve only hands steps to the runtime, whose gate
  checks each of them (``DELEGATED``), is asked as before. A question not in the table, or not in the owner table
  (voice_os.authz.OWNER_TIERS, which gives its tier), is refused in every mode (C1.3): in read-only and dry-run mode
  with that mode's words, in ordinary mode with UNLISTED.

Neither mode makes a persistent change to protected state (Ahmad, 2026-11-14): ``persists`` is False in both, and the
stores built from it keep what changes in memory for the session only, never in their files: the task history
(voice_os.taskstore.TaskStore), the context memory (voice_os.contextstore.ContextStore), the autopilot plan file
(voice_os.restricted.SessionOnlyPilot), the schedule file (voice_os.schedules.ScheduleBook) and the agent jobs board
(voice_os.agentjobs.Board). What they held is still read. The exceptions are ``AUDIT_SINKS``, the security audit
trail, which both modes still write, and the writes outside voice commands named in the comment below it.
"""

from __future__ import annotations

from voice_os.authz import NEVER, owner_tier as owner_tier, verdict_for

# The files a restricted session may still write, under state/: the audit log (voice_os.audit.AuditLog: one row per
# step, blocked and previewed ones included) and the approvals trail (voice_os.approvals.Broker: each question asked
# and how it ended), which is moved to approvals.old.jsonl when it passes approvals.TRAIL_LIMIT. Authorised by the
# owner, 2026-11-14, as a separate audit sink; no voice command writes anything else. The effect log
# (voice_os.authgate.EffectLog: every decision and effect of the gateway, C2), moved to effects.jsonl.1 at its limit,
# with the lock its writers share (effects.jsonl.lock), is the same kind of sink (C2 audit completeness, the owner's
# approval of 2026-11-18). The trail's writers share a lock too since GATE-2 fix round 1 (approvals.jsonl.lock, the C2
# review's L3): it holds nothing, and it is the trail's own. The effect guard's own record (voice_os.authgate.OBSERVED:
# each effect reached without a live grant, written only when config/agent.txt turns the guard on), moved to
# effect_guard.old.jsonl at its limit, and its lock, are the same kind of sink: until GATE-3 step 2 its lines were in
# the approvals trail, which keeps its retention now that they have a file of their own (for Ahmad to confirm).
AUDIT_SINKS = ("audit.jsonl", "approvals.jsonl", "approvals.old.jsonl", "effects.jsonl", "effects.jsonl.1",
               "effects.jsonl.lock", "approvals.jsonl.lock", "effect_guard.jsonl", "effect_guard.old.jsonl",
               "effect_guard.jsonl.lock")

# Also written in every mode, outside voice commands, allowed by the owner (2026-11-14) as named exceptions because
# they keep the app working or are the person's own choice in the window, not a voice operation: the single-instance
# lock written at window start (voice_os.lifecycle, state/panel.lock); the window's error log, state/logs/panel.log
# (start and stop lines and errors, rotated at 1 MB; written when not started from a terminal); the request file a
# second launch writes to bring the first window forward (state/show-details.request); autostart and launcher
# entries from the first-run question or the Settings switch "Start Layla when I log in", and settings saved by the
# window's own controls (its Settings switches and the Talk button); the bridge pairing token written at window start
# when the bridge is on. Firefox's debug logs (state/debug/firefox.log, install.log) are on the owner's list too, but
# only the add-on installer writes them, through the tier-3 add-on install, which read-only blocks and a dry run
# previews, so a restricted session never writes them.


def persists(*, read_only: bool, dry_run: bool) -> bool:
    """Whether a session in this mode may change protected state on disk: ordinary mode only."""
    return not (read_only or dry_run)


def keeps(ctx: object) -> bool:
    """``persists`` for the session behind ``ctx``: a Runtime, or the context a capability is given."""
    return persists(read_only=bool(getattr(ctx, "read_only", False)), dry_run=bool(getattr(ctx, "dry_run", False)))

# How an actor question's approve acts (ACTOR_QUESTIONS).
EFFECT = "effect"
DELEGATED = "delegated"

ACTOR_QUESTIONS: dict[str, str] = {
    # TaskStore.forget: stored tasks deleted (tier 3).
    "forget_tasks": EFFECT,
    # actorschedules: a schedule written to its file.
    "create_schedule": EFFECT,
    # actorschedules: every schedule removed from its file (GATE-2's E8, BC-10).
    "cancel_schedules": EFFECT,
    # The fix job runs under a lease of its own (autofix.LEASED), outside the step gate.
    "lease": EFFECT,
    # LongTasks.go_on marks the left-out step and moves the stored task on before its steps run.
    "resume_task": EFFECT,
    # Steps planned by a model, or a stopped plan's steps: each runs through Runtime.run_spec and its gate.
    "run_plan": DELEGATED,
    "resume_plan": DELEGATED,
    # The cloud rewrite: the writer would refuse in both modes (writing.Writer.propose_revision), so it is not asked.
    "rewrite_draft": EFFECT,
}


def gate(tier: int, *, read_only: bool, dry_run: bool, stores: bool = False) -> str:
    """Return allow, preview, confirm, confirm_echo, or block. ``stores``: the step changes what Voice OS keeps (its
    capability declares the ``memory`` effect, voice_os.authz; Runtime._begin_step passes it). The rule is
    voice_os.authz.verdict_for (RFC-01 A1); this returns its string."""
    return verdict_for(tier, read_only=read_only, dry_run=dry_run, stores=stores).value


# Said for an owner action the owner table does not list, in ordinary mode (C1 §9 Q7: fail closed at run time): the
# runtime's words for a capability it does not have.
UNLISTED = "I cannot do that."


def question_refusal(capability: str, *, read_only: bool, dry_run: bool) -> str:
    """Why an actor question for ``capability`` is not asked in this mode, as a sentence, or "" when it may be."""
    listed = capability in ACTOR_QUESTIONS and owner_tier("actor", capability) < NEVER
    if not (read_only or dry_run):
        return "" if listed else UNLISTED
    if listed and ACTOR_QUESTIONS[capability] == DELEGATED:
        return ""
    if read_only:
        return "I am in read-only mode, so I changed nothing and did not ask."
    return "This is a dry run, so I changed nothing and did not ask."
