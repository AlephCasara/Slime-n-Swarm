"""Contrato de observação e controles analíticos para Thompson sampling."""

import random
from itertools import permutations
import unittest
from unittest.mock import patch

from slime.thompson import Thompson


class ThompsonTests(unittest.TestCase):
    def test_dimensions_and_seed(self):
        for arms, seed in ((0, 0), (True, 0), (2.0, 1), (1, None), (2, False)):
            with self.assertRaises(ValueError):
                Thompson(arms, seed)

    def test_credit_by_origin_including_delivery_when_blocked(self):
        learner = Thompson(2, 1)
        learner.choose([], (0, 1), (True, False))
        learner.choose([], (0, 1), (False, True))
        self.assertIsNone(learner.choose([(1, 0)], (0, 1), (False, False)))
        self.assertEqual(learner.alpha, [1, 1])
        self.assertEqual(learner.beta, [1, 2])
        learner.choose([(0, 1)], (0, 1), (False, True))
        self.assertEqual(learner.alpha, [2, 1])
        self.assertEqual(learner.choices, [0, 1, None, 1])
        self.assertEqual(learner.signals, [1, 0, None, None])

    def test_bad_batch_and_permissions_are_atomic_including_rng(self):
        learner = Thompson(2, 137)
        order, both = (0, 1), (True, True)
        learner.choose([], order, both)
        learner.choose([], order, both)
        learner.choose([(0, 1)], order, (False, False))

        def state():
            return (learner.choices.copy(), learner.signals.copy(), learner.alpha.copy(),
                    learner.beta.copy(), learner._rng.getstate())

        initial = state()
        for invalid in ((1, 0), (0, 1), (0, 0), (2, 1), (3, 0), (-1, 1), (1, True),
                        (False, 0), (1, 2), (1, 0.0), (1, None), (1,)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                learner.choose([(1, 1), invalid], order, both)
            self.assertEqual(state(), initial)
        for seq, flags in (((0, 0), both), ((0, True), both), (order, (True, 0)),
                           (order, (True,)), (order, [True, False])):
            with self.assertRaises(ValueError):
                learner.choose([(1, 1)], seq, flags)
            self.assertEqual(state(), initial)
        learner.choose([(1, 1)], order, both)
        self.assertEqual(sum(learner.alpha), 4)

    def test_permitted_only_and_tie_order(self):
        learner = Thompson(3, 5)
        with patch.object(learner._rng, "betavariate", return_value=0.0) as draw:
            self.assertIsNone(learner.choose([], (0, 1, 2), (False, False, False)))
            draw.assert_not_called()
            self.assertEqual(learner.choose([], (0, 2, 1), (False, True, True)), 2)
            self.assertEqual(draw.call_count, 2)

    def test_censored_arms_remain_symmetric_without_imputation(self):
        learner = Thompson(2, 633)
        global_state = random.getstate()
        for _ in range(5000):
            learner.choose([], (0, 1), (True, True))
        self.assertEqual(random.getstate(), global_state)
        self.assertEqual(learner.alpha, [1, 1])
        self.assertEqual(learner.beta, [1, 1])
        self.assertAlmostEqual(learner.choices.count(0) / 5000, 0.5, delta=0.035)

    def test_known_two_arm_posterior_probability(self):
        learner = Thompson(2, 42)
        learner.choose([], (0, 1), (True, False))
        learner.choose([], (0, 1), (False, True))
        learner.choose([(1, 0), (0, 1)], (0, 1), (False, False))
        # P(Beta(2,1) > Beta(1,2)) = integral de 2x(2x-x²) de 0 a 1.
        for _ in range(6000):
            learner.choose([], (0, 1), (True, True))
        self.assertAlmostEqual(learner.choices[3:].count(0) / 6000, 5/6, delta=0.025)

    def test_reproducible_delayed_trace(self):
        learner = Thompson(3, 731)
        for t in range(1024):
            i = t - 3
            batch = []
            if i >= 0 and i % 7 and learner.choices[i] is not None:
                batch = [(i, int(i % 5 in (0, 1)))]
            mask = tuple(bool(t % 13 and (j+t) % 4) for j in range(3))
            pick = learner.choose(batch, (1, 0, 2), mask)
            self.assertEqual(pick is None, not any(mask))
            if pick is not None:
                self.assertTrue(mask[pick])
        self.assertEqual(learner.choices[:16],
                         [None, 2, 0, 0, 1, 2, 1, 2, 2, 2, 1, 2, 1, None, 1, 2])
        self.assertEqual(learner.alpha, [159, 133, 35])
        self.assertEqual(learner.beta, [222, 197, 68])

    def test_all_relabellings_with_delay_censoring_and_veto(self):
        for rename in permutations(range(4)):
            original, relabelled = Thompson(4, 539), Thompson(4, 539)
            rng = random.Random(381)
            calendar = [[] for _ in range(320)]
            for t, batch in enumerate(calendar):
                order = tuple(rng.sample(range(4), 4))
                mask = tuple(bool(t % 17) and rng.random() > 0.25 for _ in order)
                pick = original.choose(batch, order, mask)
                other = relabelled.choose(batch[::-1], tuple(rename[i] for i in order),
                                          tuple(mask[rename.index(i)] for i in range(4)))
                self.assertEqual(other, None if pick is None else rename[pick], (rename, t))
                self.assertEqual(original.alpha, [relabelled.alpha[i] for i in rename])
                self.assertEqual(original.beta, [relabelled.beta[i] for i in rename])
                due = t + rng.choice((1, 2, 17, 45))
                if pick is not None and t % 7 and due < len(calendar):
                    calendar[due].append((t, int(pick == (t // 40) % 4)))
