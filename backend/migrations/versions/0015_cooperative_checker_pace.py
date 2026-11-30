"""Private checker latency samples, separate from pure task-solving time."""
from alembic import op
import sqlalchemy as sa

revision = '0015_cooperative_checker_pace'
down_revision = '0014_execution_delivery'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('cooperative_games', sa.Column('checker_delays', sa.JSON(), nullable=True))
    op.add_column('cooperative_submission_timing', sa.Column('game_clock', sa.Float(), nullable=True))


def downgrade():
    op.drop_column('cooperative_submission_timing', 'game_clock')
    op.drop_column('cooperative_games', 'checker_delays')
