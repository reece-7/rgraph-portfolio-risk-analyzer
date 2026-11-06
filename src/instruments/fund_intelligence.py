
"""Fund holdings metadata with explicit coverage and no fabricated exposures."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from math import isfinite
from typing import Mapping
import argparse
import json


ASSET_LABELS = {
    "stockPosition": "Equities",
    "bondPosition": "Bonds",
    "cashPosition": "Cash",
    "preferredPosition": "Preferred securities",
    "convertiblePosition": "Convertible securities",
    "otherPosition": "Other assets",
}


@dataclass(frozen=True)
class FundHolding:
    symbol: str
    name: str
    weight: float


@dataclass(frozen=True)
class FundSnapshot:
    symbol: str

    asset_classes: dict[str, float]
    sectors: dict[str, float]
    top_holdings: tuple[FundHolding, ...]

    asset_class_coverage: float
    sector_coverage: float
    top_holdings_coverage: float

    source: str
    warnings: tuple[str, ...]


# ==========================================
# YAHOO FUND DATA PROVIDER
# ==========================================

class YahooFundProvider:

    name = "Yahoo Finance via yfinance"

    def fetch(self, symbol: str) -> dict:

        import yfinance as yf

        fund = yf.Ticker(symbol).funds_data

        result = {"errors": {}}

        fields = (
            "asset_classes",
            "sector_weightings",
            "top_holdings",
        )

        for field in fields:

            try:
                value = getattr(fund, field)

                if (
                    field == "top_holdings"
                    and hasattr(value, "reset_index")
                ):
                    value = (
                        value.reset_index()
                        .to_dict(orient="records")
                    )

                result[field] = value

            except Exception as exc:

                result[field] = None

                result["errors"][field] = (
                    f"{type(exc).__name__}: {exc}"
                )

        return result


# ==========================================
# WEIGHT VALIDATION
# ==========================================

def _normalize_weights(raw, field, warnings):
    """
    Convert source weights to fractions.

    Do not rescale incomplete holdings to 100%.
    """

    if not isinstance(raw, Mapping):
        warnings.append(
            f"{field}: unavailable"
        )
        return {}

    values = {}

    for label, raw_value in raw.items():

        if raw_value is None:
            continue

        try:
            number = float(raw_value)

        except (TypeError, ValueError):
            warnings.append(
                f"{field}: invalid value for {label}"
            )
            continue

        if (
            not isfinite(number)
            or number < 0
        ):
            warnings.append(
                f"{field}: invalid value for {label}"
            )
            continue

        if number > 0:
            values[str(label)] = number

    if not values:
        warnings.append(
            f"{field}: no valid weights"
        )
        return {}

    # Distinguish ordinary percentages from fractions.
    # Ambiguous leveraged exposures are not guessed.

    if max(values.values()) > 2:

        values = {
            label: value / 100
            for label, value in values.items()
        }

    elif max(values.values()) > 1:

        warnings.append(
            f"{field}: ambiguous value above 100%; "
            "ignoring data"
        )
        return {}

    total = sum(values.values())

    if total > 1.02:
        warnings.append(
            f"{field}: weights exceed 102%; "
            "ignoring data"
        )
        return {}

    if 1 < total <= 1.02:

        warnings.append(
            f"{field}: minor rounding excess adjusted"
        )

        values = {
            label: value / total
            for label, value in values.items()
        }

    return values


# ==========================================
# FUND INTELLIGENCE
# ==========================================

def inspect_fund(
    symbol,
    quote_type,
    provider=None,
):
    """
    Retrieve and validate ETF / mutual fund
    composition.

    quote_type must come from Instrument Resolver.
    """

    normalized = str(symbol).strip().upper()

    if (
        not normalized
        or any(
            char.isspace()
            for char in normalized
        )
    ):
        raise ValueError(
            "Enter one valid ticker without spaces."
        )

    if str(quote_type).upper() not in {
        "ETF",
        "MUTUALFUND",
    }:
        raise ValueError(
            "Fund Intelligence currently supports "
            "ETF and MUTUALFUND only."
        )

    provider = (
        provider
        if provider is not None
        else YahooFundProvider()
    )

    warnings = []

    try:
        raw = provider.fetch(normalized)

    except Exception as exc:

        raw = {}

        warnings.append(
            f"Provider unavailable: "
            f"{type(exc).__name__}: {exc}"
        )

    if not isinstance(raw, Mapping):

        raw = {}

        warnings.append(
            "Provider returned an invalid response"
        )

    for field, error in (
        raw.get("errors") or {}
    ).items():

        warnings.append(
            f"{field}: {error}"
        )

    # Asset classes

    asset_raw = _normalize_weights(
        raw.get("asset_classes"),
        "asset classes",
        warnings,
    )

    asset_weights = defaultdict(float)

    for key, value in asset_raw.items():

        label = ASSET_LABELS.get(
            key,
            key,
        )

        asset_weights[label] += value

    # Sectors

    sector_weights = _normalize_weights(
        raw.get("sector_weightings"),
        "sectors",
        warnings,
    )

    # Top holdings

    holdings = []

    top_raw = raw.get("top_holdings")

    if isinstance(top_raw, list):

        for row in top_raw:

            if not isinstance(row, Mapping):
                continue

            holding_name = str(
                row.get("Name")
                or row.get("name")
                or ""
            )

            holding_symbol = str(
                row.get("Symbol")
                or row.get("symbol")
                or ""
            )

            raw_weight = row.get(
                "Holding Percent",
                row.get("weight"),
            )

            if raw_weight is None:
                continue

            try:
                fraction = float(raw_weight)

            except (ValueError, TypeError):
                continue

            if (
                not isfinite(fraction)
                or fraction <= 0
            ):
                continue

            if fraction > 1:
                fraction /= 100

            if 0 < fraction <= 1:

                holdings.append(
                    FundHolding(
                        symbol=holding_symbol,
                        name=holding_name,
                        weight=fraction,
                    )
                )

    else:
        warnings.append(
            "Top holdings unavailable"
        )

    holding_sum = sum(
        holding.weight
        for holding in holdings
    )

    if holding_sum > 1.02:

        holdings = []
        holding_sum = 0.0

        warnings.append(
            "Top holdings exceed 102%; "
            "ignoring breakdown"
        )

    return FundSnapshot(
        symbol=normalized,

        asset_classes=dict(
            asset_weights
        ),

        sectors=sector_weights,

        top_holdings=tuple(
            holdings
        ),

        asset_class_coverage=sum(
            asset_weights.values()
        ),

        sector_coverage=sum(
            sector_weights.values()
        ),

        top_holdings_coverage=holding_sum,

        source=getattr(
            provider,
            "name",
            "Custom provider",
        ),

        warnings=tuple(warnings),
    )


# ==========================================
# PORTFOLIO EXPOSURE AGGREGATION
# ==========================================

def aggregate_fund_exposures(
    portfolio_weights,
    fund_snapshots,
    dimension="sectors",
):
    """
    Aggregate fund exposures using portfolio weights.

    Portfolio weights must sum to 1.

    Missing information stays in Unverified.
    Non-fund positions are not classified here yet.
    """

    if dimension not in {
        "sectors",
        "asset_classes",
    }:
        raise ValueError(
            "dimension must be sectors or asset_classes"
        )

    total_weight = sum(
        float(value)
        for value in portfolio_weights.values()
    )

    if abs(total_weight - 1) > 1e-6:
        raise ValueError(
            "Portfolio weights must sum to 1.0"
        )

    if any(
        not isfinite(float(w))
        or float(w) < 0
        for w in portfolio_weights.values()
    ):
        raise ValueError(
            "Portfolio weights must be "
            "finite and nonnegative"
        )

    result = defaultdict(float)

    for ticker, weight in (
        portfolio_weights.items()
    ):

        weight = float(weight)

        snapshot = fund_snapshots.get(
            ticker.upper()
        )

        if snapshot is None:

            result["Unverified"] += weight
            continue

        data = getattr(
            snapshot,
            dimension,
        )

        for name, fraction in data.items():

            result[name] += (
                weight * fraction
            )

        missing = max(
            0.0,
            1.0 - sum(data.values()),
        )

        result["Unverified"] += (
            weight * missing
        )

    return {
        name: round(value * 100, 6)
        for name, value in result.items()
        if value > 1e-9
    }


# ==========================================
# TERMINAL INTERFACE
# ==========================================

def main():

    from .resolver import resolve_instrument

    parser = argparse.ArgumentParser(
        description=(
            "Inspect ETF and mutual fund exposures"
        )
    )

    parser.add_argument(
        "symbols",
        nargs="+",
        help="ETF/mutual fund ticker symbols",
    )

    args = parser.parse_args()

    for symbol in args.symbols:

        profile = resolve_instrument(
            symbol
        )

        if profile.quote_type not in {
            "ETF",
            "MUTUALFUND",
        }:

            print(
                json.dumps(
                    {
                        "symbol": symbol,
                        "status": "skipped",
                        "reason": (
                            "Not verified as fund "
                            f"(quote_type={profile.quote_type})"
                        ),
                    },
                    indent=2,
                )
            )

            continue

        snapshot = inspect_fund(
            symbol,
            profile.quote_type,
        )

        print(
            json.dumps(
                asdict(snapshot),
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
