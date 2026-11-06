
"""Read-only Global Risk workspace for rGraph Next."""

from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from src.analytics_engine_v2 import run_analytics_engine_v2
from src.global_portfolio_data import specs_from_registry
from src.instruments.registry import build_instrument_registry


# ==========================================
# INITIAL VERIFIED CALENDAR CONFIGURATION
# ==========================================

# XNYS is used as a regular-session calendar
# proxy for listed US equities and ETFs.
# It does not prove the instrument's exchange.

CALENDARS_V2 = {
    "SPY": "XNYS",
    "QQQ": "XNYS",
    "TLT": "XNYS",
    "GLD": "XNYS",
    "AAPL": "XNYS",
    "MSFT": "XNYS",
    "NVDA": "XNYS",
    "AMZN": "XNYS",
    "META": "XNYS",
    "GOOG": "XNYS",
    "GOOGL": "XNYS",
    "TSLA": "XNYS",
    "ENI.MI": "XMIL",
    "UCG.MI": "XMIL",
    "ISP.MI": "XMIL",
    "7203.T": "XTKS",
    "0700.HK": "XHKG",
    "SHEL.L": "XLON",
}


# ==========================================
# DATA ENGINE
# ==========================================

@st.cache_data(
    ttl=3600,
    max_entries=4,
    show_spinner=False,
)
def get_global_risk_v2(
    tickers: tuple[str, ...],
    weights_items: tuple[tuple[str, float], ...],
    benchmark_ticker: str,
    start_date: str,
    end_date: str | None,
    base_currency: str,
    initial_value: float,
    annual_risk_free_rate: float,
):

    symbols = tuple(
        dict.fromkeys(
            str(symbol).strip().upper()
            for symbol in (
                *tickers,
                benchmark_ticker,
            )
        )
    )

    unknown = [
        symbol
        for symbol in symbols
        if symbol not in CALENDARS_V2
    ]

    if unknown:
        raise ValueError(
            "Market calendar not yet verified for: "
            + ", ".join(unknown)
            + ". Add a verified calendar mapping "
            "to CALENDARS_V2."
        )

    registry = build_instrument_registry(
        list(symbols),
        include_funds=False,
        include_figi=False,
    )

    instruments = specs_from_registry(
        registry,
        {
            symbol: CALENDARS_V2[symbol]
            for symbol in symbols
        },
    )

    return run_analytics_engine_v2(
        instruments=instruments,
        weights=dict(weights_items),
        start_date=start_date,
        end_date=end_date,
        benchmark_symbol=benchmark_ticker,
        base_currency=base_currency,
        initial_value=initial_value,
        annual_risk_free_rate=annual_risk_free_rate,
        run_simulations=False,
        run_optimization=False,
        min_common_prices=61,
    )


# ==========================================
# DESIGN
# ==========================================

RISK_V2_CSS = """
<style>

.rg-riskv2-head {
    margin: 7px 0 24px;
}

.rg-riskv2-head h2 {
    color: #ECF4F8;
    font-size: clamp(1.6rem, 2.3vw, 2.2rem);
    font-weight: 720;
    line-height: 1.2;
    letter-spacing: -.045em;
    margin: 4px 0 8px;
}

.rg-riskv2-eyebrow {
    color: #35C7FF;
    letter-spacing: .14em;
    font-size: .68rem;
    font-weight: 750;
}

.rg-riskv2-sub {
    color: #9DB3C4;
    font-size: .85rem;
    line-height: 1.6;
    max-width: 860px;
}

.rg-riskv2-metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px 25px;
    margin: 16px 0 32px;
}

.rg-riskv2-metric {
    min-width: 0;
    padding: 6px 0 16px;
    border-bottom: 1px solid rgba(146,170,190,.20);
}

.rg-riskv2-metric span {
    display: block;
    color: #8EA6B9;
    font-size: .73rem;
    margin-bottom: 9px;
}

.rg-riskv2-metric strong {
    display: block;
    color: #E9F4F9;
    font-size: clamp(1.25rem, 1.65vw, 1.8rem);
    font-weight: 680;
    letter-spacing: -.04em;
    white-space: nowrap;
}

.rg-riskv2-blockhead {
    color: #EAF2F8;
    font-size: 1.11rem;
    font-weight: 700;
    letter-spacing: -.025em;
    margin: 12px 0 2px;
}

.rg-riskv2-caption {
    color: #8CA5B7;
    font-size: .76rem;
    line-height: 1.55;
    margin: 0 0 8px;
}

.rg-riskv2-note {
    color: #8EA6B9;
    font-size: .75rem;
    line-height: 1.65;
    margin: 5px 0 13px;
}

@media (max-width: 850px) {
    .rg-riskv2-metrics {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

</style>
"""


