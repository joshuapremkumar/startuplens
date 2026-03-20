"""
StartupLens — Report Sections Component.

Renders:
- Risk Level badge
- Market Sentiment badge
- Red Flags list
- Analysis Reasoning (expandable per section)
- Sources (numbered, clickable with confidence %)
"""

import streamlit as st


# ── Badge helpers ─────────────────────────────────────────────────────────────

def _risk_badge(risk_level: str) -> str:
    """Return colored HTML badge for risk level."""
    cfg = {
        "low":    ("#16a34a", "#dcfce7", "LOW"),
        "medium": ("#d97706", "#fef9c3", "MEDIUM"),
        "high":   ("#dc2626", "#fee2e2", "HIGH"),
    }
    key = risk_level.lower() if risk_level else "medium"
    color, bg, text = cfg.get(key, cfg["medium"])
    return (
        f'<span style="background:{bg}; color:{color}; padding:0.3rem 0.75rem; '
        f'border-radius:999px; font-size:0.8rem; font-weight:600; '
        f'letter-spacing:0.06em;">{text}</span>'
    )


def _sentiment_badge(sentiment: str) -> str:
    """Return colored HTML badge for sentiment."""
    cfg = {
        "positive": ("#0369a1", "#e0f2fe", "POSITIVE"),
        "neutral":  ("#475569", "#f1f5f9", "NEUTRAL"),
        "negative": ("#dc2626", "#fee2e2", "NEGATIVE"),
    }
    key = sentiment.lower() if sentiment else "neutral"
    color, bg, text = cfg.get(key, cfg["neutral"])
    return (
        f'<span style="background:{bg}; color:{color}; padding:0.3rem 0.75rem; '
        f'border-radius:999px; font-size:0.8rem; font-weight:600; '
        f'letter-spacing:0.06em;">{text}</span>'
    )


def _infer_risk_level(scores: dict | None) -> str:
    """Derive risk level from overall score when not explicitly provided."""
    if not scores:
        return "medium"
    weights = {
        "team": 0.25, "market": 0.20, "product": 0.20,
        "financials": 0.15, "legal": 0.10, "sentiment": 0.10,
    }
    overall = sum(scores.get(k, 0) * w for k, w in weights.items())
    if overall >= 70:
        return "low"
    elif overall >= 40:
        return "medium"
    return "high"


def _infer_sentiment(scores: dict | None) -> str:
    """Derive sentiment from the sentiment score."""
    if not scores:
        return "neutral"
    s = scores.get("sentiment", 50)
    if s >= 65:
        return "positive"
    elif s >= 40:
        return "neutral"
    return "negative"


# ── Section renderers ─────────────────────────────────────────────────────────

def render_risk_sentiment(scores: dict | None) -> None:
    """Render Risk Level + Market Sentiment inline badges."""
    risk = _infer_risk_level(scores)
    sentiment = _infer_sentiment(scores)

    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        st.markdown("**Risk Level**")
        st.markdown(_risk_badge(risk), unsafe_allow_html=True)
    with col2:
        st.markdown("**Market Sentiment**")
        st.markdown(_sentiment_badge(sentiment), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)


def render_red_flags(sections: list[dict]) -> None:
    """
    Extract and display red flags from the Legal & Compliance section.
    Falls back to scanning all sections for risk-related content.
    """
    st.markdown("### Red Flags")

    red_flags: list[str] = []

    # Look for the legal section first
    for section in sections:
        title = section.get("title", "").lower()
        content = section.get("content", "")
        if "legal" in title or "risk" in title or "compliance" in title:
            # Split content into bullet-worthy lines
            lines = [
                line.strip(" -•*")
                for line in content.split(".")
                if line.strip() and len(line.strip()) > 20
            ]
            red_flags.extend(lines[:3])  # Max 3 flags from this section

    if red_flags:
        for flag in red_flags:
            st.markdown(f"- {flag.strip('.')}")
    else:
        st.markdown(
            '<p style="color:#94a3b8; font-style:italic;">'
            "No red flags identified in available sources.</p>",
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)


def render_reasoning(sections: list[dict]) -> None:
    """
    Render Analysis Reasoning as expandable section blocks.
    Each report section gets its own expander.
    """
    st.markdown("### Analysis Reasoning")

    if not sections:
        st.info("No analysis sections available.")
        return

    for section in sections:
        title = section.get("title", "Section")
        content = section.get("content", "")
        confidence = section.get("confidence_score", 0)

        if not content:
            continue

        with st.expander(f"**{title}** — {confidence:.0f}% confidence", expanded=False):
            st.write(content)

            # Show section-level citations if available
            citations = section.get("citations", [])
            if citations:
                st.markdown("**Sources for this section:**")
                for cite in citations:
                    url = cite.get("url", "#")
                    cite_title = cite.get("title", url)
                    conf = cite.get("confidence_score", 0)
                    st.markdown(
                        f"- [{cite_title}]({url}) — {conf:.0f}% confidence"
                    )

    st.markdown("<br>", unsafe_allow_html=True)


def render_sources(all_sources: list[dict]) -> None:
    """
    Render all sources as a numbered, clickable list.
    Shows: title, URL, confidence score, verification badge.
    """
    st.markdown("### Sources")

    if not all_sources:
        st.markdown(
            '<p style="color:#94a3b8; font-style:italic;">'
            "No sources returned for this report.</p>",
            unsafe_allow_html=True,
        )
        return

    # Sort by confidence descending
    sorted_sources = sorted(
        all_sources, key=lambda s: s.get("confidence_score", 0), reverse=True
    )

    for i, source in enumerate(sorted_sources, start=1):
        url = source.get("url", "#")
        title = source.get("title", url)
        confidence = source.get("confidence_score", 0)
        is_verified = source.get("is_verified", False)
        snippet = source.get("snippet", "")

        verified_icon = "✅" if is_verified else "⚠️"
        verified_label = "Verified" if is_verified else "Unverified"

        st.markdown(
            f"""
            <div style="
                padding: 0.75rem 1rem;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
                margin-bottom: 0.5rem;
                background: #fafafa;
            ">
                <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                    <div>
                        <span style="color:#94a3b8; font-size:0.75rem; font-weight:600;">
                            [{i}]
                        </span>
                        <a href="{url}" target="_blank" style="
                            font-weight: 600;
                            color: #1e40af;
                            text-decoration: none;
                            margin-left: 0.4rem;
                            font-size: 0.9rem;
                        ">{title}</a>
                    </div>
                    <div style="display:flex; gap:0.5rem; align-items:center; flex-shrink:0;">
                        <span style="
                            font-size: 0.75rem;
                            color: #64748b;
                            background: #f1f5f9;
                            padding: 0.15rem 0.5rem;
                            border-radius: 999px;
                        ">{confidence:.0f}% confidence</span>
                        <span style="font-size: 0.75rem;" title="{verified_label}">
                            {verified_icon}
                        </span>
                    </div>
                </div>
                {f'<div style="color:#64748b; font-size:0.8rem; margin-top:0.4rem; line-height:1.5;">{snippet[:200]}…</div>' if snippet else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )
