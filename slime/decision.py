"""Exact finite decisions with conditional independence given latent state."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from typing import Literal

Number = int | F
Vector = tuple[Number, ...]
Budget = tuple[int, ...]


@dataclass(frozen=True)
class Act:
    name: str
    payoff: Vector
    resources: Budget = ()
    allowed: bool = False


@dataclass(frozen=True)
class Query:
    name: str
    p_yes: Vector
    fee: Number
    resources: Budget = ()
    allowed: bool = False


@dataclass(frozen=True)
class Problem:
    prior: Vector
    acts: tuple[Act, ...]
    queries: tuple[Query, ...] = ()
    budget: Budget = ()

    def __post_init__(self):
        def vector(v, size):
            return (type(v) is tuple and len(v) == size
                    and all(type(x) in (int, F) for x in v))

        def resources(b):
            return type(b) is tuple and all(type(x) is int and x >= 0 for x in b)

        if not resources(self.budget):
            raise ValueError("resources must be nonnegative integer tuples")
        if type(self.prior) is not tuple or not vector(self.prior, len(self.prior)):
            raise ValueError("expected tuple of exact prior probabilities")
        if any(x < 0 for x in self.prior) or sum(self.prior) != 1:
            raise ValueError("invalid probability mass")
        for items, kind in ((self.acts, Act), (self.queries, Query)):
            if type(items) is not tuple or any(type(x) is not kind for x in items):
                raise ValueError(f"expected tuple of {kind.__name__}")
        names = {"STOP"}
        for item in self.acts + self.queries:
            if (type(item.name) is not str or not item.name.strip()
                    or item.name in names or type(item.allowed) is not bool):
                raise ValueError("invalid name, duplicate or invalid permission")
            names.add(item.name)
            if not resources(item.resources) or len(item.resources) != len(self.budget):
                raise ValueError("incompatible resources")
            if isinstance(item, Act):
                if not vector(item.payoff, len(self.prior)):
                    raise ValueError("one exact payoff required per state")
            else:
                if not vector(item.p_yes, len(self.prior)) or any(
                    not 0 <= p <= 1 for p in item.p_yes
                ):
                    raise ValueError("invalid likelihood")
                if type(item.fee) not in (int, F) or item.fee < 0:
                    raise ValueError("expected nonnegative exact query fee")


@dataclass(frozen=True)
class Plan:
    first: str
    value: F
    fees: F = F(0)
    probes: F = F(0)
    # (response, probability, continuation). Omit zero-mass branches.
    branches: tuple[tuple[bool, F, "Plan"], ...] = ()


def _fits(item, budget):
    return item.allowed and all(x <= y for x, y in zip(item.resources, budget, strict=True))


@dataclass
class Work:
    states: int = 0
    bounds: int = 0
    pruned: int = 0
    terminal_calls: int = 0


class SearchLimit(RuntimeError):
    """A result is not certified within the requested search budget."""


def solve(problem: Problem, mode: Literal["stop", "myopic", "optimal", "pruned", "rank_first"] = "optimal",
          *, max_states: int | None = None, work: Work | None = None) -> Plan:
    """Return a policy tree and its actual expected net utility.

    Each query is available once. Tie order: STOP, acts, queries in input order.
    Myopic ranks by one-step value, then replans after each observation.
    rank_first defers recursion until the final one-step winner is known.
    Optimal is exponential and intended only for small reference problems.
    """
    if mode not in ("stop", "myopic", "optimal", "pruned", "rank_first"):
        raise ValueError("unknown planning mode")
    if max_states is not None and (type(max_states) is not int or max_states < 0):
        raise ValueError("invalid state limit")
    stats = work if work is not None else Work()
    initial = stats.states

    def upper_bound(belief, budget):
        stats.bounds += 1
        payoffs = [act.payoff for act in problem.acts if _fits(act, budget)]
        return sum(p * max([0] + [v[i] for v in payoffs]) for i, p in enumerate(belief))

    def terminal(belief, budget):
        stats.terminal_calls += 1
        best = Plan("STOP", F(0))
        for act in problem.acts:
            if _fits(act, budget):
                value = sum((p * x for p, x in zip(belief, act.payoff, strict=True)), F(0))
                if value > best.value:
                    best = Plan(act.name, value)
        return best

    def outcomes(belief, query):
        for yes in (False, True):
            joint = tuple(p * (q if yes else 1 - q)
                          for p, q in zip(belief, query.p_yes, strict=True))
            mass = sum(joint, F(0))
            if mass:
                yield yes, mass, tuple(p / mass for p in joint)

    def build_plan(query, branches, net):
        return Plan(query.name, net,
                    query.fee + sum(p * plan.fees for _, p, plan in branches),
                    1 + sum(p * plan.probes for _, p, plan in branches), branches)

    @cache
    def visit(belief, budget, remaining):
        if max_states is not None and stats.states - initial >= max_states:
            raise SearchLimit("state limit reached before completing the plan")
        stats.states += 1
        best = terminal(belief, budget)
        if mode == "stop":
            return best
        best_score = best.value
        # Historical myopic mode immediately expands each transient leader.
        # Keep one pending winner instead in rank_first. No extra terminal
        # evaluations or posterior calculations are needed to expand it.
        winner = None
        for i, query in enumerate(remaining):
            if not _fits(query, budget):
                continue
            after = tuple(x - y for x, y in zip(budget, query.resources, strict=True))
            if mode == "pruned" and upper_bound(belief, after) - query.fee <= best_score:
                stats.pruned += 1
                continue
            rest = remaining[:i] + remaining[i+1:]
            paths = list(outcomes(belief, query))
            if mode in ("myopic", "rank_first"):
                score = sum(p * terminal(b, after).value for _, p, b in paths) - query.fee
                if score <= best_score:
                    continue
                if mode == "rank_first":
                    best_score = score
                    winner = query, after, rest, paths
                    continue
            branches = tuple((yes, p, visit(b, after, rest)) for yes, p, b in paths)
            net = sum(p * plan.value for _, p, plan in branches) - query.fee
            if mode != "myopic":
                score = net
            if score > best_score:
                best_score = score
                best = build_plan(query, branches, net)
        if winner is not None:
            query, after, rest, paths = winner
            branches = tuple((yes, p, visit(b, after, rest)) for yes, p, b in paths)
            net = sum(p * plan.value for _, p, plan in branches) - query.fee
            best = build_plan(query, branches, net)
        return best

    try:
        return visit(tuple(map(F, problem.prior)), problem.budget, problem.queries)
    finally:
        visit.cache_clear()
