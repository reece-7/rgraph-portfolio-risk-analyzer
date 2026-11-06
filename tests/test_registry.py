
"""Automated tests for Instrument Registry."""

import unittest

from src.instruments.registry import (
    build_instrument_registry,
    registry_exposure_report,
)


# ==========================================
# FAKE METADATA PROVIDER
# ==========================================

class FakeMetadataProvider:

    name = "fake-metadata"

    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def fetch(self, symbol):
        self.calls.append(symbol)
        return self.rows.get(symbol, {})


# ==========================================
# FAKE FUND PROVIDER
# ==========================================

class FakeFundProvider:

    name = "fake-funds"

    def __init__(self):
        self.calls = []

    def fetch(self, symbol):

        self.calls.append(symbol)

        return {
            "asset_classes": {
                "stockPosition": 0.8,
            },
            "sector_weightings": {
                "technology": 0.60,
            },
            "top_holdings": [],
        }


# ==========================================
# FAKE OPENFIGI PROVIDER
# ==========================================

class FakeFigiProvider:

    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def fetch(self, job):

        self.calls.append(job)

        return self.rows


# ==========================================
# SAMPLE INSTRUMENT DATA
# ==========================================

ROWS = {

    "AAPL": {
        "quoteType": "EQUITY",
        "symbol": "AAPL",
        "longName": "Apple",
        "currency": "USD",
        "exchange": "NMS",
        "sector": "Technology",
        "country": "United States",
        "isin": "US0378331005",
    },

    "SPY": {
        "quoteType": "ETF",
        "symbol": "SPY",
        "longName": "Example ETF",
        "currency": "USD",
        "exchange": "PCX",
    },

    "ENI.MI": {
        "quoteType": "EQUITY",
        "symbol": "ENI.MI",
        "longName": "Eni",
        "currency": "EUR",
        "exchange": "MIL",
        "sector": "Energy",
        "country": "Italy",
    },

    "BTC-USD": {
        "quoteType": "CRYPTOCURRENCY",
        "symbol": "BTC-USD",
        "currency": "USD",
        "exchange": "CCC",
    },
}


# ==========================================
# REGISTRY TESTS
# ==========================================

class RegistryTests(unittest.TestCase):

    def test_merges_sources_without_figi_requests(
        self
    ):

        metadata = FakeMetadataProvider(
            ROWS
        )

        fund = FakeFundProvider()

        registry = build_instrument_registry(
            ["aapl", "spy", "eni.mi"],
            metadata_provider=metadata,
            fund_provider=fund,
        )

        self.assertEqual(
            list(registry.records),
            ["AAPL", "SPY", "ENI.MI"],
        )

        self.assertEqual(
            fund.calls,
            ["SPY"],
        )

        self.assertEqual(
            registry.records["SPY"].fund_status,
            "partial_or_available",
        )

        self.assertEqual(
            registry.records["ENI.MI"]
            .market.market_country,
            "Italy",
        )

        self.assertEqual(
            registry.records["AAPL"].figi_status,
            "not_requested",
        )

        self.assertEqual(
            metadata.calls,
            ["AAPL", "SPY", "ENI.MI"],
        )

    def test_missing_metadata_unverified(
        self
    ):

        registry = build_instrument_registry(
            ["UNKNOWN"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
        )

        self.assertEqual(
            registry.needs_review,
            ("UNKNOWN",),
        )

        self.assertEqual(
            registry.records["UNKNOWN"]
            .profile.status,
            "unverified",
        )

    def test_figi_isin_used_when_valid(
        self
    ):

        figi = FakeFigiProvider({
            "data": [{
                "figi": "BBG000B9XRY4",
            }]
        })

        registry = build_instrument_registry(
            ["AAPL"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
            figi_provider=figi,
            include_figi=True,
        )

        self.assertEqual(
            figi.calls[0]["idType"],
            "ID_ISIN",
        )

        self.assertEqual(
            figi.calls[0]["idValue"],
            "US0378331005",
        )

        self.assertEqual(
            registry.records["AAPL"]
            .figi_status,
            "matched",
        )

        self.assertEqual(
            registry.needs_review,
            (),
        )

    def test_ambiguous_figi_not_selected(
        self
    ):

        figi = FakeFigiProvider({
            "data": [
                {"figi": "X"},
                {"figi": "Y"},
            ]
        })

        registry = build_instrument_registry(
            ["AAPL"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
            figi_provider=figi,
            include_figi=True,
        )

        self.assertEqual(
            registry.records["AAPL"]
            .figi_status,
            "ambiguous",
        )

        self.assertEqual(
            len(
                registry.records["AAPL"]
                .figi.candidates
            ),
            2,
        )

        self.assertEqual(
            registry.needs_review,
            ("AAPL",),
        )

    def test_suffix_requires_clarification(
        self
    ):

        figi = FakeFigiProvider({
            "data": [{
                "figi": "X",
            }]
        })

        registry = build_instrument_registry(
            ["ENI.MI"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
            figi_provider=figi,
            include_figi=True,
        )

        self.assertEqual(
            registry.records["ENI.MI"]
            .figi_status,
            "needs_clarification",
        )

        self.assertEqual(
            figi.calls,
            [],
        )

    def test_exposures_preserve_unknown(
        self
    ):

        registry = build_instrument_registry(
            [
                "AAPL",
                "SPY",
                "BTC-USD",
            ],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
            fund_provider=FakeFundProvider(),
        )

        exposures = registry_exposure_report(
            {
                "AAPL": 0.30,
                "SPY": 0.60,
                "BTC-USD": 0.10,
            },
            registry,
        )

        sectors = (
            exposures
            .breakdowns["sector"]
            .percentages
        )

        self.assertAlmostEqual(
            sectors["Technology"],
            66,
        )

        self.assertAlmostEqual(
            sectors["Unverified"],
            24,
        )

        self.assertAlmostEqual(
            sum(sectors.values()),
            100,
        )

    def test_invalid_duplicates(self):

        with self.assertRaises(ValueError):

            build_instrument_registry(
                ["AAPL", "aapl"],
                metadata_provider=(
                    FakeMetadataProvider(ROWS)
                ),
            )

    def test_reject_str_not_sequence(self):

        with self.assertRaises(TypeError):

            build_instrument_registry(
                "AAPL",
                metadata_provider=(
                    FakeMetadataProvider(ROWS)
                ),
            )

    def test_reject_registry_portfolio_mismatch(
        self
    ):

        registry = build_instrument_registry(
            ["AAPL"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
        )

        with self.assertRaises(ValueError):

            registry_exposure_report(
                {"SPY": 1.0},
                registry,
            )

    def test_fund_opt_out(self):

        fund = FakeFundProvider()

        registry = build_instrument_registry(
            ["SPY"],
            metadata_provider=(
                FakeMetadataProvider(ROWS)
            ),
            fund_provider=fund,
            include_funds=False,
        )

        self.assertEqual(
            fund.calls,
            [],
        )

        self.assertEqual(
            registry.records["SPY"]
            .fund_status,
            "not_requested",
        )


if __name__ == "__main__":
    unittest.main()
