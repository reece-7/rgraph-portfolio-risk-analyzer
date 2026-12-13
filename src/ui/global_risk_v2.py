
"""Read-only Global Risk workspace for rGraph Next."""

from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from src.analytics_engine_v2 import run_analytics_engine_v2
from src.global_portfolio_data import specs_from_registry
from src.instruments.registry import build_instrument_registry

from math import isfinite

from src.ui.charts import apply_rgraph_chart_style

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
        max_fx_age_days=4,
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

def render_historical_wealth(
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

def render_risk_contributions(engine, weights):
    tickers = list(engine.data.portfolio_symbols)
    if not weights or not tickers:
        st.caption("Risk contributions are unavailable for this analysis.")
        return

    position_weights = pd.Series(weights, dtype=float).reindex(tickers)
    if position_weights.isna().any():
        st.caption("Saved weights are missing for one or more holdings.")
        return

    returns = engine.data.base_returns.loc[:, tickers]
    covariance = returns.cov()
    marginal_risk = covariance.dot(position_weights)
    variance = float(position_weights.dot(marginal_risk))

    if not isfinite(variance) or variance <= 0:
        st.caption("Risk contributions require positive portfolio variance.")
        return

    risk_share = position_weights.mul(marginal_risk).div(variance)
    chart_data = pd.DataFrame({
        "Ticker": tickers,
        "Weight": position_weights.to_numpy(),
        "RiskShare": risk_share.to_numpy(),
    }).sort_values("RiskShare", ascending=False)

    base = alt.Chart(chart_data).encode(
        y=alt.Y(
            "Ticker:N",
            title=None,
            sort=chart_data["Ticker"].tolist(),
        ),
        tooltip=[
            alt.Tooltip("Ticker:N", title="Holding"),
            alt.Tooltip("RiskShare:Q", title="Share of risk", format="+.1%"),
            alt.Tooltip("Weight:Q", title="Capital weight", format=".1%"),
        ],
    )

    axis = alt.Axis(format=".0%")
    bars = base.mark_bar(size=13, cornerRadiusEnd=3).encode(
        x=alt.X("RiskShare:Q", title="Portfolio share", axis=axis),
        color=alt.condition(
            alt.datum.RiskShare < 0,
            alt.value("#B99AB6"),
            alt.value("#35C7FF"),
        ),
    )
    dots = base.mark_circle(
        size=75,
        color="#0F1D2E",
        stroke="#EAF2F8",
        strokeWidth=1.6,
        opacity=1,
    ).encode(
        x=alt.X("Weight:Q", title="Portfolio share", axis=axis),
    )

    zero = alt.Chart(pd.DataFrame({"Zero": [0]})).mark_rule(
        color="#627D93",
        opacity=.55,
    ).encode(x="Zero:Q")

    chart = (zero + bars + dots).properties(
        height=max(128, 27 * len(chart_data)),
    )
    st.altair_chart(
        apply_rgraph_chart_style(chart),
        width="stretch",
        theme=None,
    )

def render_holding_correlations(engine):
    data = engine.data
    holdings = list(data.portfolio_symbols)
    if len(holdings) < 2:
        return

    returns = data.base_returns.loc[:, holdings]
    correlations = returns.corr(method="pearson")

    pairs = []
    for row_index, holding in enumerate(holdings[1:], start=1):
        for other in holdings[:row_index]:
            value = correlations.at[holding, other]
            if pd.notna(value):
                pairs.append({
                    "Holding": holding,
                    "Paired with": other,
                    "Correlation": value,
                })

    if not pairs:
        return

    chart_data = pd.DataFrame(pairs)
    base = alt.Chart(chart_data).encode(
        x=alt.X(
            "Paired with:N",
            title=None,
            sort=holdings[:-1],
            scale=alt.Scale(domain=holdings[:-1], paddingInner=0.08),
            axis=alt.Axis(
                orient="top", labelAngle=0, labelLimit=75,
                labelOverlap="greedy", ticks=False, domain=False,
            ),
        ),
        y=alt.Y(
            "Holding:N",
            title=None,
            sort=holdings[1:],
            scale=alt.Scale(domain=holdings[1:], paddingInner=0.08),
            axis=alt.Axis(ticks=False, domain=False),
        ),
        tooltip=[
            alt.Tooltip("Holding:N"),
            alt.Tooltip("Paired with:N"),
            alt.Tooltip("Correlation:Q", format=".2f"),
        ],
    )

    chart = base.mark_rect(cornerRadius=4).encode(
        color=alt.Color(
            "Correlation:Q",
            scale=alt.Scale(
                domain=[-1, 0, 1],
                range=["#694873", "#152637", "#266577"],
            ),
            legend=alt.Legend(
                orient="bottom",
                title="Correlation",
                values=[-1, -0.5, 0, 0.5, 1],
            ),
        ),
    )
    if len(holdings) <= 12:
        chart += base.mark_text(
            font="Manrope",
            fontSize=12,
            fontWeight=700,
            color="#EDF5FA",
        ).encode(text=alt.Text("Correlation:Q", format=".2f"))

    side = len(holdings) - 1
    chart = apply_rgraph_chart_style(
        chart.properties(
            width=min(680, max(180, 130 * side)),
            height=min(540, max(54, 52 * side)),
        )
    )

    st.html(
        '<div class="rg-riskv2-blockhead">Holding correlations</div>'
        '<p class="rg-riskv2-caption">'
        f'Co-movement of historical returns in {data.base_currency}, '
        'measured on shared observation dates.'
        '</p>'
    )
    st.altair_chart(chart, width="stretch", theme=None)

def _build_risk_contribution_chart(engine, setup_df):
    if setup_df is None:
        return None

    holdings = list(engine.data.portfolio_symbols)
    weights = setup_df.set_index("Ticker")["Weight (%)"].reindex(holdings).div(100)
    portfolio_returns = engine.risk.portfolio_returns
    variance = portfolio_returns.var()

    if weights.isna().any() or not variance > 0:
        return None

    returns = engine.data.base_returns.loc[portfolio_returns.index, holdings]
    reconstructed = returns.mul(weights, axis="columns").sum(axis="columns")
    if reconstructed.sub(portfolio_returns).abs().gt(1e-8).any():
        return None

    risk_share = (
        returns.apply(lambda series: series.cov(portfolio_returns))
        .mul(weights)
        .div(variance)
    )
    chart_data = pd.DataFrame({
        "Holding": holdings,
        "Risk share": risk_share.to_numpy(),
        "Capital weight": weights.to_numpy(),
    }).sort_values("Risk share", ascending=False)

    base = alt.Chart(chart_data).encode(
        y=alt.Y("Holding:N", title=None, sort=chart_data["Holding"].tolist()),
        tooltip=[
            alt.Tooltip("Holding:N"),
            alt.Tooltip("Risk share:Q", title="Risk contribution", format=".2%"),
            alt.Tooltip("Capital weight:Q", format=".2%"),
        ],
    )
    axis = alt.Axis(format=".0%")
    bars = base.mark_bar(size=16, cornerRadiusEnd=3).encode(
        x=alt.X("Risk share:Q", title="Share of risk or capital", axis=axis),
        color=alt.condition(
            alt.datum["Risk share"] < 0,
            alt.value("#B8A0E9"),
            alt.value("#35C7FF"),
        ),
    )
    dots = base.mark_point(
        filled=True,
        fill="#0B1421",
        stroke="#EDF5FA",
        strokeWidth=1.5,
        size=65,
    ).encode(
        x=alt.X("Capital weight:Q", title="Share of risk or capital", axis=axis),
    )
    zero = alt.Chart(pd.DataFrame({"Zero": [0]})).mark_rule(
        color="#58758B",
    ).encode(x="Zero:Q")

    return apply_rgraph_chart_style(
        (zero + bars + dots).properties(height=max(160, 34 * len(holdings)))
    )


def _render_risk_volatility_history(engine):
    risk = engine.risk
    returns = risk.portfolio_returns.to_frame("Portfolio")
    window = 63 if len(returns) >= 84 else 21

    if len(returns) <= window:
        return

    if risk.benchmark_returns is not None:
        label = f"{engine.data.benchmark_symbol or 'Market'} benchmark"
        returns[label] = risk.benchmark_returns.reindex(returns.index)

    volatility = returns.rolling(window).std().mul(
        risk.metrics.observations_per_year ** 0.5
    )
    chart_data = (
        volatility.rename_axis("Date")
        .reset_index()
        .melt(id_vars="Date", var_name="Series", value_name="Volatility")
        .dropna(subset=["Volatility"])
    )

    chart = alt.Chart(chart_data).mark_line(strokeWidth=2.2).encode(
        x=alt.X(
            "Date:T",
            title=None,
            scale=alt.Scale(nice=False, padding=4),
            axis=alt.Axis(format="%b %Y", labelAngle=0, tickCount=8),
        ),
        y=alt.Y(
            "Volatility:Q",
            title="Annualized volatility",
            scale=alt.Scale(zero=True),
            axis=alt.Axis(format=".0%"),
        ),
        color=alt.Color(
            "Series:N",
            title=None,
            scale=alt.Scale(
                domain=returns.columns.tolist(),
                range=["#35C7FF", "#D6AD77"][:len(returns.columns)],
            ),
        ),
        tooltip=[
            alt.Tooltip("Date:T", format="%d %b %Y"),
            alt.Tooltip("Series:N", title=None),
            alt.Tooltip("Volatility:Q", format=".2%"),
        ],
    ).properties(height=280)

    st.html(
        '<div class="rg-riskv2-blockhead">Rolling volatility</div>'
        '<p class="rg-riskv2-caption">'
        f'Annualized volatility of {engine.data.base_currency} returns '
        f'over the latest {window} shared observations at each date.'
        '</p>'
    )
    st.altair_chart(apply_rgraph_chart_style(chart), width="stretch", theme=None)


def _render_risk_data_quality(engine):
    data = engine.data
    notes = []
    fx_groups = {}
    asynchronous_closes = False
    close_note_prefixes = (
        "Different exchanges close at different UTC times",
        "Daily dates from different exchanges",
        "Same-date exchange closes can be asynchronous",
    )

    for warning in dict.fromkeys(engine.warnings):
        ticker, separator, detail = warning.partition(": ")
        if separator and detail.startswith("used previous FX closes up to "):
            fx_groups.setdefault(detail, []).append(ticker)
        elif warning.startswith(close_note_prefixes):
            asynchronous_closes = True
        else:
            notes.append(warning.replace("OBSERVATION", "observation"))

    grouped_fx = [
        f"{', '.join(tickers)} {detail}"
        for detail, tickers in fx_groups.items()
    ]
    if asynchronous_closes:
        notes.insert(
            0,
            "Prices with the same date can have different closing times. "
            "Correlation and beta estimates reflect this timing.",
        )

    mapped_symbols = (*data.portfolio_symbols, data.benchmark_symbol)
    if any(CALENDARS_V2.get(symbol) == "XNYS" for symbol in mapped_symbols):
        notes.append("XNYS is the trading-calendar proxy for mapped US instruments.")

    with st.expander("Data quality & methodology"):
        st.html(
            '<p class="rg-riskv2-note">'
            f'<strong>{escape(data.base_currency)}</strong> · '
            f'{engine.risk.metrics.observations:,} return observations · '
            f'{data.quality.aligned_dates:,} shared price dates'
            '</p>'
            '<ul class="rg-riskv2-note" '
            'style="padding-left:1.2rem;display:grid;gap:.45rem;">'
            + "".join(f"<li>{escape(note)}</li>" for note in grouped_fx + notes)
            + '</ul>'
        )


def render_global_risk_v2(
    engine,
    error=None,
    initial_value=10_000,
    *,
    setup_df=None,
):
    st.html(RISK_V2_CSS)
    st.html(
        '<div class="rg-riskv2-head">'
        '<h2>Global Risk</h2>'
        '<p class="rg-riskv2-sub">'
        'Historical volatility, diversification and benchmark sensitivity.'
        '</p>'
        '</div>'
    )

    if engine is None:
        st.html(
            '<p class="rg-riskv2-note">'
            'Run Analyze portfolio to refresh the risk analysis.'
            '</p>'
        )
        if error:
            with st.expander("Analysis details"):
                st.html(f'<p class="rg-riskv2-note">{escape(str(error))}</p>')
        return

    _render_risk_volatility_history(engine)

    contribution_chart = _build_risk_contribution_chart(engine, setup_df)
    data = engine.data
    moving_holdings = (
        data.base_returns.loc[:, list(data.portfolio_symbols)]
        .nunique()
        .gt(1)
        .sum()
    )

    if contribution_chart is not None and moving_holdings >= 2:
        contribution_area, correlation_area = st.columns([1.2, 1], gap="medium")
    else:
        contribution_area, correlation_area = st.container(), st.container()

    with contribution_area:
        if contribution_chart is not None:
            st.html(
                '<div class="rg-riskv2-blockhead">Risk contribution by holding</div>'
                '<p class="rg-riskv2-caption">'
                'Bars show contributions to portfolio volatility. '
                'Dots show capital weights.'
                '</p>'
            )
            st.altair_chart(contribution_chart, width="stretch", theme=None)
        else:
            st.html(
                '<p class="rg-riskv2-note">'
                'Risk contribution is unavailable for these saved results.'
                '</p>'
            )

    with correlation_area:
        render_holding_correlations(engine)

    if data.benchmark_symbol:
        metrics = engine.risk.metrics
        benchmark_metrics = [
            ("Beta", _value(metrics.beta, ".2f")),
            ("Correlation", _value(metrics.correlation, ".2f")),
            ("Tracking error", _value(metrics.tracking_error, ".2%")),
            ("Information ratio", _value(metrics.information_ratio, ".2f")),
        ]
        st.html(
            '<div class="rg-riskv2-blockhead">Benchmark sensitivity</div>'
            '<p class="rg-riskv2-caption">'
            f'Portfolio and {escape(data.benchmark_symbol)} returns '
            f'measured in {escape(data.base_currency)}.'
            '</p>'
            '<div class="rg-riskv2-metrics">'
            + "".join(_metric_html(label, value) for label, value in benchmark_metrics)
            + '</div>'
        )

    _render_risk_data_quality(engine)