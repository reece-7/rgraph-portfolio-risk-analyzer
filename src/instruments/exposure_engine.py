
"""Portfolio exposures with explicit data coverage."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from math import isfinite
from typing import Any, Mapping
import argparse
import json


UNKNOWN = "Unverified"
NOT_SECTOR_CLASSIFIED = "Not sector-classified"

DIRECT_ASSET_CLASSES = {
    "EQUITY": "Equities",
    "BOND": "Bonds",
    "CRYPTOCURRENCY": "Digital assets",
    "CURRENCY": "Foreign exchange",
    "FUTURE": "Derivatives",
    "OPTION": "Derivatives",
    "WARRANT": "Derivatives",
    "ETN": "Structured products",
    "INDEX": "Indexes (not directly investable)",
    "MONEYMARKET": "Cash and money market",
}

FUND_TYPES = {"ETF", "MUTUALFUND"}

SPECIALIST_TYPES = {
    "FUTURE",
    "OPTION",
    "WARRANT",
    "BOND",
    "CURRENCY",
    "INDEX",
}

BASIS = {
    "asset_class": (
        "Underlying fund allocation when available; "
        "otherwise direct instrument class."
    ),
    "sector": (
        "Corporate issuer sector or reported ETF "
        "sector weights."
    ),
    "geography": (
        "Issuer country for direct equities; "
        "no inferred ETF geographic look-through."
    ),
    "currency": (
        "Trading currency, not underlying "
        "economic FX exposure."
    ),
}


@dataclass(frozen=True)
class ExposureBreakdown:
    dimension: str
    percentages: dict[str, float]
    classified_pct: float
    unverified_pct: float
    basis: str


@dataclass(frozen=True)
class PortfolioExposureReport:
    holdings_pct: dict[str, float]
    breakdowns: dict[str, ExposureBreakdown]
    warnings: tuple[str, ...]


def _canonical_weights(portfolio_weights):
    """
    Validate a long-only portfolio
    with weights expressed as fractions.
    """

    if not portfolio_weights:
        raise ValueError(
            "Portfolio must contain at least one position."
        )

    weights = {}

    for raw_symbol, raw_weight in (
        portfolio_weights.items()
    ):
        symbol = str(raw_symbol).strip().upper()

        if not symbol or symbol in weights:
            raise ValueError(
                "Empty or repeated instrument symbol."
            )

        try:
            weight = float(raw_weight)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid weight for {symbol}."
            ) from exc

        if not isfinite(weight) or weight < 0:
            raise ValueError(
                f"Invalid weight for {symbol}; "
                "only long-only portfolios supported."
            )

        weights[symbol] = weight

    if abs(sum(weights.values()) - 1.0) > 1e-6:
        raise ValueError(
            "Portfolio weights must total 1.0."
        )

    return weights


def _fund_weights(
    snapshot: Any,
    field: str,
    symbol: str,
    warnings: list[str],
):
    """
    Accept only usable fund exposure fractions.

    Incomplete information is not normalized
    to a full allocation.
    """

    raw = getattr(snapshot, field, None)

    if not isinstance(raw, Mapping) or not raw:
        return None

    result = {}

    for label, value in raw.items():

        if not str(label).strip():
            warnings.append(
                f"{symbol}: unnamed {field} category."
            )
            return None

        try:
            fraction = float(value)
        except (TypeError, ValueError):
            warnings.append(
                f"{symbol}: invalid {field} values."
            )
            return None

        if (
            not isfinite(fraction)
            or fraction < 0
            or fraction > 1.005
        ):
            warnings.append(
                f"{symbol}: invalid {field} values."
            )
            return None

        if fraction > 0:
            key = str(label).strip()

            result[key] = (
                result.get(key, 0.0)
                + fraction
            )

    if not result:
        return None

    total = sum(result.values())

    if total > 1.005:
        warnings.append(
            f"{symbol}: {field} exceeds 100%; "
            "marking unverified."
        )
        return None

    if total > 1:
        warnings.append(
            f"{symbol}: minor rounding excess adjusted."
        )

        result = {
            key: value / total
            for key, value in result.items()
        }

    return result


def build_portfolio_exposures(
    portfolio_weights: Mapping[str, float],
    profiles: Mapping[str, Any],
    fund_snapshots: Mapping[str, Any] | None = None,
) -> PortfolioExposureReport:
    """
    Aggregate portfolio exposures.

    All outputs are percentages between 0 and 100.
    Missing data remains explicitly Unverified.
    """

    weights = _canonical_weights(
        portfolio_weights
    )

    normalized_profiles = {
        str(key).upper(): value
        for key, value in profiles.items()
    }

    snapshots = {
        str(key).upper(): value
        for key, value in (
            fund_snapshots or {}
        ).items()
    }

    accum = {
        dimension: defaultdict(float)
        for dimension in BASIS
    }

    warnings = []

    def add(dimension, category, fraction):
        label = (
            str(category).strip()
            if category
            else UNKNOWN
        )

        accum[dimension][label] += fraction

    for symbol, portfolio_weight in weights.items():

        if portfolio_weight == 0:
            continue

        profile = normalized_profiles.get(
            symbol
        )

        if (
            profile is None
            or getattr(profile, "status", None)
            != "classified"
        ):

            for dimension in BASIS:
                add(
                    dimension,
                    UNKNOWN,
                    portfolio_weight,
                )

            warnings.append(
                f"{symbol}: instrument profile unavailable."
            )

            continue

        qt = str(
            getattr(profile, "quote_type", "")
            or ""
        ).upper()

        snapshot = (
            snapshots.get(symbol)
            if qt in FUND_TYPES
            else None
        )

        # =========================
        # ETFs AND MUTUAL FUNDS
        # =========================

        if qt in FUND_TYPES:

            fields = (
                ("asset_class", "asset_classes"),
                ("sector", "sectors"),
            )

            for dimension, field in fields:

                portions = (
                    _fund_weights(
                        snapshot,
                        field,
                        symbol,
                        warnings,
                    )
                    if snapshot is not None
                    else None
                )

                if portions:

                    for label, fraction in (
                        portions.items()
                    ):
                        add(
                            dimension,
                            label,
                            portfolio_weight * fraction,
                        )

                    missing = max(
                        0.0,
                        1 - sum(portions.values()),
                    )

                    add(
                        dimension,
                        UNKNOWN,
                        portfolio_weight * missing,
                    )

                else:
                    add(
                        dimension,
                        UNKNOWN,
                        portfolio_weight,
                    )

            # Fund domicile does not determine
            # the geography of its holdings.
            add(
                "geography",
                UNKNOWN,
                portfolio_weight,
            )

            if snapshot is None:
                warnings.append(
                    f"{symbol}: underlying fund "
                    "allocation unavailable."
                )

        # =========================
        # DIRECT INSTRUMENTS
        # =========================

        else:

            asset_class = (
                DIRECT_ASSET_CLASSES.get(qt)
            )

            add(
                "asset_class",
                asset_class,
                portfolio_weight,
            )

            if qt == "EQUITY":

                add(
                    "sector",
                    getattr(
                        profile,
                        "sector",
                        None,
                    ),
                    portfolio_weight,
                )

                add(
                    "geography",
                    getattr(
                        profile,
                        "issuer_country",
                        None,
                    ),
                    portfolio_weight,
                )

            else:

                add(
                    "sector",
                    NOT_SECTOR_CLASSIFIED,
                    portfolio_weight,
                )

                add(
                    "geography",
                    UNKNOWN,
                    portfolio_weight,
                )

        # Quote currency is not the same
        # as underlying economic FX exposure.

        add(
            "currency",
            getattr(
                profile,
                "currency",
                None,
            ),
            portfolio_weight,
        )

        if qt in SPECIALIST_TYPES:
            warnings.append(
                f"{symbol}: specialist pricing "
                "and risk model required."
            )

    # =========================
    # BUILD REPORT
    # =========================

    breakdowns = {}

    for dimension, buckets in accum.items():

        percentages = {
            key: round(value * 100, 8)
            for key, value in buckets.items()
            if value > 1e-12
        }

        classified = sum(
            value
            for key, value in buckets.items()
            if key != UNKNOWN
        ) * 100

        unverified = (
            buckets.get(UNKNOWN, 0.0) * 100
        )

        breakdowns[dimension] = (
            ExposureBreakdown(
                dimension=dimension,
                percentages=percentages,
                classified_pct=round(
                    classified,
                    6,
                ),
                unverified_pct=round(
                    unverified,
                    6,
                ),
                basis=BASIS[dimension],
            )
        )

    return PortfolioExposureReport(
        holdings_pct={
            symbol: round(weight * 100, 6)
            for symbol, weight in weights.items()
        },

        breakdowns=breakdowns,

        warnings=tuple(
            dict.fromkeys(warnings)
        ),
    )


# =========================
# TERMINAL INTERFACE
# =========================

def main():

    from .resolver import resolve_instrument
    from .fund_intelligence import inspect_fund

    parser = argparse.ArgumentParser(
        description=(
            "Build a portfolio exposure report."
        )
    )

    parser.add_argument(
        "positions",
        nargs="+",
        help=(
            "SYMBOL:WEIGHT_PERCENT, "
            "e.g. AAPL:30 SPY:70"
        ),
    )

    args = parser.parse_args()

    weights = {}

    for pair in args.positions:

        try:
            symbol, number = pair.rsplit(
                ":",
                1,
            )

            symbol = symbol.strip().upper()

            if symbol in weights:
                raise ValueError(
                    "Duplicate ticker"
                )

            weights[symbol] = (
                float(number) / 100
            )

        except (ValueError, TypeError) as exc:

            parser.error(
                f"Invalid position '{pair}': {exc}"
            )

    profiles = {
        symbol: resolve_instrument(symbol)
        for symbol in weights
    }

    funds = {}

    for symbol, profile in profiles.items():

        if (
            profile.quote_type in FUND_TYPES
            and profile.status == "classified"
        ):

            funds[symbol] = inspect_fund(
                symbol,
                profile.quote_type,
            )

    report = build_portfolio_exposures(
        weights,
        profiles,
        funds,
    )

    print(
        json.dumps(
            asdict(report),
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
