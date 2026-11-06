
"""rGraph portfolio composition and exposure visualizations."""

from collections import defaultdict
from html import escape
from math import cos, sin, radians, isfinite

import streamlit as st


# ==========================================
# VISUAL DESIGN
# ==========================================

HOLDING_COLORS = (
    "#35C7FF",
    "#24C8B5",
    "#578ED9",
    "#96ABE4",
    "#45A8BA",
    "#7E94CC",
    "#68CABB",
    "#7CA6D5",
    "#83B6C8",
    "#AAB9DA",
)

CATEGORY_COLORS = (
    "#31BCEB",
    "#20C7AD",
    "#6897E5",
    "#A2AFE7",
    "#3C9DAF",
    "#7F85C9",
    "#6DC3CF",
    "#B3A4C7",
    "#79B9A4",
    "#C3AF8F",
)

CLASS_COLORS = {
    "Equities": "#1C729E",
    "Government bonds": "#277F83",
    "Bonds": "#327C83",
    "Gold": "#646DAD",
    "Commodities": "#596CAC",
    "Cash": "#467F90",
    "Digital assets": "#5A70A4",
    "Foreign exchange": "#657B98",
    "Derivatives": "#6B7798",
    "Other assets": "#526879",
    "Unverified": "#46566B",
}

UNVERIFIED = "Unverified"
NOT_SECTOR = "Not sector-classified"

# Instrument-level references for the default portfolio.
# These are not ETF constituent or sector exposures.

DEFAULT_REFERENCE = {
    "SPY": ("Equities", "USD"),
    "QQQ": ("Equities", "USD"),
    "TLT": ("Government bonds", "USD"),
    "GLD": ("Gold", "USD"),
}

ASSET_MAP = {
    "stockposition": "Equities",
    "bondposition": "Bonds",
    "cashposition": "Cash",
    "preferredposition": "Equities",
    "convertibleposition": "Bonds",
    "otherposition": "Other assets",
}

DIRECT_CLASS = {
    "EQUITY": "Equities",
    "BOND": "Bonds",
    "CRYPTOCURRENCY": "Digital assets",
    "CURRENCY": "Foreign exchange",
    "FUTURE": "Derivatives",
    "OPTION": "Derivatives",
    "WARRANT": "Derivatives",
    "ETN": "Other assets",
}

VIEW_TITLES = {
    "Holdings": "Allocation by instrument",
    "Sectors": "Allocation by economic sector",
    "Geography": "Allocation by geography",
    "Currency": "Allocation by trading currency",
}

VIEW_NOTES = {
    "Holdings":
        "Instrument allocation grouped by available asset classes.",
    "Sectors":
        "Fund sector exposures are used where reported. "
        "Missing data remains unverified.",
    "Geography":
        "Direct equities use issuer country. "
        "ETF geographic look-through is not yet available.",
    "Currency":
        "Trading currency, not underlying economic FX exposure.",
}


