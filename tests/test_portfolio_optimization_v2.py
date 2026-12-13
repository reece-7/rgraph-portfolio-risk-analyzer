
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from src.portfolio_optimization_v2 import (
    optimize_portfolio_v2,
)


def sample_data(
    n=180,
    benchmark=False,
):

    dates = pd.bdate_range(
        "2025-01-02",
        periods=n + 1,
    )

    t = np.arange(n)

    ra = (
        .0008
        + .012 * np.sin(2 * np.pi * t / 30)
        + .002 * np.cos(2 * np.pi * t / 13)
    )

    rb = (
        .0004
        + .007 * np.cos(2 * np.pi * t / 30)
        + .003 * np.sin(2 * np.pi * t / 11)
    )

    close = {
        "A": (
            100 * np.r_[
                1,
                np.cumprod(1 + ra),
            ]
        ),

        "B": (
            100 * np.r_[
                1,
                np.cumprod(1 + rb),
            ]
        ),
    }

    if benchmark:

        close["BENCH"] = (
            100 * np.r_[
                1,
                np.cumprod(
                    1
                    + .0003
                    + .006 * np.sin(t / 3)
                ),
            ]
        )

    prices = pd.DataFrame(
        close,
        index=dates,
    )

    return SimpleNamespace(
        base_prices=prices,

        base_returns=(
            prices
            .pct_change(fill_method=None)
            .iloc[1:]
        ),

        portfolio_symbols=("A", "B"),

        warnings=(),
    )


