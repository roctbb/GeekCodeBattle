"""Conservative collection of source-only, unreferenced execution blobs."""
from alembic import op
import sqlalchemy as sa

revision = '0016_execution_artifact_gc'
down_revision = '0015_cooperative_checker_pace'
branch_labels = None
depends_on = None


def upgrade():
    # Legacy blobs have unknown provenance and remain protected.
    op.add_column('battle_execution_artifacts', sa.Column('source_only', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column('battle_execution_artifacts', 'source_only')
