
import math
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from src.portfolio_risk_v2 import (
    calculate_portfolio_risk_v2,
)


class HistoricalRiskV2Tests(unittest.TestCase):

    def make_data(
        self,
        a=(100, 110, 88),
        b=(100, 103, 92.7),
        benchmark="BENCH",
    ):

        dates = pd.to_datetime([
            "2026-01-05",
            "2026-01-06",
            "2026-01-07",
        ])

        prices = pd.DataFrame(
            {
                "A": a,
                "BENCH": b,
            },
            index=dates,
        )

        returns = prices.pct_change().iloc[1:]

        return SimpleNamespace(
            base_prices=prices,
            base_returns=returns,
            portfolio_symbols=("A",),
            benchmark_symbol=benchmark,
            warnings=(
                "Source data verified by pipeline",
            ),
        )

    def run_risk(
        self,
        data=None,
        **kwargs,
    ):

        return calculate_portfolio_risk_v2(
            data or self.make_data(),
            {"A": 1.0},
            initial_value=1000,
            **kwargs,
        )

    # ======================================
    # PERFORMANCE
    # ======================================

    def test_total_return_includes_first_period(self):

        result = self.run_risk()

        self.assertAlmostEqual(
            result.metrics.total_return,
            -0.12,
        )

        self.assertAlmostEqual(
            result.metrics.final_value,
            880,
        )

    def test_max_drawdown_includes_initial_value(self):

        result = self.run_risk(
            self.make_data(
                a=(100, 80, 88),
            )
        )

        self.assertAlmostEqual(
            result.metrics.max_drawdown,
            -0.20,
        )

        self.assertAlmostEqual(
            result.drawdowns.iloc[0],
            -0.20,
        )

    def test_cagr_uses_elapsed_time_and_initial(self):

        result = self.run_risk()

        years = 2 / 365.2425

        self.assertAlmostEqual(
            result.metrics.cagr,
            0.88 ** (1 / years) - 1,
        )

    # ======================================
    # MARKET RISK
    # ======================================

    def test_beta_uses_same_ddof(self):

        result = self.run_risk()

        a = result.portfolio_returns
        b = result.benchmark_returns

        self.assertAlmostEqual(
            result.metrics.beta,
            a.cov(b) / b.var(ddof=1),
        )

    def test_var_es_are_losses_per_observation(self):

        result = self.run_risk()

        self.assertAlmostEqual(
            result.metrics.historical_return_quantile,
            -0.185,
        )

        self.assertAlmostEqual(
            result.metrics.historical_var_loss,
            0.185,
        )

        self.assertAlmostEqual(
            result.metrics.historical_expected_shortfall_loss,
            0.20,
        )

    def test_zero_volatility_returns_nan_sharpe(self):

        result = self.run_risk(
            self.make_data(
                a=(100, 100, 100),
            )
        )

        self.assertTrue(
            math.isnan(
                result.metrics.sharpe_ratio
            )
        )

    def test_zero_benchmark_variance_returns_nan_beta(self):

        result = self.run_risk(
            self.make_data(
                b=(100, 100, 100),
            )
        )

        self.assertTrue(
            math.isnan(
                result.metrics.beta
            )
        )

    def test_without_benchmark(self):

        result = self.run_risk(
            self.make_data(
                benchmark=None
            )
        )

        self.assertIsNone(
            result.benchmark_returns
        )

        self.assertTrue(
            math.isnan(
                result.metrics.beta
            )
        )

    # ======================================
    # VALIDATION
    # ======================================

    def test_reject_weights_not_summing_one(self):

        with self.assertRaisesRegex(
            ValueError, "sum to"
        ):

            calculate_portfolio_risk_v2(
                self.make_data(),
                {"A": 0.5},
            )

    def test_reject_missing_holdings(self):

        with self.assertRaisesRegex(
            ValueError, "match"
        ):

            calculate_portfolio_risk_v2(
                self.make_data(),
                {"MISSING": 1.0},
            )

    def test_reject_stale_returns(self):

        data = self.make_data()

        data.base_returns.iloc[0, 0] = 999

        with self.assertRaisesRegex(
            ValueError, "disagree"
        ):

            self.run_risk(data)

    def test_reject_nan_prices(self):

        data = self.make_data()

        data.base_prices.iloc[1, 0] = np.nan

        with self.assertRaisesRegex(
            ValueError, "finite"
        ):

            self.run_risk(data)

    def test_reject_wrong_benchmark(self):

        with self.assertRaisesRegex(
            ValueError, "Benchmark"
        ):

            self.run_risk(
                self.make_data(
                    benchmark="MISSING",
                )
            )

    def test_reject_negative_weight(self):

        with self.assertRaisesRegex(
            ValueError, "long-only"
        ):

            calculate_portfolio_risk_v2(
                self.make_data(),
                {"A": -1.0},
            )

    # ======================================
    # PORTFOLIO BEHAVIOUR
    # ======================================

    def test_two_holdings_constant_weights(self):

        data = self.make_data()

        data.portfolio_symbols = (
            "A",
            "BENCH",
        )

        result = calculate_portfolio_risk_v2(
            data,
            {
                "A": 0.6,
                "BENCH": 0.4,
            },
            initial_value=1000,
        )

        expected = (
            data.base_returns["A"] * 0.6
            + data.base_returns["BENCH"] * 0.4
        )

        np.testing.assert_allclose(
            result.portfolio_returns.to_numpy(),
            expected.to_numpy(),
        )

    def test_tracking_error_zero_for_identical_benchmark(self):

        data = self.make_data()

        data.base_prices["BENCH"] = (
            data.base_prices["A"]
        )

        data.base_returns = (
            data.base_prices.pct_change().iloc[1:]
        )

        result = self.run_risk(data)

        self.assertAlmostEqual(
            result.metrics.beta,
            1.0,
        )

        self.assertAlmostEqual(
            result.metrics.tracking_error,
            0.0,
        )

        self.assertTrue(
            math.isnan(
                result.metrics.information_ratio
            )
        )

    def test_warnings_explicit(self):

        result = self.run_risk()

        self.assertTrue(
            any(
                "implicit rebalancing" in warning
                for warning in result.warnings
            )
        )

        self.assertTrue(
            any(
                "OBSERVATION interval" in warning
                for warning in result.warnings
            )
        )

    def test_information_ratio_definition(self):

        result = self.run_risk()

        self.assertTrue(
            np.isfinite(
                result.metrics.annualized_active_return
            )
        )

        self.assertAlmostEqual(
            result.metrics.information_ratio,
            (
                result.metrics.annualized_active_return
                / result.metrics.tracking_error
            ),
        )


if __name__ == "__main__":
    unittest.main()
