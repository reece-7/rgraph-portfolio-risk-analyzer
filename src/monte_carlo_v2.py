
"""Monte Carlo for base-currency equity/ETF portfolio returns.

Forecast horizon is in common observations, not calendar days.

Model: constant target weights reset after each simulated
observation, without trading costs.

Not a buy-and-hold or derivatives model.
"""

from dataclasses import dataclass
from math import ceil, isfinite
from typing import Mapping

import numpy as np
import pandas as pd


# ==========================================
# RESULT MODELS
# ==========================================

@dataclass(frozen=True)
class SimulationRisk:
    mean_final_value: float
    median_final_value: float
    probability_of_loss: float
    var_loss: float
    expected_shortfall_loss: float
    confidence_level: float


@dataclass(frozen=True)
class SimulationMethod:
    label: str
    terminal_values: np.ndarray
    preview_paths: np.ndarray
    risk: SimulationRisk


@dataclass(frozen=True)
class MonteCarloV2Result:
    gaussian_log_returns: SimulationMethod
    block_bootstrap: SimulationMethod
    historical_observations: int
    horizon_observations: int
    initial_value: float
    warnings: tuple[str, ...]


# ==========================================
# HORIZON RISK
# ==========================================

def summarize_terminal_risk(
    final_values,
    initial_value,
    confidence_level,
):
    """
    Calculate horizon VaR and ES as
    positive loss fractions.

    Fractional-tail ES uses exactly
    the worst (1 - confidence) fraction
    of the simulated outcomes.
    """

    values = np.asarray(
        final_values,
        dtype=float,
    )

    if (
        values.ndim != 1
        or len(values) < 2
        or not np.isfinite(values).all()
    ):
        raise ValueError(
            "Need at least two finite terminal values."
        )

    if (
        (values <= 0).any()
        or not isfinite(initial_value)
        or initial_value <= 0
    ):
        raise ValueError(
            "Portfolio values must be positive and finite."
        )

    if (
        not isfinite(confidence_level)
        or not 0 < confidence_level < 1
    ):
        raise ValueError(
            "Confidence level must be between 0 and 1."
        )

    losses = (
        1.0 - values / initial_value
    )

    var = max(
        0.0,
        float(
            np.quantile(
                losses,
                confidence_level,
            )
        ),
    )

    # Average the exact worst-tail fraction.
    # The boundary scenario receives fractional
    # weight where necessary.

    worst = np.sort(
        losses
    )[::-1]

    tail_count = (
        len(worst)
        * (1.0 - confidence_level)
    )

    whole = int(
        np.floor(tail_count)
    )

    fractional = (
        tail_count - whole
    )

    tail_sum = float(
        worst[:whole].sum()
    )

    if fractional > 1e-12:
        tail_sum += (
            fractional * float(worst[whole])
        )

    es = max(
        0.0,
        tail_sum / tail_count,
    )

    return SimulationRisk(
        mean_final_value=float(
            values.mean()
        ),
        median_final_value=float(
            np.median(values)
        ),
        probability_of_loss=float(
            np.mean(values < initial_value)
        ),
        var_loss=var,
        expected_shortfall_loss=es,
        confidence_level=float(
            confidence_level
        ),
    )


# ==========================================
# HISTORICAL DATA VALIDATION
# ==========================================

