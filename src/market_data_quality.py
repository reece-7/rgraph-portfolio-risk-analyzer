
"""Exchange sessions, data quality and conservative daily alignment.

Scope: positive daily closing prices of cash securities and ETFs.

Futures, contract valuation and synchronized global close timestamps
require separate models.
"""

from dataclasses import dataclass
from typing import Mapping

import numpy as np
import pandas as pd


# ==========================================
# DATA MODELS
# ==========================================

@dataclass(frozen=True)
class AssetQuality:
    symbol: str
    calendar: str

    first_observation: str
    last_observation: str

    expected_sessions: int
    observed_sessions: int
    missing_sessions: int
    unexpected_quotes: int

    coverage_pct: float
    missing_examples: tuple[str, ...]


@dataclass(frozen=True)
class MarketDataQualityResult:
    aligned_prices: pd.DataFrame
    returns: pd.DataFrame

    asset_quality: dict[str, AssetQuality]

    raw_dates: int
    common_calendar_dates: int
    aligned_dates: int

    warnings: tuple[str, ...]


# ==========================================
# EXCHANGE CALENDAR PROVIDER
# ==========================================

class ExchangeCalendarProvider:

    def sessions(self, name, start, end):

        if name == "24/7":
            return pd.date_range(
                start,
                end,
                freq="D",
            )

        try:
            import exchange_calendars as xc

        except ImportError as exc:
            raise RuntimeError(
                "Install exchange_calendars "
                "in your active environment."
            ) from exc

        if name not in xc.get_calendar_names():
            raise ValueError(
                f"Unknown exchange calendar {name!r}. "
                "Provide a verified calendar identifier."
            )

        calendar = xc.get_calendar(name)

        sessions = calendar.sessions_in_range(
            start,
            end,
        )

        return (
            sessions
            .tz_localize(None)
            .normalize()
        )


# ==========================================
# DOWNLOAD WITHOUT DROPPING DATES
# ==========================================

def download_unaligned_closes(
    tickers,
    start_date,
    end_date=None,
):
    """
    Download adjusted closing prices.

    Unlike the previous data loader,
    missing observations are preserved.
    """

    import yfinance as yf

    symbols = [
        str(symbol).strip().upper()
        for symbol in tickers
    ]

    if (
        not symbols
        or any(not symbol for symbol in symbols)
        or len(symbols) != len(set(symbols))
    ):
        raise ValueError(
            "Provide distinct, nonempty ticker symbols."
        )

    end = None

    if end_date is not None:
        end = (
            pd.Timestamp(end_date).normalize()
            + pd.Timedelta(days=1)
        ).strftime("%Y-%m-%d")

    data = yf.download(
        tickers=symbols,
        start=pd.Timestamp(
            start_date
        ).strftime("%Y-%m-%d"),
        end=end,
        auto_adjust=True,
        progress=False,
        threads=False,
        ignore_tz=True,
    )

    if data.empty:
        raise ValueError(
            "No Yahoo market data returned."
        )

    if isinstance(
        data.columns,
        pd.MultiIndex,
    ):

        if (
            "Close"
            not in data.columns.get_level_values(0)
        ):
            raise ValueError(
                "Yahoo response has no Close column."
            )

        prices = data["Close"].copy()

    elif "Close" in data.columns:

        prices = data[["Close"]].rename(
            columns={
                "Close": symbols[0],
            }
        )

    else:
        raise ValueError(
            "Yahoo response has no Close column."
        )

    missing = (
        set(symbols)
        - set(prices.columns)
    )

    if missing:
        raise ValueError(
            f"Missing ticker columns: {sorted(missing)}"
        )

    return prices.loc[:, symbols]


# ==========================================
# DATE VALIDATION
# ==========================================

def _valid_dates(index):

    if (
        not isinstance(
            index,
            pd.DatetimeIndex,
        )
        or index.tz is not None
    ):
        raise ValueError(
            "Prices require timezone-naive "
            "exchange session dates."
        )

    if (
        index.hasnans
        or not index.is_monotonic_increasing
    ):
        raise ValueError(
            "Dates must be nonmissing and increasing."
        )

    dates = index.normalize()

    if not dates.is_unique:
        raise ValueError(
            "Duplicate dates or multiple "
            "observations per day."
        )

    return dates


# ==========================================
# DATA QUALITY AND ALIGNMENT
# ==========================================

