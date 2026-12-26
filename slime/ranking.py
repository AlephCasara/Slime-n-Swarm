"""Post hoc check of transient leaders in finite one-step planning."""
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path

from .decision import Problem, Work, solve
from . import portfolio as pf

PRICE = F(1, 100)
METHODS = ("myopic", "rank_first")
ORDERINGS = ("original", "reversed")
AFFECTED = ("myopic", "size", "adaptive")


def run(problem: Problem, price: F | int, policy="size", *, max_states=pf.LIMIT) -> pf.Outcome:
    """Use the original dispatch rules with deferred one-step expansion."""
    if type(problem) is not Problem or type(price) not in (F, int) or price < 0:
        raise ValueError("expected finite Problem and nonnegative exact search price")
    if type(max_states) is not int or max_states < 1:
        raise ValueError("reserve at least one state for the terminal decision")
    mode, overhead = pf._select(problem, policy, price, max_states)
    if mode == "myopic":
        mode = "rank_first"
    plan, failed, states, work = pf._search(problem, mode, max_states)
    return pf.Outcome(plan, mode, failed, states, work, overhead, F(price))


def _solve_pair(problem):
    """Return decisions with and without the original cap for both modes."""
    full, bounded = {}, {}
    for mode in METHODS:
        work = Work()
        tree = solve(problem, mode, work=work)
        full[mode] = pf.Outcome(tree, mode, False, work.states,
                                work.states + work.terminal_calls, 0, PRICE)
        plan, failed, states, units = pf._search(problem, mode, pf.LIMIT)
        bounded[mode] = pf.Outcome(plan, mode, failed, states, units, 0, PRICE)
        if states > pf.LIMIT or (not failed and plan != tree):
            raise AssertionError("cap changed a certified result or was exceeded")
    if full["myopic"].plan != full["rank_first"].plan:
        raise AssertionError("one-step policies disagree without a cap")
    for key in ("states", "search_units"):
        if getattr(full["rank_first"], key) > getattr(full["myopic"], key):
            raise AssertionError("deferred expansion increased unbounded work")
    return full, bounded


def _policies(problem, bounded):
    """Substitute only the one-step engine while preserving dispatch charges."""
    cache = bounded.copy()
    for mode in ("stop", "pruned"):
        plan, failed, states, units = pf._search(problem, mode, pf.LIMIT)
        cache[mode] = pf.Outcome(plan, mode, failed, states, units, 0, PRICE)
    rows = {engine: {} for engine in METHODS}
    for key in pf.POLICIES:
        selected, units = pf._select(problem, key, PRICE, pf.LIMIT)
        for engine in METHODS:
            actual = engine if selected == "myopic" else selected
            rows[engine][key] = replace(cache[actual], selector_units=units)
    return rows


def _comparison(old, new):
    delta = [b.net-a.net for a, b in zip(old, new, strict=True)]
    return {
        "changed_plan": sum(a.plan != b.plan for a, b in zip(old, new, strict=True)),
        "changed_value": sum(a.plan.value != b.plan.value for a, b in zip(old, new, strict=True)),
        "changed_work": sum(a.search_units != b.search_units for a, b in zip(old, new, strict=True)),
        "wins": sum(d > 0 for d in delta), "losses": sum(d < 0 for d in delta),
        "ties": delta.count(0), "mean_gain": pf._rounded(pf._avg(delta)),
        "min_gain": pf._rounded(min(delta)), "max_gain": pf._rounded(max(delta)),
    }


def _measures(group):
    return {
        "mean_states": pf._rounded(pf._avg([r.states for r in group])),
        "mean_search_units": pf._rounded(pf._avg([r.search_units for r in group])),
        "mean_value": pf._rounded(pf._avg([r.plan.value for r in group])),
        "mean_net": pf._rounded(pf._avg([r.net for r in group])),
        "exhausted": sum(r.exhausted for r in group),
    }


