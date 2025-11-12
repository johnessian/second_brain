"""add marked_for_deletion flag

Revision ID: b7c3d4e5f6a7
Revises: 0a62efa8a0b6
Create Date: 2025-11-11 21:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7c3d4e5f6a7'
down_revision = '0a62efa8a0b6'
branch_labels = None
depends_on = None


def upgrade():
    # Add marked_for_deletion column to transcription_queue table
    op.add_column('transcription_queue',
        sa.Column('marked_for_deletion', sa.Boolean(), nullable=False, server_default='0'))


def downgrade():
    # Remove marked_for_deletion column
    op.drop_column('transcription_queue', 'marked_for_deletion')
