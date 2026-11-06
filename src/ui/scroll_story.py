
import streamlit as st


def enable_scroll_story():
    """
    Smooth scrolling and editorial section reveals.
    No page reruns or external libraries required.
    """

    st.html(
        r"""
        <style>
        html {
            scroll-behavior: smooth;
        }

        [data-testid="stMain"],
        [data-testid="stAppViewContainer"] {
            scroll-behavior: smooth;
        }

        /* Disable previous page-load animations */
        .stApp .block-container {
            animation: none !important;
        }

        /* Editorial navigation links */
        .rg-story-link,
        .rg-story-back-link {
            display: inline-flex;
            align-items: center;
            gap: 0.8rem;

            color: #EAF2F8;
            font-family: Manrope, sans-serif;
            font-size: 0.87rem;
            font-weight: 650;

            text-decoration: none !important;
            background: transparent;
            border: none;

            transition:
                color 220ms ease,
                gap 300ms ease;
        }

        .rg-story-link {
            margin-top: 0.5rem;
            padding: 0.75rem 0;
        }

        .rg-story-link:hover,
        .rg-story-back-link:hover {
            color: #35C7FF;
            gap: 1.15rem;
        }

        /* Workspace introduction */
        #rg-workspace,
        #rg-home {
            scroll-margin-top: 3rem;
        }

        .rg-workspace-intro {
            padding: clamp(3.5rem, 8vh, 7rem) 0 3rem;
            min-height: 260px;
        }

        .rg-workspace-kicker {
            color: #35C7FF;
            font-size: 0.75rem;
            font-weight: 650;
            letter-spacing: 0.08em;
        }

        .rg-workspace-intro h2 {
            margin: 1.2rem 0;
            color: #EAF2F8;
            font-size: clamp(2.2rem, 4vw, 4rem);
            line-height: 1.12;
            letter-spacing: -0.05em;
            font-weight: 650;
        }

        .rg-workspace-intro p {
            max-width: 540px;
            margin-bottom: 1.8rem;
            color: #8FA6BA;
            font-size: 1rem;
            line-height: 1.7;
        }

        /* Scroll-controlled Home exit */
        .rg-hero .rg-hero-copy {
            opacity: var(--rg-story-opacity, 1);
            transform:
                translateY(
                    var(--rg-story-lift, 0px)
                );
        }

        .rg-hero .rg-hero-visual {
            opacity:
                var(--rg-story-opacity, 1)
                !important;
        }

        /* Workspace reveal */
        body.rg-story-enabled
        .rg-workspace-intro {
            opacity: 0;
            transform: translateY(65px);
            filter: blur(7px);

            transition:
                opacity 700ms ease,
                transform 900ms
                    cubic-bezier(0.22, 1, 0.36, 1),
                filter 800ms ease;
        }

        body.rg-story-enabled
        .rg-workspace-intro.rg-in-view {
            opacity: 1;
            transform: translateY(0);
            filter: blur(0);
        }

        @media (prefers-reduced-motion: reduce) {
            html,
            [data-testid="stMain"],
            [data-testid="stAppViewContainer"] {
                scroll-behavior: auto;
            }

            .rg-hero .rg-hero-copy {
                opacity: 1 !important;
                transform: none !important;
            }

            .rg-hero .rg-hero-visual {
                opacity: 1 !important;
            }

            .rg-workspace-intro {
                opacity: 1 !important;
                transform: none !important;
                filter: none !important;
                transition: none !important;
            }
        }

        /* =========================
        WORKSPACE EDITORIAL TRANSITION
        ========================= */

        .rg-hero {
            margin-bottom: 0 !important;
            padding-bottom: 0.5rem !important;
        }

        #rg-workspace {
            height: 1px;
            scroll-margin-top: 1rem;
        }

        .rg-workspace-intro {
            --rg-glow-x: 42%;
            --rg-glow-y: 50%;

            position: relative;
            isolation: isolate;

            display: grid;
            grid-template-columns:
                minmax(0, 0.95fr)
                minmax(0, 1.05fr);

            align-items: center;
            gap: clamp(1rem, 3vw, 3rem);

            min-height: 0 !important;
            padding: 0.8rem 0 1.5rem !important;
        }

        /* Mouse-following glow */

        .rg-workspace-intro::before {
            content: "";
            position: absolute;
            inset: -1rem;

            z-index: 2;
            pointer-events: none;

            background: radial-gradient(
                460px circle at
                var(--rg-glow-x)
                var(--rg-glow-y),
                rgba(53, 199, 255, 0.15),
                rgba(45, 212, 191, 0.035) 38%,
                transparent 72%
            );
        }

        /* Photography on the left */

        .rg-workspace-photo {
            position: relative;
            z-index: 1;

            width: 100%;
            height: clamp(220px, 23vw, 310px);

            overflow: hidden;

            -webkit-mask-image: radial-gradient(
                ellipse 53% 58% at 50% 50%,
                black 20%,
                rgba(0,0,0,0.9) 38%,
                rgba(0,0,0,0.4) 62%,
                transparent 94%
            );

            mask-image: radial-gradient(
                ellipse 53% 58% at 50% 50%,
                black 20%,
                rgba(0,0,0,0.9) 38%,
                rgba(0,0,0,0.4) 62%,
                transparent 94%
            );
        }

        .rg-workspace-photo img {
            display: block;

            width: 100%;
            height: 100%;

            object-fit: cover;
            object-position: center;

            filter:
                blur(1.8px)
                grayscale(0.25)
                saturate(0.75)
                brightness(0.72);

            opacity: 0.85;

            transform:
                translateY(20px)
                scale(1.08);

            transition:
                transform 1100ms
                    cubic-bezier(0.22, 1, 0.36, 1),
                opacity 850ms ease;
        }

        .rg-workspace-intro.rg-in-view
        .rg-workspace-photo img {
            opacity: 1;

            transform:
                translateY(0)
                scale(1.04);
        }

        /* Editorial text on the right */

        .rg-workspace-copy {
            position: relative;
            z-index: 3;
            min-width: 0;
        }

        .rg-workspace-intro h2 {
            max-width: 550px;

            margin: 0 0 1rem !important;

            font-size: clamp(
                2.2rem,
                3.5vw,
                3.8rem
            ) !important;

            line-height: 1.12 !important;
            letter-spacing: -0.055em;
            font-weight: 650;
        }

        .rg-workspace-intro p {
            max-width: 450px;

            margin: 0 0 1.4rem !important;

            color: #8FA6BA;
            font-size: 0.94rem;
            line-height: 1.7;
        }

        .rg-story-back-link {
            font-size: 0.82rem;
        }

        /* =========================
        ANALYSIS SECTION REVEAL
        ========================= */

        body.rg-story-enabled
        .st-key-rg_analysis_zone {
            opacity: 0;

            transform: translateY(38px);
            filter: blur(4px);

            transition:
                opacity 750ms ease,
                transform 900ms
                    cubic-bezier(0.22, 1, 0.36, 1),
                filter 800ms ease;
        }

        body.rg-story-enabled
        .st-key-rg_analysis_zone.rg-revealed {
            opacity: 1;
            transform: translateY(0);
            filter: blur(0);
        }

        /* Responsive layout */

        @media (max-width: 860px) {

            .rg-workspace-intro {
                grid-template-columns: 1fr;
                gap: 0.8rem;
            }

            .rg-workspace-photo {
                height: 230px;
            }

            .rg-workspace-intro h2 {
                font-size: 2.2rem !important;
            }
        }

        /* Reduced motion */

        @media (prefers-reduced-motion: reduce) {

            .rg-workspace-photo img {
                transform: none !important;
                transition: none !important;
            }

            body.rg-story-enabled
            .st-key-rg_analysis_zone {
                opacity: 1 !important;
                transform: none !important;
                filter: none !important;
                transition: none !important;
            }
        }

        /* ================================
        WIDE EDITORIAL PHOTOGRAPHY
        ================================ */

        /* Main section */

        .rg-workspace-intro {
            position: relative;
            isolation: isolate;

            display: grid;
            grid-template-columns:
                minmax(0, 0.8fr)
                minmax(0, 1.2fr);

            align-items: center;

            min-height: 345px !important;
            padding: 0.8rem 0 1.5rem !important;

            overflow: hidden;
        }

        /* --------------------------------
        WIDE PHOTOGRAPHIC BACKGROUND
        -------------------------------- */

        .rg-workspace-intro .rg-workspace-photo {
            position: absolute !important;

            top: 0;
            bottom: 0;
            left: 0;

            width: 93% !important;
            height: 100% !important;

            z-index: 0;

            overflow: hidden;

            /* Horizontal fade instead of oval mask */

            -webkit-mask-image: linear-gradient(
                to right,
                black 0%,
                black 45%,
                rgba(0, 0, 0, 0.9) 62%,
                rgba(0, 0, 0, 0.45) 80%,
                transparent 100%
            ) !important;

            mask-image: linear-gradient(
                to right,
                black 0%,
                black 45%,
                rgba(0, 0, 0, 0.9) 62%,
                rgba(0, 0, 0, 0.45) 80%,
                transparent 100%
            ) !important;
        }

        /* Photograph remains sharp on the left */

        .rg-workspace-intro .rg-workspace-photo img {
            width: 100%;
            height: 100%;

            object-fit: cover;
            object-position: center;

            filter:
                brightness(0.85)
                contrast(1.05)
                saturate(0.90) !important;

            opacity: 1 !important;
        }

        /* Blur increases towards the right */

        .rg-workspace-intro
        .rg-workspace-photo::after {
            content: "";

            position: absolute;
            inset: 0;

            z-index: 1;
            pointer-events: none;

            -webkit-backdrop-filter: blur(6px);
            backdrop-filter: blur(6px);

            -webkit-mask-image: linear-gradient(
                to right,
                transparent 20%,
                rgba(0, 0, 0, 0.2) 40%,
                black 85%
            );

            mask-image: linear-gradient(
                to right,
                transparent 20%,
                rgba(0, 0, 0, 0.2) 40%,
                black 85%
            );
        }

        /* Dark transition beneath the text */

        .rg-workspace-intro::after {
            content: "";

            position: absolute;
            inset: 0;

            z-index: 1;
            pointer-events: none;

            background: linear-gradient(
                to right,
                transparent 20%,
                rgba(7, 17, 31, 0.12) 40%,
                rgba(7, 17, 31, 0.68) 69%,
                rgba(7, 17, 31, 0.94) 96%
            );
        }

        /* Keep the secondary glow discreet */

        .rg-workspace-intro::before {
            opacity: 0.20 !important;
        }

        /* --------------------------------
        RIGHT-ALIGNED EDITORIAL TEXT
        -------------------------------- */

        .rg-workspace-intro .rg-workspace-copy {
            position: relative;

            grid-column: 2;

            z-index: 3;

            width: 100%;
            max-width: 580px;

            justify-self: end;
            text-align: right !important;
        }

        .rg-workspace-intro .rg-workspace-copy h2 {
            max-width: 550px;

            margin-left: auto !important;
            margin-right: 0 !important;

            font-size: clamp(
                2.3rem,
                3.5vw,
                3.8rem
            ) !important;

            line-height: 1.1 !important;
        }

        .rg-workspace-intro .rg-workspace-copy p {
            max-width: 450px;

            margin-left: auto !important;
            margin-right: 0 !important;
        }

        .rg-workspace-intro .rg-story-back-link {
            justify-content: flex-end;
        }

        /* --------------------------------
        MOBILE
        -------------------------------- */

        @media (max-width: 860px) {

            .rg-workspace-intro {
                display: flex;
                flex-direction: column;
                justify-content: flex-end;

                min-height: 410px !important;
            }

            .rg-workspace-intro
            .rg-workspace-photo {
                width: 100% !important;
                height: 100% !important;

                -webkit-mask-image:
                    linear-gradient(
                        to bottom,
                        black 0%,
                        transparent 95%
                    ) !important;

                mask-image:
                    linear-gradient(
                        to bottom,
                        black 0%,
                        transparent 95%
                    ) !important;
            }

            .rg-workspace-intro::after {
                background: linear-gradient(
                    to top,
                    #07111F 8%,
                    rgba(7, 17, 31, 0.85) 45%,
                    transparent 100%
                );
            }

            .rg-workspace-intro .rg-workspace-copy {
                text-align: left !important;
                max-width: 100%;
            }

            .rg-workspace-intro .rg-workspace-copy h2,
            .rg-workspace-intro .rg-workspace-copy p {
                margin-left: 0 !important;
            }
        }


        /* ================================
        PHOTO TO PORTFOLIO SETUP
        ================================ */

        /* Fade the photographic section
        into the original navy background */

        .rg-workspace-intro::after {
            background:
                linear-gradient(
                    to bottom,
                    transparent 55%,
                    rgba(7,17,31,0.35) 78%,
                    #07111F 100%
                ),
                linear-gradient(
                    to right,
                    transparent 25%,
                    rgba(7,17,31,0.40) 65%,
                    rgba(7,17,31,0.94) 100%
                ) !important;
        }

        /* Smooth scroll-controlled reveal */

        @keyframes rgSetupReveal {
            from {
                opacity: 0;
                transform: translateY(42px);
                filter: blur(5px);
            }

            to {
                opacity: 1;
                transform: translateY(0);
                filter: blur(0);
            }
        }

        @supports (animation-timeline: view()) {

            body.rg-story-enabled
            .st-key-rg_analysis_zone,

            body.rg-story-enabled
            .st-key-rg_analysis_zone.rg-revealed {
                animation: rgSetupReveal linear both;
                animation-timeline: view(block);
                animation-range: entry 0% entry 65%;
            }
        }

        @media (prefers-reduced-motion: reduce) {

            body.rg-story-enabled
            .st-key-rg_analysis_zone {
                animation: none !important;
                opacity: 1 !important;
                transform: none !important;
                filter: none !important;
            }
        }

        </style>

        <script>
        (() => {

            if (
                document.documentElement.dataset
                    .rgScrollStoryBound === "true"
            ) {
                return;
            }

            document.documentElement.dataset
                .rgScrollStoryBound = "true";

            const reducedMotion = window.matchMedia(
                "(prefers-reduced-motion: reduce)"
            );

            document.body.classList.add(
                "rg-story-enabled"
            );

            let scheduled = false;

            function updateScroll() {
                scheduled = false;

                const hero =
                    document.querySelector(".rg-hero");

                const intro =
                    document.querySelector(
                        ".rg-workspace-intro"
                    );

                if (hero) {
                    const rect =
                        hero.getBoundingClientRect();

                    const progress = Math.min(
                        1,
                        Math.max(
                            0,
                            -rect.top / Math.max(
                                rect.height,
                                1
                            )
                        )
                    );

                    const opacity =
                        1 - progress * 0.85;

                    const lift =
                        -progress * 42;

                    hero.style.setProperty(
                        "--rg-story-opacity",
                        opacity.toFixed(3)
                    );

                    hero.style.setProperty(
                        "--rg-story-lift",
                        `${lift.toFixed(1)}px`
                    );
                }

                if (intro) {
                    const rect =
                        intro.getBoundingClientRect();

                    const visible =
                        rect.top <
                        window.innerHeight * 0.72;

                    intro.classList.toggle(
                        "rg-in-view",
                        visible
                    );
                }
            }

            function scheduleUpdate() {
                if (scheduled) return;

                scheduled = true;
                requestAnimationFrame(updateScroll);
            }

            // Capture scrolling even when Streamlit
            // uses a nested scroll container.
            document.addEventListener(
                "scroll",
                scheduleUpdate,
                true
            );

            window.addEventListener(
                "resize",
                scheduleUpdate
            );

            // Smooth anchor navigation.
            document.addEventListener(
                "click",
                (event) => {

                    const link = event.target.closest(
                        "a.rg-story-link, " +
                        "a.rg-story-back-link"
                    );

                    if (!link) return;

                    const href =
                        link.getAttribute("href");

                    if (
                        !href ||
                        !href.startsWith("#")
                    ) return;

                    const target =
                        document.getElementById(
                            href.slice(1)
                        );

                    if (!target) return;

                    event.preventDefault();

                    target.scrollIntoView({
                        behavior: reducedMotion.matches
                            ? "instant"
                            : "smooth",
                        block: "start"
                    });
                }
            );

            scheduleUpdate();

        })();

        </script>

        <script>
        (() => {
            if (
                document.documentElement.dataset
                    .rgEditorialEffects === "true"
            ) {
                return;
            }

            document.documentElement.dataset
                .rgEditorialEffects = "true";

            // Mouse-following glow in the second section.

            document.addEventListener(
                "pointermove",
                (event) => {
                    if (!(event.target instanceof Element)) {
                        return;
                    }

                    const section = event.target.closest(
                        ".rg-workspace-intro"
                    );

                    if (!section) return;

                    const rect =
                        section.getBoundingClientRect();

                    section.style.setProperty(
                        "--rg-glow-x",
                        `${event.clientX - rect.left}px`
                    );

                    section.style.setProperty(
                        "--rg-glow-y",
                        `${event.clientY - rect.top}px`
                    );
                },
                { passive: true }
            );

            // Reveal the actual analysis section
            // when the user scrolls into it.

            function revealAnalysis() {
                const analysis = document.querySelector(
                    ".st-key-rg_analysis_zone"
                );

                if (
                    !analysis ||
                    analysis.classList.contains("rg-revealed")
                ) {
                    return;
                }

                const rect =
                    analysis.getBoundingClientRect();

                if (
                    rect.top < window.innerHeight * 0.85
                ) {
                    analysis.classList.add(
                        "rg-revealed"
                    );
                }
            }

            document.addEventListener(
                "scroll",
                revealAnalysis,
                true
            );

            new MutationObserver(
                revealAnalysis
            ).observe(document.body, {
                childList: true,
                subtree: true
            });

            revealAnalysis();
        })();

        </script>

        """,
        unsafe_allow_javascript=True,
    )
