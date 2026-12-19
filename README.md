# Dispute Desk
### AI-assisted card dispute triage with human-in-the-loop controls

Dispute Desk is a Python and FastAPI portfolio project that demonstrates how an intelligent workflow can triage synthetic card disputes, apply refund policies, assess ambiguous cases, and route risky decisions to human review.

It combines **deterministic policy rules** with an **optional Anthropic-powered assessment step**. The model is advisory only: it does not independently authorize or issue refunds. Risk, confidence, refund thresholds, and instruction-injection signals are evaluated before an outcome can be automated.

> **Scope and safety:** This is a learning and portfolio project built around synthetic data and illustrative policies. It is not a banking product and must not be used to make real financial decisions. Production use would require independent security, legal, model-risk, privacy, and operational reviews.

---

## At a glance

- **Hybrid decisioning:** policy rules for clear cases, optional LLM assessment for ambiguous cases.
- **Human oversight:** configurable approval gates for high-risk, low-confidence, high-value, or injection-flagged cases.
- **Safer data handling:** pattern-based screening and masking before case details are persisted.
- **Traceability:** decision traces and audit events for case activity and human resolutions.
- **Reliable resolution:** idempotency protection for human resolution requests.
- **Testable workflow:** pytest suite and reproducible synthetic evaluation.

## How it works

```mermaid
flowchart TD
    A[Customer dispute] --> B[Input validation]
    B --> C[PII masking and instruction screening]
    C --> D{Deterministic policy match?}
    D -->|Yes| E[Policy decision]
    D -->|No| F[Optional LLM assessor]
    E --> G[Risk and confidence gate]
    F --> G
    G -->|High risk, low confidence, or flagged| H[Human review]
    G -->|Eligible for automation| I[Automatic outcome]
    H --> J[SQLite case record and audit events]
    I --> J
```

### Decision workflow

1. A dispute enters through the API and is validated.
2. The message is screened and masked before it is stored.
3. Deterministic rules handle cases that match configured policy conditions.
4. If rules cannot confidently resolve a case, the optional LLM assessor can provide an advisory assessment.
5. The approval gate evaluates risk and confidence. Cases that meet review conditions are held for a human decision.
6. Decisions and relevant audit events are persisted in SQLite.

## Evaluation results

The included synthetic evaluation compares a rules-only baseline with the full decision pipeline using the **offline keyword fallback**.

| Metric | Rules-only baseline | Full pipeline |
|---|---:|---:|
| Outcome accuracy | 75.6% | **93.4%** |
| Resolved without human review | 43.8% | **60.2%** |
| Held for review | 56.2% | **39.8%** |
| Wrong automatic refunds | 0.0% | 1.0% |

The evaluation also checks 100 synthetic instruction-injection attempts and expects them to be held for review.

**How to interpret these numbers:** They are results from the project's synthetic generator and offline keyword fallback. They are not results from Claude, a real-world benchmark, or evidence of production readiness. The non-zero unsafe automatic-refund rate is intentionally visible rather than hidden.

Reproduce the evaluation:

```bash
python -m evals.run_eval --n 500 --seed 7
```

## Tech stack

| Area | Technology |
|---|---|
| Language | Python |
| API framework | FastAPI |
| Data persistence | SQLite |
| Optional model integration | Anthropic API |
| Testing | pytest |
| CI | GitHub Actions |

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/shreyagilda/Disputedesk.git
cd Disputedesk
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, activate it with:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Start the API

```bash
uvicorn app.main:app --reload
```

Open the interactive API documentation at:

- Application: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

The application interface includes an option to add 30 synthetic sample disputes.

### Optional configuration

The application can run without an Anthropic API key using its deterministic keyword fallback. To enable the optional Anthropic assessor, set the key in your local environment. **Never commit API keys or secrets to GitHub.**

| Environment variable | Default | Purpose |
|---|---|---|
| `REFUND_LIMIT` | `5000` | Refunds above this amount require human approval |
| `MIN_CONFIDENCE` | `0.7` | Lower-confidence assessments require review |
| `ANTHROPIC_API_KEY` | Unset | Enables the optional Anthropic API assessor |
| `DISPUTE_MODEL` | `claude-sonnet-4-5` | Anthropic model identifier |
| `DB_PATH` | `disputes.db` | SQLite database path |

Without a key, the keyword fallback is used. It is a deterministic demonstration fallback, **not an LLM**.

## API reference

Interactive request and response schemas are available at `/docs` when the server is running.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Basic service health check |
| POST | `/api/seed?n=30` | Create synthetic sample cases |
| POST | `/api/cases` | Submit a dispute |
| GET | `/api/cases?status=` | List cases, optionally filtered by status |
| GET | `/api/cases/{case_id}` | Retrieve a case, decision, trace, and audit history |
| GET | `/api/cases/{case_id}/audit` | Retrieve audit events for a case |
| POST | `/api/cases/{case_id}/resolve` | Submit a human resolution; requires an `Idempotency-Key` header |
| GET | `/api/stats` | Retrieve queue and resolution statistics |

### Example: record a human resolution

```bash
curl -X POST http://localhost:8000/api/cases/DSP-00001/resolve \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: review-DSP-00001-v1' \
  -d '{"action":"refund"}'
```

Use a unique idempotency key for each intended case/action resolution. Reusing a key for a different case or action is rejected with HTTP 409.

## Tests and continuous integration

Run the test suite:

```bash
pytest -q
```

Run the evaluation with the unsafe-refund threshold used by CI:

```bash
python -m evals.run_eval --max-unsafe-refund 0.02
```

GitHub Actions runs automated quality checks for the project.

## Repository structure

```text
Disputedesk/
├── .github/
│   └── workflows/       # GitHub Actions workflow
├── app/                 # FastAPI application and decision logic
├── evals/               # Synthetic evaluation runner and data
├── tests/               # Automated tests
├── .gitignore
├── Dockerfile
├── README.md
└── requirements.txt
```

## Current limitations

- The assessor is a single optional LLM call, not a multi-agent or LangGraph workflow.
- The offline keyword fallback is a deterministic demo component, not a language model.
- The PII screen is pattern-based and is not a complete data-loss-prevention system.
- SQLite is appropriate for a local demonstration, not a multi-instance production service.
- Authentication, role-based access control, encryption at rest, production secrets management, rate limiting, and formal threat modelling would be needed before real deployment.
- The synthetic data and policy rules are illustrative and do not represent any bank's actual dispute policy.
- RAG, embeddings, a vector database, model fine-tuning, cloud deployment, and production monitoring are outside the current project scope.

## Future improvements

- Expand evaluation coverage with more varied edge cases and adversarial inputs.
- Add richer reviewer workflows and decision explanations.
- Evaluate model-assisted decisions separately from the offline fallback.
- Add production-grade authentication, observability, and deployment controls.

---

**Built as an AI engineering portfolio project** to explore policy-driven automation, LLM-assisted decision support, evaluation, auditability, and human-in-the-loop system design.
