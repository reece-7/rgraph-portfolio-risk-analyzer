
from src.data_loader import download_price_data
from src.fx_conversion import convert_prices_to_base

prices = download_price_data(
    tickers=["AAPL", "ENI.MI"],
    start_date="2026-06-01",
    end_date="2026-10-30",
)

print("\nORIGINAL PRICES")
print(prices.tail())

result = convert_prices_to_base(
    prices=prices,
    quote_currencies={
        "AAPL": "USD",
        "ENI.MI": "EUR",
    },
    base_currency="USD",
)

print("\nCONVERTED PRICES (USD)")
print(result.prices.tail())

print("\nFX SOURCES")
print(result.sources)

print("\nWARNINGS")
print(result.warnings)
