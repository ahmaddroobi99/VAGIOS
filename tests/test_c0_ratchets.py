"""Phase C, C0.x: today's policy and approval behaviour as exact tables, and the places that act or decide outside the
central policy as allowlists that may only shrink (docs/gios/phase-c/C0_BASELINE.md §2 and §4, main at d57e031).

No behaviour is changed here. A table test fails when the behaviour it pins changes; change the table only when that
change was meant (and say so in the batch's decisions entry). A ratchet fails in both directions: a new site outside its
allowlist fails (route it through the central place instead), and a site that is gone fails until it is taken off the
allowlist, so the list stays exact and each Phase C increment lowers it for good. Sites are counted with the AST over
every module of the voice_os package the tables import (subpackages too), keyed "module:Class.function" (lambdas and
nested functions count in the function they are in, nested ones by their dotted name), never by line number. Local
aliases (``log = runtime.audit``), getattr with a constant name and import aliases of voice_os.policy are followed.
"""

from __future__ import annotations

import ast
import functools
import unittest
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

from voice_os import approvals, policy
from voice_os.commands import RUN_COMMAND
from voice_os.contracts import Capability
from voice_os.controls import CLICK
from voice_os.installcap import browser_capabilities

# The package the tables import: the scans read the same tree.
SRC = Path(policy.__file__).resolve().parent
MODES = frozenset({"read_only", "dry_run"})
# The central policy functions: a mode handed to one of them is that function's decision, not a check of its own.
POLICY_API = frozenset({"gate", "question_refusal", "persists", "keeps"})
# The Broker methods that change what waits for approval, or a lease.
BROKER_CHANGES = frozenset({"ask", "grant", "reject", "cancel", "open_lease", "use_lease", "end_lease", "heard"})
# RFC-01 A2: the gateway's methods that change what waits (voice_os.authgate.Gateway, which calls the broker's), counted
# as broker changes where they are called, so a site keeps its place in these tables when it moves to the gateway.
GATEWAY_CHANGES = frozenset({"authorise", "ask", "confirm", "reject", "heard", "stop", "stop_now", "revoke",
                             "open_lease", "end_lease"})
# Capabilities whose tier registry.tier_for computes from the arguments before it looks at tier_of.
RAISED_BY_TIER_FOR = frozenset({CLICK, RUN_COMMAND})
# Classes that make a broker of their own unless they are handed the actor's (approvals=, or since RFC-01 A2 its
# gateway=, keyword-only).
TAKE_A_BROKER = frozenset({"Runtime", "FormSession", "Writer"})

# ------------------------------------------------------------------------------------------------ pinned at d57e031

# The step gate is decided in one place: since RFC-01 A3 the gateway (voice_os.authgate.Gateway.authorise), which
# applies its rule (authz.verdict_for) itself; nothing calls policy.gate (tests/test_authgate.py's T1 pins the rule's
# callers).
GATE_CALLERS: dict[str, int] = {}

# Calls that change the approval broker (C0_BASELINE §4: 26 in 7 modules), directly or through the gateway's methods
# (GATEWAY_CHANGES). RFC-01 moves them behind one gateway: its own calls of the broker are the boundary's nine (A2),
# and Stop went through it (ptt:Actor.halt: cancel became stop, then stop_now, Stop's first part, which drops what
# waits before any record is written: the C2 re-check's N1). tests/test_authgate.py's T1 counts the direct calls
# outside the gateway alone.
BROKER_CALLS = {
    "actorschedules:ActorSchedules._decided:authorise": 1,
    "actorschedules:ActorSchedules._fire:heard": 1,
    "authgate:Gateway._ask:ask": 1,
    "consent:Gated.ask:authorise": 1,
    "authgate:Gateway._ask:use_lease": 1,
    "authgate:Gateway.confirm:grant": 1,
    "authgate:Gateway.confirm:reject": 1,
    "authgate:Gateway.end_lease:end_lease": 1,
    "authgate:Gateway.heard:heard": 1,
    "authgate:Gateway._lease_block_ended:end_lease": 1,
    "authgate:Gateway.open_lease:open_lease": 1,
    "authgate:Gateway.reject:reject": 1,
    "authgate:Gateway.revoke:end_lease": 1,
    "authgate:Gateway.revoke:reject": 1,
    "authgate:Gateway.stop_now:cancel": 1,
    "engine:Engine._dispatch:stop_now": 1,
    "forms:FormSession._arm_submit:authorise": 1,
    "forms:FormSession._ask_fill:authorise": 1,
    "forms:FormSession._drop_expired:reject": 1,
    "forms:FormSession.approve_fill:confirm": 1,
    "forms:FormSession.clear:reject": 1,
    "forms:FormSession.confirm_submit:confirm": 1,
    "forms:FormSession.confirm_submit:reject": 1,
    "panel:Panel._speak:heard": 1,
    "ptt:Actor._offer_fix_loop.job:end_lease": 1,
    "ptt:Actor._offer_fix_loop.job:open_lease": 1,
    "ptt:Actor._refuse:reject": 2,
    "phrases:Phrases.run:authorise": 1,
    "ptt:Actor.halt:stop_now": 1,
    "questions:answer:confirm": 1,
    "questions:answer:reject": 2,
    "questions:ask:authorise": 1,
    "questions:refused:authorise": 1,
    # Fix round 2 (the auth re-check's N-1): "apply the notes" in read-only mode or a dry run is decided first.
    "questions:typing_refused:authorise": 1,
    "runtime:Runtime._addon_lookup:authorise": 1,
    "runtime:Runtime._begin_step:ask": 1,
    "runtime:Runtime._begin_step:authorise": 1,
    "runtime:Runtime.approve:confirm": 1,
    "runtime:Runtime.reject:reject": 1,
    "runtime:Runtime.spec_for:authorise": 1,
    "writing:Writer.approve_revision:confirm": 1,
    "writing:Writer.propose_revision:ask": 1,
    "writing:Writer.propose_revision:authorise": 1,
    "writing:Writer.reject_revision:reject": 1,
    "writing:Writer.undo_revision:authorise": 1,
}

