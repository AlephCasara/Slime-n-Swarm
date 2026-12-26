"""Oráculo não incremental do protocolo sequencial da segunda rodada."""
from math import inf, log, sqrt
from random import Random
import unittest

from slime.controller import Controller


METHODS = ("uniform", "greedy", "ucb", "base", "window", "periodic", "cut_only", "adaptive")


def observed(rows, time, arm):
    values = [x for a, due, x in rows if a == arm and due <= time]
    return sum(values), len(values)


def detect(history, orders):
    """Reconstrói todas as inspeções pelo instante de origem e de entrega."""
    start, checks, changes = 0, 0, []
    for t in range(56, len(history) + 1, 8):
        if t - start < 56:
            continue
        checks += 1
        for a in orders[t]:
            h, m = observed(history[start:t-40], t, a)
            k, n = observed(history[t-40:t], t, a)
            if n < 8 or m < 12:
                continue
            # Comparar |k/n - h/m| com 1/5 e 4/5 * sqrt(1/n + 1/m)
            # por produtos inteiros evita transformar igualdade em disparo.
            delta = abs(k*m - h*n)
            if 5*delta > n*m and 25*delta**2 > 16*n*m*(n+m):
                changes.append((t, a, (h, m), (k, n)))
                start = t - 40
                break
    return start, checks, changes


def replay(method, history, orders, mask):
    t = len(history)
    order = orders[t]
    start, checks, changes = 0, 0, []
    if method in ("cut_only", "adaptive"):
        start, checks, changes = detect(history, orders)
    elif method == "window":
        start = max(t - 80, 0)
    elif method == "periodic":
        start = t // 80 * 80

    # União de intervalos, inclusive se dois disparos se sobrepõem.
    recovery = set()
    if method == "adaptive":
        for at, *_ in changes:
            recovery.update(range(at, min(at + 32, t + 1)))

    active = history[start:]
    counts = []
    scores = {}
    for arm in range(len(order)):
        trials = sum(a == arm for a, _, _ in active)
        wins, seen = observed(active, t, arm)
        counts.append((trials, seen, wins))
        if not mask[arm]:
            continue
        if method == "uniform":
            scores[arm] = 0
        elif method in ("greedy", "ucb"):
            coeff = 2 if method == "ucb" else 0
            scores[arm] = wins/seen + sqrt(coeff*log(t+1)/seen) if seen else inf
        else:
            average = wins/seen if seen else 0.5
            coeff = 0.5 if t in recovery else 0.25
            scores[arm] = average + sqrt(coeff*log(1 + len(active))/trials) if trials else inf
    best = max((a for a in order if a in scores), key=scores.get, default=None)
    return best, start, checks, changes, len(recovery), counts


class ReplayControllerTests(unittest.TestCase):
    def test_exact_threshold_is_not_a_change(self):
        # À altura de 80, as taxas 32/40 e 24/40 diferem exatamente em 0,20.
        y = [1, 1, 1, 0, 0]*8 + [1, 1, 1, 1, 0]*8
        controller = Controller(1)
        controller.choose([], (0,), (True,))
        for t, outcome in enumerate(y):
            controller.choose([(t, outcome)], (0,), (True,))
        self.assertEqual(controller.changes, [])
        self.assertEqual((controller.start, controller.recovery_steps), (0, 0))

    def test_full_replay_and_relabelling(self):
        for method in METHODS:
            for seed in (190, 249):
                with self.subTest(method=method, seed=seed):
                    self.check_stream(method, seed)

    def check_stream(self, method, seed):
        rng = Random(seed)
        history, orders = [], []
        learner = Controller(4, method)
        relabelled = Controller(4, method)
        rename = (2, 0, 3, 1)
        for t in range(320):
            order = tuple(rng.sample(range(4), 4))
            orders.append(order)
            mask = tuple(t % 17 != 0 and rng.random() > 0.15 for _ in order)
            batch = [(i, x) for i, (_, due, x) in enumerate(history) if due == t]
            rng.shuffle(batch)
            expected, start, checks, changes, steps, counts = replay(method, history, orders, mask)
            actual = learner.choose(batch, order, mask)
            self.assertEqual(actual, expected, t)
            self.assertEqual((learner.start, learner.inspections, learner.recovery_steps),
                             (start, checks, steps), t)
            events = [(c.time, c.arm, c.older, c.recent) for c in learner.changes]
            self.assertEqual(events, changes, t)
            for a, (trials, seen, wins) in enumerate(counts):
                self.assertEqual((learner.attempts[a], learner.seen[a], learner.wins[a]),
                                 (trials + (a == expected), seen, wins), t)

            # Mesmo mundo com rótulos permutados e lotes na ordem inversa.
            other_mask = tuple(mask[rename.index(a)] for a in range(4))
            other = relabelled.choose(batch[::-1], tuple(rename[a] for a in order), other_mask)
            self.assertEqual(other, None if expected is None else rename[expected], t)
            self.assertEqual([(c.time, c.arm) for c in relabelled.changes],
                             [(at, rename[a]) for at, a, *_ in changes], t)

            # Alterna o melhor braço, inclui entregas mais tardias do que a janela.
            delay = rng.choice((1, 1, 2, 3, 5, 9, 41, 83))
            reward = int(expected == (t // 72) % 4)
            history.append((expected, t + delay if expected is not None else inf, reward))
        if method in ("adaptive", "cut_only"):
            self.assertGreaterEqual(len(learner.changes), 2)
