import altair as alt
import pandas as pd
import streamlit as st

from src.ui.charts import (
    apply_rgraph_chart_style,
    build_daily_returns_chart,
    build_drawdown_chart,
)
from src.ui.tables import render_financial_table

def to_series(data, name):
    """
    Converts a Series or one-column DataFrame
    into a clean pandas Series.
    """

    if isinstance(data, pd.DataFrame):
        if data.shape[1] != 1:
            raise ValueError(
                f"{name} must contain exactly one column."
            )

        series = data.iloc[:, 0].copy()

    else:
        series = pd.Series(data).copy()

    series = series.dropna()
    series.name = name

    return series


def format_percentage(value):
    """
    Formats a decimal value as a percentage.
    """

    if value is None or pd.isna(value):
        return "—"

    return f"{value * 100:.2f}%"


def render_performance_metric(
    label,
    value,
    detail,
    tone="neutral",
):
    """
    Builds one item in the performance metric strip.
    """

    return f"""
    <div class="rg-performance-metric">
        <span class="rg-performance-metric-label">
            {label}
        </span>

        <strong class="rg-performance-metric-value {tone}">
            {value}
        </strong>

        <span class="rg-performance-metric-detail">
            {detail}
        </span>
    </div>
    """


def render_chart_heading(
    eyebrow,
    title,
    description,
):
    """
    Renders a consistent heading above a chart.
    """

    st.html(
        f"""
        <div class="rg-chart-heading">
            <div>
                <span>{eyebrow}</span>
                <h3>{title}</h3>
            </div>

            <p>{description}</p>
        </div>
        """
    )


def build_performance_reading(
    sharpe_ratio,
    maximum_drawdown,
):
    """
    Creates a concise interpretation of risk-adjusted
    performance and historical downside.
    """

    if sharpe_ratio >= 1:
        sharpe_text = (
            "Risk-adjusted performance was historically strong."
        )

    elif sharpe_ratio >= 0.5:
        sharpe_text = (
            "Risk-adjusted performance was historically moderate."
        )

    else:
        sharpe_text = (
            "Historical returns provided limited compensation "
            "for the volatility experienced."
        )

    if maximum_drawdown <= -0.30:
        drawdown_text = (
            "The portfolio also experienced a material historical drawdown."
        )

    elif maximum_drawdown <= -0.15:
        drawdown_text = (
            "Historical downside was meaningful but not extreme."
        )

    else:
        drawdown_text = (
            "Historical peak-to-trough losses remained relatively contained."
        )

    return f"{sharpe_text} {drawdown_text}"


def build_monthly_calendar(returns):
    growth = 1 + returns
    monthly = growth.groupby(returns.index.to_period("M")).prod() - 1
    yearly = growth.groupby(returns.index.year).prod() - 1
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    periods = [*months, "Year"]

    chart_data = pd.concat(
        [
            pd.DataFrame({
                "Year": monthly.index.year.astype(str),
                "Period": [months[month - 1] for month in monthly.index.month],
                "Return": monthly.to_numpy(),
            }),
            pd.DataFrame({
                "Year": yearly.index.astype(str),
                "Period": "Year",
                "Return": yearly.to_numpy(),
            }),
        ],
        ignore_index=True,
    )
    chart_data["Label"] = chart_data["Return"].map(lambda value: f"{value:+.1%}")
    limit = max(0.01, float(monthly.abs().max()))

    base = alt.Chart(chart_data).encode(
        x=alt.X(
            "Period:O",
            title=None,
            sort=periods,
            scale=alt.Scale(domain=periods, paddingInner=0.07),
            axis=alt.Axis(orient="top", labelAngle=0, domain=False, ticks=False),
        ),
        y=alt.Y(
            "Year:O",
            title=None,
            sort="descending",
            axis=alt.Axis(domain=False, ticks=False),
        ),
        tooltip=[
            alt.Tooltip("Year:O"),
            alt.Tooltip("Period:O"),
            alt.Tooltip("Return:Q", format="+.2%"),
        ],
    )
    cells = base.mark_rect(cornerRadius=3).encode(
        color=alt.condition(
            alt.datum.Period == "Year",
            alt.value("#263C50"),
            alt.Color(
                "Return:Q",
                scale=alt.Scale(
                    domain=[-limit, 0, limit],
                    range=["#8E3E56", "#142637", "#266C5B"],
                ),
                legend=None,
            ),
        ),
    )
    labels = base.mark_text(
        font="Manrope", fontSize=11, fontWeight=700, color="#EDF5FA",
    ).encode(
        text="Label:N",
        opacity=alt.condition("width >= 580", alt.value(1), alt.value(0)),
    )

    return apply_rgraph_chart_style(
        (cells + labels).properties(height=alt.Step(34))
    )


