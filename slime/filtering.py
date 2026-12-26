"""Paired stress test of query screening before size-based planning."""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import stdev

from .decision import Act, Problem, Query, solve
from .portfolio import LIMIT, PRICES, Outcome, run as dispatch

TEST = range(72000, 72096)
FAMILIES = ("code", "high_stakes", "support", "resources", "redundant", "dominance")
CONTROLS = ("stop", "size", "adaptive", "near_filter")
POLICIES = CONTROLS + ("exact_filter",)
THRESHOLDS = {"exact_filter": F(0), "near_filter": F(1, 20)}
PRIMARY = F(1, 100)


@dataclass(frozen=True)
class Screen:
    model: Problem
    removed: tuple[str, ...]
    nonconstant_removed: tuple[str, ...]
    units: int


def screen(problem: Problem, policy="exact_filter") -> Screen:
    """Test variation only at supported states of initially feasible queries."""
    if policy not in THRESHOLDS:
        raise ValueError("unknown filter")
    support = [i for i, p in enumerate(problem.prior) if p > 0]
    kept, removed, varying = [], [], []
    for query in problem.queries:
        feasible = query.allowed and all(x <= y for x, y in
                                         zip(query.resources, problem.budget, strict=True))
        if feasible:
            values = [query.p_yes[i] for i in support]
            amplitude = max(values) - min(values)
            if amplitude <= THRESHOLDS[policy]:
                removed.append(query.name)
                if amplitude:
                    varying.append(query.name)
                continue
        kept.append(query)
    return Screen(replace(problem, queries=tuple(kept)), tuple(removed), tuple(varying),
                  1 + len(problem.queries))


def run(problem: Problem, price: F | int, policy="exact_filter", *, max_states=LIMIT) -> Outcome:
    """Run one policy with all filtering work included in selector_units."""
    if policy not in POLICIES or type(problem) is not Problem:
        raise ValueError("expected a valid policy and a finite decision problem")
    if policy not in THRESHOLDS:
        return dispatch(problem, price, policy, max_states=max_states)
    selected = screen(problem, policy)
    result = dispatch(selected.model, price, "size", max_states=max_states)
    return replace(result, selector_units=result.selector_units + selected.units)


def _base(rng, family):
    if family == "code":
        prize = rng.randint(8, 16)
        acts = tuple(Act(f"guess{i}", tuple(prize if i == j else -prize for j in range(8)),
                         allowed=True) for i in range(8))
        qs = tuple(Query(f"q{i}", tuple((j >> i) & 1 for j in range(8)), F(1, 2), allowed=True)
                   for i in range(3))
        return Problem((F(1, 8),)*8, acts, qs)
    if family == "high_stakes":
        prize = rng.randint(100, 300)
        q = Query("weak", (F(1, 2), F(rng.randint(51, 55), 100)), F(1, 4), allowed=True)
        return Problem((F(1, 2),)*2, (Act("take", (-prize, prize), allowed=True),), (q,))
    if family == "support":
        qs = []
        for i in range(2):
            a = F(rng.randint(6, 9), 10)
            qs.append(Query(f"q{i}", (1-a, a, 0), F(1, 2), allowed=True))
        return Problem((F(1, 2), F(1, 2), 0), (Act("take", (-8, 5, 100), allowed=True),),
                       tuple(qs))
    if family == "resources":
        acts = (Act("left", (7, 7, -9, -9), (1, 2), True),
                Act("right", (-9, -9, 7, 7), (2, 1), True),
                Act("blocked", (1000,)*4, (0, 0), False))
        qs = tuple(Query(f"q{i}", likelihood, F(rng.randrange(3), 4),
                         (rng.randrange(2), rng.randrange(2)), i < 2 or rng.random() < .5)
                   for i, likelihood in enumerate(((0, 0, 1, 1), (0, 1, 1, 0), (0, 0, 0, 1))))
        return Problem((F(1, 4),)*4, acts, qs, (2, 2))
    if family == "redundant":
        qs = [Query("costly", (0, 1, 1), 1, allowed=True),
              Query("cheap", (0, 1, 1), F(1, 4), allowed=True)]
        rng.shuffle(qs)
        return Problem((F(1, 3),)*3, (Act("take", (-8, 4, 5), allowed=True),), tuple(qs))
    if family == "dominance":
        acts = (Act("safe", (7,)*4, allowed=True),
                Act("other", tuple(rng.randint(0, 6) for _ in range(4)), allowed=True))
        qs = tuple(Query(f"test{i}", tuple(int(j == i) for j in range(4)),
                         F(1, 4), allowed=True) for i in range(3))
        return Problem((F(1, 4),)*4, acts, qs)
    raise ValueError(family)


def twins(seed, family):
    """Matched observations, differing only by two inserted distractions."""
    rng = Random(10*seed + FAMILIES.index(family))
    clean = _base(rng, family)
    qs = list(clean.queries)
    for i, p in enumerate((F(1, 4), F(3, 4))):
        likelihood = tuple(p if w else 1-p for w in clean.prior)
        coin = Query(f"coin{i}", likelihood, F(1, 4), (0,)*len(clean.budget), True)
        qs.insert(rng.randrange(len(qs)+1), coin)
    return clean, replace(clean, queries=tuple(qs))


