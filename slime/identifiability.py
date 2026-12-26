"""Two latent worlds with identical feedback, plus optional paid audits."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product
import json
from pathlib import Path

# Visible win, visible loss, hidden win, hidden loss, in units of 1/20.
COUNTS = ((5, 5, 8, 2), (5, 5, 2, 8))
HIGH, LOW = F(13, 20), F(7, 20)
GAP, MISSING, ACCURACY = HIGH - LOW, F(1, 2), F(4, 5)
HORIZONS = (2, 8, 32)
BUDGETS = (0, 1, 2, 4)
FEES = (0, F(1, 10), F(1, 2), 2, 5)
FLIPS = (F(0), F(1, 4), F(1, 2), F(1))
SIMPLE = ("alternate", "first", "quota", "two_votes")
POLICIES = SIMPLE + ("adaptive", "one_break_even")
STATE_PRICES = (F(1, 10000), F(1, 1000), F(1, 100))


def blind_regret(code: int, world: int) -> F:
    """One bit per decision node of a three-level ternary observation tree."""
    if (type(code) is not int or not 0 <= code < 2**13
            or type(world) is not int or world not in (0, 1)):
        raise ValueError("invalid tree or world")
    # Node masses use denominator 20**depth. Express all rewards over 20**3.
    weights = [1]
    reward = 0
    for node in range(13):
        arm = (code >> node) & 1
        win, loss, hidden_win, hidden_loss = COUNTS[arm ^ world]
        mass = weights[node]
        scale = 400 if node == 0 else (20 if node < 4 else 1)
        reward += mass * (win + hidden_win) * scale
        if node < 4:
            weights.extend(mass * x for x in (win, loss, hidden_win + hidden_loss))
    return 3 * HIGH - F(reward, 20**3)


def enumerate_blind():
    counts = Counter()
    for code in range(2**13):
        left, right = (blind_regret(code, w) for w in (0, 1))
        if left + right != 3 * GAP:
            raise AssertionError((code, left, right))
        counts[max(left, right)] += 1
    if min(counts) < 3 * GAP / 2:
        raise AssertionError("lower bound violated")
    return {
        "horizon": 3, "trees": sum(counts.values()),
        "minimum_worst_regret": str(min(counts)),
        "trees_at_bound": counts[3 * GAP / 2],
        "regret_sum_in_every_tree": str(3 * GAP),
    }


@dataclass(frozen=True)
class Trial:
    horizon: int
    budget: int
    fee: F | int

    def __post_init__(self):
        if (type(self.horizon) is not int or self.horizon < 1
                or type(self.budget) is not int or self.budget < 0
                or type(self.fee) not in (int, F) or self.fee < 0):
            raise ValueError("invalid horizon, budget or fee")


def plan(trial: Trial):
    """Net expected points under a uniform prior, assuming truthful audits.

    A key is (rounds including this one, audits left, signed vote balance).
    A vote for arm zero adds one, a vote for arm one subtracts one.
    """
    buy = set()

    @cache
    def value(rounds, left, balance):
        if rounds == 0:
            return F(0)
        odds = F(4)**balance
        p_zero = odds / (1 + odds)
        immediate = LOW + GAP * max(p_zero, 1 - p_zero)
        skip = value(rounds - 1, left, balance)
        if rounds == 1 or left == 0:
            return immediate + skip
        vote_zero = p_zero * ACCURACY + (1 - p_zero) * (1 - ACCURACY)
        audit = (vote_zero * value(rounds - 1, left - 1, balance + 1)
                 + (1 - vote_zero) * value(rounds - 1, left - 1, balance - 1)
                 - trial.fee)
        if audit > skip:
            buy.add((rounds, left, balance))
            return immediate + (1 - MISSING) * skip + MISSING * audit
        return immediate + skip

    result = value(trial.horizon, trial.budget, 0)
    states = value.cache_info().currsize
    value.cache_clear()
    return result, frozenset(buy), states


def _buy(policy, state, trial, planned):
    rounds, left, balance = state
    if rounds <= 1 or not left:
        return False
    if policy == "adaptive":
        return state in planned
    if policy == "first":
        return left == trial.budget
    if policy == "one_break_even":
        return left == trial.budget and (rounds - 1) * F(9, 100) > trial.fee
    if policy == "quota":
        return True
    if policy == "two_votes":
        return abs(balance) < 2
    raise ValueError("unknown policy")


def evaluate(trial, world, flip, policy, planned=None):
    """Exact forward distribution. The world is available only to the evaluator."""
    if (type(world) is not int or world not in (0, 1)
            or type(flip) not in (int, F) or not 0 <= flip <= 1 or policy not in POLICIES):
        raise ValueError("invalid world, audit reliability or policy")
    if policy == "adaptive" and planned is None:
        raise ValueError("missing precomputed strategy")
    if policy == "alternate":
        wrong = (trial.horizon + world) // 2  # arm zero first
        return GAP * wrong, F(0)
    reliability = ACCURACY * (1 - flip) + (1 - ACCURACY) * flip
    vote_zero = reliability if world == 0 else 1 - reliability
    masses = {(trial.budget, 0): F(1)}
    regret = audits = F(0)
    for rounds in range(trial.horizon, 0, -1):
        future = Counter()
        for (left, balance), mass in masses.items():
            wrong = F(1, 2) if balance == 0 else int((balance < 0) != world)
            regret += mass * GAP * wrong
            if _buy(policy, (rounds, left, balance), trial, planned):
                paying = mass * MISSING
                audits += paying
                future[left, balance] += mass - paying
                future[left - 1, balance + 1] += paying * vote_zero
                future[left - 1, balance - 1] += paying * (1 - vote_zero)
            else:
                future[left, balance] += mass
        masses = future
    if sum(masses.values()) != 1 or audits > trial.budget:
        raise AssertionError("probability mass or audit budget violated")
    return regret + trial.fee * audits, audits


def benchmark():
    rows = []
    stats = {str(f): dict(wins=0, ties=0, losses=0, worse_than_alternate=0)
             for f in FLIPS}
    extended = {str(f): dict(wins=0, ties=0, losses=0) for f in FLIPS}
    sensitivity = {str(price): dict(wins=0, ties=0, losses=0) for price in STATE_PRICES}
    for horizon, budget, fee in product(HORIZONS, BUDGETS, FEES):
        trial = Trial(horizon, budget, fee)
        value, planned, states = plan(trial)
        for flip in FLIPS:
            losses = {}
            used = {}
            for policy in POLICIES:
                outcomes = [evaluate(trial, w, flip, policy, planned) for w in (0, 1)]
                if outcomes[0] != outcomes[1]:
                    raise AssertionError((trial, flip, policy, "broken symmetry"))
                losses[policy], used[policy] = outcomes[0]
            best = min(losses[k] for k in SIMPLE)
            extra = best - losses["adaptive"]
            if flip == 0 and (extra < 0 or HIGH * horizon - value != losses["adaptive"]):
                raise AssertionError((trial, "nominal Bellman mismatch"))
            counts = stats[str(flip)]
            counts["wins" if extra > 0 else "losses" if extra < 0 else "ties"] += 1
            counts["worse_than_alternate"] += losses["adaptive"] > losses["alternate"]
            margin = min(best, losses["one_break_even"]) - losses["adaptive"]
            extended[str(flip)]["wins" if margin > 0 else "losses" if margin < 0 else "ties"] += 1
            if flip == 0:
                if margin < 0 or (budget == 1 and losses["one_break_even"] != losses["adaptive"]):
                    raise AssertionError((trial, "break-even test failed"))
                for price in STATE_PRICES:
                    net = margin - states * price
                    sensitivity[str(price)]["wins" if net > 0 else "losses" if net < 0 else "ties"] += 1
            rows.append([horizon, budget, str(fee), str(flip), states,
                         *[str(losses[k]) for k in POLICIES],
                         str(used["adaptive"]), str(extra), str(margin)])
    return {
        "blind": enumerate_blind(),
        "adaptive_vs_best_simple_by_flip": stats,
        "post_hoc_vs_extended_controls_by_flip": extended,
        "post_hoc_nominal_vs_extended_by_extra_state_price": sensitivity,
        "columns": ["horizon", "budget", "fee", "flip", "dp_states",
                    *["regret_" + k for k in POLICIES], "expected_adaptive_audits",
                    "advantage_before_planning_cost", "advantage_with_extended_controls"],
        "rows": rows,
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "reports" / "identifiability.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(benchmark(), separators=(",", ":")) + "\n", encoding="utf-8")
