"""Generate the project webhook component; never write .env or credentials."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from app.integrations.hubspot.mapper import FIELDS


def manifest(url):
    u = urlsplit(url)
    if u.scheme != 'https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path != '/api/hubspot/webhooks' or u.hostname in ('localhost', '127.0.0.1', 'example.invalid'):
        raise ValueError('Use the exact approved public HTTPS webhook URL ending /api/hubspot/webhooks')
    subs = []
    for kind, fields in FIELDS.items():
        obj = {'contacts': 'contact', 'companies': 'company', 'deals': 'deal'}[kind]
        subs.append({'subscriptionType': obj + '.creation', 'active': True})
        subs.extend({'subscriptionType': obj + '.propertyChange', 'propertyName': name, 'active': True} for name in fields)
    return {'uid': 'salesgenie_webhooks', 'type': 'webhooks', 'config': {'settings': {'targetUrl': url, 'maxConcurrentRequests': 6}, 'subscriptions': {'crmObjects': [], 'legacyCrmObjects': subs, 'hubEvents': []}}}


def main():
    if not Path('hsproject.json').is_file() or not Path('src/app/app-hsmeta.json').is_file():
        raise SystemExit('Run from the existing SalesGenie_AI HubSpot project root.')
    url = input('Approved public HTTPS webhook URL: ').strip()
    data = manifest(url)
    folder = Path('src/app/webhooks')
    dest = folder / 'salesgenie-webhooks-hsmeta.json'
    if folder.exists() and list(folder.glob('*-hsmeta.json')):
        raise SystemExit('Existing webhook configuration found. Review it manually; nothing overwritten.')
    folder.mkdir(parents=True, exist_ok=True)
    with dest.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
    print('Created', dest, 'with', len(data['config']['subscriptions']['legacyCrmObjects']), 'subscriptions.')
    print('Set HUBSPOT_WEBHOOK_URL in the existing .env to this same URL before starting the gateway.')

if __name__ == '__main__':
    main()
