"""Pure dependency planning and evidence-based estimates.

No process creation, authorization, or database mutation. The caller must
validate workspace access and persist graph submission/claims transactionally.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
import statistics
from typing import Iterable, Mapping

SUCCESS = "SUCCEEDED"
FAILED = frozenset(("FAILED", "INTERRUPTED", "TIMED_OUT", "CANCELLED", "BLOCKED"))
VALID_STATES = FAILED | {SUCCESS, "QUEUED", "RUNNING"}


@dataclass(frozen=True)
class Node:
    id: str
    dependencies: tuple[str, ...] = ()
    priority: int = 0
    created: float = 0.0

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("invalid node identity")
        if not isinstance(self.dependencies, tuple) or any(
                not isinstance(x, str) or not x.strip() for x in self.dependencies):
            raise ValueError("invalid dependencies")
        if len(set(self.dependencies)) != len(self.dependencies) or self.id in self.dependencies:
            raise ValueError("duplicate or self dependency")
        if type(self.priority) is not int or not math.isfinite(self.created):
            raise ValueError("invalid priority or creation time")


class Graph:
    def __init__(self, nodes: Iterable[Node]):
        self.nodes: dict[str, Node] = {}
        for n in nodes:
            if n.id in self.nodes:
                raise ValueError("duplicate node")
            self.nodes[n.id] = n
        self.children = {k: [] for k in self.nodes}
        degree = {}
        for n in self.nodes.values():
            degree[n.id] = len(n.dependencies)
            for d in n.dependencies:
                if d not in self.nodes:
                    raise ValueError("unknown dependency")
                self.children[d].append(n.id)
        ready = [k for k, v in degree.items() if v == 0]
        heapq.heapify(ready)
        order = []
        while ready:
            k = heapq.heappop(ready)
            order.append(k)
            for child in self.children[k]:
                degree[child] -= 1
                if degree[child] == 0:
                    heapq.heappush(ready, child)
        if len(order) != len(self.nodes):
            raise ValueError("dependency cycle")
        self.order = tuple(order)

    def readiness(self, states: Mapping[str, str]):
        """Compute reasons, including transitive failed prerequisites.

        A missing state is unknown, never success. This does not alter jobs.
        """
        if set(states) - set(self.nodes) or any(v not in VALID_STATES for v in states.values()):
            raise ValueError("invalid state snapshot")
        result = {}
        for k in self.order:
            state = states.get(k)
            if state != "QUEUED":
                result[k] = ("not_queued" if state else "state_unknown", ())
                continue
            failed = tuple(d for d in self.nodes[k].dependencies
                           if states.get(d) in FAILED or result[d][0] == "dependency_failed")
            pending = tuple(d for d in self.nodes[k].dependencies if states.get(d) != SUCCESS)
            result[k] = ("dependency_failed", failed) if failed else (
                ("waiting_dependencies", pending) if pending else ("ready", ()))
        return result

    def critical_remaining(self, durations: Mapping[str, float | None]):
        """Longest downstream path by duration; None propagates unknown evidence."""
        if set(durations) - set(self.nodes):
            raise ValueError("unknown duration identity")
        if any(v is not None and (not math.isfinite(v) or v < 0) for v in durations.values()):
            raise ValueError("invalid duration")
        remaining = {}
        paths = {}
        for k in reversed(self.order):
            d = durations.get(k)
            children = self.children[k]
            if d is None or any(remaining[c] is None for c in children):
                remaining[k], paths[k] = None, None
            else:
                next_id = max(children, key=lambda c: (remaining[c], c), default=None)
                remaining[k] = d + (remaining[next_id] if next_id is not None else 0.0)
                paths[k] = (k,) + (paths[next_id] if next_id is not None else ())
        return remaining, paths

    def ranked_ready(self, states, durations, now, aging_seconds=60, starvation_seconds=900):
        """Deterministic order: aged jobs first, then priority, critical path and age.

        An aged job still must pass resource and conflict admission in the caller.
        """
        if not math.isfinite(now) or aging_seconds <= 0 or starvation_seconds <= 0:
            raise ValueError("invalid fairness configuration")
        ready = self.readiness(states)
        critical, _ = self.critical_remaining(durations)

        def rank(k):
            n = self.nodes[k]
            age = max(0.0, now - n.created)
            if age >= starvation_seconds:
                return (0, n.created, 0, 0, k)
            return (1, -(n.priority + int(age // aging_seconds)),
                    -(critical[k] if critical[k] is not None else -1.0),
                    n.created, k)
        return sorted((k for k, r in ready.items() if r[0] == "ready"), key=rank)


@dataclass(frozen=True)
class Estimate:
    central: float
    low: float
    high: float
    confidence: str
    observations: int
    basis: str


def quantile(values, p):
    v = sorted(values)
    pos = (len(v) - 1) * p
    a = int(pos)
    b = min(a + 1, len(v) - 1)
    return v[a] + (v[b] - v[a]) * (pos - a)


def duration_estimate(durations: Iterable[float], minimum_samples=5):
    """Empirical comparable completed durations, not a calibrated prediction interval."""
    if type(minimum_samples) is not int or minimum_samples < 3:
        raise ValueError("invalid sample requirement")
    v = [float(x) for x in durations]
    if any(not math.isfinite(x) or x < 0 for x in v):
        raise ValueError("invalid duration evidence")
    if len(v) < minimum_samples:
        return None
    return Estimate(statistics.median(v), quantile(v, .1), quantile(v, .9),
                    "medium" if len(v) >= 20 else "low", len(v), "comparable_completed_jobs")


def checkpoint_estimate(checkpoints: Iterable[tuple[float, int]], total: int):
    """Verified monotonic completed units only; time is never itself progress.

    Checkpoints must already be authenticated/verified by the caller.
    """
    if type(total) is not int or total <= 0:
        raise ValueError("invalid total")
    v = list(checkpoints)
    if any(not math.isfinite(t) or type(u) is not int or not 0 <= u <= total for t, u in v):
        raise ValueError("invalid checkpoint")
    if any(t2 <= t1 or u2 < u1 for (t1, u1), (t2, u2) in zip(v, v[1:])):
        raise ValueError("non-monotonic checkpoint")
    if not v:
        return None
    left = total - v[-1][1]
    if left == 0:
        return Estimate(0, 0, 0, "complete", len(v), "verified_checkpoints")
    rates = [(t2-t1)/(u2-u1) for (t1,u1),(t2,u2) in zip(v,v[1:]) if u2>u1]
    if len(rates) < 3:
        return None
    # Including elapsed no-progress gaps in the next advancing interval avoids optimism.
    advancing = [v[0]]
    for t, u in v[1:]:
        if u > advancing[-1][1]:
            advancing.append((t, u))
    rates = [(t2-t1)/(u2-u1) for (t1,u1),(t2,u2) in zip(advancing,advancing[1:])]
    if len(rates) < 3:
        return None
    # Account for the current observed stall without extrapolating it as progress.
    stall = v[-1][0] - advancing[-1][0]
    return Estimate(left*statistics.median(rates),
                    left*quantile(rates,.1),
                    max(left*quantile(rates,.9), stall),
                    "low" if len(rates)<10 or stall else "medium",
                    len(rates), "verified_checkpoint_rates")