VISUAL_CSS = """
<style>

.rg-next-intro {
    min-height: 116px;
    padding: 6px 0 8px;
}

.rg-next-intro h2 {
    margin: 0 0 9px !important;
    color: #EAF2F8;
    font-size: clamp(1.8rem, 2.3vw, 2.3rem);
    letter-spacing: -.045em;
    line-height: 1.18;
    font-weight: 750;
}

.rg-next-intro p {
    margin: 0 0 18px !important;
    color: #98AFC0;
    font-size: .86rem;
}

.rg-next-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 7px 24px;
    color: #8399AC;
    font-size: .78rem;
}

.rg-next-meta strong {
    margin-left: 7px;
    color: #EAF2F8;
    font-size: .91rem;
}

.rg-next-plot-head {
    min-height: 64px;
    margin: 23px 0 8px;
}

.rg-next-plot-head h3 {
    margin: 0 0 5px !important;
    color: #EAF2F8;
    font-size: 1.23rem;
    font-weight: 750;
    letter-spacing: -.035em;
}

.rg-next-plot-head p {
    margin: 0 !important;
    color: #8FA6BA;
    font-size: .81rem;
}

.rg-next-legend-heading {
    margin: 7px 0 12px;
    font-size: .76rem;
    font-weight: 700;
    color: #EAF2F8;
}

.rg-next-legend-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    margin-bottom: 9px;
    color: #AEC1D0;
    font-size: .75rem;
}

.rg-next-legend-name {
    display: flex;
    align-items: baseline;
    gap: 7px;
    min-width: 0;
    overflow-wrap: anywhere;
}

.rg-next-legend-name i {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 2px;
    flex: 0 0 7px;
}

.rg-next-legend-row b {
    color: #EAF2F8;
    white-space: nowrap;
}

.rg-next-coverage {
    border-top: 1px solid rgba(143,166,186,.19);
    margin-top: 10px;
    padding-top: 11px;
    color: #8FA6BA;
    font-size: .72rem;
}

.rg-next-description {
    color: #819AAD;
    font-size: .73rem;
    line-height: 1.55;
    margin: 12px 0 8px;
}

.st-key-rg_composition_view button {
    background: transparent !important;
    border: 0 !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    color: #98ADC0 !important;
    font-size: .79rem !important;
    padding: 9px 6px !important;
}

.st-key-rg_composition_view button[aria-checked="true"],
.st-key-rg_composition_view button[aria-pressed="true"] {
    color: #35C7FF !important;
    border-bottom: 2px solid #35C7FF !important;
}

</style>
"""


# ==========================================
# INSTRUMENT INTELLIGENCE
# ==========================================

@st.cache_data(
    ttl=3600,
    max_entries=48,
    show_spinner=False,
)
def _load_records(symbols):
    """
    Retrieve instrument and fund metadata.

    This runs when the ticker selection changes
    or the cache expires, not when weights change.
    """

    from src.instruments.registry import (
        build_instrument_registry,
    )

    registry = build_instrument_registry(
        list(symbols),
        include_funds=True,
        include_figi=False,
    )

    return registry.records


def _valid_fractions(raw):
    """
    Validate incomplete exposure distributions.
    Never inflate partial data to 100%.
    """

    if not isinstance(raw, dict) or not raw:
        return {}

    fractions = {}

    for name, raw_value in raw.items():

        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            return {}

        if (
            not isfinite(value)
            or value < 0
            or value > 1.005
        ):
            return {}

        if value > 0:
            key = str(name).strip()

            if not key:
                return {}

            fractions[key] = (
                fractions.get(key, 0.0)
                + value
            )

    total = sum(fractions.values())

    if not fractions or total > 1.005:
        return {}

    if total > 1:
        return {
            key: value / total
            for key, value in fractions.items()
        }

    return fractions


def _clean_label(value):

    return " ".join(
        str(value)
        .replace("_", " ")
        .split()
    ).title()


# ==========================================
# ASSET CLASS CLASSIFICATION
# ==========================================

def _asset_mix(symbol, record):

    if symbol in {"TLT", "GLD"}:
        return {
            DEFAULT_REFERENCE[symbol][0]: 1.0
        }

    profile = getattr(
        record,
        "profile",
        None,
    )

    qt = str(
        getattr(profile, "quote_type", "")
        or ""
    ).upper()

    fund = getattr(
        record,
        "fund",
        None,
    )

    if (
        qt in {"ETF", "MUTUALFUND"}
        and fund is not None
    ):

        source = _valid_fractions(
            getattr(
                fund,
                "asset_classes",
                {},
            )
        )

        if source:

            result = defaultdict(float)

            for name, value in source.items():

                label = ASSET_MAP.get(
                    name.lower().replace("_", "")
                )

                result[
                    label or "Other assets"
                ] += value

            missing = max(
                0.0,
                1.0 - sum(result.values()),
            )

            if missing > 1e-6:
                result[UNVERIFIED] += missing

            return dict(result)

    if symbol in DEFAULT_REFERENCE:
        return {
            DEFAULT_REFERENCE[symbol][0]: 1.0
        }

    if getattr(
        profile,
        "status",
        None,
    ) != "classified":

        return {
            UNVERIFIED: 1.0
        }

    return {
        DIRECT_CLASS.get(
            qt,
            UNVERIFIED,
        ): 1.0
    }


