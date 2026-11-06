
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.analytics_engine_v2 import run_analytics_engine_v2
from src.global_portfolio_data import ListedInstrument


class AnalyticsEngineV2Tests(unittest.TestCase):

    def setUp(self):

        self.instruments = [
            ListedInstrument(
                "AAPL", "EQUITY", "USD", "XNYS"
            ),
            ListedInstrument(
                "ENI.MI", "EQUITY", "EUR", "XMIL"
            ),
            ListedInstrument(
                "SPY", "ETF", "USD", "XNYS"
            ),
        ]

        self.kwargs = {
            "instruments": self.instruments,
            "weights": {
                "AAPL": 0.6,
                "ENI.MI": 0.4,
            },
            "start_date": "2026-01-01",
            "end_date": "2026-06-01",
            "benchmark_symbol": "SPY",
            "base_currency": "EUR",
        }

        self.data = SimpleNamespace(
            portfolio_symbols=("AAPL", "ENI.MI"),
            benchmark_symbol="SPY",
            warnings=("FX check",),
        )

        self.risk = SimpleNamespace(
            warnings=("risk check", "FX check"),
        )

        self.mc = SimpleNamespace(
            warnings=("scenario check",),
        )

        self.optim = SimpleNamespace(
            warnings=("opt check",),
        )

    def run_engine(self, **overrides):

        opts = dict(self.kwargs)
        opts.update(overrides)

        with (
            patch(
                "src.analytics_engine_v2.run_global_portfolio_data",
                return_value=self.data,
            ) as pipeline,
            patch(
                "src.analytics_engine_v2.calculate_portfolio_risk_v2",
                return_value=self.risk,
            ) as risk,
            patch(
                "src.analytics_engine_v2.run_monte_carlo_v2",
                return_value=self.mc,
            ) as mc,
            patch(
                "src.analytics_engine_v2.optimize_portfolio_v2",
                return_value=self.optim,
            ) as optim,
        ):

            output = run_analytics_engine_v2(**opts)

            return (
                output,
                pipeline,
                risk,
                mc,
                optim,
            )

    def test_all_four_stages_complete(self):

        result, _, _, _, _ = self.run_engine()

        self.assertEqual(
            list(result.stages.values()),
            ["complete"] * 4,
        )

        self.assertIs(
            result.monte_carlo,
            self.mc,
        )

        self.assertIs(
            result.optimization,
            self.optim,
        )

    def test_same_data_object_passes_to_all(self):

        _, _, risk, mc, optim = self.run_engine()

        self.assertIs(
            risk.call_args.args[0],
            self.data,
        )

        self.assertIs(
            mc.call_args.args[0],
            self.data,
        )

        self.assertIs(
            optim.call_args.args[0],
            self.data,
        )

    def test_pipeline_parameters_explicit(self):

        _, pipeline, _, _, _ = self.run_engine()

        args = pipeline.call_args.kwargs

        self.assertEqual(
            args["holding_symbols"],
            ("AAPL", "ENI.MI"),
        )

        self.assertEqual(
            args["benchmark_symbol"],
            "SPY",
        )

        self.assertEqual(
            args["base_currency"],
            "EUR",
        )

        self.assertEqual(
            args["min_common_prices"],
            61,
        )

    def test_warnings_deduplicated(self):

        result, _, _, _, _ = self.run_engine()

        self.assertEqual(
            result.warnings,
            (
                "FX check",
                "risk check",
                "scenario check",
                "opt check",
            ),
        )

    def test_optional_skips(self):

        result, _, _, mc, opt = self.run_engine(
            run_simulations=False,
            run_optimization=False,
        )

        self.assertEqual(
            result.stages["monte_carlo"],
            "skipped",
        )

        self.assertEqual(
            result.stages["optimization"],
            "skipped",
        )

        self.assertIsNone(
            result.monte_carlo
        )

        mc.assert_not_called()
        opt.assert_not_called()

    def test_optional_failure_isolated(self):

        with (
            patch(
                "src.analytics_engine_v2.run_global_portfolio_data",
                return_value=self.data,
            ),
            patch(
                "src.analytics_engine_v2.calculate_portfolio_risk_v2",
                return_value=self.risk,
            ),
            patch(
                "src.analytics_engine_v2.run_monte_carlo_v2",
                side_effect=ValueError("bad block"),
            ),
            patch(
                "src.analytics_engine_v2.optimize_portfolio_v2",
                return_value=self.optim,
            ),
        ):

            result = run_analytics_engine_v2(
                **self.kwargs
            )

        self.assertIs(
            result.risk,
            self.risk,
        )

        self.assertEqual(
            result.stages["monte_carlo"],
            "failed",
        )

        self.assertEqual(
            result.errors["monte_carlo"],
            "bad block",
        )

        self.assertEqual(
            result.stages["optimization"],
            "complete",
        )

    def test_both_optionals_can_fail(self):

        with (
            patch(
                "src.analytics_engine_v2.run_global_portfolio_data",
                return_value=self.data,
            ),
            patch(
                "src.analytics_engine_v2.calculate_portfolio_risk_v2",
                return_value=self.risk,
            ),
            patch(
                "src.analytics_engine_v2.run_monte_carlo_v2",
                side_effect=RuntimeError("simulation error"),
            ),
            patch(
                "src.analytics_engine_v2.optimize_portfolio_v2",
                side_effect=RuntimeError("solver error"),
            ),
        ):

            result = run_analytics_engine_v2(
                **self.kwargs
            )

        self.assertEqual(
            set(result.errors),
            {"monte_carlo", "optimization"},
        )

        self.assertEqual(
            result.stages["historical_risk"],
            "complete",
        )

    def test_fatal_pipeline_error_propagates(self):

        with patch(
            "src.analytics_engine_v2.run_global_portfolio_data",
            side_effect=ValueError("FX missing"),
        ):

            with self.assertRaisesRegex(
                ValueError, "FX missing"
            ):
                run_analytics_engine_v2(
                    **self.kwargs
                )

    def test_fatal_risk_error_propagates(self):

        with (
            patch(
                "src.analytics_engine_v2.run_global_portfolio_data",
                return_value=self.data,
            ),
            patch(
                "src.analytics_engine_v2.calculate_portfolio_risk_v2",
                side_effect=ValueError("bad prices"),
            ),
        ):

            with self.assertRaisesRegex(
                ValueError, "bad prices"
            ):
                run_analytics_engine_v2(
                    **self.kwargs
                )

    def test_bad_weight_sum_rejected_before_download(self):

        with self.assertRaisesRegex(
            ValueError, "sum to 1"
        ):
            self.run_engine(
                weights={
                    "AAPL": 0.5,
                    "ENI.MI": 0.4,
                }
            )

    def test_unrecognized_holdings_rejected(self):

        with self.assertRaisesRegex(
            ValueError, "instrument specification"
        ):
            self.run_engine(
                weights={
                    "AAPL": 0.6,
                    "MISSING": 0.4,
                }
            )

    def test_missing_benchmark_spec_rejected(self):

        with self.assertRaisesRegex(
            ValueError, "Benchmark"
        ):
            self.run_engine(
                benchmark_symbol="MISSING"
            )

    def test_mismatching_pipeline_symbols_rejected(self):

        self.data.portfolio_symbols = ("AAPL",)

        with self.assertRaisesRegex(
            ValueError, "Pipeline holdings"
        ):
            self.run_engine()

    def test_extraneous_instrument_rejected(self):

        more = self.instruments + [
            ListedInstrument(
                "TSLA", "EQUITY", "USD", "XNYS"
            )
        ]

        with self.assertRaisesRegex(
            ValueError, "exactly"
        ):
            self.run_engine(
                instruments=more
            )

    def test_benchmark_can_be_held(self):

        self.data.portfolio_symbols = (
            "SPY",
            "ENI.MI",
        )

        result, pipeline, _, _, _ = self.run_engine(
            instruments=self.instruments[1:],
            weights={
                "SPY": 0.5,
                "ENI.MI": 0.5,
            },
        )

        self.assertEqual(
            result.stages["historical_risk"],
            "complete",
        )

        self.assertEqual(
            pipeline.call_args.kwargs["holding_symbols"],
            ("SPY", "ENI.MI"),
        )


if __name__ == "__main__":
    unittest.main()
