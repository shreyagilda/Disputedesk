# Dispute Desk — AI-assisted card dispute triage

Dispute Desk is a Python/FastAPI service that triages synthetic card disputes using deterministic policy rules and an optional LLM judgement step. The model is advisory: it cannot issue a refund. High-risk, low-confidence, or injection-flagged cases are routed to human approval.

> **Portfolio / learning project.** It uses synthetic data and is not suitable for real banking decisions or production financial processing without independent security, legal, model-risk, and operational reviews.

## Architecture

```text
Customer dispute
      |
      v
Input validation -> PII masking + instruction-like text screening
      |
      v
Deterministic policy rules ------ matched ------> Policy decision
      | no match                                      |
      v                                               |
Optional LLM assessor (Claude)                        |
      |                                               |
      +-------------------+---------------------------+
                          v
             Risk / confidence approval gate
                 |                  |
             high risk           low risk
                 |                  |
                 v                  v
          Human approval      Automatic outcome
                 |                  |
                 +--------+---------+
                          v
               SQLite + audit events
```

## Engineering capabilities

- **Hybrid decision pipeline:** deterministic rules handle clear cases; an optional LLM is used for ambiguous cases.
- **Human-in-the-loop controls:** escalations, prompt-injection flags, low confidence, and refunds above the configured limit require review.
- **Privacy-conscious persistence:** the customer message is screened before it is persisted; the stored case contains the masked message, not the raw message.
- **Idempotent resolution:** an idempotency key is transactionally bound to a case and action. Reusing it for a different case/action returns HTTP 409.
- **Audit trail:** case creation and human resolution events are stored and exposed through the case detail and audit endpoints.
- **Model fallback visibility:** when the Anthropic request fails or no key is configured, the keyword fallback is used and the reason is included in the decision trace. Credentials and request payloads are not written to the trace.
- **Input validation:** bounded amounts, message lengths, and numeric case fields are validated at the API boundary.
- **Automated quality checks:** pytest and a deterministic synthetic evaluation run in GitHub Actions.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000 and choose **Add 30 sample disputes**.

| Environment variable | Default | Purpose |
|---|---:|---|
| `REFUND_LIMIT` | `5000` | Refunds above this amount require human approval |
| `MIN_CONFIDENCE` | `0.7` | Lower-confidence model outcomes require review |
| `ANTHROPIC_API_KEY` | unset | Enables the optional Anthropic API assessor |
| `DISPUTE_MODEL` | `claude-sonnet-4-5` | Anthropic model identifier |
| `DB_PATH` | `disputes.db` | SQLite database path |

Without an API key, the service uses a deterministic keyword assessor so it can run offline. This fallback is for demonstration only and is not an LLM.

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Basic service health check |
| POST | `/api/seed?n=30` | Add synthetic sample cases |
| POST | `/api/cases` | Submit a dispute |
| GET | `/api/cases?status=` | List disputes, optionally filtered by status |
| GET | `/api/cases/{case_id}` | Case, decision, trace, and audit history |
| GET | `/api/cases/{case_id}/audit` | Audit events for a case |
| POST | `/api/cases/{case_id}/resolve` | Human resolution; requires `Idempotency-Key` header |
| GET | `/api/stats` | Queue and resolution statistics |

Example resolution:

```bash
curl -X POST http://localhost:8000/api/cases/DSP-00001/resolve  \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: review-DSP-00001-v1' \
  -d '{"action":"refund"}'
```

## Evaluation

Run the reproducible synthetic evaluation:

```bash
python -m evals.run_eval --n 500 --seed 7
```

The repository's baseline run reports:

| Metric | Rules-only baseline | Full pipeline with offline keyword fallback |
|---|---:|---:|
| Outcome accuracy | 75.6% | 93.4% |
| Resolved without human | 43.8% | 60.2% |
| Held for review | 56.2% | 39.8% |
| Wrong automatic refunds | 0.0% | 1.0% |

The evaluation also checks that 100 synthetic instruction-injection attempts are held for review. These figures are specific to the synthetic generator and offline keyword fallback. They are **not** Claude benchmark results, real-world accuracy, or evidence of production readiness.

CI runs tests and fails if the wrong-automatic-refund rate exceeds 2%:

```bash
pytest -q
python -m evals.run_eval --max-unsafe-refund 0.02
```

## Known limitations / next iteration

- The current assessor is a single optional LLM call, not a multi-agent or LangGraph workflow.
- No RAG, embeddings, vector database, model fine-tuning, AWS deployment, or production monitoring is included. These are intentionally reserved for a separate portfolio project.
- The PII screen is pattern-based and is not a complete data-loss-prevention system.
- SQLite is suitable for a local demo, not a multi-instance production service.
- Authentication, role-based access control, encryption at rest, secrets management, rate limiting, and formal threat modelling remain necessary before any real deployment.
- The generated data and policy rules are illustrative, not a representation of any bank's actual dispute policy.
