# SalesGenie AI Milestone 3 – Backend Completion Patch

**Intended repository:** `rani400/Ai-powered-intelligent-sales-forecasting-platform-using-predictive-Analytics` (the 4-module FastAPI project already containing `/api/crm`).

This additive patch supplements **existing** Salesforce/HubSpot lead mapping, contact sync, and CRM logs, without replacing them.

## Install

1. Make a Git branch or backup your work first.
2. Extract this ZIP somewhere outside the repository (e.g., Downloads).
3. In Windows PowerShell, `cd` to your **SalesGenie_AI project root** (with `app/main.py` and `alembic.ini`).
4. Run `python "C:\path\to\m3_backend_patch\apply_upgrade.py"`.
5. Run `python -m alembic upgrade head`.
6. Run `python -m pytest -q`.
7. Start API: `python -m uvicorn app.main:app --reload`, then visit `http://127.0.0.1:8000/docs`.

If running in an existing `.venv`, use `.venv\Scripts\python.exe` in place of `python`.

## Added endpoints

| Endpoint | Behavior |
| --- | --- |
| `POST /api/conversations/summarize` | Extract a structured summary; `save=true` with valid `lead_id` persists it. Groq only if `GROQ_API_KEY` is configured; otherwise transparent rule-based fallback. |
| `GET /api/interactions?lead_id=1` | Read saved interaction summaries |
| `GET /api/interactions/{id}` | Read an individual summary |
| `POST /api/crm/activities/{lead_id}` | Create locally confirmed activity |
| `GET /api/crm/activities/{lead_id}` | List local activities |
| `POST /api/crm/activities/{activity_id}/sync/{provider}` | Dry-run preview or guarded live Salesforce Task / HubSpot Note write |
| `GET /api/crm/deal-stages` | Review proposed mapping; verify tenant-specific statuses before live use |
| `POST /api/crm/deal-stages/{lead_id}/sync/{provider}` | Guarded lead-status / lifecycle-stage patch |

Existing routes remain: `/api/crm/mappings/{provider}`, `/api/crm/preview/{provider}/{lead_id}`, `/api/crm/sync/{provider}/{lead_id}`, `/api/crm/logs/{lead_id}`.

## Sample demo

1. Create a lead using `POST /api/leads` (or select an existing lead).
2. Preview both CRM mappings: `GET /api/crm/preview/salesforce/1` and `GET /api/crm/preview/hubspot/1`.
3. Dry-run contact upsert: `POST /api/crm/sync/hubspot/1` with `{"dry_run":true}`.
4. Summarize a call: `POST /api/conversations/summarize` with `{"lead_id":1,"meeting_type":"Discovery Call","transcript":"Customer is worried about setup. I will send the proposal tomorrow.","save":true}`.
5. Query saved calls: `GET /api/interactions?lead_id=1`.
6. Create confirmed activity: `POST /api/crm/activities/1` with `{"kind":"task","subject":"Send proposal"}`.
7. Review stage mapping: `GET /api/crm/deal-stages`.
8. Inspect logs via `GET /api/crm/logs/1` with the configured `X-CRM-Admin-Key`.

## Safety and remaining verification

- **Live integrations are OFF by default**. To enable authorized sandbox tests, set `CRM_LIVE_SYNC_ENABLED=true`, valid `CRM_ADMIN_KEY`, and relevant tokens privately in `.env`. Submit both `dry_run=false` and `confirm_live=true`, with `X-CRM-Admin-Key`.
- HubSpot note-to-contact association type **202** must be confirmed for your account; Salesforce Lead Status allowed values must also be checked. **Deal object synchronization (Salesforce Opportunity / HubSpot Deal) is not implemented** because the existing project has no deal entity, external deal identifier or account-specific pipeline mapping. The `/deal-stages` route deals with a lead/contact lifecycle preview, not a real deal write. These tenant-specific settings are not automatically validated.
- Never call `dry_run` a live synchronization. Mocks and HTTP payload tests are not proof of a successful external write.
- The rule-based summary is a simple extraction, not a substitute for validated LLM quality. It does not fabricate action owners or deadlines; only Groq outputs may extract them.
- User authentication/RBAC is not implemented in the original app; this extension follows the existing admin guard for provider writes, while local API endpoints require perimeter authentication before deployment.
- Do not expose real call transcripts or CRM tokens in logs or source control.
- The patch has not been run against your full local repository or real CRM sandbox. Run the included tests and verify migration/schema compatibility before reporting milestone sign-off.
