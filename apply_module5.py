"""Apply Module-5 overlay safely to an existing checkout on a feature branch.

Use: python apply_module5.py /path/to/project
"""
from pathlib import Path
import shutil
import sys

src = Path(__file__).resolve().parent
if len(sys.argv) != 2:
    raise SystemExit('Usage: python apply_module5.py /path/to/project')
root = Path(sys.argv[1]).resolve()
if not (root / 'app' / 'config.py').is_file() or not (root / 'app' / 'main.py').is_file():
    raise SystemExit('Expected existing project checkout with app/config.py and app/main.py')

config_path = root / 'app/config.py'
config = config_path.read_text()
anchor = '    max_csv_bytes: int = 5_000_000\n'
settings = '''    crm_live_sync_enabled: bool = False
    crm_admin_key: str = ''
    hubspot_access_token: str = ''
    salesforce_access_token: str = ''
    salesforce_instance_url: str = ''
'''
if 'crm_live_sync_enabled' not in config:
    if anchor not in config:
        raise SystemExit('Unexpected app/config.py layout: aborting without edits')
    config = config.replace(anchor, anchor + settings)

init_path = root / 'app/models/__init__.py'
init = init_path.read_text()
if 'from app.models.crm_sync_log import CRMSyncLog' not in init:
    init += '\nfrom app.models.crm_sync_log import CRMSyncLog\n'
    init += "__all__.append('CRMSyncLog')\n"

for relative in ('app/schemas/crm.py', 'app/services/crm_service.py',
                 'app/models/crm_sync_log.py', 'app/routers/crm.py',
                 'migrations/versions/0002_crm_sync_logs.py', 'tests/test_crm_logging.py'):
    dest = root / relative
    if dest.exists() and relative != 'app/routers/crm.py':
        raise SystemExit(f'File already exists, refusing to overwrite: {dest}')
# Apply only after all preflight checks complete.
for relative in ('app/schemas/crm.py', 'app/services/crm_service.py',
                 'app/models/crm_sync_log.py', 'app/routers/crm.py',
                 'migrations/versions/0002_crm_sync_logs.py', 'tests/test_crm_logging.py'):
    dest = root / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / relative, dest)
config_path.write_text(config)
init_path.write_text(init)
print('Module 5 files applied. Next: alembic upgrade head; pytest tests/test_crm.py -q')