# ==========================================
# SELECTED EXPOSURE DIMENSION
# ==========================================

def _dimension_mix(
    symbol,
    record,
    view,
    asset_class,
):

    if view == "Holdings":
        return {
            symbol: 1.0
        }

    profile = getattr(
        record,
        "profile",
        None,
    )

    qt = str(
        getattr(profile, "quote_type", "")
        or ""
    ).upper()

    if view == "Currency":

        currency = getattr(
            profile,
            "currency",
            None,
        )

        if (
            not currency
            and symbol in DEFAULT_REFERENCE
        ):
            currency = (
                DEFAULT_REFERENCE[symbol][1]
            )

        return (
            {str(currency).upper(): 1.0}
            if currency
            else {UNVERIFIED: 1.0}
        )

    if view == "Geography":

        if qt == "EQUITY":

            country = getattr(
                profile,
                "issuer_country",
                None,
            )

            return (
                {str(country): 1.0}
                if country
                else {UNVERIFIED: 1.0}
            )

        # ETF domicile is not the geography
        # of its underlying investments.

        return {
            UNVERIFIED: 1.0
        }

    if view == "Sectors":

        if asset_class in {
            "Government bonds",
            "Bonds",
            "Gold",
            "Commodities",
            "Cash",
            "Digital assets",
            "Foreign exchange",
            "Derivatives",
        }:

            return {
                NOT_SECTOR: 1.0
            }

        if qt == "EQUITY":

            sector = getattr(
                profile,
                "sector",
                None,
            )

            return (
                {_clean_label(sector): 1.0}
                if sector
                else {UNVERIFIED: 1.0}
            )

        fund = getattr(
            record,
            "fund",
            None,
        )

        if (
            fund is not None
            and asset_class == "Equities"
        ):

            sectors = _valid_fractions(
                getattr(
                    fund,
                    "sectors",
                    {},
                )
            )

            if sectors:

                result = defaultdict(float)

                for name, fraction in (
                    sectors.items()
                ):

                    result[
                        _clean_label(name)
                    ] += fraction

                missing = max(
                    0.0,
                    1.0 - sum(result.values()),
                )

                if missing > 1e-6:
                    result[UNVERIFIED] += missing

                return dict(result)

        return {
            UNVERIFIED: 1.0
        }

    raise ValueError(
        f"Unknown view: {view}"
    )


# ==========================================
# AGGREGATE PORTFOLIO EXPOSURES
# ==========================================

def build_composition_data(
    portfolio_inputs,
    records,
    view,
):
    """
    Aggregate classifications by holding
    and underlying asset category.

    Output amounts are portfolio percentages.
    """

    classes = defaultdict(float)

    groups = defaultdict(
        lambda: defaultdict(float)
    )

    totals = defaultdict(float)

    holdings = []

    for index, (
        raw_symbol,
        raw_weight,
    ) in enumerate(portfolio_inputs):

        symbol = (
            str(raw_symbol)
            .strip()
            .upper()
        )

        try:
            weight = (
                float(raw_weight) * 100
            )
        except (TypeError, ValueError):
            continue

        if (
            not symbol
            or not isfinite(weight)
            or weight <= 0
        ):
            continue

        holdings.append({
            "ticker": symbol,
            "weight": weight,
            "color": HOLDING_COLORS[
                index % len(HOLDING_COLORS)
            ],
        })

        record = records.get(symbol)

        asset_distribution = _asset_mix(
            symbol,
            record,
        )

        for asset_class, asset_fraction in (
            asset_distribution.items()
        ):

            allocation = (
                weight * asset_fraction
            )

            if allocation <= 0:
                continue

            classes[
                asset_class
            ] += allocation

            dimension_distribution = (
                _dimension_mix(
                    symbol,
                    record,
                    view,
                    asset_class,
                )
            )

            for category, category_fraction in (
                dimension_distribution.items()
            ):

                part = (
                    allocation * category_fraction
                )

                groups[
                    asset_class
                ][category] += part

                totals[category] += part

    return (
        holdings,
        dict(classes),
        {
            key: dict(value)
            for key, value in groups.items()
        },
        dict(totals),
    )


# ==========================================
# TREEMAP
# ==========================================

def _treemap_layout(
    items,
    x=0.0,
    y=0.0,
    width=560.0,
    height=310.0,
):

    if not items:
        return []

    if len(items) == 1:
        return [
            (
                items[0],
                x,
                y,
                width,
                height,
            )
        ]

    first = items[0]
    rest = items[1:]

    ratio = (
        first["weight"]
        / sum(
            item["weight"]
            for item in items
        )
    )

    if width >= height * .9:

        cut = width * ratio

        return [
            (
                first,
                x,
                y,
                cut,
                height,
            )
        ] + _treemap_layout(
            rest,
            x + cut,
            y,
            width - cut,
            height,
        )

    cut = height * ratio

    return [
        (
            first,
            x,
            y,
            width,
            cut,
        )
    ] + _treemap_layout(
        rest,
        x,
        y + cut,
        width,
        height - cut,
    )


def build_treemap_svg(holdings):

    shapes = []

    for item, x, y, w, h in (
        _treemap_layout(holdings)
    ):

        padding = 3.5

        x += padding
        y += padding

        w = max(
            0,
            w - 2 * padding,
        )

        h = max(
            0,
            h - 2 * padding,
        )

        ticker = escape(
            item["ticker"]
        )

        weight = item["weight"]
        color = item["color"]

        shapes.append(
            f'<g><title>{ticker}: {weight:.1f}%</title>'
            f'<rect x="{x:.2f}" y="{y:.2f}" '
            f'width="{w:.2f}" height="{h:.2f}" '
            f'rx="4" fill="{color}" '
            f'fill-opacity=".9"/>'
        )

        if w >= 75 and h >= 54:

            font = (
                23 if w >= 125 else 16
            )

            shapes.append(
                f'<text x="{x + 13:.1f}" '
                f'y="{y + 28:.1f}" '
                f'font-size="{font}" '
                f'font-weight="700" '
                f'fill="#07111F" '
                f'font-family="Manrope,sans-serif">'
                f'{ticker}</text>'
                f'<text x="{x + 13:.1f}" '
                f'y="{y + 50:.1f}" '
                f'font-size="13" '
                f'fill="#07111F" '
                f'font-family="Manrope,sans-serif">'
                f'{weight:.1f}%</text>'
            )

        shapes.append("</g>")

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 560 310" '
        'role="img" '
        'aria-label="Portfolio holdings allocation">'
        + "".join(shapes)
        + "</svg>"
    )


# ==========================================
# SUNBURST GEOMETRY
# ==========================================

def _polar(radius, degrees):

    angle = radians(
        degrees - 90
    )

    return (
        160 + radius * cos(angle),
        160 + radius * sin(angle),
    )


def _ring_path(
    start,
    end,
    inner_radius,
    outer_radius,
):

    if end - start < .02:
        return ""

    if end - start >= 359.99:
        end = start + 359.99

    gap = min(
        .7,
        (end - start) * .08,
    )

    start += gap
    end -= gap

    if end <= start:
        return ""

    a = _polar(
        outer_radius,
        start,
    )

    b = _polar(
        outer_radius,
        end,
    )

    c = _polar(
        inner_radius,
        end,
    )

    d = _polar(
        inner_radius,
        start,
    )

    large = int(
        end - start > 180
    )

    return (
        f"M {a[0]:.3f} {a[1]:.3f} "
        f"A {outer_radius} {outer_radius} "
        f"0 {large} 1 "
        f"{b[0]:.3f} {b[1]:.3f} "
        f"L {c[0]:.3f} {c[1]:.3f} "
        f"A {inner_radius} {inner_radius} "
        f"0 {large} 0 "
        f"{d[0]:.3f} {d[1]:.3f} Z"
    )


