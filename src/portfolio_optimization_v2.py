
"""Constrained Markowitz optimization on base-currency portfolio observations.

Long-only, constant-weight rebalancing, no costs or taxes.
Annualization is approximate when observation intervals are irregular.
"""

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Mapping

import numpy as np
import pandas as pd
from scipy.optimize import minimize


@dataclass(frozen=True)
class OptimizedPortfolio:
    name: str
    weights: pd.Series
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    risk_contributions: pd.Series


@dataclass(frozen=True)
class PortfolioOptimizationV2Result:
    minimum_variance: OptimizedPortfolio
    maximum_sharpe: OptimizedPortfolio
    risk_parity: OptimizedPortfolio
    efficient_frontier: pd.DataFrame
    periods_per_year: float
    risk_parity_max_deviation: float
    warnings: tuple[str, ...]


# ==========================================
# 1. HISTORICAL INPUT VALIDATION
# ==========================================

def _history(data):

    prices = getattr(
        data, "base_prices", None
    )

    returns = getattr(
        data, "base_returns", None
    )

    holdings = tuple(
        getattr(
            data, "portfolio_symbols", ()
        ) or ()
    )

    if (
        not isinstance(prices, pd.DataFrame)
        or not isinstance(returns, pd.DataFrame)
    ):
        raise ValueError(
            "Global pipeline must provide "
            "base_prices and base_returns."
        )

    if len(prices) < 61:
        raise ValueError(
            "At least 60 return observations "
            "are required."
        )

    if not isinstance(
        prices.index, pd.DatetimeIndex
    ):
        raise ValueError(
            "Base prices require DatetimeIndex dates."
        )

    if (
        prices.index.tz is not None
        or prices.index.hasnans
        or not prices.index.is_monotonic_increasing
        or not prices.index.is_unique
    ):
        raise ValueError(
            "Base price dates must be valid, "
            "unique, and increasing."
        )

    if (
        prices.columns.has_duplicates
        or returns.columns.has_duplicates
    ):
        raise ValueError(
            "Duplicate price or return columns."
        )

    if (
        not holdings
        or len(set(holdings)) != len(holdings)
    ):
        raise ValueError(
            "Portfolio holdings must be "
            "distinct and nonempty."
        )

    if not set(holdings).issubset(
        prices.columns
    ):
        raise ValueError(
            "Portfolio holdings missing "
            "from base prices."
        )

    if not set(holdings).issubset(
        returns.columns
    ):
        raise ValueError(
            "Portfolio holdings missing "
            "from base returns."
        )

    p = prices.loc[
        :, list(holdings)
    ].astype(float)

    values = p.to_numpy()

    if (
        not np.isfinite(values).all()
        or (values <= 0).any()
    ):
        raise ValueError(
            "Base prices must be "
            "finite and positive."
        )

    r = p.pct_change(
        fill_method=None
    ).iloc[1:]

    if not r.index.equals(
        returns.index
    ):
        raise ValueError(
            "Base returns must align "
            "with base price dates."
        )

    supplied = returns.loc[
        :, list(holdings)
    ].to_numpy(dtype=float)

    if (
        not np.isfinite(supplied).all()
        or not np.allclose(
            r.to_numpy(),
            supplied,
            rtol=1e-8,
            atol=1e-10,
        )
    ):
        raise ValueError(
            "Base returns disagree "
            "with base prices."
        )

    span_days = (
        p.index[-1] - p.index[0]
    ).total_seconds() / 86400

    if span_days <= 0:
        raise ValueError(
            "History must span "
            "positive elapsed time."
        )

    periods_per_year = (
        len(r) * 365.2425 / span_days
    )

    return (
        r,
        tuple(holdings),
        periods_per_year,
        p.index,
    )


# ==========================================
# 2. WEIGHT BOUNDS
# ==========================================

