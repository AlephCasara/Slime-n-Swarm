from dataclasses import replace
from fractions import Fraction as F
import unittest

from slime.decision import Query, solve
from slime.filtering import (FAMILIES, POLICIES, PRIMARY, _crossing, benchmark,
                             run, screen, twins)


class ScreeningTests(unittest.TestCase):
    def test_additions_preserve_optimum_and_order(self):
        for family in FAMILIES:
            a, b = twins(71001, family)
            self.assertEqual(screen(b).model, a)
            self.assertEqual(screen(a).model, a)
            self.assertEqual(solve(a, "optimal").value, solve(b, "optimal").value)

    def test_clean_filter_still_costs(self):
        for family in FAMILIES:
            clean, noisy = twins(71003, family)
            base = run(clean, PRIMARY, "size")
            for p in (clean, noisy):
                result = run(p, PRIMARY)
                self.assertEqual(result.plan, base.plan)
                self.assertEqual(base.net-result.net, PRIMARY*(1+len(p.queries)))

    def test_use_supported_states_only(self):
        clean, noisy = twins(71004, "support")
        coins = [q for q in noisy.queries if q.name.startswith("coin")]
        self.assertTrue(all(max(q.p_yes) > min(q.p_yes) for q in coins))
        self.assertEqual(screen(noisy).model, clean)
        # A strictly positive mass, however small, must be included.
        eps = F(1, 10**8)
        full = replace(noisy, prior=(F(1, 2), F(1, 2)-eps, eps))
        self.assertEqual(screen(full).removed, ())

    def test_weak_positive_value_signal(self):
        p = twins(71004, "high_stakes")[0]
        payoff = p.acts[0].payoff[1]
        expected = (p.queries[0].p_yes[1]-F(1, 2))*payoff/2 - F(1, 4)
        self.assertGreater(expected, 0)
        self.assertEqual(run(p, PRIMARY).plan.value, expected)
        self.assertEqual(run(p, PRIMARY, "near_filter").plan.value, 0)
        self.assertEqual(screen(p, "near_filter").nonconstant_removed, ("weak",))

    def test_boundary_inclusive(self):
        p = twins(71004, "high_stakes")[0]
        for d, count in ((0, 1), (F(1, 20), 1), (F(51, 1000), 0)):
            q = replace(p.queries[0], p_yes=(0, d))
            screened = screen(replace(p, queries=(q,)), "near_filter")
            self.assertEqual(len(screened.removed), count)

    def test_do_not_promote_or_spend_on_ineligible(self):
        p = twins(71000, "resources")[0]
        blocked = Query("blocked_sensor", (0,)*4, 0, (0, 0), False)
        too_costly = Query("infeasible", (0,)*4, 0, (3, 0), True)
        p = replace(p, queries=(blocked, too_costly))
        self.assertEqual(screen(p).removed, ())
        for key in POLICIES:
            result = run(p, PRIMARY, key)
            self.assertEqual(result.plan, solve(p, "stop"))
            self.assertNotEqual(result.plan.first, "blocked")
        self.assertEqual(run(p, PRIMARY).selector_units, 4)

    def test_search_timeout_includes_filter(self):
        p = twins(71000, "code")[1]
        result = run(p, PRIMARY, max_states=1)
        self.assertTrue(result.exhausted)
        self.assertEqual(result.plan, solve(p, "stop"))
        self.assertEqual(result.net, -PRIMARY*(2+1+1+5))

    def test_nonconstant_redundant_queries_preserved(self):
        p = twins(71002, "redundant")[0]
        self.assertEqual(screen(p).removed, ())
        self.assertEqual(run(p, 0).plan.first, "cheap")

    def test_crossover_endpoints_and_sign(self):
        self.assertEqual(_crossing(F(-1), F(3))["r"], "1/4")
        self.assertEqual(_crossing(F(1), F(-1))["relation"], "below")
        self.assertEqual(_crossing(F(0), F(1))["r"], "0")
        self.assertEqual(_crossing(F(0), F(0))["relation"], "none")
        self.assertEqual(_crossing(F(1), F(1))["relation"], "all")

    def test_validation(self):
        p = twins(71005, "support")[0]
        with self.assertRaises(ValueError):
            screen(p, "unsafe")
        with self.assertRaises(ValueError):
            run(p, PRIMARY, "oracle")
        with self.assertRaises(ValueError):
            benchmark((1, 1))
        with self.assertRaises(ValueError):
            run(p, -1)

    def test_small_report(self):
        r = benchmark(range(71000, 71002))
        self.assertEqual(r["identical_optimum_pairs"], 12)
        self.assertEqual(r["filter_audit"]["exact_filter"]["removed"], 24)
        self.assertEqual(r["filter_audit"]["near_filter"]["strict_optimum_loss"], 4)
        self.assertEqual(r["passed"], all(r["criteria"].values()))
        for row in r["prices"].values():
            for stats in row["exact_minus_control"].values():
                self.assertEqual(stats["wins"]+stats["losses"]+stats["ties"], 2)
