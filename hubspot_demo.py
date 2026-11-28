"""Standalone FastAPI app. Do not overwrite the existing SalesGenie main.py."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.hubspot_routes import router
from app.integrations.hubspot.models import init_db

@asynccontextmanager
async def lifespan(app):
    init_db(); yield

app=FastAPI(title='SalesGenie AI - HubSpot Sync',lifespan=lifespan)
app.include_router(router)
