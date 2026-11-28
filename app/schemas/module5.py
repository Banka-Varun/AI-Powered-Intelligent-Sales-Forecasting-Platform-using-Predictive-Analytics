"""Module 5 data contracts. Do not invent assignees, deadlines or customer facts."""
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class SummarizeRequest(BaseModel):
    lead_id: int | None = Field(default=None, ge=1)
    meeting_type: str = Field(default='Discovery Call', min_length=1, max_length=60)
    transcript: str = Field(min_length=10, max_length=50000)
    save: bool = False


class ActionItem(BaseModel):
    task: str
    assignee: str | None = None
    due_date: str | None = None


class SummaryResult(BaseModel):
    interaction_id: int | None = None
    lead_id: int | None = None
    meeting_type: str
    summary: str
    key_points: list[str]
    customer_concerns: list[str]
    action_items: list[ActionItem]
    next_steps: list[str]
    engine: Literal['groq', 'rule_based']
    saved: bool = False


class ActivityCreate(BaseModel):
    kind: Literal['call', 'meeting', 'task', 'note']
    subject: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    due_date: date | None = None


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    activity_id: int
    lead_id: int
    kind: str
    subject: str
    description: str | None
    due_date: str | None


class ActivitySyncRequest(BaseModel):
    dry_run: bool = True
    confirm_live: bool = False


class StageSyncRequest(BaseModel):
    dry_run: bool = True
    confirm_live: bool = False
