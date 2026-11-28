"""SalesGenie AI · Module 5 test console.

Place this file in frontend/pages/ and run: streamlit run frontend/Home.py
It calls the project's existing FastAPI endpoints; it does not replace backend code.
"""
from __future__ import annotations

import json
from typing import Any

import requests
import streamlit as st
from frontend.components.hubspot_live_panel import render_hubspot_sync

st.set_page_config(page_title="CRM", page_icon="🔗", layout="wide")

st.markdown("""
<style>
.block-container {max-width: 1250px; padding-top: 1.6rem}
.hero {background: linear-gradient(110deg,#102448,#1a5570); color:white;
       padding: 1.5rem 1.8rem; border-radius:16px; margin-bottom:1.1rem}
.hero h1 {color:white; margin:0; font-size:2rem}
.hero p {color:#dce7f4; margin:.45rem 0 0}
.small-note {color:#64748b; font-size:.9rem}
</style>
""", unsafe_allow_html=True)

st.markdown('''<div class="hero"><h1>SalesGenie AI · Module 5</h1>
<p>Conversation Intelligence &amp; Salesforce / HubSpot CRM validation</p></div>''', unsafe_allow_html=True)


def call_api(method: str, path: str, *, payload: dict | None = None,
             params: dict | None = None, admin: bool = False) -> tuple[int | None, Any]:
    """Return (status, decoded body). Never silently imply CRM writes succeeded."""
    base = st.session_state.get("m5_base_url", "http://127.0.0.1:8000").strip().rstrip("/")
    headers = {"Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if admin:
        key = st.session_state.get("m5_admin_key", "")
        if key:
            headers["X-CRM-Admin-Key"] = key
    try:
        resp = requests.request(method, f"{base}{path}", json=payload, params=params,
                                headers=headers, timeout=20, allow_redirects=False)
        try:
            data = resp.json()
        except ValueError:
            data = resp.text[:1800]
        return resp.status_code, data
    except requests.RequestException as ex:
        return None, {"error": "Cannot contact backend", "detail": str(ex)}


def show_result(status: int | None, data: Any, *, title: str = "API response") -> bool:
    ok = status is not None and 200 <= status < 300
    if ok:
        st.success(f"{title}: HTTP {status}")
    else:
        st.error(f"{title}: HTTP {status if status is not None else 'connection failed'}")
    with st.expander("Inspect full API response", expanded=not ok):
        st.json(data) if isinstance(data, (dict, list)) else st.code(str(data))
    if status == 409:
        st.info("HTTP 409 can mean you must complete a **successful live lead/contact sync** first. A dry-run does not create a remote CRM record ID.")
    if status == 503:
        st.info("Live CRM operations are disabled or the provider is not configured. Dry-run testing can continue.")
    if status == 403:
        st.info("Check the CRM admin key in the sidebar. Never put API keys in screenshots or project files.")
    return ok


def display_summary(data: dict):
    st.subheader("Generated summary")
    st.write(data.get("summary") or "No summary returned")
    engine = data.get("engine") or data.get("source") or "Not specified"
    c1, c2, c3 = st.columns(3)
    c1.metric("Processing mode", str(engine))
    c2.metric("Saved", "Yes" if data.get("saved") else "No")
    c3.metric("Interaction ID", str(data.get("interaction_id") or "—"))
    for key, label in [("key_points", "Key discussion points"),
                       ("customer_concerns", "Customer concerns"),
                       ("action_items", "Action items"), ("next_steps", "Next steps")]:
        with st.expander(label, expanded=(key == "action_items")):
            value = data.get(key, [])
            if isinstance(value, list) and value:
                for x in value:
                    if isinstance(x, dict):
                        st.write(f"• **{x.get('task', 'Action')}** — Owner: {x.get('assignee') or 'Not specified'}; Due: {x.get('due_date') or 'Not specified'}")
                    else:
                        st.write(f"• {x}")
            else:
                st.write(value or "Not mentioned")


with st.sidebar:
    st.header("Backend connection")
    st.text_input("FastAPI base URL", "http://127.0.0.1:8000", key="m5_base_url")
    st.number_input("Test Lead ID", min_value=1, value=1, step=1, key="m5_lead_id")
    st.selectbox("CRM provider", ["salesforce", "hubspot"], key="m5_provider")
    st.text_input("CRM admin key (for protected operations)", type="password", key="m5_admin_key",
                  help="Kept in Streamlit session memory; not written into your app files.")
    if st.button("Check backend health", use_container_width=True):
        code, body = call_api("GET", "/health")
        show_result(code, body, title="Health check")
    st.caption("Run Uvicorn separately on port 8000. Configure credentials in your backend .env, never in this page.")
    st.divider()
    st.info("**Safe default:** dry-run only. A dry-run proves payload generation, not that Salesforce/HubSpot received the record.")

lead_id = int(st.session_state["m5_lead_id"])
provider = st.session_state["m5_provider"]

tabs = st.tabs(["📞 Conversation", "📚 History", "🗒️ Activities", "🔗 CRM Mapping & Sync", "🛡️ Logs & Verification"])

with tabs[0]:
    st.header("Summarize a sales conversation")
    st.caption("Test transcript validation, action-item extraction, optional SQLite persistence and rule-based fallback.")
    with st.form("m5_summary"):
        meeting_type = st.selectbox("Meeting type", ["Discovery Call", "Follow-up", "Demo", "Negotiation", "Support Call"])
        sample = ("Customer: We need Salesforce CRM integration, but setup might be difficult. "
                  "Sales Rep: I will send a demo on Friday and follow up next week. "
                  "Customer: Please also send the pricing proposal.")
        transcript = st.text_area("Sales call transcript", value=sample, height=190,
                                  help="Type or paste the exact conversation you want to test.")
        save = st.checkbox("Save interaction to database", value=True)
        submitted = st.form_submit_button("Summarize & extract actions", type="primary")
    if submitted:
        payload = {"transcript": transcript, "meeting_type": meeting_type,
                   "lead_id": lead_id, "save": save}
        code, body = call_api("POST", "/api/conversations/summarize", payload=payload)
        if show_result(code, body, title="Conversation summarization") and isinstance(body, dict):
            display_summary(body)
            st.session_state["m5_last_summary"] = body
    st.caption("The model/service handles summarization. This page only submits requests and displays the backend result.")

with tabs[1]:
    st.header("Stored interactions")
    st.write(f"Showing saved interactions linked to **Lead ID {lead_id}**.")
    if st.button("Refresh interaction history", key="refresh_interactions"):
        code, body = call_api("GET", "/api/interactions", params={"lead_id": lead_id})
        if show_result(code, body, title="Interaction history") and isinstance(body, list):
            st.session_state["m5_interactions"] = body
    history = st.session_state.get("m5_interactions", [])
    if history:
        for item in history:
            with st.expander(f"#{item.get('interaction_id', '?')} · {item.get('meeting_type', 'Meeting')}"):
                display_summary(item)
    else:
        st.info("Click Refresh interaction history after saving a summary.")
    interaction_id = st.number_input("Retrieve an interaction by ID", min_value=1, value=1, step=1)
    if st.button("Get interaction details"):
        code, body = call_api("GET", f"/api/interactions/{int(interaction_id)}")
        if show_result(code, body, title="Interaction details") and isinstance(body, dict):
            display_summary(body)

with tabs[2]:
    st.header("CRM activity records")
    st.caption("Creating an activity here saves it locally. It does NOT automatically send it to the external CRM.")
    with st.form("m5_new_activity"):
        kind = st.selectbox("Activity kind", ["note", "call", "email", "meeting", "task"])
        subject = st.text_input("Subject", "Send proposal")
        description = st.text_area("Description", "Follow up after the discovery call")
        due = st.date_input("Due date", value=None)
        create = st.form_submit_button("Create local activity", type="primary")
    if create:
        payload = {"kind": kind, "subject": subject, "description": description}
        if due is not None:
            payload["due_date"] = due.isoformat()
        code, body = call_api("POST", f"/api/crm/activities/{lead_id}", payload=payload)
        if show_result(code, body, title="Create activity") and isinstance(body, dict):
            st.session_state["m5_last_activity_id"] = body.get("activity_id") or body.get("id")
    if st.button("Load activities for this lead"):
        code, body = call_api("GET", f"/api/crm/activities/{lead_id}")
        if show_result(code, body, title="Activity list") and isinstance(body, list):
            st.session_state["m5_activities"] = body
    if st.session_state.get("m5_activities"):
        st.dataframe(st.session_state["m5_activities"], use_container_width=True, hide_index=True)
    st.divider()
    st.subheader("Synchronize an activity to selected CRM")
    activity_id = st.number_input("Activity ID", min_value=1, value=int(st.session_state.get("m5_last_activity_id") or 1), step=1)
    st.write("Start with a **dry-run**; the backend requires a previously live-synchronized lead/contact for this action.")
    if st.button("Try activity sync (dry-run)"):
        code, body = call_api("POST", f"/api/crm/activities/{int(activity_id)}/sync/{provider}",
                              payload={"dry_run": True, "confirm_live": False})
        show_result(code, body, title="Activity sync preview")

with tabs[3]:
    st.header("CRM mapping & synchronization")
    st.caption(f"Selected provider: **{provider.upper()}** · Lead ID: **{lead_id}**")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("1. View field mappings", use_container_width=True):
            code, body = call_api("GET", f"/api/crm/mappings/{provider}")
            show_result(code, body, title="Field mappings")
    with c2:
        if st.button("2. Preview lead CRM payload", use_container_width=True):
            code, body = call_api("GET", f"/api/crm/preview/{provider}/{lead_id}")
            show_result(code, body, title="Lead payload preview")
    st.divider()
    st.subheader("3. Synchronize lead/contact")
    if st.button("Run SAFE lead sync (dry-run)", type="primary"):
        code, body = call_api("POST", f"/api/crm/sync/{provider}/{lead_id}",
                              payload={"dry_run": True, "confirm_live": False})
        if show_result(code, body, title="Dry-run lead sync") and isinstance(body, dict):
            st.session_state["m5_last_sync"] = body
        st.info("Status `dry_run` means no external request was sent. A CRM record will not appear in Salesforce/HubSpot yet.")
    st.divider()
    st.subheader("4. View lead-status mapping")
    if st.button("Show Salesforce & HubSpot status mapping"):
        code, body = call_api("GET", "/api/crm/deal-stages")
        if show_result(code, body, title="Lead status mapping") and isinstance(body, dict):
            st.warning("These mappings apply to Salesforce **Lead.Status** or HubSpot **Contact lifecycle stage** — not opportunity/deal pipeline stages.")
    if st.button("Try stage sync (dry-run)"):
        code, body = call_api("POST", f"/api/crm/deal-stages/{lead_id}/sync/{provider}",
                              payload={"dry_run": True, "confirm_live": False})
        show_result(code, body, title="Stage sync preview")
    st.divider()
    with st.expander("⚠️ Optional LIVE CRM verification — use only in a safe test account"):
        st.error("This can create or update real records in your connected Salesforce/HubSpot account. Do not run against customer or production data.")
        st.markdown("**Before enabling:** verify server `.env` configuration, valid provider token, allowed scopes, test lead, CRM admin key, and your mentor/team's approval.")
        st.caption("The backend determines whether live sync is allowed; this UI cannot enable it.")
        live_kind = st.selectbox("Live operation", ["Lead/contact", "CRM activity", "Lead status"])
        live_activity_id = st.number_input("Live activity ID (only if Activity selected)", min_value=1, value=1, step=1)
        acknowledge = st.checkbox("I am using a CRM sandbox/test account and understand this will write to it", key="m5_ack_live")
        confirm = st.text_input("Type LIVE SYNC to unlock the button", key="m5_confirm_phrase")
        ready = bool(acknowledge and confirm == "LIVE SYNC" and st.session_state.get("m5_admin_key"))
        if st.button("Execute LIVE CRM write", disabled=not ready, type="secondary"):
            if live_kind == "Lead/contact":
                path = f"/api/crm/sync/{provider}/{lead_id}"
            elif live_kind == "CRM activity":
                path = f"/api/crm/activities/{int(live_activity_id)}/sync/{provider}"
            else:
                path = f"/api/crm/deal-stages/{lead_id}/sync/{provider}"
            code, body = call_api("POST", path, payload={"dry_run": False, "confirm_live": True}, admin=True)
            if show_result(code, body, title="LIVE provider operation") and isinstance(body, dict):
                if body.get("status") == "synced":
                    st.success("Backend reports a provider-confirmed sync. Verify the actual CRM record ID in your CRM sandbox UI.")
                else:
                    st.warning("Request succeeded, but the backend did not report status=synced. Inspect the response.")

    if provider == "hubspot":
        render_hubspot_sync()

with tabs[4]:
    st.header("Sync logs & evaluation evidence")
    st.caption("CRM logs require a configured server-side admin key and the matching key entered in the sidebar.")
    if st.button("Read lead CRM sync logs", type="primary"):
        code, body = call_api("GET", f"/api/crm/logs/{lead_id}", admin=True)
        if show_result(code, body, title="Audit history") and isinstance(body, list):
            st.session_state["m5_logs"] = body
    logs = st.session_state.get("m5_logs", [])
    if logs:
        st.dataframe(logs, use_container_width=True, hide_index=True)
        st.download_button("Export log results as JSON", data=json.dumps(logs, indent=2, default=str),
                           file_name=f"salesgenie_m5_lead_{lead_id}_logs.json", mime="application/json")
    st.subheader("How to interpret results")
    st.table([
        {"Result": "HTTP 200 / status=dry_run", "Meaning": "Payload prepared; NOT written to external CRM"},
        {"Result": "HTTP 200 / status=synced", "Meaning": "Backend reports provider-confirmed write; inspect CRM UI/ID"},
        {"Result": "HTTP 403", "Meaning": "Admin key missing/incorrect or operation denied"},
        {"Result": "HTTP 503", "Meaning": "Live sync disabled or provider credentials unavailable"},
        {"Result": "HTTP 409", "Meaning": "Prerequisite or duplicate-write protection"},
        {"Result": "HTTP 422", "Meaning": "Invalid API request data"},
    ])
    st.markdown("**Suggested mentor demo:** Health check → Conversation summary → Saved history → Create/list activity → Provider mapping → Payload preview → Dry-run sync → Audit logs.")
    st.warning("A successful pytest run proves the automated checks passed; it does not establish a successful external CRM transaction without a verified live-write result.")
