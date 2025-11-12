"""add_transcription_queue_table

Revision ID: 0a62efa8a0b6
Revises: 49b21dcbb7d6
Create Date: 2025-11-10 21:30:06.128405

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0a62efa8a0b6'
down_revision: Union[str, None] = '49b21dcbb7d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'transcription_queue',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('conversation_id', sa.Integer(), nullable=True),
        sa.Column('upload_method', sa.String(), nullable=False),
        sa.Column('original_filename', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=True),
        sa.Column('source_url', sa.String(), nullable=True),
        sa.Column('language', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='pending'),
        sa.Column('current_stage', sa.String(), nullable=True),
        sa.Column('progress_percent', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_transcription_queue_id'), 'transcription_queue', ['id'], unique=False)
    op.create_index(op.f('ix_transcription_queue_conversation_id'), 'transcription_queue', ['conversation_id'], unique=False)
    op.create_index(op.f('ix_transcription_queue_status'), 'transcription_queue', ['status'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_transcription_queue_status'), table_name='transcription_queue')
    op.drop_index(op.f('ix_transcription_queue_conversation_id'), table_name='transcription_queue')
    op.drop_index(op.f('ix_transcription_queue_id'), table_name='transcription_queue')
    op.drop_table('transcription_queue')
