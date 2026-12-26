import unittest

from slime.controller import Controller
from slime.periods import benchmark, cases
from slime.sequential import world


class PeriodTests(unittest.TestCase):
    def test_same_potential_outcomes(self):
        variants = dict(cases(40))
        self.assertEqual(len(variants), 20)
        self.assertEqual(variants["zero_40"], world(40, "pulse"))
        self.assertEqual(variants["zero_160"], world(40, "switch"))
        for i, frame in enumerate(variants["zero_10"]):
            if (i//10) % 2 == (i//40) % 2:
                self.assertEqual(frame, variants["zero_40"][i])

    def test_configuration(self):
        for n, phase in ((0, 0), (40, 40), (1, -1), (0.5, 0)):
            with self.assertRaises(ValueError):
                world(240, "pulse", period=n, phase=phase)

    def test_diagnostic_clears_recent_events(self):
        for policy in ("cut_only", "fresh", "strict"):
            c = Controller(1, policy)
            for t in range(57):
                batch = [] if not t else [(t-1, int(t > 16))]
                c.choose(batch, (0,), (True,))
            self.assertEqual(c.start, 16 if policy == "cut_only" else 56)
            self.assertEqual(c.attempts[0], 57 - c.start)
            self.assertEqual(c.recovery_steps, 0)

    def test_aggregate_counts_blocks(self):
        d = benchmark([28, 32])
        for row in d["summary"].values():
            v = row["gain_vs_base"]
            self.assertEqual(v["wins"] + v["losses"] + v["ties"], 2)
        self.assertEqual(d["summary"]["base"]["worst_gain"], 0)
