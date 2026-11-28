"""Module 5 stored conversations and CRM activities.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('sales_interactions',
        sa.Column('interaction_id', sa.Integer(), primary_key=True),
        sa.Column('lead_id', sa.Integer(), sa.ForeignKey('leads.lead_id', ondelete='CASCADE'), nullable=False),
        sa.Column('meeting_type', sa.String(60), nullable=False),
        sa.Column('transcript', sa.Text(), nullable=False),
        sa.Column('summary_json', sa.Text(), nullable=False),
        sa.Column('engine', sa.String(40), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_sales_interactions_lead_id', 'sales_interactions', ['lead_id'])
    op.create_table('crm_activities',
        sa.Column('activity_id', sa.Integer(), primary_key=True),
        sa.Column('lead_id', sa.Integer(), sa.ForeignKey('leads.lead_id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(30), nullable=False),
        sa.Column('subject', sa.String(200), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('due_date', sa.String(10)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_crm_activities_lead_id', 'crm_activities', ['lead_id'])
    op.create_index('ix_crm_activities_lead_created', 'crm_activities', ['lead_id', 'created_at'])


def downgrade():
    op.drop_index('ix_crm_activities_lead_created', table_name='crm_activities')
    op.drop_index('ix_crm_activities_lead_id', table_name='crm_activities')
    op.drop_table('crm_activities')
    op.drop_index('ix_sales_interactions_lead_id', table_name='sales_interactions')
    op.drop_table('sales_interactions')
