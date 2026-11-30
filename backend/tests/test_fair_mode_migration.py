import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


def test_fair_mode_migration_preserves_existing_battles_and_can_downgrade():
    path = Path(__file__).parents[1] / 'migrations/versions/0009_fair_mode.py'
    spec = importlib.util.spec_from_file_location('fair_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine('sqlite://')
    with engine.begin() as connection:
        connection.execute(sa.text('CREATE TABLE battles (id UUID PRIMARY KEY, title TEXT NOT NULL)'))
        connection.execute(sa.text('CREATE TABLE users (id UUID PRIMARY KEY)'))
        connection.execute(sa.text("INSERT INTO battles (id,title) VALUES ('old-battle','Existing')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            row = connection.execute(sa.text('SELECT title,fair_mode,guard_version,guard_room_id FROM battles')).one()
            assert tuple(row) == ('Existing', 0, 1, None)
            assert 'battle_guard_bindings' in sa.inspect(connection).get_table_names()
            migration.downgrade()
        assert [c['name'] for c in sa.inspect(connection).get_columns('battles')] == ['id', 'title']
        assert connection.execute(sa.text('SELECT title FROM battles')).scalar_one() == 'Existing'
