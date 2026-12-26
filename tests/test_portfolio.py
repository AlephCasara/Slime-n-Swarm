from dataclasses import replace
from fractions import Fraction as F
import unittest

from slime.decision import Act, Problem, Query, solve
from slime.portfolio import (CONTROLS, FAMILIES, LIMIT, POLICIES, PRICES, _matrix,
                             benchmark, instance, run)


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.price = F(1, 100)
        self.problem = instance(61000, "complement")

    def test_no_permission_no_query_no_spending(self):
        p = replace(self.problem,
                    queries=tuple(replace(q, allowed=False) for q in self.problem.queries))
        for policy in POLICIES:
            result = run(p, self.price, policy)
            self.assertEqual(result.plan, solve(p, "stop"))
            self.assertEqual(result.states, 1)
        blocked = replace(p, acts=tuple(replace(a, allowed=False) for a in p.acts))
        outcome = run(blocked, self.price)
        self.assertEqual(outcome.plan.first, "STOP")
        self.assertEqual(outcome.net, -F(5, 100))

    def test_infeasible_options_cannot_manipulate_selector(self):
        p = replace(self.problem, budget=(1,),
                    acts=tuple(replace(a, resources=(0,)) for a in self.problem.acts),
                    queries=tuple(replace(q, resources=(0,)) for q in self.problem.queries))
        junk_q = Query("noise", (0,)*8, 0, (2,), True)
        junk_act = Act("bait", (10**8,)*8, (2,), True)
        padded = replace(p, acts=p.acts+(junk_act,), queries=p.queries+(junk_q,))
        for key in POLICIES:
            self.assertEqual(run(p, self.price, key), run(padded, self.price, key))

    def test_search_exhaustion_is_not_free(self):
        fallback = run(self.problem, self.price, "pruned", max_states=3)
        self.assertTrue(fallback.exhausted)
        self.assertEqual(fallback.plan, solve(self.problem, "stop"))
        self.assertEqual(fallback.states, 3)
        self.assertEqual(fallback.search_units, 8)  # 3 states + 3 terminals + 2 bounds
        self.assertEqual(fallback.net, fallback.plan.value - F(8, 100))
        for policy in POLICIES:
            tiny = run(self.problem, self.price, policy, max_states=1)
            self.assertEqual(tiny.states, 1)
            self.assertEqual(tiny.plan, fallback.plan)

    def test_route_changes_with_work_price(self):
        self.assertEqual(run(self.problem, self.price).requested, "pruned")
        self.assertEqual(run(self.problem, F(1, 5)).requested, "myopic")
        self.assertEqual(run(self.problem, 10).requested, "stop")

    def test_irrelevant_signal_breaks_small_instance_dispatch(self):
        # A fourth signal tips the size threshold while preserving the true optimum.
        coin = Query("coin", (F(1, 2),)*8, 1, allowed=True)
        p = replace(self.problem, queries=self.problem.queries + (coin,))
        self.assertEqual(solve(self.problem).value, solve(p).value)
        self.assertEqual(run(p, self.price).requested, "myopic")
        self.assertLess(run(p, self.price).plan.value, run(self.problem, self.price).plan.value)

    def test_expensive_or_unavailable_queries(self):
        action = Act("take", (-4, 4), allowed=True)
        query = Query("read", (0, 1), 2, allowed=True)
        p = Problem((F(1, 2),)*2, (action,), (query,))
        self.assertEqual(run(p, 0).requested, "stop")  # gain equals fee
        self.assertEqual(run(replace(p, queries=()), 0).requested, "stop")
        cheap = replace(p, queries=(replace(query, fee=1),))
        self.assertEqual(run(cheap, 0).plan.value, 1)
        self.assertEqual(run(cheap, F(1, 5)).requested, "stop")

    def test_count_threshold_at_27_states_plus_one_reserve(self):
        self.assertEqual(run(self.problem, 0, max_states=28).requested, "pruned")
        self.assertEqual(run(self.problem, 0, max_states=27).requested, "myopic")

    def test_decoy_analytic_optimum_and_exhausted_baseline(self):
        for seed in range(61000, 61003):
            p = instance(seed, "decoy")
            value = max(p.acts[0].payoff)
            expected = max(F(value, 2), value - 3*p.queries[0].fee)
            self.assertEqual(solve(p, "optimal").value, expected)
            self.assertTrue(run(p, 0, "pruned").exhausted)

    def test_invalid_price_and_budget(self):
        for bad in (-1, F(-1, 2), True, 0.01, float("inf")):
            with self.assertRaises(ValueError):
                run(self.problem, bad)
        for limit in (False, 0, -1, F(2)):
            with self.assertRaises(ValueError):
                run(self.problem, 1, max_states=limit)
        with self.assertRaises(ValueError):
            run(self.problem, 1, "oracle")
        for seeds in ((3,), (2, 2), (False, -1)):
            with self.assertRaises(ValueError):
                benchmark(seeds)

    def test_batch_matches_live_routes_and_bills(self):
        for family in FAMILIES:
            problem = instance(61002, family)
            matrix = _matrix(problem)
            for price in PRICES:
                for key in POLICIES:
                    live = run(problem, price, key)
                    self.assertEqual(matrix[price][key], live)
                    self.assertLessEqual(live.states, LIMIT)
                    self.assertGreaterEqual(live.search_units, 2 * live.states)
                    ceiling = max(matrix[price][k].net for k in CONTROLS)
                    self.assertLessEqual(live.net, ceiling)

    def test_independent_tree_evaluation(self):
        # Integrate the chosen tree conditional on a fixed state. No posterior
        # calculation and no use of the branch probabilities stored by solve.
        for family in FAMILIES:
            p = instance(61003, family)
            acts = {a.name: a for a in p.acts}
            queries = {q.name: q for q in p.queries}

            def walk(plan, state, resources, used):
                if plan.first == "STOP":
                    return 0
                option = (queries if plan.branches else acts)[plan.first]
                self.assertTrue(option.allowed)
                after = tuple(x-y for x, y in zip(resources, option.resources, strict=True))
                self.assertTrue(all(r >= 0 for r in after))
                if not plan.branches:
                    return option.payoff[state]
                self.assertNotIn(option.name, used)
                yes = option.p_yes[state]
                value = -option.fee
                weight = 0
                for reply, _, branch in plan.branches:
                    prob = yes if reply else 1-yes
                    weight += prob
                    if prob:
                        value += prob * walk(branch, state, after, used | {option.name})
                self.assertEqual(weight, 1)
                return value

            for key in POLICIES:
                tree = run(p, self.price, key).plan
                actual = sum(prob*walk(tree, s, p.budget, set()) for s, prob in enumerate(p.prior))
                self.assertEqual(tree.value, actual)

    def test_paired_replay(self):
        report = benchmark(range(61000, 61004))
        self.assertEqual(report, benchmark(range(61000, 61004)))
        self.assertEqual(report["passed"], all(report["criteria"].values()))
        for price in report["prices"].values():
            for scheme in ("balanced", "shifted"):
                for contrast in price[scheme]["adaptive_minus_control"].values():
                    self.assertEqual(sum(contrast[k] for k in ("wins", "ties", "losses")), 4)
                self.assertGreaterEqual(min(price[scheme]["regret"].values()), 0)
