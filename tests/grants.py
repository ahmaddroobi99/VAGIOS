"""A real gateway's grant for a test that drives an effect primitive, or a capability's run, outside the runtime (GATE-3,
RFC-01 A8 and A9: "mark it test-only: give the test a grant through a fixture in tests/ that uses the real gateway,
never a backdoor in src").

``granted(*kinds)`` has a gateway of the tests' own (tests/gateways.py) authorise one tier-0 step of a test-only
capability, as the runtime authorises a step (owner "runtime", tier from its registry table, the step's declared
effects), and holds its grant for the block through ``Gateway.executing``, as ``Runtime._once`` does: inside it the
guard sees a live grant permitting exactly ``kinds``, and nothing else. ``with_grant(*kinds)`` is that block around a
whole test; ``run_granted`` is a capability's ``run`` called so, with the capability's own name and declared effects.
A thread the test's code starts without ``contextvars.copy_context`` holds nothing (BC-7), as in the product.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

from tests.gateways import memory_gateway
from voice_os.authz import AuthorisationRequest, Grant

TEST_CAPABILITY = "test_effect"
F = TypeVar("F", bound=Callable[..., Any])


@contextmanager
def granted(*kinds: str, capability: str = TEST_CAPABILITY) -> Iterator[Grant]:
    """A live grant for ``kinds`` while the block runs, from a real gateway's decision on a tier-0 step."""
    gateway = memory_gateway(registry_tier=lambda name: 0 if name == capability else None)
    decision = gateway.authorise(AuthorisationRequest(
        owner="runtime", capability=capability, tier=0, tier_source="registry", arguments={}, summary=capability,
        seconds=15.0, read_only=False, dry_run=False, effects=frozenset(kinds)))
    assert decision.grant is not None, decision.reason
    with gateway.executing(decision.grant):
        yield decision.grant


def with_grant(*kinds: str) -> Callable[[F], F]:
    """A test run inside ``granted(*kinds)``: a test that calls a capability's handler, a part or a primitive itself,
    as the runtime would under the step's grant (the measurement listed each: GATE-3 step 2)."""
    def wrap(test: F) -> F:
        @functools.wraps(test)
        def run(*args: Any, **kwargs: Any) -> Any:
            with granted(*kinds):
                return test(*args, **kwargs)
        return run  # type: ignore[return-value]
    return wrap


def run_granted(capability: Any, arguments: dict[str, str], ctx: Any) -> str:
    """``capability.run(arguments, ctx)`` under a grant for its own name and declared effects (what the runtime gives
    a step), for a test that calls a capability's run directly."""
    with granted(*capability.effects, capability=capability.name):
        return str(capability.run(arguments, ctx))
