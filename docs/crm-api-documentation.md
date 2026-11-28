# Module 5 — CRM API Demonstration Guide

**Base URL:** `http://127.0.0.1:8000`
**Swagger:** `http://127.0.0.1:8000/docs`
**Demonstration lead:** `1` (verify the record exists locally)

## API quick reference

| Verb | Path | Example |
|---|---|---|
| GET | `/api/crm/mappings/{provider}` | `/api/crm/mappings/salesforce` |
| GET | `/api/crm/preview/{provider}/{lead_id}` | `/api/crm/preview/salesforce/1` |
| POST | `/api/crm/sync/{provider}/{lead_id}` | `/api/crm/sync/salesforce/1` |
| GET | `/api/crm/logs/{lead_id}` | `/api/crm/logs/1` |

## Running locally

From the project root, activate the intended virtual environment, apply migrations to the **same configured database**, then start the server:

```cmd
.venv\Scripts\activate
python -m alembic current
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`alembic current` should report revision `0002` if that migration has been applied. Do not reinitialize or delete databases to troubleshoot a demo.

## Safe demo: Salesforce

1. Use the existing Streamlit Lead Management page to display Lead ID 1.
2. Execute `GET /api/crm/mappings/salesforce`; point out `company_name → Company`, `contact_name → FirstName / LastName`, `email → Email`.
3. Execute `GET /api/crm/preview/salesforce/1`; identify the source lead and prepared Salesforce payload.
4. Execute `POST /api/crm/sync/salesforce/1` with:

```json
{"dry_run":true,"confirm_live":false}
```

5. Verify `HTTP 200`, `status = dry_run`, `remote_id = null` and a preview. The CRM admin key can be blank for this request.
6. Execute `GET /api/crm/logs/1`, supplying the configured **private** `X-CRM-Admin-Key`, and inspect the `dry_run` audit record. Avoid exposing the key on screen.

## Safe demo: HubSpot

Repeat the mapping, preview and dry-run steps with provider `hubspot`. A lead must have a non-empty email for the HubSpot upsert preview. Capture the actual response; do not reuse the Salesforce response as evidence for HubSpot.

## Interpretation and common responses

| Outcome | Interpretation |
|---|---|
| `200` + `dry_run` | Local preview and dry-run succeeded; no external CRM call |
| `200` + `synced` and remote ID | Provider confirmed an HTTP write; independently inspect CRM account for stronger verification |
| `403` on `/logs/1` | Admin key missing/incorrect |
| `404` | Lead not found in active database |
| `422` | Lead missing mandatory provider field (e.g. Salesforce contact name / HubSpot email) or request invalid |
| `500` | Backend exception; inspect Uvicorn traceback and database revision |

## Screenshot / evidence checklist

- [ ] Swagger CRM mapping endpoint response for Salesforce
- [ ] Swagger CRM mapping endpoint response for HubSpot
- [ ] Salesforce preview for lead 1
- [ ] Salesforce `dry_run` response for lead 1
- [ ] HubSpot `dry_run` response for lead 1
- [ ] CRM logs for lead 1 (secret key redacted)
- [ ] CRM pytest output (`python -m pytest tests/test_crm.py tests/test_crm_logging.py -q`)
- [ ] Full pytest output (`python -m pytest -q`)

## What to say during the demo

“Ma'am, this is the lead already stored in our application. Here I'm showing the Salesforce field mapping. Now when I give the same lead ID in preview, the backend prepares the Salesforce format. I'm running dry-run here, so it records the test result but doesn't send anything to Salesforce. I've done a separate mapping for HubSpot too, and the logs help us trace the attempts. Activities, deal stages and actual provider verification are still separate pending items.”
