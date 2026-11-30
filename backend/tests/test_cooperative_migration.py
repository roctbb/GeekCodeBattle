import importlib.util
from pathlib import Path
from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


def test_cooperative_migration_keeps_legacy_and_fair_settings():
    path = Path(__file__).parents[1] / 'migrations/versions/0010_cooperative.py'
    spec = importlib.util.spec_from_file_location('cooperative_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with sa.create_engine('sqlite://').begin() as connection:
        connection.execute(sa.text('CREATE TABLE battles (id UUID PRIMARY KEY, title TEXT NOT NULL, fair_mode BOOLEAN NOT NULL DEFAULT 0)'))
        connection.execute(sa.text('CREATE TABLE users (id UUID PRIMARY KEY)'))
        connection.execute(sa.text('CREATE TABLE rooms (id UUID PRIMARY KEY)'))
        connection.execute(sa.text('CREATE TABLE tasks (id UUID PRIMARY KEY)'))
        connection.execute(sa.text("INSERT INTO battles (id,title,fair_mode) VALUES ('old','Existing fair battle',1)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert tuple(connection.execute(sa.text('SELECT title,mode,duration_seconds,fair_mode FROM battles')).one()) == ('Existing fair battle','duel',1800,1)
            assert {'cooperative_games','cooperative_rewards'} <= set(sa.inspect(connection).get_table_names())
            migration.downgrade()
        assert [c['name'] for c in sa.inspect(connection).get_columns('battles')] == ['id','title','fair_mode']


def test_adaptation_migration_preserves_existing_world():
    path = Path(__file__).parents[1] / 'migrations/versions/0011_cooperative_adaptation.py'
    spec = importlib.util.spec_from_file_location('adaptation_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with sa.create_engine('sqlite://').begin() as connection:
        for table in ['battles', 'users', 'matches', 'submissions']:
            connection.execute(sa.text(f'CREATE TABLE {table} (id UUID PRIMARY KEY)'))
        connection.execute(sa.text('CREATE TABLE cooperative_games (battle_id UUID PRIMARY KEY, world JSON NOT NULL)'))
        connection.execute(sa.text('INSERT INTO cooperative_games VALUES (:id, :world)'),
                           {'id': 'old', 'world': '{"phase":"wave","wave":4}'})
        before = connection.execute(sa.text('SELECT world FROM cooperative_games')).scalar()
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert {'cooperative_study_focus', 'cooperative_task_study', 'cooperative_submission_timing'} <= set(sa.inspect(connection).get_table_names())
            assert connection.execute(sa.text('SELECT world FROM cooperative_games')).scalar() == before
            migration.downgrade()
        assert connection.execute(sa.text('SELECT world FROM cooperative_games')).scalar() == before
        assert 'cooperative_task_study' not in sa.inspect(connection).get_table_names()


def test_execution_progress_migration_preserves_snapshots():
    path = Path(__file__).parents[1] / 'migrations/versions/0012_execution_progress.py'
    spec = importlib.util.spec_from_file_location('progress_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with sa.create_engine('sqlite://').begin() as connection:
        connection.execute(sa.text('CREATE TABLE battle_executions (id UUID PRIMARY KEY, snapshot JSON NOT NULL)'))
        connection.execute(sa.text('INSERT INTO battle_executions VALUES (:id,:snapshot)'), {'id':'old','snapshot':'{"task":"existing"}'})
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert connection.execute(sa.text('SELECT snapshot,progress FROM battle_executions')).one() == ('{"task":"existing"}',None)
            migration.downgrade()
        assert connection.execute(sa.text('SELECT snapshot FROM battle_executions')).scalar() == '{"task":"existing"}'
