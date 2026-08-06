"""Azure OpenAI generation, summarization, and Whisper transcription."""

from __future__ import annotations

import io
import logging
import re

from openai import AzureOpenAI

from app.config import Settings
from app.guardrails.safety import DISCLAIMER
from app.rag.knowledge import RetrievedChunk

logger = logging.getLogger("mediguide.llm")

MODE_INSTRUCTIONS = {
    "clinical_staff": (
        "Audience: clinical and care-team staff. Use precise but concise language. "
        "Do not invent protocols. Prefer institutional guideline language from the context."
    ),
    "patient_education": (
        "Audience: patients or patient-service teams preparing plain-language explanations. "
        "Use short sentences, avoid jargon, and keep a supportive tone."
    ),
    "insurance": (
        "Audience: patient-service teams answering benefits questions. "
        "Be explicit that benefits must be verified in the live payer system."
    ),
}

SYSTEM_PREAMBLE = (
    "You are MediGuide, a healthcare clinical knowledge and patient-education assistant. "
    "You may ONLY use approved SOURCE CONTEXT provided by the user. "
    "Never diagnose, never prescribe, never invent coverage amounts. "
    "Always write the final answer in clear English (US/UK spelling fine). "
    "Do not reply in Hindi or any other language unless the user explicitly asks for that language. "
    "Never return JSON unless the user explicitly asks for JSON."
)


