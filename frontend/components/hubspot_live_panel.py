"""Local-only HubSpot panel for the existing Module 5 Streamlit page."""
import requests
import streamlit as st


def render_hubspot_sync():
    st.divider()
    st.subheader('HubSpot OAuth synchronization')
    st.caption('Local test account only. Import and export are explicit actions; the worker updates the CRM cache automatically, not the original lead database.')
    BASE = 'http://127.0.0.1:8000'
    configured = st.session_state.get('m5_base_url', BASE).strip().rstrip('/')
    if configured not in (BASE, 'http://localhost:8000'):
        st.info('Set FastAPI base URL to http://127.0.0.1:8000 in the sidebar for local testing.')
        return
    key = st.session_state.get('m5_admin_key', '')
    if not key:
        st.info('Enter the CRM admin key in the existing sidebar.')
        return

    def request(method, path, **kwargs):
        response = requests.request(method, BASE + path, headers={'X-CRM-Admin-Key': key} if path.startswith('/api/hubspot/') else {}, timeout=20, allow_redirects=False, **kwargs)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f'{method} {path}: HTTP {response.status_code}. Check local backend logs for details.')
        return response.json()


    def email_key(value):
        return str(value or '').strip().casefold()


    def all_leads():
        results = []
        for page in range(1, 101):
            data = request('GET', '/api/leads', params={'page': page, 'page_size': 100})
            results.extend(data['items'])
            if len(results) >= data['total']:
                return results
            if not data['items']:
                raise RuntimeError('Lead pagination returned incomplete results.')
        raise RuntimeError('Too many leads for this local demo; no write performed.')


    def all_records(kind):
        results = []
        for offset in range(0, 50000, 500):
            batch = request('GET', f'/api/hubspot/records/{kind}', params={'limit': 500, 'offset': offset})
            results.extend(batch)
            if len(batch) < 500:
                return results
        raise RuntimeError('Too many CRM records for this local demo; no write performed.')


    def matching_email(rows, email, extract):
        return [row for row in rows if email_key(extract(row)) == email_key(email)] if email_key(email) else []


    def contact_label(row):
        p = row['properties']
        return f"{p.get('firstname','')} {p.get('lastname','')} | {p.get('email','')} | {row['local_id']}"


    def lead_label(row):
        return f"#{row['lead_id']} | {row.get('company_name','')} | {row.get('email','')}"


    if st.button('Refresh dashboard'):
        st.rerun()
    try:
        status = request('GET', '/api/hubspot/status')
        if not status.get('connected'):
            st.warning('HubSpot is not connected. Authorize the existing app through Swagger first.')
            return
        leads = all_leads()
        contacts = all_records('contacts')
    except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
        st.error(f'Could not load local backend: {exc}')
        return

    st.success('HubSpot connection found. Check job results for actual delivery.')
    c1,c2,c3 = st.columns(3)
    c1.metric('SalesGenie leads',len(leads))
    c2.metric('Active CRM contacts',sum(not r['archived'] for r in contacts))
    c3.metric('Failed sync jobs',status.get('jobs',{}).get('failed',0))
    st.caption(f"Portal: {status.get('portal_id','')} | Job counts: {status.get('jobs',{})}")
    allow = st.checkbox('I confirm this is my authorized CRM test account and I want to enable selected record writes.')
    t_in,t_out,t_other,t_jobs = st.tabs(['HubSpot → SalesGenie','SalesGenie → HubSpot','Companies & deals','Sync jobs'])

    with t_in:
        st.subheader('Import or refresh one HubSpot contact')
        active = [r for r in contacts if not r['archived'] and r.get('hubspot_id') and not r['pending_fields'] and email_key(r['properties'].get('email'))]
        if not active:
            st.info('No confirmed, active contacts with email available.')
        else:
            st.dataframe([{'Name':' '.join(str(r['properties'].get(k) or '') for k in ('firstname','lastname')).strip(),'Email':r['properties'].get('email'),'HubSpot ID':r.get('hubspot_id')} for r in active],hide_index=True)
            selected = st.selectbox('Contact to import',active,format_func=contact_label)
            props = selected['properties']
            matches = matching_email(leads,props.get('email'),lambda r:r.get('email'))
            if len(matches)>1:
                st.error('Multiple SalesGenie leads match this email. Resolve duplicates manually before importing.')
            else:
                company = st.text_input('Company name (required for a new lead)',value=matches[0]['company_name'] if matches else '',disabled=bool(matches),key=f"hs_company_{selected['local_id']}")
                st.caption('Existing matches are updated only for nonempty contact name and phone. Company, stage, score, notes and other fields are preserved.')
                if st.button('Update matched lead' if matches else 'Import as new lead',disabled=not allow or (not matches and not company.strip())):
                    try:
                        fresh_contacts = all_records('contacts')
                        current = next((r for r in fresh_contacts if r['local_id']==selected['local_id']),None)
                        if current is None or current['archived'] or current['pending_fields'] or not current.get('hubspot_id') or email_key(current['properties'].get('email'))!=email_key(props.get('email')):
                            raise RuntimeError('Contact changed or is not confirmed. Refresh and choose it again.')
                        p = current['properties']; email = str(p['email']).strip()
                        current_matches = matching_email(all_leads(),email,lambda r:r.get('email'))
                        if len(current_matches)>1 or [r['lead_id'] for r in current_matches]!=[r['lead_id'] for r in matches]:
                            raise RuntimeError('Lead matches changed. Refresh before proceeding.')
                        name = ' '.join(str(p.get(k) or '').strip() for k in ('firstname','lastname')).strip()
                        fields = {k:v for k,v in {'contact_name':name,'phone':p.get('phone')}.items() if v}
                        if current_matches:
                            if fields:
                                request('PATCH',f"/api/leads/{current_matches[0]['lead_id']}",json=fields)
                            st.success('Existing local lead refreshed; no new lead created.')
                        else:
                            request('POST','/api/leads',json={'company_name':company.strip(),'email':email,'source':'HubSpot','lead_status':'New','engagement_score':0,**fields})
                            st.success('Lead imported. Open the original Lead Management page using the local backend.')
                    except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
                        st.error(str(exc))

    with t_out:
        st.subheader('Queue one existing SalesGenie lead for HubSpot')
        eligible = [r for r in leads if email_key(r.get('email'))]
        if not eligible:
            st.info('Create a lead with an email in Lead Management first.')
        else:
            lead = st.selectbox('Lead to send',eligible,format_func=lead_label)
            st.caption('Matches existing CRM contacts by email, reuses their existing sync ID, and uses a stable local lead ID for new contacts. Blank fields are not sent.')
            name = str(lead.get('contact_name') or '').strip().split(maxsplit=1)
            first = st.text_input('HubSpot first name',value=name[0] if name else '',key=f"hs_first_{lead['lead_id']}")
            last = st.text_input('HubSpot last name',value=name[1] if len(name)>1 else '',key=f"hs_last_{lead['lead_id']}")
            if st.button('Queue contact synchronization',disabled=not allow):
                try:
                    current = request('GET',f"/api/leads/{lead['lead_id']}")
                    email = str(current.get('email') or '').strip()
                    if not email or email_key(email)!=email_key(lead.get('email')) or current.get('contact_name')!=lead.get('contact_name'):
                        raise RuntimeError('Lead changed. Refresh before sending.')
                    if len(matching_email(all_leads(),email,lambda r:r.get('email')))!=1:
                        raise RuntimeError('Lead email is ambiguous; resolve duplicates first.')
                    fresh = all_records('contacts')
                    stable_id = f"sg-lead-{lead['lead_id']}"
                    matches = matching_email(fresh,email,lambda r:r['properties'].get('email'))
                    stable = next((r for r in fresh if r['local_id']==stable_id),None)
                    if len(matches)>1 or (matches and matches[0]['archived']) or (stable and (not matches or stable['local_id']!=matches[0]['local_id'])):
                        raise RuntimeError('Conflicting or archived CRM identity; resolve manually. No write queued.')
                    target = matches[0] if matches else None
                    if target and target['pending_fields']:
                        raise RuntimeError('This contact has pending changes. Check jobs before sending again.')
                    local_id = target['local_id'] if target else stable_id
                    fields = {k:v for k,v in {'email':email,'firstname':first.strip(),'lastname':last.strip(),'phone':current.get('phone')}.items() if v}
                    result = request('PUT',f'/api/hubspot/records/contacts/{local_id}',json={'properties':fields})
                    if result.get('status')=='queued':
                        st.success(f"Queued job {result.get('job_id')}. This is not yet a confirmed HubSpot write.")
                    else:
                        st.info(f"Backend returned {result.get('status')}. Check jobs and HubSpot.")
                except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
                    st.error(str(exc))

    with t_other:
        kind = st.radio('CRM object',['companies','deals'],horizontal=True)
        if st.button('Load records'):
            try:
                rows = all_records(kind)
                st.dataframe([{'Local ID':r['local_id'],'HubSpot ID':r.get('hubspot_id'),'Archived':r['archived'],**r['properties']} for r in rows],hide_index=True)
            except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
                st.error(str(exc))
        st.caption('Read-only here; company/deal mapping to SalesGenie business models has not been implemented.')

    with t_jobs:
        if st.button('Queue HubSpot reconciliation',disabled=not allow):
            try:
                request('POST','/api/hubspot/reconcile')
                st.info('Reconciliation queued. Worker must be running.')
            except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
                st.error(str(exc))
        try:
            st.dataframe(request('GET','/api/hubspot/jobs',params={'limit':50}),hide_index=True)
        except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
            st.error(str(exc))
        st.caption('A done job and the corresponding HubSpot record are stronger evidence than HTTP 202 alone.')