def _validate_history(data, weights):

    prices = getattr(
        data,
        "base_prices",
        None,
    )

    returns = getattr(
        data,
        "base_returns",
        None,
    )

    holdings = tuple(
        getattr(
            data,
            "portfolio_symbols",
            (),
        ) or ()
    )

    if (
        not isinstance(prices, pd.DataFrame)
        or not isinstance(returns, pd.DataFrame)
    ):
        raise ValueError(
            "Global pipeline must supply "
            "base_prices and base_returns."
        )

    if (
        not isinstance(
            prices.index,
            pd.DatetimeIndex,
        )
        or prices.index.tz is not None
    ):
        raise ValueError(
            "Base prices require timezone-naive "
            "session dates."
        )

    if (
        not prices.index.is_monotonic_increasing
        or not prices.index.is_unique
    ):
        raise ValueError(
            "Base price dates must be unique "
            "and increasing."
        )

    if (
        prices.columns.has_duplicates
        or returns.columns.has_duplicates
    ):
        raise ValueError(
            "Duplicate columns in historical data."
        )

    if len(prices) < 61:
        raise ValueError(
            "At least 60 historical return "
            "observations are required."
        )

    if (
        not holdings
        or len(set(holdings)) != len(holdings)
    ):
        raise ValueError(
            "Portfolio holdings must be distinct "
            "and nonempty."
        )

    if not set(holdings).issubset(
        prices.columns
    ):
        raise ValueError(
            "Holdings are absent from "
            "base-currency prices."
        )

    local_prices = (
        prices.loc[:, list(holdings)]
        .astype(float)
    )

    if (
        not np.isfinite(
            local_prices.to_numpy()
        ).all()
        or (local_prices <= 0).any().any()
    ):
        raise ValueError(
            "Historical prices must be "
            "finite and positive."
        )

    implied = (
        local_prices
        .pct_change(fill_method=None)
        .iloc[1:]
    )

    if (
        not implied.index.equals(
            returns.index
        )
        or not set(holdings).issubset(
            returns.columns
        )
    ):
        raise ValueError(
            "Historical returns do not "
            "align with prices."
        )

    recorded = (
        returns.loc[:, list(holdings)]
        .to_numpy(dtype=float)
    )

    if (
        not np.isfinite(recorded).all()
        or not np.allclose(
            recorded,
            implied.to_numpy(),
            rtol=1e-8,
            atol=1e-10,
        )
    ):
        raise ValueError(
            "Historical returns disagree "
            "with base prices."
        )

    # ======================================
    # PORTFOLIO WEIGHTS
    # ======================================

    if not isinstance(weights, Mapping):
        raise ValueError(
            "Weights must be a ticker-to-weight mapping."
        )

    cleaned = {}

    for key, weight in weights.items():

        symbol = str(
            key
        ).strip().upper()

        if (
            not symbol
            or symbol in cleaned
        ):
            raise ValueError(
                "Duplicate or empty weight symbol."
            )

        try:
            fraction = float(weight)

        except (
            ValueError,
            TypeError,
        ) as exc:
            raise ValueError(
                f"Invalid weight for {symbol}."
            ) from exc

        if (
            not isfinite(fraction)
            or fraction <= 0
        ):
            raise ValueError(
                "Only positive, long-only "
                "weights are supported."
            )

        cleaned[symbol] = fraction

    if (
        set(cleaned) != set(holdings)
        or abs(sum(cleaned.values()) - 1) > 1e-8
    ):
        raise ValueError(
            "Weights must match holdings "
            "and sum to one."
        )

    weight_vector = np.array(
        [
            cleaned[symbol]
            for symbol in holdings
        ],
        dtype=float,
    )

    return (
        implied.to_numpy(dtype=float),
        weight_vector,
        prices.index,
    )


# ==========================================
# SIMULATION CORE
# ==========================================

