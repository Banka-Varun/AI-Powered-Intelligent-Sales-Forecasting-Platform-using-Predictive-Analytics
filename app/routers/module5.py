"""Milestone 3 backend: conversations and manual CRM activity/stage handoffs."""
import json
import secrets
from datetime import datetime
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models.sales_interaction import CRMActivity, SalesInteraction
from app.models.crm_sync_log import CRMSyncLog
from app.schemas.crm import CRMProvider
from app.schemas.module5 import (ActivityCreate, ActivityRead, ActivitySyncRequest,
                                  StageSyncRequest, SummarizeRequest, SummaryResult)
from app.services import conversation_service, crm_service, lead_service

router = APIRouter(tags=['Module 5 · Conversation Intelligence & CRM Activities'])


def _admin(key: str | None):
    expected = get_settings().crm_admin_key
    if not expected or not key or not secrets.compare_digest(key, expected):
        raise HTTPException(403, 'Valid X-CRM-Admin-Key required')


def _log(db, lead_id, provider, operation, status, message, remote_id=None):
    db.add(CRMSyncLog(lead_id=lead_id, provider=provider.value, operation=operation,
                      status=status, message=message, remote_id=remote_id))
    db.commit()


def _latest_remote(db, lead_id, provider):
    return db.scalar(select(CRMSyncLog.remote_id).where(
        CRMSyncLog.lead_id == lead_id, CRMSyncLog.provider == provider.value,
        CRMSyncLog.operation.in_(['create', 'upsert_by_email']),
        CRMSyncLog.status == 'synced', CRMSyncLog.remote_id.is_not(None))
        .order_by(CRMSyncLog.log_id.desc()).limit(1))


def _live_guard(dry_run, confirm_live, key):
    if dry_run:
        return
    if not confirm_live:
        raise HTTPException(400, 'confirm_live=true is required')
    if not get_settings().crm_live_sync_enabled:
        raise HTTPException(503, 'Live CRM sync disabled')
    _admin(key)


