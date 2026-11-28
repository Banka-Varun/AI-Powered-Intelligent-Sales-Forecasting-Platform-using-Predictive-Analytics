"""Apply Milestone 3 backend patch from the existing SalesGenie project root.
Run: python PATH_TO_UNZIPPED_PATCH/apply_upgrade.py
"""
from pathlib import Path
from shutil import copy2
import sys

patch_root = Path(__file__).resolve().parent
root = Path.cwd().resolve()
if not (root / 'app' / 'main.py').exists() or not (root / 'alembic.ini').exists():
    sys.exit('ERROR: Run from your existing SalesGenie AI project root (app/main.py required).')

for rel in [
    'app/models/sales_interaction.py', 'app/schemas/module5.py',
    'app/services/conversation_service.py', 'app/routers/module5.py',
    'migrations/versions/0003_module5_interactions_activities.py',
    'tests/test_module5.py',
]:
    destination = root / rel
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        sys.exit(f'ERROR: {rel} already exists. Refusing to overwrite; review changes manually.')
    copy2(patch_root / rel, destination)
    print('Created', rel)


def modify(rel, before, after):
    path = root / rel
    text = path.read_text(encoding='utf-8')
    if after in text:
        print('Already updated', rel)
        return
    if before not in text:
        sys.exit(f'ERROR: Expected anchor missing in {rel}; please modify manually.')
    path.with_suffix(path.suffix + '.m3_backup').write_text(text, encoding='utf-8')
    path.write_text(text.replace(before, after, 1), encoding='utf-8')
    print('Updated', rel)


modify('app/main.py',
       'from app.routers import leads, intelligence, outreach, scoring, crm',
       'from app.routers import leads, intelligence, outreach, scoring, crm, module5')
modify('app/main.py',
       '    app.include_router(crm.router)',
       '    app.include_router(crm.router)\n    app.include_router(module5.router)')
modify('app/models/__init__.py',
       "__all__ = ['Lead', 'CompanyInsight', 'LeadScore', 'OutreachCampaign']",
       "from app.models.crm_sync_log import CRMSyncLog\nfrom app.models.sales_interaction import SalesInteraction, CRMActivity\n__all__ = ['Lead', 'CompanyInsight', 'LeadScore', 'OutreachCampaign', 'CRMSyncLog', 'SalesInteraction', 'CRMActivity']")
modify('app/config.py',
       "    hubspot_access_token: str = ''",
       "    hubspot_access_token: str = ''\n    groq_api_key: str = ''\n    groq_model: str = 'openai/gpt-oss-20b'")
print('Patch installed. Run: python -m alembic upgrade head && python -m pytest -q')
