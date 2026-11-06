
"""Instrument catalog and analysis compatibility checks."""

from dataclasses import asdict, dataclass
import argparse
import json

from .resolver import resolve_instrument


@dataclass(frozen=True)
class CatalogEntry:
    symbol: str
    name: str | None

    instrument_type: str
    asset_class: str

    exchange: str | None
    currency: str | None
    country: str | None
    sector: str | None
    isin: str | None

    identification_status: str
    historical_model: str
    exposure_model: str

    missing_metadata: tuple[str, ...]
    warnings: tuple[str, ...]


# A price-series candidate is NOT automatically
# approved for the existing analysis engine.
#
# Historical prices, adjustments, currency,
# calendars and instrument-specific risks
# must still be validated.

POLICIES = {
    "Equity": (
        "price_series_candidate",
        "company_metadata",
    ),
    "Exchange-traded fund": (
        "price_series_candidate",
        "fund_lookthrough_required",
    ),
    "Exchange-traded note": (
        "price_series_candidate",
        "product_structure_required",
    ),
    "Mutual fund": (
        "price_series_candidate",
        "fund_lookthrough_required",
    ),
    "Money market fund": (
        "price_series_candidate",
        "fund_lookthrough_required",
    ),
    "Cryptocurrency": (
        "crypto_calendar_review",
        "token_metadata_required",
    ),
    "FX pair": (
        "fx_model_required",
        "currency_pair_metadata_required",
    ),
    "Futures contract / series": (
        "contract_model_required",
        "contract_metadata_required",
    ),
    "Option contract": (
        "contract_model_required",
        "contract_metadata_required",
    ),
    "Warrant": (
        "contract_model_required",
        "contract_metadata_required",
    ),
    "Bond": (
        "fixed_income_model_required",
        "bond_terms_required",
    ),
    "Index": (
        "benchmark_only",
        "index_methodology_required",
    ),
}


def make_catalog_entry(profile) -> CatalogEntry:
    """
    Assess the instrument's identification
    and required analytical treatment.
    """

    historical_model, exposure_model = POLICIES.get(
        profile.instrument_type,
        (
            "manual_review_required",
            "classification_unavailable",
        ),
    )

    if profile.status != "classified":
        historical_model = "manual_review_required"
        exposure_model = "classification_unavailable"

    # Identify missing fields without
    # inventing replacement values.

    missing = []

    if not profile.name:
        missing.append("name")

    if not profile.currency:
        missing.append("currency")

    if not profile.exchange:
        missing.append("exchange")

    if profile.instrument_type == "Equity":

        if not profile.sector:
            missing.append("sector")

        if not profile.issuer_country:
            missing.append("issuer_country")

    warnings = list(profile.warnings)

    if profile.instrument_type in {
        "Exchange-traded fund",
        "Mutual fund",
    }:
        warnings.append(
            "Instrument identification is not "
            "fund look-through analysis."
        )

    if historical_model == "price_series_candidate":
        warnings.append(
            "Historical prices, adjustments, "
            "calendars and FX conversion "
            "must be validated before analysis."
        )

    return CatalogEntry(
        symbol=profile.symbol,
        name=profile.name,

        instrument_type=profile.instrument_type,
        asset_class=profile.asset_class,

        exchange=profile.exchange,
        currency=profile.currency,
        country=profile.issuer_country,
        sector=profile.sector,
        isin=profile.isin,

        identification_status=profile.status,
        historical_model=historical_model,
        exposure_model=exposure_model,

        missing_metadata=tuple(missing),
        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )


def build_instrument_catalog(
    symbols,
    provider=None,
) -> list[CatalogEntry]:
    """
    Resolve multiple market symbols.

    Preserves input order and detects duplicates.
    """

    if not symbols:
        raise ValueError(
            "Enter at least one instrument symbol."
        )

    entries = []
    seen = set()

    for symbol in symbols:

        if not isinstance(symbol, str):
            raise TypeError(
                "Every instrument symbol must be a string."
            )

        normalized = symbol.strip().upper()

        if not normalized:
            raise ValueError(
                "Empty instrument symbols are not allowed."
            )

        if normalized in seen:
            raise ValueError(
                f"Duplicate instrument symbol: {normalized}"
            )

        seen.add(normalized)

        profile = resolve_instrument(
            normalized,
            provider=provider,
        )

        entry = make_catalog_entry(profile)

        entries.append(entry)

    return entries


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Identify and review portfolio instruments."
        )
    )

    parser.add_argument(
        "symbols",
        nargs="+",
        help="Market ticker symbols",
    )

    arguments = parser.parse_args()

    entries = build_instrument_catalog(
        arguments.symbols
    )

    print(
        json.dumps(
            [
                asdict(entry)
                for entry in entries
            ],
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
