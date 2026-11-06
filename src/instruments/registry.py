
"""Unified instrument registry for rGraph.

Combines existing resolvers; does not approve any instrument for
portfolio valuation or infer missing fund exposures.

Metadata sources are queried on demand. This first version does not
persist records or cache third-party data.
"""

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from typing import Mapping
import argparse
import json

from .catalog import CatalogEntry, make_catalog_entry

from .exposure_engine import (
    PortfolioExposureReport,
    build_portfolio_exposures,
)

from .fund_intelligence import (
    FundSnapshot,
    inspect_fund,
)

from .identifiers import (
    FigiResolution,
    resolve_figi,
)

from .market_identity import (
    MarketIdentity,
    identify_market,
    is_valid_isin,
)

from .models import InstrumentProfile
from .resolver import resolve_instrument


# ==========================================
# CONFIGURATION
# ==========================================

FUND_TYPES = {
    "ETF",
    "MUTUALFUND",
}

FIGI_ELIGIBLE_TYPES = {
    "EQUITY",
    "ETF",
    "MUTUALFUND",
    "ETN",
    "BOND",
}


# ==========================================
# DATA MODELS
# ==========================================

@dataclass(frozen=True)
class InstrumentRecord:

    symbol: str

    profile: InstrumentProfile
    catalog: CatalogEntry
    market: MarketIdentity

    fund: FundSnapshot | None
    figi: FigiResolution | None

    fund_status: str
    figi_status: str

    warnings: tuple[str, ...]
    retrieved_at_utc: str


@dataclass(frozen=True)
class InstrumentRegistry:

    records: dict[str, InstrumentRecord]

    needs_review: tuple[str, ...]

    warnings: tuple[str, ...]


# ==========================================
# INPUT VALIDATION
# ==========================================

def _clean_symbols(symbols) -> list[str]:
    """
    Normalize symbols and reject duplicates.
    """

    if isinstance(symbols, (str, bytes)):
        raise TypeError(
            "Pass a sequence of symbols, "
            "not one string."
        )

    result = []
    seen = set()

    for value in symbols:

        if not isinstance(value, str):
            raise TypeError(
                "Each symbol must be a string."
            )

        symbol = value.strip().upper()

        if not symbol:
            raise ValueError(
                "Empty instrument symbol."
            )

        if symbol in seen:
            raise ValueError(
                f"Duplicate instrument symbol: {symbol}"
            )

        seen.add(symbol)
        result.append(symbol)

    if not result:
        raise ValueError(
            "Provide at least one symbol."
        )

    return result


# ==========================================
# FIGI INTEGRATION
# ==========================================

def _resolve_figi_for_profile(
    profile,
    figi_provider,
):
    """
    Prefer a checksum-valid ISIN.

    Never guess the mapping of a Yahoo
    exchange suffix to an OpenFIGI ticker.
    """

    quote_type = (
        profile.quote_type or ""
    ).upper()

    if (
        profile.status != "classified"
        or quote_type not in FIGI_ELIGIBLE_TYPES
    ):

        return (
            None,
            "not_applicable",
            [],
        )

    warnings = []

    isin = profile.isin

    if isin and is_valid_isin(isin):

        result = resolve_figi(
            isin,
            identifier_type="ID_ISIN",
            provider=figi_provider,
        )

    else:

        if isin:
            warnings.append(
                "Provider-supplied ISIN has "
                "an invalid checksum; ignored."
            )

        result = resolve_figi(
            profile.symbol,
            identifier_type="TICKER",
            provider=figi_provider,
        )

    if result.status == "matched":

        warnings.append(
            "A single FIGI candidate does not "
            "independently verify that it "
            "matches the Yahoo quotation."
        )

    elif result.status == "ambiguous":

        warnings.append(
            "Multiple FIGIs found; none "
            "selected automatically."
        )

    elif result.status == "provider_error":

        warnings.append(
            "FIGI lookup failed; instrument "
            "identification is unchanged."
        )

    return (
        result,
        result.status,
        warnings,
    )


# ==========================================
# BUILD INSTRUMENT REGISTRY
# ==========================================

