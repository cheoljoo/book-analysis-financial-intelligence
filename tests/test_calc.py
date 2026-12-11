"""책의 샘플 재무제표와 예제를 그대로 재현한다."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import calc  # noqa: E402


class SampleCompany(unittest.TestCase):
    def test_margins_and_returns(self):
        for a, b, expected in ((1933, 8689, 0.222), (652, 8689, 0.075), (248, 8689, 0.029), (248, 5193, 0.048), (248, 2457, 0.101)):
            self.assertAlmostEqual(calc.ratio(a, b), expected, delta=0.001)

    def test_days_and_cash_cycle(self):
        dso, dii, dpo = calc.days(1312, 8689), calc.days((1270 + 1514) / 2, 6756), calc.days(1022, 6756)
        self.assertAlmostEqual(dso, 54.4, delta=0.05)
        self.assertAlmostEqual(dii, 74.2, delta=0.05)
        self.assertAlmostEqual(dpo, 54.5, delta=0.05)
        self.assertAlmostEqual(calc.cash_cycle(54, 74, 55), 73)

    def test_return_on_total_capital(self):
        rotc = calc.nopat(652, 213 / (652 - 191)) / (2457 + 100 + 52 + 1037)
        self.assertAlmostEqual(rotc, 0.096, delta=0.001)

    def test_wacc_and_economic_profit(self):
        cost = calc.wacc(30, 70, 0.06, 0.25, 0.03, 1.25, 0.11)
        self.assertAlmostEqual(cost, 0.1045)
        self.assertAlmostEqual(calc.economic_profit(0.12, 0.095, 3646), 91.15, delta=0.01)

    def test_net_present_value(self):
        self.assertAlmostEqual(calc.npv(0.08, 3000, [1300] * 3), 350, delta=1)

    def test_beta_of_a_stock_that_moves_twice_the_market(self):
        market = [0.01, -0.02, 0.03]
        self.assertAlmostEqual(calc.beta([2 * m for m in market], market), 2)


if __name__ == "__main__":
    unittest.main()
