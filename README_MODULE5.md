# Module 5 — CRM integration patch

This overlay is designed for `rani400/Ai-powered-intelligent-sales-forecasting-platform-using-predictive-Analytics`, commit `0f6dac6116594471721ffd76d4c35921af60fdf3` on `main` (2026-11-16 audit).

**Implemented:** Salesforce Lead field mapping, HubSpot Contact mapping, preview, dry-run, opt-in live create/upsert, strict Salesforce hostname validation, admin-key guard, sanitized upstream failures, and CRM sync audit logs with Alembic migration. Keeps Modules 1–4 and the existing `app/main.py` router registration intact. Does not send any emails.

**Not implemented:** Syncing Salesforce activities, HubSpot engagements, or CRM deal stages (the repo has no corresponding activity/deal entities or workflow contract yet). No provider credentials are included. Mocked provider tests are not equivalent to production integration tests.

## Apply in your existing Git checkout

1. Save/copy the patch files to the matching paths in your project (preserving the folder structure). Run `python apply_module5.py /path/to/your/repo` from inside the extracted patch folder for the small config/model registration changes. **Review changes first; use a feature branch.**
2. Install dependencies: `pip install -r requirements.txt`
3. Set `.env` values (do not commit it), using `.env.module5.example` as a reference. Live sync is disabled by default.
4. Migrate: `python -m alembic upgrade head`
5. Copy `tests/test_crm_logging.py` into your checkout. Run: `python -m pytest tests/test_crm.py tests/test_crm_logging.py -q`, then `python -m pytest -q`
6. Start: `python -m uvicorn app.main:app --reload` and open `/docs`.

Use `/api/crm/mappings/{provider}` and `/api/crm/preview/{provider}/{lead_id}` before dry-run sync.
To use live sync, set `CRM_LIVE_SYNC_ENABLED=true`, `CRM_ADMIN_KEY` and the provider credentials, and explicitly send `dry_run=false, confirm_live=true` with header `X-CRM-Admin-Key`. Only use real accounts that you are authorized to modify. Salesforce writes create new Leads; the endpoint is **not idempotent**. Repeated live requests can create duplicates in Salesforce.

## Security notes

- HTTPS-only, allowlisted Salesforce `*.my.salesforce.com` instance URLs; no redirects; bearer auth; errors sanitized.
- Tokens and raw request payloads are not stored in audit logs.
- CRM mapping and preview endpoints have no authentication in the original router. Consider application-wide authentication before public deployment.
- Admin key is required for the audit-log retrieval and live-sync endpoints.
