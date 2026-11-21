"""Keep the exact task and input sent to GeekExecutor."""
from alembic import op
import sqlalchemy as sa

revision = "0008_battle_executions"
down_revision = "0007_surrender"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("battle_executions", sa.Column("id", sa.Uuid(), primary_key=True),
                    sa.Column("practice", sa.Boolean(), nullable=False), sa.Column("snapshot", sa.JSON(), nullable=False))
    op.create_table("battle_execution_artifacts", sa.Column("digest", sa.String(64), primary_key=True),
                    sa.Column("content", sa.LargeBinary(), nullable=False))


def downgrade():
    op.drop_table("battle_execution_artifacts")
    op.drop_table("battle_executions")