# ==========================================
# METRIC HELPERS
# ==========================================

def _metric_html(title, value):

    return (
        '<div class="rg-riskv2-metric">'
        f'<span>{escape(title)}</span>'
        f'<strong>{escape(value)}</strong>'
        '</div>'
    )


def _value(value, fmt):

    if pd.isna(value):
        return "—"

    return f"{value:{fmt}}"


# ==========================================
# PORTFOLIO / BENCHMARK CHART
# ==========================================

def _draw_performance(
    engine,
    initial_value,
    currency,
):

    prices = engine.data.base_prices
    risk = engine.risk
    benchmark = engine.data.benchmark_symbol

    # The portfolio value series begins
    # after the first price observation.

    beginning = pd.Series(
        [float(initial_value)],
        index=prices.index[:1],
    )

    portfolio = pd.concat([
        beginning,
        risk.portfolio_values,
    ])

    portfolio.name = "Portfolio"

    chart_data = pd.DataFrame({
        "Portfolio": portfolio,
    })

    benchmark_label = None

    if benchmark and benchmark in prices:

        benchmark_label = (
            f"{benchmark} benchmark"
        )

        benchmark_value = (
            prices[benchmark]
            / prices[benchmark].iloc[0]
            * initial_value
        )

        chart_data[
            benchmark_label
        ] = benchmark_value

    chart_data.index.name = "Date"

    long_data = (
        chart_data.reset_index()
        .melt(
            id_vars="Date",
            var_name="Series",
            value_name="Value",
        )
    )

    domain = ["Portfolio"]

    colors = ["#35C7FF"]

    if benchmark_label:
        domain.append(benchmark_label)
        colors.append("#2DD4BF")

    chart = (
        alt.Chart(long_data)
        .mark_line(strokeWidth=2.3)
        .encode(
            x=alt.X(
                "Date:T",
                title=None,
                axis=alt.Axis(grid=False),
            ),
            y=alt.Y(
                "Value:Q",
                title=f"Portfolio value ({currency})",
                scale=alt.Scale(zero=False),
            ),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(
                    domain=domain,
                    range=colors,
                ),
                legend=alt.Legend(
                    orient="top",
                    title=None,
                ),
            ),
            tooltip=[
                alt.Tooltip(
                    "Date:T",
                    title="Date",
                    format="%d %b %Y",
                ),
                alt.Tooltip(
                    "Series:N",
                    title="Series",
                ),
                alt.Tooltip(
                    "Value:Q",
                    title=currency,
                    format=",.2f",
                ),
            ],
        )
        .properties(height=320)
        .interactive(bind_y=False)
    )

    st.altair_chart(
        chart,
        use_container_width=True,
    )


# ==========================================
# MAIN DASHBOARD
# ==========================================