# Where a Broker is made: the actor's shared one, and the defaults of the parts it hands it to.
BROKERS_MADE = {
    # The two composition roots that make the one broker of their gateway: the actor's, and (RFC-01 Q2) the listen
    # path's, with the approvals trail (BC-5). A10 took the parts' private fallbacks away (runtime, forms, writer).
    "engine:Engine.__init__": 1,
    "ptt:Actor.__init__": 1,
}

# Parts built without the actor's broker, so with one of their own: none since RFC-01 Q2 gave the prototype listen
# path one gateway (its runtimes take it).
PRIVATE_BROKERS: dict[str, int] = {}

# The actor's own questions: every place Actor._ask_confirm is called, with the question it asks (the third argument),
# or handed on to ask later ("passed on": ptt hands it to rewrite.offer, which asks "rewrite_draft").
QUESTION_SITES = {
    "actorschedules:ActorSchedules._ask_all:cancel_schedules": 1,
    "actorschedules:ActorSchedules._offer:sched.CREATE.name": 1,
    "longtask:LongTasks.offer_forget:forget_tasks": 1,
    "longtask:LongTasks.ask_go_on:resume_task": 1,
    "ptt:Actor.__init__:resume_plan": 1,
    "ptt:Actor._accept:passed on": 1,
    "ptt:Actor._offer_fix_loop:lease": 1,
    "ptt:Actor._model_plan:run_plan": 1,
    "ptt:Actor._plan_confirm:run_plan": 1,
}

# Audit records: Runtime._log is the canonical writer; the others are written by hand (C0_BASELINE §4: 9). Counted:
# .append on an audit log (an attribute or local named audit, a local bound to one, getattr(x, "audit")) and on its
# .records (which skips the redaction and the file).
AUDIT_LOG = "runtime:Runtime._log"
AUDIT_BY_HAND = {
    "actorschedules:ActorSchedules._drop": 1,
    "actorschedules:ActorSchedules._keep": 2,
    "actorschedules:ActorSchedules._record": 1,
    "forms:FormSession._log": 1,
    "ptt:Actor._accept": 2,
    "ptt:Actor._answer": 1,
    "ptt:Actor._logged": 1,
}

# Where the audit file itself is named: the two places that open the AuditLog on it, its path, and the sinks list.
AUDIT_FILE_NAMED = {
    "__main__:<module>:paths.AUDIT": 1,
    # The console reads the audit log (by the file name of paths.AUDIT, under the state folder it is given); it never
    # writes it (voice_os.console, 2026-11-17).
    "console.sources:<module>:paths.AUDIT": 1,
    "panel:<module>:paths.AUDIT": 1,
    "paths:<module>:'audit.jsonl'": 1,
    "policy:<module>:'audit.jsonl'": 1,
}

