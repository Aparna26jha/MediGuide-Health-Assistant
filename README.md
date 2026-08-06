# MediGuide — Clinical Knowledge & Patient Education Assistant

> **Domain:** Healthcare  
> **Topic:** Clinical Knowledge and Patient Education Assistant  
> **Stack:** GenAI · Healthcare RAG · Summarisation · Safety Guardrails · FastAPI · Streamlit · Docker · **Azure OpenAI**

**Live demo:** [https://tinyurl.com/mediguide-azure](https://tinyurl.com/mediguide-azure)

MediGuide is a full-stack healthcare GenAI assistant that searches **51 synthetic approved documents** (clinical guidelines, insurance policies, and patient education), retrieves evidence with **ChromaDB**, and uses **Azure OpenAI** (`gpt-5-mini`, `text-embedding-3-small`, and Whisper) to generate **source-grounded** answers with citations, summaries, answer-not-found behaviour, and safety guardrails.

---

## 1. Project objectives

Healthcare teams need assistants that stay inside approved content instead of inventing medical or insurance claims. MediGuide is built to:

1. Answer guideline, eligibility, and patient-education questions using **only** the local approved corpus.
2. Generate plain-language summaries for staff and patient-service audiences.
3. Show **citations** (document title/path/snippet) for every grounded answer.
4. Clearly handle **answer-not-found** when retrieval evidence is insufficient.
5. Apply **safety guardrails** (no personal diagnosis, no prescribing, emergency redirect, disclaimer).
6. Provide specialty workspaces: Voice, Prescription Analyzer, Appointment Prep, Symptom Educator, and Knowledge Explorer.
7. Demonstrate cloud GenAI on **Azure OpenAI**, with logging, feedback, and Responsible AI documentation.

---

## 2. Architecture overview

```
┌─────────────────────────────────────┐
│  Streamlit UI  (port 8501)          │
│  Home + 6 feature workspaces        │
└─────────────────┬───────────────────┘
                  │ HTTP
                  ▼
┌─────────────────────────────────────┐
│  FastAPI backend  (port 8000)       │
│  /ask /voice-ask /analyze-...       │
│  Safety guardrails + telemetry      │
└───────┬─────────────┬───────────────┘
        │             │
        ▼             ▼
┌───────────────┐   ┌──────────────────────────────────────┐
│ ChromaDB      │   │ Azure OpenAI                         │
│ embeddings +  │   │ • gpt-5-mini (chat / vision)         │
│ chunk store   │   │ • text-embedding-3-small             │
│ over data/    │   │ • Whisper (speech-to-text)           │
└───────────────┘   └──────────────────────────────────────┘
```

**Request flow (end-to-end):**

1. User asks a question (typed, voice, upload, or specialty form) in Streamlit.  
2. FastAPI applies **safety guardrails** on the input.  
3. If allowed, **ChromaDB** retrieves top relevant chunks from approved docs.  
4. **Azure OpenAI** generates a grounded answer (or answer-not-found).  
5. Response returns with **citations**, optional **summary**, **disclaimer**, latency, and prompt version.  
6. Query/feedback events are logged for LLMOps review.

More detail: [`docs/CLOUD_ARCHITECTURE.md`](docs/CLOUD_ARCHITECTURE.md)

---

## 3. Azure services used

| Azure resource / deployment | Purpose in MediGuide |
|---|---|
| Azure OpenAI — **gpt-5-mini** | Grounded Q&A, summarisation, appointment questions, symptom education, prescription vision/education |
| Azure OpenAI — **text-embedding-3-small** (1536 dims) | Embeddings for Chroma indexing and retrieval |
| Azure OpenAI — **Whisper** | Speech-to-text for Voice Assistant (`/voice-ask`) |
| Chat/embeddings endpoint | `*.openai.azure.com` resource used by `AZURE_OPENAI_ENDPOINT` |
| Whisper endpoint | Separate Whisper resource used by `AZURE_OPENAI_WHISPER_*` |

**Secrets note:** Azure API keys and endpoints for this Capstone are provisioned and managed by **Aparna** (personal Azure subscription access for the project). Keys are stored only in local `.env` / hosting environment variables and are **never committed** to GitHub. Teammates use `.env.example` as the template.

---

## 4. Feature walkthrough (all application functionalities)

| Workspace | What it does |
|---|---|
| **Home** | Product overview, live `/health` metrics, how-it-works pipeline, light/dark theme, clickable gateway to all tools |
| **MediGuide Assistant** | Core RAG Q&A for guideline / eligibility / education questions; 3 audience modes; optional summary; citations; feedback; latency |
| **Prescription Analyzer** | Upload prescription image/PDF → Azure vision/text extract (no dosages) → RAG patient education + sources |
| **Voice Assistant** | Record audio → Azure Whisper transcript → same guardrail + RAG pipeline → answer, sources, download |
| **Appointment Prep** | Enter a condition → 8 grounded questions to ask a clinician (prep only, not diagnosis) |
| **Symptom Educator** | Educational symptom overview only; never diagnoses; flags emergency patterns; cites approved education docs |
| **Knowledge Explorer** | Browse all 51 approved synthetic documents by category with snippets/full text |

Shared behaviours across tools: safety disclaimer, grounding checks, answer-not-found when evidence is weak, and source cards.

---

## 5. Modules and how they work

### Backend (`backend/app/`)

| Module | Responsibility |
|---|---|
| `config.py` | Loads Azure + app settings from environment / `.env` via Pydantic Settings |
| `main.py` | FastAPI entrypoint: lifespan startup, all HTTP routes, CORS, health, feedback |
| `rag/knowledge.py` | ChromaDB persistence, Azure embeddings, chunking, retrieve/list/reindex |
| `services/azure_openai.py` | Chat completions, summarisation helpers, Whisper transcription |
| `services/prescription.py` | Image/PDF extraction + education generation |
| `services/telemetry.py` | JSONL query/feedback logs (latency, sources, grounded, answer-not-found) |
| `guardrails/safety.py` | Input risk checks, grounding enforcement, disclaimer |
| `models/schemas.py` | Request/response Pydantic models |

### Frontend (`frontend/`)

| Module | Responsibility |
|---|---|
| `app.py` | Streamlit navigation router (Home + 6 tools) |
| `pages/Home.py` | Landing / gateway UI |
| `pages/main_assistant.py` | Core assistant UI |
| `pages/Speech_to_Text.py` | Voice Assistant UI |
| `pages/Prescription_Analyzer.py` | Prescription upload UI |
| `pages/Appointment_Prep.py` | Appointment Prep UI |
| `pages/Symptom_Educator.py` | Symptom Educator UI |
| `pages/Knowledge_Explorer.py` | Document browser UI |

### Data & docs

| Path | Responsibility |
|---|---|
| `data/clinical_guidelines/` | 17 synthetic guideline docs |
| `data/insurance_policies/` | 17 synthetic insurance/policy docs |
| `data/patient_education/` | 17 synthetic education docs |
| `docs/` | Responsible AI checklist, evaluation questions, human review checklist, cloud architecture |
| `Dockerfile` / `docker-compose.yml` / `render.yaml` | Containerisation and cloud deploy artifacts |
| `scripts/start.sh` | Starts FastAPI + Streamlit together |
| `scripts/test_azure.sh` | Azure connectivity / smoke tests |

### Main API endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Status, doc counts, model, prompt version |
| `POST` | `/ask` | RAG Q&A (+ optional summarize) |
| `POST` | `/voice-ask` | Whisper + RAG |
| `POST` | `/analyze-prescription` | Vision/PDF + education |
| `POST` | `/appointment-prep` | Doctor questions |
| `POST` | `/symptom-educator` | Safe educational overview |
| `GET` | `/documents` | List indexed documents |
| `POST` | `/reindex` | Force re-index |
| `POST` | `/feedback` | User feedback capture |

---

## 6. Implementation details (Azure + RAG)

1. **Configuration:** `AZURE_OPENAI_*` and Whisper variables drive both local and hosted runs (`config.py`, `.env.example`).
2. **Indexing:** On startup, markdown under `data/` is chunked and embedded with `text-embedding-3-small` into Chroma (`healthcare_knowledge_azure` collection).
3. **Retrieval:** User query is embedded and matched to top-k chunks; weak scores trigger careful grounding / answer-not-found behaviour.
4. **Generation:** `gpt-5-mini` receives only retrieved SOURCE CONTEXT plus mode instructions (clinical staff / patient education / insurance).
5. **Voice:** Audio is transcribed with Azure Whisper (`language=en`), then processed through the same guardrail + RAG path as typed `/ask`.
6. **Vision:** Prescription images use Azure chat/vision capabilities; education still comes from approved RAG context (no dosage prescribing).
7. **LLMOps:** `PROMPT_VERSION`, `response_time_ms`, query JSONL logs, feedback endpoint, and Responsible AI docs under `docs/`.

---

## 7. End-to-end application workflow

```text
User opens Live Demo / localhost
        │
        ├─ Home → chooses a tool
        │
        ├─ Typed question (Assistant)
        │     → POST /ask → guardrails → retrieve → Azure chat → citations
        │
        ├─ Voice question
        │     → POST /voice-ask → Whisper → guardrails → retrieve → Azure chat
        │
        ├─ Prescription upload
        │     → POST /analyze-prescription → extract → RAG education
        │
        ├─ Appointment / Symptom forms
        │     → specialty endpoints → grounded outputs
        │
        └─ Knowledge Explorer
              → GET /documents → browse approved corpus
```

**Demo tip:** Open [https://tinyurl.com/mediguide-azure](https://tinyurl.com/mediguide-azure), wait for the service to wake if needed, then walk Home → Assistant → one specialty tool → Knowledge Explorer.

---

## 8. Key challenges and how they were addressed

| Challenge | How we addressed it |
|---|---|
| Migrating from a prior Gemini prototype to **Azure OpenAI** for Capstone cloud requirements | Replaced LLM client with `azure_openai.py`, updated embeddings/collection, env vars, and docs |
| **gpt-5-mini** returning empty answers | Raised `max_completion_tokens` and used `reasoning_effort="minimal"` with SDK/API fallbacks |
| Whisper on a **separate Azure resource/region** | Dual-client configuration (`AZURE_OPENAI_WHISPER_ENDPOINT` / key / deployment) |
| Keeping healthcare answers **grounded** | RAG-only prompts, citation requirement, answer-not-found + disclaimer, guardrails |
| **Secrets** in a team GitHub repo | `.env` gitignored; `.env.example` template only; Aparna manages live Azure keys |
| Streamlit multipage + hosting cold starts | Shared navigation router, health/indexing status handling, Docker/`render.yaml` packaging |
| Equal team delivery across many modules | Clear feature ownership (below) with shared core Assistant narrative |

---

## 9. Team member contributions

All five members co-own the overall Capstone delivery. Each person also led specific modules/features end-to-end.

### Aparna
- **Primary features:** Homepage (`frontend/pages/Home.py`), Voice Assistant (`frontend/pages/Speech_to_Text.py`), Azure API configuration.
- **Backend ownership:** `backend/app/config.py`, `backend/app/main.py`, `backend/app/services/azure_openai.py`, `backend/app/services/telemetry.py`.
- **Ops scripts:** `scripts/start.sh`, `scripts/test_azure.sh`, `.env.example`.
- **Azure responsibility:** Provisioned/managed Azure OpenAI + Whisper access for the project; **API keys are personally managed by Aparna** and supplied via secure local/hosting env vars (never committed).
- **Role in delivery:** Ensured Azure integration, API wiring (`/voice-ask` and shared FastAPI entry), logging/LLMOps hooks, product Home gateway, and end-to-end voice workflow.

### Saswata
- **Primary features:** Core Healthcare RAG / MediGuide Assistant experience and **Appointment Prep**.
- **Key modules:** `backend/app/rag/knowledge.py`, `frontend/pages/main_assistant.py`, `frontend/pages/Appointment_Prep.py`.
- **Role in delivery:** Retrieval design, audience modes, grounded Q&A UX, summarisation/source presentation on the main assistant, and appointment-question generation flow.

### Nandavardhan
- **Primary features:** **Safety Guardrails** and **Prescription Analyzer**.
- **Key modules:** `backend/app/guardrails/safety.py`, `backend/app/services/prescription.py`, `frontend/pages/Prescription_Analyzer.py`.
- **Role in delivery:** Risk blocking/disclaimer/grounding enforcement, image/PDF extraction path, and safe patient-education generation without dosage prescribing.

### Shivang
- **Primary features:** **Symptom Educator** and Capstone documentation / schemas.
- **Key modules:** `frontend/pages/Symptom_Educator.py`, `backend/app/models/schemas.py`, `README.md`, `docs/*` (Responsible AI, evaluation questions, human review, cloud architecture).
- **Role in delivery:** Educational symptom workflow (never diagnose), API contract models, and documentation that explains architecture, evaluation, and responsible use.

### Medha
- **Primary features:** **Knowledge Explorer**, approved document corpus, packaging/deploy shell.
- **Key modules:** `frontend/pages/Knowledge_Explorer.py`, entire `data/` tree (51 synthetic docs), `frontend/app.py`, Docker/`docker-compose`/`render.yaml`, requirements scaffolding.
- **Role in delivery:** Transparent corpus browsing, category/metadata presentation, reproducible container setup, and deploy artifacts for the hosted demo.

---

## 10. Capstone deliverables map

| Deliverable | Location |
|---|---|
| Working Healthcare RAG demo | Streamlit + FastAPI · Live: [tinyurl.com/mediguide-azure](https://tinyurl.com/mediguide-azure) |
| FastAPI Q&A + summarize | `POST /ask` (`summarize: true`) |
| Streamlit UI | `frontend/` (Home + 6 tools) |
| Vector DB (FAISS/Chroma option) | **ChromaDB** — `backend/app/rag/knowledge.py` |
| Dockerfile + structured repository | `Dockerfile`, `docker-compose.yml`, this repo layout |
| Logs: query, source, latency | `logs/queries.jsonl` + `response_time_ms` |
| Azure OpenAI design | Deployments + `docs/CLOUD_ARCHITECTURE.md` |
| Responsible AI checklist | `docs/RESPONSIBLE_AI_CHECKLIST.md` |
| Sample / evaluation questions | `docs/EVALUATION_QUESTIONS.md` |
| Human review checklist | `docs/HUMAN_REVIEW_CHECKLIST.md` |
| Feedback capture | `POST /feedback` + thumbs on main UI |
| Prompt version tracking | `PROMPT_VERSION` / `/health` |

---

## 11. Local setup

### Prerequisites
- Python 3.10+
- Azure OpenAI deployments: `gpt-5-mini`, `text-embedding-3-small`, `whisper`
- Use OpenAI-style endpoints from each resource’s **Keys and Endpoint** page (`*.openai.azure.com`)

### Steps

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt -r frontend/requirements.txt

cp .env.example .env
# Fill AZURE_OPENAI_* and Whisper keys (never commit real keys)

bash scripts/start.sh
```

Open **http://localhost:8501**. First start indexes Chroma with Azure embeddings (one-time cost).

API docs: **http://localhost:8000/docs**

---

## 12. Docker

```bash
cp .env.example .env   # fill Azure keys
docker-compose up --build
```

The image runs FastAPI and Streamlit together. See `Dockerfile` and `render.yaml` for container environment defaults.

---

## 13. Deployment steps (hosted demo)

1. Push this repository to GitHub (without `.env`).
2. Create a Docker web service / Blueprint using `Dockerfile` + `render.yaml`.
3. Set environment secrets (managed by Aparna for Capstone Azure access):
   - `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`
   - `AZURE_OPENAI_WHISPER_ENDPOINT`, `AZURE_OPENAI_WHISPER_API_KEY`
   - Keep non-secret deployment names as in `.env.example` / `render.yaml`
4. Keep `FRONTEND_API_URL=http://127.0.0.1:8000` when API + UI share one container.
5. Deploy, wait for first Chroma index, then share the public URL.

**Current hosted link:** [https://tinyurl.com/mediguide-azure](https://tinyurl.com/mediguide-azure)

---

## 14. Environment variables

| Variable | Required | Description |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | Yes | Chat/embeddings resource endpoint |
| `AZURE_OPENAI_API_KEY` | Yes | Key for that resource |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | Yes | e.g. `gpt-5-mini` |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Yes | e.g. `text-embedding-3-small` |
| `AZURE_OPENAI_WHISPER_ENDPOINT` | Yes* | Whisper resource endpoint |
| `AZURE_OPENAI_WHISPER_API_KEY` | Yes* | Whisper resource key |
| `AZURE_OPENAI_WHISPER_DEPLOYMENT` | Yes | e.g. `whisper` |
| `PROMPT_VERSION` | No | Prompt tracking label |
| `FRONTEND_API_URL` | No | Backend URL for Streamlit |

\*Required for Voice Assistant (separate Whisper resource in this project).

---

## 15. Safety guardrails

1. Hard blocks — diagnosis / prescribe / self-harm patterns  
2. Emergency redirect  
3. PII redaction checks  
4. Grounding / answer-not-found when sources are insufficient  
5. Disclaimer on responses  

---

## 16. Project structure

```
├── backend/app/
│   ├── main.py
│   ├── config.py
│   ├── guardrails/safety.py
│   ├── rag/knowledge.py          # Chroma + Azure embeddings
│   └── services/
│       ├── azure_openai.py       # Chat + Whisper
│       ├── prescription.py       # Vision / education
│       └── telemetry.py          # Query + feedback logs
├── frontend/                     # Streamlit UI
├── data/                         # 51 synthetic docs
├── docs/                         # RAI, eval, review, architecture
├── scripts/                      # start + Azure smoke tests
├── Dockerfile
├── docker-compose.yml
└── render.yaml
```

---

## 17. Knowledge base

51 synthetic Markdown documents:

- `data/clinical_guidelines/` (17)
- `data/insurance_policies/` (17)
- `data/patient_education/` (17)

---

## 18. Additional documentation

- [`docs/RESPONSIBLE_AI_CHECKLIST.md`](docs/RESPONSIBLE_AI_CHECKLIST.md)
- [`docs/EVALUATION_QUESTIONS.md`](docs/EVALUATION_QUESTIONS.md)
- [`docs/HUMAN_REVIEW_CHECKLIST.md`](docs/HUMAN_REVIEW_CHECKLIST.md)
- [`docs/CLOUD_ARCHITECTURE.md`](docs/CLOUD_ARCHITECTURE.md)
