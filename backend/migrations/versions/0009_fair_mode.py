"""Guard admission and device restrictions for fair battles."""
from alembic import op
import sqlalchemy as sa

revision = '0009_fair_mode'
down_revision = '0008_battle_executions'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('battles', sa.Column('fair_mode', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('battles', sa.Column('guard_room_id', sa.String(36)))
    op.add_column('battles', sa.Column('guard_actor_id', sa.Integer()))
    op.add_column('battles', sa.Column('guard_version', sa.Integer(), nullable=False, server_default='1'))
    op.create_table('battle_guard_bindings',
        sa.Column('battle_id', sa.Uuid(), sa.ForeignKey('battles.id'), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('restriction_id', sa.String(36), nullable=False, unique=True),
        sa.Column('device_id', sa.String(36), nullable=False),
        sa.Column('router_id', sa.String(36), nullable=False),
        sa.Column('released', sa.Boolean(), nullable=False))


def downgrade():
    op.drop_table('battle_guard_bindings')
    for column in ('guard_version', 'guard_actor_id', 'guard_room_id', 'fair_mode'):
        op.drop_column('battles', column)