def render_global_risk_v2(
    engine,
    error=None,
    initial_value=10_000,
):

    st.html(RISK_V2_CSS)

    st.html(
        '<div class="rg-riskv2-head">'
        '<div class="rg-riskv2-eyebrow">'
        'ANALYTICS ENGINE V2'
        '</div>'
        '<h2>Global Risk</h2>'
        '<p class="rg-riskv2-sub">'
        'Historical performance and risk in a '
        'common reporting currency. '
        'The original dashboard sections '
        'still use the legacy engine.'
        '</p>'
        '</div>'
    )

    if engine is None:

        if error:
            st.warning(error)

        else:
            st.caption(
                "Run Analyze portfolio to "
                "calculate Global Risk."
            )

        return

    data = engine.data
    metrics = engine.risk.metrics

    currency = data.base_currency

    # ======================================
    # HISTORICAL PERFORMANCE
    # ======================================

    cards = [
        (
            "Final portfolio value",
            f"{_value(metrics.final_value, ',.2f')} "
            f"{currency}",
        ),
        (
            "Total return",
            _value(metrics.total_return, ".2%"),
        ),
        (
            "CAGR",
            _value(metrics.cagr, ".2%"),
        ),
        (
            "Annualized volatility",
            _value(
                metrics.annualized_volatility,
                ".2%",
            ),
        ),
        (
            "Sharpe ratio",
            _value(metrics.sharpe_ratio, ".2f"),
        ),
        (
            "Maximum drawdown",
            _value(metrics.max_drawdown, ".2%"),
        ),
        (
            "Historical VaR 95%",
            _value(
                metrics.historical_var_loss,
                ".2%",
            ),
        ),
        (
            "Expected shortfall 95%",
            _value(
                metrics.historical_expected_shortfall_loss,
                ".2%",
            ),
        ),
    ]

    st.html(
        '<div class="rg-riskv2-metrics">'
        + "".join(
            _metric_html(label, value)
            for label, value in cards
        )
        + '</div>'
    )

    # ======================================
    # WEALTH CHART
    # ======================================

    st.html(
        '<div class="rg-riskv2-blockhead">'
        'Historical wealth'
        '</div>'
        '<p class="rg-riskv2-caption">'
        'Constant target weights at every common '
        'observation; benchmark rebased to '
        'the same starting capital.'
        '</p>'
    )

    _draw_performance(
        engine,
        initial_value=initial_value,
        currency=currency,
    )

    # ======================================
    # BENCHMARK SENSITIVITY
    # ======================================

    st.html(
        '<div class="rg-riskv2-blockhead">'
        'Benchmark sensitivity'
        '</div>'
        '<p class="rg-riskv2-caption">'
        'Portfolio and benchmark returns '
        'measured in the same currency.'
        '</p>'
    )

    benchmark_metrics = [
        (
            "Beta",
            _value(metrics.beta, ".2f"),
        ),
        (
            "Correlation",
            _value(metrics.correlation, ".2f"),
        ),
        (
            "Tracking error",
            _value(metrics.tracking_error, ".2%"),
        ),
        (
            "Information ratio",
            _value(
                metrics.information_ratio,
                ".2f",
            ),
        ),
    ]

    st.html(
        '<div class="rg-riskv2-metrics">'
        + "".join(
            _metric_html(label, value)
            for label, value in benchmark_metrics
        )
        + '</div>'
    )

    # ======================================
    # METHODOLOGICAL DISCLOSURE
    # ======================================

    st.html(
        '<p class="rg-riskv2-note">'
        'Metrics use common observation dates. '
        'Global exchange closes are not synchronized '
        'to the same instant. Historical VaR and ES '
        'refer to an observation interval, not '
        'necessarily one trading day. '
        'XNYS is used as an initial US equity '
        'session-calendar proxy.'
        '</p>'
    )

    with st.expander(
        "Data quality & methodological notes",
        expanded=False,
    ):

        st.caption(
            f"Reporting currency: {currency} · "
            f"Observations: {metrics.observations} · "
            f"Shared price dates: "
            f"{data.quality.aligned_dates}"
        )

        for warning in engine.warnings:
            st.caption(f"• {warning}")
