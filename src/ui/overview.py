import math

import streamlit as st
import altair as alt
import pandas as pd

from src.ui.charts import apply_rgraph_chart_style

from src.ui.charts import build_horizontal_allocation_chart
from src.ui.global_risk_v2 import render_historical_wealth

from src.ui.tables import (
    render_financial_table,
)

def format_currency(value):
    """
    Formats a numeric value as currency.
    """

    return f"${value:,.0f}"


def format_percentage(value):
    """
    Formats a decimal value as a percentage.
    """

    return f"{value * 100:.2f}%"


def format_ratio(value):
    """
    Formats a ratio while handling missing values.
    """

    if value is None:
        return "—"

    try:
        if math.isnan(value):
            return "—"
    except TypeError:
        pass

    return f"{value:.2f}"

def render_chart_heading(
    eyebrow,
    title,
    description,
):
    """
    Renders the shared heading used above
    Overview charts and tables.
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

def render_metric_item(
    label,
    value,
    detail=None,
    tone="neutral",
):
    """
    Builds one metric in the flat overview strip.
    """

    detail_html = ""

    if detail:
        detail_html = f"""
        <span class="rg-overview-metric-detail">
            {detail}
        </span>
        """

    return f"""
    <div class="rg-overview-metric">
        <span class="rg-overview-metric-label">
            {label}
        </span>

        <strong class="rg-overview-metric-value {tone}">
            {value}
        </strong>

        {detail_html}
    </div>
    """

def render_return_drivers(risk_engine, setup_df):
    data = risk_engine.data
    risk = risk_engine.risk
    holdings = list(data.portfolio_symbols)
    initial_value = risk.metrics.initial_value
    final_value = risk.metrics.final_value

    weights = (
        setup_df.set_index("Ticker")["Weight (%)"]
        .reindex(holdings)
        .div(100)
    )
    if weights.isna().any():
        return

    prior_value = risk.portfolio_values.shift(1, fill_value=initial_value)
    contribution = (
        data.base_returns.loc[prior_value.index, holdings]
        .mul(weights, axis="columns")
        .mul(prior_value, axis="index")
        .sum(axis="index")
        .sort_values(ascending=False)
    )

    if not math.isclose(
        contribution.sum(),
        final_value - initial_value,
        rel_tol=1e-8,
        abs_tol=0.01,
    ):
        return

    if len(contribution) > 8:
        leading = contribution.abs().nlargest(8).index
        remaining = contribution.drop(leading).sum()
        contribution = contribution.loc[leading].sort_values(ascending=False)
        contribution.loc["Other holdings"] = remaining

    rows = [
        ("Initial capital", 0.0, initial_value, initial_value, "Total"),
    ]
    running_value = initial_value

    for ticker, amount in contribution.items():
        next_value = running_value + amount
        category = "Gain" if amount >= 0 else "Loss"
        rows.append((ticker, running_value, next_value, amount, category))
        running_value = next_value

    rows.append(("Final value", 0.0, final_value, final_value, "Total"))

    chart_data = pd.DataFrame(
        rows,
        columns=["Step", "Start", "End", "Amount", "Category"],
    )
    chart_data["Next"] = chart_data["Step"].shift(-1)
    chart_data["LabelY"] = chart_data[["Start", "End"]].max(axis=1)
    chart_data["Label"] = [
        f"{amount:,.0f}" if category == "Total" else f"{amount:+,.0f}"
        for _, _, _, amount, category in rows
    ]

    currency = data.base_currency
    base = alt.Chart(chart_data).encode(
        x=alt.X(
            "Step:N",
            title=None,
            sort=chart_data["Step"].tolist(),
            axis=alt.Axis(labelAngle=0, labelLimit=130, labelOverlap="greedy"),
        ),
    )
    value_axis = alt.Axis(format="~s")

    connectors = (
        base.transform_filter("isValid(datum.Next)")
        .mark_rule(color="#58758B", strokeDash=[3, 3])
        .encode(
            x2=alt.X2(field="Next"),
            y=alt.Y("End:Q", title=currency, axis=value_axis),
        )
    )
    bars = base.mark_bar().encode(
        y=alt.Y("Start:Q", title=currency, axis=value_axis),
        y2=alt.Y2(field="End"),
        color=alt.Color(
            "Category:N",
            scale=alt.Scale(
                domain=["Total", "Gain", "Loss"],
                range=["#4297BF", "#63BF9F", "#D27B91"],
            ),
            legend=None,
        ),
        tooltip=[
            alt.Tooltip("Step:N", title="Position"),
            alt.Tooltip("Amount:Q", title=f"Amount ({currency})", format=",.2f"),
        ],
    )
    labels = base.mark_text(
        dy=-9,
        font="Manrope",
        fontSize=11,
        fontWeight=700,
        color="#EDF5FA",
    ).encode(
        y=alt.Y("LabelY:Q", title=currency, axis=value_axis),
        text="Label:N",
        opacity=alt.condition("width >= 640", alt.value(1), alt.value(0)),
    )

    render_chart_heading(
        eyebrow="HISTORICAL ATTRIBUTION",
        title="Return drivers",
        description=f"Each holding’s contribution to the change in portfolio value, in {currency}.",
    )
    chart = apply_rgraph_chart_style(
        (connectors + bars + labels).properties(height=280)
    )
    st.altair_chart(chart, width="stretch", theme=None)

def render_overview(*, risk_engine, setup_df):
    if risk_engine is not None:
        data = risk_engine.data
        metrics = risk_engine.risk.metrics
        currency = data.base_currency
        dates = data.base_prices.index

        period = f"{dates[0]:%d %b %Y} – {dates[-1]:%d %b %Y}"
        confidence = f"{metrics.confidence_level:.0%}"
        return_tone = "positive" if metrics.total_return >= 0 else "negative"

        total_return_detail = period
        benchmark = data.benchmark_symbol
        benchmark_returns = risk_engine.risk.benchmark_returns

        if benchmark and benchmark_returns is not None and not benchmark_returns.empty:
            benchmark_total_return = (1 + benchmark_returns).prod() - 1
            gap_pp = (metrics.total_return - benchmark_total_return) * 100

            if math.isfinite(gap_pp):
                total_return_detail = f"{gap_pp:+.1f} pp vs {benchmark}"

        headline_metrics = "".join([
            render_metric_item(
                label="Initial capital",
                value=f"{metrics.initial_value:,.2f} {currency}",
                detail="Starting portfolio value",
            ),
            render_metric_item(
                label="Final value",
                value=f"{metrics.final_value:,.2f} {currency}",
                detail="Latest historical value",
            ),
            render_metric_item(
                label="Total return",
                value=format_percentage(metrics.total_return),
                detail=total_return_detail,
                tone=return_tone,
            ),
            render_metric_item(
                label="Sharpe ratio",
                value=format_ratio(metrics.sharpe_ratio),
                detail="Risk-adjusted return",
            ),
        ])

        risk_metrics = "".join([
            render_metric_item(
                label="Annualized return",
                value=format_percentage(metrics.cagr),
            ),
            render_metric_item(
                label="Annualized volatility",
                value=format_percentage(metrics.annualized_volatility),
            ),
            render_metric_item(
                label="Maximum drawdown",
                value=format_percentage(metrics.max_drawdown),
                tone="negative",
            ),
            render_metric_item(
                label=f"Historical VaR {confidence}",
                value=format_percentage(metrics.historical_var_loss),
            ),
            render_metric_item(
                label=f"Expected shortfall {confidence}",
                value=format_percentage(
                    metrics.historical_expected_shortfall_loss
                ),
            ),
        ])

        st.html(
            f"""
            <section class="rg-overview">
                <div class="rg-section-heading">
                    <div>
                        <span>PORTFOLIO SNAPSHOT</span>
                        <h2>Overview</h2>
                    </div>
                    <p>{period} · {currency}</p>
                </div>

                <div class="rg-overview-primary-metrics">
                    {headline_metrics}
                </div>

                <div class="rg-overview-risk-heading">
                    <span>RISK PROFILE</span>
                    <div></div>
                </div>

                <div class="rg-overview-risk-metrics">
                    {risk_metrics}
                </div>
            </section>
            """
        )

        render_chart_heading(
            eyebrow="HISTORICAL WEALTH",
            title="Portfolio value over time",
            description=(
                f"Portfolio and benchmark start from the same capital in {currency}."
            ),
        )

        render_historical_wealth(
            engine=risk_engine,
            initial_value=metrics.initial_value,
            currency=currency,
        )

        render_return_drivers(risk_engine, setup_df)

    else:
        st.html(
            '<div class="rg-section-heading">'
            '<div><span>PORTFOLIO SNAPSHOT</span><h2>Overview</h2></div>'
            '</div>'
        )
        st.warning(
            "**Historical overview unavailable**\n\n"
            "Open Risk for details about the latest analysis."
        )

    render_chart_heading(
        eyebrow="CURRENT COMPOSITION",
        title="Portfolio allocation",
        description="Weights used in the latest completed analysis.",
    )

    allocation_df = setup_df[["Ticker", "Weight (%)"]].set_index("Ticker")

    allocation_chart = build_horizontal_allocation_chart(
        allocation_data=allocation_df,
        value_column="Weight (%)",
    )

    st.altair_chart(allocation_chart, width="stretch", theme=None)

    with st.expander("View allocation data"):
        render_financial_table(
            allocation_df,
            index_label="Ticker",
            percentage_point_columns=["Weight (%)"],
            key="overview_allocation_table",
        )