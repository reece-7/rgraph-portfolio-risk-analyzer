
"""Instrument identification within Portfolio Setup."""

import pandas as pd
import streamlit as st


# ==========================================
# ON-DEMAND METADATA
# ==========================================

@st.cache_data(
    ttl=6 * 3600,
    max_entries=80,
    show_spinner=False,
)
def _identify_symbols(
    symbols: tuple[str, ...],
) -> list[dict[str, str]]:

    """
    Identify instruments only when requested.

    ETF composition and FIGI queries are
    deliberately excluded from this quick review.
    """

    from src.instruments.registry import (
        build_instrument_registry,
    )

    registry = build_instrument_registry(
        symbols,
        include_funds=False,
        include_figi=False,
    )

    rows = []

    for symbol in symbols:

        item = registry.records[symbol]

        profile = item.profile
        model = item.catalog.historical_model

        if profile.status != "classified":
            analysis = "Needs identification"

        elif model == "price_series_candidate":
            analysis = "Price-data candidate"

        else:
            analysis = "Specialist model required"

        rows.append({
            "Ticker": symbol,

            "Instrument": (
                profile.instrument_type
            ),

            "Market": (
                item.market.market_hint
                or item.market.provider_exchange
                or "Not available"
            ),

            "Currency": (
                profile.currency
                or "Unknown"
            ),

            "Sector": (
                profile.sector
                or "Not available"
            ),

            "Identification": (
                "Identified"
                if profile.status == "classified"
                else "Unverified"
            ),

            "Analysis": analysis,
        })

    return rows


# ==========================================
# USER INTERFACE
# ==========================================

def render_instrument_review(
    portfolio_inputs,
) -> None:

    """
    Display instrument metadata in Portfolio Setup.

    This function does not alter weights,
    portfolio calculations or risk models.
    """

    symbols = tuple(
        dict.fromkeys(
            str(ticker).strip().upper()
            for ticker, _weight in portfolio_inputs
            if str(ticker).strip()
        )
    )

    if not symbols:
        return

    # Compact heading, consistent with rGraph.
    # No extra cards or decorative containers.

    st.html(
        """
        <div style="
            margin-top: 1.3rem;
            padding-top: .7rem;
        ">
            <div style="
                color: #EAF2F8;
                font-weight: 700;
                font-size: 1rem;
            ">
                Instrument intelligence
            </div>

            <div style="
                color: #8FA6BA;
                font-size: .83rem;
                margin-top: .25rem;
            ">
                Identify instruments, markets
                and currencies in your allocation.
            </div>
        </div>
        """
    )

    # Only fetch metadata on explicit request.

    if st.button(
        "Identify holdings",
        key="rg_identify_holdings",
        type="tertiary",
        icon=":material/arrow_outward:",
        icon_position="right",
        width="content",
    ):

        try:

            with st.spinner(
                "Identifying instruments..."
            ):

                rows = _identify_symbols(
                    symbols
                )

        except Exception as exc:

            st.error(
                "Instrument metadata could not "
                f"be loaded: {exc}"
            )

        else:

            st.session_state[
                "rg_identified_symbols"
            ] = symbols

            st.session_state[
                "rg_identified_rows"
            ] = rows

    # ======================================
    # PERSIST RESULTS ACROSS STREAMLIT RERUNS
    # ======================================

    previous_symbols = (
        st.session_state.get(
            "rg_identified_symbols"
        )
    )

    if previous_symbols is None:

        st.caption(
            "Identification runs on demand "
            "and does not modify the risk model."
        )
        return

    # Never show identification results
    # belonging to a different allocation.

    if previous_symbols != symbols:

        st.caption(
            "The holdings have changed. "
            "Identify them again to refresh "
            "this table."
        )
        return

    rows = st.session_state.get(
        "rg_identified_rows",
        [],
    )

    if not rows:
        return

    # ======================================
    # IDENTIFICATION TABLE
    # ======================================

    dataframe = pd.DataFrame(
        rows
    )

    st.dataframe(
        dataframe,
        hide_index=True,
        width="stretch",
    )

    identified = sum(
        row["Identification"] == "Identified"
        for row in rows
    )

    specialist = sum(
        row["Analysis"] == "Specialist model required"
        for row in rows
    )

    currencies = {
        row["Currency"]
        for row in rows
        if row["Currency"] != "Unknown"
    }

    st.caption(
        f"{identified}/{len(rows)} instruments identified. "
        f"{specialist} require specialised analytical models. "
        "Market information is provider-reported "
        "or inferred from the ticker."
    )

    # ======================================
    # IMPORTANT FINANCIAL LIMITATIONS
    # ======================================

    if len(currencies) > 1:

        st.warning(
            "Multiple trading currencies detected. "
            "The current portfolio analysis engine "
            "does not yet convert all instruments "
            "to a common base currency."
        )

    if specialist > 0:

        st.warning(
            "Some instruments require specialised "
            "pricing, calendar or risk models. "
            "Their identification does not mean "
            "the current analysis engine can "
            "evaluate them correctly."
        )

    st.caption(
        "ETF look-through and underlying currency "
        "exposure will be integrated separately."
    )