def _bounds(
    holdings,
    weight_bounds,
):

    if weight_bounds is None:
        return [
            (0.0, 1.0)
            for _ in holdings
        ]

    if (
        not isinstance(weight_bounds, Mapping)
        or set(weight_bounds) != set(holdings)
    ):
        raise ValueError(
            "Weight bounds must match "
            "holdings exactly."
        )

    bounds = []

    for symbol in holdings:

        item = weight_bounds[symbol]

        if (
            not isinstance(item, (tuple, list))
            or len(item) != 2
        ):
            raise ValueError(
                f"Invalid bounds for {symbol}."
            )

        try:
            lo, hi = map(float, item)

        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"Invalid bounds for {symbol}."
            ) from exc

        if not (
            isfinite(lo)
            and isfinite(hi)
            and 0 <= lo <= hi <= 1
        ):
            raise ValueError(
                f"Bounds for {symbol} must satisfy "
                "0 <= min <= max <= 1."
            )

        bounds.append((lo, hi))

    total_min = sum(
        lo for lo, _ in bounds
    )

    total_max = sum(
        hi for _, hi in bounds
    )

    if (
        total_min > 1 + 1e-10
        or total_max < 1 - 1e-10
    ):
        raise ValueError(
            "Infeasible weight bounds: "
            "sum(min) <= 1 <= sum(max) "
            "is required."
        )

    return bounds


def _feasible_start(bounds):

    low = np.array(
        [a for a, _ in bounds],
        dtype=float,
    )

    capacity = np.array(
        [b - a for a, b in bounds],
        dtype=float,
    )

    remaining = max(
        0.0,
        1.0 - low.sum(),
    )

    if remaining > 1e-12:
        low += (
            remaining
            * capacity
            / capacity.sum()
        )

    return low


def _max_return_weights(
    means,
    bounds,
):

    weights = np.array(
        [lo for lo, _ in bounds],
        dtype=float,
    )

    room = np.array(
        [hi - lo for lo, hi in bounds],
        dtype=float,
    )

    remaining = (
        1.0 - weights.sum()
    )

    for idx in np.argsort(
        -means,
        kind="stable",
    ):

        allocation = min(
            room[idx],
            remaining,
        )

        weights[idx] += allocation
        remaining -= allocation

        if remaining <= 1e-12:
            break

    if remaining > 1e-8:
        raise ValueError(
            "Infeasible allocation constraints."
        )

    return weights


# ==========================================
# 3. SOLVER VALIDATION
# ==========================================

def _valid_solution(
    weights,
    bounds,
    target=None,
    means=None,
):

    if (
        not np.isfinite(weights).all()
        or abs(weights.sum() - 1) > 1e-6
    ):
        return False

    for weight, (lo, hi) in zip(
        weights, bounds
    ):
        if (
            weight < lo - 1e-6
            or weight > hi + 1e-6
        ):
            return False

    if target is not None:

        if float(
            weights @ means
        ) < target - 1e-6:
            return False

    return True


def _solve(
    objective,
    starts,
    bounds,
    constraints,
    label,
    target=None,
    means=None,
    jac=None,
):

    candidates = []

    for start in starts:

        solution = minimize(
            objective,
            np.asarray(
                start,
                dtype=float,
            ),
            method="SLSQP",
            jac=jac,
            bounds=bounds,
            constraints=constraints,
            options={
                "maxiter": 2000,
                "ftol": 1e-11,
                "disp": False,
            },
        )

        if (
            solution.success
            and _valid_solution(
                solution.x,
                bounds,
                target,
                means,
            )
        ):
            candidates.append(
                solution
            )

    if not candidates:
        raise RuntimeError(
            f"{label} optimization did not "
            "converge to a feasible solution."
        )

    best = min(
        candidates,
        key=lambda item: item.fun,
    )

    return np.asarray(
        best.x,
        dtype=float,
    )


# ==========================================
# 4. MAIN OPTIMIZATION ENGINE
# ==========================================

