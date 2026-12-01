"""Keep post-defeat submissions separate from combat across a revival."""
from alembic import op
import sqlalchemy as sa

revision = '0018_cooperative_practice'
down_revision = '0017_guard_admission_recovery'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('submissions', sa.Column('cooperative_practice', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column('submissions', 'cooperative_practice')
