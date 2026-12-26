from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from io import StringIO
import unittest
from unittest.mock import patch

from slime import round2


class RoundTwoTests(unittest.TestCase):
    def test_worst_example_reports_actual_memory_changes(self):
        with redirect_stdout(StringIO()) as out:
            round2.demo("pulse", 74014, trace=True)
        trace = out.getvalue()
        self.assertEqual(trace.count("retém a partir"), 7)
        self.assertIn("passo 280 · retém a partir de 240", trace)
        self.assertIn("111.220", trace)

    def test_finite_reports_engine_and_net(self):
        for routed, mode in ((False, "myopic"), (True, "rank_first")):
            with redirect_stdout(StringIO()) as out:
                round2.finite(63000, Fraction(1, 100), routed)
            rows = [line.split() for line in out.getvalue().splitlines()[3:]]
            self.assertEqual(rows[-1], ["exact_filter", "pruned", "87", "5.6300"])
            self.assertEqual(rows[-2][1], mode)

    def test_replay_rejects_duplicate_keys_and_nonfinite_numbers(self):
        for bad in ('{"a":1,"a":2}', '{"a":{"x":1,"x":2}}', '{"a":NaN}', '{"x":Infinity}'):
            with self.subTest(bad=bad), patch("pathlib.Path.read_text", return_value=bad), \
                    patch("slime.periods.benchmark", return_value={}), self.assertRaises(ValueError):
                round2.compare("periods")

    def test_replay_rejects_unlisted_or_changed_results(self):
        with self.assertRaises(ValueError):
            round2.compare("../x")
        with patch("slime.periods.benchmark", return_value={}), \
                self.assertRaisesRegex(ValueError, "divergente"):
            round2.compare("periods")

    def test_cli_rejects_negative_price_seed_or_invalid_parallelism(self):
        for args in (["finite", "--price", "-1/2"], ["demo", "--seed", "-1"],
                     ["verify", "--jobs", "0"]):
            with patch("sys.argv", ["slime.round2", *args]), redirect_stderr(StringIO()), \
                    self.assertRaises(SystemExit) as err:
                round2.main()
            self.assertEqual(err.exception.code, 2)