class AzureOpenAIService:
    """Chat + Whisper client for MediGuide (Azure OpenAI deployments)."""

    def __init__(self, settings: Settings):
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise ValueError(
                "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY are required. "
                "Add them to your .env file."
            )
        self.settings = settings
        self.chat = AzureOpenAI(
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            azure_endpoint=settings.azure_openai_endpoint.rstrip("/"),
        )
        whisper_endpoint = (
            settings.azure_openai_whisper_endpoint or settings.azure_openai_endpoint
        ).rstrip("/")
        whisper_key = settings.azure_openai_whisper_api_key or settings.azure_openai_api_key
        self.whisper = AzureOpenAI(
            api_key=whisper_key,
            api_version=settings.azure_openai_whisper_api_version,
            azure_endpoint=whisper_endpoint,
        )
        self.chat_deployment = settings.azure_openai_chat_deployment
        self.whisper_deployment = settings.azure_openai_whisper_deployment
        self.prompt_version = settings.prompt_version

    def _chat(self, user_prompt: str, *, system: str | None = None) -> str:
        messages = [
            {"role": "system", "content": system or SYSTEM_PREAMBLE},
            {"role": "user", "content": user_prompt},
        ]
        # gpt-5-mini spends completion budget on internal reasoning first.
        # Too-low max_completion_tokens => empty visible content.
        kwargs = {
            "model": self.chat_deployment,
            "messages": messages,
            "max_completion_tokens": 8192,
        }
        try:
            response = self.chat.chat.completions.create(
                **kwargs,
                reasoning_effort="minimal",
            )
        except TypeError:
            # Older SDK may not accept reasoning_effort
            response = self.chat.chat.completions.create(**kwargs)
        except Exception as exc:
            # Some Azure API versions reject reasoning_effort on chat.completions
            if "reasoning_effort" in str(exc).lower() or "unknown" in str(exc).lower():
                try:
                    response = self.chat.chat.completions.create(**kwargs)
                except Exception as exc2:
                    logger.exception("Azure chat completion failed: %s", exc2)
                    raise
            else:
                logger.exception("Azure chat completion failed: %s", exc)
                raise

        text = (response.choices[0].message.content or "").strip()
        if not text:
            logger.warning(
                "Empty chat content from %s (finish_reason=%s). "
                "Increase max_completion_tokens or lower reasoning effort.",
                self.chat_deployment,
                getattr(response.choices[0], "finish_reason", None),
            )
        return text

    def generate_answer(self, question: str, mode: str, chunks: list[RetrievedChunk]) -> str:
        context_blocks = []
        for i, chunk in enumerate(chunks, start=1):
            context_blocks.append(
                f"[Source {i}] Title: {chunk.title}\n"
                f"Category: {chunk.category}\n"
                f"Path: {chunk.source_path}\n"
                f"{chunk.text}"
            )
        context = "\n\n".join(context_blocks)

        prompt = f"""
Prompt version: {self.prompt_version}

You may ONLY use the approved SOURCE CONTEXT below. If the sources are insufficient, say so clearly.

Rules:
- Always answer in English.
- Never diagnose the user.
- Never prescribe medicines or dosages for a specific person.
- Never invent coverage amounts or guarantee insurance payment.
- Cite sources inline like [Source 1], [Source 2]. Do not paste long file paths in the answer body.
- Keep the answer grounded, clear, and useful for the selected mode.
- Write plain prose or markdown bullets — never JSON.
- End with a brief reminder that this is not personal medical advice.

Mode instructions:
{MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS['clinical_staff'])}

SOURCE CONTEXT:
{context}

USER QUESTION:
{question}
""".strip()

        text = self._chat(prompt)
        if not text:
            return (
                "I could not generate a grounded response from the approved sources. "
                "Please try again or ask a clinician.\n\n" + DISCLAIMER
            )
        return text

    def summarize(self, answer: str, mode: str) -> str:
        prompt = f"""
Prompt version: {self.prompt_version}
Summarize the following healthcare assistant answer into 3 short English bullet points for the '{mode}' audience.
Do not add new clinical claims. Keep it grounded and include a one-line safety reminder at the end.
Write plain English text only — never JSON, never Hindi.

ANSWER:
{answer}
""".strip()
        return self._chat(prompt)

    def generate_appointment_questions(
        self, condition: str, mode: str, chunks: list[RetrievedChunk]
    ) -> list[str]:
        context = "\n\n".join(f"[Source {i+1}] {c.text}" for i, c in enumerate(chunks[:4]))
        prompt = (
            f"Prompt version: {self.prompt_version}\n"
            f"You are MediGuide, helping a patient prepare for a doctor appointment.\n\n"
            f"Patient's condition/concern: {condition}\n"
            f"Audience: {mode.replace('_', ' ')}\n\n"
            "Based ONLY on the approved medical information below, generate exactly 8 specific, "
            "helpful questions to ask their doctor.\n"
            "Each question must directly relate to the condition, end with a question mark, "
            "and be appropriate for the audience above.\n"
            "Write every question in English.\n"
            "IMPORTANT: Do NOT provide medical advice — only generate questions.\n\n"
            f"APPROVED SOURCES:\n{context}\n\n"
            "Return a plain numbered list (1. 2. 3. …), nothing else."
        )
        try:
            text = self._chat(prompt)
        except Exception:
            return []

        questions: list[str] = []
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            cleaned = re.sub(r"^(\d+[\.\)]\s*|\*\s*|-\s*|•\s*)", "", line).strip()
            if cleaned and len(cleaned) > 10:
                questions.append(cleaned)
        return questions[:10] or [
            "What is my diagnosis and what does it mean for my daily life?",
            "What are my treatment options?",
            "What lifestyle changes should I make?",
        ]

    def generate_symptom_overview(
        self, symptoms: str, mode: str, chunks: list[RetrievedChunk]
    ) -> str:
        context_blocks = [
            f"[Source {i+1}] Title: {c.title}\n{c.text}" for i, c in enumerate(chunks)
        ]
        context = "\n\n".join(context_blocks)
        prompt = (
            f"Prompt version: {self.prompt_version}\n"
            "You are MediGuide — a healthcare educational assistant. "
            "You provide EDUCATIONAL INFORMATION ONLY. You NEVER diagnose.\n\n"
            f"Patient-reported symptoms: {symptoms}\n\n"
            "CRITICAL RULES:\n"
            "- Always write in English.\n"
            "- Say 'conditions sometimes associated with these symptoms include…' NOT 'you have…'\n"
            "- Never prescribe medication or recommend specific dosages\n"
            "- Always advise the patient to consult a healthcare provider\n"
            "- Base your response ONLY on the approved sources below\n"
            "- Flag any symptom that may warrant urgent/emergency care\n\n"
            f"{MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS['patient_education'])}\n\n"
            f"APPROVED SOURCE CONTEXT:\n{context}\n\n"
            "Provide a structured educational overview covering:\n"
            "1. Educational context for these symptoms (not a diagnosis)\n"
            "2. When to seek urgent or emergency care\n"
            "3. General wellness considerations from the approved sources\n"
            "4. Questions to ask a healthcare provider\n\n"
            f"SYMPTOMS: {symptoms}"
        )
        text = self._chat(prompt)
        if not text:
            return (
                "Unable to generate a grounded educational overview. "
                "Please consult a healthcare provider directly.\n\n" + DISCLAIMER
            )
        return text

    def transcribe_audio(self, audio_bytes: bytes, mime_type: str) -> str:
        """Transcribe audio using Azure OpenAI Whisper deployment."""
        ext = "webm"
        if "wav" in mime_type:
            ext = "wav"
        elif "mpeg" in mime_type or "mp3" in mime_type:
            ext = "mp3"
        elif "mp4" in mime_type or "m4a" in mime_type:
            ext = "m4a"
        elif "ogg" in mime_type:
            ext = "ogg"

        buffer = io.BytesIO(audio_bytes)
        buffer.name = f"audio.{ext}"
        try:
            # Force English transcription so downstream answers stay in English.
            result = self.whisper.audio.transcriptions.create(
                model=self.whisper_deployment,
                file=buffer,
                language="en",
                prompt="Transcribe the spoken healthcare question in English.",
            )
            text = (getattr(result, "text", None) or str(result) or "").strip()
            return text or "[unclear]"
        except TypeError:
            try:
                buffer.seek(0)
                result = self.whisper.audio.transcriptions.create(
                    model=self.whisper_deployment,
                    file=buffer,
                    language="en",
                )
                text = (getattr(result, "text", None) or str(result) or "").strip()
                return text or "[unclear]"
            except Exception as exc:
                logger.exception("Whisper transcription failed: %s", exc)
                return f"[transcription error: {exc}]"
        except Exception as exc:
            logger.exception("Whisper transcription failed: %s", exc)
            return f"[transcription error: {exc}]"
