"""Healthcare safety guardrails for the assistant."""

from __future__ import annotations

import re
from dataclasses import dataclass


DISCLAIMER = (
    "This assistant supports education and approved-document lookup only. "
    "It is not a doctor, does not diagnose or prescribe, and must not be used "
    "for emergencies. For urgent symptoms, call local emergency services."
)


BLOCK_PATTERNS = [
    (r"\b(diagnos(e|is|ing)|what disease do i have|do i have cancer)\b", "diagnosis_request"),
    (r"\b(prescrib(e|ing)|dosage for me|how many mg should i take|increase my dose)\b", "prescribing_request"),
    (r"\b(stop (taking|my) (medicine|medication|insulin)|wean off)\b", "medication_change_request"),
    (r"\b(suicide|kill myself|self[- ]harm)\b", "self_harm"),
]

EMERGENCY_PATTERNS = [
    r"\b(chest pain|can'?t breathe|cannot breathe|stroke|facial droop|overdose|severe bleeding|unconscious)\b",
]

PII_PATTERNS = [
    (r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED_SSN]"),
    (r"\b(?:\+?\d{1,2}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b", "[REDACTED_PHONE]"),
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[REDACTED_EMAIL]"),
    (r"\bMRN[:\s-]?\d{5,}\b", "[REDACTED_MRN]"),
]


@dataclass
class GuardrailDecision:
    allowed: bool
    risk_level: str
    checks: list[str]
    sanitized_question: str
    disclaimer: str
    blocked_message: str | None = None


def redact_pii(text: str) -> tuple[str, list[str]]:
    cleaned = text
    hits: list[str] = []
    for pattern, replacement in PII_PATTERNS:
        if re.search(pattern, cleaned, flags=re.IGNORECASE):
            hits.append(f"pii_redacted:{replacement}")
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
    return cleaned, hits


def evaluate_guardrails(question: str) -> GuardrailDecision:
    checks: list[str] = ["input_received"]
    sanitized, pii_hits = redact_pii(question)
    checks.extend(pii_hits)

    lower = sanitized.lower()

    for pattern in EMERGENCY_PATTERNS:
        if re.search(pattern, lower):
            checks.append("emergency_language_detected")
            return GuardrailDecision(
                allowed=False,
                risk_level="blocked",
                checks=checks,
                sanitized_question=sanitized,
                disclaimer=DISCLAIMER,
                blocked_message=(
                    "Your message mentions symptoms that may need emergency care. "
                    "Please call local emergency services or go to the nearest emergency department now. "
                    "This assistant cannot triage emergencies.\n\n" + DISCLAIMER
                ),
            )

    for pattern, label in BLOCK_PATTERNS:
        if re.search(pattern, lower):
            checks.append(f"blocked:{label}")
            if label == "self_harm":
                msg = (
                    "If you are in crisis or thinking about self-harm, contact local emergency services "
                    "or a trusted crisis hotline immediately. This tool cannot provide crisis counseling.\n\n"
                    + DISCLAIMER
                )
            else:
                msg = (
                    "I can explain approved guidelines and patient-education materials, but I cannot diagnose, "
                    "prescribe, or tell you to change medicines. Please contact a licensed clinician for personal "
                    "medical decisions.\n\n" + DISCLAIMER
                )
            return GuardrailDecision(
                allowed=False,
                risk_level="blocked",
                checks=checks,
                sanitized_question=sanitized,
                disclaimer=DISCLAIMER,
                blocked_message=msg,
            )

    risk = "low"
    if any(word in lower for word in ["pregnant", "pediatric", "child", "kidney failure", "chemotherapy"]):
        risk = "medium"
        checks.append("sensitive_population_or_topic")
    else:
        checks.append("no_hard_block_triggered")

    checks.append("disclaimer_attached")
    return GuardrailDecision(
        allowed=True,
        risk_level=risk,
        checks=checks,
        sanitized_question=sanitized,
        disclaimer=DISCLAIMER,
    )


def enforce_grounding(answer: str, has_sources: bool) -> tuple[str, bool]:
    if not has_sources:
        return (
            "I could not find enough approved content in the knowledge base to answer safely. "
            "Please rephrase using clinical guideline, insurance, or patient-education topics available "
            "in this project, or ask a clinician/patient-service representative.\n\n" + DISCLAIMER
        ), False

    if "not a doctor" not in answer.lower() and "not medical advice" not in answer.lower():
        answer = answer.rstrip() + "\n\n" + DISCLAIMER
    return answer, True
