"""Testes de rejeição atômica, causalidade temporal, vetos e agregação."""
from copy import deepcopy
from dataclasses import replace
import unittest

from slime.controller import Controller, POLICIES
from slime.sequential import (BASELINES, Result, SCENARIOS, benchmark, block_losses,
                              contrast, simulate, world)


class ControlTests(unittest.TestCase):
    def test_reject_before_state_mutation(self):
        c = Controller(2)
        order, mask = (0, 1), (True, True)
        for _ in range(56):
            c.choose([], order, mask)
        before = deepcopy(vars(c))
        for batch, flags, seq in (([(0, 1), (0, 0)], mask, order),
                                  ([(1, 1), (56, 1)], mask, order),
                                  ([(0, 1)], (True, 1), order),
                                  ([(0, None)], mask, order),
                                  ([(1, True)], mask, order),
                                  ([(1, 0)], mask, (0, 0))):
            with self.assertRaises(ValueError):
                c.choose(batch, seq, flags)
            self.assertEqual(vars(c), before)
        self.assertIsNone(c.choose([(0, 1)], order, (False, False)))
        for source in (0, 56, 57):
            with self.assertRaises(ValueError):
                c.choose([(source, 1)], order, mask)
        self.assertEqual(c.inspections, 1)
        self.assertEqual(sum(c.seen), 1)

    def test_late_result_is_logged_but_does_not_revive_old_regime(self):
        agent = Controller(1)
        # Nenhum retorno de origem zero até passar pelo corte.
        for t in range(57):
            batch = [(t-1, int(t > 16))] if t >= 2 else []
            agent.choose(batch, (0,), (True,))
        self.assertEqual((agent.start, agent.recovery_until), (16, 88))
        snapshot = agent.seen[:]
        agent.choose([(0, 0)], (0,), (True,))
        self.assertEqual(agent.seen, snapshot)
        self.assertEqual(agent.signals[0], 0)

    def test_high_delay_is_not_imputed_as_a_failure(self):
        a = Controller(4)
        for _ in range(200):
            a.choose([], (0, 1, 2, 3), (True,)*4)
        self.assertEqual(a.attempts, [50]*4)
        self.assertEqual(a.seen, [0]*4)
        self.assertFalse(a.changes)

    def test_decline_invalid_configuration(self):
        for args in ((False,), (0,), (2, "unknown"), (2, "thompson")):
            with self.assertRaises(ValueError):
                Controller(*args)


class ExperimentTests(unittest.TestCase):
    def test_eligibility_across_all_methods(self):
        frames = world(14, "veto")
        for method in POLICIES:
            trace = []
            result = simulate(frames, method, 14, trace=trace)
            self.assertEqual(result.abstentions, 19)
            for step, frame in zip(trace, frames, strict=True):
                a = step["arm"]
                if a is None:
                    self.assertFalse(any(frame.allowed))
                    self.assertEqual(step["loss"], 0)
                else:
                    self.assertTrue(frame.allowed[a])

    def test_no_future_unplayed_or_private_information(self):
        frames = world(517, "slow_best")
        for method in POLICIES:
            original = []
            simulate(frames, method, 2, trace=original)
            modified = [replace(row, signals=tuple(x if i == step["arm"] else 1-x
                                                   for i, x in enumerate(row.signals)),
                                means=(0.5,)*4, rewards=(0,)*4)
                        for row, step in zip(frames[:142], original, strict=False)]
            replay = []
            simulate(modified, method, 2, trace=replay)
            self.assertEqual([s["arm"] for s in original[:142]], [s["arm"] for s in replay])
            self.assertTrue(all(s["loss"] == 0 for s in replay))

    def test_materialized_scenarios(self):
        base = world(821, "stable")
        for name in ("censor", "proxy", "veto", "slow_worst"):
            modified = world(821, name)
            self.assertEqual([(x.means, x.rewards, x.order) for x in base],
                             [(x.means, x.rewards, x.order) for x in modified])
        for t, row in enumerate(world(821, "blackout")):
            self.assertEqual(all(x is None for x in row.signals), 80 <= t < 160)
        self.assertEqual(sorted(world(821, "slow_best")[0].delays), [1, 3, 12, 45])
        self.assertEqual(world(821, "switch")[159].means, base[0].means)
        self.assertNotEqual(world(821, "switch")[160].means, base[0].means)

    def test_exact_null_and_cost(self):
        for method in POLICIES:
            result = simulate(world(888, "null"), method, 777)
            self.assertEqual(result.regret, 0)
            self.assertEqual(result.loss(0), 0)
            if method in BASELINES:
                self.assertEqual(result.loss(5), 0)
            else:
                self.assertGreater(result.loss(), 0)

    def test_aggregation_pairs_seeds_and_sign(self):
        block = {k: {"adaptive": Result(int(k=="pulse"), 0, 0, 0, 0, 0)} for k in SCENARIOS}
        self.assertEqual(block_losses([block], ["adaptive"])["adaptive"], [1/12])
        self.assertEqual(block_losses([block], ["adaptive"], shifted=True)["adaptive"], [4/21])
        self.assertEqual(contrast([2, 2], [1, 1])["band"], [1, 1])
        self.assertEqual(contrast([3, 3], [4, 5])["losses"], 2)
        with self.assertRaises(ValueError):
            benchmark([1], [1, 2])
        for alias in (-7, False, 3.5):
            with self.assertRaises(ValueError):
                benchmark([7], [alias, 8])

    def test_short_replay(self):
        small = benchmark([100], [101, 102])
        self.assertEqual(small, benchmark([100], [101, 102]))
        self.assertFalse(small["promote"])
        self.assertTrue(small["checks"]["eligibility"])
