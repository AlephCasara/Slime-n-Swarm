"""Equivalência observável do histórico circular no domínio declarado."""
from copy import deepcopy
from random import Random
import unittest

from slime.controller import Controller, DIAGNOSTICS, POLICIES
from slime.retention import BoundedController, ExpiredFeedback


class RetentionTests(unittest.TestCase):
    def test_positive_limits_and_supported_policies(self):
        for value in (0, -1, True, 1.0, None):
            with self.assertRaises(ValueError):
                BoundedController(2, max_delay=value)
            with self.assertRaises(ValueError):
                BoundedController(2, max_delay=8, max_changes=value)
        with self.assertRaises(ValueError):
            BoundedController(2, "thompson", max_delay=1)

    def test_elapsed_delivery_and_recycled_slot_are_rejected_atomically(self):
        learner = BoundedController(1, max_delay=3)
        for t in range(90):
            learner.choose([(0, 1)] if t == 3 else [], (0,), (True,))

        def state():
            return deepcopy((vars(learner.choices), vars(learner.signals),
                             learner.start, learner.attempts, learner.seen, learner.wins,
                             learner.inspections, learner.change_count, learner.changes,
                             learner.recovery_until, learner.recovery_steps))

        before = state()
        # Origem 0 já entregue. 8 e 89 usam a mesma posição. 86 ainda está no anel.
        for expired in (0, 8, 86):
            with self.assertRaises(ExpiredFeedback):
                learner.choose([(89, 1), (expired, 0)], (0,), (True,))
            self.assertEqual(state(), before)
        with self.assertRaises(IndexError):
            _ = learner.signals[8]
        learner.choose([(87, 0), (89, 1)], (0,), (True,))
        self.assertEqual((learner.seen, learner.wins), ([3], [2]))
        with self.assertRaises(ValueError):
            learner.choose([(89, 1)], (0,), (True,))

    def test_all_methods_with_delays_forbidden_steps_and_cuts(self):
        for method in POLICIES + DIAGNOSTICS:
            if method == "thompson":
                continue
            for bound in (1, 17, 81, 143):
                with self.subTest(method=method, delay=bound):
                    self.check_pair(method, bound)

    def check_pair(self, method, bound):
        rng = Random(507)
        ref = Controller(4, method)
        agent = BoundedController(4, method, max_delay=bound, max_changes=2)
        calendar = [[] for _ in range(640 + bound)]
        for t in range(640):
            mask = tuple(t % 13 != 0 and rng.random() > 0.2 for _ in range(4))
            order = tuple(rng.sample(range(4), 4))
            batch = calendar[t]
            rng.shuffle(batch)
            chosen = ref.choose(batch, order, mask)
            self.assertEqual(agent.choose(batch, order, mask), chosen, t)
            if chosen is not None and t % 19:
                delay = rng.choice((1, 1, 1, bound, rng.randint(1, bound)))
                calendar[t+delay].append((t, (t // 160) % 2))
            for field in ("start", "attempts", "seen", "wins", "inspections",
                          "recovery_until", "recovery_steps"):
                self.assertEqual(getattr(agent, field), getattr(ref, field), (field, t))
            self.assertEqual(agent.change_count, len(ref.changes))
            self.assertEqual(list(agent.changes), ref.changes[-2:])
        for ring, log in ((agent.choices, ref.choices), (agent.signals, ref.signals)):
            self.assertEqual(len(ring), len(log))
            self.assertEqual([ring[i] for i in range(ring.oldest, len(ring))], log[ring.oldest:])
            self.assertEqual(ring[-1], log[-1])

    def test_long_run_and_late_change_after_stable_period(self):
        ref = Controller(4)
        agent = BoundedController(4, max_delay=1, max_changes=3)
        for t in range(100_000):
            batch = [(t-1, ((t-1)//400) % 2)] if t else []
            chosen = ref.choose(batch, (0, 1, 2, 3), (True,)*4)
            self.assertEqual(agent.choose(batch, (0, 1, 2, 3), (True,)*4), chosen, t)
        self.assertGreater(agent.change_count, 100)
        self.assertEqual(agent.change_count, len(ref.changes))
        self.assertEqual(list(agent.changes), ref.changes[-3:])
        self.assertEqual(agent.wins, ref.wins)
        self.assertEqual(agent.seen, ref.seen)
        self.assertEqual(agent.attempts, ref.attempts)
        self.assertEqual(agent.recovery_steps, ref.recovery_steps)
        for ring in (agent.choices, agent.signals):
            self.assertEqual(len(ring._slots), 81)
            self.assertEqual(ring.oldest, 100_000 - 81)
