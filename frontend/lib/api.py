from __future__ import annotations

import logging
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)


class ApiClient:
    """Small, testable HTTP client wrapper for the FastAPI backend.

    Keeps a persistent httpx.Client to reuse connections and centralizes
    timeouts, error handling and logging.
    """

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(timeout=timeout)

    def get(self, path: str) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        logger.debug("GET %s", url)
        resp = self._client.get(url)
        resp.raise_for_status()
        return resp.json()

    def post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        logger.debug("POST %s payload_keys=%s", url, list(payload.keys()))
        resp = self._client.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            logger.exception("Error closing httpx client")
