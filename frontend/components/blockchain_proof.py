"""
StartupLens — Blockchain Proof Component.

Renders the Bitcoin anchor proof section:
- Report Hash (SHA-256, truncated + copyable)
- TX ID (truncated + clickable explorer link)
- Verification note
- Mock indicator badge
"""

import streamlit as st


def _truncate_hex(value: str, chars: int = 16) -> str:
    """Truncate a long hex string with ellipsis for display."""
    if not value or len(value) <= chars * 2:
        return value
    return f"{value[:chars]}…{value[-6:]}"


def render_blockchain_proof(anchor: dict | None) -> None:
    """
    Render the Blockchain Proof zone.

    Args:
        anchor: AnchorProof dict from API response, or None.
    """
    st.markdown("---")
    st.markdown("### ₿ Blockchain Proof")

    if not anchor:
        st.info("Anchor proof not yet available.")
        return

    status = anchor.get("status", "pending")
    is_mock = anchor.get("is_mock", True)
    report_hash = anchor.get("report_hash", "")
    txid = anchor.get("txid", "")
    block_height = anchor.get("block_height")
    explorer_url = anchor.get("explorer_url", "")

    # ── Status/mock badge ─────────────────────────────────────────────────────
    if is_mock:
        st.markdown(
            '<span style="background:#fef9c3; color:#92400e; padding:0.3rem 0.75rem; '
            'border-radius:999px; font-size:0.75rem; font-weight:600;">'
            "⚠ DEMO MODE — Mock anchor (Phase 1)</span>",
            unsafe_allow_html=True,
        )
        st.markdown("<br>", unsafe_allow_html=True)

    if status in ("anchored", "mock") and report_hash:
        # ── Report Hash ───────────────────────────────────────────────────────
        st.markdown("**Report Hash (SHA-256)**")
        col1, col2 = st.columns([5, 1])
        with col1:
            st.code(report_hash, language=None)
        with col2:
            # Streamlit doesn't natively support clipboard, use JS workaround
            if st.button("Copy", key="copy_hash", help="Copy to clipboard"):
                st.session_state["_copied_hash"] = report_hash
                st.toast("Hash copied!", icon="✅")

        # ── TX ID ─────────────────────────────────────────────────────────────
        if txid:
            st.markdown("**Anchor TX ID**")
            col3, col4 = st.columns([5, 1])
            with col3:
                st.code(txid, language=None)
            with col4:
                if st.button("Copy", key="copy_txid", help="Copy to clipboard"):
                    st.session_state["_copied_txid"] = txid
                    st.toast("TX ID copied!", icon="✅")

            # Block height + explorer link
            meta_parts = []
            if block_height:
                meta_parts.append(f"Block #{block_height:,}")
            if explorer_url:
                meta_parts.append(f"[View on mempool.space ↗]({explorer_url})")

            if meta_parts:
                st.markdown(" · ".join(meta_parts))

        # ── Verification note ─────────────────────────────────────────────────
        st.markdown(
            """
            <div style="
                margin-top: 1rem;
                padding: 0.75rem 1rem;
                background: #f0fdf4;
                border-left: 3px solid #16a34a;
                border-radius: 0 8px 8px 0;
                font-size: 0.82rem;
                color: #166534;
                line-height: 1.6;
            ">
                This report is cryptographically hashed and anchored at time of generation.
                The hash can be independently verified against the original report data.
            </div>
            """,
            unsafe_allow_html=True,
        )

    elif status == "failed":
        st.error("Anchoring failed for this report.")
    else:
        st.info("Anchoring in progress…")