def _category_palette(
    totals,
    view,
    holdings,
):

    if view == "Holdings":

        return {
            item["ticker"]: item["color"]
            for item in holdings
        }

    ordered = sorted(
        totals,
        key=lambda name: (
            -totals[name],
            name,
        ),
    )

    colors = {}
    index = 0

    for category in ordered:

        if category == UNVERIFIED:
            colors[category] = "#64748B"

        elif category == NOT_SECTOR:
            colors[category] = "#58758A"

        else:

            colors[category] = (
                CATEGORY_COLORS[
                    index % len(CATEGORY_COLORS)
                ]
            )

            index += 1

    return colors


def build_sunburst_svg(
    classes,
    groups,
    totals,
    colors,
    view,
):

    total = sum(classes.values())

    if total <= 0:
        return None

    shapes = []
    angle = 0.0

    ordered_classes = sorted(
        classes.items(),
        key=lambda item: -item[1],
    )

    for asset_class, amount in ordered_classes:

        end = (
            angle
            + 360 * amount / total
        )

        inner_path = _ring_path(
            angle,
            end,
            56,
            81,
        )

        if inner_path:

            color = CLASS_COLORS.get(
                asset_class,
                CLASS_COLORS[UNVERIFIED],
            )

            shapes.append(
                f'<path d="{inner_path}" '
                f'fill="{color}">'
                f'<title>'
                f'{escape(asset_class)}: '
                f'{amount:.1f}%'
                f'</title></path>'
            )

        subsection = angle

        members = groups.get(
            asset_class,
            {},
        )

        for category, value in sorted(
            members.items(),
            key=lambda item: -item[1],
        ):

            sub_end = (
                subsection
                + 360 * value / total
            )

            outer_path = _ring_path(
                subsection,
                sub_end,
                98,
                134,
            )

            if outer_path:

                color = colors.get(
                    category,
                    "#64748B",
                )

                shapes.append(
                    f'<path d="{outer_path}" '
                    f'fill="{color}">'
                    f'<title>'
                    f'{escape(category)}: '
                    f'{value:.1f}%'
                    f'</title></path>'
                )

            subsection = sub_end

        angle = end

    center_label = escape(
        view.upper()
    )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 320 320" '
        'role="img" '
        f'aria-label="Portfolio exposures: {escape(view)}">'
        + "".join(shapes)
        + '<text x="160" y="153" '
        'text-anchor="middle" '
        'fill="#91A7BA" '
        'font-family="Manrope,sans-serif" '
        'font-size="11" letter-spacing="1">'
        f'{center_label}</text>'
        '<text x="160" y="183" '
        'text-anchor="middle" '
        'fill="#EAF2F8" '
        'font-family="Manrope,sans-serif" '
        'font-size="26" font-weight="700">'
        f'{total:.0f}%</text>'
        '</svg>'
    )


# ==========================================
# DYNAMIC LEGEND
# ==========================================

def _legend_html(
    totals,
    classes,
    colors,
    view,
):

    ordered = sorted(
        totals.items(),
        key=lambda item: -item[1],
    )

    rows = []

    for category, value in ordered[:7]:

        color = colors.get(
            category,
            "#64748B",
        )

        rows.append(
            '<div class="rg-next-legend-row">'
            '<span class="rg-next-legend-name">'
            f'<i style="background:{color}"></i>'
            f'{escape(category)}'
            '</span>'
            f'<b>{value:.1f}%</b>'
            '</div>'
        )

    if len(ordered) > 7:

        remaining = sum(
            value
            for _, value in ordered[7:]
        )

        count = len(ordered) - 7

        rows.append(
            '<div class="rg-next-legend-row">'
            f'<span>+{count} other categories</span>'
            f'<b>{remaining:.1f}%</b>'
            '</div>'
        )

    unverified = totals.get(
        UNVERIFIED,
        0.0,
    )

    asset_parts = [
        f"{escape(name)} {value:.1f}%"
        for name, value in sorted(
            classes.items(),
            key=lambda item: -item[1],
        )
    ]

    asset_summary = " / ".join(
        asset_parts
    )

    return (
        '<div class="rg-next-legend-heading">'
        f'{escape(VIEW_TITLES[view])}'
        '</div>'
        + "".join(rows)
        + '<div class="rg-next-coverage">'
        f'Unverified: {unverified:.1f}%'
        '<div style="margin-top:8px">'
        f'Asset classes: {asset_summary}'
        '</div></div>'
    )


