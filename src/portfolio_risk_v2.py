
"""Historical portfolio risk based on verified base-currency prices.

Long-only, constant target weights at every observed interval.
No fees, financing, taxes or cash flows.

Historical VaR and ES refer to observation intervals, which are
not necessarily equivalent to individual trading days.
"""

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Mapping

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class HistoricalRiskMetrics:
    initial_value: float
    final_value: float
    total_return: float
    cagr: float
    annualized_arithmetic_return: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    historical_return_quantile: float
    historical_var_loss: float
    historical_expected_shortfall_loss: float
    confidence_level: float
    observations: int
    sample_years: float
    observations_per_year: float
    beta: float
    correlation: float
    annualized_active_return: float
    tracking_error: float
    information_ratio: float


@dataclass(frozen=True)
class PortfolioRiskV2Result:
    metrics: HistoricalRiskMetrics
    portfolio_returns: pd.Series
    portfolio_values: pd.Series
    drawdowns: pd.Series
    benchmark_returns: pd.Series | None
    warnings: tuple[str, ...]


# ==========================================
# WEIGHT VALIDATION
# ==========================================

def _validate_weights(
    weights: Mapping[str, float],
    holdings: tuple[str, ...],
):

    if not isinstance(weights, Mapping) or not holdings:
        raise ValueError(
            "Provide weights and at least "
            "one portfolio holding."
        )

    normalized = {}

    for raw_symbol, raw_weight in weights.items():

        if not isinstance(raw_symbol, str):
            raise ValueError(
                "Weight symbols must be strings."
            )

        symbol = raw_symbol.strip().upper()

        if not symbol or symbol in normalized:
            raise ValueError(
                "Empty or repeated portfolio ticker."
            )

        try:
            weight = float(raw_weight)

        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"Invalid weight for {symbol}."
            ) from exc

        if not isfinite(weight) or weight < 0:
            raise ValueError(
                f"Invalid long-only weight for {symbol}."
            )

        normalized[symbol] = weight

    if set(normalized) != set(holdings):
        raise ValueError(
            "Weights must match portfolio "
            "holdings exactly."
        )

    if abs(sum(normalized.values()) - 1.0) > 1e-8:
        raise ValueError(
            "Portfolio weights must sum to 1.0."
        )

    if any(
        normalized[symbol] <= 0
        for symbol in holdings
    ):
        raise ValueError(
            "Every portfolio holding must "
            "have a positive weight."
        )

    return pd.Series(
        [normalized[s] for s in holdings],
        index=list(holdings),
    )


def _safe_ratio(numerator, denominator):

    if (
        not isfinite(denominator)
        or abs(denominator) <= 1e-12
    ):
        return float("nan")

    return float(numerator / denominator)


# ==========================================
# PORTFOLIO RISK ENGINE V2
# ==========================================

