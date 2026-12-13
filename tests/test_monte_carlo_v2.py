
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from src.monte_carlo_v2 import (
    run_monte_carlo_v2,
    summarize_terminal_risk,
)


class MonteCarloV2Tests(unittest.TestCase):

    def setUp(self):

        self.dates = pd.bdate_range(
            "2025-01-02",
            periods=141,
        )

        steps = np.arange(140)

        self.ra = (
            .0008 + .006 * np.sin(steps / 4)
        )

        self.rb = (
            .0004 + .004 * np.cos(steps / 6)
        )

        a = (
            100
            * np.r_[
                1.0,
                np.cumprod(1 + self.ra),
            ]
        )

        b = (
            100
            * np.r_[
                1.0,
                np.cumprod(1 + self.rb),
            ]
        )

        prices = pd.DataFrame(
            {
                "A": a,
                "B": b,
            },
            index=self.dates,
        )

        self.data = SimpleNamespace(
            base_prices=prices,
            base_returns=(
                prices.pct_change().iloc[1:]
            ),
            portfolio_symbols=("A", "B"),
            benchmark_symbol=None,
            warnings=(),
        )

        self.weights = {
            "A": .65,
            "B": .35,
        }

    def run_mc(self, **kwargs):

        params = dict(
            n_simulations=120,
            horizon_observations=12,
            block_size=4,
            preview_paths=6,
            random_seed=18,
        )

        params.update(kwargs)

        return run_monte_carlo_v2(
            self.data,
            self.weights,
            **params,
        )

    # ======================================
    # SIMULATION OUTPUT
    # ======================================

    def test_shapes_and_initial_capital(self):

        result = self.run_mc()

        for model in (
            result.gaussian_log_returns,
            result.block_bootstrap,
        ):

            self.assertEqual(
                model.terminal_values.shape,
                (120,),
            )

            self.assertEqual(
                model.preview_paths.shape,
                (6, 13),
            )

            np.testing.assert_allclose(
                model.preview_paths[:, 0],
                10_000,
            )

            self.assertTrue(
                (model.terminal_values > 0).all()
            )

    # ======================================
    # REPRODUCIBILITY
    # ======================================

    def test_reproducibility(self):

        first = self.run_mc()
        second = self.run_mc()

        np.testing.assert_array_equal(
            first.gaussian_log_returns.terminal_values,
            second.gaussian_log_returns.terminal_values,
        )

        np.testing.assert_array_equal(
            first.block_bootstrap.terminal_values,
            second.block_bootstrap.terminal_values,
        )

    def test_different_seed(self):

        first = self.run_mc()

        second = self.run_mc(
            random_seed=100
        )

        self.assertFalse(
            np.array_equal(
                first.gaussian_log_returns.terminal_values,
                second.gaussian_log_returns.terminal_values,
            )
        )

    def test_weight_order_is_irrelevant(self):

        normal = self.run_mc()

        reversed_weights = {
            "B": .35,
            "A": .65,
        }

        check = run_monte_carlo_v2(
            self.data,
            reversed_weights,
            n_simulations=120,
            horizon_observations=12,
            block_size=4,
            preview_paths=6,
            random_seed=18,
        )

        np.testing.assert_array_equal(
            normal.block_bootstrap.terminal_values,
            check.block_bootstrap.terminal_values,
        )

    # ======================================
    # NUMERICAL CORRECTNESS
    # ======================================

    def test_deterministic_constant_return(self):

        prices = pd.DataFrame(
            {
                "A": (
                    100
                    * 1.01 ** np.arange(141)
                )
            },
            index=self.dates,
        )

        data = SimpleNamespace(
            base_prices=prices,
            base_returns=(
                prices.pct_change().iloc[1:]
            ),
            portfolio_symbols=("A",),
            warnings=(),
        )

        result = run_monte_carlo_v2(
            data,
            {"A": 1.0},
            n_simulations=100,
            horizon_observations=5,
            block_size=3,
            preview_paths=2,
        )

        expected = (
            10_000 * 1.01 ** 5
        )

        for model in (
            result.gaussian_log_returns,
            result.block_bootstrap,
        ):

            np.testing.assert_allclose(
                model.terminal_values,
                expected,
                rtol=1e-12,
            )

    def test_tail_metrics(self):

        metrics = summarize_terminal_risk(
            [80, 90, 110, 120],
            100,
            .75,
        )

        self.assertAlmostEqual(
            metrics.var_loss,
            .125,
        )

        self.assertAlmostEqual(
            metrics.expected_shortfall_loss,
            .2,
        )

        self.assertAlmostEqual(
            metrics.probability_of_loss,
            .5,
        )

    def test_no_loss_zero_var_and_es(self):

        risk = summarize_terminal_risk(
            [101, 102, 103, 104],
            100,
            .95,
        )

        self.assertEqual(
            risk.var_loss,
            0,
        )

        self.assertEqual(
            risk.expected_shortfall_loss,
            0,
        )

    # ======================================
    # BLOCK BOOTSTRAP
    # ======================================

    def test_bootstrap_samples_joint_historical_returns(
        self
    ):

        self.data.base_prices["B"] = (
            self.data.base_prices["A"]
        )

        self.data.base_returns = (
            self.data.base_prices
            .pct_change()
            .iloc[1:]
        )

        result = self.run_mc()

        path = (
            result.block_bootstrap
            .preview_paths[0]
        )

        steps = (
            path[1:] / path[:-1] - 1
        )

        for value in steps:

            self.assertTrue(
                np.min(
                    np.abs(self.ra - value)
                ) < 1e-10
            )

    # ======================================
    # INVALID INPUTS
    # ======================================

    def test_bad_weights(self):

        with self.assertRaisesRegex(
            ValueError,
            "sum to one",
        ):

            run_monte_carlo_v2(
                self.data,
                {
                    "A": .4,
                    "B": .4,
                },
            )

    def test_negative_weights(self):

        with self.assertRaisesRegex(
            ValueError,
            "long-only",
        ):

            run_monte_carlo_v2(
                self.data,
                {
                    "A": -1,
                    "B": 2,
                },
            )

    def test_stale_returns(self):

        self.data.base_returns.iloc[
            0, 0
        ] = 55

        with self.assertRaisesRegex(
            ValueError,
            "disagree",
        ):
            self.run_mc()

    def test_missing_prices(self):

        self.data.base_prices.iloc[
            5, 0
        ] = np.nan

        with self.assertRaisesRegex(
            ValueError,
            "finite",
        ):
            self.run_mc()

    def test_short_history(self):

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
            self.run_mc()

    def test_block_cannot_exceed_history(self):

        with self.assertRaisesRegex(
            ValueError,
            "block_size",
        ):
            self.run_mc(
                block_size=150
            )

    def test_computation_budget(self):

        with self.assertRaisesRegex(
            ValueError,
            "budget",
        ):
            self.run_mc(
                n_simulations=50_000,
                horizon_observations=1000,
            )

    # ======================================
    # HORIZON & MEMORY
    # ======================================

    def test_horizon_has_no_calendar_date(self):

        result = self.run_mc()

        self.assertEqual(
            result.horizon_observations,
            12,
        )

        self.assertTrue(
            any(
                "NOT calendar" in note
                for note in result.warnings
            )
        )

    def test_zero_previews(self):

        result = self.run_mc(
            preview_paths=0
        )

        self.assertEqual(
            result.block_bootstrap.preview_paths.shape,
            (0, 13),
        )


if __name__ == "__main__":
    unittest.main()
