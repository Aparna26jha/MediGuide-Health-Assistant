"""HTTP API client helpers for frontend pages."""
from __future__ import annotations

from typing import Any, Dict

import httpx


class ApiClient:
    """Small wrapper around httpx for the MediGuide frontend.

    Keeps a single responsibility (HTTP calls) and is easy to test/mock.
    """

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def post(self, path: str, payload: Dict[str, Any]) -> httpx.Response:
        url = f"{self.base_url}{path}"
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(url, json=payload)
        return response

    def get(self, path: str) -> httpx.Response:
        url = f"{self.base_url}{path}"
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(url)
        return response