def _simulate_method(
    label,
    historical,
    weights,
    initial_value,
    n_simulations,
    horizon_observations,
    block_size,
    preview_paths,
    confidence_level,
    rng,
    batch_size,
):

    n_history, n_assets = historical.shape

    endings = np.empty(
        n_simulations,
        dtype=float,
    )

    shown = []
    shown_count = 0

    # ======================================
    # GAUSSIAN LOG-RETURN ESTIMATION
    # ======================================

    if label == "Gaussian log-returns":

        log_history = np.log1p(
            historical
        )

        means = log_history.mean(
            axis=0
        )

        covariance = np.atleast_2d(
            np.cov(
                log_history,
                rowvar=False,
                ddof=1,
            )
        )

        eigenvalues, eigenvectors = (
            np.linalg.eigh(covariance)
        )

        if np.min(eigenvalues) < -1e-10:
            raise ValueError(
                "Log-return covariance is not "
                "positive semidefinite."
            )

        sqrt_covariance = (
            eigenvectors
            @ np.diag(
                np.sqrt(
                    np.maximum(
                        eigenvalues,
                        0,
                    )
                )
            )
        )

    # ======================================
    # RUN IN MEMORY-SAFE BATCHES
    # ======================================

    for first in range(
        0,
        n_simulations,
        batch_size,
    ):

        count = min(
            batch_size,
            n_simulations - first,
        )

        # ----------------------------------
        # PARAMETRIC METHOD
        # ----------------------------------

        if label == "Gaussian log-returns":

            draws = rng.standard_normal(
                (
                    count,
                    horizon_observations,
                    n_assets,
                )
            )

            log_scenarios = (
                draws @ sqrt_covariance.T
                + means
            )

            asset_returns = np.expm1(
                log_scenarios
            )

        # ----------------------------------
        # CIRCULAR BLOCK BOOTSTRAP
        # ----------------------------------

        else:

            blocks = ceil(
                horizon_observations
                / block_size
            )

            starts = rng.integers(
                0,
                n_history,
                size=(count, blocks),
            )

            positions = (
                starts[:, :, None]
                + np.arange(block_size)
            ) % n_history

            positions = (
                positions.reshape(
                    count,
                    -1,
                )[:, :horizon_observations]
            )

            asset_returns = (
                historical[positions]
            )

        # ----------------------------------
        # PORTFOLIO PATHS
        # ----------------------------------

        portfolio_returns = (
            asset_returns @ weights
        )

        if (
            not np.isfinite(
                portfolio_returns
            ).all()
            or (portfolio_returns <= -1).any()
        ):
            raise ValueError(
                "Simulation produced an "
                "invalid portfolio return."
            )

        paths = (
            initial_value
            * np.cumprod(
                1.0 + portfolio_returns,
                axis=1,
            )
        )

        if (
            not np.isfinite(paths).all()
            or (paths <= 0).any()
        ):
            raise ValueError(
                "Simulated portfolio values "
                "became invalid."
            )

        endings[
            first:first + count
        ] = paths[:, -1]

        # Keep only a limited number of paths
        # for future dashboard visualization.

        to_show = min(
            preview_paths - shown_count,
            count,
        )

        if to_show > 0:

            shown.append(
                np.column_stack(
                    (
                        np.full(
                            to_show,
                            initial_value,
                        ),
                        paths[:to_show],
                    )
                )
            )

            shown_count += to_show

    # ======================================
    # OUTPUT
    # ======================================

    preview = (
        np.concatenate(
            shown,
            axis=0,
        )
        if shown
        else np.empty(
            (
                0,
                horizon_observations + 1,
            )
        )
    )

    return SimulationMethod(
        label=label,

        terminal_values=endings,

        preview_paths=preview,

        risk=summarize_terminal_risk(
            endings,
            initial_value,
            confidence_level,
        ),
    )


# ==========================================
# PUBLIC MONTE CARLO V2 API
# ==========================================

