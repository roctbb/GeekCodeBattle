import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


def test_guard_attempt_and_retry_migration_preserves_existing_execution():
    path = Path(__file__).parents[1] / 'migrations/versions/0017_guard_admission_recovery.py'
    spec = importlib.util.spec_from_file_location('guard_attempt_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine('sqlite://')
    with engine.begin() as connection:
        connection.execute(sa.text('CREATE TABLE battles (id UUID PRIMARY KEY)'))
        connection.execute(sa.text('CREATE TABLE users (id UUID PRIMARY KEY)'))
        connection.execute(sa.text('CREATE TABLE battle_executions (id UUID PRIMARY KEY, snapshot JSON NOT NULL)'))
        connection.execute(sa.text("INSERT INTO battle_executions VALUES ('existing', '{\"task\":\"saved\"}')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert tuple(connection.execute(sa.text('SELECT snapshot,dispatch_attempts,next_dispatch_at FROM battle_executions')).one()) == ('{"task":"saved"}', 0, None)
            assert 'battle_guard_attempts' in sa.inspect(connection).get_table_names()
            migration.downgrade()
        assert connection.execute(sa.text('SELECT snapshot FROM battle_executions')).scalar_one() == '{"task":"saved"}'
