"""
StartupLens — Streamlit Frontend.

Single-page, centered layout:
  Zone 1 — Header + Input
  Zone 2 — Report (Trust Score → Risk → Sentiment → Red Flags → Reasoning → Sources)
  Zone 3 — Blockchain Proof

Design: max-width 800px, clean minimal, Trust Score as hero element.
"""

import time
import streamlit as st

from api_client import (
    trigger_report,
    poll_report,
    get_anchor_proof,
    APIError,
    LOADING_STEPS,
)
from components import (
    render_trust_score,
    render_risk_sentiment,
    render_red_flags,
    render_reasoning,
    render_sources,
    render_blockchain_proof,
)

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="StartupLens",
    page_icon="🔍",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── Global CSS — minimal, investor-grade design ───────────────────────────────
st.markdown(
    """
    <style>
        /* Center content and enforce max width */
        .main .block-container {
            max-width: 800px;
            padding-top: 2rem;
            padding-bottom: 4rem;
        }

        /* Hide Streamlit branding */
        #MainMenu, footer, header { visibility: hidden; }

        /* Typography */
        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                         Roboto, "Helvetica Neue", Arial, sans-serif;
        }

        /* Input styling */
        .stTextInput > div > div > input {
            border-radius: 10px;
            border: 1.5px solid #cbd5e1;
            padding: 0.6rem 1rem;
            font-size: 1rem;
        }
        .stTextInput > div > div > input:focus {
            border-color: #2563eb;
            box-shadow: 0 0 0 3px #bfdbfe;
        }

        /* Primary button */
        .stButton > button[kind="primary"] {
            background: #1d4ed8;
            color: white;
            border: none;
            border-radius: 10px;
            padding: 0.6rem 2rem;
            font-size: 1rem;
            font-weight: 600;
            width: 100%;
            transition: background 0.15s;
        }
        .stButton > button[kind="primary"]:hover {
            background: #1e40af;
        }

        /* Divider spacing */
        hr { margin: 2rem 0; border-color: #e2e8f0; }

        /* Expander tweaks */
        .streamlit-expanderHeader {
            font-size: 0.9rem;
            font-weight: 600;
            color: #374151;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── Session state initialization ──────────────────────────────────────────────
if "report" not in st.session_state:
    st.session_state.report = None
if "error" not in st.session_state:
    st.session_state.error = None
if "loading" not in st.session_state:
    st.session_state.loading = False
if "loading_step" not in st.session_state:
    st.session_state.loading_step = 0


# ── Zone 1 — Header ───────────────────────────────────────────────────────────
st.markdown(
    """
    <div style="text-align: center; padding: 1.5rem 0 0.5rem;">
        <div style="font-size: 2.2rem; font-weight: 800; color: #0f172a;
                    letter-spacing: -1px;">
            🔍 StartupLens
        </div>
        <div style="font-size: 1rem; color: #64748b; margin-top: 0.4rem;
                    max-width: 520px; margin-left: auto; margin-right: auto;">
            AI-powered due diligence. Every claim sourced. Every report anchored.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("<br>", unsafe_allow_html=True)

# ── Zone 1 — Input ────────────────────────────────────────────────────────────
with st.form(key="analyze_form", clear_on_submit=False):
    startup_input = st.text_input(
        label="Startup Name",
        placeholder="e.g. Stripe, Notion, Acme Corp",
        label_visibility="visible",
        disabled=st.session_state.loading,
    )
    submitted = st.form_submit_button(
        "Analyze",
        type="primary",
        disabled=st.session_state.loading,
    )

# ── Handle form submission ────────────────────────────────────────────────────
if submitted:
    # Validate input
    if not startup_input or not startup_input.strip():
        st.error("Please enter a startup name to continue.")
    else:
        # Reset state
        st.session_state.report = None
        st.session_state.error = None
        st.session_state.loading = True
        st.session_state.loading_step = 0

        # ── Loading state display ─────────────────────────────────────────────
        status_placeholder = st.empty()
        progress_bar = st.progress(0)

        def update_step(step_idx: int):
            """Update the loading step display."""
            st.session_state.loading_step = step_idx
            msg = LOADING_STEPS[step_idx]
            progress_val = int((step_idx + 1) / len(LOADING_STEPS) * 85)
            status_placeholder.markdown(
                f"""
                <div style="text-align:center; padding:1.5rem; color:#475569;">
                    <div style="font-size:1.5rem; margin-bottom:0.5rem;">⏳</div>
                    <div style="font-size:0.95rem; font-weight:500;">{msg}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            progress_bar.progress(progress_val)

        # Show initial loading state
        update_step(0)

        try:
            # Step 1: Trigger report
            report_id = trigger_report(startup_input.strip())

            # Step 2: Poll until complete with live step updates
            report = poll_report(report_id, status_callback=update_step)

            # Done
            progress_bar.progress(100)
            status_placeholder.empty()
            st.session_state.report = report
            st.session_state.error = None

        except APIError as e:
            status_placeholder.empty()
            progress_bar.empty()
            st.session_state.error = str(e)
            st.session_state.report = None

        finally:
            st.session_state.loading = False

        st.rerun()

# ── Error display ─────────────────────────────────────────────────────────────
if st.session_state.error:
    st.markdown("<br>", unsafe_allow_html=True)
    st.error(f"⚠ {st.session_state.error}")

# ── Zone 2 + 3 — Report ───────────────────────────────────────────────────────
report = st.session_state.report

if report:
    startup_name = report.get("startup_name", "")
    scores = report.get("scores")
    sections = report.get("sections", [])
    all_sources = report.get("all_sources", [])
    anchor = report.get("anchor")

    # Report header
    st.markdown(
        f"""
        <div style="
            margin: 1.5rem 0 1rem;
            padding-bottom: 0.75rem;
            border-bottom: 2px solid #e2e8f0;
        ">
            <span style="font-size:1.3rem; font-weight:700; color:#0f172a;">
                {startup_name}
            </span>
            <span style="
                margin-left: 0.75rem;
                font-size: 0.75rem;
                background: #dcfce7;
                color: #166534;
                padding: 0.2rem 0.6rem;
                border-radius: 999px;
                font-weight: 600;
                vertical-align: middle;
            ">Report Complete</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Trust Score (hero) ────────────────────────────────────────────────────
    render_trust_score(scores)

    # ── Risk Level + Sentiment ────────────────────────────────────────────────
    render_risk_sentiment(scores)

    # ── Red Flags ────────────────────────────────────────────────────────────
    render_red_flags(sections)

    # ── Reasoning ────────────────────────────────────────────────────────────
    render_reasoning(sections)

    # ── Sources ───────────────────────────────────────────────────────────────
    render_sources(all_sources)

    # ── Zone 3: Blockchain Proof ──────────────────────────────────────────────
    render_blockchain_proof(anchor)

# ── Empty state ───────────────────────────────────────────────────────────────
elif not st.session_state.loading and not st.session_state.error:
    st.markdown(
        """
        <div style="
            text-align: center;
            padding: 3rem 1rem;
            color: #94a3b8;
        ">
            <div style="font-size: 2.5rem; margin-bottom: 0.75rem;">🔍</div>
            <div style="font-size: 0.95rem;">
                Enter a startup name to generate a due diligence report.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
