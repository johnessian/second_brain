"""add_error_log_columns_for_phase12

Revision ID: 00d04dfbb112
Revises: 34ad2d530abc
Create Date: 2025-11-19 20:17:54.915534

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '00d04dfbb112'
down_revision: Union[str, None] = '34ad2d530abc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Upgrade schema - Add status_code and error_fingerprint columns to error_logs table.

    Phase 12: Test Infrastructure Improvements
    - Add status_code column for HTTP status code tracking (400, 404, 500, etc.)
    - Add error_fingerprint column for error deduplication (MD5 hash)
    """
    # Add status_code column
    op.add_column(
        'error_logs',
        sa.Column('status_code', sa.Integer(), nullable=True)
    )

    # Add error_fingerprint column
    op.add_column(
        'error_logs',
        sa.Column('error_fingerprint', sa.String(length=32), nullable=True)
    )

    # Add indexes for performance
    op.create_index('ix_error_logs_status_code', 'error_logs', ['status_code'])
    op.create_index('ix_error_logs_error_fingerprint', 'error_logs', ['error_fingerprint'])


def downgrade() -> None:
    """
    Downgrade schema - Remove status_code and error_fingerprint columns.
    """
    # Remove indexes
    op.drop_index('ix_error_logs_error_fingerprint', table_name='error_logs')
    op.drop_index('ix_error_logs_status_code', table_name='error_logs')

    # Remove columns
    op.drop_column('error_logs', 'error_fingerprint')
    op.drop_column('error_logs', 'status_code')
