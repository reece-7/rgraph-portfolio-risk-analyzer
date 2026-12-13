import pandas as pd
import streamlit as st

from html import escape
from src.portfolio_analyzer import analyze_portfolio
from src.ui.home import render_home
from src.ui.sidebar import render_sidebar
from src.ui.overview import render_overview
from src.ui.scroll_story import enable_scroll_story
from src.ui.monte_carlo import render_monte_carlo
from src.ui.optimization import render_optimization
from src.ui.rebalancing import render_rebalancing
from src.ui.market import render_market
from src.ui.downloads import render_downloads
from src.ui.performance import render_performance
from src.ui.styles import apply_global_styles
from src.ui.setup import render_portfolio_setup
from src.ui.analysis_progress import AnalysisProgress
from src.ui.global_risk_v2 import (
    get_global_risk_v2,
    render_global_risk_v2,
)

st.set_page_config(
    page_title="rGraph | Portfolio Risk Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_global_styles()

enable_scroll_story()


# =========================
# EDITORIAL NAVIGATION & TRANSITIONS
# =========================

st.html(
    r"""
    <style>

    /* ---------------------------------
       HOME / WORKSPACE TEXT LINKS
    --------------------------------- */

    .st-key-rg_open_workspace button,
    .st-key-rg_back_home button {
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        box-shadow: none !important;

        padding: 0.55rem 0 !important;
        min-height: auto !important;

        color: #EAF2F8 !important;
        font-size: 0.87rem !important;
        font-weight: 650 !important;

        transition:
            color 220ms ease,
            opacity 220ms ease !important;
    }

    .st-key-rg_open_workspace button:hover,
    .st-key-rg_back_home button:hover {
        background: transparent !important;
        border: none !important;
        color: #35C7FF !important;
        box-shadow: none !important;
        transform: none !important;
    }

    /* ---------------------------------
       HISTORICAL TEXT NAVIGATION
    --------------------------------- */

    .st-key-rg_historical_section {
        margin-top: -1.1rem;
        margin-bottom: 1.8rem;
    }

    .st-key-rg_historical_section
    [data-testid="stSegmentedControl"] {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }

    .st-key-rg_historical_section
    [data-testid="stSegmentedControl"] > div {
        display: flex;
        flex-wrap: wrap;
        gap: 1.7rem;
        background: transparent !important;
        border: none !important;
    }

    .st-key-rg_historical_section button {
        position: relative;
        width: auto !important;
        min-height: auto !important;

        padding: 0.45rem 0 0.7rem !important;

        color: #8FA6BA !important;
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        box-shadow: none !important;

        font-size: 0.78rem !important;
        font-weight: 550 !important;

        transform: none !important;

        transition: color 180ms ease !important;
    }

    .st-key-rg_historical_section button:hover {
        color: #EAF2F8 !important;
        background: transparent !important;
        transform: none !important;
    }

    .st-key-rg_historical_section button::after {
        content: "";
        position: absolute;

        left: 0;
        right: 0;
        bottom: 0;

        height: 1px;
        background: #35C7FF;

        transform: scaleX(0);
        transform-origin: left;

        transition: transform 220ms ease;
    }

    .st-key-rg_historical_section
    button[aria-pressed="true"] {
        color: #EAF2F8 !important;
    }

    .st-key-rg_historical_section
    button[aria-pressed="true"]::after {
        transform: scaleX(1);
    }

    /* ---------------------------------
       CINEMATIC PAGE REVEAL
    --------------------------------- */

    @keyframes rgHomeReveal {
        from {
            opacity: 0;
            transform: translateY(22px);
            filter: blur(7px);
        }

        to {
            opacity: 1;
            transform: translateY(0);
            filter: blur(0);
        }
    }

    @keyframes rgWorkspaceReveal {
        from {
            opacity: 0;
            transform: translateY(16px);
            filter: blur(5px);
        }

        to {
            opacity: 1;
            transform: translateY(0);
            filter: blur(0);
        }
    }

    .stApp:has(.rg-hero) .block-container {
        animation:
            rgHomeReveal 850ms
            cubic-bezier(0.22, 1, 0.36, 1)
            both;
    }

    .stApp:not(:has(.rg-hero)) .block-container {
        animation:
            rgWorkspaceReveal 650ms
            cubic-bezier(0.22, 1, 0.36, 1)
            both;
    }

    /* Accessibility */

    @media (prefers-reduced-motion: reduce) {
        .stApp .block-container {
            animation: none !important;
        }

        .st-key-rg_historical_section button {
            transition: none !important;
        }
    }

    </style>
    """
)


if "analysis_results" not in st.session_state:
    st.session_state.analysis_results = None

if "analysis_inputs" not in st.session_state:
    st.session_state.analysis_inputs = None

if "global_risk_v2" not in st.session_state:
    st.session_state.global_risk_v2 = None

if "global_risk_v2_error" not in st.session_state:
    st.session_state.global_risk_v2_error = None

# =========================
# APPLICATION NAVIGATION
# =========================

if "rg_view" not in st.session_state:
    st.session_state["rg_view"] = "home"

def build_analysis_signature(inputs):
    """
    Builds a stable representation of analysis inputs
    for detecting changes after an analysis.
    """

    normalized_weights = tuple(
        sorted(
            (
                str(ticker).upper().strip(),
                round(float(weight), 10),
            )
            for ticker, weight in inputs["weights"].items()
        )
    )

    return (
        tuple(
            str(ticker).upper().strip()
            for ticker in inputs["tickers"]
        ),
        normalized_weights,
        round(float(inputs["initial_value"]), 2),
        str(inputs["start_date"]),
        str(inputs.get("base_currency", "EUR")).upper(),
        str(inputs.get("end_date") or ""),
        str(inputs.get("forecast_mode") or ""),
        str(inputs.get("simulation_end_date") or ""),
        str(
            inputs["benchmark_ticker"]
        ).upper().strip(),
        int(inputs["n_simulations"]),
        int(inputs["time_horizon"]),
        int(inputs["trading_days"]),
        round(
            float(inputs["risk_free_rate"]),
            10,
        ),
    )

@st.cache_data(ttl=3600, max_entries=3, show_spinner=False)
def get_cached_analysis(
    tickers,
    weights_items,
    start_date,
    end_date,
    initial_value,
    n_simulations,
    time_horizon,
    simulation_end_date,
    trading_days,
    risk_free_rate,
    benchmark_ticker,
):
    return analyze_portfolio(
        tickers=list(tickers),
        weights=dict(weights_items),
        start_date=start_date,
        end_date=end_date,
        initial_value=initial_value,
        n_simulations=n_simulations,
        time_horizon=time_horizon,
        simulation_end_date=simulation_end_date,
        trading_days=trading_days,
        risk_free_rate=risk_free_rate,
        benchmark_ticker=benchmark_ticker,
        transaction_cost_rates={
            "0.00%": 0.0000,
            "0.05%": 0.0005,
            "0.10%": 0.0010,
            "0.25%": 0.0025,
        },
    )

# =========================
# ONE-PAGE EDITORIAL EXPERIENCE
# =========================

# Home: photography, glow and animated SVG.
render_home()

# =========================
# WORKSPACE TRANSITION TARGET
# =========================


# =========================
# WORKSPACE TRANSITION TARGET
# =========================

st.html(
    """
    <div id="rg-workspace"></div>

    <section class="rg-workspace-intro">

        <div class="rg-workspace-photo">
            <img
                src="https://images.unsplash.com/photo-1773266110858-acb9b6c43b15?auto=format&amp;fit=crop&amp;w=1400&amp;q=80"
                alt="Financial market quotations on a screen"
                loading="lazy"
            >
        </div>

        <div class="rg-workspace-copy">

            <h2>
                From allocation to insight.
            </h2>

            <p>
                Historical performance, risk simulations
                and portfolio optimization.
            </p>

            <a
                href="#rg-home"
                class="rg-story-back-link"
            >
                &uarr; Back to Home
            </a>

        </div>

    </section>
    """
)



# =========================
# PORTFOLIO CONFIGURATION
# =========================

sidebar_inputs = render_sidebar()

initial_value = sidebar_inputs["initial_value"]
base_currency = sidebar_inputs["base_currency"]
start_date = sidebar_inputs["start_date"]
end_date = sidebar_inputs["end_date"]
benchmark_ticker = sidebar_inputs[
    "benchmark_ticker"
]
n_simulations = sidebar_inputs[
    "n_simulations"
]
fan_chart_lines = sidebar_inputs[
    "fan_chart_lines"
]
forecast_mode = sidebar_inputs[
    "forecast_mode"
]
simulation_end_date = sidebar_inputs[
    "simulation_end_date"
]
time_horizon = sidebar_inputs[
    "time_horizon"
]
risk_free_rate = sidebar_inputs[
    "risk_free_rate"
]
trading_days = sidebar_inputs[
    "trading_days"
]
tickers = sidebar_inputs["tickers"]
weights_percent = sidebar_inputs[
    "weights_percent"
]

portfolio_inputs = [
    (ticker, weight / 100)
    for ticker, weight in zip(tickers, weights_percent)
    if ticker
]

valid_tickers = [
    ticker
    for ticker, _ in portfolio_inputs
]

weights = {
    ticker: weight
    for ticker, weight in portfolio_inputs
}

weight_sum = sum(
    weight
    for _, weight in portfolio_inputs
)

duplicate_tickers = (
    len(valid_tickers) != len(set(valid_tickers))
)

non_positive_weight_tickers = [
    ticker
    for ticker, weight in portfolio_inputs
    if weight <= 0
]

current_analysis_inputs = {
    "tickers": list(valid_tickers),
    "weights": dict(weights),
    "initial_value": float(initial_value),
    "base_currency": base_currency,
    "start_date": str(start_date),
    "end_date": (
        str(end_date)
        if end_date is not None
        else None
    ),
    "forecast_mode": forecast_mode,
    "simulation_end_date": (
        str(simulation_end_date)
        if simulation_end_date is not None
        else None
    ),
    "benchmark_ticker": benchmark_ticker,
    "n_simulations": int(n_simulations),
    "time_horizon": int(time_horizon),
    "trading_days": int(trading_days),
    "risk_free_rate": float(risk_free_rate),
}

# =========================
# PORTFOLIO SETUP
# =========================

with st.container(key="rg_analysis_zone"):

    run_button = render_portfolio_setup(
        portfolio_inputs=portfolio_inputs,
        weight_sum=weight_sum,
        duplicate_tickers=duplicate_tickers,
        non_positive_weight_tickers=non_positive_weight_tickers,
        benchmark_ticker=benchmark_ticker,
        analysis_context=current_analysis_inputs,
    )

# =========================
# CALCULATE NEW ANALYSIS
# =========================

if run_button:
    if abs(weight_sum - 1.0) > 0.0001:
        st.error(
            "Cannot run analysis: weights must sum to 100%."
        )

    elif len(valid_tickers) < 2:
        st.error(
            "Cannot run analysis: please enter at least two valid tickers."
        )

    elif duplicate_tickers:
        st.error(
            "Cannot run analysis: duplicate tickers are not allowed."
        )

    elif non_positive_weight_tickers:
        st.error(
            "Cannot run analysis: all selected assets must have "
            "a positive weight."
        )

    elif benchmark_ticker == "":
        st.error(
            "Cannot run analysis: benchmark ticker cannot be empty."
        )

    else:
        analysis_status = AnalysisProgress()

        def update_analysis_status(label):
            analysis_status.update(
                label=label,
                state="running",
                expanded=False,
            )

        def show_analysis_error(
            label,
            message,
        ):
            """
            Shows a closed error status followed by
            one flat explanatory line.
            """

            analysis_status.update(
                label=label,
                state="error",
                expanded=False,
            )

            st.html(
                f"""
                <div class="rg-analysis-error-line">
                    <span></span>

                    <p>
                        {escape(str(message))}
                    </p>
                </div>
                """
            )

        try:
            update_analysis_status(
                "Computing historical performance and simulations"
            )

            results = get_cached_analysis(
                tickers=tuple(valid_tickers),
                weights_items=tuple(sorted(weights.items())),
                start_date=str(start_date),
                end_date=str(end_date) if end_date is not None else None,
                initial_value=float(initial_value),
                n_simulations=int(n_simulations),
                time_horizon=int(time_horizon),
                simulation_end_date=(
                    str(simulation_end_date)
                    if simulation_end_date is not None
                    else None
                ),
                trading_days=int(trading_days),
                risk_free_rate=float(risk_free_rate),
                benchmark_ticker=benchmark_ticker,
            )


            # ======================================
            # GLOBAL RISK ENGINE V2
            # ======================================

            analysis_status.update(
                label="Computing global currency-adjusted risk",
                state="running",
                expanded=False,
            )

            try:

                global_risk_v2 = get_global_risk_v2(
                    tickers=tuple(valid_tickers),

                    weights_items=tuple(
                        sorted(weights.items())
                    ),

                    benchmark_ticker=benchmark_ticker,

                    start_date=str(start_date),

                    end_date=(
                        str(end_date)
                        if end_date is not None
                        else None
                    ),

                    base_currency=base_currency,

                    initial_value=float(initial_value),

                    annual_risk_free_rate=float(
                        risk_free_rate
                    ),
                )

                global_risk_error = None

            except Exception as error:

                # The legacy dashboard remains available.
                # The new model reports its own error.

                global_risk_v2 = None

                global_risk_error = (
                    f"{type(error).__name__}: {error}"
                )

            st.session_state.global_risk_v2 = (
                global_risk_v2
            )

            st.session_state.global_risk_v2_error = (
                global_risk_error
            )

            st.session_state.analysis_results = results

            st.session_state.analysis_inputs = {
                **current_analysis_inputs,
                "tickers": list(
                    current_analysis_inputs["tickers"]
                ),
                "weights": dict(
                    current_analysis_inputs["weights"]
                ),
            }

            analysis_status.update(
                label="Portfolio analysis complete",
                state="complete",
                expanded=False,
            )

            st.rerun()

        except ValueError as error:
            show_analysis_error(
                label="Analysis stopped",
                message=str(error),
            )

        except KeyError as error:
            missing_item = (
                str(error)
                .strip("'")
                .strip('"')
            )

            show_analysis_error(
                label="Market data unavailable",
                message=(
                    "A required ticker or data field "
                    f"could not be found: {missing_item}."
                ),
            )

        except Exception as error:
            show_analysis_error(
                label="Portfolio analysis failed",
                message=(
                    "An unexpected error occurred while "
                    f"running the analysis: {error}"
                ),
            )

            st.warning(
                "Please check your tickers, weights, internet "
                "connection, and selected date range."
            )

            st.exception(error)


# =========================
# LOAD SAVED ANALYSIS
# =========================

results = st.session_state.analysis_results
analysis_inputs = st.session_state.analysis_inputs


if results is None or analysis_inputs is None:
    st.html(
        """
        <div class="rg-dashboard-empty">
            <span class="rg-dashboard-empty-line"></span>

            <span>
                No analysis has been generated yet.
                Use the current allocation to unlock the dashboard.
            </span>
        </div>
        """
    )

    st.stop()

inputs_have_changed = (
    build_analysis_signature(
        current_analysis_inputs
    )
    != build_analysis_signature(
        analysis_inputs
    )
)

# =========================
# PREPARE SAVED INPUTS
# =========================

analyzed_initial_value = analysis_inputs["initial_value"]

analyzed_benchmark_ticker = (
    analysis_inputs["benchmark_ticker"]
)

analyzed_n_simulations = (
    analysis_inputs["n_simulations"]
)

analyzed_weights = analysis_inputs["weights"]


analyzed_setup_df = pd.DataFrame(
    list(analyzed_weights.items()),
    columns=["Ticker", "Weight"],
)

analyzed_setup_df["Weight (%)"] = (
    analyzed_setup_df["Weight"] * 100
)


risk_parity_df = results[
    "risk_parity_weights"
].to_frame(
    name="Weight"
)

risk_parity_df["Weight (%)"] = (
    risk_parity_df["Weight"] * 100
)


if inputs_have_changed:
    st.html(
        """
        <div class="rg-analysis-state is-stale">
            <span class="rg-analysis-state-dot"></span>

            <strong>Inputs changed</strong>

            <span>
                Dashboard results still refer to the previous analysis.
                Run the analysis again to synchronize them.
            </span>
        </div>
        """
    )

else:
    st.html(
        """
        <div class="rg-analysis-state is-current">
            <span class="rg-analysis-state-dot"></span>

            <strong>Results synchronized</strong>

            <span>
                Dashboard results match the current portfolio inputs.
            </span>
        </div>
        """
    )

# ==========================================
# RGRAPH — MAIN ANALYTICS NAVIGATION
# ==========================================

DASHBOARD_SECTIONS = [
    "Overview",
    "Performance",
    "Risk",
    "Simulation",
    "Allocation",
    "Markets",
    "Downloads",
]

# Clear obsolete navigation selections
# from previous versions of the interface.

if "dashboard_navigation" in st.session_state:

    if (
        st.session_state["dashboard_navigation"]
        not in DASHBOARD_SECTIONS
    ):

        del st.session_state["dashboard_navigation"]


# ==========================================
# SINGLE NAVIGATION BAR
# ==========================================

dashboard_section = st.segmented_control(
    "Portfolio analytics",
    options=DASHBOARD_SECTIONS,
    default="Overview",
    key="dashboard_navigation",
    label_visibility="collapsed",
    width="stretch",
)

if dashboard_section is None:
    dashboard_section = "Overview"


# ==========================================
# 01 — OVERVIEW
# ==========================================

if dashboard_section == "Overview":

    render_overview(
        risk_engine=st.session_state.get("global_risk_v2"),
        setup_df=analyzed_setup_df,
    )


# ==========================================
# 02 — PERFORMANCE
# ==========================================

elif dashboard_section == "Performance":

    render_performance(
        risk_engine=st.session_state.get("global_risk_v2"),
    )


# ==========================================
# 03 — RISK
# ==========================================

elif dashboard_section == "Risk":

    # New global risk calculations.
    # Integration with the remaining analytics
    # will follow the quantitative audit.

    render_global_risk_v2(
        engine=st.session_state.get("global_risk_v2"),
        error=st.session_state.get("global_risk_v2_error"),
        setup_df=analyzed_setup_df,
    )


# ==========================================
# 04 — SIMULATION
# ==========================================

elif dashboard_section == "Simulation":

    render_monte_carlo(
        results=results,
        fan_chart_lines=fan_chart_lines,
        n_simulations=analyzed_n_simulations,
        initial_value=analyzed_initial_value,
    )


# ==========================================
# 05 — ALLOCATION
# ==========================================

elif dashboard_section == "Allocation":

    # Portfolio optimization.

    render_optimization(
        results=results,
        risk_parity_df=risk_parity_df,
        current_weights=analyzed_weights,
    )

    # Rebalancing remains available as
    # a separate analytical chapter.

    render_rebalancing(
        results=results,
    )


# ==========================================
# 06 — MARKETS
# ==========================================

elif dashboard_section == "Markets":

    # Existing market sensitivity analysis.
    # Sector and cross-market intelligence
    # will be added progressively.

    render_market(
        results=results,
        benchmark_ticker=analyzed_benchmark_ticker,
    )


# ==========================================
# 07 — DOWNLOADS
# ==========================================

elif dashboard_section == "Downloads":

    render_downloads(
        results=results,
    )


elif dashboard_section == "Global Risk":

    render_global_risk_v2(
        engine=st.session_state.global_risk_v2,

        error=st.session_state.global_risk_v2_error,

        initial_value=analyzed_initial_value,
    )


elif dashboard_section == "Performance":
    render_performance(
        results=results,
    )

elif dashboard_section == "Simulation":
    render_monte_carlo(
        results=results,
        fan_chart_lines=fan_chart_lines,
        n_simulations=analyzed_n_simulations,
        initial_value=analyzed_initial_value,
    )

elif dashboard_section == "Allocation":
    render_optimization(
        results=results,
        risk_parity_df=risk_parity_df,
        current_weights=analyzed_weights,
    )

elif dashboard_section == "Rebalancing":
    render_rebalancing(
        results=results,
    )

elif dashboard_section == "Market":
    render_market(
        results=results,
        benchmark_ticker=analyzed_benchmark_ticker,
    )

elif dashboard_section == "Downloads":
    render_downloads(
        results=results,
    )

