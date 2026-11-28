from pathlib import Path
import ast
import shutil

page = Path('frontend/pages/05_CRM_Integration.py')
helper = Path('frontend/components/hubspot_live_panel.py')
if not page.is_file() or not helper.is_file():
    raise SystemExit('Run from SalesGenie_AI after extracting frontend/components/hubspot_live_panel.py.')
source = page.read_text(encoding='utf-8-sig')
import_line = 'from frontend.components.hubspot_live_panel import render_hubspot_sync'
call_line = '        render_hubspot_sync()'
if import_line in source and call_line in source:
    print('Module 5 panel already installed.')
    raise SystemExit(0)
if import_line in source or call_line in source:
    raise SystemExit('Partial patch detected; inspect the file manually. No changes made.')
anchor = 'with tabs[4]:'
if source.count(anchor) != 1 or source.count('import streamlit as st') != 1:
    raise SystemExit('Existing page differs from expected layout. No changes made.')
updated = source.replace('import streamlit as st', 'import streamlit as st\n' + import_line, 1)
updated = updated.replace(anchor, '    if provider == "hubspot":\n        render_hubspot_sync()\n\n' + anchor, 1)
ast.parse(helper.read_text(encoding='utf-8'))
ast.parse(updated)
backup = page.with_suffix('.py.before_hubspot.bak')
if backup.exists():
    raise SystemExit('Backup already exists; no changes made. Preserve it before retrying.')
shutil.copy2(page, backup)
page.write_text(updated, encoding='utf-8')
print('Module 5 updated successfully. Backup:', backup)
