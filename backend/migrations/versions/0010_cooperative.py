"""Cooperative colony defence, persistent simulation and one reward per solved task."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0010_cooperative'
down_revision = '0009_fair_mode'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('battles', sa.Column('mode', sa.Text(), nullable=False, server_default='duel'))
    op.add_column('battles', sa.Column('duration_seconds', sa.Integer(), nullable=False, server_default='1800'))
    uid = postgresql.UUID(as_uuid=True)
    op.create_table('cooperative_games',
        sa.Column('battle_id', uid, sa.ForeignKey('battles.id'), primary_key=True),
        sa.Column('room_id', uid, sa.ForeignKey('rooms.id'), nullable=False, unique=True),
        sa.Column('world', sa.JSON(), nullable=False),
        sa.Column('last_tick_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('cooperative_rewards',
        sa.Column('id', uid, primary_key=True),
        sa.Column('battle_id', uid, sa.ForeignKey('battles.id'), nullable=False),
        sa.Column('student_id', uid, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('task_id', uid, sa.ForeignKey('tasks.id'), nullable=False),
        sa.Column('level', sa.Integer(), nullable=False),
        sa.Column('tower_type', sa.Text()), sa.Column('x', sa.Integer()), sa.Column('y', sa.Integer()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('placed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('battle_id', 'student_id', 'task_id', name='uq_coop_reward_solution'),
        sa.UniqueConstraint('battle_id', 'x', 'y', name='uq_coop_tower_cell'),
        sa.CheckConstraint('level between 1 and 3', name='ck_coop_tower_level'))


def downgrade():
    op.drop_table('cooperative_rewards')
    op.drop_table('cooperative_games')
    op.drop_column('battles', 'duration_seconds')
    op.drop_column('battles', 'mode')
