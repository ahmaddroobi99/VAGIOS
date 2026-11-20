"""Directed-graph algorithms the studio uses for layering and grouping.

- ``strongly_connected``: Tarjan's algorithm (R. Tarjan, "Depth-first search and linear graph algorithms", SIAM J.
  Comput. 1972), iterative so a deep graph cannot exhaust Python's recursion limit. It emits each strongly connected
  component (SCC) only after every SCC reachable from it, i.e. in reverse topological order of the condensation.
- ``longest_path_layers``: longest-path layering of the condensation DAG (the first phase of Sugiyama, Tagawa and
  Toda, "Methods for visual understanding of hierarchical system structures", IEEE SMC 1981, with cycles removed by
  condensing each SCC to one vertex). A sink is layer 0; any other SCC is one more than its highest successor, so every
  edge between two different SCCs goes from a higher layer to a strictly lower one, and every node of one SCC shares a
  layer.
- ``implied``: the edges a transitive reduction drops (A. Aho, M. Garey, J. Ullman, "The transitive reduction of a
  directed graph", SIAM J. Comput. 1972), over the condensation: an edge u → v between different SCCs is implied when
  v's SCC is reachable from u's through a third SCC; reachability is one bit set per SCC, built sinks first.
- ``communities``: greedy modularity agglomeration (A. Clauset, M. Newman, C. Moore, "Finding community structure in
  very large networks", Phys. Rev. E 70, 2004) on an undirected weighted graph: start from the given seed groups and
  singletons, repeatedly merge the pair of adjacent communities with the largest modularity gain
  dQ = w_ij / m - d_i * d_j / (2 m^2) whose merged size stays within ``max_size``, and stop when no merge gains.
  Ties break on the communities' sorted names, so the result is deterministic. With a directed ``order`` (the
  eager imports) a merge is taken only when it keeps the quotient graph acyclic (``Partition``): every community is
  then convex in the import order, so the components can be layered instead of collapsing into one cycle.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence


def strongly_connected(nodes: Iterable[str], successors: Mapping[str, Collection[str]]) -> list[list[str]]:
    """The SCCs of the graph restricted to ``nodes``, each sorted, in reverse topological order (sinks first)."""
    members = set(nodes)
    order = sorted(members)
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    found: list[list[str]] = []
    counter = 0

    def targets(node: str) -> Iterator[str]:
        return iter(sorted(target for target in successors.get(node, ()) if target in members))

    for root in order:
        if root in index:
            continue
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        work: list[tuple[str, Iterator[str]]] = [(root, targets(root))]
        while work:
            node, pending = work[-1]
            descended = False
            for target in pending:
                if target not in index:
                    index[target] = low[target] = counter
                    counter += 1
                    stack.append(target)
                    on_stack.add(target)
                    work.append((target, targets(target)))
                    descended = True
                    break
                if target in on_stack:
                    low[node] = min(low[node], index[target])
            if descended:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                component: list[str] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                found.append(sorted(component))
    return found


def longest_path_layers(nodes: Iterable[str], successors: Mapping[str, Collection[str]]) -> dict[str, int]:
    """Each node's layer: 0 for a node whose SCC has no edge out, else 1 + the highest layer among the SCCs its SCC
    points at. Edges inside one SCC are ignored (condensation)."""
    components = strongly_connected(nodes, successors)
    owner = {member: number for number, component in enumerate(components) for member in component}
    layer_of: list[int] = []
    for number, component in enumerate(components):
        below = [layer_of[owner[target]] for member in component for target in successors.get(member, ())
                 if target in owner and owner[target] != number]
        layer_of.append(1 + max(below) if below else 0)
    return {member: layer_of[number] for member, number in owner.items()}


def implied(nodes: Iterable[str], successors: Mapping[str, Collection[str]]) -> set[tuple[str, str]]:
    """The edges between different SCCs that another path already implies (dropped by a transitive reduction)."""
    components = strongly_connected(nodes, successors)
    owner = {member: number for number, component in enumerate(components) for member in component}
    reach = [0] * len(components)
    for number, component in enumerate(components):
        bits = 0
        for member in component:
            for target in successors.get(member, ()):
                other = owner.get(target)
                if other is not None and other != number:
                    bits |= (1 << other) | reach[other]
        reach[number] = bits
    found: set[tuple[str, str]] = set()
    for number, component in enumerate(components):
        targets = {owner[target] for member in component for target in successors.get(member, ())
                   if target in owner and owner[target] != number}
        for member in component:
            for target in successors.get(member, ()):
                other = owner.get(target)
                if other is None or other == number:
                    continue
                via = 0
                for step in targets:
                    if step != other:
                        via |= (1 << step) | reach[step]
                if via >> other & 1:
                    found.add((member, target))
    return found


def reachable(nodes: Iterable[str], successors: Mapping[str, Collection[str]]) -> dict[str, set[str]]:
    """Every node's set of nodes reachable by a path of one edge or more."""
    components = strongly_connected(nodes, successors)
    owner = {member: number for number, component in enumerate(components) for member in component}
    reach: list[set[str]] = []
    for number, component in enumerate(components):
        found: set[str] = set()
        for member in component:
            for target in successors.get(member, ()):
                other = owner.get(target)
                if other is None:
                    continue
                found.add(target)
                found |= reach[other] if other != number else set(components[number])
        reach.append(found)
    return {member: reach[owner[member]] for member in owner}


