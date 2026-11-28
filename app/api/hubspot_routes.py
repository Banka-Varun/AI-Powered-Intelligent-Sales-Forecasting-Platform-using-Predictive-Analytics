import hmac, json
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from app.integrations.hubspot.config import settings
from app.integrations.hubspot.models import Session, Connection, Record, ExternalMapping, Job
from app.integrations.hubspot.oauth import authorization_url, consume_state, install
from app.integrations.hubspot.mapper import FIELDS
from app.integrations.hubspot.webhooks import valid_signature, job_for_event
from app.integrations.hubspot.sync_service import enqueue, queue_local_change, schedule_scan, mapping

router=APIRouter(prefix='/api/hubspot',tags=['HubSpot live sync'])

def ready():
    try: settings.validate()
    except (ValueError,TypeError): raise HTTPException(503,'HubSpot configuration incomplete or disabled')

def admin(x_crm_admin_key: str=Header(default='')):
    ready()
    if not hmac.compare_digest(settings.admin_key.encode(),x_crm_admin_key.encode()): raise HTTPException(401,'Unauthorized')

@router.post('/connect',dependencies=[Depends(admin)])
def connect(): return {'authorization_url':authorization_url()}

@router.get('/oauth/callback',response_class=HTMLResponse)
def callback(state: str='',code: str='',error: str=''):
    ready()
    if not state or not consume_state(state): raise HTTPException(400,'Invalid or expired OAuth state')
    if error or not code: raise HTTPException(400,'HubSpot authorization denied')
    try: portal=install(code)
    except (ValueError,RuntimeError): raise HTTPException(400,'HubSpot OAuth connection failed; verify app, account and scopes')
    with Session.begin() as db: schedule_scan(db,portal)
    return HTMLResponse('<h2>HubSpot connected</h2><p>Initial import queued. Return to SalesGenie AI.</p>',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@router.post('/webhooks',status_code=202)
async def webhooks(request: Request):
    ready()
    # Read exact bytes for signature; fixed registered URL avoids proxy Host spoofing.
    if request.url.query: raise HTTPException(400,'Unexpected query string')
    body=await request.body()
    if len(body)>2_000_000: raise HTTPException(413,'Payload too large')
    if not valid_signature(settings.client_secret,'POST',settings.webhook_url,body,request.headers,settings.allow_v1): raise HTTPException(401,'Invalid HubSpot signature')
    try: events=json.loads(body)
    except (ValueError,UnicodeError): raise HTTPException(400,'Invalid JSON')
    if not isinstance(events,list) or len(events)>1000: raise HTTPException(400,'Invalid event batch')
    with Session.begin() as db:
        for event in events:
            if not isinstance(event,dict): continue
            portal=str(event.get('portalId',''))
            if portal!=settings.allowed_portal or str(event.get('appId',''))!=settings.app_id: continue
            if db.get(Connection,portal) is None: continue
            job=job_for_event(event)
            if job: enqueue(db,portal,'pull',job[1],job[0])
    return {'accepted':True}

class LocalChange(BaseModel):
    properties: dict=Field(min_length=1)

@router.put('/records/{kind}/{local_id}',status_code=202,dependencies=[Depends(admin)])
def local_write(kind: str,local_id: str,body: LocalChange):
    try:
        with Session.begin() as db:
            job=queue_local_change(db,settings.allowed_portal,kind,local_id,body.properties)
    except ValueError as exc: raise HTTPException(400,str(exc))
    return {'local_id':local_id,'job_id':job,'status':'queued' if job else 'unchanged'}

@router.get('/records/{kind}',dependencies=[Depends(admin)])
def records(kind: str,limit: int=Query(100,ge=1,le=500),offset: int=Query(0,ge=0)):
    if kind not in FIELDS: raise HTTPException(400,'Unsupported object')
    with Session() as db:
        rows=db.scalars(select(Record).where(Record.portal_id==settings.allowed_portal,Record.kind==kind).order_by(Record.local_id).offset(offset).limit(limit)).all()
        result=[]
        for row in rows:
            link=mapping(db,row.portal_id,row.kind,row.local_id)
            result.append({'local_id':row.local_id,'hubspot_id':link.remote_id if link else None,'properties':row.properties,'archived':row.archived,'pending_fields':list(row.pending)})
        return result

@router.get('/status',dependencies=[Depends(admin)])
def status():
    with Session() as db:
        portal=settings.allowed_portal; connection=db.get(Connection,portal)
        counts=dict(db.execute(select(Job.status,func.count()).where(Job.portal_id==portal).group_by(Job.status)).all())
        return {'connected':connection is not None,'portal_id':portal,'token_expires_at':connection.expires_at if connection else None,'jobs':counts,'last_poll_at':connection.last_poll if connection else None}

@router.get('/jobs',dependencies=[Depends(admin)])
def jobs(limit: int=Query(50,ge=1,le=200)):
    with Session() as db:
        rows=db.scalars(select(Job).where(Job.portal_id==settings.allowed_portal).order_by(Job.created_at.desc()).limit(limit)).all()
        return [{'id':j.id,'action':j.action,'status':j.status,'attempts':j.attempts,'error':j.error} for j in rows]

@router.post('/jobs/{job_id}/retry',dependencies=[Depends(admin)])
def retry(job_id: str):
    with Session.begin() as db:
        job=db.get(Job,job_id,with_for_update=True)
        if not job or job.portal_id!=settings.allowed_portal: raise HTTPException(404,'Job not found')
        if job.status!='failed': raise HTTPException(409,'Only failed jobs can be retried')
        job.status='pending'; job.attempts=0; job.available_at=0; job.error=''
    return {'queued':True}

@router.post('/reconcile',status_code=202,dependencies=[Depends(admin)])
def reconcile():
    with Session.begin() as db:
        if not db.get(Connection,settings.allowed_portal): raise HTTPException(409,'Connect HubSpot first')
        schedule_scan(db,settings.allowed_portal)
    return {'queued':True}
