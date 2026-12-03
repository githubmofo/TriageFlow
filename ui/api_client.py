"""HTTPX client wrapper for communicating with the Order Risk FastAPI service."""

from __future__ import annotations

import os
from typing import Any

import httpx


class APIClientError(RuntimeError):
    """Raised when the FastAPI backend is offline or returns an HTTP error."""


class OrderRiskAPIClient:
    """Thin synchronous API client used across all Streamlit screens."""

    def __init__(self, base_url: str | None = None, timeout: float = 15.0) -> None:
        raw_url = base_url or os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
        self.base_url = raw_url.rstrip("/")
        self.timeout = float(timeout)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.request(method, url, **kwargs)
        except httpx.RequestError as exc:
            raise APIClientError(
                f"FastAPI backend offline at {self.base_url}. "
                f"Start it with `uvicorn api.main:app --reload --port 8000`. ({exc})"
            ) from exc

        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise APIClientError(f"API returned {response.status_code}: {detail}")

        return response.json()

    def health_check(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def get_dashboard_summary(self) -> dict[str, Any]:
        return self._request("GET", "/v1/dashboard-summary")

    def score_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/v1/score-order", json=payload)

    def audit_manifest(self, filename: str, file_bytes: bytes) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/audit-manifest",
            files={"file": (filename, file_bytes, "text/csv")},
        )

    def reset_demo_seed(self) -> dict[str, Any]:
        return self._request("POST", "/v1/demo/reset-seed")

    def get_triage_queue(
        self,
        risk_tier: str = "ALL",
        status: str | None = None,
        action_taken: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"risk_tier": risk_tier}
        if status and status != "ALL":
            params["status"] = status
        if action_taken and action_taken != "ALL":
            params["action_taken"] = action_taken
        return self._request("GET", "/v1/triage-queue", params=params)

    def log_action(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/v1/log-action", json=payload)

    def get_scorecards(self) -> dict[str, Any]:
        return self._request("GET", "/v1/scorecards")

    def simulate_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/v1/simulate-policy", json=payload)
