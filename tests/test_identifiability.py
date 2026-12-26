"""Independent checks of the nonidentification and paid-audit examples."""
from fractions import Fraction as F
from itertools import product
import unittest

from slime.identifiability import (
    COUNTS, FLIPS, Trial, benchmark, blind_regret, enumerate_blind, evaluate, plan,
)


def latent_tree(trial, world, flip, planned):
    """Replay raw outcomes instead of using a reduced vote distribution."""
    def visit(remaining, left, votes):
        if not remaining:
            return F(0), F(0)
        best = [0, 1] if votes == 0 else [int(votes < 0)]
        points = used = F(0)
        for arm in best:
            latent = [(1, True), (0, True), (1, False), (0, False)]
            for (reward, visible), frequency in zip(latent, COUNTS[arm ^ world], strict=True):
                mass = F(frequency, 20 * len(best))
                audit = not visible and (remaining, left, votes) in planned
                if not audit:
                    future, audits = visit(remaining-1, left, votes)
                    points += mass * (reward + future)
                    used += mass * audits
                    continue
                if not left or remaining == 1:
                    raise AssertionError("infeasible audit")
                for label, chance in ((reward, 1-flip), (1-reward, flip)):
                    vote = arm if label else 1-arm
                    future, audits = visit(remaining-1, left-1, votes + (1 if vote == 0 else -1))
                    points += mass * chance * (reward - trial.fee + future)
                    used += mass * chance * (1 + audits)
        return points, used

    points, used = visit(trial.horizon, trial.budget, 0)
    return trial.horizon * F(13, 20) - points, used


class BlindTests(unittest.TestCase):
    def test_observations_are_equivalent_but_actions_reverse(self):
        for arm in (0, 1):
            scores = []
            for world in (0, 1):
                w, l, hw, hl = COUNTS[arm ^ world]
                self.assertEqual((w, l, hw + hl), (5, 5, 10))
                scores.append(w + hw)
            self.assertEqual(scores, [13, 7] if arm == 0 else [7, 13])

    def test_extrema_and_all_trees(self):
        self.assertEqual(blind_regret(0, 0), 0)
        self.assertEqual(blind_regret(0, 1), F(9, 10))
        self.assertEqual(blind_regret(8191, 1), 0)
        self.assertEqual(enumerate_blind(), dict(
            horizon=3, trees=8192, minimum_worst_regret="9/20",
            trees_at_bound=256, regret_sum_in_every_tree="9/10",
        ))

    def test_reject_impossible_tree(self):
        for code, world in ((-1, 1), (8192, 0), (1, 2), (True, 0)):
            with self.assertRaises(ValueError):
                blind_regret(code, world)


class AuditTests(unittest.TestCase):
    def test_exhaustive_latent_outcome_replay(self):
        for fee, world, flip in product((0, F(1, 10)), (0, 1), FLIPS):
            t = Trial(3, 2, fee)
            _, planned, _ = plan(t)
            self.assertEqual(evaluate(t, world, flip, "adaptive", planned),
                             latent_tree(t, world, flip, planned))

    def test_last_step_and_purchase_tie(self):
        for t in (Trial(1, 4, 0), Trial(2, 1, F(9, 100)), Trial(8, 0, 0)):
            value, planned, _ = plan(t)
            self.assertEqual(planned, frozenset())
            self.assertEqual(value, F(t.horizon, 2))

    def test_price_threshold_and_bad_audit(self):
        t = Trial(2, 1, F(8, 100))
        value, planned, _ = plan(t)
        self.assertEqual(value, F(201, 200))
        self.assertEqual(planned, frozenset({(2, 1, 0)}))
        for world in (0, 1):
            self.assertEqual(evaluate(t, world, 0, "adaptive", planned), (F(59, 200), F(1, 2)))
            self.assertEqual(evaluate(t, world, 1, "adaptive", planned), (F(77, 200), F(1, 2)))

    def test_quota_one_matches_closed_form(self):
        for horizon, fee in product((1, 3, 9, 32), (0, F(1, 10), 1, 4)):
            t = Trial(horizon, 1, fee)
            _, strategy, _ = plan(t)
            for flip in (0, 1):
                self.assertEqual(evaluate(t, 0, flip, "adaptive", strategy),
                                 evaluate(t, 0, flip, "one_break_even"))

    def test_uninformative_audit_always_costs_its_fee(self):
        t = Trial(14, 3, F(1, 5))
        _, strategy, _ = plan(t)
        regret, used = evaluate(t, 0, F(1, 2), "adaptive", strategy)
        self.assertEqual(regret, t.horizon * F(3, 20) + t.fee * used)
        self.assertGreater(used, 0)
        self.assertLessEqual(used, t.budget)

    def test_input_validation(self):
        for args in ((0, 1, 0), (2, -1, 0), (2, 1, -1), (2, 1, 0.5)):
            with self.assertRaises(ValueError):
                Trial(*args)
        for args in ((2, 0, "alternate"), (0, 2, "first"), (1, 1, "adaptive"), (0, 0, "test")):
            with self.assertRaises(ValueError):
                evaluate(Trial(2, 1, 1), *args)

    def test_grid_invariants(self):
        report = benchmark()
        self.assertEqual(len(report["rows"]), 240)
        self.assertEqual(len(set(tuple(row[:4]) for row in report["rows"])), 240)
        self.assertEqual(report["adaptive_vs_best_simple_by_flip"]["0"]["wins"], 15)
        extended = report["post_hoc_vs_extended_controls_by_flip"]
        self.assertEqual(extended["0"], {"wins": 2, "ties": 58, "losses": 0})
        self.assertEqual(extended["1"]["losses"], 24)
        for row in report["rows"]:
            self.assertEqual(len(row), len(report["columns"]))
            self.assertTrue(0 <= F(row[-3]) <= row[1])
            self.assertLessEqual(F(row[-1]), F(row[-2]))
