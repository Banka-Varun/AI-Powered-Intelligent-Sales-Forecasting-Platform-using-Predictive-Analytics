SalesGenie AI — Module 5 Streamlit frontend
==========================================
This page is for the existing FastAPI backend (not a separate backend or ML model).

Installation on Windows (from SalesGenie_AI project root):
1. Keep your existing frontend/Home.py and existing frontend/pages files.
2. Copy 05_Module_5_CRM_Conversation.py into frontend/pages/.
3. Ensure requests and streamlit are installed in the activated .venv.
4. Run migrations first if necessary: python -m alembic upgrade head
5. Start backend in terminal 1: python -m uvicorn app.main:app --reload
6. Start frontend in terminal 2: python -m streamlit run frontend/Home.py
7. In the Streamlit sidebar select Module 5 and test Lead ID 1.

Recommended order for mentor:
- Backend health
- Conversation summary with save checked
- Load interaction history
- Create and list local activities
- View Salesforce/HubSpot field mapping and lead preview
- Run lead dry-run, then examine logs (admin key required)
- If configured in CRM test environment and explicitly authorized, run live sync
- Verify returned remote ID by opening the actual Salesforce or HubSpot record
- Stage/activity live sync require a previously successfully synced lead/contact

WARNING: Dry-run is NOT a real CRM write. Real CRM writes need a safe sandbox/test
account, provider credentials, backend live-enabled setting, admin key and confirmation.
Do not share secrets, .env files, or screenshots displaying credentials.

No existing backend files need to be changed to try this page.
The page was syntax-checked but has not been end-to-end exercised against
your exact local running backend.
