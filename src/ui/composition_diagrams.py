from base64 import b64encode
from functools import lru_cache
from html import escape
import logging
from math import cos, isfinite, radians, sin
from urllib.request import urlopen

import streamlit as st


CATEGORY_PALETTE = (
    "#407FB3",
    "#A478BD",
    "#299A96",
    "#D1A056",
    "#CE7469",
    "#6B8FB7",
    "#A78562",
    "#72A488",
    "#B16C92",
    "#799CA3",
    "#B7A963",
    "#777EB4",
    "#C18478",
    "#66A7B5",
    "#A48BAE",
    "#91A574",
)

OUTER_PALETTES = {
    "Holdings": (
        "#D491AB", "#9CBE84", "#D9B66F", "#8DA4D5",
        "#A79ACB", "#76BCC1", "#C99577", "#A9B97A",
    ),
    "Sectors": (
        "#73B7CB", "#B299D1", "#D5AA78", "#87B49B",
        "#C88DA4", "#91A6CE", "#B4BB80", "#B99079",
        "#CCA18D", "#7DB7AD", "#B799BD", "#CFB76F",
    ),
    "Geography": (
        "#8DA6D4", "#C88EA3", "#A8BA80", "#D1B08A",
        "#80B8B1", "#AD98C8", "#C99478", "#90B1C3",
        "#D6B77A", "#AF8F92", "#7FA397", "#A79DB3",
    ),
    "Currency": (
        "#B19CD1", "#7CB9AC", "#D3A77F", "#8CADD0",
        "#C78EA7", "#ABB982", "#78B7C8", "#B49A84",
        "#D8B875", "#C6A0BE", "#89A495", "#CC9290",
    ),
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');

.rg-next-intro,
.rg-next-plot-head,
.rg-key,
.rg-period,
.rg-chart-svg,
.st-key-rg_analysis_zone p,
.st-key-rg_analysis_zone h2,
.st-key-rg_analysis_zone h3,
.st-key-rg_analysis_zone h4 {
    font-family: "Manrope", "Segoe UI", sans-serif !important;
}

.rg-next-intro h2 {
    font-weight: 600;
    letter-spacing: -.035em;
}

.rg-next-plot-head {
    margin: 16px 0 12px;
    min-height: 56px;
}

.rg-next-plot-head h3 {
    font-weight: 600;
    font-size: 1.06rem;
    letter-spacing: -.02em;
}

.rg-chart-svg svg {
    display: block;
    width: 100%;
    height: auto;
}

.rg-period {
    color: #A2B6C7;
    font-size: .76rem;
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
}

.rg-key {
    box-sizing: border-box;
    height: 255px;
    padding: 12px 10px 12px 0;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: #3A5366 transparent;
    scrollbar-gutter: stable;
    font-size: .76rem;
    font-weight: 400;
    color: #C6D2DC;
}

.rg-key h4 {
    margin: 0 0 14px;
    color: #EAF2F8;
    font-size: .82rem;
    font-weight: 600;
}

.rg-key-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    margin-bottom: 12px;
}

.rg-key-row > span {
    display: flex;
    align-items: baseline;
    gap: 9px;
    min-width: 0;
    overflow-wrap: anywhere;
}

.rg-key i {
    display: inline-block;
    width: 7px;
    height: 7px;
    flex: 0 0 7px;
    border-radius: 1px;
}

