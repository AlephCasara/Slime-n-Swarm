from fractions import Fraction
from itertools import product
import unittest

from slime import filtering
from slime.decision import Act, Problem
from slime.portfolio import instance
from slime.router import Task, route

VALID = dict(goal_defined=True, evidence_valid=True)


class DispatchTests(unittest.TestCase):
    def test_policy_requires_defined_goal_and_valid_data(self):
        for task in (Task.SINGLE, Task.SEQUENTIAL):
            for goal, valid in ((False, False), (False, True), (True, False)):
                result = route(task, goal_defined=goal, evidence_valid=valid,
                               policy="adaptive", arms=2)
                self.assertIsNone(result.controller)
                self.assertIsNone(result.plan)
                self.assertEqual(result.method, "audit" if goal else "clarify")

    def test_preserve_direct_and_default(self):
        self.assertEqual(route(Task.DIRECT, goal_defined=True).method, "direct")
        p = Problem((1,), (Act("off", (100,)),))
        self.assertEqual(route(Task.SINGLE, model=p, **VALID).plan.first, "STOP")
        self.assertEqual(route(Task.SINGLE, model=p, price=0, **VALID).method, "size")
        self.assertEqual(route(Task.SEQUENTIAL, arms=4, **VALID).method, "base")

    def test_sequential_returns_stateful_policy(self):
        agent = route(Task.SEQUENTIAL, policy="adaptive", arms=2, **VALID).controller
        self.assertEqual(agent.choose([], (0, 1), (False, True)), 1)
        self.assertIsNone(agent.choose([(0, 1)], (0, 1), (False, False)))
        self.assertEqual(agent.wins, [0, 1])

    def test_explicit_resource_price(self):
        p = instance(63000, "decoy")
        r = route(Task.SINGLE, model=p, price=Fraction(1, 100), policy="exact_filter", **VALID)
        self.assertEqual(r.outcome.plan, r.plan)
        self.assertEqual(r.outcome.requested, "pruned")
        self.assertLess(r.outcome.net, r.plan.value)
        self.assertLessEqual(r.outcome.states, 32)
        limited = route(Task.SINGLE, model=p, policy="adaptive", price=0, max_states=1, **VALID)
        self.assertTrue(limited.outcome.exhausted)
        self.assertEqual(limited.outcome.states, 1)

    def test_default_selector_uses_deferred_expansion(self):
        r = route(Task.SINGLE, model=instance(63098, "noisy"), price=Fraction(1, 100), **VALID)
        self.assertEqual((r.method, r.outcome.requested), ("size", "rank_first"))
        self.assertFalse(r.outcome.exhausted)
        self.assertEqual((r.plan.first, r.outcome.states), ("q3", 9))

    def test_bad_or_ambiguous_parameters(self):
        for params in (dict(policy="size"), dict(policy="unknown", price=0),
                       dict(price=0.1), dict(max_states=0, price=0), dict(arms=2)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                route(Task.SINGLE, model=instance(63000, "decoy"), **VALID, **params)
        with self.assertRaises(ValueError):
            route(Task.SEQUENTIAL, price=0, arms=2, **VALID)

    def test_all_filtering_twins_with_corrected_controls(self):
        """Post hoc comparison on the primary grid, including work charges."""
        savings = {}
        gain = Fraction(0)
        for seed, family in product(filtering.TEST, filtering.FAMILIES):
            for contaminated, problem in enumerate(filtering.twins(seed, family)):
                outcomes = {}
                for key in filtering.POLICIES:
                    old = filtering.run(problem, filtering.PRIMARY, key)
                    new = route(Task.SINGLE, model=problem, price=filtering.PRIMARY,
                                policy=key, **VALID).outcome
                    self.assertEqual(new.plan, old.plan, (seed, family, contaminated, key))
                    self.assertEqual(new.selector_units, old.selector_units)
                    self.assertLessEqual(new.search_units, old.search_units)
                    if new.net > old.net:
                        savings.setdefault((contaminated, key), []).append(new.net - old.net)
                    outcomes[key] = new.net
                gain += outcomes["exact_filter"] - outcomes["size"]
        self.assertEqual({k: (len(v), sum(v)) for k, v in savings.items()},
                         {(1, k): (67, Fraction(299, 25)) for k in ("size", "adaptive")})
        self.assertEqual(round(gain / 1152, 5), Fraction(82444, 100000))