def build_drawdown_episodes(drawdowns):
    at_high = drawdowns.ge(0.0)
    high_dates = drawdowns.index[at_high]
    groups = drawdowns.loc[~at_high].groupby(at_high.cumsum())

    episodes = []
    for group_number, episode in groups:
        peak = high_dates[group_number - 1]
        recovery = (
            high_dates[group_number]
            if group_number < len(high_dates)
            else None
        )
        end = recovery if recovery is not None else drawdowns.index[-1]
        episodes.append({
            "Peak": peak,
            "Trough": episode.idxmin(),
            "Drawdown": episode.min(),
            "Recovery": recovery if recovery is not None else "Ongoing",
            "Calendar days": (end - peak).days,
        })

    return episodes


def render_rolling_benchmark_gap(risk_engine):
    risk = risk_engine.risk
    data = risk_engine.data
    if risk.benchmark_returns is None:
        return

    returns = pd.DataFrame({
        "Portfolio": risk.portfolio_returns,
        "Benchmark": risk.benchmark_returns,
    }).dropna()
    if returns.empty:
        return

    initial = pd.DataFrame(
        1.0,
        index=data.base_prices.index[:1],
        columns=returns.columns,
    )
    growth = pd.concat([initial, (1 + returns).cumprod()])
    dates = growth.index

    # Start each window at the last shared observation on or before its anniversary.
    starts = dates.get_indexer(dates - pd.DateOffset(years=1), method="pad")
    valid = starts >= 0
    if valid.sum() < 2:
        return

    current = growth.iloc[valid]
    starting = growth.iloc[starts[valid]].set_axis(current.index)
    trailing = current.div(starting).sub(1)
    trailing["Gap"] = (trailing["Portfolio"] - trailing["Benchmark"]) * 100
    chart_data = trailing.rename_axis("Date").reset_index()

    history = alt.Chart(chart_data).encode(
        x=alt.X(
            "Date:T",
            title=None,
            axis=alt.Axis(format="%b %Y", labelAngle=0, tickCount=8),
        ),
        y=alt.Y(
            "Gap:Q",
            title="Return gap (pp)",
            scale=alt.Scale(zero=True),
        ),
    )
    area = history.mark_area(color="#35C7FF", opacity=0.10)
    line = history.mark_line(color="#63CBEA", strokeWidth=2).encode(
        tooltip=[
            alt.Tooltip("Date:T", format="%d %b %Y"),
            alt.Tooltip("Portfolio:Q", title="Portfolio", format="+.2%"),
            alt.Tooltip(
                "Benchmark:Q",
                title=data.benchmark_symbol or "Benchmark",
                format="+.2%",
            ),
            alt.Tooltip("Gap:Q", title="Return gap (pp)", format="+.2f"),
        ],
    )
    zero = alt.Chart(pd.DataFrame({"Zero": [0]})).mark_rule(
        color="#8199AB", opacity=0.7,
    ).encode(y="Zero:Q")

    render_chart_heading(
        eyebrow="RELATIVE PERFORMANCE",
        title="Rolling 12-month return gap",
        description=(
            "Portfolio return minus benchmark return over the preceding "
            f"12 months, measured in {data.base_currency}."
        ),
    )
    chart = apply_rgraph_chart_style((area + zero + line).properties(height=270))
    st.altair_chart(chart, width="stretch", theme=None)


