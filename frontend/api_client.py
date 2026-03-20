"""
StartupLens — Backend API Client.

Handles:
- POST /api/v1/reports  → trigger report, returns report_id
- GET  /api/v1/reports/{id} → poll until completed | failed | timeout
- GET  /api/v1/anchor/{id}/proof → fetch anchor proof

Polling strategy: 3s interval, 90s max timeout.
"""

import os
import time
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv()

# Backend base URL — configurable via env for deployment flexibility
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
API_BASE = f"{BACKEND_URL}/api/v1"

POLL_INTERVAL_S = 3       # seconds between status checks
MAX_POLL_TIMEOUT_S = 90   # total max wait time

# Loading step messages mapped to pipeline phases (shown sequentially in UI)
LOADING_STEPS = [
    "Researching sources…",
    "Running analysis…",
    "Anchoring report to blockchain…",
]


class APIError(Exception):
    """Raised when backend returns an error response."""
    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


def trigger_report(startup_name: str) -> str:
    """
    POST /api/v1/reports — trigger new due diligence report.

    Returns the report_id string.
    Raises APIError on failure.
    """
    payload = {"startup_name": startup_name.strip()}
    try:
        resp = requests.post(
            f"{API_BASE}/reports",
            json=payload,
            timeout=15,
        )
    except requests.exceptions.ConnectionError:
        raise APIError("Cannot reach backend. Ensure the API server is running.")
    except requests.exceptions.Timeout:
        raise APIError("Request timed out. The API server is not responding.")

    if resp.status_code not in (200, 201, 202):
        _handle_error_response(resp)

    data = resp.json()
    return data["data"]["id"]


def poll_report(report_id: str, status_callback=None) -> dict:
    """
    Poll GET /api/v1/reports/{id} until status is 'completed' or 'failed'.

    Args:
        report_id: UUID string of the report.
        status_callback: Optional callable(step_index: int) called each poll cycle
                         to update loading step display.

    Returns:
        Full report dict from API response.

    Raises:
        APIError on server error or timeout.
    """
    deadline = time.time() + MAX_POLL_TIMEOUT_S
    step_index = 0
    step_thresholds = [0, 20, 60]  # seconds at which to advance loading step

    start = time.time()

    while time.time() < deadline:
        elapsed = time.time() - start

        # Advance loading step based on elapsed time
        new_step = sum(1 for t in step_thresholds if elapsed >= t) - 1
        new_step = max(0, min(new_step, len(LOADING_STEPS) - 1))
        if new_step != step_index and status_callback:
            step_index = new_step
            status_callback(step_index)

        try:
            resp = requests.get(
                f"{API_BASE}/reports/{report_id}",
                timeout=10,
            )
        except requests.exceptions.Timeout:
            time.sleep(POLL_INTERVAL_S)
            continue
        except requests.exceptions.ConnectionError:
            raise APIError("Lost connection to backend during polling.")

        if resp.status_code != 200:
            _handle_error_response(resp)

        report = resp.json()["data"]
        status = report.get("status")

        if status == "completed":
            return report
        if status == "failed":
            error_msg = report.get("error", "Analysis failed on the server.")
            raise APIError(f"Analysis failed. {error_msg}")

        # Still pending/running — wait and retry
        time.sleep(POLL_INTERVAL_S)

    raise APIError(
        "Request timed out. The analysis is taking longer than expected — please retry."
    )


def get_anchor_proof(report_id: str) -> Optional[dict]:
    """
    GET /api/v1/anchor/{report_id}/proof — fetch Bitcoin anchor proof.

    Returns anchor dict or None if not yet anchored.
    """
    try:
        resp = requests.get(
            f"{API_BASE}/anchor/{report_id}/proof",
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json()["data"]
    except Exception:
        pass
    return None


def _handle_error_response(resp: requests.Response) -> None:
    """Parse API error response and raise APIError."""
    try:
        body = resp.json()
        detail = body.get("detail", {})
        if isinstance(detail, dict):
            message = detail.get("message", "An error occurred.")
        elif isinstance(detail, str):
            message = detail
        else:
            message = "An error occurred."
    except Exception:
        message = f"Server error (HTTP {resp.status_code})."

    raise APIError(message, status_code=resp.status_code)