def run_monte_carlo_v2(
    data,
    weights: Mapping[str, float],
    *,
    initial_value=10_000.0,
    n_simulations=2_000,
    horizon_observations=252,
    block_size=5,
    preview_paths=60,
    confidence_level=0.95,
    random_seed=42,
    batch_size=128,
) -> MonteCarloV2Result:

    """
    Compare Gaussian log-return simulation
    with joint circular block bootstrap.

    Horizon is measured in observed
    portfolio periods, not calendar days.
    """

    # ======================================
    # PARAMETERS
    # ======================================

    if (
        not isfinite(float(initial_value))
        or initial_value <= 0
    ):
        raise ValueError(
            "Initial value must be finite "
            "and positive."
        )

    if (
        not isinstance(n_simulations, int)
        or not 100 <= n_simulations <= 50_000
    ):
        raise ValueError(
            "n_simulations must be between "
            "100 and 50000."
        )

    if (
        not isinstance(
            horizon_observations,
            int,
        )
        or not 1 <= horizon_observations <= 2520
    ):
        raise ValueError(
            "horizon_observations must be "
            "between 1 and 2520."
        )

    if (
        n_simulations * horizon_observations
        > 30_000_000
    ):
        raise ValueError(
            "Simulation exceeds the "
            "30-million-step computation budget."
        )

    if (
        not isinstance(block_size, int)
        or block_size < 1
    ):
        raise ValueError(
            "block_size must be a "
            "positive integer."
        )

    if (
        not isinstance(preview_paths, int)
        or not 0 <= preview_paths <= 120
    ):
        raise ValueError(
            "preview_paths must be "
            "between 0 and 120."
        )

    if (
        not isinstance(batch_size, int)
        or not 1 <= batch_size <= 256
    ):
        raise ValueError(
            "batch_size must be "
            "between 1 and 256."
        )

    if (
        not isinstance(random_seed, int)
        or random_seed < 0
    ):
        raise ValueError(
            "random_seed must be "
            "a nonnegative integer."
        )

    if not 0 < confidence_level < 1:
        raise ValueError(
            "confidence_level must be "
            "between 0 and 1."
        )

    # ======================================
    # VALIDATE HISTORICAL DATA
    # ======================================

    (
        history,
        weight_vector,
        price_dates,
    ) = _validate_history(
        data,
        weights,
    )

    if block_size > len(history):
        raise ValueError(
            "block_size cannot exceed "
            "historical observations."
        )

    # Two independent reproducible generators.
    # Do not modify global NumPy random state.

    rngs = [
        np.random.default_rng(child)
        for child in np.random.SeedSequence(
            random_seed
        ).spawn(2)
    ]

    args = (
        history,
        weight_vector,
        float(initial_value),
        n_simulations,
        horizon_observations,
        block_size,
        preview_paths,
        confidence_level,
    )

    # ======================================
    # RUN BOTH METHODS
    # ======================================

    gaussian = _simulate_method(
        "Gaussian log-returns",
        *args,
        rngs[0],
        batch_size,
    )

    bootstrap = _simulate_method(
        "Circular block bootstrap",
        *args,
        rngs[1],
        batch_size,
    )

    # ======================================
    # METHODOLOGICAL NOTES
    # ======================================

    gaps = (
        price_dates
        .to_series()
        .diff()
        .dt.days
        .iloc[1:]
    )

    warnings = list(
        getattr(
            data,
            "warnings",
            (),
        ) or ()
    )

    warnings.extend([
        (
            "Horizon is a count of common observations, "
            "NOT calendar or trading days."
        ),
        (
            "Constant weights each simulated observation; "
            "implicit cost-free rebalancing."
        ),
        (
            "Gaussian model assumes jointly normal LOG "
            "returns; fat tails may be understated."
        ),
        (
            "Block bootstrap preserves cross-asset "
            "dependence and within-block ordering, "
            "not dependence across randomly joined blocks."
        ),
        (
            "Terminal VaR/ES are horizon LOSS fractions "
            "(positive when losses occur), "
            "not one-day VaR/ES."
        ),
        (
            "Different market close times "
            "remain asynchronous."
        ),
    ])

    if (gaps > 3).any():

        warnings.append(
            "Historical observation gaps exceed "
            "three calendar days; simulated steps "
            "have no guaranteed calendar duration."
        )

    if len(history) < 120:

        warnings.append(
            "Fewer than 120 observations: "
            "scenario estimates are fragile."
        )

    # ======================================
    # RESULT
    # ======================================

    return MonteCarloV2Result(
        gaussian_log_returns=gaussian,
        block_bootstrap=bootstrap,
        historical_observations=len(history),
        horizon_observations=(
            horizon_observations
        ),
        initial_value=float(initial_value),
        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )
