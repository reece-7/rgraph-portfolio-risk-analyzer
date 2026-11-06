
"""Verified daily-price pipeline for international equity/ETF portfolios.

This module does NOT alter rGraph's existing portfolio analyzer.
It handles price series, not derivatives, bond cash flows or full P&L.
"""

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

from src.market_data_quality import (
    MarketDataQualityResult,
    assess_and_align_prices,
    download_unaligned_closes,
)

from src.fx_conversion import convert_prices_to_base


SUPPORTED_HOLDINGS = {
    "EQUITY",
    "ETF",
}

SUPPORTED_BENCHMARKS = {
    "EQUITY",
    "ETF",
    "INDEX",
}


# ==========================================
# INSTRUMENT SPECIFICATIONS
# ==========================================

@dataclass(frozen=True)
class ListedInstrument:

    symbol: str
    quote_type: str
    quote_currency: str
    calendar: str


# ==========================================
# PIPELINE OUTPUT
# ==========================================

@dataclass(frozen=True)
class GlobalPortfolioData:

    base_currency: str

    portfolio_symbols: tuple[str, ...]
    benchmark_symbol: str | None

    raw_local_prices: pd.DataFrame
    aligned_local_prices: pd.DataFrame

    base_prices: pd.DataFrame
    base_returns: pd.DataFrame

    fx_factors: pd.DataFrame
    fx_routes: dict[str, str]

    quality: MarketDataQualityResult

    max_observation_gap_days: int
    warnings: tuple[str, ...]


# ==========================================
# INSTRUMENT REGISTRY ADAPTER
# ==========================================

def specs_from_registry(
    registry: Any,
    calendars: Mapping[str, str],
) -> list[ListedInstrument]:

    """
    Use resolved instrument metadata.

    Exchange calendars must be provided
    explicitly until venue reconciliation
    has been independently validated.
    """

    if (
        not hasattr(registry, "records")
        or not registry.records
    ):
        raise ValueError(
            "Instrument Registry is empty."
        )

    records = registry.records

    if set(calendars) != set(records):
        raise ValueError(
            "Calendar mapping must exactly "
            "match Registry symbols."
        )

    result = []

    for symbol, record in records.items():

        profile = record.profile

        if profile.status != "classified":
            raise ValueError(
                f"{symbol}: instrument not "
                "reliably identified."
            )

        if (
            not profile.quote_type
            or not profile.currency
        ):
            raise ValueError(
                f"{symbol}: type or trading "
                "currency missing."
            )

        result.append(
            ListedInstrument(
                symbol=symbol,
                quote_type=profile.quote_type,
                quote_currency=profile.currency,
                calendar=calendars[symbol],
            )
        )

    return result


# ==========================================
# SPECIFICATION VALIDATION
# ==========================================

def _validate_specs(
    instruments: Sequence[ListedInstrument],
    benchmark_symbol: str | None,
) -> tuple[list[ListedInstrument], str | None]:

    if (
        isinstance(instruments, (str, bytes))
        or not instruments
    ):
        raise ValueError(
            "Provide a nonempty sequence "
            "of listed instruments."
        )

    result = []
    seen = set()

    for item in instruments:

        if not isinstance(
            item,
            ListedInstrument,
        ):
            raise TypeError(
                "Each instrument must be "
                "a ListedInstrument."
            )

        symbol = (
            str(item.symbol)
            .strip()
            .upper()
        )

        quote_type = (
            str(item.quote_type)
            .strip()
            .upper()
        )

        currency = (
            str(item.quote_currency)
            .strip()
        )

        calendar = (
            str(item.calendar)
            .strip()
        )

        if not symbol or symbol in seen:
            raise ValueError(
                "Missing or duplicate ticker "
                "in instruments."
            )

        if not currency or not calendar:
            raise ValueError(
                f"{symbol}: currency and "
                "calendar are required."
            )

        result.append(
            ListedInstrument(
                symbol,
                quote_type,
                currency,
                calendar,
            )
        )

        seen.add(symbol)

    benchmark = (
        benchmark_symbol.strip().upper()
        if benchmark_symbol
        else None
    )

    if benchmark and benchmark not in seen:
        raise ValueError(
            "Benchmark must be included "
            "in instrument specifications."
        )

    for item in result:

        allowed = (
            SUPPORTED_BENCHMARKS
            if item.symbol == benchmark
            else SUPPORTED_HOLDINGS
        )

        if item.quote_type not in allowed:
            raise ValueError(
                f"{item.symbol}: {item.quote_type} "
                "cannot be used in this "
                "equity/ETF price pipeline. "
                "Use a specialist model."
            )

    if not any(
        item.quote_type in SUPPORTED_HOLDINGS
        for item in result
    ):
        raise ValueError(
            "At least one equity or ETF "
            "holding is required."
        )

    return result, benchmark


# ==========================================
# MAIN GLOBAL DATA PIPELINE
# ==========================================