# Statements that read the read-only or dry-run flag themselves, outside voice_os.policy (48 in 15 modules; RFC-01 A3
# moved the runtime's block words from Runtime._begin_step to Runtime._refused). Not
# counted: a mode handed to a POLICY_API function, and plain plumbing: a mode passed on as the keyword of the same name,
# stored in the attribute of the same name, or written as the record field of the same name. Some counted ones only
# choose words (runtime.Runtime._begin_step, panel.Panel._insert_draft, forms.FormSession.approve_fill and
# confirm_submit) or check the command line (__main__.main); lowering those needs a wording helper in voice_os.policy,
# and __main__ is expected to stay.
MODE_CHECKS = {
    "__main__:main": 2,
    # Fix round 1 (the consent review's I-1): the gateway itself refuses, in read-only mode, a consented send whose
    # answer is only typed (authz.TYPED_SENDS); the gateway is where permission is decided (RFC-01 §4.3).
    "authgate:Gateway._consented": 1,
    "actorschedules:ActorSchedules._cancel": 2,
    "actorschedules:ActorSchedules._offer": 2,
    "agents:run_open_agent": 1,
    "appcatalog:launch": 1,
    "apps:focus_or_launch": 1,
    "dictate:Dictator._refusal": 1,
    "dictate:Dictator.stop": 1,
    "dictation:FieldDictation._start_terminal": 2,
    "dictation:FieldDictation.start": 4,
    "dictation:FieldDictation.start_agent": 2,
    "engine:Engine.__init__": 1,
    "forms:FormSession._arm_submit": 2,
    "forms:FormSession._propose": 2,
    "forms:FormSession.approve_fill": 2,
    "forms:FormSession.confirm_submit": 2,
    "longtask:LongTasks.offer_forget": 2,
    "panel:Panel._hint": 1,
    "panel:Panel._insert_draft": 1,
    "ptt:Actor._accept": 3,
    "ptt:Actor._apply_notes": 2,
    "ptt:Actor._offer_fix_loop": 1,
    "runtime:Runtime._refused": 1,
    "runtime:Runtime.spec_for": 1,
    "sites:open_https": 1,
    "writing:Writer._replace_revision": 1,
    "writing:Writer.insert": 2,
    "writing:Writer.propose_revision": 1,
    "writing:Writer.read_back": 1,
    "writing:Writer.scratch": 2,
}

# Capabilities of the runtime's table (installcap.browser_capabilities) that act but are not verified by their effect:
# (base tier, verify_level). A capability acts when its base tier is at least 1, its tier is computed from the
# arguments (tier_of, or registry.tier_for's own rule for CLICK and RUN_COMMAND), or it changes what Voice OS keeps
# (the memory effect, which took over Capability.stores in C1.1). C0_BASELINE §4 counts the 24 of base tier >= 1; the
# 8 of base tier 0 are here because tier_of can raise them or because they change what Voice OS keeps. Four of them
# came with I-1 (Ahmad, 2026-11-16, D7): choose_option, find_folder, summarize_page and summarize_it act only by a
# cloud send, which their question covers (cloudsend.SENDS).
NOT_EFFECT_VERIFIED = {
    "choose_option": (0, "self_reported"),
    "cli_answer": (0, "self_reported"),
    "click_control": (1, "delivered"),
    "click_hint": (1, "delivered"),
    "click_pointer": (1, "delivered"),
    "describe_screen": (1, "self_reported"),
    "explain_architecture": (1, "self_reported"),
    "explain_failures": (0, "self_reported"),
    "explain_file": (0, "self_reported"),
    "explain_with_claude": (2, "self_reported"),
    "find_folder": (0, "self_reported"),
    "find_on_page": (1, "self_reported"),
    "forget_context": (0, "self_reported"),
    "install_option": (3, "self_reported"),
    "key_action": (1, "delivered"),
    "menu_key": (1, "delivered"),
    "open_best": (1, "self_reported"),
    "open_file_here": (1, "self_reported"),
    "open_folder_for": (1, "self_reported"),
    "open_here": (1, "self_reported"),
    "open_option": (1, "self_reported"),
    "press_keys": (1, "delivered"),
    "propose_change": (1, "self_reported"),
    "propose_fix": (1, "self_reported"),
    "propose_tests": (1, "self_reported"),
    "scroll_pointer": (1, "delivered"),
    "search_here": (1, "self_reported"),
    "start_agent_job": (3, "delivered"),
    "start_agent_pipeline": (3, "delivered"),
    "summarize_it": (0, "self_reported"),
    "summarize_page": (0, "self_reported"),
    "use_option": (2, "self_reported"),
}

# Actions that are asked about but are not capabilities of the runtime's table (the actor's own questions).
OUTSIDE_REGISTRY = frozenset(
    {"create_schedule", "forget_tasks", "lease", "resume_plan", "resume_task", "rewrite_draft", "run_plan",
     "cancel_schedules"}
)