.rg-key b {
    color: #EAF2F8;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

.rg-key-rule {
    height: 1px;
    background: rgba(143, 166, 186, .18);
    margin: 18px 0;
}

.rg-key table {
    width: 100%;
    border-collapse: collapse;
}

.rg-key th,
.rg-key td {
    padding: 0 0 12px 6px;
    text-align: right;
}

.rg-key th {
    font-size: .68rem;
    font-weight: 400;
    color: #A2B6C7;
}

.rg-key th:first-child,
.rg-key td:first-child {
    padding-left: 0;
    text-align: left;
}

.st-key-rg_analysis_zone {
    position: relative;
    isolation: isolate;

    --rg-photo: url("https://images.unsplash.com/photo-1772001936267-b6058748eff4?auto=format&fit=crop&w=2200&q=85");

    --rg-photo-wash: linear-gradient(
        180deg,
        #07111F 0%,
        rgba(7, 17, 31, .48) 22%,
        rgba(7, 17, 31, .36) 52%,
        rgba(7, 17, 31, .55) 78%,
        #07111F 100%
    );

    --rg-soft-zones:
        radial-gradient(ellipse 27% 24% at 22% 16%, #000 52%, transparent 100%),
        radial-gradient(ellipse 27% 24% at 77% 16%, #000 52%, transparent 100%),
        radial-gradient(ellipse 27% 42% at 23% 60%, #000 68%, transparent 100%),
        radial-gradient(ellipse 27% 42% at 77% 60%, #000 68%, transparent 100%);

    background-image: var(--rg-photo-wash), var(--rg-photo);
    background-size: cover;
    background-position: center 55%;
    background-repeat: no-repeat;
}

.st-key-rg_analysis_zone::before {
    content: "";
    position: absolute;
    inset: 0;
    z-index: -1;
    pointer-events: none;
    opacity: 1;

    background-image:
        linear-gradient(rgba(7, 17, 31, .14), rgba(7, 17, 31, .14)),
        var(--rg-photo-wash),
        var(--rg-photo);
    background-size: inherit;
    background-position: inherit;
    background-repeat: inherit;

    filter: blur(5px);
    -webkit-mask-image: var(--rg-soft-zones);
    mask-image: var(--rg-soft-zones);
}

@media (max-width: 640px) {
    .st-key-rg_analysis_zone {
        --rg-soft-zones:
            radial-gradient(ellipse 68% 32% at 50% 28%, #000 65%, transparent 100%),
            radial-gradient(ellipse 68% 37% at 50% 69%, #000 65%, transparent 100%);
    }
}
</style>
"""


@lru_cache(maxsize=1)
def _manrope_font_data():
    url = (
        "https://raw.githubusercontent.com/google/fonts/"
        "main/ofl/manrope/Manrope%5Bwght%5D.ttf"
    )

    try:
        with urlopen(url, timeout=5) as response:
            data = response.read(2_000_000)
    except OSError:
        return ""

    if data[:4] != b"\x00\x01\x00\x00":
        return ""

    return b64encode(data).decode("ascii")


def with_embedded_font(svg):
    if not svg:
        return svg

    font_data = _manrope_font_data()
    if not font_data:
        return svg

    font_style = (
        "<defs><style>"
        "@font-face{"
        "font-family:rGraphManrope;"
        f"src:url('data:font/ttf;base64,{font_data}') format('truetype');"
        "font-weight:200 800;"
        "font-style:normal;"
        "}"
        "text{font-family:rGraphManrope,'Segoe UI',sans-serif;"
        "font-variant-numeric:tabular-nums;}"
        "</style></defs>"
    )
    return svg.replace(">", ">" + font_style, 1)


def outer_colors(totals, view):
    palette = OUTER_PALETTES.get(view, CATEGORY_PALETTE)
    colors = {
        label: color
        for label, color in {
            "Unverified": "#7F8D9D",
            "Not sector-classified": "#B8A68B",
        }.items()
        if label in totals
    }

    labels = sorted(
        (label for label in totals if label not in colors),
        key=lambda label: str(label).casefold(),
    )

    for index, label in enumerate(labels):
        colors[label] = palette[index % len(palette)]

    return colors


def _format_return(value):
    if value is None or not isfinite(value):
        return "", ""

    percent = f"{value:+.2%}"

    if percent in {"+0.00%", "-0.00%"}:
        return "0.00%", "#EAF2F8"

    if value > 0:
        return f"↑ {percent}", "#B9F5D7"

    return f"↓ {percent.replace('-', '−', 1)}", "#FFC8D2"


def build_treemap_svg(holdings, layout, period_returns=None):
    period_returns = period_returns or {}
    tiles = []

    for index, (item, x, y, width, height) in enumerate(layout):
        x += 3.5
        y += 3.5
        width -= 7
        height -= 7

        if width <= 0 or height <= 0:
            continue

        ticker = str(item["ticker"])
        color = escape(str(item["color"]))
        weight = float(item["weight"])
        value = period_returns.get(ticker.strip().upper())
        return_text, return_color = _format_return(value)

        description = f"{ticker} · Weight {weight:.1f}%"
        if return_text:
            description += f" · Historical return {return_text}"

        radius = min(4, width / 2, height / 2)
        rect = (
            f'x="{x:.2f}" y="{y:.2f}" '
            f'width="{width:.2f}" height="{height:.2f}" '
            f'rx="{radius:.2f}"'
        )
        clip_id = f"rg-holding-{index}"
        show_return = bool(return_text) and width >= 100 and height >= 72

        tile = [
            "<g>",
            f"<title>{escape(description)}</title>",
            f'<defs><clipPath id="{clip_id}">'
            f'<rect {rect}/></clipPath></defs>',
            f'<rect {rect} transform="translate(0 2.4)" '
            'fill="#030910" fill-opacity=".72"/>',
            f'<rect {rect} fill="{color}"/>',
            f'<g clip-path="url(#{clip_id})">',
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" '
            f'height="{min(height, 82):.2f}" fill="url(#rg-tile-top)"/>',
        ]

        if show_return:
            shade_height = min(height, 42)
            tile.append(
                f'<rect x="{x:.2f}" y="{y + height - shade_height:.2f}" '
                f'width="{width:.2f}" height="{shade_height:.2f}" '
                'fill="url(#rg-tile-bottom)"/>'
            )

        tile.extend([
            "</g>",
            f'<rect {rect} fill="none" stroke="#F4F8FC" '
            'stroke-opacity=".42" stroke-width=".85"/>',
        ])

        if width >= 64 and height >= 54:
            limit = max(3, int((width - 24) / 12))
            name = ticker
            if len(name) > limit:
                name = name[:limit - 1] + "…"

            tile.append(
                f'<text x="{x + 12:.1f}" y="{y + 27:.1f}" '
                'fill="#F7FAFF" font-size="22" font-weight="800" '
                'letter-spacing="-.45">'
                f'{escape(name)}</text>'
                f'<text x="{x + 12:.1f}" y="{y + 46:.1f}" '
                'fill="#EDF4FA" font-size="14" font-weight="500">'
                f'{weight:.1f}%</text>'
            )

        if show_return:
            tile.append(
                f'<text x="{x + 12:.1f}" y="{y + height - 13:.1f}" '
                f'fill="{return_color}" font-size="13" font-weight="700">'
                f'{escape(return_text)}</text>'
            )

        tile.append("</g>")
        tiles.append("".join(tile))

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 560 310" role="img" '
        'aria-label="Holdings allocation and historical returns" '
        'font-family="Manrope, Segoe UI, sans-serif" '
        'style="font-variant-numeric:tabular-nums">'
        '<defs>'
        '<linearGradient id="rg-tile-top" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#081320" stop-opacity=".48"/>'
        '<stop offset="52%" stop-color="#081320" stop-opacity=".44"/>'
        '<stop offset="100%" stop-color="#081320" stop-opacity="0"/>'
        '</linearGradient>'
        '<linearGradient id="rg-tile-bottom" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#081320" stop-opacity="0"/>'
        '<stop offset="58%" stop-color="#081320" stop-opacity=".54"/>'
        '<stop offset="100%" stop-color="#081320" stop-opacity=".58"/>'
        '</linearGradient>'
        '</defs>'
        + "".join(tiles)
        + "</svg>"
    )


def build_rings_svg(holdings, totals, colors):
    center_x, center_y = 240, 170

    inner_items = [
        (str(item["ticker"]), float(item["weight"]), item["color"])
        for item in holdings
        if float(item["weight"]) > 0
    ]
    outer_items = [
        (str(name), float(weight), colors.get(name, "#7F8D9D"))
        for name, weight in sorted(
            totals.items(),
            key=lambda item: (-float(item[1]), str(item[0])),
        )
        if float(weight) > 0
    ]

    if not inner_items or not outer_items:
        return None

    def point(radius, angle):
        angle = radians(angle - 90)
        return center_x + radius * cos(angle), center_y + radius * sin(angle)

    def coordinates(radius, angle):
        x, y = point(radius, angle)
        return f"{x:.3f},{y:.3f}"

    def arc(start, end, inside, outside):
        if end - start >= 359.999:
            return (
                f"M240,{170 - outside} "
                f"A{outside},{outside} 0 1 1 240,{170 + outside} "
                f"A{outside},{outside} 0 1 1 240,{170 - outside} Z "
                f"M240,{170 - inside} "
                f"A{inside},{inside} 0 1 0 240,{170 + inside} "
                f"A{inside},{inside} 0 1 0 240,{170 - inside} Z"
            )

        gap = min(.55, (end - start) * .06)
        start += gap
        end -= gap
        large = int(end - start > 180)

        return (
            f"M{coordinates(outside, start)} "
            f"A{outside},{outside} 0 {large} 1 {coordinates(outside, end)} "
            f"L{coordinates(inside, end)} "
            f"A{inside},{inside} 0 {large} 0 {coordinates(inside, start)} Z"
        )

    def draw_ring(items, inside, outside):
        total = sum(weight for _, weight, _ in items)
        start = 0.0
        paths = []
        markers = []

        for name, weight, color in items:
            end = start + 360 * weight / total
            path = arc(start, end, inside, outside)
            safe_color = escape(str(color))

            paths.append(
                f'<path d="{path}" fill="{safe_color}" fill-rule="evenodd">'
                f'<title>{escape(name)} · {weight:.1f}%</title></path>'
                f'<path d="{path}" fill="url(#rg-ring-finish)" '
                'fill-rule="evenodd" stroke="#EAF2F8" '
                'stroke-width=".65" stroke-opacity=".16"/>'
            )

            midpoint = 60 if end - start >= 359.999 else (start + end) / 2
            markers.append((name, safe_color, midpoint))
            start = end

        return "".join(paths), markers

    inner_svg, _ = draw_ring(inner_items, 50, 77)
    outer_svg, markers = draw_ring(outer_items, 87, 116)

    left, right = [], []
    for name, color, angle in markers[:6]:
        x, y = point(117, angle)
        arm_x, arm_y = point(128, angle)
        side = right if x >= center_x else left
        side.append({
            "name": name,
            "color": color,
            "x": x,
            "y": y,
            "arm_x": arm_x,
            "arm_y": arm_y,
        })

    callouts = []

    for on_right, side in ((False, left), (True, right)):
        side.sort(key=lambda item: item["arm_y"])
        y_positions = []

        for item in side:
            previous = y_positions[-1] if y_positions else 0
            y_positions.append(max(32, item["arm_y"], previous + 32))

        if y_positions and y_positions[-1] > 305:
            y_positions[-1] = 305
            for index in range(len(y_positions) - 2, -1, -1):
                y_positions[index] = min(
                    y_positions[index],
                    y_positions[index + 1] - 32,
                )

        text_x = 377 if on_right else 103
        elbow_x = 364 if on_right else 116
        end_x = 371 if on_right else 109
        anchor = "start" if on_right else "end"

        for item, y in zip(side, y_positions):
            name = item["name"]
            short_name = name if len(name) <= 11 else name[:10].rstrip() + "…"
            color = item["color"]

            callouts.append(
                f'<path d="M{item["x"]:.1f},{item["y"]:.1f} '
                f'L{item["arm_x"]:.1f},{item["arm_y"]:.1f} '
                f'L{elbow_x},{y:.1f} H{end_x}" '
                f'stroke="{color}" stroke-width="1" '
                'stroke-opacity=".88" stroke-linecap="round" fill="none"/>'
                f'<circle cx="{item["x"]:.1f}" cy="{item["y"]:.1f}" '
                f'r="1.7" fill="{color}"/>'
                f'<text x="{text_x}" y="{y + 4:.1f}" text-anchor="{anchor}" '
                'fill="#F4F8FC" font-size="14" font-weight="600">'
                f'<title>{escape(name)}</title>{escape(short_name)}</text>'
            )

    capital = sum(weight for _, weight, _ in inner_items)

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 480 340" role="img" '
        'aria-label="Holdings and portfolio exposures" '
        'font-family="Manrope, Segoe UI, sans-serif">'
        '<defs>'
        '<linearGradient id="rg-ring-finish" gradientUnits="userSpaceOnUse" '
        'x1="0" y1="54" x2="0" y2="286">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity=".14"/>'
        '<stop offset="45%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#07111F" stop-opacity=".20"/>'
        '</linearGradient>'
        '<filter id="rg-ring-shadow" x="-14%" y="-14%" '
        'width="128%" height="132%">'
        '<feDropShadow dx="0" dy="2.5" stdDeviation="1.5" '
        'flood-color="#030910" flood-opacity=".56"/>'
        '</filter>'
        '</defs>'
        '<g filter="url(#rg-ring-shadow)">'
        + inner_svg
        + outer_svg
        + '</g><circle cx="240" cy="170" r="48" '
        'fill="#0B1725" fill-opacity=".92"/>'
        '<text x="240" y="178" text-anchor="middle" fill="#F4F8FC" '
        'font-size="23" font-weight="700">'
        f'{capital:.0f}%</text>'
        + "".join(callouts)
        + "</svg>"
    )


def build_key_html(view, holdings, totals, colors):
    def dot(color):
        return f'<i aria-hidden="true" style="background:{escape(str(color))}"></i>'

    if view == "Holdings":
        rows = []

        for item in holdings:
            ticker = str(item["ticker"])
            weight = float(item["weight"])
            if weight <= 0:
                continue

            rows.append(
                '<tr>'
                f'<td>{escape(ticker)}</td>'
                f'<td>{dot(item["color"])}</td>'
                f'<td>{dot(colors.get(ticker, "#7F8D9D"))}</td>'
                f'<td><b>{weight:.1f}%</b></td>'
                '</tr>'
            )

        return (
            '<div class="rg-key" aria-label="Holdings legend">'
            '<h4>Holdings</h4>'
            '<table><thead><tr>'
            '<th></th><th>Inner</th><th>Outer</th><th>Weight</th>'
            '</tr></thead><tbody>'
            + "".join(rows)
            + '</tbody></table></div>'
        )

    def key_row(label, weight, color):
        return (
            '<div class="rg-key-row">'
            f'<span>{dot(color)}{escape(str(label))}</span>'
            f'<b>{float(weight):.1f}%</b></div>'
        )

    outer_rows = "".join(
        key_row(label, weight, colors.get(label, "#7F8D9D"))
        for label, weight in sorted(
            totals.items(),
            key=lambda item: (-float(item[1]), str(item[0])),
        )
        if float(weight) > 0
    )
    inner_rows = "".join(
        key_row(item["ticker"], item["weight"], item["color"])
        for item in holdings
        if float(item["weight"]) > 0
    )

    return (
        '<div class="rg-key" aria-label="Exposure legend">'
        f'<h4>Outer · {escape(view)}</h4>'
        + outer_rows
        + '<div class="rg-key-rule"></div>'
        '<h4>Inner · Holdings</h4>'
        + inner_rows
        + "</div>"
    )


@st.cache_data(ttl=900, max_entries=32, show_spinner=False)
def _load_composition_returns(tickers, start_date, end_date, currency):
    from src.global_portfolio_data import (
        run_global_portfolio_data,
        specs_from_registry,
    )
    from src.instruments.registry import build_instrument_registry
    from src.ui.global_risk_v2 import CALENDARS_V2

    missing_calendars = [
        ticker for ticker in tickers if ticker not in CALENDARS_V2
    ]
    if missing_calendars:
        raise ValueError(
            "Market calendar not verified for " + ", ".join(missing_calendars)
        )

    registry = build_instrument_registry(
        list(tickers),
        include_funds=False,
        include_figi=False,
    )
    instruments = specs_from_registry(
        registry,
        {ticker: CALENDARS_V2[ticker] for ticker in tickers},
    )
    data = run_global_portfolio_data(
        instruments=instruments,
        start_date=start_date,
        end_date=end_date,
        base_currency=currency,
        holding_symbols=tickers,
        min_common_prices=2,
        max_fx_age_days=4,
    )

    prices = data.base_prices
    changes = {}

    for ticker in tickers:
        first = float(prices[ticker].iat[0])
        last = float(prices[ticker].iat[-1])
        if isfinite(first) and isfinite(last) and first > 0 and last > 0:
            changes[ticker] = last / first - 1

    if not changes:
        raise ValueError("No valid historical returns could be calculated.")

    period = (
        f"{prices.index[0]:%d %b %Y} → "
        f"{prices.index[-1]:%d %b %Y} · {data.base_currency}"
    )
    return changes, period


def read_period_returns(state, context):
    state["composition_return_error"] = None

    if not context or not context.get("start_date"):
        return {}, ""

    tickers = tuple(sorted(
        str(ticker).strip().upper()
        for ticker in context.get("tickers", [])
    ))

    if len(tickers) < 2 or not all(tickers) or len(tickers) != len(set(tickers)):
        return {}, ""

    try:
        weights = {
            str(ticker).strip().upper(): float(weight)
            for ticker, weight in context.get("weights", {}).items()
        }
    except (AttributeError, TypeError, ValueError):
        return {}, ""

    if (
        set(weights) != set(tickers)
        or any(not isfinite(weight) or weight <= 0 for weight in weights.values())
        or abs(sum(weights.values()) - 1) > 1e-6
    ):
        return {}, ""

    end_date = context.get("end_date")
    try:
        return _load_composition_returns(
            tickers,
            str(context["start_date"]),
            str(end_date) if end_date else None,
            str(context.get("base_currency") or "EUR").strip().upper(),
        )
    except Exception as error:
        detail = f"{type(error).__name__}: {error}"
        state["composition_return_error"] = detail
        logging.getLogger(__name__).warning("Treemap returns: %s", detail)
        return {}, "Historical returns unavailable"


def build_allocation_summary(holdings):
    """Keep compatibility with older setup code."""
    ordered = sorted(holdings, key=lambda item: -float(item["weight"]))
    if not ordered:
        return ""

    largest = ordered[0]
    top_two = ordered[:2]
    names = " + ".join(str(item["ticker"]) for item in top_two)
    weight = sum(float(item["weight"]) for item in top_two)

    return (
        '<div class="rg-allocation-summary">'
        '<div>Largest holding '
        f'<strong>{float(largest["weight"]):.1f}%</strong> '
        f'{escape(str(largest["ticker"]))}</div>'
        '<div>Top-two weight '
        f'<strong>{weight:.1f}%</strong> {escape(names)}</div>'
        '</div>'
    )