def assess_and_align_prices(
    prices: pd.DataFrame,
    calendars: Mapping[str, str],
    *,
    calendar_provider=None,
    min_common_prices: int = 60,
) -> MarketDataQualityResult:

    """
    Align market prices on common observed sessions.

    Does not fill missing prices or introduce
    artificial zero-return observations.
    """

    if (
        not isinstance(prices, pd.DataFrame)
        or prices.empty
    ):
        raise ValueError(
            "Provide a nonempty price DataFrame."
        )

    if (
        not isinstance(min_common_prices, int)
        or min_common_prices < 2
    ):
        raise ValueError(
            "min_common_prices must be at least two."
        )

    if (
        not prices.columns.is_unique
        or any(
            not isinstance(symbol, str)
            for symbol in prices.columns
        )
    ):
        raise ValueError(
            "Ticker columns must be unique strings."
        )

    if set(calendars) != set(prices.columns):
        raise ValueError(
            "Supply a verified calendar "
            "for every instrument."
        )

    dates = _valid_dates(
        prices.index
    )

    clean = prices.apply(
        pd.to_numeric,
        errors="raise",
    ).copy()

    clean.index = dates

    observed = clean.to_numpy(
        dtype=float
    )

    nonmissing = ~np.isnan(
        observed
    )

    if (
        not np.isfinite(
            observed[nonmissing]
        ).all()
        or (observed[nonmissing] <= 0).any()
    ):
        raise ValueError(
            "Observed closes must be "
            "finite and strictly positive."
        )

    provider = (
        calendar_provider
        or ExchangeCalendarProvider()
    )

    all_session_sets = []
    quality = {}
    warnings = []

    # ======================================
    # CHECK EVERY INSTRUMENT
    # ======================================

    for symbol in clean.columns:

        calendar = calendars[symbol]

        if (
            not isinstance(calendar, str)
            or not calendar
        ):
            raise ValueError(
                f"Missing calendar for {symbol}."
            )

        session_dates = pd.DatetimeIndex(
            provider.sessions(
                calendar,
                dates.min(),
                dates.max(),
            )
        )

        if session_dates.tz is not None:
            session_dates = (
                session_dates.tz_localize(None)
            )

        session_dates = (
            session_dates.normalize()
        )

        if (
            not session_dates.is_unique
            or not session_dates.is_monotonic_increasing
        ):
            raise ValueError(
                f"Invalid sessions for {calendar}."
            )

        all_session_sets.append(
            session_dates
        )

        non_null_dates = clean.index[
            clean[symbol].notna()
        ]

        if len(non_null_dates) == 0:
            raise ValueError(
                f"No observed prices for {symbol}."
            )

        first = non_null_dates.min()
        last = non_null_dates.max()

        eligible = session_dates[
            (session_dates >= first)
            & (session_dates <= last)
        ]

        valid_obs = (
            non_null_dates.intersection(
                eligible
            )
        )

        missing = eligible.difference(
            valid_obs
        )

        unexpected = non_null_dates.difference(
            session_dates
        )

        coverage = (
            100 * len(valid_obs) / len(eligible)
            if len(eligible)
            else 0.0
        )

        quality[symbol] = AssetQuality(
            symbol=symbol,
            calendar=calendar,

            first_observation=(
                first.strftime("%Y-%m-%d")
            ),

            last_observation=(
                last.strftime("%Y-%m-%d")
            ),

            expected_sessions=len(eligible),
            observed_sessions=len(valid_obs),
            missing_sessions=len(missing),
            unexpected_quotes=len(unexpected),

            coverage_pct=round(
                coverage,
                2,
            ),

            missing_examples=tuple(
                date.strftime("%Y-%m-%d")
                for date in missing[:5]
            ),
        )

        if len(missing):
            warnings.append(
                f"{symbol}: {len(missing)} "
                "expected sessions without a close."
            )

        if len(unexpected):
            warnings.append(
                f"{symbol}: {len(unexpected)} "
                "quotes on non-session dates excluded."
            )

    # ======================================
    # COMMON TRADING SESSIONS
    # ======================================

    common = all_session_sets[0]

    for session_dates in all_session_sets[1:]:

        common = common.intersection(
            session_dates
        )

    aligned = (
        clean.reindex(common)
        .dropna(how="any")
    )

    if len(aligned) < min_common_prices:
        raise ValueError(
            f"Only {len(aligned)} common fully "
            "observed dates; at least "
            f"{min_common_prices} are required."
        )

    # Calculate returns only AFTER
    # selecting common observations.

    returns = (
        aligned
        .div(aligned.shift(1))
        .sub(1)
        .iloc[1:]
    )

    # ======================================
    # QUALITY WARNINGS
    # ======================================

    if len(aligned) < len(common):

        warnings.append(
            f"Dropped {len(common) - len(aligned)} "
            "shared sessions with missing closes."
        )

    if len(common) < len(dates):

        warnings.append(
            "Non-common market dates excluded; "
            "crypto weekend returns are aggregated "
            "into the next shared observation."
        )

    warnings.append(
        "Different exchanges close at different "
        "UTC times; same-date daily closes are "
        "not a synchronized investable snapshot."
    )

    return MarketDataQualityResult(
        aligned_prices=aligned,
        returns=returns,
        asset_quality=quality,

        raw_dates=len(clean),
        common_calendar_dates=len(common),
        aligned_dates=len(aligned),

        warnings=tuple(warnings),
    )
