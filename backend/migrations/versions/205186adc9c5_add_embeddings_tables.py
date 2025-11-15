"""add_embeddings_tables

Revision ID: 205186adc9c5
Revises: b7c3d4e5f6a7
Create Date: 2025-11-15 23:42:51.920172

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '205186adc9c5'
down_revision: Union[str, None] = 'b7c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Upgrade schema - Add embedding tables for HybridRAG Phase 2.

    Creates two tables:
    - conversation_embeddings: Store conversation-level embeddings
    - segment_embeddings: Store segment-level embeddings for fine-grained search
    """
    # Create conversation_embeddings table
    op.create_table(
        'conversation_embeddings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('conversation_id', sa.Integer(), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('embedding_model', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create segment_embeddings table
    op.create_table(
        'segment_embeddings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('segment_id', sa.Integer(), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('embedding_model', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['segment_id'], ['transcript_segments.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Add indexes for performance
    op.create_index('ix_conversation_embeddings_conversation_id', 'conversation_embeddings', ['conversation_id'])
    op.create_index('ix_segment_embeddings_segment_id', 'segment_embeddings', ['segment_id'])


def downgrade() -> None:
    """
    Downgrade schema - Remove embedding tables.

    This is a safe rollback that removes the embedding tables without
    affecting existing conversation or segment data.
    """
    # Drop indexes first
    op.drop_index('ix_segment_embeddings_segment_id', table_name='segment_embeddings')
    op.drop_index('ix_conversation_embeddings_conversation_id', table_name='conversation_embeddings')

    # Drop tables
    op.drop_table('segment_embeddings')
    op.drop_table('conversation_embeddings')
