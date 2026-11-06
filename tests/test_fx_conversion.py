
import unittest

import pandas as pd

from src.fx_conversion import (
    convert_prices_to_base,
)


class FakeFX:

    def __init__(self, rates):
        self.rates = rates
        self.calls = []

    def fetch_pair(
        self,
        left,
        right,
        start,
        end,
    ):
        self.calls.append((left, right))
        return self.rates.get((left, right))


class FXTests(unittest.TestCase):

    def setUp(self):

        self.days = pd.to_datetime([
            "2026-01-05",
            "2026-01-06",
        ])

        self.eurusd = pd.Series(
            [1.2, 1.1],
            index=self.days,
        )

        self.usdjpy = pd.Series(
            [100, 120],
            index=self.days,
        )

    def test_direct_usd(self):

        prices = pd.DataFrame(
            {
                "AAPL": [100.0, 110.0],
                "ENI.MI": [20.0, 21.0],
            },
            index=self.days,
        )

        result = convert_prices_to_base(
            prices,
            {
                "AAPL": "USD",
                "ENI.MI": "EUR",
            },
            provider=FakeFX({
                ("EUR", "USD"): self.eurusd,
            }),
        )

        self.assertAlmostEqual(
            result.prices["ENI.MI"].iloc[0],
            24.0,
        )

        self.assertAlmostEqual(
            result.prices["ENI.MI"].iloc[1],
            23.1,
        )

        self.assertAlmostEqual(
            result.prices["AAPL"].iloc[0],
            100.0,
        )

    def test_inverse_fx(self):

        prices = pd.DataFrame(
            {"AAPL": [100.0, 110.0]},
            index=self.days,
        )

        result = convert_prices_to_base(
            prices,
            {"AAPL": "USD"},
            base_currency="EUR",
            provider=FakeFX({
                ("EUR", "USD"): self.eurusd,
            }),
        )

        self.assertAlmostEqual(
            result.prices.iloc[0, 0],
            100 / 1.2,
        )

        self.assertAlmostEqual(
            result.prices.iloc[1, 0],
            100.0,
        )

    def test_cross_fx(self):

        prices = pd.DataFrame(
            {"TOYOTA": [1000.0, 1200.0]},
            index=self.days,
        )

        result = convert_prices_to_base(
            prices,
            {"TOYOTA": "JPY"},
            base_currency="EUR",
            provider=FakeFX({
                ("USD", "JPY"): self.usdjpy,
                ("EUR", "USD"): self.eurusd,
            }),
        )

        self.assertAlmostEqual(
            result.prices.iloc[0, 0],
            1000 / 100 / 1.2,
        )

        self.assertAlmostEqual(
            result.prices.iloc[1, 0],
            1200 / 120 / 1.1,
        )

    def test_no_lookahead(self):

        future_rate = pd.Series(
            [1.3],
            index=pd.to_datetime([
                "2026-01-07",
            ]),
        )

        prices = pd.DataFrame(
            {"ENI": [20.0, 21.0]},
            index=self.days,
        )

        with self.assertRaises(ValueError):

            convert_prices_to_base(
                prices,
                {"ENI": "EUR"},
                provider=FakeFX({
                    ("EUR", "USD"): future_rate,
                }),
            )

    def test_staleness(self):

        dates = pd.to_datetime([
            "2026-01-05",
            "2026-01-12",
        ])

        prices = pd.DataFrame(
            {"ENI": [20.0, 21.0]},
            index=dates,
        )

        old_rate = pd.Series(
            [1.2],
            index=self.days[:1],
        )

        with self.assertRaises(ValueError):

            convert_prices_to_base(
                prices,
                {"ENI": "EUR"},
                provider=FakeFX({
                    ("EUR", "USD"): old_rate,
                }),
            )

    def test_pence(self):

        prices = pd.DataFrame(
            {"SHEL.L": [2500.0, 3000.0]},
            index=self.days,
        )

        rate = pd.Series(
            [1.3, 1.3],
            index=self.days,
        )

        result = convert_prices_to_base(
            prices,
            {"SHEL.L": "GBp"},
            provider=FakeFX({
                ("GBP", "USD"): rate,
            }),
        )

        self.assertAlmostEqual(
            result.prices.iloc[0, 0],
            32.5,
        )

    def test_missing_currency(self):

        prices = pd.DataFrame(
            {"AAPL": [100.0, 101.0]},
            index=self.days,
        )

        with self.assertRaises(ValueError):

            convert_prices_to_base(
                prices,
                {},
                provider=FakeFX({}),
            )

    def test_missing_fx(self):

        prices = pd.DataFrame(
            {"AAPL": [100.0, 101.0]},
            index=self.days,
        )

        with self.assertRaises(ValueError):

            convert_prices_to_base(
                prices,
                {"AAPL": "JPY"},
                provider=FakeFX({}),
            )

    def test_price_gaps_preserved(self):

        prices = pd.DataFrame(
            {
                "AAPL": [
                    100.0,
                    float("nan"),
                ],
            },
            index=self.days,
        )

        result = convert_prices_to_base(
            prices,
            {"AAPL": "USD"},
        )

        self.assertTrue(
            pd.isna(
                result.prices.iloc[1, 0]
            )
        )

    def test_timezone_aware_fx_quote(self):

        prices = pd.DataFrame(
            {"ENI": [20.0, 21.0]},
            index=self.days,
        )

        rate = pd.Series(
            [1.2, 1.1],
            index=self.days.tz_localize(
                "Europe/London"
            ),
        )

        result = convert_prices_to_base(
            prices,
            {"ENI": "EUR"},
            provider=FakeFX({
                ("EUR", "USD"): rate,
            }),
        )

        self.assertAlmostEqual(
            result.prices.iloc[0, 0],
            24.0,
        )

    def test_negative_price_rejected(self):

        prices = pd.DataFrame(
            {"AAPL": [100.0, -1.0]},
            index=self.days,
        )

        with self.assertRaises(ValueError):

            convert_prices_to_base(
                prices,
                {"AAPL": "USD"},
            )


if __name__ == "__main__":
    unittest.main()
