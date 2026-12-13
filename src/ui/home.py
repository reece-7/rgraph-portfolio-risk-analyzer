
import streamlit as st


def render_home():
    """
    rGraph editorial home:
    architectural photography, animated financial
    illustration and mouse-following glow.
    """

    hero_html = r"""
    <style>
    /* PHOTO + ORIGINAL HERO INTEGRATION */

    .rg-hero {
        position: relative;
        isolation: isolate;
        min-height: 610px;
        overflow: hidden;
    }

    .rg-hero-photo {
        position: absolute;
        z-index: 0;
        top: -5%;
        right: -5%;
        width: 71%;
        height: 110%;
        overflow: hidden;

        -webkit-mask-image: linear-gradient(
            to right,
            transparent 0%,
            rgba(0, 0, 0, 0.65) 28%,
            black 60%
        );

        mask-image: linear-gradient(
            to right,
            transparent 0%,
            rgba(0, 0, 0, 0.65) 28%,
            black 60%
        );
    }

    .rg-hero-photo img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center;
        display: block;

        filter:
            grayscale(0.85)
            contrast(1.13)
            brightness(0.90);

        opacity: 0.80;
    }

    .rg-hero-photo::after {
        content: "";
        position: absolute;
        inset: 0;
        background:
            linear-gradient(
                90deg,
                rgba(7,17,31,0.20),
                rgba(7,17,31,0.45)
            ),
            linear-gradient(
                0deg,
                #07111F 0%,
                transparent 25%,
                transparent 76%,
                #07111F 100%
            );
        pointer-events: none;
    }

    .rg-hero .rg-cursor-glow {
        z-index: 1;
        opacity: 1;
    }

    .rg-hero .rg-background-grid {
        z-index: 1;
        opacity: 0.10;
    }

    .rg-hero .rg-hero-layout {
        position: relative;
        z-index: 2;
    }

    .rg-hero .rg-hero-copy {
        position: relative;
        z-index: 3;
    }

    .rg-hero .rg-main-title {
        text-shadow:
            0 3px 24px rgba(7,17,31,0.28);
    }

    .rg-hero .rg-hero-visual {
        position: relative;
        z-index: 3;
        opacity: 1;
    }

    .rg-hero .rg-market-map {
        filter:
            drop-shadow(
                0 3px 15px rgba(7,17,31,0.80)
            );
    }

    @media (max-width: 1100px) {
        .rg-hero .rg-hero-layout {
            grid-template-columns:
                minmax(0, 1fr)
                minmax(300px, 0.9fr);
            gap: 1.5rem;
        }

        .rg-hero .rg-main-title {
            font-size: clamp(
                2.7rem,
                5vw,
                4.7rem
            );
        }
    }

    @media (max-width: 768px) {
        .rg-hero {
            min-height: auto;
            padding: 2rem 0 3rem;
        }

        .rg-hero-photo {
            top: 0;
            right: -5%;
            width: 110%;
            height: 65%;

            -webkit-mask-image:
                linear-gradient(
                    to bottom,
                    black,
                    transparent
                );

            mask-image:
                linear-gradient(
                    to bottom,
                    black,
                    transparent
                );
        }

        .rg-hero-photo img {
            opacity: 0.35;
        }

        .rg-hero .rg-hero-layout {
            grid-template-columns: 1fr;
            gap: 1rem;
        }

        .rg-hero .rg-main-title {
            font-size: clamp(
                2.6rem,
                9vw,
                3.6rem
            );
        }

        .rg-hero .rg-hero-visual {
            min-height: 280px;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .rg-hero .rg-hero-visual {
            transform: none;
            transition: none;
        }
    }
    </style>

    <section class="rg-hero" id="rg-home">

        <!-- ARCHITECTURAL PHOTOGRAPH -->

        <div class="rg-hero-photo">
            <img
                src="https://commons.wikimedia.org/wiki/Special:FilePath/City_skyscraper_architecture_%28Unsplash%29.jpg?width=1600"
                alt=""
                aria-hidden="true"
            >
        </div>

        <!-- ORIGINAL MOUSE GLOW -->

        <div class="rg-cursor-glow"></div>
        <div class="rg-background-grid"></div>

        <!-- MAIN CONTENT -->

        <div class="rg-hero-layout">

            <div class="rg-hero-copy">

                <div class="rg-wordmark">
                    <span>r</span>Graph
                </div>

                <h1 class="rg-main-title">
                    See the risk behind
                    <span>every allocation.</span>
                </h1>

                <p class="rg-main-description">
                    Analyze historical performance,
                    simulate future outcomes and understand
                    how each allocation changes the risk
                    profile of your portfolio.
                </p>

                <a
                    href="#rg-workspace"
                    class="rg-story-link"
                >
                    Explore analytics
                    <span aria-hidden="true">
                        &rarr;
                    </span>
                </a>

                <div class="rg-feature-row">

                    <div class="rg-feature-item">
                        <strong>Historical</strong>
                        <span>
                            Returns and drawdowns
                        </span>
                    </div>

                    <div class="rg-feature-item">
                        <strong>Simulation</strong>
                        <span>
                            Parametric and bootstrap
                        </span>
                    </div>

                    <div class="rg-feature-item">
                        <strong>Allocation</strong>
                        <span>
                            Frontier and risk parity
                        </span>
                    </div>

                </div>

            </div>

            <!-- ANIMATED FINANCIAL VISUAL -->

            <div
                class="rg-hero-visual"
                aria-hidden="true"
            >

                <svg
                    class="rg-market-map"
                    viewBox="0 0 680 430"
                    preserveAspectRatio="xMidYMid meet"
                >

                    <defs>

                        <linearGradient
                            id="rgLineGradient"
                            x1="0%"
                            y1="0%"
                            x2="100%"
                            y2="0%"
                        >

                            <stop
                                offset="0%"
                                stop-color="#2DD4BF"
                            />

                            <stop
                                offset="55%"
                                stop-color="#35C7FF"
                            />

                            <stop
                                offset="100%"
                                stop-color="#8B5CF6"
                            />

                        </linearGradient>

                        <linearGradient
                            id="rgAreaGradient"
                            x1="0%"
                            y1="0%"
                            x2="0%"
                            y2="100%"
                        >

                            <stop
                                offset="0%"
                                stop-color="#35C7FF"
                                stop-opacity="0.24"
                            />

                            <stop
                                offset="100%"
                                stop-color="#35C7FF"
                                stop-opacity="0"
                            />

                        </linearGradient>

                        <filter
                            id="rgGlow"
                            x="-50%"
                            y="-50%"
                            width="200%"
                            height="200%"
                        >
                            <feGaussianBlur
                                stdDeviation="5"
                                result="blur"
                            />

                            <feMerge>
                                <feMergeNode in="blur" />
                                <feMergeNode
                                    in="SourceGraphic"
                                />
                            </feMerge>
                        </filter>

                    </defs>

                    <!-- CHART GRID -->

                    <g class="rg-chart-grid">

                        <line
                            x1="40" y1="70"
                            x2="650" y2="70"
                        />

                        <line
                            x1="40" y1="145"
                            x2="650" y2="145"
                        />

                        <line
                            x1="40" y1="220"
                            x2="650" y2="220"
                        />

                        <line
                            x1="40" y1="295"
                            x2="650" y2="295"
                        />

                        <line
                            x1="40" y1="370"
                            x2="650" y2="370"
                        />

                        <line
                            x1="110" y1="35"
                            x2="110" y2="390"
                        />

                        <line
                            x1="235" y1="35"
                            x2="235" y2="390"
                        />

                        <line
                            x1="360" y1="35"
                            x2="360" y2="390"
                        />

                        <line
                            x1="485" y1="35"
                            x2="485" y2="390"
                        />

                        <line
                            x1="610" y1="35"
                            x2="610" y2="390"
                        />

                    </g>

                    <!-- AREA -->

                    <path
                        class="rg-chart-area"
                        d="
                            M40,330
                            C95,310 125,345 175,285
                            C220,235 255,275 305,215
                            C355,155 390,205 440,160
                            C490,115 520,145 565,95
                            C600,60 625,75 650,48
                            L650,390
                            L40,390
                            Z
                        "
                    />

                    <!-- FINANCIAL CURVE -->

                    <path
                        class="rg-chart-line"
                        d="
                            M40,330
                            C95,310 125,345 175,285
                            C220,235 255,275 305,215
                            C355,155 390,205 440,160
                            C490,115 520,145 565,95
                            C600,60 625,75 650,48
                        "
                    />

                    <!-- ANIMATED NODES -->

                    <circle
                        class="rg-node rg-node-one"
                        cx="175"
                        cy="285"
                        r="5"
                    />

                    <circle
                        class="rg-node rg-node-two"
                        cx="305"
                        cy="215"
                        r="5"
                    />

                    <circle
                        class="rg-node rg-node-three"
                        cx="440"
                        cy="160"
                        r="5"
                    />

                    <circle
                        class="rg-node rg-node-four"
                        cx="565"
                        cy="95"
                        r="5"
                    />

                    <circle
                        class="rg-node rg-node-main"
                        cx="650"
                        cy="48"
                        r="7"
                    />

                </svg>

            </div>

        </div>

    </section>

    <script>
    (() => {
        const hero = document.querySelector(".rg-hero");

        if (
            !hero ||
            hero.dataset.cursorBound === "true"
        ) {
            return;
        }

        hero.dataset.cursorBound = "true";

        const reducedMotion = window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        ).matches;

        if (reducedMotion) {
            return;
        }

        hero.addEventListener(
            "pointermove",
            (event) => {

                const rect =
                    hero.getBoundingClientRect();

                const x =
                    event.clientX - rect.left;

                const y =
                    event.clientY - rect.top;

                const normalizedX =
                    x / rect.width - 0.5;

                const normalizedY =
                    y / rect.height - 0.5;

                hero.style.setProperty(
                    "--mouse-x",
                    `${x}px`
                );

                hero.style.setProperty(
                    "--mouse-y",
                    `${y}px`
                );

                hero.style.setProperty(
                    "--shift-x",
                    `${normalizedX * 20}px`
                );

                hero.style.setProperty(
                    "--shift-y",
                    `${normalizedY * 14}px`
                );
            }
        );

        hero.addEventListener(
            "pointerleave",
            () => {
                hero.style.setProperty(
                    "--mouse-x",
                    "72%"
                );

                hero.style.setProperty(
                    "--mouse-y",
                    "35%"
                );

                hero.style.setProperty(
                    "--shift-x",
                    "0px"
                );

                hero.style.setProperty(
                    "--shift-y",
                    "0px"
                );
            }
        );

    })();
    </script>
    """

    st.html(
        hero_html,
        unsafe_allow_javascript=True,
    )
