"""Print subscription checklist (not a deployable project manifest)."""
from app.integrations.hubspot.mapper import FIELDS
for kind,fields in FIELDS.items():
    singular={'contacts':'contact','companies':'company','deals':'deal'}[kind]
    for event in ('creation','deletion','restore'):
        print(f'{singular}.{event}')
    for name in fields:
        print(f'{singular}.propertyChange: {name}')
