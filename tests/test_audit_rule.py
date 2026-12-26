"""Controles independentes, limites de decisão e contraexemplos da regra."""
from fractions import Fraction as F
from itertools import product
import unittest

from slime.audit_rule import AuditRule, EXTRA_FEES, _next_vote, benchmark
from slime.identifiability import Trial, evaluate, plan
from tests.test_identifiability import latent_tree


class RuleTests(unittest.TestCase):
    def test_closed_form_against_first_missing_time(self):
        # Integra diretamente todos os possíveis instantes da próxima ausência.
        for rounds, fee in product(range(1, 40), (*EXTRA_FEES, F(9, 50), F(1, 3), 5)):
            expected = sum(F(1, 2**j) * max((rounds-1-j) * F(9, 100) - fee, 0)
                           for j in range(1, rounds-1))
            self.assertEqual(_next_vote(rounds, fee), expected)

    def test_exact_ties_quota_and_last_round(self):
        self.assertFalse(AuditRule(F(9, 100)).buy(2, 1, 0))
        self.assertTrue(AuditRule(F(89, 1000)).buy(2, 1, 0))
        self.assertFalse(AuditRule(0).buy(1, 8, 0))
        self.assertFalse(AuditRule(0).buy(20, 0, 0))
        for sign in (-1, 1):
            self.assertFalse(AuditRule(0).buy(20, 1, sign))
            self.assertFalse(AuditRule(0).buy(20, 8, 2*sign))
            # À distância de um voto com r=3, (8/25)(0,09-c)/2 = c.
            self.assertFalse(AuditRule(F(9, 725)).buy(3, 2, sign))
            self.assertTrue(AuditRule(F(1, 100)).buy(3, 2, sign))

    def test_invalid_input(self):
        for fee in (True, 0.01, -1, F(-1, 4)):
            with self.assertRaises(ValueError):
                AuditRule(fee)
        for state in ((0, 0, 0), (1, -1, 0), (1, True, 0), (3, 2, 1.0)):
            with self.assertRaises(ValueError):
                AuditRule(0).buy(*state)

    def test_small_fee_and_latent_outcomes(self):
        trial = Trial(4, 4, F(1, 100))
        rule = AuditRule(trial.fee)
        _, planned, _ = plan(trial)
        for world, flip in product((0, 1), (0, F(1, 4), 1)):
            result = evaluate(trial, world, flip, "adaptive", rule)
            self.assertEqual(result, latent_tree(trial, world, flip, rule))
            self.assertEqual(result, evaluate(trial, world, flip, "adaptive", planned))
            if flip == 0:
                self.assertEqual(result, (F(521, 1250), F(233, 200)))

    def test_three_more_votes_can_reverse_a_lead_of_two(self):
        for fee, gap in ((0, F(9, 62500)), (F(1, 1000), F(237, 5000000))):
            trial = Trial(6, 5, fee)
            _, planned, _ = plan(trial)
            rule = AuditRule(fee)
            self.assertIn((4, 3, 2), planned)
            self.assertNotIn((4, 3, 2), rule)
            for world in (0, 1):
                loss, used = evaluate(trial, world, 0, "adaptive", rule)
                best, required = evaluate(trial, world, 0, "adaptive", planned)
                self.assertEqual(loss - best, gap)
                self.assertLess(used, required)

    def test_original_and_new_grids(self):
        report = benchmark()
        for name, trials in (("original", 60), ("extra_k_le_4", 245)):
            grid = report[name]
            self.assertEqual(grid["trials_with_identical_decisions"], trials)
            self.assertEqual(grid["cells"], 4*trials)
            self.assertEqual(grid["divergent_trials"], [])
            for row in grid["by_flip"].values():
                self.assertEqual(row["same_regret_and_audits"], trials)
        large = report["extra_k_gt_4"]
        self.assertEqual(large["trials"], 147)
        self.assertEqual(len(large["divergent_trials"]), 30)
        self.assertEqual(large["by_flip"]["0"]["rule_losses"], 30)
        self.assertEqual(large["by_flip"]["1"]["rule_wins"], 30)
        self.assertEqual(large["by_flip"]["1/2"]["ties"], 126)
        self.assertEqual(large["by_flip"]["1/2"]["same_regret_and_audits"], 117)
