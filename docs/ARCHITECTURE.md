# Architecture and integration contracts

## Runtime topology

```mermaid
flowchart LR
    U[Sales user] --> UI[Streamlit 4-page UI]
    UI -->|HTTP JSON / multipart| API[FastAPI app]
    API --> L[Leads service]
    API --> I[Intelligence service]
    API --> O[Outreach service]
    API --> S[Scoring service]
    L --> DB[(SQLite / PostgreSQL)]
    I --> DB
    O --> DB
    S --> DB
    S --> ML[Trusted local demo model]
    O -. optional configured provider .-> LLM[Chat completions API]
```

FastAPI routers validate requests and delegate business logic to services. Models persist data and schemas validate public contracts. Streamlit accesses no database: `frontend/components/api.py` mediates all HTTP. SQLAlchemy engine uses SQLite FK enforcement when local, or a configured PostgreSQL DSN when hosted. Alembic migration `0001` creates exactly four active tables.

## Module workflows

### Module 1

```mermaid
flowchart LR
    A[Lead form / CSV] --> B[Pydantic normalize and validate]
    B --> C{Duplicate?}
    C -->|No| D[Insert lead]
    C -->|Yes| E[Reject / skip / update]
    B -->|Invalid row| F[Issue with row number]
    D --> G[SQLAlchemy DB]
    E --> G
```

All endpoints use standardized 404/409/422 responses where appropriate. CSV row failures are reported without rolling back valid rows; per-row commit means imported records may remain if a later row is invalid.

### Module 2 · intelligence workflow

```mermaid
flowchart TD
    A[Selected stored lead] --> B[Prepare recorded fields]
    B --> C[General industry-context templates]
    C --> D[Evidence-bounded observations and information gaps]
    D --> E[Transparent qualification rubric]
    E --> F[Structured company insight JSON + DB record]
```

This is deliberately a lightweight **deterministic service pipeline**, not a falsely branded LangGraph agent. The boundaries can later become LangGraph graph nodes when actual multi-step tools are warranted. No external search is performed; generic industry context is *not* asserted as a fact about the prospect.

### Module 3 · outreach workflow
Selected lead → fetch optional latest strategy → tone + goal + length → attempt configured live LLM only with valid key → otherwise deterministic local template → persist `DRAFT` + provider + `is_mock` → user reviews/copies. There is **no send API**, SMTP transport or scheduled delivery.

### Module 4 · predictive flow

```mermaid
flowchart LR
    A[Synthetic reproducible CSV] --> B[Preprocessing / feature engineering]
    B --> C[Stratified train / held-out test]
    C --> D[Logistic regression pipeline]
    D --> E[Calculated test metrics]
    D --> F[Trusted local joblib artifact]
    G[Selected lead] --> H[0-100 rule-based lead priority]
    G --> I[Inference from model artifact]
    F --> I
    H --> J[Explainable recommendations]
    I --> J
    J --> K[API response + outreach strategy]
```

**Separation:** the lead priority is a hand-authored rule-based number; the model's estimated conversion probability is independent. No claim is made that the two are calibrated or suitable for real sales decisions. If the artifact is absent, mode is `heuristic_not_ml`. `Converted` leads return `observed_converted`, explicitly not a forecast.

## Layer responsibilities

| Layer | Project location | Responsibility |
|---|---|---|
| HTTP gateway | `app/main.py`, `app/routers/` | Route mounting, request/response status, validation dependencies |
| Domain logic | `app/services/` | CRUD, duplicate policies, insight generation, outreach drafting, scoring and recommendations |
| Prediction | `app/ml/` | preprocessing contract, deterministic train/evaluate/predict |
| Persistence | `app/database.py`, `app/models/`, `migrations/` | SQLAlchemy mapping, engine, migrations |
| Presentation | `frontend/Home.py`, `frontend/pages/`, `frontend/components/` | Theme, navigation, forms, tables, calls |
| Quality/docs | `tests/`, `docs/` | Isolated API/integration verification, requirements and ownership |

## Future extension, not functionality
Modules 5 and 6 may add **new** migrations, APIs, services and pages in later milestones. Neither feature is implemented or advertised in navigation. Any wider eight-table plan requires official agreement on the remaining entities; the current source specification named only four current tables, so no fictional business tables were added. Versioned migrations make future schema evolution possible.

## Security and deployment boundaries
Development CORS origins are restricted to local Streamlit hosts; CORS is **not access control**. The API has no user authentication/RBAC and must not be publicly exposed until those controls, HTTPS, secret storage, logging/redaction, rate limiting, backups and authorization reviews are added. Local model artifacts must be trusted; do not deserialize arbitrary uploaded joblib files. CSV uploads are limited in bytes. Credentials are never shipped.
