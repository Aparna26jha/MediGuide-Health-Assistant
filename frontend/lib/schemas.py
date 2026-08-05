from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class Source(BaseModel):
    title: str
    category: Optional[str] = None
    score: Optional[float] = None
    snippet: Optional[str] = None
    source_path: Optional[str] = None
    full_text: Optional[str] = None


class Guardrails(BaseModel):
    risk_level: str
    disclaimer: str
    checks: List[str] = []


class ApiResponse(BaseModel):
    answer: str
    summary: Optional[str] = None
    grounded: bool = False
    answer_not_found: bool = False
    sources: List[Source] = []
    guardrails: Guardrails
    response_time_ms: Optional[float] = None
    request_id: Optional[str] = None
    mode: Optional[str] = None
    prompt_version: Optional[str] = None
