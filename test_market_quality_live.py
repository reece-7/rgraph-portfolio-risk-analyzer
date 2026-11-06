
from src.market_data_quality import (
    download_unaligned_closes,
    assess_and_align_prices,
)

# ====================================
# DOWNLOAD ORIGINAL MARKET PRICES
# ====================================

prices = download_unaligned_closes(
    tickers=[
        "AAPL",
        "ENI.MI",
    ],
    start_date="2026-06-01",
    end_date="2026-10-30",
)

print("\nRAW PRICE DATA")
print(prices.tail())

# ====================================
# EXCHANGE CALENDARS
# ====================================

calendars = {
    "AAPL": "XNYS",
    "ENI.MI": "XMIL",
}

# ====================================
# DATA QUALITY
# ====================================

result = assess_and_align_prices(
    prices=prices,
    calendars=calendars,
)

print("\nDATA QUALITY")

for symbol, quality in (
    result.asset_quality.items()
):
    print(
        symbol,
        quality,
    )

print("\nALIGNED PRICES")
print(result.aligned_prices.tail())

print("\nDAILY RETURNS")
print(result.returns.tail())

print("\nWARNINGS")

for warning in result.warnings:
    print("-", warning)
