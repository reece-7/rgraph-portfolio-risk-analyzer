
"""Global market identification for rGraph.

Yahoo suffixes suggest a quotation market.
They are not verified exchange identifiers.
"""

from dataclasses import asdict, dataclass
from typing import Any
import argparse
import json
import re


# Yahoo suffix -> market, country, region

YAHOO_SUFFIX_MARKETS = {
    ".MI": ("Euronext Milan", "Italy", "Europe"),
    ".PA": ("Euronext Paris", "France", "Europe"),
    ".AS": ("Euronext Amsterdam", "Netherlands", "Europe"),
    ".BR": ("Euronext Brussels", "Belgium", "Europe"),
    ".LS": ("Euronext Lisbon", "Portugal", "Europe"),
    ".IR": ("Euronext Dublin", "Ireland", "Europe"),
    ".OL": ("Oslo Bors", "Norway", "Europe"),
    ".L": ("London Stock Exchange", "United Kingdom", "Europe"),
    ".DE": ("Xetra", "Germany", "Europe"),
    ".F": ("Frankfurt Stock Exchange", "Germany", "Europe"),
    ".SW": ("SIX Swiss Exchange", "Switzerland", "Europe"),
    ".MC": ("Madrid Stock Exchange", "Spain", "Europe"),
    ".ST": ("Nasdaq Stockholm", "Sweden", "Europe"),
    ".CO": ("Nasdaq Copenhagen", "Denmark", "Europe"),
    ".HE": ("Nasdaq Helsinki", "Finland", "Europe"),
    ".WA": ("Warsaw Stock Exchange", "Poland", "Europe"),

    ".SS": ("Shanghai Stock Exchange", "China", "Asia"),
    ".SZ": ("Shenzhen Stock Exchange", "China", "Asia"),
    ".HK": ("Hong Kong Stock Exchange", "Hong Kong", "Asia"),
    ".T": ("Tokyo Stock Exchange", "Japan", "Asia"),
    ".NS": ("National Stock Exchange of India", "India", "Asia"),
    ".BO": ("Bombay Stock Exchange", "India", "Asia"),
    ".KS": ("Korea Exchange - KOSPI", "South Korea", "Asia"),
    ".KQ": ("Korea Exchange - KOSDAQ", "South Korea", "Asia"),
    ".TW": ("Taiwan Stock Exchange", "Taiwan", "Asia"),
    ".TWO": ("Taipei Exchange", "Taiwan", "Asia"),
    ".SI": ("Singapore Exchange", "Singapore", "Asia"),

    ".AX": ("Australian Securities Exchange", "Australia", "Oceania"),
    ".NZ": ("New Zealand Exchange", "New Zealand", "Oceania"),

    ".TO": ("Toronto Stock Exchange", "Canada", "North America"),
    ".V": ("TSX Venture Exchange", "Canada", "North America"),

    ".SA": ("B3 Sao Paulo", "Brazil", "South America"),
    ".SR": ("Saudi Exchange", "Saudi Arabia", "Middle East"),
    ".TA": ("Tel Aviv Stock Exchange", "Israel", "Middle East"),
    ".JO": ("Johannesburg Stock Exchange", "South Africa", "Africa"),
}


# =========================
# ISIN VALIDATION
# =========================

_ISIN_PATTERN = re.compile(
    r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$"
)


def is_valid_isin(value: str | None) -> bool:
    """
    Validate ISIN structure and check digit.

    A valid checksum does not prove
    that the instrument exists.
    """

    if not isinstance(value, str):
        return False

    code = value.strip().upper()

    if not _ISIN_PATTERN.fullmatch(code):
        return False

    expanded = "".join(
        str(ord(char) - 55)
        if char.isalpha()
        else char
        for char in code
    )

    checksum = 0

    for index, character in enumerate(
        reversed(expanded)
    ):
        digit = int(character)

        if index % 2 == 1:
            digit *= 2

        checksum += (
            digit // 10
            + digit % 10
        )

    return checksum % 10 == 0


# =========================
# MARKET IDENTITY MODEL
# =========================

