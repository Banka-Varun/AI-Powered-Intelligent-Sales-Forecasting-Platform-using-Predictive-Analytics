"""Opt-in, single-process local bridge. Run from the SalesGenie project root."""
import argparse
import logging
import time
import uuid
from datetime import datetime, timezone

from email_validator import validate_email, EmailNotValidError
from sqlalchemy import Column, String, JSON, Integer, select, update
from sqlalchemy.orm import sessionmaker
from app.database import Base, get_engine
from app.models import Lead
from app.schemas.lead import LeadCreate, LeadUpdate
from app.utils.duplicate_detection import find_duplicate
from app.integrations.hubspot.config import settings
from app.integrations.hubspot.models import Session as CRM, Record, Connection, ExternalMapping, Job
from app.integrations.hubspot.sync_service import queue_local_change

log = logging.getLogger('lead.bridge')


class BridgeState(Base):
    __tablename__ = 'hubspot_lead_bridge_state'
    portal = Column(String(40), primary_key=True)
    key = Column(String(160), primary_key=True)
    lead_id = Column(Integer, nullable=True)
    record_id = Column(String(100), nullable=True)
    data = Column(JSON, nullable=False, default=dict)


def identity(lead):
    created = lead.created_at
    if created.tzinfo is not None:
        created = created.astimezone(timezone.utc).replace(tzinfo=None)
    return f'lead:{lead.lead_id}:{created.isoformat()}'


def email(value):
    try:
        validated = validate_email(str(value or ''), check_deliverability=False)
        domain = validated.ascii_domain.lower()
        if domain.rsplit('.', 1)[-1] in {'example', 'invalid', 'test', 'localhost'}:
            return ''
        return validated.normalized.lower()
    except EmailNotValidError:
        return ''


def local_fields(lead):
    return {'email': str(lead.email or '').strip().lower(),
            'contact_name': ' '.join((lead.contact_name or '').split()),
            'phone': str(lead.phone or '').strip()}


def remote_fields(row):
    p = row.properties or {}
    return {'email': str(p.get('email') or '').strip().lower(),
            'contact_name': ' '.join(' '.join(str(p.get(k) or '') for k in ('firstname','lastname')).split()),
            'phone': str(p.get('phone') or '').strip()}


def wire(fields):
    name = fields['contact_name'].split(maxsplit=1)
    return {'email': fields['email'], 'firstname': name[0] if name else '',
            'lastname': name[1] if len(name)>1 else '', 'phone': fields['phone']}


def crm_snapshot(portal):
    with CRM() as db:
        if db.get(Connection, portal) is None:
            raise RuntimeError('Connect HubSpot first')
        rows = db.scalars(select(Record).where(Record.portal_id==portal, Record.kind=='contacts')).all()
        links = db.scalars(select(ExternalMapping).where(ExternalMapping.provider=='hubspot', ExternalMapping.portal_id==portal, ExternalMapping.kind=='contacts')).all()
        return {r.local_id:r for r in rows}, {r.local_id:r.remote_id for r in links}


def baseline(db, portal, records):
    if db.get(BridgeState,(portal,'baseline')):
        raise RuntimeError('Baseline already exists; do not reset it')
    for lead in db.scalars(select(Lead)):
        db.add(BridgeState(portal=portal,key=identity(lead),lead_id=lead.lead_id,data={'excluded':True}))
    for rid in records:
        db.add(BridgeState(portal=portal,key='remote:'+rid,record_id=rid,data={'excluded':True}))
    db.add(BridgeState(portal=portal,key='baseline',data={'created':time.time()}))


def matches(records, address):
    return [rid for rid,r in records.items() if email(remote_fields(r)['email'])==address]


def send(portal, rid, fields, *, new=False):
    # CRM queue and CRM record are committed together; retrying the same delta is idempotent.
    with CRM.begin() as db:
        row=db.get(Record,(portal,'contacts',rid),with_for_update=True)
        if row and (row.archived or row.pending):
            return False
        if new and row is not None:
            return False
        if not new and row is None:
            return False
        queue_local_change(db,portal,'contacts',rid,wire(fields))
    return True


def apply_remote(db, lead, fields):
    if not email(fields['email']):
        return False
    try:
        values=LeadUpdate(email=fields['email'],contact_name=fields['contact_name'] or None,
                          phone=fields['phone'] or None).model_dump(exclude_unset=True,mode='json')
    except ValueError:
        return False
    if find_duplicate(db,values['email'],lead.company_name,values['contact_name'],exclude_id=lead.lead_id):
        return False
    # Compare-and-set prevents overwriting an edit made after our read.
    result=db.execute(update(Lead).where(Lead.lead_id==lead.lead_id,Lead.updated_at==lead.updated_at)
                      .values(**values,updated_at=datetime.now(timezone.utc)))
    return result.rowcount==1


