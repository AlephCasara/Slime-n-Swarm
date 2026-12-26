from dataclasses import replace
from fractions import Fraction as F
import unittest

from slime.decision import Act, Problem, Query, SearchLimit, Work, solve
from slime import portfolio as pf
from slime import ranking as rank


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.p = pf.instance(63098, "noisy")
        self.reverse = replace(self.p, queries=self.p.queries[::-1])

    def test_previously_exhausted_search(self):
        legacy = pf.run(self.p, rank.PRICE, "myopic")
        updated = rank.run(self.p, rank.PRICE, "myopic")
        self.assertEqual((legacy.states, legacy.search_units, legacy.exhausted), (32, 156, True))
        self.assertEqual((updated.states, updated.search_units, updated.exhausted), (9, 50, False))
        self.assertEqual(legacy.plan.first, "accept")
        self.assertEqual(updated.plan.first, "q3")
        self.assertEqual(updated.plan.value, F(103257, 20000))
        self.assertEqual(updated.plan, pf.run(self.reverse, rank.PRICE, "myopic").plan)
        self.assertEqual(updated, rank.run(self.reverse, rank.PRICE, "myopic"))

    def test_one_step_ranking_does_not_use_future_value(self):
        # Neither bit alone changes the decision on parity.
        p = pf.instance(61000, "complement")
        self.assertGreater(solve(p).value, solve(p, "stop").value)
        self.assertEqual(solve(p, "rank_first"), solve(p, "stop"))

    def test_tied_probes_use_input_order(self):
        a = Query("a", (0, 1), 0, allowed=True)
        b = replace(a, name="b")
        p = Problem((F(1, 2),)*2, (Act("take", (-5, 5), allowed=True),), (a, b))
        for order in ((a, b), (b, a)):
            tree = solve(replace(p, queries=order), "rank_first")
            self.assertEqual(tree.first, order[0].name)
            self.assertEqual(tree.probes, 1)
        # Exact tie with an immediate decision should not force any probe.
        tree = solve(replace(p, queries=(replace(a, fee=F(5, 2)),)), "rank_first")
        self.assertEqual(tree.first, "STOP")

    def test_search_limit_and_reused_statistics(self):
        w = Work(states=100)
        with self.assertRaises(SearchLimit):
            solve(self.p, "rank_first", max_states=8, work=w)
        self.assertEqual(w.states, 108)
        plan = solve(self.p, "rank_first", max_states=9, work=w)
        self.assertEqual(w.states, 117)
        self.assertEqual(plan, solve(self.p, "myopic"))
        self.assertEqual(rank.run(self.p, 0, max_states=9).plan, solve(self.p, "stop"))
        self.assertEqual(rank.run(self.p, 0, max_states=10).plan, plan)

    def test_ineligible_probe_is_never_ranked(self):
        fake = Query("free", (0, 1), 0)
        p = replace(self.p, queries=(fake,) + self.p.queries)
        self.assertEqual(rank.run(p, rank.PRICE), rank.run(self.p, rank.PRICE))

    def test_api_matches_offline_substitution(self):
        for family in pf.FAMILIES:
            p = pf.instance(63098, family)
            full, bounded = rank._solve_pair(p)
            self.assertEqual(full["rank_first"].plan, full["myopic"].plan)
            rows = rank._policies(p, bounded)
            for key in pf.POLICIES:
                self.assertEqual(rows["rank_first"][key], rank.run(p, rank.PRICE, key))
                self.assertEqual(rows["myopic"][key], pf.run(p, rank.PRICE, key))

    def test_invalid_inputs(self):
        for price in (False, 0.01, -1):
            with self.assertRaises(ValueError):
                rank.run(self.p, price)
        for limit in (0, True, -1):
            with self.assertRaises(ValueError):
                rank.run(self.p, 0, max_states=limit)
        with self.assertRaises(ValueError):
            rank.run(self.p, 0, "oracle")

    def test_small_diagnostic(self):
        report = rank.benchmark((63097, 63098))
        for order in rank.ORDERINGS:
            effect = report[order]["effect_rank_first_minus_myopic"]
            self.assertEqual(effect["unbounded"]["changed_plan"], 0)
            self.assertEqual(report[order]["rank_first"]["same_size_adaptive_plan"], 12)
        self.assertGreater(report["original"]["myopic"]["capped"]["size"]["exhausted"], 0)
        self.assertEqual(report["original"]["rank_first"]["capped"]["size"]["exhausted"], 0)
