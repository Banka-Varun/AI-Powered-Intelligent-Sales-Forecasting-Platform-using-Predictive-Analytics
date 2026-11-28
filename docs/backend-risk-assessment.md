# Milestone 3 — Backend Risk Assessment and Mitigation

**Owner for backend risk details:** Backend Developer.
**Overall team risk register and cross-role prioritization:** coordinate with Project Lead and QA Engineer.

| ID | Risk | Likelihood | Impact | Existing mitigation/evidence | Remaining action | Owner |
|---|---|---|---|---|---|---|
| R1 | Incorrect Salesforce/HubSpot field mapping | Medium | High | Explicit provider field maps and preview routes in `crm_service.py` | Add contract tests for new activity/stage fields | Backend |
| R2 | Accidental external CRM writes during demo | Medium | High | Dry-run default; separate `confirm_live`, enable flag and admin-key checks | Keep live flag disabled for demo; do not expose secrets | Backend |
| R3 | Provider API errors, expired tokens or rate limits | High | Medium | HTTP error handling, timeout, sanitized exceptions, failed sync logs | Verify retry/backoff policy and provider sandbox integration before production | Backend + QA |
| R4 | Audit-log write fails due to incorrect DB migration | Medium | High | Revision `0002`; CRM log model; pytest log tests | Run `alembic current` against actual local DB; capture log evidence | Backend + DB/DevOps |
| R5 | Contact sync appears complete but activities/stages are missing | High | High | Current scope documented in report | Implement and QA-test activity and stage workflows | Backend + DB/DevOps + QA |
| R6 | Frontend doesn't expose Module 5 yet | High | Medium | CRM APIs usable via Swagger UI | Share API contract with Frontend Developer; agree on Conversations UI integration | Frontend + Backend |
| R7 | Passing mocked tests mistaken for real-provider verification | High | High | Tests and dry-run are labeled as local simulation | Create separate authorized live-provider test evidence if milestone requires it | Backend + QA |
| R8 | Credentials displayed in screenshots, logs or commits | Medium | High | `.env` configuration, reduced audit payloads | Rotate exposed secrets, redact captured evidence, scan tracked files | Backend + DevOps |

## Risk discussion for review

“Ma'am, the main backend risks are wrong CRM field mapping, accidental live writes, provider errors and missing activity/stage workflows. For mapping I've added preview and separate provider maps. For safe testing, dry-run is the default and live writes need an admin key and explicit confirmation. We also save sync logs. The remaining activity/stage work and end-to-end QA are still part of the next plan.”

**Risk ratings are planning estimates, not measured probabilities.** Review with Project Lead and QA.