# ==========================================
# STREAMLIT LAYOUT
# ==========================================

def render_portfolio_composition(
    portfolio_inputs,
    configuration_is_valid,
    weight_sum=0.0,
    benchmark_ticker="SPY",
):

    st.html(VISUAL_CSS)

    symbols = tuple(
        dict.fromkeys(
            str(ticker).strip().upper()
            for ticker, weight in portfolio_inputs
            if (
                str(ticker).strip()
                and float(weight) > 0
            )
        )
    )

    valid = (
        configuration_is_valid
        and abs(weight_sum - 1.0) < 1e-4
    )

    records = {}
    provider_failed = False

    if valid and symbols:

        try:
            records = _load_records(
                symbols
            )

        except Exception:
            provider_failed = True

    # ======================================
    # MAIN HEADINGS
    # ======================================

    left_intro, right_intro = st.columns(
        [1, 1],
        gap="large",
    )

    with left_intro:

        st.html(
            '<div class="rg-next-intro">'
            '<h2>Portfolio Setup</h2>'
            '<p>'
            'Review your allocation before '
            'running portfolio analytics.'
            '</p>'
            '<div class="rg-next-meta">'
            f'<span>Assets '
            f'<strong>{len(symbols)}</strong></span>'
            f'<span>Weight '
            f'<strong>{weight_sum * 100:.1f}%'
            '</strong></span>'
            f'<span>Benchmark '
            f'<strong>{escape(str(benchmark_ticker))}'
            '</strong></span>'
            '</div></div>'
        )

    with right_intro:

        st.html(
            '<div class="rg-next-intro">'
            '<h2>Portfolio Composition</h2>'
            '<p>'
            'Explore allocation by instrument '
            'and available exposures.'
            '</p></div>'
        )

        view = st.segmented_control(
            "Composition classification",
            options=[
                "Holdings",
                "Sectors",
                "Geography",
                "Currency",
            ],
            default="Holdings",
            key="rg_composition_view",
            label_visibility="collapsed",
            width="stretch",
        ) or "Holdings"

    # ======================================
    # CALCULATE VIEW
    # ======================================

    (
        holdings,
        classes,
        groups,
        totals,
    ) = build_composition_data(
        portfolio_inputs,
        records,
        view,
    )

    colors = _category_palette(
        totals,
        view,
        holdings,
    )

    # ======================================
    # PLOTS
    # ======================================

    left, right = st.columns(
        [1, 1],
        gap="large",
    )

    with left:

        st.html(
            '<div class="rg-next-plot-head">'
            '<h3>Holdings allocation</h3>'
            '<p>'
            'Position sizes, proportional '
            'to portfolio weights.'
            '</p></div>'
        )

        if valid and holdings:

            st.image(
                build_treemap_svg(holdings),
                width="stretch",
            )

        else:

            st.caption(
                "Complete a valid allocation "
                "to display holdings."
            )

    with right:

        st.html(
            '<div class="rg-next-plot-head">'
            '<h3>Exposure breakdown</h3>'
            '<p>'
            'Asset classes and selected '
            'portfolio classification.'
            '</p></div>'
        )

        if valid and totals:

            ring_col, legend_col = st.columns(
                [1.35, 1],
                gap="small",
            )

            with ring_col:

                svg = build_sunburst_svg(
                    classes,
                    groups,
                    totals,
                    colors,
                    view,
                )

                if svg:

                    st.image(
                        svg,
                        width=305,
                    )

            with legend_col:

                st.html(
                    _legend_html(
                        totals,
                        classes,
                        colors,
                        view,
                    )
                )

            st.html(
                '<div class="rg-next-description">'
                + escape(VIEW_NOTES[view])
                + '</div>'
            )

            if provider_failed:

                st.caption(
                    "Live classifications unavailable. "
                    "Showing reference classifications "
                    "and unverified exposures."
                )

        else:

            st.caption(
                "Complete a valid allocation "
                "to display exposures."
            )
