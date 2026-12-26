"""Cost-aware dispatch for finite choices. No external actions or learned labels."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from itertools import product
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import stdev

from .decision import Act, Plan, Problem, Query, SearchLimit, Work, solve

MODES = ("stop", "myopic", "pruned")
CONTROLS = MODES + ("size",)
POLICIES = CONTROLS + ("adaptive",)
FAMILIES = ("dominance", "complement", "resources", "strong", "decoy", "noisy")
MIX = (1, 1, 1, 1, 1, 1)
SHIFT = (1, 1, 1, 1, 4, 4)
LIMIT = 32
PRICES = (F(0), F(1, 100), F(1, 20), F(1, 5))
TEST = range(63000, 63128)


@dataclass(frozen=True)
class Outcome:
    plan: Plan
    requested: str
    exhausted: bool
    states: int
    search_units: int
    selector_units: int
    price: F

    @property
    def net(self):
        return self.plan.value - self.price * (self.search_units + self.selector_units)


def _viable(option, budget):
    return option.allowed and all(x <= y for x, y in zip(option.resources, budget, strict=True))


def _headroom(problem, fees):
    """Upper bound on gain from any first query, ignoring later fees."""
    payoffs = [(0,) * len(problem.prior)]
    payoffs.extend(a.payoff for a in problem.acts if _viable(a, problem.budget))

    def mean(values):
        return sum(x * p for x, p in zip(values, problem.prior, strict=True))

    perfect = mean(map(max, zip(*payoffs, strict=True)))
    immediate = max(map(mean, payoffs))
    return perfect - immediate - min(fees) if fees else F(0)


def _select(problem, policy, price, limit):
    if policy in MODES:
        return policy, 0
    if policy not in ("size", "adaptive"):
        raise ValueError("unknown controller")
    fees = [q.fee for q in problem.queries if _viable(q, problem.budget)]
    k = len(fees)
    # Avoid constructing huge powers when the search would not fit anyway.
    fits = k < limit.bit_length() and 3**k < limit
    if policy == "size":
        return ("pruned" if fits else "myopic"), 1
    gain = _headroom(problem, fees)
    if not k or gain <= price * (3 + 2*k):
        return "stop", 3
    if fits and gain > price * (2 * 3**k + k * 3**(k-1)):
        return "pruned", 3
    return "myopic", 3


def _search(problem, mode, limit):
    work = Work()
    exhausted = False
    try:
        # Reserve one state for a fallback if no plan can be certified.
        cap = limit if mode == "stop" else limit - 1
        plan = solve(problem, mode, max_states=cap, work=work)
    except SearchLimit:
        exhausted = True
        plan = solve(problem, "stop", max_states=1, work=work)
    units = work.states + work.terminal_calls + work.bounds
    return plan, exhausted, work.states, units


def run(problem: Problem, price: F | int, policy="adaptive", *, max_states=LIMIT) -> Outcome:
    """Select then construct one policy tree, charging search and dispatch."""
    if type(problem) is not Problem or type(price) not in (F, int) or price < 0:
        raise ValueError("expected finite Problem and nonnegative exact search price")
    if type(max_states) is not int or max_states < 1:
        raise ValueError("reserve at least one state for the terminal decision")
    mode, overhead = _select(problem, policy, price, max_states)
    plan, failed, states, work = _search(problem, mode, max_states)
    return Outcome(plan, mode, failed, states, work, overhead, F(price))


def instance(seed, family):
    """The seed is shared across families only for grouping paired results."""
    rng = Random(10*seed + FAMILIES.index(family))

    def prior(n):
        weights = [rng.randint(1, 7) for _ in range(n)]
        return tuple(F(w, sum(weights)) for w in weights)

    def sensor(n):
        return tuple(F(rng.randint(0, 4), 4) for _ in range(n))

    if family in ("complement", "decoy"):
        worlds = tuple(product((0, 1), repeat=3))
        prize = rng.randint(9, 17)
        fee = F(rng.randint(1, 3), 2)
        acts = tuple(Act(f"bet{i}", tuple(prize if sum(w) % 2 == i else 0 for w in worlds),
                         allowed=True) for i in (0, 1))
        queries = [Query(f"bit{i}", col, fee, allowed=True)
                   for i, col in enumerate(zip(*worlds))]
        if family == "decoy":
            queries.append(Query("coin", (F(1, 2),)*8, fee, allowed=True))
            rng.shuffle(queries)
        return Problem((F(1, 8),)*8, acts, tuple(queries))
    if family == "dominance":
        acts = (Act("constant", (9, 9, 9), allowed=True),
                Act("other", tuple(rng.randint(0, 8) for _ in range(3)), allowed=True))
        qs = tuple(Query(f"q{i}", sensor(3), F(1, 4), allowed=True)
                   for i in range(rng.randint(3, 5)))
        return Problem(prior(3), acts, qs)
    if family == "resources":
        def cost():
            return rng.randrange(3), rng.randrange(3)

        acts = tuple(Act(f"a{i}", tuple(rng.randint(-10, 10) for _ in range(4)),
                         cost(), rng.randrange(4) != 0) for i in range(3))
        qs = tuple(Query(f"q{i}", sensor(4), F(rng.randrange(4), 4),
                         cost(), rng.randrange(4) != 0) for i in range(4))
        return Problem(prior(4), acts, qs, (rng.randint(1, 3), rng.randint(1, 3)))
    if family == "strong":
        qs = [Query("accurate", (0, 1, 1), F(1, 4), allowed=True)]
        qs.extend(Query(f"q{i}", (F(1, 2),)*3, F(1, 4), allowed=True)
                  for i in range(rng.randint(2, 4)))
        rng.shuffle(qs)
        return Problem(prior(3), (Act("accept", (-8, 6, 9), allowed=True),), tuple(qs))
    qs = []
    for i in range(4):
        a = F(rng.randint(6, 9), 10)
        qs.append(Query(f"q{i}", (1-a, a), F(rng.randrange(4), 4), allowed=True))
    return Problem(prior(2), (Act("accept", (-8, 8), allowed=True),), tuple(qs))


def _matrix(problem):
    """Reuse identical searches offline only, retaining the full bill each time."""
    cache = {m: _search(problem, m, LIMIT) for m in MODES}
    rows = {}
    for price in PRICES:
        by_policy = {}
        for policy in POLICIES:
            method, overhead = _select(problem, policy, price, LIMIT)
            plan, failed, states, work = cache[method]
            if states > LIMIT or (failed and plan != cache["stop"][0]):
                raise AssertionError("invalid fallback or budget overrun")
            by_policy[policy] = Outcome(plan, method, failed, states, work, overhead, price)
        rows[price] = by_policy
    return rows


def _rounded(value):
    return round(float(value), 8)


def _avg(values):
    return sum(values, F(0)) / len(values)


def _contrast(deltas):
    mean = _avg(deltas)
    radius = 2.5 * stdev(deltas) / sqrt(len(deltas))
    return {
        "mean": mean,
        "band": [mean - radius, mean + radius],
        "wins": sum(d > 0 for d in deltas),
        "ties": deltas.count(0),
        "losses": sum(d < 0 for d in deltas),
    }


def _summarize(paired, weights):
    """Use one weighted observation per seed, not six independent matches."""
    def score(row):
        return {**{k: v.net for k, v in row.items()},
                "ceiling": max(row[k].net for k in CONTROLS)}

    blocks = []
    for block in paired:
        values = [score(row) for row in block]
        blocks.append({key: sum(w * s[key] for w, s in zip(weights, values, strict=True))
                       / sum(weights) for key in values[0]})
    return {
        "mean_net": {k: _rounded(_avg([s[k] for s in blocks])) for k in blocks[0]},
        "adaptive_minus_control": {
            k: _contrast([s["adaptive"] - s[k] for s in blocks]) for k in CONTROLS},
        "regret": {k: _rounded(_avg([s["ceiling"] - s[k] for s in blocks]))
                   for k in POLICIES},
    }


def _diagnose(batch):
    result = {}
    for policy in POLICIES:
        runs = [row[policy] for row in batch]
        result[policy] = {
            "routed": {k: sum(r.requested == k for r in runs) for k in MODES},
            "exhausted": sum(r.exhausted for r in runs),
            "mean_states": _rounded(_avg([r.states for r in runs])),
            "mean_search_units": _rounded(_avg([r.search_units for r in runs])),
            "selector_units": runs[0].selector_units,
            "mean_fees": _rounded(_avg([r.plan.fees for r in runs])),
            "mean_value": _rounded(_avg([r.plan.value for r in runs])),
        }
    return result


def _family(rows, seeds):
    means = {k: _avg([r[k].net for r in rows]) for k in POLICIES}
    best = max(CONTROLS, key=means.get)
    gaps = [max(r[k].net for k in CONTROLS) - r["adaptive"].net for r in rows]
    worst = gaps.index(max(gaps))
    return {
        "mean_net": {k: _rounded(v) for k, v in means.items()},
        "best_control": best,
        "adaptive_minus_best": means["adaptive"] - means[best],
        "worst_regret": _rounded(gaps[worst]),
        "worst_seed": seeds[worst],
        "requested": rows[worst]["adaptive"].requested,
        "mean_regret": _rounded(_avg(gaps)),
    }


def _decoy_audit(seeds):
    """Post hoc check against the analytical optimum for parity, not the portfolio."""
    gaps, cleaned_gaps, changes = [], [], []
    for seed in seeds:
        p = instance(seed, "decoy")
        cleaned = replace(p, queries=tuple(q for q in p.queries if q.name != "coin"))
        prize = max(p.acts[0].payoff)
        best = max(F(prize, 2), prize - sum(q.fee for q in cleaned.queries))
        original = run(p, F(1, 100))
        stripped = run(cleaned, F(1, 100))
        gaps.append(best - original.plan.value)
        cleaned_gaps.append(best - stripped.plan.value)
        changes.append(stripped.net - original.net)
    return {
        "mean_gap_to_unrestricted_value": _rounded(_avg(gaps)),
        "mean_gap_without_coin": _rounded(_avg(cleaned_gaps)),
        "strict_value_losses": sum(g > 0 for g in gaps),
        "net_improvements_without_coin": sum(d > 0 for d in changes),
        "mean_net_change_without_coin": _rounded(_avg(changes)),
        "worst_net_change_without_coin": _rounded(min(changes)),
    }


def benchmark(seeds=TEST):
    seeds = tuple(seeds)
    if (len(seeds) < 2 or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or seed < 0 for seed in seeds)):
        raise ValueError("need at least two distinct nonnegative integer seeds")
    design = {
        "seeds": list(seeds), "state_limit": LIMIT, "families": FAMILIES,
        "mix": MIX, "shift": SHIFT, "primary_price": "1/100",
        "unit": "state expansion, terminal evaluation or information bound",
        "band": "paired mean +/- 2.50 standard errors by seed",
    }
    blocks = [[_matrix(instance(seed, family)) for family in FAMILIES] for seed in seeds]
    results = {}
    for price in PRICES:
        paired = [[m[price] for m in block] for block in blocks]
        results[str(price)] = {
            "balanced": _summarize(paired, MIX),
            "shifted": _summarize(paired, SHIFT),
            "work": _diagnose([row for block in paired for row in block]),
            "families": {family: _family(rows, seeds)
                         for family, rows in zip(FAMILIES, zip(*paired), strict=True)},
        }
    primary = results[design["primary_price"]]
    checks = {
        "primary_lower_above_0.02": all(v["band"][0] > .02 for v in
                                       primary["balanced"]["adaptive_minus_control"].values()),
        "no_shift_mean_loss": all(v["mean"] >= 0 for v in
                                  primary["shifted"]["adaptive_minus_control"].values()),
        "family_margin_0.20": all(v["adaptive_minus_best"] >= -F(1, 5)
                                 for v in primary["families"].values()),
    }
    # The decision uses unrounded contrasts. Round only for the JSON artifact.
    for price in results.values():
        for scheme in ("balanced", "shifted"):
            for pair in price[scheme]["adaptive_minus_control"].values():
                pair["mean"] = _rounded(pair["mean"])
                pair["band"] = list(map(_rounded, pair["band"]))
        for family in price["families"].values():
            family["adaptive_minus_best"] = _rounded(family["adaptive_minus_best"])
    return {"design": design, "prices": results, "criteria": checks,
            "passed": all(checks.values()), "post_hoc_decoy": _decoy_audit(seeds)}


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "reports" / "portfolio.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
