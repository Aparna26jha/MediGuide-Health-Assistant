"""Basic query / feedback logging for LLMOps expectations."""

from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger("mediguide.telemetry")


class TelemetryStore:
    def __init__(self, logs_dir: str):
        self.dir = Path(logs_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.query_log = self.dir / "queries.jsonl"
        self.feedback_log = self.dir / "feedback.jsonl"

    def new_request_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def log_query(
        self,
        *,
        request_id: str,
        endpoint: str,
        question: str,
        mode: str,
        sources: list[str],
        grounded: bool,
        answer_not_found: bool,
        risk_level: str,
        response_time_ms: float,
        prompt_version: str,
        model: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        record = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "request_id": request_id,
            "endpoint": endpoint,
            "question": question[:500],
            "mode": mode,
            "sources": sources,
            "grounded": grounded,
            "answer_not_found": answer_not_found,
            "hallucination_risk_flag": (not grounded) or answer_not_found,
            "risk_level": risk_level,
            "response_time_ms": round(response_time_ms, 1),
            "prompt_version": prompt_version,
            "model": model,
        }
        if extra:
            record.update(extra)
        self._append(self.query_log, record)
        logger.info(
            "query id=%s endpoint=%s grounded=%s anf=%s sources=%s latency_ms=%.1f",
            request_id,
            endpoint,
            grounded,
            answer_not_found,
            len(sources),
            response_time_ms,
        )

    def log_feedback(
        self,
        *,
        request_id: str,
        rating: str,
        comment: str,
        endpoint: str,
    ) -> None:
        record = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "request_id": request_id,
            "rating": rating,
            "comment": comment[:1000],
            "endpoint": endpoint,
        }
        self._append(self.feedback_log, record)
        logger.info("feedback id=%s rating=%s endpoint=%s", request_id, rating, endpoint)

    def _append(self, path: Path, record: dict[str, Any]) -> None:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
