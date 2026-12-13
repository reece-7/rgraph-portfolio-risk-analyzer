
from html import escape

import streamlit as st


class AnalysisProgress:
    """
    Display progress across completed pipeline stages
    without a loading spinner.
    """

    STAGES = (
        "Downloading and validating market data",
        "Building historical portfolio analytics",
        "Running parametric Monte Carlo scenarios",
        "Running bootstrap Monte Carlo scenarios",
        "Optimizing portfolio allocation",
        "Evaluating rebalancing strategies and costs",
        "Measuring benchmark sensitivity",
        "Finalizing dashboard results",
    )

    def __init__(self):
        self._slot = st.empty()
        self._completed = 0
        self.update("Preparing portfolio analysis")

    def update(
        self,
        label,
        state="running",
        expanded=False,
    ):
        total = len(self.STAGES)
        label = str(label)

        if state == "complete":
            self._completed = total

            headline = "Portfolio analysis complete"
            detail = f"{total} of {total} stages completed"
            css_state = "complete"

        elif state == "error":
            headline = label
            detail = (
                f"Stopped after {self._completed} "
                f"of {total} completed stages"
            )
            css_state = "error"

        else:
            if label in self.STAGES:
                current = self.STAGES.index(label)

                self._completed = max(
                    self._completed,
                    current,
                )

                detail = (
                    f"Stage {current + 1:02d} "
                    f"of {total:02d}"
                )

            else:
                detail = "Preparing analysis"

            headline = label
            css_state = "running"

        width = (
            100 * self._completed / total
        )

        safe_headline = escape(headline)
        safe_detail = escape(detail)

        self._slot.html(
            f"""
            <style>

            .rg-pipeline-progress {{
                margin: 0.9rem 0 1.3rem;
                padding: 0.65rem 0 0.85rem;
                font-family: Manrope, sans-serif;
            }}

            .rg-pipeline-heading {{
                display: flex;
                justify-content: space-between;
                align-items: baseline;
                gap: 1rem;
                margin-bottom: 0.85rem;
            }}

            .rg-pipeline-heading strong {{
                color: #EAF2F8;
                font-size: 0.9rem;
                font-weight: 650;
            }}

            .rg-pipeline-heading span {{
                color: #8FA6BA;
                font-size: 0.75rem;
                white-space: nowrap;
            }}

            .rg-pipeline-track {{
                height: 3px;
                overflow: hidden;
                background: #1D3146;
                border-radius: 99px;
            }}

            .rg-pipeline-fill {{
                height: 100%;
                background: #35C7FF;
                border-radius: inherit;
            }}

            .rg-pipeline-progress.complete
            .rg-pipeline-fill {{
                background: #34D399;
            }}

            .rg-pipeline-progress.error
            .rg-pipeline-fill {{
                background: #FB7185;
            }}

            .rg-pipeline-progress.error
            .rg-pipeline-heading strong {{
                color: #FB7185;
            }}

            @media (max-width: 640px) {{
                .rg-pipeline-heading {{
                    align-items: flex-start;
                    flex-direction: column;
                    gap: 0.35rem;
                }}
            }}

            </style>

            <section
                class="rg-pipeline-progress {css_state}"
                role="status"
                aria-live="polite"
            >

                <div class="rg-pipeline-heading">
                    <strong>{safe_headline}</strong>
                    <span>{safe_detail}</span>
                </div>

                <div
                    class="rg-pipeline-track"
                    aria-hidden="true"
                >
                    <div
                        class="rg-pipeline-fill"
                        style="width: {width:.1f}%"
                    ></div>
                </div>

            </section>
            """
        )
