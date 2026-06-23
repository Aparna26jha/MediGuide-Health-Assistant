# Cloud architecture, cost & latency monitoring

## Architecture (demo)

```text
┌─────────────────┐     HTTP      ┌──────────────────────┐
│  Streamlit UI   │ ────────────► │  FastAPI (MediGuide) │
│  (staff / edu)  │               │  /ask /summarize via │
└─────────────────┘               │  /ask?summarize=true │
                                  └──────────┬───────────┘
                                             │
                ┌────────────────────────────┼────────────────────────────┐
                ▼                            ▼                            ▼
      ┌──────────────────┐       ┌──────────────────┐        ┌────────────────────┐
      │ Safety guardrails│       │ ChromaDB vectors │        │ Azure OpenAI       │
      │ + query logging  │       │ (synthetic docs) │        │ gpt-5-mini (chat/  │
      └──────────────────┘       │ text-embedding-  │        │ vision)            │
                                 │ 3-small          │        │ Whisper (STT)      │
                                 └──────────────────┘        └────────────────────┘
```

## Data privacy (synthetic-only demo)
- Knowledge corpus is institutional **sample** markdown under `data/`
- No production EHR/claims feeds
- API keys in env vars; logs store question text for demo QA — do not paste real PHI

## Cost monitoring strategy
- Prefer `gpt-5-mini` + `text-embedding-3-small` + Whisper (pay-as-you-go)
- Azure Portal → Cost analysis on subscription `subscription12`
- Budget alerts at ₹500 / ₹1500
- Avoid full GPT-5 / PTU for student demos

## Latency monitoring strategy
- Every assistant response includes `response_time_ms`
- Server logs: `logs/queries.jsonl` with endpoint, sources, grounded, answer_not_found, latency
- UI shows latency badge on main assistant answers
- Health endpoint reports model + prompt version for demo transparency
