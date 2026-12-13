
"""Complete live test of rGraph Analytics Engine v2."""

from src.instruments.registry import build_instrument_registry

from src.global_portfolio_data import specs_from_registry

from src.analytics_engine_v2 import run_analytics_engine_v2


# ==========================================
# 1. IDENTIFY THE PORTFOLIO
# ==========================================

symbols = [
    "AAPL",
    "ENI.MI",
    "SPY",
]

registry = build_instrument_registry(
    symbols,
    include_funds=False,
    include_figi=False,
)

# Explicitly verified trading calendars.
calendars = {
    "AAPL": "XNYS",
    "ENI.MI": "XMIL",
    "SPY": "XNYS",
}

instruments = specs_from_registry(
    registry,
    calendars,
)


# ==========================================
# 2. RUN UNIFIED ANALYTICS
# ==========================================

engine = run_analytics_engine_v2(
    instruments=instruments,

    weights={
        "AAPL": 0.50,
        "ENI.MI": 0.50,
    },

    benchmark_symbol="SPY",

    start_date="2026-01-01",
    end_date="2026-10-30",

    base_currency="EUR",
    initial_value=10_000,

    annual_risk_free_rate=0.02,
    confidence_level=0.95,

    n_simulations=1_000,
    horizon_observations=60,

    block_size=5,
    frontier_points=20,
)


# ==========================================
# 3. EXECUTION STATUS
# ==========================================

print("\n" + "=" * 55)
print("rGRAPH ANALYTICS ENGINE V2")
print("=" * 55)

print("\nEXECUTION STATUS")

for stage, status in engine.stages.items():
    print(f"{stage}: {status}")


# ==========================================
# 4. HISTORICAL RISK
# ==========================================

risk = engine.risk.metrics

print("\nHISTORICAL PERFORMANCE")

print(f"Base currency: {engine.data.base_currency}")
print(f"Final value: {risk.final_value:,.2f}")
print(f"Total return: {risk.total_return:.2%}")
print(f"CAGR: {risk.cagr:.2%}")
print(f"Volatility: {risk.annualized_volatility:.2%}")
print(f"Sharpe: {risk.sharpe_ratio:.3f}")
print(f"Maximum drawdown: {risk.max_drawdown:.2%}")
print(f"Historical VaR: {risk.historical_var_loss:.2%}")
print(f"Historical ES: {risk.historical_expected_shortfall_loss:.2%}")
print(f"Beta vs SPY: {risk.beta:.3f}")


# ==========================================
# 5. MONTE CARLO
# ==========================================

if engine.monte_carlo is not None:

    print("\nMONTE CARLO COMPARISON")

    for method in (
        engine.monte_carlo.gaussian_log_returns,
        engine.monte_carlo.block_bootstrap,
    ):

        print(f"\n{method.label}")
        print(
            f"Mean final value: "
            f"{method.risk.mean_final_value:,.2f}"
        )
        print(
            f"Probability of loss: "
            f"{method.risk.probability_of_loss:.2%}"
        )
        print(
            f"Horizon VaR: "
            f"{method.risk.var_loss:.2%}"
        )
        print(
            f"Horizon ES: "
            f"{method.risk.expected_shortfall_loss:.2%}"
        )


# ==========================================
# 6. OPTIMIZATION
# ==========================================

if engine.optimization is not None:

    print("\nOPTIMIZED PORTFOLIOS")

    for portfolio in (
        engine.optimization.minimum_variance,
        engine.optimization.maximum_sharpe,
        engine.optimization.risk_parity,
    ):

        print(f"\n{portfolio.name}")

        for symbol, weight in portfolio.weights.items():
            print(f"  {symbol}: {weight:.2%}")

        print(
            f"  Volatility: "
            f"{portfolio.annualized_volatility:.2%}"
        )

    print(
        "\nEfficient frontier points:",
        len(engine.optimization.efficient_frontier),
    )


# ==========================================
# 7. ERRORS AND WARNINGS
# ==========================================

print("\nMODEL ERRORS")

if engine.errors:

    for stage, message in engine.errors.items():
        print(f"{stage}: {message}")

else:
    print("None")

print("\nWARNINGS")

for warning in engine.warnings[:10]:
    print("-", warning)

if len(engine.warnings) > 10:
    print(
        f"...and {len(engine.warnings) - 10} "
        "additional warnings."
    )