def run_global_portfolio_data(
    instruments: Sequence[ListedInstrument],
    start_date: str,
    end_date: str | None = None,
    *,
    base_currency: str = "EUR",
    benchmark_symbol: str | None = None,
    holding_symbols: Sequence[str] | None = None,
    downloader: Callable | None = None,
    calendar_provider=None,
    fx_provider=None,
    min_common_prices: int = 60,
    max_fx_age_days: int = 3,
    large_move_threshold: float = 0.40,
) -> GlobalPortfolioData:

    """
    Validate sessions, convert prices,
    then calculate base-currency returns.

    Prices are aligned using actually
    observed common exchange sessions.

    No missing prices are forward-filled.

    Irregular observation intervals must
    be considered by later risk models.
    """

    specs, benchmark = _validate_specs(
        instruments,
        benchmark_symbol,
    )

    if not 0 < large_move_threshold < 10:
        raise ValueError(
            "large_move_threshold must "
            "be positive and below 10."
        )

    start = pd.Timestamp(
        start_date
    ).normalize()

    end = (
        pd.Timestamp(end_date).normalize()
        if end_date is not None
        else None
    )

    if end is not None and end <= start:
        raise ValueError(
            "End date must be later "
            "than start date."
        )

    symbols = [
        item.symbol
        for item in specs
    ]

    eligible_holdings = {
        item.symbol
        for item in specs
        if item.quote_type in SUPPORTED_HOLDINGS
    }

    # Distinguish actual holdings from a
    # benchmark that is only used for
    # comparison.

    if holding_symbols is None:

        holdings = tuple(
            symbol
            for symbol in symbols
            if symbol in eligible_holdings
        )

    else:

        holdings = tuple(
            str(value).strip().upper()
            for value in holding_symbols
        )

        if (
            not holdings
            or len(holdings) != len(set(holdings))
            or any(
                symbol not in eligible_holdings
                for symbol in holdings
            )
        ):
            raise ValueError(
                "Holdings must be unique "
                "tradable symbols included "
                "in instrument specifications."
            )

    currencies = {
        item.symbol: item.quote_currency
        for item in specs
    }

    calendars = {
        item.symbol: item.calendar
        for item in specs
    }

    # ======================================
    # 1. DOWNLOAD MARKET PRICES
    # ======================================

    download = (
        downloader
        or download_unaligned_closes
    )

    raw = download(
        tickers=symbols,
        start_date=start,
        end_date=end,
    )

    if not isinstance(raw, pd.DataFrame):
        raise ValueError(
            "Downloader returned no "
            "price DataFrame."
        )

    if (
        set(raw.columns) != set(symbols)
        or raw.columns.has_duplicates
    ):
        raise ValueError(
            "Downloaded tickers do not "
            "match requested instruments."
        )

    raw = raw.loc[:, symbols]

    # ======================================
    # 2. MARKET CALENDARS & DATA QUALITY
    # ======================================

    quality = assess_and_align_prices(
        prices=raw,
        calendars=calendars,
        calendar_provider=calendar_provider,
        min_common_prices=min_common_prices,
    )

    # ======================================
    # 3. CONVERT TO PORTFOLIO CURRENCY
    # ======================================

    converted = convert_prices_to_base(
        prices=quality.aligned_prices,
        quote_currencies=currencies,
        base_currency=base_currency,
        provider=fx_provider,
        max_fx_age_days=max_fx_age_days,
    )

    base_prices = converted.prices

    if base_prices.isna().any().any():
        raise ValueError(
            "FX conversion left missing "
            "base-currency prices."
        )

    # ======================================
    # 4. CALCULATE BASE-CURRENCY RETURNS
    # ======================================

    # IMPORTANT:
    # Returns must be calculated AFTER
    # FX conversion.

    base_returns = (
        base_prices
        .div(base_prices.shift(1))
        .sub(1)
        .iloc[1:]
    )

    values = base_returns.to_numpy(
        dtype=float
    )

    if not np.isfinite(values).all():
        raise ValueError(
            "Nonfinite base-currency "
            "returns were calculated."
        )

    # ======================================
    # 5. OBSERVATION INTERVAL QUALITY
    # ======================================

    differences = (
        base_prices.index
        .to_series()
        .diff()
        .dt.days
        .iloc[1:]
    )

    max_gap = (
        int(differences.max())
        if len(differences)
        else 0
    )

    warnings = (
        list(quality.warnings)
        + list(converted.warnings)
    )

    warnings.append(
        "Yahoo auto-adjusted prices are "
        "historical adjusted series, "
        "not execution prices or verified "
        "total-return cash flows."
    )

    warnings.append(
        "Daily dates from different exchanges "
        "do not represent the same "
        "UTC closing instant."
    )

    if max_gap > 3:

        warnings.append(
            f"Observation intervals span "
            f"up to {max_gap} calendar days; "
            "validate annualization and "
            "time-horizon assumptions."
        )

    # ======================================
    # 6. ANOMALOUS MOVES
    # ======================================

    extreme = (
        base_returns.abs()
        > large_move_threshold
    )

    if extreme.any().any():

        affected = list(
            base_returns.columns[
                extreme.any(axis=0)
            ]
        )

        warnings.append(
            "Large one-period base-currency "
            "moves require review: "
            + ", ".join(affected)
        )

    # ======================================
    # 7. BENCHMARK QUALITY NOTE
    # ======================================

    if benchmark:

        benchmark_type = next(
            item.quote_type
            for item in specs
            if item.symbol == benchmark
        )

        if benchmark_type == "INDEX":

            warnings.append(
                "Index benchmark may be price-only "
                "rather than total-return; "
                "check comparability with adjusted "
                "equity and ETF series."
            )

    # ======================================
    # 8. COMPLETE RESULT
    # ======================================

    return GlobalPortfolioData(
        base_currency=converted.base_currency,
        portfolio_symbols=holdings,
        benchmark_symbol=benchmark,

        raw_local_prices=raw,

        aligned_local_prices=(
            quality.aligned_prices
        ),

        base_prices=base_prices,
        base_returns=base_returns,

        fx_factors=converted.fx_factors,
        fx_routes=converted.sources,

        quality=quality,

        max_observation_gap_days=max_gap,

        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )
