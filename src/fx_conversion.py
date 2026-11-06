
"""Daily FX conversion for international portfolio prices."""

from dataclasses import dataclass
import re

import numpy as np
import pandas as pd


# Some markets quote securities in minor units.
MINOR_QUOTE_UNITS = {
    "GBp": ("GBP", 0.01),
    "GBX": ("GBP", 0.01),
    "ZAc": ("ZAR", 0.01),
}


@dataclass(frozen=True)
class FXConversionResult:
    prices: pd.DataFrame
    fx_factors: pd.DataFrame
    base_currency: str
    sources: dict[str, str]
    warnings: tuple[str, ...]


# ==========================================
# YAHOO FX PROVIDER
# ==========================================

class YahooFXProvider:
    """
    Fetch daily FX closing rates.

    A pair BASE/QUOTE expresses how many
    QUOTE units equal one BASE unit.
    """

    def fetch_pair(
        self,
        base,
        quote,
        start,
        end,
    ):
        import yfinance as yf

        symbols = [
            f"{base}{quote}=X"
        ]

        # Yahoo also has legacy tickers
        # such as JPY=X for USD/JPY.

        if base == "USD":
            symbols.append(
                f"{quote}=X"
            )

        for symbol in dict.fromkeys(symbols):

            try:
                history = yf.Ticker(
                    symbol
                ).history(
                    start=(
                        start
                        - pd.Timedelta(days=7)
                    ).strftime("%Y-%m-%d"),
                    end=(
                        end
                        + pd.Timedelta(days=1)
                    ).strftime("%Y-%m-%d"),
                    auto_adjust=False,
                )

                if (
                    not history.empty
                    and "Close" in history
                ):
                    close = (
                        history["Close"].dropna()
                    )

                    if not close.empty:
                        close.name = symbol
                        return close

            except Exception:
                continue

        return None


# ==========================================
# VALIDATION
# ==========================================

def _currency_and_multiplier(raw):

    if not isinstance(raw, str):
        raise ValueError(
            "Currency metadata must be a string."
        )

    value = raw.strip()

    if value in MINOR_QUOTE_UNITS:
        return MINOR_QUOTE_UNITS[value]

    if not re.fullmatch(
        r"[A-Za-z]{3}",
        value,
    ):
        raise ValueError(
            f"Unsupported currency code: {value!r}"
        )

    return value.upper(), 1.0


def _daily_index(index, label):

    if not isinstance(
        index,
        pd.DatetimeIndex,
    ):
        raise ValueError(
            f"{label} must have a DatetimeIndex."
        )

    # Keep the original market-calendar date.
    # Do not shift to the UTC calendar date.

    local_dates = (
        index.tz_localize(None)
        if index.tz is not None
        else index
    )

    normalized = local_dates.normalize()

    if (
        not normalized.is_unique
        or not normalized.is_monotonic_increasing
    ):
        raise ValueError(
            f"{label} dates must be unique "
            "and increasing."
        )

    return normalized


def _validate_fx_series(raw, pair):

    if (
        raw is None
        or not isinstance(raw, pd.Series)
        or raw.empty
    ):
        return None

    index = _daily_index(
        raw.index,
        f"FX {pair}",
    )

    values = pd.to_numeric(
        raw,
        errors="coerce",
    )

    valid = values.notna()

    index = index[
        valid.to_numpy()
    ]

    numbers = values.loc[
        valid
    ].to_numpy(dtype=float)

    if len(numbers) == 0:
        return None

    if (
        not np.isfinite(numbers).all()
        or (numbers <= 0).any()
    ):
        raise ValueError(
            f"FX {pair} contains invalid quotes."
        )

    return pd.Series(
        numbers,
        index=index,
        name=pair,
    )


# ==========================================
# SAFE DATE ALIGNMENT
# ==========================================

def _align_fx(
    raw,
    dates,
    max_age_days,
    pair,
):
    """
    Use the last historical FX observation.

    Never borrow a quote from a future date.
    Reject excessively stale FX data.
    """

    locations = (
        raw.index.searchsorted(
            dates,
            side="right",
        ) - 1
    )

    if (locations < 0).any():

        first = dates[
            locations < 0
        ][0].date()

        raise ValueError(
            f"No historical FX {pair} quote "
            f"on or before {first}."
        )

    matched_dates = raw.index.take(
        locations
    )

    ages = (
        dates - matched_dates
    ).days

    if (ages > max_age_days).any():

        first = dates[
            ages > max_age_days
        ][0].date()

        raise ValueError(
            f"FX {pair} is older than "
            f"{max_age_days} calendar days "
            f"on {first}."
        )

    values = raw.to_numpy(
        dtype=float
    )[locations]

    return (
        pd.Series(
            values,
            index=dates,
            dtype=float,
        ),
        int(max(ages)),
    )


# ==========================================
# MAIN CONVERSION ENGINE
# ==========================================

