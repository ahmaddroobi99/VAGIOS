"""RFC-01's T6 (§7): a sentinel around every capability's run, over the runtime's suites.

While a suite of tests/conftest.py's T6_SUITES runs, every ``voice_os.contracts.Capability`` alive (the registry's,
the packs', a test's own) and every one made meanwhile (``dataclasses.replace`` included) has its ``run`` wrapped: a
call is a violation unless the gateway's effect guard holds a grant (``voice_os.authgate.current``) for that
capability's own name, at a tier at least its ``registry.tier_for`` for those arguments (RFC-01 I-A3:
``capability.run`` only inside ``Gateway.executing``). tests/conftest.py fails a test that made one. The wrappers come
off when the suite ends.

A mutation check (A3's acceptance, the testlog): with the ``executing`` wrapper deleted from voice_os.runtime in a
scratch copy, these suites fail here.

It also records the name of each capability whose run it saw called (``Sentinel.names``; every suite's are gathered in
``RAN``), so that a run of the whole suite can tell which registered capabilities no test runs on a fake (detailed-b
NFR-006; ``coverage_problems``, judged by tests/conftest.py against tests/test_capability_coverage.py's NEVER_RUN).
"""

from __future__ import annotations

import functools
import gc
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from voice_os import authgate
from voice_os.contracts import Capability

# Each capability name whose run a sentinel saw called, over every suite watched in this session (NFR-006).
RAN: set[str] = set()


class Sentinel:
    def __init__(self) -> None:
        self.violations: list[str] = []
        self.calls = 0
        self.names: set[str] = set()
        self._wrapped: list[tuple[Capability, Callable[..., str]]] = []

    def wrap(self, capability: Capability) -> None:
        original = capability.run
        if getattr(original, "_t6", False):
            return
        name = capability.name

        @functools.wraps(original)
        def run(arguments: dict[str, str], ctx: Any) -> str:
            self.calls += 1
            self.names.add(name)
            held = authgate.current()
            if held is None:
                self.violations.append(f"{name}: run with no grant")
            else:
                grant = held[0]
                from voice_os.registry import tier_for

                needed = tier_for(name, dict(arguments), getattr(ctx, "capabilities", {}) or {})
                if grant.scope.capability != name:
                    self.violations.append(f"{name}: run under a grant for {grant.scope.capability}")
                elif needed is not None and grant.tier < needed:
                    self.violations.append(f"{name}: run under a grant of tier {grant.tier} below {needed}")
            return original(arguments, ctx)

        run._t6 = True  # type: ignore[attr-defined]
        object.__setattr__(capability, "run", run)
        self._wrapped.append((capability, original))

    def restore(self) -> None:
        for capability, original in reversed(self._wrapped):
            object.__setattr__(capability, "run", original)
        self._wrapped.clear()


@contextmanager
def watching() -> Iterator[Sentinel]:
    """Wrap every Capability alive and every one made until the end; unwrap them all after."""
    sentinel = Sentinel()
    for item in gc.get_objects():
        if isinstance(item, Capability):
            sentinel.wrap(item)
    made = Capability.__post_init__

    def post_init(self: Capability) -> None:
        made(self)
        sentinel.wrap(self)

    Capability.__post_init__ = post_init  # type: ignore[method-assign]
    try:
        yield sentinel
    finally:
        Capability.__post_init__ = made  # type: ignore[method-assign]
        sentinel.restore()
        RAN.update(sentinel.names)


def coverage_problems(registered: Iterable[str], ran: Iterable[str], never_run: Iterable[str]) -> list[str]:
    """What a run of every watched suite says about the ratchet (NFR-006): a registered capability that no test ran
    and that is not on ``never_run`` lost its test; one on ``never_run`` that ran is to be taken off the list, which
    only shrinks. Empty when the record and the list agree."""
    registered, ran, never_run = set(registered), set(ran), set(never_run)
    problems = []
    lost = sorted(registered - ran - never_run)
    if lost:
        problems.append(f"no test of the runtime's suites runs these capabilities on a fake any more: {', '.join(lost)}")
    gained = sorted(never_run & ran)
    if gained:
        problems.append(f"these now run on a fake: take {', '.join(gained)} off NEVER_RUN "
                        "(tests/test_capability_coverage.py)")
    return problems
