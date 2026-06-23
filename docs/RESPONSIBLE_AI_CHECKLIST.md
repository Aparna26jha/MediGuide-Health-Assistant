# Responsible AI Checklist — MediGuide

Domain: Healthcare · Clinical Knowledge and Patient Education Assistant  
Prompt version tracked in API: `PROMPT_VERSION` (see `.env` / `/health`)

## Data & privacy
- [x] Uses **synthetic / sample** clinical, insurance, and patient-education documents only
- [x] No real PHI/PII datasets in the knowledge base
- [x] Demo disclaimer states content is educational / not clinical advice
- [x] Uploaded prescriptions are processed in-session for demo; do not store real patient charts in production without a BAA and retention policy

## Grounding & citations
- [x] Answers are generated only from retrieved approved chunks (RAG)
- [x] Inline citations `[Source N]` mapped to document title + path
- [x] **Answer-not-found** path when retrieval evidence is insufficient
- [x] UI shows source cards with category and relevance score

## Safety guardrails
- [x] Emergency / self-harm / diagnosis / prescribe hard blocks
- [x] PII redaction checks on inbound questions
- [x] Risk level returned with every assistant response
- [x] Safety disclaimer appended on grounded answers

## Unsupported / high-risk handling
- [x] Clear refusal when guardrails block a request
- [x] No dosage recommendations from prescription analyzer
- [x] Symptom educator never claims a personal diagnosis
- [x] Thumbs-down feedback flags answers for human review

## Cloud & deployment controls
- [x] Model endpoint: **Azure OpenAI** (`gpt-5-mini`, embeddings, Whisper)
- [x] Keys stored in environment variables / Render secrets (not in git)
- [x] Dockerized app for reproducible demos
- [x] Cost awareness: prefer mini/small models; monitor Azure Cost analysis

## Human oversight
- [x] Human review checklist for high-risk answers (see `docs/HUMAN_REVIEW_CHECKLIST.md`)
- [x] Evaluation question set for guideline accuracy (see `docs/EVALUATION_QUESTIONS.md`)
- [x] Query + latency + source logging under `logs/queries.jsonl`