def optimize_portfolio_v2(
    data,
    *,
    annual_risk_free_rate=0.02,
    weight_bounds: Mapping[
        str, tuple[float, float]
    ] | None = None,
    frontier_points=25,
    risk_parity_tolerance=0.02,
) -> PortfolioOptimizationV2Result:

    """
    Compute:
    - Minimum variance
    - Maximum Sharpe
    - Efficient frontier
    - Constrained risk parity

    Historical expected returns are estimates,
    not guaranteed future performance.
    """

    if (
        not isfinite(
            float(annual_risk_free_rate)
        )
        or annual_risk_free_rate <= -1
    ):
        raise ValueError(
            "Risk-free rate must be finite "
            "and greater than -100%."
        )

    if (
        not isinstance(
            frontier_points, int
        )
        or not 2 <= frontier_points <= 100
    ):
        raise ValueError(
            "frontier_points must be "
            "between 2 and 100."
        )

    if (
        not isfinite(
            float(risk_parity_tolerance)
        )
        or not 0 < risk_parity_tolerance < 1
    ):
        raise ValueError(
            "risk_parity_tolerance must "
            "lie between 0 and 1."
        )

    # ======================================
    # INPUTS & ANNUALIZED ESTIMATES
    # ======================================

    (
        returns,
        assets,
        periods,
        dates,
    ) = _history(data)

    bounds = _bounds(
        assets,
        weight_bounds,
    )

    historical = returns.to_numpy(
        dtype=float
    )

    means = (
        historical.mean(axis=0)
        * periods
    )

    cov = (
        np.atleast_2d(
            np.cov(
                historical,
                rowvar=False,
                ddof=1,
            )
        )
        * periods
    )

    if (
        not np.isfinite(means).all()
        or not np.isfinite(cov).all()
        or np.max(
            np.abs(cov - cov.T)
        ) > 1e-8
    ):
        raise ValueError(
            "Invalid historical covariance "
            "or mean estimates."
        )

    if np.linalg.eigvalsh(
        cov
    )[0] < -1e-9:
        raise ValueError(
            "Estimated covariance is not "
            "positive semidefinite."
        )

    if (
        np.diag(cov) <= 1e-14
    ).any():
        raise ValueError(
            "All holdings need positive "
            "historical variance for risk parity."
        )

    init = _feasible_start(
        bounds
    )

    maxret_weights = (
        _max_return_weights(
            means,
            bounds,
        )
    )

    maxret = float(
        maxret_weights @ means
    )

    equality = {
        "type": "eq",
        "fun": lambda w: float(
            w.sum() - 1
        ),
        "jac": lambda w: np.ones(
            len(assets)
        ),
    }

    # ======================================
    # VARIANCE AND SHARPE FUNCTIONS
    # ======================================

    def variance(w):
        return float(
            w @ cov @ w
        )

    def scaled_variance(w):
        return (
            100.0 * variance(w)
        )

    def variance_gradient(w):
        return (
            200.0 * (cov @ w)
        )

    def sharpe(w):

        volatility = sqrt(
            max(
                variance(w),
                0.0,
            )
        )

        if volatility < 1e-12:
            return float("nan")

        return float(
            (
                w @ means
                - annual_risk_free_rate
            )
            / volatility
        )

    def risk_parts(w):

        variance_value = (
            variance(w)
        )

        if variance_value <= 1e-15:
            return np.full(
                len(assets),
                np.nan,
            )

        return (
            w * (cov @ w)
            / variance_value
        )

    # ======================================
    # MINIMUM VARIANCE
    # ======================================

    minw = _solve(
        scaled_variance,
        [init, maxret_weights],
        bounds,
        [equality],
        "Minimum variance",
        jac=variance_gradient,
    )

    minret = float(
        minw @ means
    )

    # ======================================
    # TRUE EFFICIENT FRONTIER
    # ======================================

    frontier_weights = []

    if maxret - minret <= 1e-8:

        frontier_weights = [
            minw
        ]

    else:

        targets = np.linspace(
            minret,
            maxret,
            frontier_points,
        )

        for target in targets:

            fraction = (
                (target - minret)
                / (maxret - minret)
            )

            seed = (
                (1 - fraction) * minw
                + fraction * maxret_weights
            )

            inequality = {
                "type": "ineq",
                "fun": (
                    lambda w, t=target:
                    float(w @ means - t)
                ),
                "jac": (
                    lambda w: means.copy()
                ),
            }

            w = _solve(
                scaled_variance,
                [seed, maxret_weights],
                bounds,
                [equality, inequality],
                (
                    "Frontier at target "
                    f"{target:.5f}"
                ),
                target=target,
                means=means,
                jac=variance_gradient,
            )

            frontier_weights.append(
                w
            )

    # ======================================
    # MAXIMUM SHARPE
    # ======================================

    def negative_sharpe(w):

        value = sharpe(w)

        return (
            -value
            if isfinite(value)
            else 1e15
        )

    best_sharpe = _solve(
        negative_sharpe,
        (
            [init, minw, maxret_weights]
            + frontier_weights
        ),
        bounds,
        [equality],
        "Maximum Sharpe",
    )

    # ======================================
    # RISK PARITY
    # ======================================

    inv_vol = (
        1.0
        / np.sqrt(
            np.diag(cov)
        )
    )

    inv_vol /= inv_vol.sum()

    target_risk = (
        np.ones(len(assets))
        / len(assets)
    )

    def parity_objective(w):

        parts = risk_parts(w)

        if not np.isfinite(
            parts
        ).all():
            return 1e15

        return float(
            np.sum(
                (
                    parts - target_risk
                ) ** 2
            )
        )

    parity = _solve(
        parity_objective,
        [init, minw, inv_vol],
        bounds,
        [equality],
        "Risk parity",
    )

    parity_error = float(
        np.max(
            np.abs(
                risk_parts(parity)
                - target_risk
            )
        )
    )

    # ======================================
    # RESULT FORMATTER
    # ======================================

    def package(label, w):

        return OptimizedPortfolio(
            name=label,

            weights=pd.Series(
                w.copy(),
                index=assets,
                name=label,
            ),

            annualized_return=float(
                w @ means
            ),

            annualized_volatility=sqrt(
                max(variance(w), 0.0)
            ),

            sharpe_ratio=sharpe(w),

            risk_contributions=pd.Series(
                risk_parts(w),
                index=assets,
            ),
        )

    # ======================================
    # FRONTIER DATAFRAME
    # ======================================

    rows = []

    for w in frontier_weights:

        item = package(
            "Efficient frontier",
            w,
        )

        row = {
            "Annualized Return":
                item.annualized_return,

            "Annualized Volatility":
                item.annualized_volatility,

            "Sharpe Ratio":
                item.sharpe_ratio,
        }

        row.update({
            f"Weight {name}": float(
                w[i]
            )
            for i, name in enumerate(assets)
        })

        rows.append(row)

    # ======================================
    # RISK AND MODEL WARNINGS
    # ======================================

    warnings = list(
        getattr(
            data,
            "warnings",
            (),
        ) or ()
    )

    warnings.extend([
        (
            "Optimization uses historical arithmetic "
            "mean and sample covariance estimates; "
            "forecasts are uncertain."
        ),
        (
            "Annualization uses average common "
            "observations per year, an approximation "
            "with irregular calendars."
        ),
        (
            "Constant-weight, long-only allocations "
            "before transaction costs, taxes "
            "and market impact."
        ),
        (
            "Same-date market closes may be "
            "asynchronous across exchanges."
        ),
    ])

    if maxret - minret <= 1e-8:

        warnings.append(
            "All feasible portfolios have "
            "effectively equal expected return; "
            "frontier is one point."
        )

    if maxret <= annual_risk_free_rate:

        warnings.append(
            "All feasible expected returns "
            "are below the risk-free rate; "
            "maximum Sharpe may be "
            "economically uninformative."
        )

    if (
        parity_error
        > risk_parity_tolerance
    ):

        warnings.append(
            "Constrained risk parity is "
            "approximate: maximum risk "
            "contribution deviation is "
            f"{parity_error:.2%}."
        )

    if len(historical) < 120:

        warnings.append(
            "Fewer than 120 return observations: "
            "estimated parameters are unstable."
        )

    gaps = (
        pd.Series(dates)
        .diff()
        .dt.days
        .iloc[1:]
    )

    if (gaps > 3).any():

        warnings.append(
            "Irregular observation gaps "
            "exceed three days."
        )

    # ======================================
    # FINAL OUTPUT
    # ======================================

    return PortfolioOptimizationV2Result(
        minimum_variance=package(
            "Minimum variance",
            minw,
        ),

        maximum_sharpe=package(
            "Maximum Sharpe",
            best_sharpe,
        ),

        risk_parity=package(
            "Risk parity",
            parity,
        ),

        efficient_frontier=pd.DataFrame(
            rows
        ),

        periods_per_year=float(
            periods
        ),

        risk_parity_max_deviation=(
            parity_error
        ),

        warnings=tuple(
            dict.fromkeys(
                warnings
            )
        ),
    )