def cycles(nodes: Iterable[str], successors: Mapping[str, Collection[str]]) -> list[list[str]]:
    """The SCCs with more than one node (or a node with an edge to itself): the dependency cycles, largest first."""
    members = list(nodes)
    found = [component for component in strongly_connected(members, successors)
             if len(component) > 1 or component[0] in successors.get(component[0], ())]
    return sorted(found, key=lambda component: (-len(component), component))


class Partition:
    """A partition of ``nodes`` into communities whose quotient over the directed ``order`` edges stays acyclic.

    Two communities may merge only when neither reaches the other through a third community (the merge would close a
    cycle). Reachability is a transitive closure kept as one bit set per community, recomputed after a merge in
    reverse topological order. A cycle already in ``order`` is collapsed into one community at the start."""

    def __init__(self, nodes: Iterable[str], order: Mapping[str, Collection[str]] | None = None,
                 initial: Iterable[Collection[str]] = ()) -> None:
        self.label: dict[str, str] = {node: node for node in sorted(set(nodes))}
        self.groups: dict[str, set[str]] = {node: {node} for node in self.label}
        self.succ: dict[str, set[str]] = {node: set() for node in self.label}
        for source, targets in (order or {}).items():
            if source in self.label:
                self.succ[source].update(target for target in targets if target in self.label and target != source)
        self._reach: dict[str, int] | None = None
        self._bit: dict[str, int] = {}
        for component in strongly_connected(self.label, self.succ):
            for member in component[1:]:
                self._join(self.label[component[0]], self.label[member])
        for group in initial:
            self.gather(group)

    def _join(self, keep: str, gone: str) -> None:
        if keep == gone:
            return
        for node in self.groups[gone]:
            self.label[node] = keep
        self.groups[keep] |= self.groups.pop(gone)
        self.succ[keep] |= self.succ.pop(gone)
        for targets in self.succ.values():
            if gone in targets:
                targets.discard(gone)
                targets.add(keep)
        self.succ[keep].discard(keep)
        self._reach = None

    def _closure(self) -> dict[str, int]:
        if self._reach is None:
            self._bit = {name: 1 << number for number, name in enumerate(sorted(self.groups))}
            reach: dict[str, int] = {}
            for component in strongly_connected(self.groups, self.succ):
                for name in component:
                    bits = 0
                    for target in self.succ[name]:
                        bits |= self._bit[target] | reach.get(target, 0)
                    reach[name] = bits
            self._reach = reach
        return self._reach

    def allowed(self, a: str, b: str) -> bool:
        """Whether communities ``a`` and ``b`` can merge without closing a cycle."""
        reach = self._closure()
        for source, target in ((a, b), (b, a)):
            via = 0
            for step in self.succ[source]:
                if step != target:
                    via |= self._bit[step] | reach[step]
            if via & self._bit[target]:
                return False
        return True

    def merge(self, a: str, b: str) -> str:
        """Merge two communities (the caller checked ``allowed``); the merged one keeps the smaller name."""
        keep, gone = (a, b) if a < b else (b, a)
        self._join(keep, gone)
        return keep

    def gather(self, members: Collection[str], max_size: int = 0) -> None:
        """Merge ``members`` into one community as far as acyclicity (and ``max_size``) allows, retrying a member
        refused earlier after each merge, since a merge can shorten the path that refused it."""
        nodes = sorted(node for node in members if node in self.label)
        if not nodes:
            return
        pending = nodes[1:]
        progress = True
        while pending and progress:
            progress = False
            for member in list(pending):
                a, b = self.label[nodes[0]], self.label[member]
                if a == b:
                    pending.remove(member)
                    continue
                if max_size and len(self.groups[a]) + len(self.groups[b]) > max_size:
                    continue
                if self.allowed(a, b):
                    self.merge(a, b)
                    pending.remove(member)
                    progress = True

    def communities(self) -> list[list[str]]:
        return sorted((sorted(group) for group in self.groups.values()), key=lambda group: (-len(group), group))