def build_instrument_registry(
    symbols,
    *,
    metadata_provider=None,
    fund_provider=None,
    figi_provider=None,
    include_funds=True,
    include_figi=False,
) -> InstrumentRegistry:

    """
    Create a unified registry using
    the existing instrument modules.

    No persistent storage or portfolio
    valuation is performed here.
    """

    normalized = _clean_symbols(
        symbols
    )

    records = {}
    registry_warnings = []
    review = []

    for symbol in normalized:

        # ----------------------------------
        # 1. Resolve instrument
        # ----------------------------------

        profile = resolve_instrument(
            symbol,
            provider=metadata_provider,
        )

        # ----------------------------------
        # 2. Resolve market
        # ----------------------------------

        market = identify_market(
            profile
        )

        # ----------------------------------
        # 3. Assess analytical compatibility
        # ----------------------------------

        catalog = make_catalog_entry(
            profile
        )

        warnings = list(
            profile.warnings
        )

        warnings.extend(
            market.warnings
        )

        warnings.extend(
            catalog.warnings
        )

        # ----------------------------------
        # 4. Fund look-through
        # ----------------------------------

        fund = None

        fund_status = "not_applicable"

        quote_type = (
            profile.quote_type or ""
        ).upper()

        if (
            profile.status == "classified"
            and quote_type in FUND_TYPES
        ):

            if include_funds:

                fund = inspect_fund(
                    profile.symbol,
                    quote_type,
                    provider=fund_provider,
                )

                warnings.extend(
                    fund.warnings
                )

                fund_status = (
                    "partial_or_available"
                    if (
                        fund.asset_classes
                        or fund.sectors
                        or fund.top_holdings
                    )
                    else "unavailable"
                )

            else:

                fund_status = "not_requested"

        # ----------------------------------
        # 5. Optional FIGI resolution
        # ----------------------------------

        figi = None

        figi_status = "not_requested"

        if include_figi:

            (
                figi,
                figi_status,
                figi_warnings,
            ) = _resolve_figi_for_profile(
                profile,
                figi_provider,
            )

            warnings.extend(
                figi_warnings
            )

        # ----------------------------------
        # 6. Flag instruments for review
        # ----------------------------------

        if profile.status != "classified":

            review.append(
                symbol
            )

        if figi_status in {
            "ambiguous",
            "needs_clarification",
            "provider_error",
        }:

            if symbol not in review:
                review.append(symbol)

        # ----------------------------------
        # 7. Create final record
        # ----------------------------------

        record = InstrumentRecord(

            symbol=symbol,

            profile=profile,

            catalog=catalog,

            market=market,

            fund=fund,

            figi=figi,

            fund_status=fund_status,

            figi_status=figi_status,

            warnings=tuple(
                dict.fromkeys(warnings)
            ),

            retrieved_at_utc=(
                datetime.now(timezone.utc)
                .isoformat()
            ),
        )

        records[symbol] = record

        registry_warnings.extend(
            f"{symbol}: {warning}"
            for warning in record.warnings
        )

    # ======================================
    # COMPLETE REGISTRY
    # ======================================

    return InstrumentRegistry(

        records=records,

        needs_review=tuple(
            review
        ),

        warnings=tuple(
            dict.fromkeys(
                registry_warnings
            )
        ),
    )


# ==========================================
# STANDARDIZE SECTOR LABELS
# ==========================================

def _sector_label(value: str) -> str:
    """
    Harmonize formatting differences.

    This is not a full economic
    sector taxonomy mapping.
    """

    return " ".join(
        value
        .replace("_", " ")
        .replace("-", " ")
        .split()
    ).title()


# ==========================================
# REGISTRY EXPOSURE REPORT
# ==========================================

def registry_exposure_report(
    portfolio_weights: Mapping[str, float],
    registry: InstrumentRegistry,
) -> PortfolioExposureReport:

    """
    Feed unified registry data into
    the existing Exposure Engine.

    Portfolio weights are fractions,
    such as 0.30 for a 30% position.
    """

    requested = {
        str(symbol).strip().upper()
        for symbol in portfolio_weights
    }

    if requested != set(
        registry.records
    ):

        raise ValueError(
            "Portfolio symbols must match "
            "registry symbols exactly."
        )

    profiles = {}
    funds = {}

    for symbol, record in (
        registry.records.items()
    ):

        profile = record.profile

        # Normalize equivalent text labels
        # such as technology / Technology.

        if profile.sector:

            profile = replace(
                profile,
                sector=_sector_label(
                    profile.sector
                ),
            )

        profiles[symbol] = profile

        # Fund data stays separate from
        # direct company metadata.

        if record.fund is not None:

            sectors = {}

            for label, fraction in (
                record.fund.sectors.items()
            ):

                key = _sector_label(
                    label
                )

                sectors[key] = (
                    sectors.get(
                        key,
                        0.0,
                    )
                    + fraction
                )

            funds[symbol] = replace(
                record.fund,
                sectors=sectors,
            )

    return build_portfolio_exposures(
        portfolio_weights,
        profiles,
        funds,
    )


# ==========================================
# PARSE TERMINAL POSITIONS
# ==========================================

def _parse_portfolio_positions(
    values
):

    weights = {}

    for position in values:

        try:

            symbol, percent = (
                position.rsplit(
                    ":",
                    1,
                )
            )

            symbol = (
                symbol.strip().upper()
            )

            if (
                not symbol
                or symbol in weights
            ):

                raise ValueError(
                    "Empty or duplicated ticker."
                )

            weights[symbol] = (
                float(percent) / 100.0
            )

        except (
            ValueError,
            TypeError,
        ) as exc:

            raise ValueError(
                f"Invalid position "
                f"{position!r}: {exc}"
            ) from exc

    return weights


# ==========================================
# TERMINAL INTERFACE
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Inspect unified instrument "
            "metadata and exposures."
        )
    )

    parser.add_argument(
        "symbols",
        nargs="+",
        help=(
            "Ticker symbols, or "
            "SYMBOL:WEIGHT_PERCENT "
            "with --portfolio"
        ),
    )

    parser.add_argument(
        "--portfolio",
        action="store_true",
        help=(
            "Interpret inputs as portfolio "
            "positions and calculate exposures."
        ),
    )

    parser.add_argument(
        "--figi",
        action="store_true",
        help=(
            "Query OpenFIGI, subject "
            "to provider rate limits."
        ),
    )

    parser.add_argument(
        "--no-funds",
        action="store_true",
        help=(
            "Skip underlying ETF "
            "and fund composition calls."
        ),
    )

    args = parser.parse_args()

    try:

        if args.portfolio:

            weights = (
                _parse_portfolio_positions(
                    args.symbols
                )
            )

            symbols = list(
                weights
            )

        else:

            weights = None

            symbols = args.symbols

        registry = (
            build_instrument_registry(
                symbols,
                include_funds=not args.no_funds,
                include_figi=args.figi,
            )
        )

        output = {
            "registry": asdict(registry)
        }

        if weights is not None:

            report = registry_exposure_report(
                weights,
                registry,
            )

            output["exposures"] = (
                asdict(report)
            )

    except (
        ValueError,
        TypeError,
    ) as exc:

        parser.error(
            str(exc)
        )

    print(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
