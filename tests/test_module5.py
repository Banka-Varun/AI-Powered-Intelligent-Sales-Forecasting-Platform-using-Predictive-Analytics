"""Tests run against the project's existing tests/conftest.py fixtures."""
from app.config import Settings, get_settings
from app.main import app
from app.services import conversation_service


def test_summary_rule_based_and_persistence(client, created, monkeypatch):
    monkeypatch.setattr(conversation_service, 'get_settings', lambda: Settings(groq_api_key=''))
    lead_id = created['lead_id']
    r = client.post('/api/conversations/summarize', json={
        'lead_id': lead_id, 'meeting_type': 'Discovery Call', 'save': True,
        'transcript': 'Customer is worried about setup. I will send a demo on Friday.'})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['engine'] == 'rule_based'
    assert data['saved'] is True and data['interaction_id']
    assert data['customer_concerns']
    assert data['action_items'][0]['assignee'] is None
    listed = client.get('/api/interactions', params={'lead_id': lead_id})
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]['interaction_id'] == data['interaction_id']


def test_no_fake_record_for_missing_lead(client):
    r = client.post('/api/conversations/summarize', json={
        'lead_id': 99999, 'save': True, 'transcript': 'Discussed integration and follow up next week.'})
    assert r.status_code == 404


def test_activity_create_and_list(client, created):
    lead_id = created['lead_id']
    r = client.post(f'/api/crm/activities/{lead_id}', json={
        'kind': 'task', 'subject': 'Send proposal', 'due_date': '2026-12-10'})
    assert r.status_code == 201, r.text
    assert client.get(f'/api/crm/activities/{lead_id}').json()[0]['subject'] == 'Send proposal'


def test_no_activity_remote_push_without_lead_sync(client, created):
    r = client.post(f'/api/crm/activities/{created["lead_id"]}', json={
        'kind': 'note', 'subject': 'Customer requested pricing'})
    assert r.status_code == 201
    aid = r.json()['activity_id']
    response = client.post(f'/api/crm/activities/{aid}/sync/hubspot', json={'dry_run': True})
    assert response.status_code == 409


def test_stage_mapping_exposed(client):
    mapping = client.get('/api/crm/deal-stages')
    assert mapping.status_code == 200
    assert mapping.json()['mapping']['hubspot']['Qualified'] == 'salesqualifiedlead'



def test_live_stage_requires_server_enablement(client, created, monkeypatch):
    from app.config import Settings
    from app.routers import module5

    # Disable live CRM synchronization only for this test.
    monkeypatch.setattr(
        module5,
        "get_settings",
        lambda: Settings(crm_live_sync_enabled=False)
    )

    r = client.post(
        f'/api/crm/deal-stages/{created["lead_id"]}/sync/salesforce',
        json={
            'dry_run': False,
            'confirm_live': True
        }
    )

    assert r.status_code == 503, r.text


def test_empty_transcript_rejected(client):
    r = client.post('/api/conversations/summarize', json={'transcript': ''})
    assert r.status_code == 422
