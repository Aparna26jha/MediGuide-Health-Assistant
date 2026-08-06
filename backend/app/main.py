"""FastAPI entrypoint for the Healthcare RAG assistant (Azure OpenAI)."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.guardrails.safety import DISCLAIMER, enforce_grounding, evaluate_guardrails
from app.models.schemas import (
    AppointmentPrepRequest,
    AppointmentPrepResponse,
    DocumentItem,
    DocumentsResponse,
    FeedbackRequest,
    FeedbackResponse,
    GuardrailResult,
    HealthResponse,
    PrescriptionExtraction,
    PrescriptionResponse,
    QueryRequest,
    QueryResponse,
    ReindexResponse,
    SourceDocument,
    SymptomRequest,
    SymptomResponse,
    VoiceAskResponse,
)
from app.rag.knowledge import KnowledgeBase
from app.services.azure_openai import AzureOpenAIService
from app.services.prescription import PrescriptionService
from app.services.telemetry import TelemetryStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("mediguide.api")

settings = get_settings()
kb: KnowledgeBase | None = None
llm: AzureOpenAIService | None = None
rx_service: PrescriptionService | None = None
telemetry: TelemetryStore | None = None


def _sources_payload(chunks) -> list[SourceDocument]:
    return [
        SourceDocument(
            title=c.title,
            category=c.category,
            snippet=c.text[:280] + ("..." if len(c.text) > 280 else ""),
            full_text=c.text,
            source_path=c.source_path,
            score=c.score,
        )
        for c in chunks
    ]


@asynccontextmanager
async def lifespan(_: FastAPI):
    global kb, llm, rx_service, telemetry
    if not settings.azure_openai_api_key or not settings.azure_openai_endpoint:
        raise RuntimeError(
            "Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY "
            "(local .env or Render Environment) before starting the API."
        )
    if settings.azure_openai_api_key.startswith("your_"):
        raise RuntimeError("Replace placeholder Azure API keys with real keys.")

    telemetry = TelemetryStore(settings.logs_dir)
    kb = KnowledgeBase(settings)
    llm = AzureOpenAIService(settings)
    rx_service = PrescriptionService(settings)
    logger.info(
        "API starting with Azure OpenAI chat=%s embed=%s whisper=%s prompt=%s",
        settings.azure_openai_chat_deployment,
        settings.azure_openai_embedding_deployment,
        settings.azure_openai_whisper_deployment,
        settings.prompt_version,
    )
    kb.start_background_index(force=False)
    yield


app = FastAPI(
    title="MediGuide API",
    description=(
        "Clinical Knowledge and Patient Education Assistant with Healthcare RAG, "
        "Azure OpenAI, and safety guardrails."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["system"])
def root():
    return {
        "name": "MediGuide API",
        "status": "ok",
        "provider": "azure_openai",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health():
    assert kb is not None
    status = "healthy" if kb.is_ready else kb.index_status
    if kb.index_error:
        status = "error"
    return HealthResponse(
        status=status,
        documents_indexed=kb.documents_indexed(),
        categories=kb.category_counts(),
        model=settings.azure_openai_chat_deployment,
        prompt_version=settings.prompt_version,
        provider="azure_openai",
    )


@app.post("/reindex", response_model=ReindexResponse, tags=["system"])
def reindex():
    assert kb is not None
    if kb.index_status == "indexing":
        raise HTTPException(status_code=409, detail="Indexing already in progress.")
    try:
        docs, chunks = kb.index(force=True)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return ReindexResponse(status="reindexed", documents_indexed=docs, chunks_indexed=chunks)


@app.post("/feedback", response_model=FeedbackResponse, tags=["llmops"])
def submit_feedback(payload: FeedbackRequest):
    assert telemetry is not None
    telemetry.log_feedback(
        request_id=payload.request_id,
        rating=payload.rating,
        comment=payload.comment,
        endpoint=payload.endpoint,
    )
    return FeedbackResponse(status="recorded", request_id=payload.request_id)


@app.post("/ask", response_model=QueryResponse, tags=["assistant"])
def ask(payload: QueryRequest):
    assert kb is not None and llm is not None and telemetry is not None
    started = time.perf_counter()
    request_id = telemetry.new_request_id()

    decision = evaluate_guardrails(payload.question)
    guardrails = GuardrailResult(
        allowed=decision.allowed,
        risk_level=decision.risk_level,  # type: ignore[arg-type]
        checks=decision.checks,
        disclaimer=decision.disclaimer,
    )

    if not decision.allowed:
        elapsed = (time.perf_counter() - started) * 1000
        telemetry.log_query(
            request_id=request_id,
            endpoint="/ask",
            question=payload.question,
            mode=payload.mode,
            sources=[],
            grounded=False,
            answer_not_found=False,
            risk_level=decision.risk_level,
            response_time_ms=elapsed,
            prompt_version=settings.prompt_version,
            model=settings.azure_openai_chat_deployment,
            extra={"blocked": True},
        )
        return QueryResponse(
            answer=decision.blocked_message or decision.disclaimer,
            summary=None,
            grounded=False,
            sources=[],
            guardrails=guardrails,
            mode=payload.mode,
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
            answer_not_found=False,
        )

    if not kb.is_ready:
        raise HTTPException(
            status_code=503,
            detail=(
                "Knowledge base is still indexing. Wait a few seconds and try again. "
                f"Current status: {kb.index_status}"
                + (f" ({kb.index_error})" if kb.index_error else "")
            ),
        )

    chunks = kb.retrieve(decision.sanitized_question, mode=payload.mode)
    strong_chunks = [c for c in chunks if c.score >= 0.15] or chunks[:2]
    answer_not_found = False

    if not strong_chunks:
        answer, grounded = enforce_grounding("", has_sources=False)
        answer_not_found = True
        summary = None
        sources: list[SourceDocument] = []
    else:
        raw_answer = llm.generate_answer(decision.sanitized_question, payload.mode, strong_chunks)
        answer, grounded = enforce_grounding(raw_answer, has_sources=True)
        summary = llm.summarize(answer, payload.mode) if payload.summarize else None
        sources = _sources_payload(strong_chunks)

    elapsed = (time.perf_counter() - started) * 1000
    telemetry.log_query(
        request_id=request_id,
        endpoint="/ask",
        question=payload.question,
        mode=payload.mode,
        sources=[s.source_path for s in sources],
        grounded=grounded,
        answer_not_found=answer_not_found,
        risk_level=decision.risk_level,
        response_time_ms=elapsed,
        prompt_version=settings.prompt_version,
        model=settings.azure_openai_chat_deployment,
    )

    return QueryResponse(
        answer=answer,
        summary=summary,
        grounded=grounded,
        sources=sources,
        guardrails=guardrails,
        mode=payload.mode,
        request_id=request_id,
        response_time_ms=round(elapsed, 1),
        prompt_version=settings.prompt_version,
        answer_not_found=answer_not_found,
    )


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_PDF_TYPE = "application/pdf"
MAX_FILE_BYTES = 10 * 1024 * 1024


@app.post("/analyze-prescription", response_model=PrescriptionResponse, tags=["assistant"])
async def analyze_prescription(
    file: UploadFile = File(...),
    mode: str = Form(default="patient_education"),
    summarize: bool = Form(default=False),
):
    assert kb is not None and rx_service is not None and telemetry is not None
    started = time.perf_counter()
    request_id = telemetry.new_request_id()

    if not kb.is_ready:
        raise HTTPException(status_code=503, detail="Knowledge base still indexing. Please wait.")

    content_type = (file.content_type or "").lower()
    file_bytes = await file.read()

    if len(file_bytes) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File too large. Maximum is 10 MB.")

    if content_type in ALLOWED_IMAGE_TYPES:
        extraction_raw = rx_service.extract_from_image(file_bytes, content_type)
    elif content_type == ALLOWED_PDF_TYPE or (file.filename or "").lower().endswith(".pdf"):
        try:
            import io
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(file_bytes))
            pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Could not read PDF: {exc}") from exc
        extraction_raw = rx_service.extract_from_pdf_text(pdf_text)
    else:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload a JPG, PNG, WEBP image or a PDF.",
        )

    extraction = PrescriptionExtraction(
        readable=extraction_raw.get("readable", False),
        document_type=extraction_raw.get("document_type", "unknown"),
        drugs=extraction_raw.get("drugs", []),
        conditions=extraction_raw.get("conditions", []),
        notes=extraction_raw.get("notes", ""),
    )

    search_query = " ".join(extraction.conditions + extraction.drugs) or "prescription medication"
    decision = evaluate_guardrails(search_query)
    guardrails_result = GuardrailResult(
        allowed=decision.allowed,
        risk_level=decision.risk_level,  # type: ignore[arg-type]
        checks=decision.checks,
        disclaimer=decision.disclaimer,
    )

    def _finish(education: str, grounded: bool, sources: list[SourceDocument], anf: bool, summary=None):
        elapsed = (time.perf_counter() - started) * 1000
        telemetry.log_query(
            request_id=request_id,
            endpoint="/analyze-prescription",
            question=search_query,
            mode=mode,
            sources=[s.source_path for s in sources],
            grounded=grounded,
            answer_not_found=anf,
            risk_level=decision.risk_level,
            response_time_ms=elapsed,
            prompt_version=settings.prompt_version,
            model=settings.azure_openai_chat_deployment,
        )
        return PrescriptionResponse(
            extraction=extraction,
            education=education,
            summary=summary,
            sources=sources,
            grounded=grounded,
            guardrails=guardrails_result,
            disclaimer=DISCLAIMER,
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
            answer_not_found=anf,
        )

    if not decision.allowed:
        return _finish(decision.blocked_message or decision.disclaimer, False, [], False)

    if not extraction.readable:
        return _finish(
            "The document could not be read or is not a recognised medical document. "
            "Please upload a clear image of a prescription or medical document.\n\n" + DISCLAIMER,
            False,
            [],
            True,
        )

    chunks = kb.retrieve(search_query, mode=mode, top_k=5)
    strong_chunks = [c for c in chunks if c.score >= 0.15] or chunks[:3]
    anf = not bool(strong_chunks)
    education = rx_service.generate_education(extraction.drugs, extraction.conditions, strong_chunks)
    summary = rx_service.summarize_education(education) if summarize else None
    sources = _sources_payload(strong_chunks)
    return _finish(education, bool(strong_chunks), sources, anf, summary or None)


@app.get("/documents", response_model=DocumentsResponse, tags=["assistant"])
def list_documents():
    assert kb is not None
    if not kb.is_ready:
        raise HTTPException(status_code=503, detail="Knowledge base still indexing.")

    raw = kb.list_all()
    by_cat: dict[str, int] = {}
    items: list[DocumentItem] = []
    for d in raw:
        label = d.get("category_label", d.get("category", "Unknown"))
        by_cat[label] = by_cat.get(label, 0) + 1
        items.append(
            DocumentItem(
                title=d["title"],
                category=d["category"],
                category_label=d["category_label"],
                source_path=d["source_path"],
                snippet=d["snippet"],
                full_text=d["full_text"],
                chunk_count=d.get("chunk_count", 1),
            )
        )
    return DocumentsResponse(total=len(items), by_category=by_cat, documents=items)


ALLOWED_AUDIO_TYPES = {
    "audio/wav",
    "audio/wave",
    "audio/webm",
    "audio/mp4",
    "audio/ogg",
    "audio/mpeg",
}


@app.post("/voice-ask", response_model=VoiceAskResponse, tags=["assistant"])
async def voice_ask(
    file: UploadFile = File(...),
    mode: str = Form(default="clinical_staff"),
    summarize: bool = Form(default=False),
):
    assert kb is not None and llm is not None and telemetry is not None
    started = time.perf_counter()
    request_id = telemetry.new_request_id()

    if not kb.is_ready:
        raise HTTPException(status_code=503, detail="Knowledge base still indexing. Please wait.")

    audio_bytes = await file.read()
    if len(audio_bytes) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file too large. Max 20 MB.")

    content_type = file.content_type or "audio/wav"
    transcription = llm.transcribe_audio(audio_bytes, content_type)

    if transcription.startswith("["):
        elapsed = (time.perf_counter() - started) * 1000
        empty_decision = evaluate_guardrails("audio transcription")
        telemetry.log_query(
            request_id=request_id,
            endpoint="/voice-ask",
            question=transcription,
            mode=mode,
            sources=[],
            grounded=False,
            answer_not_found=True,
            risk_level="low",
            response_time_ms=elapsed,
            prompt_version=settings.prompt_version,
            model=settings.azure_openai_whisper_deployment,
        )
        return VoiceAskResponse(
            transcription=transcription,
            answer="Could not transcribe the audio clearly. Please try again in a quiet environment.",
            summary=None,
            grounded=False,
            sources=[],
            guardrails=GuardrailResult(
                allowed=False,
                risk_level="low",
                checks=["audio_unclear"],
                disclaimer=empty_decision.disclaimer,
            ),
            mode=mode,  # type: ignore[arg-type]
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
            answer_not_found=True,
        )

    decision = evaluate_guardrails(transcription)
    guardrails = GuardrailResult(
        allowed=decision.allowed,
        risk_level=decision.risk_level,  # type: ignore[arg-type]
        checks=decision.checks,
        disclaimer=decision.disclaimer,
    )

    if not decision.allowed:
        elapsed = (time.perf_counter() - started) * 1000
        telemetry.log_query(
            request_id=request_id,
            endpoint="/voice-ask",
            question=transcription,
            mode=mode,
            sources=[],
            grounded=False,
            answer_not_found=False,
            risk_level=decision.risk_level,
            response_time_ms=elapsed,
            prompt_version=settings.prompt_version,
            model=settings.azure_openai_chat_deployment,
            extra={"blocked": True},
        )
        return VoiceAskResponse(
            transcription=transcription,
            answer=decision.blocked_message or decision.disclaimer,
            summary=None,
            grounded=False,
            sources=[],
            guardrails=guardrails,
            mode=mode,  # type: ignore[arg-type]
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
            answer_not_found=False,
        )

    chunks = kb.retrieve(decision.sanitized_question, mode=mode)
    strong_chunks = [c for c in chunks if c.score >= 0.15] or chunks[:2]
    answer_not_found = False

    if not strong_chunks:
        answer, grounded = enforce_grounding("", has_sources=False)
        answer_not_found = True
    else:
        raw_answer = llm.generate_answer(decision.sanitized_question, mode, strong_chunks)
        answer, grounded = enforce_grounding(raw_answer, has_sources=True)

    summary: str | None = None
    if summarize and strong_chunks:
        summary = llm.summarize(answer, mode) or None

    sources = _sources_payload(strong_chunks)
    elapsed = (time.perf_counter() - started) * 1000
    telemetry.log_query(
        request_id=request_id,
        endpoint="/voice-ask",
        question=transcription,
        mode=mode,
        sources=[s.source_path for s in sources],
        grounded=grounded,
        answer_not_found=answer_not_found,
        risk_level=decision.risk_level,
        response_time_ms=elapsed,
        prompt_version=settings.prompt_version,
        model=settings.azure_openai_chat_deployment,
    )

    return VoiceAskResponse(
        transcription=transcription,
        answer=answer,
        summary=summary,
        grounded=grounded,
        sources=sources,
        guardrails=guardrails,
        mode=mode,  # type: ignore[arg-type]
        request_id=request_id,
        response_time_ms=round(elapsed, 1),
        prompt_version=settings.prompt_version,
        answer_not_found=answer_not_found,
    )


@app.post("/appointment-prep", response_model=AppointmentPrepResponse, tags=["assistant"])
def appointment_prep(payload: AppointmentPrepRequest):
    assert kb is not None and llm is not None and telemetry is not None
    started = time.perf_counter()
    request_id = telemetry.new_request_id()

    if not kb.is_ready:
        raise HTTPException(status_code=503, detail="Knowledge base still indexing. Please wait.")

    decision = evaluate_guardrails(payload.condition)
    guardrails = GuardrailResult(
        allowed=decision.allowed,
        risk_level=decision.risk_level,  # type: ignore[arg-type]
        checks=decision.checks,
        disclaimer=decision.disclaimer,
    )

    if not decision.allowed:
        elapsed = (time.perf_counter() - started) * 1000
        return AppointmentPrepResponse(
            condition=payload.condition,
            questions=[decision.blocked_message or decision.disclaimer],
            sources=[],
            guardrails=guardrails,
            disclaimer=DISCLAIMER,
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
        )

    chunks = kb.retrieve(decision.sanitized_question, mode=payload.mode, top_k=5)
    strong_chunks = [c for c in chunks if c.score >= 0.15] or chunks[:3]
    questions = llm.generate_appointment_questions(
        payload.condition, payload.mode, strong_chunks
    )
    sources = _sources_payload(strong_chunks)
    elapsed = (time.perf_counter() - started) * 1000
    telemetry.log_query(
        request_id=request_id,
        endpoint="/appointment-prep",
        question=payload.condition,
        mode=payload.mode,
        sources=[s.source_path for s in sources],
        grounded=bool(strong_chunks),
        answer_not_found=not bool(strong_chunks),
        risk_level=decision.risk_level,
        response_time_ms=elapsed,
        prompt_version=settings.prompt_version,
        model=settings.azure_openai_chat_deployment,
    )

    return AppointmentPrepResponse(
        condition=payload.condition,
        questions=questions,
        sources=sources,
        guardrails=guardrails,
        disclaimer=DISCLAIMER,
        request_id=request_id,
        response_time_ms=round(elapsed, 1),
        prompt_version=settings.prompt_version,
    )


@app.post("/symptom-educator", response_model=SymptomResponse, tags=["assistant"])
def symptom_educator(payload: SymptomRequest):
    assert kb is not None and llm is not None and telemetry is not None
    started = time.perf_counter()
    request_id = telemetry.new_request_id()

    if not kb.is_ready:
        raise HTTPException(status_code=503, detail="Knowledge base still indexing. Please wait.")

    decision = evaluate_guardrails(payload.symptoms)
    guardrails = GuardrailResult(
        allowed=decision.allowed,
        risk_level=decision.risk_level,  # type: ignore[arg-type]
        checks=decision.checks,
        disclaimer=decision.disclaimer,
    )

    if not decision.allowed:
        elapsed = (time.perf_counter() - started) * 1000
        return SymptomResponse(
            symptoms=payload.symptoms,
            overview=decision.blocked_message or decision.disclaimer,
            summary=None,
            grounded=False,
            sources=[],
            guardrails=guardrails,
            disclaimer=DISCLAIMER,
            request_id=request_id,
            response_time_ms=round(elapsed, 1),
            prompt_version=settings.prompt_version,
            answer_not_found=False,
        )

    chunks = kb.retrieve(decision.sanitized_question, mode=payload.mode, top_k=5)
    strong_chunks = [c for c in chunks if c.score >= 0.15] or chunks[:3]
    answer_not_found = False

    if not strong_chunks:
        overview, grounded = enforce_grounding("", has_sources=False)
        answer_not_found = True
    else:
        raw = llm.generate_symptom_overview(payload.symptoms, payload.mode, strong_chunks)
        overview, grounded = enforce_grounding(raw, has_sources=True)

    summary: str | None = None
    if payload.summarize and strong_chunks:
        summary = llm.summarize(overview, payload.mode) or None

    sources = _sources_payload(strong_chunks)
    elapsed = (time.perf_counter() - started) * 1000
    telemetry.log_query(
        request_id=request_id,
        endpoint="/symptom-educator",
        question=payload.symptoms,
        mode=payload.mode,
        sources=[s.source_path for s in sources],
        grounded=grounded,
        answer_not_found=answer_not_found,
        risk_level=decision.risk_level,
        response_time_ms=elapsed,
        prompt_version=settings.prompt_version,
        model=settings.azure_openai_chat_deployment,
    )

    return SymptomResponse(
        symptoms=payload.symptoms,
        overview=overview,
        summary=summary,
        grounded=grounded,
        sources=sources,
        guardrails=guardrails,
        disclaimer=DISCLAIMER,
        request_id=request_id,
        response_time_ms=round(elapsed, 1),
        prompt_version=settings.prompt_version,
        answer_not_found=answer_not_found,
    )
