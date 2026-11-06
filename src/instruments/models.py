
"""Data contracts for instrument identification."""

from dataclasses import dataclass


@dataclass(frozen=True)
class InstrumentProfile:
    requested_symbol: str
    symbol: str

    name: str | None

    instrument_type: str
    asset_class: str
    quote_type: str | None

    exchange: str | None
    currency: str | None

    issuer_country: str | None
    sector: str | None
    industry: str | None

    isin: str | None
    underlying_symbol: str | None

    status: str
    source: str

    warnings: tuple[str, ...] = ()