def _verdict(blocks):
    balanced = pf._summarize(blocks, pf.MIX)["adaptive_minus_control"]
    shifted = pf._summarize(blocks, pf.SHIFT)["adaptive_minus_control"]
    margins = []
    for family in zip(*blocks, strict=True):
        means = {k: pf._avg([row[k].net for row in family]) for k in pf.POLICIES}
        margins.append(means["adaptive"] - max(means[k] for k in pf.CONTROLS))
    criteria = {
        "primary_lower_above_0.02": all(v["band"][0] > .02 for v in balanced.values()),
        "no_shift_mean_loss": all(v["mean"] >= 0 for v in shifted.values()),
        "family_margin_0.20": min(margins) >= -F(1, 5),
    }
    return {
        "criteria": criteria, "passed": all(criteria.values()),
        "adaptive_minus_control": {
            k: {"mean": pf._rounded(v["mean"]), "band": list(map(pf._rounded, v["band"])),
                "shifted_mean": pf._rounded(shifted[k]["mean"])} for k, v in balanced.items()},
        "worst_family_margin": pf._rounded(min(margins)),
    }


def _witness(problem):
    full, bounded = _solve_pair(problem)
    return {label: {engine: {
        "states": r.states, "search_units": r.search_units, "exhausted": r.exhausted,
        "first": r.plan.first, "value": str(r.plan.value), "net": str(r.net),
    } for engine, r in runs.items()} for label, runs in (("unbounded", full), ("cap", bounded))}


def _analyze(seeds, reverse):
    full = {k: [] for k in METHODS}
    blocks = {k: [] for k in METHODS}
    for seed in seeds:
        for k in METHODS:
            blocks[k].append([])
        for family in pf.FAMILIES:
            p = pf.instance(seed, family)
            if reverse:
                p = replace(p, queries=p.queries[::-1])
            unlimited, bounded = _solve_pair(p)
            rows = _policies(p, bounded)
            for k in METHODS:
                full[k].append(unlimited[k])
                blocks[k][-1].append(rows[k])
    cap = {}
    stats = {}
    for k in METHODS:
        flat = [row for block in blocks[k] for row in block]
        cap[k] = {p: [row[p] for row in flat] for p in AFFECTED}
        stats[k] = {
            "unbounded": _measures(full[k]),
            "capped": {p: _measures(v) for p, v in cap[k].items()},
            "same_size_adaptive_plan": sum(row["size"].plan == row["adaptive"].plan
                                           for row in flat),
            "same_size_adaptive_value": sum(row["size"].plan.value == row["adaptive"].plan.value
                                            for row in flat),
            "size_one_step_calls": sum(row["size"].requested == k for row in flat),
            "adaptive_one_step_calls": sum(row["adaptive"].requested == k for row in flat),
            "verdict": _verdict(blocks[k]),
        }
    stats["effect_rank_first_minus_myopic"] = {
        "unbounded": _comparison(full["myopic"], full["rank_first"]),
        "capped": {key: _comparison(cap["myopic"][key], cap["rank_first"][key])
                   for key in AFFECTED},
    }
    groups = {k: {"unbounded": full[k], **cap[k]} for k in METHODS}
    return stats, groups


def benchmark(seeds=pf.TEST):
    seeds = tuple(seeds)
    if len(seeds) < 2 or len(set(seeds)) != len(seeds):
        raise ValueError("need at least two different blocks")
    result = {"design": {
        "post_hoc": True, "seeds": list(seeds), "instances_per_order": len(seeds)*len(pf.FAMILIES),
        "search_limit": pf.LIMIT, "price": str(PRICE), "families": list(pf.FAMILIES),
        "substitution": "replace myopic in the direct baseline, size and adaptive",
    }}
    variants = {}
    witness = pf.instance(63098, "noisy")
    for order in ORDERINGS:
        stats, groups = _analyze(seeds, order == "reversed")
        if order == "reversed":
            witness = replace(witness, queries=witness.queries[::-1])
        stats["noisy_63098"] = _witness(witness)
        result[order] = stats
        variants[order] = groups
    result["reversed_minus_original"] = {
        k: {key: _comparison(variants["original"][k][key], variants["reversed"][k][key])
            for key in ("unbounded", *AFFECTED)} for k in METHODS}
    return result


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "reports" / "ranking.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
