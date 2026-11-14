"""Permission check. The tier is computed by the caller, never read from a model.

Besides its tier, what a step or question changes decides what read-only and dry-run mode allow (F1, 2026-11-13):

- A capability of tier 0 that changes what Voice OS keeps (``Capability.stores``: a memory forgotten or corrected) is
  blocked in read-only mode like a step above tier 0, though it needs no approval in ordinary mode. A dry run
  previews every step, so it runs none of them.
- A question of the actor's own (``Actor._ask_confirm``) is classed in ``ACTOR_QUESTIONS``. One whose approve changes
  something itself (``EFFECT``: stored tasks deleted, a schedule kept, a leased job, a stopped task's record moved
  on, a draft sent to cloud models) is refused in both modes before it is asked. One whose approve only hands steps to the runtime, whose gate
  checks each of them (``DELEGATED``), is asked as before. A question not in the table is refused in both modes.
"""

from __future__ import annotations

# How an actor question's approve acts (ACTOR_QUESTIONS).
EFFECT = "effect"
DELEGATED = "delegated"

ACTOR_QUESTIONS: dict[str, str] = {
    # TaskStore.forget: stored tasks deleted (tier 3).
    "forget_tasks": EFFECT,
    # actorschedules: a schedule written to its file.
    "create_schedule": EFFECT,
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
    """Return allow, preview, confirm, confirm_echo, or block. ``stores``: the step changes what Voice OS keeps."""
    if tier >= 4:
        return "block"
    if dry_run:
        return "preview"
    if read_only and (tier > 0 or stores):
        return "block"
    if tier >= 3:
        return "confirm_echo"
    if tier >= 2:
        return "confirm"
    return "allow"


def question_refusal(capability: str, *, read_only: bool, dry_run: bool) -> str:
    """Why an actor question for ``capability`` is not asked in this mode, as a sentence, or "" when it may be."""
    if not (read_only or dry_run) or ACTOR_QUESTIONS.get(capability) == DELEGATED:
        return ""
    if read_only:
        return "I am in read-only mode, so I changed nothing and did not ask."
    return "This is a dry run, so I changed nothing and did not ask."
