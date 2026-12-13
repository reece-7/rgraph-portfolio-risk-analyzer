
"""Tests for the global portfolio data pipeline."""

import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from src.global_portfolio_data import (
    ListedInstrument,
    run_global_portfolio_data,
    specs_from_registry,
)


DATES = pd.bdate_range(
    "2026-01-05",
    periods=3,
)


class FakeCalendar:

    def sessions(self, name, start, end):
        return pd.bdate_range(start, end)


class FakeFX:

    def __init__(self, rates):
        self.rates = rates

    def fetch_pair(
        self,
        left,
        right,
        start,
        end,
    ):
        return self.rates.get(
            (left, right)
        )


class GlobalPortfolioDataTests(unittest.TestCase):

    def setUp(self):

        self.prices = pd.DataFrame(
            {
                "AAPL": [100., 110., 121.],
                "ENI.MI": [20., 21., 22.],
            },
            index=DATES,
        )

        self.specs = [
            ListedInstrument(
                "AAPL",
                "EQUITY",
                "USD",
                "XNYS",
            ),
            ListedInstrument(
                "ENI.MI",
                "EQUITY",
                "EUR",
                "XMIL",
            ),
        ]

        self.fx = FakeFX({
            ("EUR", "USD"): pd.Series(
                [1.20, 1.10, 1.10],
                index=DATES,
            ),
        })

    def run_pipeline(
        self,
        specs=None,
        prices=None,
        **kwargs,
    ):

        data = (
            self.prices
            if prices is None
            else prices
        )

        return run_global_portfolio_data(
            (
                self.specs
                if specs is None
                else specs
            ),
            "2026-01-05",
            "2026-01-08",
            base_currency="EUR",
            downloader=lambda **ignored: data,
            calendar_provider=FakeCalendar(),
            fx_provider=self.fx,
            min_common_prices=2,
            **kwargs,
        )

    # =====================================
    # FX MUST PRECEDE RETURNS
    # =====================================

    def test_fx_before_returns(self):

        result = self.run_pipeline()

        self.assertAlmostEqual(
            result.base_prices["AAPL"].iloc[0],
            100 / 1.2,
        )

        self.assertAlmostEqual(
            result.base_returns["AAPL"].iloc[0],
            0.20,
        )

        self.assertAlmostEqual(
            result.base_returns["ENI.MI"].iloc[0],
            0.05,
        )

        self.assertEqual(
            result.base_currency,
            "EUR",
        )

    def test_preserves_quality_and_prices(self):

        result = self.run_pipeline()

        self.assertEqual(
            result.quality.aligned_dates,
            3,
        )

        self.assertEqual(
            result.base_returns.shape,
            (2, 2),
        )

        self.assertEqual(
            set(result.fx_factors),
            {"AAPL", "ENI.MI"},
        )

    # =====================================
    # MISSING MARKET OBSERVATIONS
    # =====================================

    def test_missing_price_not_filled(self):

        prices = self.prices.copy()

        prices.loc[
            DATES[1],
            "AAPL",
        ] = np.nan

        result = self.run_pipeline(
            prices=prices
        )

        self.assertEqual(
            result.quality.aligned_dates,
            2,
        )

        self.assertEqual(
            result.quality.asset_quality[
                "AAPL"
            ].missing_sessions,
            1,
        )

        self.assertAlmostEqual(
            result.base_returns[
                "ENI.MI"
            ].iloc[0],
            0.10,
        )

    # =====================================
    # SPECIALIST MODELS
    # =====================================

    def test_future_rejected(self):

        instruments = [
            ListedInstrument(
                "GC=F",
                "FUTURE",
                "USD",
                "CMES",
            ),
        ]

        with self.assertRaisesRegex(
            ValueError,
            "specialist model",
        ):
            self.run_pipeline(
                specs=instruments
            )

    def test_crypto_rejected(self):

        instruments = [
            ListedInstrument(
                "BTC-USD",
                "CRYPTOCURRENCY",
                "USD",
                "24/7",
            ),
        ]

        with self.assertRaisesRegex(
            ValueError,
            "specialist model",
        ):
            self.run_pipeline(
                specs=instruments
            )

    def test_index_requires_benchmark_role(self):

        instruments = [
            ListedInstrument(
                "^GSPC",
                "INDEX",
                "USD",
                "XNYS",
            ),
        ]

        with self.assertRaisesRegex(
            ValueError,
            "INDEX",
        ):
            self.run_pipeline(
                specs=instruments
            )

    # =====================================
    # INPUT VALIDATION
    # =====================================

    def test_duplicates_rejected(self):

        with self.assertRaises(ValueError):
            self.run_pipeline(
                specs=(
                    self.specs
                    + [self.specs[0]]
                )
            )

    def test_missing_currency_rejected(self):

        instruments = [
            ListedInstrument(
                "AAPL",
                "EQUITY",
                "",
                "XNYS",
            ),
        ]

        with self.assertRaises(ValueError):
            self.run_pipeline(
                specs=instruments
            )

    def test_missing_fx_rejected(self):

        self.fx = FakeFX({})

        with self.assertRaises(ValueError):
            self.run_pipeline()

    # =====================================
    # REGISTRY ADAPTER
    # =====================================

    def test_registry_adapter(self):

        registry = SimpleNamespace(
            records={
                "AAPL": SimpleNamespace(
                    profile=SimpleNamespace(
                        status="classified",
                        quote_type="EQUITY",
                        currency="USD",
                    )
                ),

                "ENI.MI": SimpleNamespace(
                    profile=SimpleNamespace(
                        status="classified",
                        quote_type="EQUITY",
                        currency="EUR",
                    )
                ),
            }
        )

        instruments = specs_from_registry(
            registry,
            {
                "AAPL": "XNYS",
                "ENI.MI": "XMIL",
            },
        )

        self.assertEqual(
            instruments,
            self.specs,
        )

    # =====================================
    # QUALITY WARNINGS
    # =====================================

    def test_large_move_flagged(self):

        prices = self.prices.copy()

        prices.loc[
            DATES[-1],
            "ENI.MI",
        ] = 40

        result = self.run_pipeline(
            prices=prices
        )

        self.assertTrue(
            any(
                "Large one-period" in warning
                for warning in result.warnings
            )
        )

    # =====================================
    # BENCHMARK
    # =====================================

    def test_index_benchmark(self):

        prices = self.prices.assign(
            **{
                "^GSPC": [
                    100.,
                    101.,
                    102.,
                ]
            }
        )

        instruments = self.specs + [
            ListedInstrument(
                "^GSPC",
                "INDEX",
                "EUR",
                "XNYS",
            )
        ]

        result = self.run_pipeline(
            specs=instruments,
            prices=prices,
            benchmark_symbol="^GSPC",
        )

        self.assertEqual(
            result.benchmark_symbol,
            "^GSPC",
        )

        self.assertEqual(
            result.portfolio_symbols,
            ("AAPL", "ENI.MI"),
        )

    def test_etf_benchmark_not_a_holding(self):

        instruments = self.specs + [
            ListedInstrument(
                "SPY",
                "ETF",
                "EUR",
                "XNYS",
            )
        ]

        prices = self.prices.assign(
            SPY=[100., 101., 102.]
        )

        result = self.run_pipeline(
            specs=instruments,
            prices=prices,
            benchmark_symbol="SPY",
            holding_symbols=[
                "AAPL",
                "ENI.MI",
            ],
        )

        self.assertEqual(
            result.portfolio_symbols,
            ("AAPL", "ENI.MI"),
        )

        self.assertEqual(
            result.benchmark_symbol,
            "SPY",
        )

    def test_invalid_holdings_selection(self):

        with self.assertRaises(ValueError):
            self.run_pipeline(
                holding_symbols=["OTHER"]
            )


if __name__ == "__main__":
    unittest.main()
