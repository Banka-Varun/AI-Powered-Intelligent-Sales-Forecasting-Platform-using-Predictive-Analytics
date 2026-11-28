# Actual verification results — 2026-10-28 (UTC)

## Milestone 1 and 2 combined QA

Executed from project root using `python -m pytest -q --disable-warnings`.

```text
...................................................                      [100%]
53 passed in 4.72s
```

This is an **executed test result**, not a claimed target. Test runner used Python 3.13.5 and an isolated SQLite database for each API test fixture. Code tests require FastAPI, Pydantic, SQLAlchemy, Alembic, pytest, scikit-learn, etc. locally available. A separate Alembic migration test invokes the CLI in a fresh temporary database.

### Modules 1–2 · milestone acceptance subset

| Tested area | Evidence / relevant cases | Result |
|---|---|---|
| Lead create/get/patch/delete | Create, retrieve, update, delete, 404 | Passed |
| Search/filters/pagination | Case-insensitive search, status/industry, bounded pages | Passed |
| Validation & duplicates | Blank company, invalid email/status/range, duplicate email and company/contact, update conflicts | Passed |
| CSV resilience & policies | Per-row rejected validation, no all-or-nothing failure, reject/skip/update, header, extension, numbers, normalization | Passed |
| Company intelligence | Evidence-only summary, missing-field detection, qualification, stored result | Passed |
| Database integrity | FK cascade and fresh Alembic revision 0001 | Passed |

### Modules 3–4 · milestone acceptance subset

| Tested area | Evidence / relevant cases | Result |
|---|---|---|
| Draft generation | Subject and body, goal/tone/length, no unsupported guarantees | Passed |
| Fallback/mock mode | `is_mock=true`, provider `local-template` when LLM path unavailable | Passed |
| Draft storage | Multiple drafts persisted and returned with `DRAFT` only | Passed |
| Explainable priority | Sum of returned weights equals 0–100 score; intelligence adds correct five points | Passed |
| ML prediction output | Probability always within 0–1; different lead characteristics alter estimate; model status endpoint | Passed |
| Next best action | Missing communication and contacted-stage recommendations | Passed |
| API documentation | OpenAPI route coverage and Swagger HTML endpoint | Passed |

### Predictive model training and held-out evaluation

`python -m data.generate_demo_data` and `python -m app.ml.train` both executed successfully using 600 synthetic examples. Model metrics are calculated by scikit-learn and stored in `artifacts/model_metrics.json`:

```text
training:         450 rows
held-out test:    150 rows
accuracy:         0.6467
precision:        0.4722
recall:           0.3333
F1:               0.3908
ROC-AUC:          0.6813
```

**85% benchmark:** NOT MET. These are test metrics on synthetic data, not real-world sales-conversion validity. No metric was fabricated or tuned to reach a threshold.

### Verified startup / environment status

- FastAPI startup, `/health`, `/docs`, `/openapi.json`, and HTTP lead creation: **verified against an actual running Uvicorn process**; 200 responses for health/Swagger/OpenAPI and 201 for lead creation.
- Alembic `upgrade head` in a clean temporary database: **verified by subprocess integration test**; `alembic check` also reported no pending schema operations.
- SQLite four-table schema: **verified by inspection**.
- Streamlit Python page source: **compile-time syntax verification only**; full runtime/visual check **not executed in this build environment** because Streamlit was not installed and package download failed due DNS/network restrictions. The Windows setup installs the dependency on the user's machine with internet access.
- Live LLM provider request: **not executed**; user must supply its own configured API key to test that path. Mock fallback is verified.
- Docker Compose / live PostgreSQL service: **not executed** in this environment. SQLAlchemy mapping and configuration are designed to support PostgreSQL; must be integration-tested on a running database before deployment.
- Real customer conversion accuracy: **not evaluated**. No real labeled data supplied.

### Re-run

```bat
python -m alembic upgrade head
python -m data.generate_demo_data
python -m app.ml.train
python -m pytest -q
```

For a full demo, start `run_backend.bat`, then `run_frontend.bat`, import `data/sample_leads.csv` and manually inspect all four pages in a browser. The Streamlit appearance was designed in source but could not be visually validated in this environment.
