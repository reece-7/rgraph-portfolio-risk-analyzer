
"""Resolve financial instrument metadata."""

from dataclasses import asdict
import argparse
import json

from .models import InstrumentProfile
from .providers.yahoo import YahooMetadataProvider


# Yahoo quote types mapped to standardized
# instrument and asset categories.

QUOTE_TYPE_MAP = {

    "EQUITY": (
        "Equity",
        "Equity",
    ),

    "ETF": (
        "Exchange-traded fund",
        "Fund / ETP",
    ),

    "ETN": (
        "Exchange-traded note",
        "Structured product",
    ),

    "MUTUALFUND": (
        "Mutual fund",
        "Fund / ETP",
    ),

    "MONEYMARKET": (
        "Money market fund",
        "Fund / ETP",
    ),

    "INDEX": (
        "Index",
        "Index / benchmark",
    ),

    "CURRENCY": (
        "FX pair",
        "Foreign exchange",
    ),

    "CRYPTOCURRENCY": (
        "Cryptocurrency",
        "Digital asset",
    ),

    "FUTURE": (
        "Futures contract / series",
        "Derivative",
    ),

    "OPTION": (
        "Option contract",
        "Derivative",
    ),

    "BOND": (
        "Bond",
        "Fixed income",
    ),

    "WARRANT": (
        "Warrant",
        "Derivative",
    ),
}


def _optional_text(value):

    if value is None:
        return None

    result = str(value).strip()

    return result or None


def resolve_instrument(
    symbol: str,
    provider=None,
) -> InstrumentProfile:

    """
    Identify a market instrument.

    Does not download historical prices
    or perform portfolio calculations.
    """

    if not isinstance(symbol, str):
        raise TypeError(
            "Symbol must be a string."
        )

    normalized = symbol.strip().upper()

    if (
        not normalized
        or len(normalized) > 80
        or any(
            character.isspace()
            for character in normalized
        )
    ):
        raise ValueError(
            "Provide one non-empty market symbol "
            "without spaces (max 80 characters)."
        )

    if provider is None:
        provider = YahooMetadataProvider()

    warnings = []

    try:
        metadata = provider.fetch(normalized)

    except Exception as exc:

        metadata = {}

        warnings.append(
            f"Metadata unavailable: {exc}"
        )

    if not isinstance(metadata, dict):

        metadata = {}

        warnings.append(
            "Provider returned an unexpected "
            "metadata format."
        )

    quote_type = _optional_text(
        metadata.get("quoteType")
    )

    if quote_type:
        quote_type = quote_type.upper()

    # -------------------------
    # INSTRUMENT CLASSIFICATION
    # -------------------------

    if quote_type in QUOTE_TYPE_MAP:

        instrument_type, asset_class = (
            QUOTE_TYPE_MAP[quote_type]
        )

        status = "classified"

    else:

        instrument_type = "Unknown"
        asset_class = "Unknown"

        status = (
            "unclassified"
            if quote_type
            else "unverified"
        )

        if quote_type:

            warnings.append(
                f"Unsupported quoteType: {quote_type}"
            )

        else:

            warnings.append(
                "No reliable quoteType was returned; "
                "no type was guessed."
            )

    # -------------------------
    # INSTRUMENT-SPECIFIC NOTES
    # -------------------------

    if quote_type in {
        "ETF",
        "ETN",
        "MUTUALFUND",
    }:

        warnings.append(
            "Underlying asset, sector and country "
            "exposures require separate "
            "fund look-through data."
        )

    if quote_type in {
        "FUTURE",
        "OPTION",
        "WARRANT",
    }:

        warnings.append(
            "Contract identification does not imply "
            "support for derivatives valuation "
            "or risk calculations."
        )

    if quote_type == "INDEX":

        warnings.append(
            "An index is a benchmark, "
            "not directly a tradeable holding."
        )

    reported_symbol = (
        _optional_text(
            metadata.get("symbol")
        )
        or normalized
    )

    # -------------------------
    # BUILD STANDARDIZED PROFILE
    # -------------------------

    return InstrumentProfile(

        requested_symbol=normalized,

        symbol=reported_symbol.upper(),

        name=_optional_text(
            metadata.get("longName")
            or metadata.get("shortName")
        ),

        instrument_type=instrument_type,

        asset_class=asset_class,

        quote_type=quote_type,

        exchange=_optional_text(
            metadata.get("fullExchangeName")
            or metadata.get("exchange")
        ),

        currency=_optional_text(
            metadata.get("currency")
        ),

        issuer_country=_optional_text(
            metadata.get("country")
        ),

        sector=(
            _optional_text(
                metadata.get("sector")
            )
            if quote_type == "EQUITY"
            else None
        ),

        industry=(
            _optional_text(
                metadata.get("industry")
            )
            if quote_type == "EQUITY"
            else None
        ),

        isin=_optional_text(
            metadata.get("isin")
        ),

        underlying_symbol=_optional_text(
            metadata.get("underlyingSymbol")
        ),

        status=status,

        source=getattr(
            provider,
            "name",
            "Custom metadata provider",
        ),

        warnings=tuple(warnings),
    )


# -------------------------
# TERMINAL TEST INTERFACE
# -------------------------

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "Resolve instrument metadata."
        )
    )

    parser.add_argument(
        "symbols",
        nargs="+",
        help="Yahoo Finance symbols",
    )

    arguments = parser.parse_args()

    for symbol in arguments.symbols:

        profile = resolve_instrument(
            symbol
        )

        print(
            json.dumps(
                asdict(profile),
                ensure_ascii=False,
                indent=2,
            )
        )