# ------------------------------------------------------------------------------------------------- the AST counts


def _walk(node: ast.AST, scope: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], ast.AST]]:
    """Every node under ``node``, with the names of the classes and functions it is in."""
    for child in ast.iter_child_nodes(node):
        yield scope, child
        named = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        yield from _walk(child, scope + (child.name,) if named else scope)


@functools.cache
def _modules() -> tuple[tuple[str, ast.Module], ...]:
    """Every module of the package, by its dotted name below voice_os, parsed once."""
    return tuple((".".join(path.relative_to(SRC).with_suffix("").parts),
                  ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
                 for path in sorted(SRC.rglob("*.py")))


@functools.cache
def _nodes() -> tuple[tuple[str, str, ast.AST], ...]:
    """Every node as (module, "Class.function" or "<module>", node), walked once."""
    return tuple((module, ".".join(scope) or "<module>", node) for module, tree in _modules() for scope, node in _walk(tree))


@functools.cache
def _called() -> frozenset[int]:
    """The ids of the expressions that are called (a call's ``func``)."""
    return frozenset(id(node.func) for _module, _scope, node in _nodes() if isinstance(node, ast.Call))


@functools.cache
def _policy_imports() -> dict[str, tuple[frozenset[str], dict[str, str]]]:
    """Per module: the names bound to voice_os.policy, and the names bound to its functions (name: function)."""
    found: dict[str, tuple[set[str], dict[str, str]]] = defaultdict(lambda: (set(), {}))
    for module, _scope, node in _nodes():
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "voice_os.policy" and alias.asname:
                    found[module][0].add(alias.asname)
        elif isinstance(node, ast.ImportFrom):
            source = (node.module or "").removeprefix("voice_os").lstrip(".")
            for alias in node.names:
                if source == "" and alias.name == "policy":
                    found[module][0].add(alias.asname or alias.name)
                elif source == "policy":
                    found[module][1][alias.asname or alias.name] = alias.name
    return {module: (frozenset(names), functions) for module, (names, functions) in found.items()}


def _getattr_of(node: ast.AST, names: frozenset[str]) -> bool:
    """``node`` is getattr(x, "<one of names>", …)."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
            and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value in names)


def _attribute_of(node: ast.AST, names: frozenset[str]) -> bool:
    """``node`` is x.<one of names>, or getattr(x, "<one of names>", …)."""
    return (isinstance(node, ast.Attribute) and node.attr in names) or _getattr_of(node, names)


AUDIT, BROKER, GATEWAY = frozenset({"audit"}), frozenset({"approvals", "broker"}), frozenset({"gateway"})


@functools.cache
def _aliases() -> dict[tuple[str, str, str], frozenset[str]]:
    """Per (module, scope, "audit" or "broker"): the local names bound to an audit log or a broker there."""
    found: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for module, scope, node in _nodes():
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        else:
            continue
        if isinstance(target, ast.Name):
            for kind, names in (("audit", AUDIT), ("broker", BROKER)):
                if _attribute_of(value, names):
                    found[(module, scope, kind)].add(target.id)
    return {key: frozenset(names) for key, names in found.items()}


def _is(kind: str, names: frozenset[str], node: ast.AST, module: str, scope: str) -> bool:
    """``node`` is an audit log or a broker: x.audit, getattr(x, "audit"), a local named audit, or a local bound to one."""
    if _attribute_of(node, names):
        return True
    return isinstance(node, ast.Name) and (node.id in names or node.id in _aliases().get((module, scope, kind), ()))


def _policy_function(node: ast.AST, module: str) -> str | None:
    """The voice_os.policy function ``node`` names in ``module`` (an imported name or policy.<name>), if any."""
    names, functions = _policy_imports().get(module, (frozenset(), {}))
    if isinstance(node, ast.Name):
        return functions.get(node.id)
    if isinstance(node, ast.Attribute) and (
        (isinstance(node.value, ast.Name) and node.value.id in names)
        or (isinstance(node.value, ast.Attribute) and node.value.attr == "policy")
    ):
        return node.attr
    return None


def _count(found: Callable[[str, str, ast.AST], list[str]]) -> Counter[str]:
    """How many times ``found`` names something, keyed "module:Class.function" plus what it names."""
    counted: Counter[str] = Counter()
    for module, scope, node in _nodes():
        for what in found(module, scope, node):
            counted[":".join(part for part in (module, scope, what) if part)] += 1
    return counted


def _gate_calls(module: str, _scope: str, node: ast.AST) -> list[str]:
    return [""] if isinstance(node, ast.Call) and _policy_function(node.func, module) == "gate" else []


def _broker_calls(module: str, scope: str, node: ast.AST) -> list[str]:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr in BROKER_CHANGES and _is("broker", BROKER, node.func.value, module, scope):
            return [node.func.attr]
        receiver = node.func.value
        if node.func.attr in GATEWAY_CHANGES and (_attribute_of(receiver, GATEWAY) or (
                isinstance(receiver, ast.Name) and receiver.id in GATEWAY)):
            return [node.func.attr]
    return []


def _brokers_made(module: str, _scope: str, node: ast.AST) -> list[str]:
    if module == "approvals" or not isinstance(node, ast.Call):
        return []
    func = node.func
    return [""] if (isinstance(func, ast.Name) and func.id == "Broker") or (
        isinstance(func, ast.Attribute) and func.attr == "Broker") else []


def _private_brokers(_module: str, _scope: str, node: ast.AST) -> list[str]:
    if not isinstance(node, ast.Call):
        return []
    func = node.func
    name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
    handed = any(keyword.arg in {"approvals", "gateway", None} for keyword in node.keywords)
    return [name] if name in TAKE_A_BROKER and not handed else []


def _question_sites(_module: str, _scope: str, node: ast.AST) -> list[str]:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "_ask_confirm":
        asked = node.args[2] if len(node.args) >= 3 else next(
            (keyword.value for keyword in node.keywords if keyword.arg == "capability"), None)
        if isinstance(asked, ast.Constant) and isinstance(asked.value, str):
            return [asked.value]
        return [ast.unparse(asked) if asked is not None else "?"]
    if (isinstance(node, ast.Attribute) and node.attr == "_ask_confirm" and isinstance(node.ctx, ast.Load)
            and id(node) not in _called()):
        return ["passed on"]
    return []


def _audit_writes(module: str, scope: str, node: ast.AST) -> list[str]:
    if module == "audit" or not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return []
    if node.func.attr != "append":
        return []
    receiver = node.func.value
    if isinstance(receiver, ast.Attribute) and receiver.attr == "records":
        receiver = receiver.value
    return [""] if _is("audit", AUDIT, receiver, module, scope) else []


def _audit_file_named(module: str, _scope: str, node: ast.AST) -> list[str]:
    if isinstance(node, ast.ImportFrom) and (node.module or "").removeprefix("voice_os").lstrip(".") == "paths":
        return ["paths.AUDIT" for alias in node.names if alias.name == "AUDIT"]
    if isinstance(node, ast.Attribute) and node.attr == "AUDIT" and isinstance(node.value, ast.Name) and (
            node.value.id == "paths"):
        return ["paths.AUDIT"]
    if (isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith("audit.jsonl")
            and not any(character.isspace() for character in node.value)):
        return ["'audit.jsonl'"]
    return []


def _mode_of(node: ast.AST) -> str | None:
    """The mode ``node`` reads: x.read_only, dry_run, getattr(x, "dry_run", …)."""
    if isinstance(node, ast.Name) and node.id in MODES and isinstance(node.ctx, ast.Load):
        return node.id
    if isinstance(node, ast.Attribute) and node.attr in MODES and isinstance(node.ctx, ast.Load):
        return node.attr
    if _getattr_of(node, MODES):
        assert isinstance(node, ast.Call) and isinstance(node.args[1], ast.Constant)
        return str(node.args[1].value)
    return None


def _header(statement: ast.stmt) -> list[ast.AST]:
    """What ``statement`` itself evaluates: everything but the statements nested in it, which count on their own."""
    parts: list[ast.AST] = []
    for _field, value in ast.iter_fields(statement):
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, ast.stmt):
                continue
            if isinstance(item, ast.match_case):
                parts.extend([item.guard] if item.guard is not None else [])
            elif isinstance(item, ast.ExceptHandler):
                parts.extend([item.type] if item.type is not None else [])
            elif isinstance(item, ast.AST):
                parts.append(item)
    return parts


def _plumbing(statement: ast.stmt, parts: list[ast.AST]) -> set[int]:
    """The mode reads in ``statement``'s own ``parts`` that only carry a mode on under the same name: a keyword of that
    name, an attribute of that name being set, a record field of that name."""
    carried: set[int] = set()
    for node in (node for part in parts for node in ast.walk(part)):
        if isinstance(node, ast.keyword) and node.arg is not None and _mode_of(node.value) == node.arg:
            carried.add(id(node.value))
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if isinstance(key, ast.Constant) and key.value in MODES and _mode_of(value) == key.value:
                    carried.add(id(value))
    pairs: list[tuple[ast.AST, ast.AST]] = []
    if isinstance(statement, ast.Assign):
        for target in statement.targets:
            if isinstance(target, ast.Tuple) and isinstance(statement.value, ast.Tuple) and len(target.elts) == len(
                    statement.value.elts):
                pairs.extend(zip(target.elts, statement.value.elts, strict=True))
            else:
                pairs.append((target, statement.value))
    elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
        pairs.append((statement.target, statement.value))
    for target, value in pairs:
        if isinstance(target, ast.Attribute) and target.attr in MODES and _mode_of(value) == target.attr:
            carried.add(id(value))
    return carried


def _reads_mode(node: ast.AST, module: str, carried: set[int]) -> bool:
    """``node`` reads the session's mode itself, outside plumbing and outside a call of a central policy function."""
    if isinstance(node, ast.Call) and _policy_function(node.func, module) in POLICY_API:
        return False
    if _mode_of(node) is not None and id(node) not in carried:
        return True
    return any(_reads_mode(child, module, carried) for child in ast.iter_child_nodes(node))


# The central rule's own body outside voice_os.policy: RFC-01 A1 moved policy.gate's rule to the leaf contract, which
# policy.gate returns (authz.verdict_for); it is the policy's decision, not a check of a module's own.
CENTRAL_RULE = frozenset({("authz", "verdict_for")})


def _mode_checks(module: str, scope: str, node: ast.AST) -> list[str]:
    if module == "policy" or (module, scope) in CENTRAL_RULE or not isinstance(node, ast.stmt):
        return []
    parts = _header(node)
    carried = _plumbing(node, parts)
    return [""] if any(_reads_mode(part, module, carried) for part in parts) else []


def _acts(name: str, capability: Capability) -> bool:
    """The capability can change something: base tier >= 1, a tier computed from the arguments, or it changes what
    Voice OS keeps."""
    return (capability.tier >= 1 or capability.tier_of is not None or "memory" in capability.effects
            or name in RAISED_BY_TIER_FOR)


# ------------------------------------------------------------------------------------------------------- the tests

PLAIN, READ_ONLY, DRY_RUN, BOTH = (False, False), (True, False), (False, True), (True, True)
READ_ONLY_REFUSAL = "I am in read-only mode, so I changed nothing and did not ask."
DRY_RUN_REFUSAL = "This is a dry run, so I changed nothing and did not ask."
# C1.3 (Ahmad, 2026-11-16, Q7: "fail closed at runtime"): a question the owner table does not list is refused in
# ordinary mode too, with the runtime's words for a capability it does not have. The one cell of these tables C1 changes.
UNLISTED_REFUSAL = "I cannot do that."


class PolicyTableTests(unittest.TestCase):
    """C0_BASELINE §2.1 and §2.2: what the step gate and the actor's questions decide, cell by cell."""

    def test_the_step_gate_decides_every_tier_mode_and_stores_cell_as_at_the_baseline(self):
        # tier: (ordinary, read-only, dry run, both).
        table = {
            False: {
                0: ("allow", "allow", "preview", "preview"),
                1: ("allow", "block", "preview", "preview"),
                2: ("confirm", "block", "preview", "preview"),
                3: ("confirm_echo", "block", "preview", "preview"),
                4: ("block", "block", "block", "block"),
                5: ("block", "block", "block", "block"),
            },
            True: {
                0: ("allow", "block", "preview", "preview"),
                1: ("allow", "block", "preview", "preview"),
                2: ("confirm", "block", "preview", "preview"),
                3: ("confirm_echo", "block", "preview", "preview"),
                4: ("block", "block", "block", "block"),
                5: ("block", "block", "block", "block"),
            },
        }
        for stores, rows in table.items():
            for tier, decisions in rows.items():
                for (read_only, dry_run), decision in zip((PLAIN, READ_ONLY, DRY_RUN, BOTH), decisions, strict=True):
                    with self.subTest(tier=tier, read_only=read_only, dry_run=dry_run, stores=stores):
                        self.assertEqual(policy.gate(tier, read_only=read_only, dry_run=dry_run, stores=stores),
                                         decision)

    def test_only_an_ordinary_session_keeps_changes(self):
        for (read_only, dry_run), kept in zip((PLAIN, READ_ONLY, DRY_RUN, BOTH), (True, False, False, False),
                                              strict=True):
            with self.subTest(read_only=read_only, dry_run=dry_run):
                self.assertIs(policy.persists(read_only=read_only, dry_run=dry_run), kept)
                self.assertIs(policy.keeps(SimpleNamespace(read_only=read_only, dry_run=dry_run)), kept)
        self.assertIs(policy.keeps(object()), True)

    def test_the_audit_sinks_are_the_trail_files(self):
        self.assertEqual(policy.AUDIT_SINKS, ("audit.jsonl", "approvals.jsonl", "approvals.old.jsonl",
                                             "effects.jsonl", "effects.jsonl.1", "effects.jsonl.lock",
                                             "approvals.jsonl.lock", "effect_guard.jsonl", "effect_guard.old.jsonl",
                                             "effect_guard.jsonl.lock"))

    def test_the_actor_questions_and_their_classes_are_as_at_the_baseline(self):
        self.assertEqual(policy.ACTOR_QUESTIONS, {
            "forget_tasks": policy.EFFECT, "create_schedule": policy.EFFECT, "lease": policy.EFFECT,
            "cancel_schedules": policy.EFFECT,
            "resume_task": policy.EFFECT, "run_plan": policy.DELEGATED, "resume_plan": policy.DELEGATED,
            "rewrite_draft": policy.EFFECT,
        })
        self.assertEqual((policy.EFFECT, policy.DELEGATED), ("effect", "delegated"))

    def test_a_question_is_refused_by_its_class_and_mode_and_an_unknown_one_by_default(self):
        names = [*policy.ACTOR_QUESTIONS, "no_such_question"]
        for name in names:
            effect = policy.ACTOR_QUESTIONS.get(name) != policy.DELEGATED
            expected = {
                PLAIN: "" if name in policy.ACTOR_QUESTIONS else UNLISTED_REFUSAL,
                READ_ONLY: READ_ONLY_REFUSAL if effect else "",
                DRY_RUN: DRY_RUN_REFUSAL if effect else "",
                BOTH: READ_ONLY_REFUSAL if effect else "",
            }
            for (read_only, dry_run), said in expected.items():
                with self.subTest(question=name, read_only=read_only, dry_run=dry_run):
                    self.assertEqual(policy.question_refusal(name, read_only=read_only, dry_run=dry_run), said)


class ApprovalConstantTests(unittest.TestCase):
    """C0_BASELINE §2.3: the words, the lease's reach and the trail limit. The broker's rules (one request, spent once,
    bound to the digest, expiry, supersede, Stop) are pinned in tests/test_approvals.py and tests/test_autofix.py."""

    def test_the_words_that_grant_each_tier(self):
        self.assertEqual(approvals.PHRASES, {2: frozenset({"approve", "approve step"}),
                                             3: frozenset({"approve submit"})})
        for tier in (0, 1, 4, 5):
            with self.subTest(tier=tier), self.assertRaises(ValueError):
                approvals.Broker().ask("c0", capability="x", arguments={}, tier=tier, summary="x", seconds=1.0)

    def test_what_a_lease_may_cover_and_how_long_the_trail_grows(self):
        self.assertEqual(approvals.LEASABLE, frozenset({"run_tests", "apply_change", "undo_change"}))
        self.assertEqual(approvals.TRAIL_LIMIT, 256_000)
        self.assertEqual((approvals.GONE, approvals.EXPIRED, approvals.PHRASE, approvals.CHANGED),
                         ("gone", "expired", "phrase", "changed"))


class RatchetTests(unittest.TestCase):
    """C0_BASELINE §4: the places outside the central policy, each an allowlist that may only shrink."""

    def assertRatchet(self, found: Counter[str], allowed: dict[str, int], what: str, instead: str) -> None:
        added = found - Counter(allowed)
        gone = Counter(allowed) - found
        self.assertFalse(added, f"new {what} outside the allowlist: {dict(added)}; {instead}")
        self.assertFalse(gone, f"{what} gone or fewer: {dict(gone)}; lower the allowlist in this file so it stays "
                               "exact")

    def test_the_scan_reads_the_package_the_tables_import(self):
        modules = {module for module, _tree in _modules()}
        self.assertEqual(SRC, Path(approvals.__file__).resolve().parent)
        self.assertTrue({"policy", "approvals", "registry", "runtime", "ptt"} <= modules, sorted(modules)[:5])

    def test_the_step_gate_is_called_only_where_it_is_today(self):
        self.assertRatchet(_count(_gate_calls), GATE_CALLERS, "call of policy.gate",
                           "a step reaches the gate through Runtime._begin_step")

    def test_the_approval_broker_is_changed_only_where_it_is_today(self):
        # 26 at d57e031; RFC-01 A2 added the gateway's nine calls of the broker (the boundary itself); A5 asks the
        # writer's question in two steps (authorise before Mousepad is touched, ask once the revision is known); A6
        # moved the actor's question to voice_os.questions (the same four calls, on the gateway) and the lease behind
        # the gateway (its two calls of the broker, open_lease and end_lease); A7 decides each typing phrase
        # (voice_os.phrases); GATE-2 step 4 each model request (voice_os.consent); step 5 the writer's undo and the
        # one-schedule cancel; E1 the add-on lookup. Fix round 1 (the auth review's M-3): the refusals the callers'
        # own mode checks say first are decided by the gateway too (questions.refused, Runtime.spec_for); and the lease
        # ends with its question's block (the gateway's own call, the auth review's L-1).
        self.assertEqual(sum(BROKER_CALLS.values()), 47)
        self.assertRatchet(_count(_broker_calls), BROKER_CALLS, "change of the approval broker",
                           "ask, grant, reject and leases go through an existing site until RFC-01's gateway")

    def test_brokers_are_made_only_where_they_are_today(self):
        self.assertRatchet(_count(_brokers_made), BROKERS_MADE, "Broker made",
                           "hand the actor's broker on instead of making another one")
        self.assertRatchet(_count(_private_brokers), PRIVATE_BROKERS, "part built without the actor's broker",
                           "pass approvals= the actor's broker")

    def test_the_actor_asks_its_own_questions_only_where_it_does_today(self):
        self.assertRatchet(_count(_question_sites), QUESTION_SITES, "actor question",
                           "class it in policy.ACTOR_QUESTIONS and route it through an existing question, or register "
                           "it as a capability")

    def test_audit_records_are_written_by_hand_only_where_they_are_today(self):
        found = _count(_audit_writes)
        self.assertEqual(found[AUDIT_LOG], 1, "Runtime._log writes the step records")
        del found[AUDIT_LOG]
        self.assertEqual(sum(AUDIT_BY_HAND.values()), 9)
        self.assertRatchet(found, AUDIT_BY_HAND, "audit record written outside Runtime._log",
                           "write it through Runtime._log (D1: one audit-writing interface)")

    def test_the_audit_file_is_named_only_where_it_is_today(self):
        self.assertRatchet(_count(_audit_file_named), AUDIT_FILE_NAMED, "place that names the audit file",
                           "write audit records through the AuditLog the runtime holds")

    def test_the_mode_is_read_outside_the_policy_only_where_it_is_today(self):
        self.assertEqual(sum(MODE_CHECKS.values()), 49)  # 48, and the gateway's typed-send rule (fix round 1, I-1)
        self.assertRatchet(_count(_mode_checks), MODE_CHECKS, "read-only or dry-run decision outside voice_os.policy",
                           "decide it in voice_os.policy (gate, question_refusal, persists, keeps) and use that")

    def test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones(self):
        table = browser_capabilities()
        found = {name: (capability.tier, capability.verify_level) for name, capability in table.items()
                 if _acts(name, capability) and capability.verify_level != "effect"}
        added = {name: found[name] for name in found.keys() - NOT_EFFECT_VERIFIED.keys()}
        changed = {name: (NOT_EFFECT_VERIFIED[name], found[name]) for name in found.keys() & NOT_EFFECT_VERIFIED.keys()
                   if found[name] != NOT_EFFECT_VERIFIED[name]}
        self.assertFalse(added, f"new capabilities that act without an effect check: {added}; give them an effect "
                                "check (verify_level 'effect')")
        self.assertFalse(changed, f"tier or check changed (was, now): {changed}; update the pin only if meant")
        for name in sorted(NOT_EFFECT_VERIFIED.keys() - found.keys()):
            capability = table.get(name)
            with self.subTest(name=name):
                if capability is None:
                    self.fail(f"{name} is no longer in the runtime's table: take it off NOT_EFFECT_VERIFIED")
                elif capability.verify_level == "effect":
                    self.fail(f"{name} is verified by its effect now: take it off NOT_EFFECT_VERIFIED")
                else:
                    self.fail(f"{name} no longer counts as acting (tier {capability.tier}, tier_of, memory): that may "
                              "weaken its approval; take it off NOT_EFFECT_VERIFIED only if that was meant")
        self.assertEqual(sum(1 for tier, _level in NOT_EFFECT_VERIFIED.values() if tier >= 1), 24)

    def test_the_actions_asked_about_outside_the_registry_are_only_the_known_ones(self):
        found = frozenset(policy.ACTOR_QUESTIONS) - frozenset(browser_capabilities())
        self.assertEqual(found, OUTSIDE_REGISTRY, "an actor question outside the registry was added or removed")


if __name__ == "__main__":
    unittest.main()
