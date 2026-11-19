"""The tests' own composition root (RFC-01 A10): every part a test builds gets its gateway, or its effect log, from here,
since no part makes a private broker or a memory log of its own any more.

``memory_gateway()`` is one gateway with a broker and the tests' memory log (``EffectLog.memory``, which lets effects run
with their events in memory); a runtime given one with no registry table takes its own (``Gateway.registry_given``).
``memory_log()`` is that log alone, for an Actor or an Engine, which build their one gateway themselves.
"""

from __future__ import annotations

from typing import Any

from voice_os.approvals import Broker
from voice_os.audit import redact
from voice_os.authgate import EffectLog, Gateway
from voice_os.consent import decide


def memory_log() -> EffectLog:
    return EffectLog.memory(redact=redact)


def memory_gateway(*, effects: EffectLog | None = None, approvals: Broker | None = None, **options: Any) -> Gateway:
    options.setdefault("consent_policy", decide)  # the product's policy, as the actor's composition root gives it
    return Gateway(approvals if approvals is not None else Broker(), redact=redact,
                   effects=effects if effects is not None else memory_log(), **options)