def render_performance(*, risk_engine):
    if risk_engine is None:
        st.warning(
            "**Historical performance unavailable**\n\n"
            "Open Risk for details about the latest analysis."
        )
        return

    risk = risk_engine.risk
    data = risk_engine.data
    currency = data.base_currency
    returns = to_series(risk.portfolio_returns, "Daily Return")
    drawdowns = pd.concat([
        pd.Series(0.0, index=data.base_prices.index[:1]),
        risk.drawdowns,
    ])

    best_day = returns.max()
    worst_day = returns.min()
    current_drawdown = drawdowns.iloc[-1]

    metric_strip = "".join([
        render_performance_metric(
            "Best day",
            format_percentage(best_day),
            "Highest daily return",
            tone="positive" if best_day > 0 else "neutral",
        ),
        render_performance_metric(
            "Worst day",
            format_percentage(worst_day),
            "Lowest daily return",
            tone="negative" if worst_day < 0 else "neutral",
        ),
        render_performance_metric(
            "Positive days",
            format_percentage(returns.gt(0).mean()),
            "Share of profitable sessions",
        ),
        render_performance_metric(
            "Current drawdown",
            format_percentage(current_drawdown),
            "Distance from latest peak",
            tone="negative" if current_drawdown < 0 else "neutral",
        ),
    ])

    if pd.notna(risk.metrics.sharpe_ratio):
        reading = build_performance_reading(
            sharpe_ratio=risk.metrics.sharpe_ratio,
            maximum_drawdown=risk.metrics.max_drawdown,
        )
    else:
        reading = f"The deepest historical drawdown was {risk.metrics.max_drawdown:.2%}."

    st.html(
        f"""
        <section class="rg-performance">
            <div class="rg-section-heading">
                <div>
                    <span>HISTORICAL ANALYSIS</span>
                    <h2>Performance</h2>
                </div>
                <p>
                    Growth, daily variation and downside behaviour
                    across the selected historical period.
                </p>
            </div>
            <div class="rg-performance-strip">{metric_strip}</div>
            <div class="rg-performance-reading">
                <span>PERFORMANCE READING</span>
                <p>{reading}</p>
            </div>
        </section>
        """
    )

    render_chart_heading(
        eyebrow="RETURN CALENDAR",
        title="Monthly and yearly returns",
        description=(
            f"Compounded returns in {currency}. "
            "The first and last periods may be partial."
        ),
    )
    st.altair_chart(build_monthly_calendar(returns), width="stretch", theme=None)

    render_rolling_benchmark_gap(risk_engine)

    render_chart_heading(
        eyebrow="DOWNSIDE",
        title="Drawdown and recovery",
        description="How far the portfolio fell below its previous high.",
    )
    st.altair_chart(build_drawdown_chart(drawdowns), width="stretch", theme=None)

    episodes = build_drawdown_episodes(drawdowns)
    if episodes:
        with st.expander("View deepest drawdowns"):
            render_financial_table(
                pd.DataFrame(episodes).nsmallest(6, "Drawdown"),
                percent_columns=["Drawdown"],
                integer_columns=["Calendar days"],
                hide_index=True,
                key="performance_drawdown_episodes",
            )

    render_chart_heading(
        eyebrow="DAILY VARIATION",
        title="Daily portfolio returns",
        description=f"Changes between consecutive observations in {currency}.",
    )
    st.html("""
        <style>
        .st-key-performance_session_window button {
            background: transparent !important;
            border: 0 !important;
            border-radius: 0 !important;
            box-shadow: none !important;
            color: #A9BBC9;
        }
        .st-key-performance_session_window button[aria-pressed="true"] {
            color: #35C7FF;
            box-shadow: inset 0 -1px 0 #35C7FF !important;
        }
        .st-key-performance_session_window button:focus-visible {
            outline: 2px solid #35C7FF;
            outline-offset: 2px;
        }
        </style>
    """)
    window_key = "performance_session_window"
    if st.session_state.get(window_key) is None:
        st.session_state[window_key] = "1Y"

    window = st.segmented_control(
        "Session return period",
        ["3M", "1Y", "All"],
        key=window_key,
        label_visibility="collapsed",
    )
    months = {"3M": 3, "1Y": 12}.get(window)
    visible_returns = returns
    if months is not None:
        start = returns.index[-1] - pd.DateOffset(months=months)
        visible_returns = returns.loc[start:]

    st.altair_chart(
        build_daily_returns_chart(visible_returns),
        width="stretch",
        theme=None,
    )