def _provider_write(provider, method, endpoint, payload):
    import httpx
    s = get_settings()
    if provider == CRMProvider.salesforce:
        base = crm_service._salesforce_base_url(s.salesforce_instance_url)
        token = s.salesforce_access_token
        url = base + '/services/data/' + s.salesforce_api_version + endpoint
    else:
        token = s.hubspot_access_token
        url = 'https://api.hubapi.com' + endpoint
    if not token:
        raise HTTPException(503, 'CRM credentials not configured')
    try:
        with httpx.Client(timeout=12.0, follow_redirects=False, trust_env=False) as client:
            response = client.request(method, url, json=payload,
                         headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        if response.status_code not in (200, 201, 204):
            raise HTTPException(502, 'CRM provider did not confirm write')
        return response.json() if response.content else {}
    except httpx.RequestError:
        raise HTTPException(502, 'CRM provider request failed') from None
    except ValueError:
        raise HTTPException(502, 'CRM provider returned invalid response') from None


@router.post('/api/conversations/summarize', response_model=SummaryResult)
def summarize(body: SummarizeRequest, db: Session = Depends(get_db)):
    if body.lead_id is not None:
        lead_service.retrieve(db, body.lead_id)
    if body.save and body.lead_id is None:
        raise HTTPException(422, 'lead_id required when save=true')
    generated = conversation_service.summarize(body.transcript.strip(), body.meeting_type)
    result = SummaryResult(**generated, lead_id=body.lead_id, meeting_type=body.meeting_type)
    if body.save:
        record = SalesInteraction(lead_id=body.lead_id, meeting_type=body.meeting_type,
            transcript=body.transcript, engine=result.engine,
            summary_json=result.model_dump_json(exclude={'interaction_id', 'saved', 'lead_id', 'meeting_type'}))
        db.add(record)
        db.commit()
        db.refresh(record)
        result.interaction_id = record.interaction_id
        result.saved = True
    return result


@router.get('/api/interactions', response_model=list[SummaryResult])
def interactions(lead_id: int = Query(..., ge=1), db: Session = Depends(get_db)):
    lead_service.retrieve(db, lead_id)
    records = db.scalars(select(SalesInteraction).where(SalesInteraction.lead_id == lead_id)
              .order_by(SalesInteraction.interaction_id.desc()).limit(100)).all()
    return [SummaryResult(**json.loads(x.summary_json), interaction_id=x.interaction_id,
              lead_id=x.lead_id, meeting_type=x.meeting_type, saved=True) for x in records]


@router.get('/api/interactions/{interaction_id}', response_model=SummaryResult)
def interaction(interaction_id: int, db: Session = Depends(get_db)):
    x = db.get(SalesInteraction, interaction_id)
    if not x:
        raise HTTPException(404, 'Interaction not found')
    return SummaryResult(**json.loads(x.summary_json), interaction_id=x.interaction_id,
           lead_id=x.lead_id, meeting_type=x.meeting_type, saved=True)


@router.post('/api/crm/activities/{lead_id}', response_model=ActivityRead, status_code=201)
def create_activity(lead_id: int, body: ActivityCreate, db: Session = Depends(get_db)):
    lead_service.retrieve(db, lead_id)
    data = body.model_dump(exclude={'due_date'})
    entry = CRMActivity(lead_id=lead_id, **data,
                        due_date=body.due_date.isoformat() if body.due_date else None)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get('/api/crm/activities/{lead_id}', response_model=list[ActivityRead])
def list_activities(lead_id: int, db: Session = Depends(get_db)):
    lead_service.retrieve(db, lead_id)
    return db.scalars(select(CRMActivity).where(CRMActivity.lead_id == lead_id)
             .order_by(CRMActivity.activity_id.desc()).limit(100)).all()


@router.post('/api/crm/activities/{activity_id}/sync/{provider}')
def sync_activity(activity_id: int, provider: CRMProvider, body: ActivitySyncRequest,
                  x_crm_admin_key: str | None = Header(None), db: Session = Depends(get_db)):
    entry = db.get(CRMActivity, activity_id)
    if entry is None:
        raise HTTPException(404, 'Activity not found')
    lead = lead_service.retrieve(db, entry.lead_id)
    if not lead.is_active:
        raise HTTPException(409, 'Inactive lead cannot be synced')
    _live_guard(body.dry_run, body.confirm_live, x_crm_admin_key)
    remote = _latest_remote(db, entry.lead_id, provider)
    if not remote:
        raise HTTPException(409, 'Sync lead/contact first to get remote CRM ID')
    content = entry.subject + ('\n' + entry.description if entry.description else '')
    if provider == CRMProvider.salesforce:
        endpoint = '/sobjects/Task/'
        payload = {'WhoId': remote, 'Subject': entry.subject, 'Description': entry.description or '',
                   'Status': 'Not Started', 'Priority': 'Normal'}
        if entry.due_date:
            payload['ActivityDate'] = entry.due_date
    else:
        endpoint = '/crm/v3/objects/notes'
        payload = {'properties': {'hs_note_body': content}, 'associations': [
            {'to': {'id': remote}, 'types': [{'associationCategory': 'HUBSPOT_DEFINED',
                                             'associationTypeId': 202}]}]}
    if body.dry_run:
        _log(db, entry.lead_id, provider, f'activity:{activity_id}', 'dry_run', 'Activity preview only')
        return {'status': 'dry_run', 'provider': provider.value, 'operation': 'activity', 'payload': payload}
    already = db.scalar(select(CRMSyncLog).where(CRMSyncLog.provider == provider.value,
                      CRMSyncLog.operation == f'activity:{activity_id}', CRMSyncLog.status == 'synced').limit(1))
    if already:
        raise HTTPException(409, 'Activity already synced; prevents duplicate remote writes')
    try:
        response = _provider_write(provider, 'POST', endpoint, payload)
        remote_id = response.get('id')
        if not remote_id:
            raise HTTPException(502, 'CRM did not return an activity ID')
    except HTTPException:
        _log(db, entry.lead_id, provider, f'activity:{activity_id}', 'failed', 'Provider activity write failed')
        raise
    _log(db, entry.lead_id, provider, f'activity:{activity_id}', 'synced', 'Activity created in CRM', str(remote_id))
    return {'status': 'synced', 'remote_id': str(remote_id), 'provider': provider.value}


STAGE_MAP = {
    'salesforce': {'New': 'Open - Not Contacted', 'Contacted': 'Working - Contacted',
                   'Qualified': 'Qualified', 'Converted': 'Closed - Converted'},
    'hubspot': {'New': 'lead', 'Contacted': 'lead',
                'Qualified': 'salesqualifiedlead', 'Converted': 'customer'},
}


@router.get('/api/crm/deal-stages')
def deal_stages():
    return {'source_field': 'lead_status', 'mapping': STAGE_MAP,
            'note': 'These mappings update Salesforce Lead.Status or HubSpot Contact.lifecyclestage; they do NOT update Salesforce Opportunities or HubSpot Deals. Verify allowed values before live use.'}


@router.post('/api/crm/deal-stages/{lead_id}/sync/{provider}')
def sync_stage(lead_id: int, provider: CRMProvider, body: StageSyncRequest,
                x_crm_admin_key: str | None = Header(None), db: Session = Depends(get_db)):
    lead = lead_service.retrieve(db, lead_id)
    if not lead.is_active:
        raise HTTPException(409, 'Inactive lead cannot be synced')
    _live_guard(body.dry_run, body.confirm_live, x_crm_admin_key)
    remote = _latest_remote(db, lead_id, provider)
    if not remote:
        raise HTTPException(409, 'Sync lead/contact first')
    mapped = STAGE_MAP[provider.value].get(lead.lead_status)
    if not mapped:
        raise HTTPException(422, 'Unsupported local lead status')
    if provider == CRMProvider.salesforce:
        endpoint = '/sobjects/Lead/' + remote
        payload = {'Status': mapped}
    else:
        endpoint = '/crm/v3/objects/contacts/' + remote
        payload = {'properties': {'lifecyclestage': mapped}}
    if body.dry_run:
        _log(db, lead_id, provider, 'stage', 'dry_run', 'Stage preview only')
        return {'status': 'dry_run', 'provider': provider.value, 'payload': payload}
    try:
        _provider_write(provider, 'PATCH', endpoint, payload)
    except HTTPException:
        _log(db, lead_id, provider, 'stage', 'failed', 'Stage update failed')
        raise
    _log(db, lead_id, provider, 'stage', 'synced', 'Provider confirmed stage update', remote)
    return {'status': 'synced', 'provider': provider.value, 'remote_id': remote}