def convert_prices_to_base(
    prices: pd.DataFrame,
    quote_currencies: dict[str, str],
    base_currency="USD",
    provider=None,
    max_fx_age_days=3,
) -> FXConversionResult:

    """
    Convert daily prices to one base currency.

    This function converts quoted prices,
    not futures notionals, options values,
    or full cash-flow-based total returns.
    """

    if (
        not isinstance(prices, pd.DataFrame)
        or prices.empty
    ):
        raise ValueError(
            "Provide a non-empty price DataFrame."
        )

    dates = _daily_index(
        prices.index,
        "Asset prices",
    )

    if (
        prices.columns.has_duplicates
        or not all(
            isinstance(column, str)
            for column in prices.columns
        )
    ):
        raise ValueError(
            "Asset columns must be unique tickers."
        )

    if set(quote_currencies) != set(
        prices.columns
    ):
        raise ValueError(
            "A verified quote currency "
            "is needed for every ticker."
        )

    if (
        not isinstance(max_fx_age_days, int)
        or not 0 <= max_fx_age_days <= 7
    ):
        raise ValueError(
            "max_fx_age_days must be "
            "an integer between 0 and 7."
        )

    base, base_multiplier = (
        _currency_and_multiplier(
            base_currency
        )
    )

    if base_multiplier != 1:
        raise ValueError(
            "Base currency must use full units."
        )

    numeric = prices.apply(
        pd.to_numeric,
        errors="raise",
    )

    values = numeric.to_numpy(
        dtype=float
    )

    observed = ~np.isnan(values)

    if (
        not np.isfinite(
            values[observed]
        ).all()
        or (values[observed] <= 0).any()
    ):
        raise ValueError(
            "Observed asset prices must be "
            "finite and positive."
        )

    numeric.index = dates

    client = (
        provider
        if provider is not None
        else YahooFXProvider()
    )

    pair_cache = {}
    aligned_cache = {}
    warnings = []

    # ======================================
    # LOAD FX PAIRS
    # ======================================

    def pair(left, right):

        key = (left, right)

        if key not in pair_cache:

            raw = client.fetch_pair(
                left,
                right,
                dates.min(),
                dates.max(),
            )

            pair_cache[key] = (
                _validate_fx_series(
                    raw,
                    f"{left}/{right}",
                )
            )

        return pair_cache[key]

    # ======================================
    # DIRECT / INVERSE FX
    # ======================================

    def direct_or_inverse(
        from_code,
        to_code,
    ):

        key = (from_code, to_code)

        if key in aligned_cache:
            return aligned_cache[key]

        candidates = (
            (from_code, to_code, False),
            (to_code, from_code, True),
        )

        for left, right, inverse in candidates:

            raw = pair(
                left,
                right,
            )

            if raw is None:
                continue

            rate, age = _align_fx(
                raw,
                dates,
                max_fx_age_days,
                f"{left}/{right}",
            )

            if inverse:
                rate = 1.0 / rate

            route = f"{left}/{right}"

            if inverse:
                route += " (inverse)"

            aligned_cache[key] = (
                rate,
                route,
                age,
            )

            return aligned_cache[key]

        return None

    # ======================================
    # CONVERT EVERY INSTRUMENT
    # ======================================

    converted = pd.DataFrame(
        index=dates
    )

    fx_factors = pd.DataFrame(
        index=dates
    )

    sources = {}

    for ticker in numeric.columns:

        currency, multiplier = (
            _currency_and_multiplier(
                quote_currencies[ticker]
            )
        )

        if currency == base:

            factors = pd.Series(
                1.0,
                index=dates,
            )

            route = "same currency"
            age = 0

        else:

            found = direct_or_inverse(
                currency,
                base,
            )

            # If the direct pair is absent,
            # use two FX legs through USD.

            if (
                found is None
                and currency != "USD"
                and base != "USD"
            ):

                leg1 = direct_or_inverse(
                    currency,
                    "USD",
                )

                leg2 = direct_or_inverse(
                    "USD",
                    base,
                )

                if (
                    leg1 is not None
                    and leg2 is not None
                ):

                    factors = (
                        leg1[0] * leg2[0]
                    )

                    route = (
                        f"{leg1[1]} via USD; "
                        f"{leg2[1]}"
                    )

                    age = max(
                        leg1[2],
                        leg2[2],
                    )

                    found = (
                        factors,
                        route,
                        age,
                    )

            if found is None:

                raise ValueError(
                    "Cannot obtain FX conversion "
                    f"{currency}->{base} "
                    f"for {ticker}. "
                    "No direct, inverse or USD-cross "
                    "series was available."
                )

            factors, route, age = found

        # Include minor currency units
        # such as British pence.

        fx_factors[ticker] = (
            factors * multiplier
        )

        converted[ticker] = (
            numeric[ticker]
            * fx_factors[ticker]
        )

        sources[ticker] = (
            f"{currency}->{base}: {route}"
        )

        if multiplier != 1:

            warnings.append(
                f"{ticker}: converted minor "
                f"units to {currency}."
            )

        if age > 0:

            warnings.append(
                f"{ticker}: used previous "
                f"FX closes up to {age} "
                "days old."
            )

    # ======================================
    # DATA QUALITY
    # ======================================

    if numeric.isna().any().any():

        warnings.append(
            "Missing asset prices were "
            "preserved; calendar alignment "
            "still required."
        )

    return FXConversionResult(
        prices=converted,
        fx_factors=fx_factors,
        base_currency=base,
        sources=sources,
        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )
