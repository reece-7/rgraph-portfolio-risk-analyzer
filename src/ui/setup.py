
"""Portfolio Setup: validation, visuals and analysis action."""

import streamlit as st

from src.ui.composition_visual import (
    render_portfolio_composition,
)


SETUP_ATMOSPHERE_CSS = """
<style>

/* =====================================
   THIRD CHAPTER — PHOTOGRAPHIC DEPTH
===================================== */

.st-key-rg_analysis_zone {
    position: relative;
    isolation: isolate;
    padding:
        clamp(18px, 2.5vw, 36px)
        clamp(12px, 2.5vw, 28px)
        20px;
    background: transparent;
}

/* Real, blurred financial photograph */

.st-key-rg_analysis_zone::before {
    content: "";
    pointer-events: none;
    position: absolute;
    z-index: -1;

    inset: -34px -25px -22px;

    background-image:
        linear-gradient(
            180deg,
            #07111F 0%,
            rgba(7, 17, 31, .24) 38%,
            rgba(7, 17, 31, .38) 72%,
            #07111F 100%
        ),
        linear-gradient(
            90deg,
            rgba(7, 17, 31, .76),
            rgba(7, 17, 31, .40),
            rgba(7, 17, 31, .78)
        ),
        url(
            "https://images.unsplash.com/photo-1773266110858-acb9b6c43b15?auto=format&fit=crop&w=1800&q=75"
        );

    background-size: cover;
    background-position: center 48%;

    opacity: .26;
    filter: blur(18px) saturate(.45);
}

/* Blend the image into the navy canvas */

.st-key-rg_analysis_zone::after {
    content: "";
    position: absolute;
    z-index: -1;
    pointer-events: none;

    inset: 0;

    background: linear-gradient(
        180deg,
        #07111F 0%,
        transparent 20%,
        transparent 78%,
        #07111F 100%
    );
}

/* =====================================
   SECOND PHOTO -> THIRD CHAPTER
===================================== */

.rg-workspace-intro::after {
    background:
        linear-gradient(
            to bottom,
            transparent 24%,
            rgba(7, 17, 31, .08) 48%,
            rgba(7, 17, 31, .70) 80%,
            #07111F 100%
        ),
        linear-gradient(
            to right,
            transparent 25%,
            rgba(7, 17, 31, .45) 65%,
            rgba(7, 17, 31, .90) 100%
        ) !important;
}

/* Reveal the portfolio area during scrolling */

@keyframes rgThirdChapterIn {
    from {
        opacity: 0;
        transform: translateY(48px);
        filter: blur(9px);
    }

    to {
        opacity: 1;
        transform: translateY(0);
        filter: blur(0);
    }
}

@supports (animation-timeline: view()) {

    .st-key-rg_analysis_zone,
    body.rg-story-enabled
    .st-key-rg_analysis_zone {

        animation: rgThirdChapterIn linear both !important;
        animation-timeline: view(block) !important;
        animation-range:
            entry 0%
            entry 22% !important;
    }
}

@media (prefers-reduced-motion: reduce) {

    .st-key-rg_analysis_zone {
        animation: none !important;
        opacity: 1 !important;
        transform: none !important;
        filter: none !important;
    }
}

/* =====================================
   TYPOGRAPHIC ANALYSIS ACTION
===================================== */

.st-key-run_portfolio_analysis button {
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;

    color: #EAF2F8 !important;

    font-size: .85rem !important;
    font-weight: 650 !important;
    padding: 8px 0 !important;

    border-bottom:
        1px solid #35C7FF !important;
}

.st-key-run_portfolio_analysis button:hover {
    color: #35C7FF !important;
}

.st-key-run_portfolio_analysis button:disabled {
    opacity: .4 !important;
}

</style>
"""


def render_portfolio_setup(
    portfolio_inputs,
    weight_sum,
    duplicate_tickers,
    non_positive_weight_tickers,
    benchmark_ticker,
):
    """
    Render Portfolio Setup and return
    the Analyze portfolio button state.
    """

    valid_weight = (
        abs(weight_sum - 1.0) <= 0.0001
    )

    configuration_is_valid = (
        valid_weight
        and len(portfolio_inputs) >= 2
        and not duplicate_tickers
        and not non_positive_weight_tickers
        and bool(benchmark_ticker)
    )

    # ==================================
    # ATMOSPHERE
    # ==================================

    st.html(
        SETUP_ATMOSPHERE_CSS
    )

    # ==================================
    # TWO-COLUMN VISUAL LAYOUT
    # ==================================

    render_portfolio_composition(
        portfolio_inputs=portfolio_inputs,
        configuration_is_valid=configuration_is_valid,
        weight_sum=weight_sum,
        benchmark_ticker=benchmark_ticker,
    )

    # ==================================
    # VALIDATION
    # ==================================

    issues = []

    if not valid_weight:
        issues.append(
            "Portfolio weights must sum to 100%."
        )

    if len(portfolio_inputs) < 2:
        issues.append(
            "Add at least two holdings."
        )

    if duplicate_tickers:
        issues.append(
            "Duplicate tickers must be corrected."
        )

    if non_positive_weight_tickers:
        issues.append(
            "Every holding must have a positive weight."
        )

    if not benchmark_ticker:
        issues.append(
            "Enter a benchmark ticker."
        )

    if issues:

        for issue in issues:
            st.caption(issue)

    else:
        st.caption(
            "Allocation validated. "
            "Ready for portfolio analysis."
        )

    # ==================================
    # ANALYSIS ACTION
    # ==================================

    note_col, action_col = st.columns(
        [3, 1],
        gap="large",
    )

    with note_col:

        st.caption(
            "Historical results and forecast scenarios "
            "are calculated only after analysis. "
            "Instrument classifications may be "
            "incomplete until verified."
        )

    with action_col:

        run_button = st.button(
            "Analyze portfolio",
            key="run_portfolio_analysis",
            type="tertiary",
            icon=":material/arrow_outward:",
            icon_position="right",
            disabled=not configuration_is_valid,
            width="content",
        )

    return run_button
