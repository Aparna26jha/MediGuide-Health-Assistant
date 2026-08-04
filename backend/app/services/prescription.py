"""Prescription image / PDF analysis service using Gemini Vision."""

from __future__ import annotations

import base64
import io
import json
import re

from google import genai
from google.genai import types

from app.config import Settings
from app.guardrails.safety import DISCLAIMER


EXTRACTION_PROMPT = """You are a healthcare document reader. Carefully examine this prescription or medical document.

Extract ONLY:
1. Drug / medication names visible in the document (brand or generic)
2. Medical conditions, diagnoses, or clinical terms mentioned
3. What type of document this appears to be

STRICT RULES:
- Do NOT repeat dosage amounts, frequencies, or quantities
- Do NOT make clinical recommendations
- Do NOT suggest whether medications are appropriate
- If text is unclear or unreadable, say so

Respond ONLY with valid JSON in exactly this format:
{
  "readable": true,
  "document_type": "prescription",
  "drugs": ["drug name 1", "drug name 2"],
  "conditions": ["condition 1"],
  "notes": "any important observation about the document"
}

If the image is NOT a medical document at all, return:
{"readable": false, "document_type": "unknown", "drugs": [], "conditions": [], "notes": "Not a medical document"}
"""

EXTRACTION_PROMPT_TEXT = """You are a healthcare document reader. Carefully read this prescription or medical document text.

Extract ONLY:
1. Drug / medication names mentioned (brand or generic)
2. Medical conditions, diagnoses, or clinical terms mentioned
3. What type of document this appears to be

STRICT RULES:
- Do NOT repeat dosage amounts, frequencies, or quantities
- Do NOT make clinical recommendations
- Do NOT suggest whether medications are appropriate

Respond ONLY with valid JSON in exactly this format:
{
  "readable": true,
  "document_type": "prescription",
  "drugs": ["drug name 1"],
  "conditions": ["condition 1"],
  "notes": "brief observation"
}

DOCUMENT TEXT:
"""

EDUCATION_PROMPT = """You are MediGuide, a healthcare patient education assistant.

A patient uploaded a medical document. The following items were identified (dosage details intentionally excluded for safety):
Medications mentioned: {drugs}
Conditions mentioned: {conditions}

Using ONLY the approved SOURCE CONTEXT below, provide:
1. A brief plain-language explanation of each identified condition (if available in context)
2. General lifestyle and self-care education relevant to these conditions
3. Questions the patient could ask their clinician at the next visit

STRICT RULES:
- Never comment on whether the specific medications are correct or appropriate
- Never suggest changing doses or switching medications
- Only use information from the SOURCE CONTEXT provided
- Use simple, patient-friendly language
- Cite sources as [Source 1], [Source 2] etc.
- If the context does not cover a topic, say so honestly

SOURCE CONTEXT:
{context}
"""


def _parse_json_response(raw: str) -> dict:
    raw = raw.strip()
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return {"readable": False, "drugs": [], "conditions": [], "document_type": "unknown", "notes": "Parse error"}


class PrescriptionService:
    def __init__(self, settings: Settings):
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model

    def extract_from_image(self, image_bytes: bytes, mime_type: str) -> dict:
        try:
            b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
            response = self.client.models.generate_content(
                model=self.model,
                contents=[
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(
                                inline_data=types.Blob(
                                    mime_type=mime_type,
                                    data=b64,
                                )
                            ),
                            types.Part(text=EXTRACTION_PROMPT),
                        ],
                    )
                ],
            )
            return _parse_json_response(response.text or "")
        except Exception as exc:
            return {
                "readable": False,
                "drugs": [],
                "conditions": [],
                "document_type": "unknown",
                "notes": f"Vision error: {exc}",
            }

    def extract_from_pdf_text(self, text: str) -> dict:
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=EXTRACTION_PROMPT_TEXT + text[:3000],
            )
            return _parse_json_response(response.text or "")
        except Exception as exc:
            return {
                "readable": False,
                "drugs": [],
                "conditions": [],
                "document_type": "unknown",
                "notes": f"Error: {exc}",
            }

    def summarize_education(self, education: str) -> str:
        prompt = (
            "Summarize the following patient education content in 2–3 clear, simple sentences "
            "that are easy for any patient to understand. Focus on the most actionable points.\n\n"
            + education[:2000]
        )
        try:
            response = self.client.models.generate_content(model=self.model, contents=prompt)
            return (response.text or "").strip()
        except Exception:
            return ""

    def generate_education(self, drugs: list[str], conditions: list[str], chunks: list) -> str:
        if not chunks:
            return (
                "I could not find relevant approved educational content for the identified topics. "
                "Please ask your care team directly about your medications and conditions.\n\n"
                + DISCLAIMER
            )

        context_parts = []
        for i, chunk in enumerate(chunks, start=1):
            context_parts.append(f"[Source {i}] Title: {chunk.title}\nCategory: {chunk.category}\n{chunk.text}")
        context = "\n\n".join(context_parts)

        prompt = EDUCATION_PROMPT.format(
            drugs=", ".join(drugs) if drugs else "none identified",
            conditions=", ".join(conditions) if conditions else "none identified",
            context=context,
        )
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
            )
            text = (response.text or "").strip()
            if not text:
                return "Could not generate educational content.\n\n" + DISCLAIMER
            return text + "\n\n" + DISCLAIMER
        except Exception as exc:
            return f"Error generating education content: {exc}\n\n" + DISCLAIMER
