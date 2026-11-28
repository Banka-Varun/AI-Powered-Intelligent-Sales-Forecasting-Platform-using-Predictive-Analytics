# Evidence capture — not yet attached

This directory is a **checklist**, not proof that every test was performed. Save only actual outputs from your machine, without credentials or customer data.

Suggested commands (from project root after activating `.venv`):

```cmd
python -m pytest tests/test_crm.py tests/test_crm_logging.py -q > docs\evidence\crm-pytest-results.txt 2>&1
python -m pytest -q > docs\evidence\full-pytest-results.txt 2>&1
python -m alembic current > docs\evidence\migration-current.txt 2>&1
```

Save sanitized Salesforce and HubSpot dry-run responses as JSON only after executing the corresponding endpoints. Do not invent or duplicate responses. Remove secret `X-CRM-Admin-Key` values, tokens, passwords and personally sensitive real customer data from screenshots or logs.

**Known demonstration evidence from user-provided output:** Salesforce, lead 1, `status=dry_run`, `remote_id=null`, Northstar Retail/Asha Menon, no external request sent.
