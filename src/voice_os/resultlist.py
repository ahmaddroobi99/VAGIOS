"""Search results by count: "read the first five results", "list the top three videos".

The titles are found the way "open the fifth result" finds its result (voice_os.pagecontrol._more_results): read
from the page Firefox shows, a screen further down at a time while fewer than asked are known, then the page is
scrolled back to where the results start, so the numbers said are the numbers a pick then uses. Plain "read the
results" lists at least three the same way (voice_os.pagecontrol.run_list_results). Reading only: tier 0.
"""

from __future__ import annotations

import re
from typing import Any

from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import LIST_MOST, run_list_results, verify_list_results

_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_COUNT = re.compile(r"^(?:read|list|show|say|tell me|what are) (?:me )?the (?:first|top) "
                    r"(?P<n>two|three|four|five|six|seven|eight|nine|ten|[2-9]|10) (?:search )?(?:results|videos|titles)$")


def match(phrase: str) -> Match:
    found = _COUNT.match(phrase)
    if found is None:
        return None
    raw = found.group("n")
    return "list_first_results", {"count": str(_NUMBERS.get(raw) or int(raw))}


def _count_ok(arguments: dict[str, str]) -> bool:
    count = arguments.get("count", "")
    return set(arguments) == {"count"} and count.isdigit() and 2 <= int(count) <= LIST_MOST


def run_list_first(arguments: dict[str, str], ctx: Any) -> str:
    return run_list_results({"count": arguments["count"]}, ctx)


PACK = Pack(
    name="results by count",
    capabilities=(
        PackCapability(
            name="list_first_results",
            tier=0,
            arguments=frozenset({"count"}),
            run=run_list_first,
            verify=verify_list_results,
            valid=_count_ok,
            goal=lambda arguments: f"Read the first {arguments.get('count', '')} results.",
            timeout_s=30.0,
            idempotent=True,
            verify_level="self_reported",
            method="read",
            target_kind="tab",
            expects="The titles of the first {count} results on the page are said.",
            retry_limit=0,
            effects=frozenset({"keys", "network", "pointer"}),
            category="search-information", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("read the first three results", "read the first five results"),
    commands="read the first <number> results",
)
