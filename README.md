# 🔍 StartupLens

> **AI-powered startup due diligence. Every claim sourced. Every report anchored.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.41-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-MVP-blue)](https://github.com)

---

## The Problem

Startup due diligence is broken in three ways:

1. **Opaque AI tools** — "AI-generated" insights with no source attribution. You can't verify what the model actually found.
2. **Slow manual research** — Weeks of analyst time to produce a report that becomes stale the moment it's delivered.
3. **No tamper-proof record** — Once a report is saved, there's no way to prove it hasn't been altered.

Investors, analysts, and accelerators need intelligence they can **trust and verify** — not just consume.

---

## The Solution

StartupLens compresses weeks of due diligence into minutes, with full transparency at every step:

```
1. RESEARCH   →  Multi-source web research via Tavily (news, funding, legal, team)
2. ANALYZE    →  LLM analysis grounded exclusively in retrieved sources
3. SCORE      →  Six-dimension Trust Score: Team · Market · Product · Financials · Legal · Sentiment
4. ANCHOR     →  SHA-256 report hash anchored to Bitcoin — tamper-proof, independently verifiable
```

Every claim links to its source. Every report is cryptographically sealed.

---

## Features

| Feature | Description |
|---------|-------------|
| **Trust Score** | Weighted composite score (0–100) across 6 due diligence dimensions |
| **Source Attribution** | Every insight links to a verified, timestamped source with confidence % |
| **Bitcoin Anchor** | SHA-256 of report JSON anchored on-chain via OP_RETURN — independently verifiable |
| **Real-Time Analysis** | Live loading steps: Research → Analysis → Anchoring |
| **Red Flag Detection** | Automatic extraction of legal and compliance risks |
| **Security-First Design** | SSRF blocking, prompt injection guards, PII filtering built into the pipeline |

### Trust Score Dimensions

| Dimension | Weight | What it measures |
|-----------|--------|-----------------|
| Team & Leadership | 25% | Founder background, expertise, track record |
| Market | 20% | TAM, competition, growth trajectory |
| Product | 20% | Technology, differentiation, traction |
| Financials | 15% | Funding history, burn signals, runway indicators |
| Legal | 10% | Compliance, litigation, regulatory flags |
| Sentiment | 10% | Public news tone, community signal |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        STREAMLIT UI                             │
│   Input → Loading Steps → Trust Score → Report → BTC Proof    │
└──────────────────────────┬──────────────────────────────────────┘
                           │ POST /api/v1/reports
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                       FASTAPI BACKEND                           │
│                                                                 │
│  ┌─────────────┐    ┌──────────────┐    ┌───────────────────┐  │
│  │  Research   │    │  AI Analysis │    │  Bitcoin Anchor   │  │
│  │  Service    │───▶│  Service     │───▶│  Service          │  │
│  │  (Tavily)   │    │  (OpenAI)    │    │  (SHA-256/Mock)   │  │
│  └──────┬──────┘    └──────┬───────┘    └───────────────────┘  │
│         │                  │                                    │
│  ┌──────▼──────┐    ┌──────▼───────┐                           │
│  │ SSRF Guard  │    │  PII Filter  │                           │
│  │ Prompt Guard│    │  Role-Pinned │  ◀── Security Layer       │
│  └─────────────┘    │  Prompts     │                           │
│                     └─────────────┘                            │
└─────────────────────────────────────────────────────────────────┘
```

**Security controls built into the pipeline:**
- `url_guard.py` — SSRF protection, blocks RFC 1918 + cloud metadata endpoints
- `prompt_guard.py` — Prompt injection sanitization + role-pinned LLM messages
- `pii_filter.py` — PII redaction before report finalization
- Structured JSON audit logging on every request

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Streamlit 1.41 |
| Backend | FastAPI 0.115 + Uvicorn |
| AI / LLM | OpenAI GPT-4o-mini (configurable) |
| Research | Tavily Search API |
| Validation | Pydantic v2 |
| Rate Limiting | SlowAPI |
| Logging | Structured JSON (SIEM-ready) |
| Anchor | SHA-256 + mock Bitcoin OP_RETURN |

---

## Project Structure

```
startuplens/
├── backend/                        # FastAPI application
│   ├── main.py                     # App factory, middleware, routers
│   ├── config.py                   # Pydantic settings (env-driven)
│   ├── models/
│   │   └── schemas.py              # All Pydantic request/response models
│   ├── routers/
│   │   ├── diligence.py            # POST /reports, GET /reports/{id}
│   │   ├── anchor.py               # GET /anchor/{id}/proof
│   │   └── health.py               # GET /health
│   ├── services/
│   │   ├── research_service.py     # Tavily multi-query + SSRF + sanitization
│   │   ├── ai_service.py           # LLM orchestration + role-pinned prompts
│   │   ├── anchor_service.py       # Bitcoin anchor + dual-hash verification
│   │   └── diligence_service.py    # Pipeline orchestrator (Research→AI→Anchor)
│   ├── security/
│   │   ├── url_guard.py            # SSRF blocking (RFC 1918 + DNS rebinding)
│   │   ├── prompt_guard.py         # Prompt injection sanitization
│   │   └── pii_filter.py           # PII detection and redaction
│   ├── utils/
│   │   └── logger.py               # Structured JSON logger
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/                       # Streamlit application
│   ├── app.py                      # Main single-page UI
│   ├── api_client.py               # Backend API client + polling loop
│   ├── components/
│   │   ├── trust_score.py          # Trust Score hero + dimension breakdown
│   │   ├── report_sections.py      # Risk · Sentiment · Flags · Reasoning · Sources
│   │   └── blockchain_proof.py     # Hash + TX ID + verification note
│   ├── requirements.txt
│   └── .env.example
│
├── README.md
├── LICENSE
└── .gitignore
```

---

## API Reference

### POST `/api/v1/reports`
Trigger a new due diligence report.

**Request:**
```json
{
  "startup_name": "Stripe",
  "startup_url": "https://stripe.com"
}
```

**Response (202):**
```json
{
  "data": {
    "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "startup_name": "Stripe",
    "status": "pending",
    "created_at": "2026-03-20T18:57:23Z"
  },
  "meta": {
    "message": "Report generation started.",
    "poll_interval_ms": 3000
  }
}
```

### GET `/api/v1/reports/{id}`
Poll for report status and results.

**Response fields:**
| Field | Type | Description |
|-------|------|-------------|
| `status` | `pending\|running\|completed\|failed` | Pipeline stage |
| `scores` | object | Six-dimension scores + weighted overall |
| `sections` | array | Report sections with content + citations |
| `all_sources` | array | All source citations with confidence scores |
| `anchor` | object | Bitcoin anchor proof (hash, txid, block_height) |

### GET `/api/v1/anchor/{id}/proof`
Retrieve the Bitcoin anchor proof for a completed report.

**Response:**
```json
{
  "data": {
    "report_hash": "a3f5c2d1...",
    "txid": "9e3b1a2f...",
    "block_height": 892143,
    "status": "mock",
    "is_mock": true,
    "explorer_url": "https://mempool.space/tx/9e3b1a2f..."
  }
}
```

---

## Local Setup

### Prerequisites
- Python 3.11+
- [Tavily API key](https://tavily.com) (free tier available)
- [OpenAI API key](https://platform.openai.com)

### 1. Clone the repository
```bash
git clone https://github.com/your-org/startuplens.git
cd startuplens
```

### 2. Set up the backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env — add TAVILY_API_KEY and OPENAI_API_KEY
```

### 3. Start the backend
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# API docs: http://localhost:8000/docs
```

### 4. Set up the frontend (new terminal)
```bash
cd frontend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# BACKEND_URL=http://localhost:8000 (default — no change needed locally)
```

### 5. Start the frontend
```bash
streamlit run app.py
# Opens: http://localhost:8501
```

> **No API keys?** Both services run in mock mode — Tavily and OpenAI keys are optional for local testing. Mock data will be returned with the full UI experience.

---

## Demo Flow

1. Open `http://localhost:8501`
2. Enter a startup name (e.g. `"Stripe"`, `"Notion"`, `"OpenAI"`)
3. Click **Analyze**
4. Watch three loading steps:
   - `Researching sources…` — Tavily queries across 6 dimensions
   - `Running analysis…` — LLM generates grounded report
   - `Anchoring report to blockchain…` — SHA-256 hash computed and anchored
5. View the **Trust Score** — color-coded signal with dimension breakdown
6. Explore **Sources** — click any source to verify the underlying data
7. Scroll to **Blockchain Proof** — copy the hash or TX ID for independent verification

---

## Screenshots

| Screen | Description |
|--------|-------------|
| ![Input](.github/screenshots/input.png) | Clean input form — startup name, Analyze button |
| ![Loading](.github/screenshots/loading.png) | Sequential loading steps |
| ![Trust Score](.github/screenshots/trust-score.png) | Color-coded Trust Score hero with dimension grid |
| ![Report](.github/screenshots/report.png) | Full report: Risk · Sentiment · Red Flags · Reasoning |
| ![Blockchain](.github/screenshots/blockchain.png) | Bitcoin anchor proof with copy buttons |

> Screenshots coming soon. Run locally to see the full experience.

---

## Security Design

| Risk | Control | Layer |
|------|---------|-------|
| Prompt injection (OWASP LLM01) | Regex sanitization + role-pinned prompts | `security/prompt_guard.py` |
| SSRF via crawler (CWE-918) | RFC 1918 blocklist + DNS rebinding protection | `security/url_guard.py` |
| PII exposure (OWASP A02) | Regex PII redaction before finalization | `security/pii_filter.py` |
| Input manipulation | Pydantic v2 strict validation on all inputs | `models/schemas.py` |
| Report tampering | Dual-hash verification before Bitcoin broadcast | `services/anchor_service.py` |
| Audit trail gaps | Structured JSON logging on all requests/events | `utils/logger.py` |

---

## Why Bitcoin Anchoring?

When a due diligence report is generated, StartupLens computes a **SHA-256 hash** of the canonical report JSON (serialized per [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785)) and writes it to the Bitcoin blockchain as an `OP_RETURN` transaction.

This means:
- **The report cannot be altered retroactively** — any change produces a different hash
- **The timestamp is immutable** — Bitcoin's blockchain provides a publicly verifiable timestamp
- **Anyone can verify** — paste the TX ID into [mempool.space](https://mempool.space) and confirm the hash matches

> Phase 1 uses a mock anchor for demo purposes. Real `OP_RETURN` broadcast is implemented in Phase 2.

---

## Future Improvements

| Phase | Feature |
|-------|---------|
| **Phase 2** | Real Bitcoin OP_RETURN transaction broadcast |
| **Phase 2** | PostgreSQL persistence (replace in-memory store) |
| **Phase 2** | SSE streaming — report sections appear as they complete |
| **Phase 2** | Report history dashboard with search |
| **Phase 3** | PDF export with source citations |
| **Phase 3** | Startup watchlist + change alerts |
| **Phase 3** | B2B API access for VC platforms and accelerators |
| **Phase 3** | Comparative analysis (side-by-side startup comparison) |

---

## License

MIT — see [LICENSE](LICENSE) for details.

---

<div align="center">
  <strong>Built in a 3-day sprint. MVP scope. Production architecture.</strong><br>
  <sub>StartupLens — AI-powered due diligence with transparent sourcing, anchored on Bitcoin.</sub>
</div>