class OptimizationTests(unittest.TestCase):

    def setUp(self):
        self.data = sample_data()

    def optimize(self, **kwargs):

        params = {
            "frontier_points": 11,
        }

        params.update(kwargs)

        return optimize_portfolio_v2(
            self.data,
            **params,
        )

    # =====================================
    # PORTFOLIO VALIDATION
    # =====================================

    def test_three_portfolios_feasible(self):

        result = self.optimize()

        portfolios = [
            result.minimum_variance,
            result.maximum_sharpe,
            result.risk_parity,
        ]

        for portfolio in portfolios:

            self.assertAlmostEqual(
                portfolio.weights.sum(),
                1,
                places=6,
            )

            self.assertTrue(
                (
                    portfolio.weights
                    >= -1e-6
                ).all()
            )

            self.assertTrue(
                (
                    portfolio.weights
                    <= 1 + 1e-6
                ).all()
            )

            self.assertAlmostEqual(
                portfolio.risk_contributions.sum(),
                1,
                places=6,
            )

    # =====================================
    # MINIMUM VARIANCE
    # =====================================

    def test_minimum_variance_analytic_two_assets(self):

        result = self.optimize()

        raw = self.data.base_returns[
            ["A", "B"]
        ]

        v = raw.cov().to_numpy()

        expected = (
            (v[1, 1] - v[0, 1])
            / (
                v[0, 0]
                + v[1, 1]
                - 2 * v[0, 1]
            )
        )

        expected = np.clip(
            expected,
            0,
            1,
        )

        self.assertAlmostEqual(
            float(
                result.minimum_variance.weights["A"]
            ),
            expected,
            places=5,
        )

    # =====================================
    # EFFICIENT FRONTIER
    # =====================================

    def test_frontier_increasing_risk_and_return(self):

        result = self.optimize()

        table = (
            result.efficient_frontier
        )

        self.assertEqual(
            len(table),
            11,
        )

        self.assertTrue(
            (
                table["Annualized Return"]
                .diff()
                .dropna()
                >= -1e-6
            ).all()
        )

        self.assertTrue(
            (
                table["Annualized Volatility"]
                .diff()
                .dropna()
                >= -1e-6
            ).all()
        )

        self.assertTrue(
            np.allclose(
                table[
                    ["Weight A", "Weight B"]
                ].sum(axis=1),
                1,
            )
        )

    # =====================================
    # MAXIMUM SHARPE
    # =====================================

    def test_sharpe_beats_minvar(self):

        result = self.optimize()

        self.assertGreaterEqual(
            result.maximum_sharpe.sharpe_ratio + 1e-7,
            result.minimum_variance.sharpe_ratio,
        )

        self.assertGreaterEqual(
            result.maximum_sharpe.sharpe_ratio + 1e-7,
            result.efficient_frontier[
                "Sharpe Ratio"
            ].max(),
        )

    # =====================================
    # BOUNDS
    # =====================================

    def test_constraints_enforced_everywhere(self):

        result = self.optimize(
            weight_bounds={
                "A": (.3, .55),
                "B": (.45, .7),
            }
        )

        portfolios = [
            result.minimum_variance,
            result.maximum_sharpe,
            result.risk_parity,
        ]

        for portfolio in portfolios:

            self.assertLessEqual(
                float(
                    portfolio.weights["A"]
                ),
                .55 + 1e-6,
            )

            self.assertGreaterEqual(
                float(
                    portfolio.weights["A"]
                ),
                .3 - 1e-6,
            )

        self.assertTrue(
            result.efficient_frontier[
                "Weight A"
            ].between(
                .3 - 1e-6,
                .55 + 1e-6,
            ).all()
        )

    # =====================================
    # RISK PARITY
    # =====================================

    def test_risk_parity_contributions(self):

        result = self.optimize()

        self.assertLess(
            result.risk_parity_max_deviation,
            1e-3,
        )

    def test_risk_parity_warning_constrained(self):

        result = self.optimize(
            weight_bounds={
                "A": (.9, 1),
                "B": (0, .1),
            }
        )

        self.assertGreater(
            result.risk_parity_max_deviation,
            .02,
        )

        self.assertTrue(
            any(
                "approximate" in warning
                for warning in result.warnings
            )
        )

    # =====================================
    # BENCHMARK
    # =====================================

    def test_excludes_benchmark_from_optimizer(self):

        self.data = sample_data(
            benchmark=True
        )

        result = self.optimize()

        self.assertEqual(
            set(
                result.minimum_variance.weights.index
            ),
            {"A", "B"},
        )

        self.assertNotIn(
            "Weight BENCH",
            result.efficient_frontier,
        )

    # =====================================
    # BAD INPUTS
    # =====================================

    def test_infeasible_bounds_rejected(self):

        with self.assertRaisesRegex(
            ValueError,
            "Infeasible",
        ):
            self.optimize(
                weight_bounds={
                    "A": (0, .3),
                    "B": (0, .3),
                }
            )

    def test_missing_bounds_rejected(self):

        with self.assertRaisesRegex(
            ValueError,
            "exactly",
        ):
            self.optimize(
                weight_bounds={
                    "A": (0, 1),
                }
            )

    def test_invalid_bounds_rejected(self):

        with self.assertRaisesRegex(
            ValueError,
            "Bounds",
        ):
            self.optimize(
                weight_bounds={
                    "A": (-.1, 1),
                    "B": (0, 1),
                }
            )

    def test_stale_returns_rejected(self):

        self.data.base_returns.iloc[
            0, 0
        ] = .7

        with self.assertRaisesRegex(
            ValueError,
            "disagree",
        ):
            self.optimize()

    def test_short_history_rejected(self):

        self.data.base_prices = (
            self.data.base_prices.iloc[:30]
        )

        self.data.base_returns = (
            self.data.base_returns.iloc[:29]
        )

        with self.assertRaisesRegex(
            ValueError,
            "60",
        ):
            self.optimize()

    def test_invalid_riskfree(self):

        with self.assertRaisesRegex(
            ValueError,
            "Risk-free",
        ):
            self.optimize(
                annual_risk_free_rate=-1
            )

    def test_invalid_points(self):

        with self.assertRaisesRegex(
            ValueError,
            "frontier_points",
        ):
            self.optimize(
                frontier_points=0
            )

    def test_constant_asset_rejected(self):

        self.data.base_prices["A"] = 100.

        self.data.base_returns = (
            self.data.base_prices
            .pct_change(fill_method=None)
            .iloc[1:]
        )

        with self.assertRaisesRegex(
            ValueError,
            "positive historical variance",
        ):
            self.optimize()

    # =====================================
    # EQUAL RETURNS CASE
    # =====================================

    def test_equal_expected_returns_single_point(self):

        dates = pd.bdate_range(
            "2025-01-02",
            periods=121,
        )

        t = np.arange(120)

        ra = (
            .001
            + .007 * np.sin(
                t * 2 * np.pi / 20
            )
        )

        rb = (
            .001
            + .010 * np.cos(
                t * 2 * np.pi / 20
            )
        )

        prices = pd.DataFrame(
            {
                "A": (
                    100 * np.r_[
                        1,
                        np.cumprod(1 + ra),
                    ]
                ),

                "B": (
                    100 * np.r_[
                        1,
                        np.cumprod(1 + rb),
                    ]
                ),
            },
            index=dates,
        )

        self.data = SimpleNamespace(
            base_prices=prices,

            base_returns=(
                prices
                .pct_change(fill_method=None)
                .iloc[1:]
            ),

            portfolio_symbols=("A", "B"),
        )

        result = self.optimize()

        self.assertEqual(
            len(result.efficient_frontier),
            1,
        )

    # =====================================
    # OUTPUT
    # =====================================

    def test_output_has_warnings_and_frequency(self):

        result = self.optimize()

        self.assertGreater(
            result.periods_per_year,
            200,
        )

        self.assertTrue(
            any(
                "asynchronous" in warning
                for warning in result.warnings
            )
        )


if __name__ == "__main__":
    unittest.main()
