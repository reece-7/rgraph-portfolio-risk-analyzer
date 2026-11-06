
import unittest

from src.instruments.identifiers import resolve_figi


class FakeProvider:
    def __init__(self, result):
        self.result = result
        self.job = None

    def fetch(self, job):
        self.job = job
        return self.result


class FigiResolutionTests(unittest.TestCase):

    def test_single_isin_candidate(self):
        provider = FakeProvider({
            "data": [{
                "figi": "BBG000B9XRY4",
                "ticker": "AAPL",
            }]
        })

        result = resolve_figi(
            "US0378331005",
            provider=provider,
        )

        self.assertEqual(
            result.status,
            "matched",
        )

        self.assertEqual(
            provider.job["idType"],
            "ID_ISIN",
        )

    def test_multiple_candidates(self):
        provider = FakeProvider({
            "data": [
                {"figi": "BBG111"},
                {"figi": "BBG222"},
            ]
        })

        result = resolve_figi(
            "AAPL",
            provider=provider,
        )

        self.assertEqual(
            result.status,
            "ambiguous",
        )

        self.assertEqual(
            len(result.candidates),
            2,
        )

    def test_yahoo_suffix(self):
        provider = FakeProvider({
            "data": []
        })

        result = resolve_figi(
            "ENI.MI",
            provider=provider,
        )

        self.assertEqual(
            result.status,
            "needs_clarification",
        )

        self.assertIsNone(
            provider.job
        )

    def test_mic_filter(self):
        provider = FakeProvider({
            "data": []
        })

        resolve_figi(
            "AAPL",
            mic_code="XNAS",
            provider=provider,
        )

        self.assertEqual(
            provider.job["micCode"],
            "XNAS",
        )

    def test_invalid_isin(self):
        with self.assertRaises(ValueError):
            resolve_figi("US0378331006")

    def test_not_found(self):
        result = resolve_figi(
            "ABC",
            provider=FakeProvider({
                "warning": "No identifier found."
            }),
        )

        self.assertEqual(
            result.status,
            "not_found",
        )

    def test_not_found_error_response(self):
        result = resolve_figi(
            "ABC",
            provider=FakeProvider({
                "error": "No identifier found."
            }),
        )

        self.assertEqual(
            result.status,
            "not_found",
        )

    def test_provider_failure(self):
        class BrokenProvider:
            def fetch(self, job):
                raise RuntimeError("offline")

        result = resolve_figi(
            "AAPL",
            provider=BrokenProvider(),
        )

        self.assertEqual(
            result.status,
            "provider_error",
        )


if __name__ == "__main__":
    unittest.main()