def communities(nodes: Sequence[str], weights: Mapping[tuple[str, str], float], *,
                seeds: Iterable[Collection[str]] = (), max_size: int = 0,
                order: Mapping[str, Collection[str]] | None = None) -> list[list[str]]:
    """Greedy modularity communities of the undirected graph ``weights`` ({(a, b): w}, either order, summed) over
    ``nodes``. ``seeds`` are merged first, member by member, where ``order`` allows; ``max_size`` > 0 bounds a
    community's size; with ``order`` (directed edges), no merge closes a cycle in the quotient graph, so the
    communities can be layered. Returns the communities, each sorted, largest first."""
    partition = Partition(nodes, order)
    for seed in seeds:
        partition.gather(seed, max_size)
    between: dict[str, dict[str, float]] = {name: {} for name in partition.groups}
    degree: dict[str, float] = dict.fromkeys(partition.groups, 0.0)
    total = 0.0
    for (left, right), weight in sorted(weights.items()):
        if left == right or left not in partition.label or right not in partition.label or weight <= 0:
            continue
        total += weight
        a, b = partition.label[left], partition.label[right]
        degree[a] += weight
        degree[b] += weight
        if a != b:
            between[a][b] = between[a].get(b, 0.0) + weight
            between[b][a] = between[b].get(a, 0.0) + weight
    groups = partition.groups
    while total > 0:
        candidates = sorted(
            (-(weight / total - degree[a] * degree[b] / (2.0 * total * total)), a, b)
            for a in between for b, weight in between[a].items()
            if a < b and (not max_size or len(groups[a]) + len(groups[b]) <= max_size))
        chosen: tuple[str, str] | None = None
        for gain, a, b in candidates:
            if -gain <= 1e-12:
                break
            if partition.allowed(a, b):
                chosen = (a, b)
                break
        if chosen is None:
            break
        keep = partition.merge(*chosen)
        gone = chosen[1] if keep == chosen[0] else chosen[0]
        degree[keep] += degree.pop(gone)
        for other, weight in between.pop(gone).items():
            del between[other][gone]
            if other != keep:
                between[keep][other] = between[keep].get(other, 0.0) + weight
                between[other][keep] = between[other].get(keep, 0.0) + weight
    return partition.communities()
