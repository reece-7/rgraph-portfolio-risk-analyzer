
import unittest
from types import SimpleNamespace

from src.instruments.market_identity import (
    identify_market,
    is_valid_isin,
)


class MarketIdentityTests(unittest.TestCase):

    def profile(self, symbol, **kwargs):
        return SimpleNamespace(
            symbol=symbol,
            quote_type=kwargs.get(
                "quote_type", "EQUITY"
            ),
            exchange=kwargs.get("exchange"),
            currency=kwargs.get("currency"),
            isin=kwargs.get("isin"),
        )

    def test_china(self):
        shanghai = identify_market(
            self.profile("600519.SS")
        )

        shenzhen = identify_market(
            self.profile("000001.SZ")
        )

        self.assertEqual(
            shanghai.market_country,
            "China",
        )

        self.assertEqual(
            shenzhen.market_hint,
            "Shenzhen Stock Exchange",
        )

    def test_international_markets(self):
        self.assertEqual(
            identify_market(
                self.profile("0700.HK")
            ).region,
            "Asia",
        )

        self.assertEqual(
            identify_market(
                self.profile("ENI.MI")
            ).market_hint,
            "Euronext Milan",
        )

        self.assertEqual(
            identify_market(
                self.profile("AIR.PA")
            ).market_country,
            "France",
        )

    def test_us_market_not_assumed(self):
        result = identify_market(
            self.profile(
                "AAPL",
                exchange="NMS",
            )
        )

        self.assertIsNone(
            result.market_hint
        )

        self.assertEqual(
            result.venue_evidence,
            "provider_exchange_only",
        )

    def test_special_symbols(self):
        for symbol, quote_type in (
            ("EURUSD=X", "CURRENCY"),
            ("GC=F", "FUTURE"),
            ("^GSPC", "INDEX"),
        ):
            result = identify_market(
                self.profile(
                    symbol,
                    quote_type=quote_type,
                )
            )

            self.assertIsNone(
                result.market_hint
            )

    def test_isin(self):
        self.assertTrue(
            is_valid_isin("US0378331005")
        )

        self.assertTrue(
            is_valid_isin("GB0002634946")
        )

        self.assertFalse(
            is_valid_isin("US0378331006")
        )

        self.assertFalse(
            is_valid_isin("BADCODE")
        )

    def test_isin_warning(self):
        result = identify_market(
            self.profile(
                "AAPL",
                isin="US0378331005",
            )
        )

        self.assertTrue(
            result.isin_checksum_valid
        )

        self.assertTrue(
            any(
                "does not verify" in warning
                for warning in result.warnings
            )
        )


if __name__ == "__main__":
    unittest.main()
