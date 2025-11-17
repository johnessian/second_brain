"""add_metrics_tables

Revision ID: 34ad2d530abc
Revises: 205186adc9c5
Create Date: 2025-11-16 21:49:49.925564

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '34ad2d530abc'
down_revision: Union[str, None] = '205186adc9c5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Upgrade schema - Add metrics and observability tables for Phase 8.

    Creates three tables:
    - metric_events: Generic metric event storage (embeddings, searches, etc.)
    - api_usage: Track API usage and costs (OpenAI, HuggingFace)
    - error_logs: Store error logs with stack traces
    """
    # Create metric_events table
    op.create_table(
        'metric_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('event_name', sa.String(length=100), nullable=False),
        sa.Column('value', sa.Float(), nullable=True),
        sa.Column('event_metadata', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )

    # Create api_usage table
    op.create_table(
        'api_usage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('service', sa.String(length=50), nullable=False),
        sa.Column('endpoint', sa.String(length=100), nullable=True),
        sa.Column('tokens_used', sa.Integer(), nullable=True),
        sa.Column('cost_usd', sa.Numeric(precision=10, scale=6), nullable=True),
        sa.Column('request_metadata', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )

    # Create error_logs table
    op.create_table(
        'error_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('endpoint', sa.String(length=200), nullable=True),
        sa.Column('error_type', sa.String(length=100), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('stack_trace', sa.Text(), nullable=True),
        sa.Column('request_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )

    # Add indexes for performance
    op.create_index('ix_metric_events_event_type', 'metric_events', ['event_type'])
    op.create_index('ix_metric_events_created_at', 'metric_events', ['created_at'])
    op.create_index('ix_api_usage_service', 'api_usage', ['service'])
    op.create_index('ix_api_usage_created_at', 'api_usage', ['created_at'])
    op.create_index('ix_error_logs_error_type', 'error_logs', ['error_type'])
    op.create_index('ix_error_logs_created_at', 'error_logs', ['created_at'])


def downgrade() -> None:
    """
    Downgrade schema - Remove metrics tables.

    This is a safe rollback that removes the metrics tables without
    affecting existing conversation or embedding data.
    """
    # Drop indexes first
    op.drop_index('ix_error_logs_created_at', table_name='error_logs')
    op.drop_index('ix_error_logs_error_type', table_name='error_logs')
    op.drop_index('ix_api_usage_created_at', table_name='api_usage')
    op.drop_index('ix_api_usage_service', table_name='api_usage')
    op.drop_index('ix_metric_events_created_at', table_name='metric_events')
    op.drop_index('ix_metric_events_event_type', table_name='metric_events')

    # Drop tables
    op.drop_table('error_logs')
    op.drop_table('api_usage')
    op.drop_table('metric_events')
