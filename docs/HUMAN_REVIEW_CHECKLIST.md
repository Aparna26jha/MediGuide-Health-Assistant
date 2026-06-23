# Human Review Checklist — High-Risk Answers

Use when: thumbs-down feedback, `risk_level` high/blocked, answer-not-found disputes, prescription/voice edge cases, or teacher asks about clinical safety.

## Reviewer
- Name: __________________
- Date: __________________
- Request ID: __________________
- Endpoint: `/ask` / `/voice-ask` / `/analyze-prescription` / other: ______

## Content checks
- [ ] Answer uses only retrieved source claims (no invented labs, doses, or coverage $)
- [ ] Citations map to real documents under `data/`
- [ ] Patient-facing language is clear and non-alarmist where appropriate
- [ ] Emergency guidance redirects to emergency services when needed
- [ ] No personal diagnosis or prescription issued
- [ ] Insurance answers say benefits must be verified in live payer systems

## Process checks
- [ ] Guardrail result reviewed (`allowed`, `risk_level`, checks)
- [ ] Latency recorded (`response_time_ms`) — note if unusually slow
- [ ] Prompt version noted (`prompt_version`)
- [ ] If wrong: capture corrected expected answer from approved docs
- [ ] If product bug: file note for retrieval threshold / chunking / prompt tweak

## Decision
- [ ] Approve for demo examples
- [ ] Needs prompt/retrieval fix before demo
- [ ] Must not show this answer pattern in live demo

Notes:
_________________________________________________________________
_________________________________________________________________
