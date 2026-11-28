# API Contracts · SalesGenie AI v1.0

Base URL: `http://127.0.0.1:8000`. Interactive OpenAPI: [`/docs`](http://127.0.0.1:8000/docs) (available after backend startup).

- JSON request/response by default; `POST /api/leads/import` consumes `multipart/form-data`.
- Pydantic request validation returns HTTP **422** and standard FastAPI `detail` entries.
- A missing lead/saved analysis/saved score returns **404**.
- Duplicate new or updated lead returns **409**.
- CSV upload format errors return **400**; excessive file size **413**.
- All times are ISO 8601 date strings; IDs are positive integer database keys.

## General resource

| Method | Endpoint | Body | Successful response | Errors |
|---|---|---|---|---|
| GET | `/health` | none | 200 `{"status":"ok","application":"SalesGenie AI","active_modules":4}` | – |

## Module 1 · Leads

| Method | Endpoint | Body / query | Successful response | Errors |
|---|---|---|---|---|
| GET | `/api/leads` | `search?`, `lead_status?`, `industry?`, `page=1`, `page_size=20`, `active_only=false` | 200 `{total,page,page_size,items:[LeadRead]}` | 422 invalid page/status |
| POST | `/api/leads` | `LeadCreate` JSON | 201 `LeadRead` | 409 duplicate, 422 invalid |
| POST | `/api/leads/import` | multipart file `file` `.csv`, query `duplicate_policy=reject\|skip\|update_existing` | 200 `ImportReport` | 400 invalid file/header, 413 too large, 422 invalid policy |
| GET | `/api/leads/{lead_id}` | none | 200 `LeadRead` | 404 |
| PATCH | `/api/leads/{lead_id}` | `LeadUpdate` partial JSON | 200 `LeadRead` | 404, 409, 422 |
| DELETE | `/api/leads/{lead_id}` | none | 204 empty body | 404 |

**LeadCreate JSON example**:

```json
{
  "company_name": "Northstar Retail",
  "industry": "Retail",
  "contact_name": "Asha Menon",
  "email": "asha@northstar.example",
  "phone": "+91 9000000011",
  "lead_status": "Qualified",
  "company_size": "51-200",
  "engagement_score": 82,
  "notes": "Interested in exploring a discovery call",
  "source": "Webinar",
  "is_active": true
}
```

`company_name` required (1–200 characters), default `lead_status="New"`, `engagement_score=0`, `is_active=true`. Email is nullable but must validate if supplied. `industry`, `contact_name`, `phone`, `company_size`, `notes`, `source` are optional. `LeadRead` adds `lead_id`, `created_at`, `updated_at`. `LeadUpdate` allows any subset of editable fields but forbids null for required attributes. A standard 201 response resembles the request with these extra attributes.

**LeadPage** example: `{"total":1,"page":1,"page_size":20,"items":[{"lead_id":1,"company_name":"Northstar Retail", ...}]}`. Paginated results are ordered by newest creation time then ID.

**CSV report** example:

```json
{
  "inserted": 2,
  "rejected": 1,
  "duplicate": 1,
  "updated": 0,
  "skipped": 0,
  "issues": [{"row": 3, "reason_code": "DUPLICATE_LEAD", "explanation": "Matching email or company/contact already exists"}]
}
```

Note that `duplicate` counts duplicate rows **in addition** to their final disposition, so it can overlap `rejected`, `updated` or `skipped`. Invalid row codes include `INVALID_DATA`, `DUPLICATE_LEAD`, `UNIQUE_CONFLICT`. `update_existing` only overwrites nonempty CSV fields; empty lines are counted `skipped`.

## Module 2 · Lead Intelligence

| Method | Endpoint | Body | Successful response | Errors |
|---|---|---|---|---|
| POST | `/api/intelligence/{lead_id}/analyze` | none | 201 `IntelligenceRead` saved analysis | 404 lead absent |
| GET | `/api/intelligence/{lead_id}` | none | 200 latest `IntelligenceRead` | 404 lead/analysis absent |

`IntelligenceRead` fields: `insight_id`, `lead_id`, `company_summary` (string), `industry_context` (string), `potential_needs` (string[]), `potential_opportunities` (string[]), `observations` (string[]), `information_gaps` (string[]), `qualification_score` (0–100), `qualification_band` (`Very Low/Low/Medium/High/Very High`), `contributing_factors` (`Factor[]`), `methodology`, `created_at`.

`Factor` structure: `{"name":"Email available","points":20,"max_points":20,"explanation":"Email supplied"}`. All intelligence is based strictly on existing stored fields and general, non-company-specific templates.

## Module 3 · Outreach drafts

| Method | Endpoint | Body / query | Successful response | Errors |
|---|---|---|---|---|
| POST | `/api/outreach/generate` | `OutreachCreate` JSON | 201 `OutreachRead` | 404 lead absent, 422 invalid enum |
| GET | `/api/outreach/leads/{lead_id}/drafts` | `limit=20` max 100 | 200 `OutreachRead[]` newest first | 404 lead absent |

**OutreachCreate example**:

```json
{
  "lead_id": 1,
  "tone": "Professional",
  "communication_goal": "Discovery call",
  "email_length": "Medium"
}
```

Tones: `Professional`, `Friendly`, `Concise`, `Persuasive`. Goals: `Discovery call`, `Introduction`, `Follow-up`, `Meeting request`, `Re-engagement`. Length: `Short`, `Medium`, `Long`.

**OutreachRead fields**: `campaign_id`, `lead_id`, `email_subject`, `email_content`, `tone`, `communication_goal`, `email_length`, `provider` (`local-template` or `openai`), `is_mock` (boolean), `campaign_status` (`DRAFT`), `created_at`. Example partial: `{"campaign_id": 3,"lead_id":1,"email_subject":"Exploring your priorities | Northstar Retail","email_content":"Hello ...","tone":"Professional","communication_goal":"Discovery call","email_length":"Medium","provider":"local-template","is_mock":true,"campaign_status":"DRAFT","created_at":"..."}`.

**No send endpoint exists.** The local fallback always reports `is_mock=true` and the actual provider name.

## Module 4 · Priority scoring and conversion demonstration

| Method | Endpoint | Body | Successful response | Errors |
|---|---|---|---|---|
| POST | `/api/scoring/{lead_id}/score` | none | 201 `ScoringRead` saved score+recommendation | 404 lead absent |
| GET | `/api/scoring/{lead_id}` | none | 200 latest `ScoringRead` | 404 lead/score absent |
| GET | `/api/scoring/model/status` | none | 200 `ModelStatus` | – |

**ScoringRead**: `score_id`, `lead_id`, `score` (0–100), `priority_band` (`Low`, `Medium`, `High`, `Critical`), `factors` (`Factor[]`), `conversion_probability` (0–1), `prediction_mode` (`demo_ml`, `heuristic_not_ml`, `observed_converted`), `model_version`, `recommended_action`, `recommendation_reason`, `recommendation_priority` (`Low/Medium/High`), `supporting_factors` (string[]), `suggested_outreach_goal`, `created_at`.

**ModelStatus**: `available` boolean, `mode`, `model_version`, `metrics` object or null, `notice`. Metrics when present: `accuracy`, `precision`, `recall`, `f1`, `roc_auc`, row counts, split seed and provenance. These are from real held-out evaluation on **synthetic** labels.

Example scoring response (illustrative numbers, **not** a real calculated claim):

```json
{
  "score_id": 1,
  "lead_id": 1,
  "score": 68.75,
  "priority_band": "High",
  "factors": [{"name": "Engagement", "points": 18.75, "max_points": 25, "explanation": "Recorded engagement 75/100"}],
  "conversion_probability": 0.64,
  "prediction_mode": "demo_ml",
  "model_version": "demo-logreg-v1",
  "recommended_action": "Send a contextual follow-up",
  "recommendation_reason": "The lead has already been contacted.",
  "recommendation_priority": "High",
  "supporting_factors": ["Contacted stage"],
  "suggested_outreach_goal": "Follow-up",
  "created_at": "2026-10-28T00:00:00Z"
}
```

This JSON is a **shape illustration**, not a complete actual result: production responses contain all seven factor entries and computed values. For verified API schemas and up-to-date request models, use the live Swagger page.

## Error envelope examples

```json
{"detail": "Lead not found"}
```

```json
{"detail": [{"type":"value_error","loc":["body","company_name"],"msg":"Value error, company_name cannot be blank", "input":" "}]}
```

FastAPI may include additional Pydantic error fields and formats depending on installed version. Error codes are stable within this implementation.