def calculate_portfolio_risk_v2(
    data,
    weights: Mapping[str, float],
    *,
    initial_value: float = 10_000.0,
    annual_risk_free_rate: float = 0.0,
    confidence_level: float = 0.95,
) -> PortfolioRiskV2Result:

    """
    Calculate historical risk after FX conversion.

    data is the output of:
        run_global_portfolio_data(...)

    Volatility and Sharpe use estimated
    observations per year. This is only
    an approximation for irregular intervals.
    """

    # ======================================
    # 1. INPUT VALIDATION
    # ======================================

    if (
        not isfinite(float(initial_value))
        or initial_value <= 0
    ):
        raise ValueError(
            "Initial portfolio value must be positive."
        )

    if (
        not isfinite(float(annual_risk_free_rate))
        or annual_risk_free_rate <= -1
    ):
        raise ValueError(
            "Annual risk-free rate must "
            "be greater than -100%."
        )

    if (
        not isfinite(float(confidence_level))
        or not 0 < confidence_level < 1
    ):
        raise ValueError(
            "Confidence level must be "
            "between 0 and 1."
        )

    prices = getattr(
        data, "base_prices", None
    )

    provided_returns = getattr(
        data, "base_returns", None
    )

    holdings = tuple(
        getattr(
            data,
            "portfolio_symbols",
            (),
        ) or ()
    )

    benchmark = getattr(
        data,
        "benchmark_symbol",
        None,
    )

    if (
        not isinstance(prices, pd.DataFrame)
        or len(prices) < 3
    ):
        raise ValueError(
            "At least three base-currency price "
            "observations are required."
        )

    if not isinstance(
        provided_returns,
        pd.DataFrame,
    ):
        raise ValueError(
            "Global pipeline did not provide "
            "a returns DataFrame."
        )

    if not isinstance(
        prices.index,
        pd.DatetimeIndex,
    ):
        raise ValueError(
            "Prices require a DatetimeIndex."
        )

    if (
        prices.index.tz is not None
        or prices.index.hasnans
    ):
        raise ValueError(
            "Price dates must be timezone-naive "
            "and valid."
        )

    if (
        not prices.index.is_monotonic_increasing
        or not prices.index.is_unique
    ):
        raise ValueError(
            "Price dates must be strictly "
            "increasing and unique."
        )

    if prices.columns.has_duplicates:
        raise ValueError(
            "Base price columns must be unique."
        )

    if (
        not holdings
        or len(set(holdings)) != len(holdings)
    ):
        raise ValueError(
            "Missing or duplicate portfolio holdings."
        )

    if not set(holdings).issubset(
        set(prices.columns)
    ):
        raise ValueError(
            "Portfolio holdings are missing "
            "from base prices."
        )

    if (
        benchmark is not None
        and benchmark not in prices.columns
    ):
        raise ValueError(
            "Benchmark is missing from base prices."
        )

    try:
        numeric_prices = prices.astype(float)

    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Base prices must be numeric."
        ) from exc

    raw_values = numeric_prices.to_numpy()

    if (
        not np.isfinite(raw_values).all()
        or (raw_values <= 0).any()
    ):
        raise ValueError(
            "Base prices must be finite and positive."
        )

    # Reconstruct returns to verify the
    # consistency of the pipeline output.

    computed_returns = (
        numeric_prices
        .div(numeric_prices.shift(1))
        .sub(1)
        .iloc[1:]
    )

    if (
        not provided_returns.index.equals(
            computed_returns.index
        )
        or set(provided_returns.columns)
        != set(computed_returns.columns)
    ):
        raise ValueError(
            "Base returns do not align "
            "with base prices."
        )

    try:
        supplied = provided_returns.loc[
            :, computed_returns.columns
        ].to_numpy(dtype=float)

    except (ValueError, TypeError) as exc:
        raise ValueError(
            "Base returns must be numeric."
        ) from exc

    if (
        not np.isfinite(supplied).all()
        or not np.allclose(
            supplied,
            computed_returns.to_numpy(),
            rtol=1e-8,
            atol=1e-10,
        )
    ):
        raise ValueError(
            "Base returns disagree with base prices."
        )

    w = _validate_weights(
        weights,
        holdings,
    )

    # ======================================
    # 2. ELAPSED TIME AND FREQUENCY
    # ======================================

    n = len(computed_returns)

    elapsed_days = (
        numeric_prices.index[-1]
        - numeric_prices.index[0]
    ).total_seconds() / 86400.0

    if elapsed_days <= 0:
        raise ValueError(
            "Price observations must span "
            "positive calendar time."
        )

    years = elapsed_days / 365.2425

    periods_per_year = n / years

    # ======================================
    # 3. PORTFOLIO RETURNS
    # ======================================

    # Constant starting weights at every
    # observed interval: implicit rebalancing.

    portfolio_returns = (
        computed_returns.loc[
            :, list(holdings)
        ] @ w
    ).rename("Portfolio return")

    if (portfolio_returns <= -1).any():
        raise ValueError(
            "A portfolio observation lost "
            "100% or more of its value."
        )

    portfolio_values = (
        float(initial_value)
        * (1 + portfolio_returns).cumprod()
    ).rename("Portfolio value")

    # Include initial capital in the path
    # so first-period losses count as drawdowns.

    full_path = pd.concat([
        pd.Series(
            [float(initial_value)],
            index=[numeric_prices.index[0]],
        ),
        portfolio_values,
    ])

    drawdowns = (
        full_path / full_path.cummax() - 1
    ).iloc[1:].rename("Drawdown")

    # ======================================
    # 4. PERFORMANCE
    # ======================================

    final_value = float(
        portfolio_values.iloc[-1]
    )

    total_return = (
        final_value / float(initial_value) - 1
    )

    cagr = (
        (final_value / float(initial_value))
        ** (1 / years)
        - 1
    )

    mean_ann = float(
        portfolio_returns.mean()
        * periods_per_year
    )

    volatility = float(
        portfolio_returns.std(ddof=1)
        * sqrt(periods_per_year)
    )

    periodic_rf = (
        (1 + float(annual_risk_free_rate))
        ** (1 / periods_per_year)
        - 1
    )

    sharpe = _safe_ratio(
        float(
            (portfolio_returns - periodic_rf).mean()
            * periods_per_year
        ),
        volatility,
    )

    # ======================================
    # 5. HISTORICAL TAIL RISK
    # ======================================

    loss = -portfolio_returns.to_numpy(
        dtype=float
    )

    var_loss_threshold = float(
        np.quantile(
            loss,
            confidence_level,
        )
    )

    var_loss = max(
        0.0,
        var_loss_threshold,
    )

    es_loss = max(
        0.0,
        float(
            loss[
                loss >= var_loss_threshold
            ].mean()
        ),
    )

    lower_return_quantile = float(
        np.quantile(
            portfolio_returns.to_numpy(),
            1 - confidence_level,
        )
    )

    # ======================================
    # 6. BENCHMARK SENSITIVITY
    # ======================================

    beta = float("nan")
    correlation = float("nan")
    active_ann = float("nan")
    tracking = float("nan")
    info_ratio = float("nan")

    benchmark_returns = None

    if benchmark is not None:

        benchmark_returns = (
            computed_returns[benchmark]
            .rename("Benchmark return")
        )

        benchmark_variance = float(
            benchmark_returns.var(ddof=1)
        )

        if benchmark_variance > 1e-15:

            beta = float(
                portfolio_returns.cov(
                    benchmark_returns
                ) / benchmark_variance
            )

        if (
            portfolio_returns.std(ddof=1) > 1e-12
            and benchmark_returns.std(ddof=1) > 1e-12
        ):

            correlation = float(
                portfolio_returns.corr(
                    benchmark_returns
                )
            )

        active = (
            portfolio_returns
            - benchmark_returns
        )

        active_ann = float(
            active.mean()
            * periods_per_year
        )

        tracking = float(
            active.std(ddof=1)
            * sqrt(periods_per_year)
        )

        info_ratio = _safe_ratio(
            active_ann,
            tracking,
        )

    # ======================================
    # 7. METHODOLOGICAL WARNINGS
    # ======================================

    warnings = list(
        getattr(data, "warnings", ()) or ()
    )

    warnings.extend([
        (
            "Constant target weights each observation; "
            "implicit rebalancing, before costs and taxes."
        ),
        (
            "Historical VaR and expected shortfall "
            "refer to an OBSERVATION interval, "
            "not a fixed one-day horizon."
        ),
        (
            "Volatility, Sharpe and tracking error "
            "use approximate observation-frequency "
            "annualization."
        ),
        (
            "Same-date exchange closes can be "
            "asynchronous; global-correlation and "
            "beta estimates require review."
        ),
    ])

    if n < 60:
        warnings.append(
            "Fewer than 60 return observations: "
            "risk and tail statistics are unstable."
        )

    if years < 1:
        warnings.append(
            "Less than one year of data: "
            "CAGR may be unusually sensitive "
            "to sample dates."
        )

    # ======================================
    # 8. OUTPUT
    # ======================================

    metrics = HistoricalRiskMetrics(
        initial_value=float(initial_value),
        final_value=final_value,
        total_return=total_return,
        cagr=float(cagr),
        annualized_arithmetic_return=mean_ann,
        annualized_volatility=volatility,
        sharpe_ratio=sharpe,
        max_drawdown=float(drawdowns.min()),
        historical_return_quantile=(
            lower_return_quantile
        ),
        historical_var_loss=var_loss,
        historical_expected_shortfall_loss=es_loss,
        confidence_level=float(confidence_level),
        observations=n,
        sample_years=float(years),
        observations_per_year=float(
            periods_per_year
        ),
        beta=beta,
        correlation=correlation,
        annualized_active_return=active_ann,
        tracking_error=tracking,
        information_ratio=info_ratio,
    )

    return PortfolioRiskV2Result(
        metrics=metrics,
        portfolio_returns=portfolio_returns,
        portfolio_values=portfolio_values,
        drawdowns=drawdowns,
        benchmark_returns=benchmark_returns,
        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )
