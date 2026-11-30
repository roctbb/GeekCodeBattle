"""Server-side task timing and adaptive cooperative waves."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0011_cooperative_adaptation'
down_revision = '0010_cooperative'
branch_labels = None
depends_on = None


def upgrade():
    uid = postgresql.UUID(as_uuid=True)
    op.create_table('cooperative_study_focus',
        sa.Column('battle_id', uid, sa.ForeignKey('battles.id'), primary_key=True),
        sa.Column('student_id', uid, sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('match_id', uid, sa.ForeignKey('matches.id')),
        sa.Column('client_id', sa.String(36)),
        sa.Column('sequence', sa.Integer(), nullable=False),
        sa.Column('accounted_clock', sa.Float(), nullable=False),
        sa.Column('accounted_at', sa.DateTime(timezone=True)),
        sa.Column('last_seen_at', sa.DateTime(timezone=True)))
    op.create_table('cooperative_task_study',
        sa.Column('match_id', uid, sa.ForeignKey('matches.id'), primary_key=True),
        sa.Column('student_id', uid, sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('active_seconds', sa.Float(), nullable=False),
        sa.Column('complete_history', sa.Boolean(), nullable=False),
        sa.Column('pending_submission_id', uid, sa.ForeignKey('submissions.id')),
        sa.Column('sample_submission_id', uid, sa.ForeignKey('submissions.id')),
        sa.Column('accepted_seconds', sa.Float()),
        sa.Column('accepted_submitted_at', sa.DateTime(timezone=True)))
    op.create_table('cooperative_submission_timing',
        sa.Column('submission_id', uid, sa.ForeignKey('submissions.id'), primary_key=True),
        sa.Column('active_seconds', sa.Float()))


def downgrade():
    op.drop_table('cooperative_submission_timing')
    op.drop_table('cooperative_task_study')
    op.drop_table('cooperative_study_focus')
