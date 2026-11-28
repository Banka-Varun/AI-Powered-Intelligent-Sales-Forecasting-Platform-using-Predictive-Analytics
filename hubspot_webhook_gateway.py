"""Expose only the signed HubSpot webhook receiver, not the SalesGenie API."""
from fastapi import FastAPI
from app.api.hubspot_routes import webhooks

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_api_route('/api/hubspot/webhooks', webhooks, methods=['POST'], status_code=202)
