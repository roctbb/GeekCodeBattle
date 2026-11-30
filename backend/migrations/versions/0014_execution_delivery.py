"""Persist executor delivery acknowledgements for restart-safe cooperative sends."""
from alembic import op
import sqlalchemy as sa

revision = '0014_execution_delivery'
down_revision = '0013_task_languages'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('battle_executions', sa.Column('dispatched_at', sa.DateTime(timezone=True), nullable=True))
    # Earlier records were already dispatched; do not replay historical attempts.
    op.execute('UPDATE battle_executions SET dispatched_at = CURRENT_TIMESTAMP')


def downgrade():
    op.drop_column('battle_executions', 'dispatched_at')
