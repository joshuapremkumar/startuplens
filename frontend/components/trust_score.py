"""
StartupLens — Trust Score Component.

Renders the large, color-coded Trust Score as the focal visual element.
Color rules: ≥70 green / 40–69 amber / <40 red
"""

import streamlit as st


# ── Color config ──────────────────────────────────────────────────────────────
def _score_config(score: float) -> tuple[str, str, str]:
    """
    Return (hex_color, label, ring_color) based on score value.
    """
    if score >= 70:
        return "#16a34a", "Strong Signal", "#bbf7d0"       # green-600, green-200
    elif score >= 40:
        return "#d97706", "Proceed with Caution", "#fde68a"  # amber-600, amber-200
    else:
        return "#dc2626", "Significant Concerns", "#fecaca"  # red-600, red-200


def render_trust_score(scores: dict | None) -> None:
    """
    Render the Trust Score hero section.

    Displays:
    - Large numeric score (weighted overall)
    - Color-coded signal label
    - Six-dimension score breakdown as a compact table

    Args:
        scores: DiligenceScores dict from API response, or None.
    """
    if not scores:
        st.warning("Scores not available for this report.")
        return

    # Compute weighted overall score (mirrors backend DiligenceScores.overall)
    weights = {
        "team": 0.25, "market": 0.20, "product": 0.20,
        "financials": 0.15, "legal": 0.10, "sentiment": 0.10,
    }
    overall = round(
        sum(scores.get(k, 0) * w for k, w in weights.items()), 1
    )

    color, label, ring = _score_config(overall)

    # ── Hero score display ────────────────────────────────────────────────────
    st.markdown(
        f"""
        <div style="
            text-align: center;
            padding: 2.5rem 1rem 2rem;
            background: {ring}20;
            border: 2px solid {ring};
            border-radius: 16px;
            margin-bottom: 1.5rem;
        ">
            <div style="
                font-size: 5rem;
                font-weight: 800;
                color: {color};
                line-height: 1;
                letter-spacing: -2px;
            ">{overall:.0f}</div>
            <div style="
                font-size: 0.85rem;
                color: #64748b;
                margin-top: 0.25rem;
                text-transform: uppercase;
                letter-spacing: 0.08em;
            ">Trust Score</div>
            <div style="
                display: inline-block;
                margin-top: 0.75rem;
                padding: 0.35rem 1rem;
                background: {color};
                color: white;
                border-radius: 999px;
                font-size: 0.8rem;
                font-weight: 600;
                letter-spacing: 0.05em;
            ">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Six-dimension breakdown ───────────────────────────────────────────────
    st.markdown("**Score Breakdown**")

    dim_labels = {
        "team": "Team & Leadership",
        "market": "Market",
        "product": "Product",
        "financials": "Financials",
        "legal": "Legal",
        "sentiment": "Sentiment",
    }

    cols = st.columns(3)
    for i, (key, label_text) in enumerate(dim_labels.items()):
        val = scores.get(key, 0)
        dim_color, _, _ = _score_config(val)
        with cols[i % 3]:
            st.markdown(
                f"""
                <div style="
                    text-align: center;
                    padding: 0.75rem 0.5rem;
                    background: #f8fafc;
                    border-radius: 10px;
                    margin-bottom: 0.5rem;
                    border: 1px solid #e2e8f0;
                ">
                    <div style="font-size:1.5rem; font-weight:700; color:{dim_color}">
                        {val:.0f}
                    </div>
                    <div style="font-size:0.7rem; color:#94a3b8; margin-top:0.1rem">
                        {label_text}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
