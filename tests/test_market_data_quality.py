
import unittest

import numpy as np
import pandas as pd

from src.market_data_quality import (
    assess_and_align_prices,
    ExchangeCalendarProvider,
)


class MarketDataQualityTests(unittest.TestCase):

    def setUp(self):

        self.dates = pd.date_range(
            "2026-07-02",
            "2026-07-07",
            freq="D",
        )

        self.prices = pd.DataFrame(
            {
                "AAPL": [
                    100.,
                    np.nan,
                    np.nan,
                    np.nan,
                    110.,
                    121.,
                ],

                "ENI.MI": [
                    10.,
                    11.,
                    np.nan,
                    np.nan,
                    12.,
                    13.,
                ],

                "BTC-USD": [
                    50.,
                    51.,
                    52.,
                    53.,
                    54.,
                    55.,
                ],
            },
            index=self.dates,
        )

        self.calendars = {
            "AAPL": "XNYS",
            "ENI.MI": "XMIL",
            "BTC-USD": "24/7",
        }

    def result(self, prices=None, **kwargs):

        kwargs.setdefault(
            "min_common_prices",
            2,
        )

        return assess_and_align_prices(
            (
                self.prices
                if prices is None
                else prices
            ),
            self.calendars,
            **kwargs,
        )

    def test_real_market_schedules(self):

        provider = ExchangeCalendarProvider()

        start = pd.Timestamp("2026-07-02")
        end = pd.Timestamp("2026-07-07")

        usa = provider.sessions(
            "XNYS",
            start,
            end,
        )

        italy = provider.sessions(
            "XMIL",
            start,
            end,
        )

        holiday = pd.Timestamp(
            "2026-07-03"
        )

        self.assertNotIn(
            holiday,
            usa,
        )

        self.assertIn(
            holiday,
            italy,
        )

    def test_common_dates_not_weekends(self):

        result = self.result()

        expected = pd.to_datetime([
            "2026-07-02",
            "2026-07-06",
            "2026-07-07",
        ])

        self.assertEqual(
            list(result.aligned_prices.index),
            list(expected),
        )

        self.assertEqual(
            len(result.returns),
            2,
        )

    def test_crypto_weekends_not_zero_filled(self):

        result = self.result()

        self.assertAlmostEqual(
            result.returns.loc[
                "2026-07-06",
                "BTC-USD",
            ],
            54 / 50 - 1,
        )

    def test_us_holiday_not_missing(self):

        result = self.result()

        self.assertEqual(
            result.asset_quality[
                "AAPL"
            ].missing_sessions,
            0,
        )

        self.assertEqual(
            result.asset_quality[
                "ENI.MI"
            ].missing_sessions,
            0,
        )

    def test_real_missing_session_flagged(self):

        prices = self.prices.copy()

        prices.loc[
            "2026-07-06",
            "AAPL",
        ] = np.nan

        result = self.result(
            prices
        )

        self.assertEqual(
            result.asset_quality[
                "AAPL"
            ].missing_sessions,
            1,
        )

        self.assertEqual(
            result.aligned_dates,
            2,
        )

        self.assertEqual(
            len(result.returns),
            1,
        )

    def test_non_session_quote_excluded(self):

        prices = self.prices.copy()

        prices.loc[
            "2026-07-05",
            "AAPL",
        ] = 108.

        result = self.result(
            prices
        )

        self.assertEqual(
            result.asset_quality[
                "AAPL"
            ].unexpected_quotes,
            1,
        )

        self.assertNotIn(
            pd.Timestamp("2026-07-05"),
            result.aligned_prices.index,
        )

    def test_insufficient_common_prices(self):

        with self.assertRaises(ValueError):
            self.result(
                min_common_prices=60
            )

    def test_missing_calendar_rejected(self):

        with self.assertRaises(ValueError):

            assess_and_align_prices(
                self.prices,
                {"AAPL": "XNYS"},
                min_common_prices=2,
            )

    def test_negative_price_rejected(self):

        prices = self.prices.copy()

        prices.loc[
            "2026-07-02",
            "AAPL",
        ] = -100

        with self.assertRaises(ValueError):
            self.result(prices)

    def test_calendar_unknown_rejected(self):

        calendars = dict(
            self.calendars
        )

        calendars[
            "AAPL"
        ] = "NO_SUCH_MARKET"

        with self.assertRaises(ValueError):

            assess_and_align_prices(
                self.prices,
                calendars,
                min_common_prices=2,
            )

    def test_reject_duplicate_dates(self):

        prices = pd.concat([
            self.prices,
            self.prices.iloc[[-1]],
        ])

        with self.assertRaises(ValueError):
            self.result(prices)


if __name__ == "__main__":
    unittest.main()