def _evaluate(problem, audit, value):
    # Only adaptive dispatch may change plans with price. Retain all charges
    # even when replaying a precomputed tree at several computational prices.
    fixed = {}
    optimum = value(problem)
    for policy in POLICIES:
        if policy != "adaptive":
            fixed[policy] = run(problem, 0, policy)
        if policy in THRESHOLDS:
            diagnostic = screen(problem, policy)
            audit[policy]["removed"] += len(diagnostic.removed)
            audit[policy]["nonconstant"] += len(diagnostic.nonconstant_removed)
            audit[policy]["strict_optimum_loss"] += (
                value(diagnostic.model) < optimum
                if diagnostic.nonconstant_removed else False)
    values = {}
    for price in PRICES:
        row = {key: replace(result, price=price) for key, result in fixed.items()}
        row["adaptive"] = run(problem, price, "adaptive")
        if any(v.states > LIMIT or v.plan.value > optimum for v in row.values()):
            raise AssertionError("invalid state expenditure or infeasible value")
        values[price] = row
    return optimum, values


def _avg(vals):
    return sum(vals, F(0)) / len(vals)


def _round(val):
    return round(float(val), 8)


def _crossing(clean, contaminated):
    """Positive expected benefit of exact screening over size at prevalence r."""
    if clean == contaminated:
        return {"relation": "all" if clean > 0 else "none", "r": None}
    root = -clean / (contaminated - clean)
    if min(clean, contaminated) > 0:
        return {"relation": "all", "r": None}
    if max(clean, contaminated) <= 0:
        return {"relation": "none", "r": None}
    return {"relation": "above" if contaminated > clean else "below",
            "r": str(root), "fraction": _round(root)}


def _summary(rows):
    # rows[seed][family][contamination] maps policy to billed Outcome.
    raw = [row for block in rows for pair in block for row in pair]
    averages = {}
    for policy in POLICIES:
        group = [row[policy] for row in raw]
        averages[policy] = {
            "mean_net": _round(_avg([r.net for r in group])),
            "mean_value": _round(_avg([r.plan.value for r in group])),
            "mean_search_units": _round(_avg([r.search_units for r in group])),
            "mean_selector_units": _round(_avg([r.selector_units for r in group])),
            "exhausted": sum(r.exhausted for r in group),
        }
    contrasts = {}
    lower = []
    for key in CONTROLS:
        ds = [_avg([row["exact_filter"].net - row[key].net
                    for pair in block for row in pair]) for block in rows]
        mean = _avg(ds)
        radius = 2.5 * stdev(ds) / sqrt(len(ds))
        lower.append(mean - radius)
        contrasts[key] = {
            "mean": _round(mean),
            "band": [_round(mean-radius), _round(mean+radius)],
            "wins": sum(x > 0 for x in ds), "losses": sum(x < 0 for x in ds),
            "ties": ds.count(0),
        }

    def differences(pairs):
        return tuple(_avg([pair[i]["exact_filter"].net - pair[i]["size"].net
                           for pair in pairs]) for i in (0, 1))

    clean, contaminated = differences([pair for block in rows for pair in block])
    families = {}
    omission = {}
    worst = []
    for i, family in enumerate(FAMILIES):
        pairs = [block[i] for block in rows]
        x, y = differences(pairs)
        worst.append((x+y)/2)
        n = len(FAMILIES)
        left = (n*clean-x)/(n-1)
        right = (n*contaminated-y)/(n-1)
        omission[family] = {"mean_vs_size": _round((left+right)/2),
                            "positive_for_contamination": _crossing(left, right)}
        families[family] = {
            "clean_vs_size": _round(x),
            "contaminated_vs_size": _round(y),
            "mean_vs_size": _round((x+y)/2),
            "mean_vs_near_filter": _round(_avg([row["exact_filter"].net - row["near_filter"].net
                                                for pair in pairs for row in pair])),
        }
    return {
        "policies": averages, "exact_minus_control": contrasts,
        "clean_vs_size": _round(clean), "contaminated_vs_size": _round(contaminated),
        "positive_vs_size_for_contamination": _crossing(clean, contaminated),
        "families": families, "omit_one_family": omission,
    }, min(lower) > .02, min(worst) >= -F(1, 5)


def benchmark(seeds=TEST):
    seeds = tuple(seeds)
    if (len(seeds) < 2 or len(set(seeds)) != len(seeds)
            or any(type(s) is not int or s < 0 for s in seeds)):
        raise ValueError("need at least two distinct nonnegative integer seeds")
    audit = {k: dict(removed=0, nonconstant=0, strict_optimum_loss=0) for k in THRESHOLDS}
    @lru_cache(maxsize=512)
    def value(problem):
        # The unconstrained oracle only checks invariance, never routes.
        return solve(problem, "pruned").value

    blocks = []
    for seed in seeds:
        block = []
        for family in FAMILIES:
            clean, distracted = twins(seed, family)
            v1, first = _evaluate(clean, audit, value)
            v2, second = _evaluate(distracted, audit, value)
            if v1 != v2 or screen(distracted).model != clean:
                raise AssertionError((seed, family))
            block.append((first, second))
        blocks.append(block)
    results = {}
    for price in PRICES:
        paired = [[(a[price], b[price]) for a, b in block] for block in blocks]
        report, gain, family_ok = _summary(paired)
        results[str(price)] = report
        if price == PRIMARY:
            criteria = {"primary_lower_above_0.02": gain, "family_margin_0.20": family_ok}
    return {
        "design": {"seeds": list(seeds), "families": list(FAMILIES), "limit": LIMIT,
                   "primary_price": str(PRIMARY), "band": "paired mean +/- 2.50 SE by seed",
                   "screen_units": "1 + number of original queries"},
        "identical_optimum_pairs": len(seeds)*len(FAMILIES),
        "filter_audit": audit, "prices": results, "criteria": criteria,
        "passed": all(criteria.values()),
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "reports" / "filtering.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
