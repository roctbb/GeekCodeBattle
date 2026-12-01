"""Persist pending Guard cancellation and fair Executor delivery retries."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0017_guard_admission_recovery'
down_revision = '0016_execution_artifact_gc'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('battle_guard_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('battle_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('battles.id'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('proof_ids', sa.JSON(), nullable=False),
        sa.Column('released', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_battle_guard_attempts_battle_id', 'battle_guard_attempts', ['battle_id'])
    op.add_column('battle_executions', sa.Column('next_dispatch_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('battle_executions', sa.Column('dispatch_attempts', sa.Integer(), nullable=False, server_default='0'))


def downgrade():
    op.drop_column('battle_executions', 'dispatch_attempts')
    op.drop_column('battle_executions', 'next_dispatch_at')
    op.drop_table('battle_guard_attempts')
