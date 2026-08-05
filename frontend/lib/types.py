from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class ApiResponse:
    condition: str
    questions: List[str]
    guardrails: Dict[str, Any]
    sources: List[Dict[str, Any]]
    disclaimer: str


MODE_LABELS = {
    "clinical_staff": "Clinical Staff",
    "patient_education": "Patient Education",
    "insurance": "Insurance / Benefits",
}

DEFAULT_EXAMPLES = [
    "Type 2 diabetes management",
    "High blood pressure (hypertension)",
    "High cholesterol",
    "Asthma",
    "Prior authorization for medication",
]