@dataclass(frozen=True)
class MarketIdentity:

    symbol: str
    yahoo_suffix: str | None

    market_hint: str | None
    market_country: str | None
    region: str | None

    provider_exchange: str | None
    quote_currency: str | None

    isin: str | None
    isin_checksum_valid: bool | None

    venue_evidence: str
    warnings: tuple[str, ...]


# =========================
# MARKET IDENTIFICATION
# =========================

def identify_market(
    profile: Any,
) -> MarketIdentity:

    """
    Enrich a profile returned by
    Instrument Resolver.

    Does not assume a market is
    independently verified.
    """

    symbol = str(
        getattr(profile, "symbol", "")
        or ""
    ).strip().upper()

    if not symbol:
        raise ValueError(
            "Instrument profile has no symbol."
        )

    quote_type = str(
        getattr(profile, "quote_type", "")
        or ""
    ).upper()

    # Special Yahoo symbol namespaces
    # do not identify a stock exchange.

    special = (
        symbol.startswith("^")
        or symbol.endswith("=X")
        or symbol.endswith("=F")
    )

    suffix = None
    market_data = None

    if not special and "." in symbol:

        candidate = (
            "."
            + symbol.rsplit(".", 1)[1]
        )

        if candidate in YAHOO_SUFFIX_MARKETS:

            suffix = candidate

            market_data = (
                YAHOO_SUFFIX_MARKETS[
                    candidate
                ]
            )

    provider_exchange = (
        getattr(profile, "exchange", None)
        or None
    )

    currency = (
        getattr(profile, "currency", None)
        or None
    )

    raw_isin = getattr(
        profile,
        "isin",
        None,
    )

    isin = (
        str(raw_isin).strip().upper()
        if raw_isin
        else None
    )

    isin_ok = (
        is_valid_isin(isin)
        if isin
        else None
    )

    warnings = []

    # =========================
    # EVIDENCE QUALITY
    # =========================

    if market_data:

        evidence = "yahoo_suffix_hint"

        warnings.append(
            "Market inferred from Yahoo suffix; "
            "verify the actual trading venue."
        )

    elif provider_exchange:

        evidence = "provider_exchange_only"

        warnings.append(
            "Exchange reported by provider, "
            "not independently reconciled "
            "to an official MIC."
        )

    else:

        evidence = "unresolved"

        warnings.append(
            "Trading venue could not "
            "be established."
        )

    if isin and not isin_ok:

        warnings.append(
            "ISIN format or check digit "
            "is invalid."
        )

    if isin and isin_ok:

        warnings.append(
            "Valid ISIN checksum does not "
            "verify instrument existence "
            "or listing identity."
        )

    if quote_type in {
        "CURRENCY",
        "CRYPTOCURRENCY",
        "FUTURE",
        "OPTION",
        "INDEX",
    }:

        warnings.append(
            "Symbol and quote type alone "
            "do not identify a specific "
            "tradable contract or venue."
        )

    # =========================
    # STANDARDIZED RESULT
    # =========================

    return MarketIdentity(

        symbol=symbol,
        yahoo_suffix=suffix,

        market_hint=(
            market_data[0]
            if market_data
            else None
        ),

        market_country=(
            market_data[1]
            if market_data
            else None
        ),

        region=(
            market_data[2]
            if market_data
            else None
        ),

        provider_exchange=(
            str(provider_exchange)
            if provider_exchange
            else None
        ),

        quote_currency=(
            str(currency).upper()
            if currency
            else None
        ),

        isin=isin,
        isin_checksum_valid=isin_ok,

        venue_evidence=evidence,

        warnings=tuple(warnings),
    )


# =========================
# TERMINAL INTERFACE
# =========================

def main():

    from .resolver import resolve_instrument

    parser = argparse.ArgumentParser(
        description=(
            "Inspect global market identities."
        )
    )

    parser.add_argument(
        "symbols",
        nargs="+",
    )

    arguments = parser.parse_args()

    for symbol in arguments.symbols:

        profile = resolve_instrument(
            symbol
        )

        identity = identify_market(
            profile
        )

        print(
            json.dumps(
                asdict(identity),
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