def cycle(factory, portal):
    records, links=crm_snapshot(portal)
    with factory() as db:
        if not db.get(BridgeState,(portal,'baseline')):
            raise RuntimeError('Run baseline first')
        lead_ids=list(db.scalars(select(Lead.lead_id)))
    for lid in lead_ids:
        with factory.begin() as db:
            lead=db.get(Lead,lid)
            if lead is None: continue
            key=identity(lead); state=db.get(BridgeState,(portal,key)); local=local_fields(lead)
            if not lead.is_active or not email(local['email']): continue
            if state is None:
                # Refuse automatic email linking: a pre-existing remote might be unrelated.
                if matches(records,email(local['email'])):
                    log.warning('Lead %s: existing CRM email; use manual reconciliation',lid); continue
                rid='sg-auto-'+uuid.uuid4().hex
                # Durable identity is saved before any cross-database enqueue.
                db.add(BridgeState(portal=portal,key=key,lead_id=lid,record_id=rid,data={'initial':True}))
                continue
            if state.data.get('excluded'): continue
            rid=state.record_id; row=records.get(rid)
            if state.data.get('initial'):
                if row is None:
                    if matches(records,email(local['email'])): continue
                    if send(portal,rid,local,new=True):
                        state.data={'local':local,'remote':local,'awaiting':True}
                elif not row.archived:
                    # Recovery if queue commit succeeded but state commit failed.
                    state.data={'local':remote_fields(row),'remote':remote_fields(row),'awaiting':True}
                continue
            if row is None or row.archived or row.pending or rid not in links: continue
            remote=remote_fields(row); old=state.data
            if old.get('awaiting'):
                # First confirmed snapshot: do not treat our own outbound write as remote edit.
                state.data={'local':old['local'],'remote':remote}
                continue
            lc=local!=old.get('local'); rc=remote!=old.get('remote')
            if not lc and not rc: continue
            if local==remote:
                state.data={'local':local,'remote':remote}; continue
            if lc and rc:
                log.warning('Lead %s: concurrent edits; resolve manually',lid); continue
            if lc:
                others=[x for x in matches(records,email(local['email'])) if x!=rid]
                if others: log.warning('Lead %s: CRM email conflict',lid); continue
                # Only send if the CRM snapshot still matches the one we compared.
                with CRM.begin() as cdb:
                    current=cdb.get(Record,(portal,'contacts',rid),with_for_update=True)
                    if not current or current.archived or current.pending or remote_fields(current)!=remote: continue
                    changed = {k for k in local if local[k] != old['local'].get(k)}
                    fields = wire(local)
                    keys = set(changed) - {'contact_name'}
                    if 'contact_name' in changed: keys.update(('firstname','lastname'))
                    queue_local_change(cdb,portal,'contacts',rid,{k:fields[k] for k in keys})
                state.data={'local':local,'remote':remote,'awaiting':True}
            elif rc:
                if apply_remote(db,lead,remote):
                    state.data={'local':remote,'remote':remote}
                    log.info('Lead %s: inbound update applied',lid)
                else: log.warning('Lead %s: inbound validation or identity conflict',lid)
    # Import new remote contacts, but never adopt historical or already-linked IDs.
    for rid,row in records.items():
        if row.archived or row.pending or rid not in links: continue
        fields=remote_fields(row); address=email(fields['email'])
        if not address: continue
        with factory.begin() as db:
            if db.scalar(select(BridgeState.key).where(BridgeState.portal==portal,BridgeState.record_id==rid).limit(1)): continue
            if len(matches(records,address))!=1: continue
            company='HubSpot contact (company unknown)'
            if find_duplicate(db,address,company,fields['contact_name'] or None):
                log.warning('New CRM contact conflicts with an existing lead; use manual reconciliation'); continue
            try:
                body=LeadCreate(company_name=company,email=address,contact_name=fields['contact_name'] or None,
                                phone=fields['phone'] or None,source='HubSpot')
            except ValueError: continue
            lead=Lead(**body.model_dump(mode='json')); db.add(lead); db.flush()
            db.add(BridgeState(portal=portal,key=identity(lead),lead_id=lead.lead_id,record_id=rid,
                               data={'local':local_fields(lead),'remote':fields}))
            log.info('Lead %s: new inbound contact imported',lead.lead_id)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['baseline','run'])
    parser.add_argument('--confirm-test-account',action='store_true',required=True)
    parser.add_argument('--interval',type=int,default=15)
    args=parser.parse_args(); settings.validate(); portal=settings.allowed_portal
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    engine=get_engine(); BridgeState.__table__.create(engine,checkfirst=True)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    if args.mode=='baseline':
        with CRM() as db:
            if db.scalar(select(Job.id).where(Job.portal_id==portal,Job.action=='scan',Job.status=='pending').limit(1)):
                parser.error('A CRM scan is pending; complete reconciliation before taking the baseline')
        rows,_=crm_snapshot(portal)
        with factory.begin() as db: baseline(db,portal,rows)
        print('Baseline saved. Existing leads and cached contacts excluded.'); return
    with factory() as db:
        if not db.get(BridgeState,(portal,'baseline')): parser.error('Run baseline first')
    log.info('Automatic lead bridge started; only new records and bridge-linked updates')
    while True:
        try: cycle(factory,portal)
        except Exception as exc: log.warning('Bridge cycle failed: %s',type(exc).__name__)
        time.sleep(max(10,args.interval))


if __name__=='__main__': main()
