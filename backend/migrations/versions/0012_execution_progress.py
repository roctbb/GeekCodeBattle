"""Persist the latest authenticated Executor progress event."""
from alembic import op
import sqlalchemy as sa

revision = '0012_execution_progress'
down_revision = '0011_cooperative_adaptation'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('battle_executions', sa.Column('progress', sa.JSON(), nullable=True))


def downgrade():
    op.drop_column('battle_executions', 'progress')
