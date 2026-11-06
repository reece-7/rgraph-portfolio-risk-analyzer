
"""Single entry point for the verified rGraph analytics v2 pipeline.

Mandatory: market data and historical risk.
Optional: Monte Carlo and portfolio optimization (isolated failures).
Does not replace or mutate the legacy dashboard results.
"""

from dataclasses import dataclass
from math import isfinite
from typing import Mapping, Sequence

from src.global_portfolio_data import (
    ListedInstrument,
    run_global_portfolio_data,
)
from src.portfolio_risk_v2 import calculate_portfolio_risk_v2
from src.monte_carlo_v2 import run_monte_carlo_v2
from src.portfolio_optimization_v2 import optimize_portfolio_v2


@dataclass(frozen=True)
class AnalyticsEngineV2Result:
    data: object
    risk: object
    monte_carlo: object | None
    optimization: object | None
    stages: dict[str, str]
    errors: dict[str, str]
    warnings: tuple[str, ...]


# ==========================================
# PORTFOLIO VALIDATION
# ==========================================

def _check_holdings(instruments, weights, benchmark):
    """Fail before network access when the portfolio is malformed."""

    if not isinstance(weights, Mapping) or not weights:
        raise ValueError(
            "Provide portfolio weights by ticker."
        )

    if not isinstance(instruments, Sequence) or not instruments:
        raise ValueError(
            "Provide instrument specifications."
        )

    symbols = []

    for instrument in instruments:

        if not isinstance(instrument, ListedInstrument):
            raise TypeError(
                "All instruments must be ListedInstrument objects."
            )

        symbol = instrument.symbol.strip().upper()

        if not symbol or symbol in symbols:
            raise ValueError(
                "Instrument symbols must be unique and nonempty."
            )

        symbols.append(symbol)

    cleaned = {}

    for ticker, raw_weight in weights.items():

        if not isinstance(ticker, str):
            raise ValueError(
                "Weight tickers must be strings."
            )

        ticker = ticker.strip().upper()

        if not ticker or ticker in cleaned:
            raise ValueError(
                "Weight tickers must be unique and nonempty."
            )

        try:
            value = float(raw_weight)

        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid weight for {ticker}."
            ) from exc

        if not isfinite(value) or value <= 0:
            raise ValueError(
                f"Weight for {ticker} must be positive and finite."
            )

        cleaned[ticker] = value

    if not set(cleaned).issubset(symbols):
        raise ValueError(
            "Every weighted holding must have "
            "an instrument specification."
        )

    if abs(sum(cleaned.values()) - 1.0) > 1e-8:
        raise ValueError(
            "Portfolio weights must sum to 1.0."
        )

    normalized_benchmark = (
        benchmark.strip().upper()
        if isinstance(benchmark, str) and benchmark.strip()
        else None
    )

    if benchmark is not None and normalized_benchmark is None:
        raise ValueError(
            "Benchmark must be a nonempty ticker or None."
        )

    if normalized_benchmark and normalized_benchmark not in symbols:
        raise ValueError(
            "Benchmark must have an instrument specification."
        )

    required_symbols = set(cleaned)

    if normalized_benchmark:
        required_symbols.add(normalized_benchmark)

    if set(symbols) != required_symbols:
        raise ValueError(
            "Instrument specifications must contain exactly "
            "the holdings and optional benchmark."
        )

    return cleaned, normalized_benchmark


# ==========================================
# UNIFIED ANALYTICS ENGINE
# ==========================================

def run_analytics_engine_v2(
    instruments: Sequence[ListedInstrument],
    weights: Mapping[str, float],
    start_date: str,
    end_date: str | None = None,
    *,
    benchmark_symbol: str | None = None,
    base_currency: str = "EUR",
    initial_value: float = 10_000.0,
    annual_risk_free_rate: float = 0.02,
    confidence_level: float = 0.95,
    n_simulations: int = 2_000,
    horizon_observations: int = 60,
    block_size: int = 5,
    frontier_points: int = 25,
    weight_bounds: Mapping[str, tuple[float, float]] | None = None,
    run_simulations: bool = True,
    run_optimization: bool = True,
    downloader=None,
    calendar_provider=None,
    fx_provider=None,
    min_common_prices: int = 61,
    max_fx_age_days: int = 3,
) -> AnalyticsEngineV2Result:
    """
    Execute all analytics on the same base-currency observations.

    Invalid market data, FX conversion or historical risk
    calculations stop the analysis.

    Optional simulation and optimization failures are isolated.
    """

    holdings, benchmark = _check_holdings(
        instruments,
        weights,
        benchmark_symbol,
    )

    # ======================================
    # 1. GLOBAL MARKET DATA
    # ======================================

    data = run_global_portfolio_data(
        instruments=instruments,
        start_date=start_date,
        end_date=end_date,
        base_currency=base_currency,
        benchmark_symbol=benchmark,
        holding_symbols=tuple(holdings),
        downloader=downloader,
        calendar_provider=calendar_provider,
        fx_provider=fx_provider,
        min_common_prices=min_common_prices,
        max_fx_age_days=max_fx_age_days,
    )

    if set(data.portfolio_symbols) != set(holdings):
        raise ValueError(
            "Pipeline holdings do not match the requested portfolio."
        )

    if data.benchmark_symbol != benchmark:
        raise ValueError(
            "Pipeline benchmark does not match the request."
        )

    # ======================================
    # 2. HISTORICAL PORTFOLIO RISK
    # ======================================

    risk = calculate_portfolio_risk_v2(
        data,
        holdings,
        initial_value=initial_value,
        annual_risk_free_rate=annual_risk_free_rate,
        confidence_level=confidence_level,
    )

    # ======================================
    # 3. EXECUTION STATUS
    # ======================================

    stages = {
        "market_data": "complete",
        "historical_risk": "complete",
        "monte_carlo": "skipped",
        "optimization": "skipped",
    }

    errors = {}
    simulations = None
    optimization = None

    # ======================================
    # 4. MONTE CARLO V2
    # ======================================

    if run_simulations:

        try:
            simulations = run_monte_carlo_v2(
                data,
                holdings,
                initial_value=initial_value,
                n_simulations=n_simulations,
                horizon_observations=horizon_observations,
                block_size=block_size,
                confidence_level=confidence_level,
            )

            stages["monte_carlo"] = "complete"

        except (ValueError, RuntimeError) as exc:

            stages["monte_carlo"] = "failed"
            errors["monte_carlo"] = str(exc)

    # ======================================
    # 5. PORTFOLIO OPTIMIZATION V2
    # ======================================

    if run_optimization:

        try:
            optimization = optimize_portfolio_v2(
                data,
                annual_risk_free_rate=annual_risk_free_rate,
                weight_bounds=weight_bounds,
                frontier_points=frontier_points,
            )

            stages["optimization"] = "complete"

        except (ValueError, RuntimeError) as exc:

            stages["optimization"] = "failed"
            errors["optimization"] = str(exc)

    # ======================================
    # 6. UNIFIED WARNINGS
    # ======================================

    notes = []

    for component in (
        data,
        risk,
        simulations,
        optimization,
    ):
        if component is not None:
            notes.extend(
                getattr(component, "warnings", ()) or ()
            )

    for phase, message in errors.items():
        notes.append(
            f"{phase} unavailable: {message}"
        )

    # ======================================
    # 7. UNIFIED RESULT
    # ======================================

    return AnalyticsEngineV2Result(
        data=data,
        risk=risk,
        monte_carlo=simulations,
        optimization=optimization,
        stages=stages,
        errors=errors,
        warnings=tuple(dict.fromkeys(notes)),
    )
